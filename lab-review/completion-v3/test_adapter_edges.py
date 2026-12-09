"""Exercise the actual adapter's reader and request routing, not only the helper."""
import json
import unittest

from codex_app_server import ApprovalPending, CodexAppServer
from test_codex_app_server import FakeProcess


class RaceProcess(FakeProcess):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode

    def send_event(self, event):
        self.stdout.lines.put(json.dumps(event) + "\n")

    def completion(self):
        return {"method": "turn/completed", "params": {
            "threadId": "managed-1", "turn": {"id": "turn-1", "status": "completed",
                "items": [{"type": "agentMessage", "text": "actual result"}]}}}

    def on_request(self, message):
        method = message.get("method")
        if method == "turn/start":
            self.sent.append(message)
            if self.mode == "early":
                self.send_event(self.completion())
            self.respond(message["id"], {"turn": {"id": "turn-1", "status": "inProgress"}})
        elif method == "thread/turns/list":
            self.sent.append(message)
            if self.mode == "collision":
                # JSON-RPC request IDs are scoped to each sender. An incoming
                # server request can have the same number as our request.
                self.send_event({"id": message["id"], "method": "commandExecution/requestApproval",
                                 "params": {"command": "requires approval"}})
            else:
                self.send_event(self.completion())
            self.respond(message["id"], {"data": []})
        else:
            super().on_request(message)


class AdapterEdgeTests(unittest.TestCase):
    def client(self, mode):
        proc = RaceProcess(mode)
        client = CodexAppServer("codex.exe", "synthetic-home", popen=lambda *a, **k: proc,
                                fresh_cwd="C:/synthetic", fresh_title="test", turn_timeout=.2)
        self.addCleanup(client.close)
        return proc, client

    def test_completion_before_turn_start_reply(self):
        proc, client = self.client("early")
        self.assertEqual(client.execute_task("read-only")["text"], "actual result")
        self.assertNotIn("thread/turns/list", [m.get("method") for m in proc.sent])

    def test_completion_during_history_request(self):
        proc, client = self.client("during")
        self.assertEqual(client.execute_task("read-only")["text"], "actual result")
        self.assertEqual(sum(m.get("method") == "turn/start" for m in proc.sent), 1)

    def test_native_approval_id_collision_is_not_a_response(self):
        proc, client = self.client("collision")
        with self.assertRaises(ApprovalPending):
            client.execute_task("read-only")
        self.assertEqual(client.last_execution["status"], "approval_required")
        self.assertFalse(any("result" in m for m in proc.sent))


if __name__ == "__main__":
    unittest.main()
