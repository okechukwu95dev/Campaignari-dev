import queue
import time
import unittest
from codex_app_server import ApprovalPending, CodexAppServer, wait_for_turn

class RpcError(RuntimeError): pass
class Approval(RpcError): pass

T, U = "thread-1", "turn-1"

def completed(text="done", *, thread=T, turn=U, status="completed"):
    return {"method":"turn/completed", "params":{"threadId":thread,"turn":{
        "id":turn,"status":status,"items":[{"type":"agentMessage","text":text}] if text else []}}}

def history(text="done", status="completed"):
    return {"data":[completed(text,status=status)["params"]["turn"]]}

class Client:
    timeout = .1
    def __init__(self, replies=()):
        self._messages=queue.Queue(); self.notifications=queue.Queue()
        self.replies=iter(replies); self.calls=[]; self.snapshots=[]
    def request(self, method, params, timeout=None):
        self.calls.append((method,params,timeout))
        reply=next(self.replies,{"data":[]})
        if isinstance(reply,BaseException): raise reply
        if callable(reply): return reply(self)
        return reply
    def _route_server_request(self,m): raise Approval(m["method"])
    def _emit_execution(self,**kw): self.snapshots.append(kw)
    def _now(self): return "test-time"
    def wait(self, timeout=.08):
        return wait_for_turn(self,T,U,timeout,rpc_error=RpcError,approval_error=Approval,poll_interval=.01)

class CompletionTests(unittest.TestCase):
    def test_normal(self):
        c=Client(); c._messages.put(completed()); self.assertEqual(c.wait()["text"],"done");self.assertEqual(c.calls,[])
    def test_before_start_response(self):
        c=Client(); other=completed("other",thread="other"); c.notifications.put(other); c.notifications.put(completed());
        self.assertEqual(c.wait()["text"],"done");self.assertEqual(c.notifications.get_nowait(),other);self.assertTrue(c.notifications.empty())
    def test_missing_notification(self):
        c=Client([history()]); self.assertEqual(c.wait()["text"],"done");self.assertEqual(len(c.calls),1)
    def test_notification_during_rpc(self):
        def race(c): c.notifications.put(completed());return {"data":[]}
        c=Client([race]);self.assertEqual(c.wait()["text"],"done");self.assertEqual(len(c.calls),1)
    def test_empty_completion_hydrates_history(self):
        c=Client([history("actual")]);c._messages.put(completed(""));self.assertEqual(c.wait()["text"],"actual")
    def test_empty_terminal_not_success(self):
        c=Client([history("")]*20);c._messages.put(completed(""));
        with self.assertRaisesRegex(RpcError,"no verified final text"):c.wait(.025)
    def test_approval_during_probe_is_not_swallowed(self):
        c=Client([Approval("request")]);
        with self.assertRaises(Approval):c.wait()
    def test_approval_on_stream(self):
        c=Client();c._messages.put({"id":1,"method":"commandExecution/requestApproval"});
        with self.assertRaises(Approval):c.wait()
    def test_other_turn_not_accepted(self):
        c=Client([history("correct")]);c._messages.put(completed("wrong",turn="different"));self.assertEqual(c.wait()["text"],"correct")
    def test_failed_turn_never_becomes_completed(self):
        c=Client();c._messages.put(completed("",status="failed"));self.assertEqual(c.wait()["status"],"failed")
    def test_history_error_falls_back_to_stream(self):
        def fallback(c):c.notifications.put(completed());raise RpcError("unavailable")
        c=Client([fallback]);self.assertEqual(c.wait()["text"],"done")
    def test_explicit_commentary_not_final(self):
        c=Client([history("actual")]);m=completed("progress");m["params"]["turn"]["items"][0]["phase"]="commentary";c._messages.put(m);self.assertEqual(c.wait()["text"],"actual")
    def test_exact_final_item_recovers_empty_terminal(self):
        c=Client();c._messages.put({"method":"item/completed","params":{"threadId":T,"turnId":U,"item":{"type":"agentMessage","phase":"final_answer","text":"verified"}}});c._messages.put(completed(""));self.assertEqual(c.wait()["text"],"verified");self.assertEqual(c.calls,[])
    def test_flood_does_not_prevent_history_probe(self):
        c=Client([history()]);
        class Busy:
            def get(self,timeout):time.sleep(.001);return {"method":"item/started","params":{"threadId":T,"turnId":U}}
        c._messages=Busy();self.assertEqual(c.wait()["text"],"done");self.assertEqual(len(c.calls),1)
    def test_unknown_turn_timeout(self):
        c=Client();start=time.monotonic();
        with self.assertRaises(TimeoutError):c.wait(.025)
        self.assertLess(time.monotonic()-start,.2)
        self.assertTrue(all(0 < x[2] <= .025 for x in c.calls))


class AdapterIntegrationTests(unittest.TestCase):
    def make_client(self, reply):
        # Exercise production request(), start_turn(), execute_task() and
        # wait_turn(), with only the transport writer replaced.
        c = CodexAppServer.__new__(CodexAppServer)
        c._id = 0
        c._messages = queue.Queue()
        c.notifications = queue.Queue()
        c.pending_approvals = {}
        c.timeout = .1
        c.turn_timeout = .08
        c.fresh_cwd = "fixture"
        c.fresh_title = "fixture"
        c.execution_observer = None
        c.last_execution = {}
        sent = []
        def write(m):
            sent.append(m)
            method = m["method"]
            if method == "thread/start":
                r = {"thread": {"id": T}}
            elif method == "turn/start":
                r = {"turn": {"id": U}}
            elif method == "thread/unsubscribe":
                r = {"status": "unsubscribed"}
            else:
                r = {"data": []}
            r = reply(c, m, r)
            c._messages.put({"id": m["id"], "result": r})
        c._write = write
        return c, sent

    def test_actual_adapter_completion_before_start_reply(self):
        def reply(c, m, r):
            if m["method"] == "turn/start":
                c._messages.put(completed())
            return r
        c, sent = self.make_client(reply)
        result = c.execute_task("Read only")
        self.assertEqual(result["text"], "done")
        self.assertEqual(result["ownership_released"], "unsubscribed")
        self.assertEqual([m["method"] for m in sent],
                         ["thread/start", "turn/start", "thread/unsubscribe"])

    def test_actual_adapter_completion_during_history_request(self):
        def reply(c, m, r):
            if m["method"] == "thread/turns/list":
                c._messages.put(completed())
            return r
        c, sent = self.make_client(reply)
        self.assertEqual(c.execute_task("Read only")["text"], "done")
        self.assertEqual(sum(m["method"] == "turn/start" for m in sent), 1)

    def test_actual_adapter_approval_id_collision(self):
        def reply(c, m, r):
            if m["method"] == "thread/turns/list":
                c._messages.put({"id": m["id"], "method": "commandExecution/requestApproval", "params": {}})
            return r
        c, sent = self.make_client(reply)
        with self.assertRaises(ApprovalPending):
            c.execute_task("Read only")
        self.assertEqual(c.last_execution["status"], "approval_required")
        self.assertEqual(len(c.pending_approvals), 1)
        self.assertEqual(sum(m["method"] == "turn/start" for m in sent), 1)

    def test_actual_adapter_missing_notification_reconciles_history(self):
        def reply(c, m, r):
            return history("actual result") if m["method"] == "thread/turns/list" else r
        c, sent = self.make_client(reply)
        result = c.execute_task("Read only")
        self.assertEqual(result["text"], "actual result")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(sum(m["method"] == "turn/start" for m in sent), 1)

if __name__=="__main__":unittest.main()
