import json
import queue
import unittest

from codex_app_server import ApprovalPending, CodexAppServer, WriterOwnershipError


class FakeStream:
    def __init__(self):
        self.lines = queue.Queue()

    def __iter__(self):
        return self

    def __next__(self):
        line = self.lines.get()
        if line is None:
            raise StopIteration
        return line


class FakeStdin:
    def __init__(self, proc):
        self.proc = proc

    def write(self, line):
        self.proc.on_request(json.loads(line))

    def flush(self):
        pass


class FakeProcess:
    def __init__(self, *args, **kwargs):
        self.stdout, self.stderr = FakeStream(), FakeStream()
        self.stdin = FakeStdin(self)
        self.returncode = None
        self.sent = []
        self.resume_error = False
        self.approval_on_turn = False
        self.completion_notification_missing = False

    def poll(self):
        return self.returncode

    def respond(self, request_id, result=None, error=None):
        message = {"id": request_id}
        message["error" if error else "result"] = error if error else (result or {})
        self.stdout.lines.put(json.dumps(message) + "\n")

    def on_request(self, message):
        self.sent.append(message)
        method, params = message.get("method"), message.get("params", {})
        request_id = message.get("id")
        if method == "initialize":
            self.respond(request_id, {"protocolVersion": "2"})
        elif method == "thread/list":
            self.respond(request_id, {"data": []})
        elif method == "thread/start":
            self.respond(request_id, {"thread": {"id": "managed-1", "sessionId": "session-1", "status": {"type": "idle"}}})
        elif method == "thread/read":
            self.respond(request_id, {"thread": {"id": params["threadId"], "status": {"type": "notLoaded"}}})
        elif method == "thread/turns/list":
            rows = [{"id": "turn-old", "status": "interrupted", "items": [{"type": "userMessage"}]}]
            if self.completion_notification_missing:
                rows.insert(0, {"id": "turn-1", "status": "completed", "items": [{"type": "agentMessage", "text": "done"}]})
            self.respond(request_id, {"data": rows})
        elif method == "thread/unsubscribe":
            self.respond(request_id, {"status": "unsubscribed"})
        elif method == "thread/resume":
            if self.resume_error:
                self.respond(request_id, error={"message": "thread already has an active writer"})
            else:
                self.respond(request_id, {"thread": {"id": params["threadId"], "status": {"type": "idle"}}})
        elif method == "turn/start":
            self.respond(request_id, {"turn": {"id": "turn-1", "status": "inProgress"}})
            if self.approval_on_turn:
                self.stdout.lines.put(json.dumps({"id": "approval-1", "method": "commandExecution/requestApproval", "params": {"command": "dangerous"}}) + "\n")
            elif not self.completion_notification_missing:
                self.stdout.lines.put(json.dumps({"method": "turn/completed", "params": {"threadId": params["threadId"], "turn": {"id": "turn-1", "status": "completed", "usage": {"inputTokens": 12, "outputTokens": 7}, "items": [{"id": "m1", "type": "agentMessage", "text": "done"}]}}}) + "\n")

    def terminate(self):
        self.returncode = 0
        self.stdout.lines.put(None)
        self.stderr.lines.put(None)

    def wait(self, timeout=None):
        return self.returncode or 0

    def kill(self):
        self.terminate()


class AppServerTests(unittest.TestCase):
    def setUp(self):
        self.proc = FakeProcess()
        self.client = CodexAppServer("codex.exe", "isolated-test-home", popen=lambda *a, **kw: self.proc)

    def tearDown(self):
        self.client.close()

    def test_uses_managed_daemon_proxy_when_socket_is_configured(self):
        captured = {}

        def popen(*args, **kwargs):
            captured["args"] = args[0]
            return FakeProcess()

        client = CodexAppServer("codex.exe", "isolated-test-home", proxy_socket="C:/lab/app-server.sock", popen=popen)
        try:
            self.assertEqual(captured["args"], ["codex.exe", "app-server", "proxy", "--sock", "C:/lab/app-server.sock"])
        finally:
            client.close()

    def test_observer_exception_does_not_abort_execution(self):
        def broken(snapshot):
            raise OSError("simulated locked status file")
        self.client.execution_observer = broken
        self.client.fresh_cwd = "C:/lab"
        self.client.fresh_title = "test telemetry isolation"
        completed = self.client.execute_task("read-only test")
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(self.client.last_execution["observer_error_category"], "OSError")

    def test_start_and_resume_keep_actual_thread_id(self):
        thread = self.client.start_thread("C:/lab", "Relay test")
        self.assertEqual(thread["id"], "managed-1")
        self.assertEqual(self.client.resume_thread("managed-1")["id"], "managed-1")
        self.assertEqual(self.proc.sent[1]["method"], "initialized")
        self.assertEqual(self.proc.sent[2]["method"], "thread/start")

    def test_busy_existing_thread_is_refused_without_turn(self):
        self.proc.resume_error = True
        with self.assertRaises(WriterOwnershipError):
            self.client.resume_thread("desktop-owned")
        self.assertFalse(any(x.get("method") == "turn/start" for x in self.proc.sent))

    def test_plain_text_instruction_returns_completed_agent_message(self):
        self.assertEqual(self.client.start_turn("managed-1", "bounded request"), "turn-1")
        result = self.client.wait_turn("managed-1", "turn-1", timeout=1)
        self.assertEqual(result["text"], "done")
        turn = next(x for x in self.proc.sent if x.get("method") == "turn/start")
        self.assertEqual(turn["params"]["input"], [{"type": "text", "text": "bounded request"}])
        self.assertEqual(result["usage"], {"inputTokens": 12, "outputTokens": 7})

    def test_fresh_task_creates_persistent_read_only_thread_and_records_ids(self):
        fresh_proc = FakeProcess()
        client = CodexAppServer(
            "codex.exe", "isolated-test-home", popen=lambda *a, **kw: fresh_proc,
            fresh_cwd="C:/lab/read-only", fresh_title="M04 diagnosis",
        )
        result = client.execute_task("Diagnose the recorded interruption.")
        request = next(x for x in fresh_proc.sent if x.get("method") == "thread/start")
        self.assertEqual(request["params"]["cwd"], "C:/lab/read-only")
        self.assertEqual(request["params"]["sandbox"], "read-only")
        self.assertEqual(request["params"]["approvalPolicy"], "on-request")
        self.assertFalse(request["params"].get("ephemeral", False))
        self.assertEqual((result["thread_id"], result["session_id"], result["turn_id"]), ("managed-1", "session-1", "turn-1"))
        self.assertEqual(result["ownership_released"], "unsubscribed")
        self.assertEqual(client.last_execution["status"], "completed")
        self.assertTrue(client.last_execution["started_at_utc"])
        self.assertTrue(client.last_execution["finished_at_utc"])
        client.close()

    def test_read_only_history_probe_does_not_resume_or_start_a_turn(self):
        self.client.read_thread("prior-thread")
        turns = self.client.list_turns("prior-thread")
        self.assertEqual(turns[0]["id"], "turn-old")
        methods = [x.get("method") for x in self.proc.sent]
        self.assertIn("thread/read", methods)
        self.assertIn("thread/turns/list", methods)
        self.assertNotIn("thread/resume", methods)
        self.assertNotIn("turn/start", methods)

    def test_fresh_task_reconciles_completed_turn_when_notification_is_missing(self):
        fresh_proc = FakeProcess()
        fresh_proc.completion_notification_missing = True
        client = CodexAppServer(
            "codex.exe", "isolated-test-home", popen=lambda *a, **kw: fresh_proc,
            fresh_cwd="C:/lab/read-only", fresh_title="M05 read-only task", turn_timeout=0.01,
        )
        result = client.execute_task("Inspect only.")
        methods = [request.get("method") for request in fresh_proc.sent]
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["text"], "done")
        self.assertIn("thread/turns/list", methods)
        self.assertNotIn("thread/resume", methods)
        self.assertEqual(methods.count("turn/start"), 1)
        client.close()

    def test_recovery_requires_verified_interruption_and_reuses_same_thread(self):
        result = self.client.recover_verified_interrupted_task("prior-thread", "turn-old", "Read-only diagnosis")
        methods = [x.get("method") for x in self.proc.sent]
        self.assertEqual(result["thread_id"], "prior-thread")
        self.assertEqual(result["previous_turn_id"], "turn-old")
        self.assertIn("thread/read", methods)
        self.assertIn("thread/turns/list", methods)
        self.assertIn("thread/resume", methods)
        turn = next(x for x in self.proc.sent if x.get("method") == "turn/start")
        self.assertEqual(turn["params"]["threadId"], "prior-thread")

    def test_recovery_withholds_send_if_prior_turn_is_not_latest(self):
        self.proc.on_request = lambda message: (
            self.proc.sent.append(message),
            self.proc.respond(message["id"], {"thread": {"id": message["params"]["threadId"], "status": {"type": "notLoaded"}}})
            if message.get("method") == "thread/read" else
            self.proc.respond(message["id"], {"data": [{"id": "later-turn", "status": "completed"}, {"id": "turn-old", "status": "interrupted", "items": [{"type": "userMessage"}]}]})
            if message.get("method") == "thread/turns/list" else None
        )
        with self.assertRaisesRegex(Exception, "another turn exists"):
            self.client.recover_verified_interrupted_task("prior-thread", "turn-old", "Read-only diagnosis")
        self.assertFalse(any(x.get("method") == "turn/start" for x in self.proc.sent))

    def test_approval_pending_fresh_task_records_blocked_status_without_answering(self):
        fresh_proc = FakeProcess()
        fresh_proc.approval_on_turn = True
        client = CodexAppServer(
            "codex.exe", "isolated-test-home", popen=lambda *a, **kw: fresh_proc,
            fresh_cwd="C:/lab/read-only", fresh_title="M04 diagnosis",
        )
        with self.assertRaises(ApprovalPending):
            client.execute_task("Inspect only.")
        self.assertEqual(client.last_execution["status"], "approval_required")
        self.assertEqual(client.last_execution["approval"]["method"], "commandExecution/requestApproval")
        self.assertEqual([x for x in fresh_proc.sent if x.get("id") == "approval-1"], [])
        client.close()

    def test_approval_request_is_left_pending_and_never_auto_approved(self):
        self.proc.approval_on_turn = True
        self.client.start_turn("managed-1", "request requiring a command approval")
        with self.assertRaises(ApprovalPending) as caught:
            self.client.wait_turn("managed-1", "turn-1", timeout=1)
        self.assertEqual(caught.exception.request_id, "approval-1")
        self.assertIn("approval-1", self.client.pending_approvals)
        self.assertEqual([x for x in self.proc.sent if x.get("id") == "approval-1"], [])


if __name__ == "__main__":
    unittest.main()

