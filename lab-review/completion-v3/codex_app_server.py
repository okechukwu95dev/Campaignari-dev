"""Single-process JSON-RPC client for an explicitly managed Codex thread.

This module never auto-approves server requests. Live thread creation/use is
separately gated by the Lab's security and physical-clearance requirements.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable


class AppServerError(RuntimeError):
    pass


class WriterOwnershipError(AppServerError):
    pass


@dataclass(frozen=True)
class ApprovalPending(AppServerError):
    request_id: int | str
    method: str
    params: dict[str, Any]

    def __str__(self) -> str:
        return f"Codex approval required: {self.method} (request {self.request_id})"


TERMINAL = {"completed", "failed", "interrupted", "canceled", "cancelled"}


def _text(turn):
    items = turn.get("items") or []
    messages = [i for i in items if isinstance(i, dict)
                and i.get("type") in {"agentMessage", "agent_message"}
                and isinstance(i.get("text"), str) and i["text"].strip()]
    final = [i for i in messages if i.get("phase") in {"final_answer", "finalAnswer", "final"}]
    # Old servers omit phase. Do not mistake explicit commentary for a result.
    unphased = [i for i in messages if i.get("phase") is None]
    return (final or unphased)[-1]["text"].strip() if final or unphased else ""


def wait_for_turn(client, thread_id, turn_id, timeout, *, rpc_error, approval_error,
                  poll_interval=5.0, clock=time.monotonic):
    """Return the existing result contract, or fail closed if evidence is absent.

    Periodic history checks are independent of notification traffic. Inspect
    notifications diverted by request(), including those preceding turn/start's
    reply. Never consume unrelated notifications permanently. No timeout reset.
    """
    if not thread_id or not turn_id or timeout <= 0 or poll_interval <= 0:
        raise ValueError("thread, turn and positive timeouts required")
    deadline = clock() + timeout
    interval = min(poll_interval, timeout / 2)
    next_probe = clock() + interval
    terminal = None
    observed_final = ""

    def observe(message):
        nonlocal terminal, observed_final, next_probe
        params = message.get("params") or {}
        if params.get("threadId") != thread_id:
            return False
        method = message.get("method")
        if method == "turn/completed":
            turn = params.get("turn") or {}
            if turn.get("id") != turn_id or turn.get("status") not in TERMINAL:
                return False
            terminal = turn
            if not _text(turn):
                next_probe = min(next_probe, clock())
            return True
        if method == "item/completed" and params.get("turnId") == turn_id:
            item = params.get("item") or {}
            if item.get("phase") in {"final_answer", "finalAnswer", "final"}:
                observed_final = _text({"items": [item]}) or observed_final
        return False

    def inspect_deferred():
        # Only this caller consumes the deferred queue. Preserve other events
        # in their original order. request() and wait_for_turn() are serialized.
        retained = []
        for _ in range(client.notifications.qsize()):
            try:
                message = client.notifications.get_nowait()
            except queue.Empty:
                break
            if not observe(message):
                retained.append(message)
        for message in retained:
            client.notifications.put(message)

    def result():
        if terminal is None:
            return None
        status = terminal["status"]
        text = _text(terminal) or (observed_final if status == "completed" else "")
        if status == "completed" and not text:
            return None
        usage = next((terminal[key] for key in ("usage", "tokenUsage", "token_usage")
                      if key in terminal), "unknown")
        client._emit_execution(last_activity_at_utc=client._now(), usage=usage)
        return {"thread_id": thread_id, "turn_id": turn_id, "status": status,
                "text": text, "usage": usage}

    inspect_deferred()
    while True:
        ready = result()
        if ready is not None:
            return ready
        remaining = deadline - clock()
        if remaining <= 0:
            if terminal is not None and terminal.get("status") == "completed":
                raise rpc_error("completed turn has no verified final text")
            raise TimeoutError("Codex turn did not complete before timeout")
        if clock() >= next_probe:
            rows = []
            try:
                response = client.request("thread/turns/list", {
                    "threadId": thread_id, "limit": 50, "sortDirection": "desc",
                    "itemsView": "summary"}, timeout=min(client.timeout, interval, remaining))
                rows = response.get("data", [])
                if not isinstance(rows, list):
                    raise rpc_error("invalid turn history response")
            except approval_error:
                raise  # A native approval must never be treated as a lost history probe.
            except (rpc_error, TimeoutError, OSError):
                pass  # Keep consuming the stream; a history probe is only fallback.
            # A completion may have arrived inside request(), before its response.
            inspect_deferred()
            # Give the stream time to deliver events even after a slow probe.
            next_probe = clock() + interval
            match = next((row for row in rows if isinstance(row, dict)
                          and row.get("id") == turn_id and row.get("status") in TERMINAL), None)
            if match is not None and (terminal is None or
                                     (terminal.get("status") == match.get("status") and not _text(terminal))):
                # Retain usage from the terminal notification when history omits it.
                terminal = {**(terminal or {}), **match}
            ready = result()
            if ready is not None:
                return ready
            client._emit_execution(last_observation_at_utc=client._now())
            continue
        try:
            message = client._messages.get(timeout=min(remaining, max(0, next_probe - clock())))
        except queue.Empty:
            continue
        if isinstance(message, BaseException):
            raise rpc_error("Codex app-server response stream failed") from message
        if "method" in message and "id" in message:
            client._route_server_request(message)
        else:
            if not observe(message):
                client.notifications.put(message)
            params = message.get("params") or {}
            if params.get("threadId") == thread_id and params.get("turnId") == turn_id:
                client._emit_execution(last_activity_at_utc=client._now())


class CodexAppServer:
    """Own one app-server process and the threads it starts/resumes."""

    APPROVAL_METHODS = {
        "commandExecution/requestApproval",
        "fileChange/requestApproval",
        "permissions/requestApproval",
        "mcpServer/elicitation/request",
        "tool/requestUserInput",
    }

    def __init__(
        self,
        executable: str,
        codex_home: str,
        *,
        popen: Callable[..., Any] = subprocess.Popen,
        timeout: float = 30,
        proxy_socket: str | None = None,
        fresh_cwd: str | None = None,
        fresh_title: str | None = None,
        turn_timeout: float = 3600,
        execution_observer: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        env = dict(os.environ, CODEX_HOME=codex_home)
        command = [executable, "app-server", "--listen", "stdio://"]
        if proxy_socket:
            command = [executable, "app-server", "proxy", "--sock", proxy_socket]
        self.process = popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )
        self.timeout = timeout
        self.fresh_cwd = fresh_cwd
        self.fresh_title = fresh_title
        self.turn_timeout = turn_timeout
        self.execution_observer = execution_observer
        self.last_execution: dict[str, Any] = {}
        self._messages: queue.Queue[dict[str, Any] | BaseException] = queue.Queue()
        self._id = 0
        self._write_lock = threading.Lock()
        self._closed = False
        self.notifications: queue.Queue[dict[str, Any]] = queue.Queue()
        self.pending_approvals: dict[int | str, dict[str, Any]] = {}
        threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()
        self.request(
            "initialize",
            {"clientInfo": {"name": "the-lab-relay", "title": "The Lab Relay", "version": "0.1"}, "capabilities": {}},
        )
        self.notify("initialized")

    def _read_stdout(self) -> None:
        try:
            for line in self.process.stdout:
                if line.strip():
                    self._messages.put(json.loads(line))
        except BaseException as error:
            self._messages.put(error)
        finally:
            self._messages.put(AppServerError("Codex app-server stdout closed"))

    def _read_stderr(self) -> None:
        # Drain stderr to avoid blocking the child; never echo it because it
        # could include local paths or other operational context.
        try:
            for _line in self.process.stderr:
                pass
        except (OSError, ValueError):
            pass

    def _write(self, message: dict[str, Any]) -> None:
        if self._closed or self.process.poll() is not None:
            raise AppServerError("Codex app-server is not running")
        with self._write_lock:
            self.process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
            self.process.stdin.flush()

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        message: dict[str, Any] = {"method": method}
        if params is not None:
            message["params"] = params
        self._write(message)

    def _route_server_request(self, message: dict[str, Any]) -> None:
        request_id = message.get("id")
        method = message.get("method", "")
        params = message.get("params") or {}
        if method in self.APPROVAL_METHODS:
            self.pending_approvals[request_id] = message
            raise ApprovalPending(request_id, method, params)
        self.notifications.put(message)

    def request(self, method: str, params: dict[str, Any], timeout: float | None = None) -> dict[str, Any]:
        self._id += 1
        request_id = self._id
        self._write({"id": request_id, "method": method, "params": params})
        deadline = time.monotonic() + (self.timeout if timeout is None else timeout)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Codex app-server request timed out: {method}")
            try:
                message = self._messages.get(timeout=remaining)
            except queue.Empty as error:
                raise TimeoutError(f"Codex app-server request timed out: {method}") from error
            if isinstance(message, BaseException):
                raise AppServerError("Codex app-server response stream failed") from message
            if "method" not in message and message.get("id") == request_id:
                if "error" in message:
                    err = message["error"]
                    text = str(err.get("message", "app-server request failed"))
                    if method == "thread/resume" and "active writer" in text.lower():
                        raise WriterOwnershipError(text)
                    raise AppServerError(f"{method}: {text}")
                return message.get("result", {})
            if "method" in message and "id" in message:
                self._route_server_request(message)
            else:
                self.notifications.put(message)

    def list_threads(self, limit: int = 100) -> list[dict[str, Any]]:
        result = self.request(
            "thread/list",
            {"limit": limit, "archived": False, "sortKey": "updated_at", "sortDirection": "desc"},
        )
        return result.get("data", [])

    def start_thread(
        self,
        cwd: str,
        title: str,
        *,
        sandbox: str | None = None,
        approval_policy: str | None = None,
    ) -> dict[str, Any]:
        # Keep defaults for existing callers. Fresh queued tasks can explicitly
        # request the narrow read-only sandbox while retaining on-request approvals.
        params: dict[str, Any] = {"cwd": cwd, "title": title}
        if sandbox is not None:
            params["sandbox"] = sandbox
        if approval_policy is not None:
            params["approvalPolicy"] = approval_policy
        result = self.request("thread/start", params)
        thread = result.get("thread", result)
        if not thread.get("id"):
            raise AppServerError("thread/start returned no thread ID")
        return thread

    def read_thread(self, thread_id: str) -> dict[str, Any]:
        """Read thread metadata without resuming it or acquiring its writer."""
        if not thread_id:
            raise ValueError("thread ID is required")
        result = self.request("thread/read", {"threadId": thread_id, "includeTurns": False})
        thread = result.get("thread", result)
        if thread.get("id") != thread_id:
            raise AppServerError("thread/read returned a different thread ID")
        return thread

    def list_turns(self, thread_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """Read recent turn summaries without resuming the target thread."""
        if not thread_id or not 1 <= limit <= 100:
            raise ValueError("thread ID is required and turn limit must be 1..100")
        result = self.request(
            "thread/turns/list",
            {"threadId": thread_id, "limit": limit, "sortDirection": "desc", "itemsView": "summary"},
        )
        rows = result.get("data", [])
        if not isinstance(rows, list):
            raise AppServerError("thread/turns/list returned invalid data")
        return rows

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    def _emit_execution(self, **updates: Any) -> None:
        self.last_execution.update(updates)
        if self.execution_observer:
            # Callbacks receive only lifecycle metadata, never raw approval args,
            # tool output, prompts, or credentials.
            try:
                self.execution_observer(dict(self.last_execution))
            except Exception as error:
                # Observation is not execution authority. A locked file, SQLite
                # error or failed progress callback must not kill a live turn.
                self.last_execution["observer_error_category"] = type(error).__name__

    def bind_execution_observer(self, observer: Callable[[dict[str, Any]], None] | None) -> None:
        prior = self.execution_observer
        if prior and observer:
            self.execution_observer = lambda snapshot: (prior(snapshot), observer(snapshot))
        else:
            self.execution_observer = observer or prior

    def execute_task(self, instruction: str) -> dict[str, Any]:
        """Create one persistent read-only thread and wait on its actual turn."""
        if not self.fresh_cwd or not self.fresh_title:
            raise ValueError("fresh app-server tasks require an explicit CWD and title")
        if not instruction.strip():
            raise ValueError("non-empty instruction is required")
        requested_at = self._now()
        started_monotonic = time.monotonic()
        self.last_execution = {
            "status": "starting",
            "requested_at_utc": requested_at,
            "usage": "unknown",
            "approval": None,
        }
        self._emit_execution()
        try:
            thread = self.start_thread(
                self.fresh_cwd,
                self.fresh_title,
                sandbox="read-only",
                approval_policy="on-request",
            )
            thread_id = thread["id"]
            # Root threads use their own ID as the session ID when the server
            # version omits sessionId; otherwise persist the server's value.
            session_id = thread.get("sessionId") or thread_id
            self._emit_execution(
                status="created",
                thread_id=thread_id,
                session_id=session_id,
                created_at_utc=self._now(),
                last_activity_at_utc=self._now(),
            )
            turn_id = self.start_turn(thread_id, instruction)
            self._emit_execution(
                status="running",
                turn_id=turn_id,
                started_at_utc=self._now(),
                last_activity_at_utc=self._now(),
            )
            completed = self.wait_turn(thread_id, turn_id, timeout=self.turn_timeout)
            finished_at = self._now()
            ownership_released = "app-server-close"
            try:
                released = self.request("thread/unsubscribe", {"threadId": thread_id}, timeout=10)
                ownership_released = released.get("status", "unsubscribed")
            except (AppServerError, TimeoutError, OSError):
                # The persistent thread remains readable; closing this client
                # still terminates its process after the terminal turn state.
                ownership_released = "app-server-close"
            self._emit_execution(
                status=completed.get("status", "unknown"),
                finished_at_utc=finished_at,
                last_activity_at_utc=self.last_execution.get("last_activity_at_utc") or finished_at,
                usage=completed.get("usage", "unknown"),
                ownership_released=ownership_released,
                wall_duration_seconds=round(time.monotonic() - started_monotonic, 3),
            )
            return {
                **completed,
                "session_id": session_id,
                "requested_at_utc": requested_at,
                "created_at_utc": self.last_execution.get("created_at_utc"),
                "started_at_utc": self.last_execution.get("started_at_utc"),
                "last_activity_at_utc": self.last_execution.get("last_activity_at_utc"),
                "finished_at_utc": finished_at,
                "ownership_released": ownership_released,
                "wall_duration_seconds": self.last_execution["wall_duration_seconds"],
            }
        except ApprovalPending as request:
            self._emit_execution(
                status="approval_required",
                approval={"request_id": str(request.request_id), "method": request.method},
                last_activity_at_utc=self._now(),
                wall_duration_seconds=round(time.monotonic() - started_monotonic, 3),
            )
            raise
        except TimeoutError:
            self._emit_execution(status="uncertain", last_activity_at_utc=self._now(), wall_duration_seconds=round(time.monotonic() - started_monotonic, 3))
            raise
        except BaseException:
            self._emit_execution(status="blocked", last_activity_at_utc=self._now(), wall_duration_seconds=round(time.monotonic() - started_monotonic, 3))
            raise

    def recover_verified_interrupted_task(
        self, thread_id: str, previous_turn_id: str, instruction: str,
        *, before_resume: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        """Continue in the same thread only after readback proves an empty interrupted turn."""
        if not thread_id or not previous_turn_id or not instruction.strip():
            raise ValueError("thread, interrupted turn, and instruction are required")
        thread = self.read_thread(thread_id)
        turns = self.list_turns(thread_id, limit=100)
        previous = next((turn for turn in turns if turn.get("id") == previous_turn_id), None)
        if not previous or previous.get("status") != "interrupted":
            raise AppServerError("recovery withheld: exact prior turn is not verified interrupted")
        if not turns or turns[0].get("id") != previous_turn_id:
            raise AppServerError("recovery withheld: another turn exists after the interrupted turn")
        items = previous.get("items") or []
        if any(item.get("type") != "userMessage" for item in items if isinstance(item, dict)):
            raise AppServerError("recovery withheld: interrupted turn contains output or tool activity")
        status = thread.get("status")
        status_type = status.get("type") if isinstance(status, dict) else status
        if status_type not in ("idle", "notLoaded"):
            raise AppServerError("recovery withheld: thread is not idle")

        started_monotonic = time.monotonic()
        self._emit_execution(
            status="recovery_started", thread_id=thread_id, session_id=thread_id,
            previous_turn_id=previous_turn_id, last_activity_at_utc=self._now(), usage="unknown",
        )
        try:
            if before_resume:
                before_resume()
            self.resume_thread(thread_id)
            turn_id = self.start_turn(thread_id, instruction)
            self._emit_execution(status="running", turn_id=turn_id, started_at_utc=self._now(), last_activity_at_utc=self._now())
            completed = self.wait_turn(thread_id, turn_id, timeout=self.turn_timeout)
            finished_at = self._now()
            ownership_released = "app-server-close"
            try:
                released = self.request("thread/unsubscribe", {"threadId": thread_id}, timeout=10)
                ownership_released = released.get("status", "unsubscribed")
            except (AppServerError, TimeoutError, OSError):
                pass
            duration = round(time.monotonic() - started_monotonic, 3)
            self._emit_execution(
                status=completed.get("status", "unknown"), finished_at_utc=finished_at,
                last_activity_at_utc=self.last_execution.get("last_activity_at_utc") or finished_at,
                usage=completed.get("usage", "unknown"), ownership_released=ownership_released,
                wall_duration_seconds=duration,
            )
            return {
                **completed, "session_id": thread_id, "previous_turn_id": previous_turn_id,
                "started_at_utc": self.last_execution.get("started_at_utc"),
                "finished_at_utc": finished_at, "ownership_released": ownership_released,
                "wall_duration_seconds": duration,
            }
        except ApprovalPending as request:
            self._emit_execution(status="approval_required", approval={"request_id": str(request.request_id), "method": request.method}, last_activity_at_utc=self._now())
            raise
        except TimeoutError:
            self._emit_execution(status="uncertain", last_activity_at_utc=self._now(), wall_duration_seconds=round(time.monotonic() - started_monotonic, 3))
            raise
        except BaseException:
            self._emit_execution(status="blocked", last_activity_at_utc=self._now(), wall_duration_seconds=round(time.monotonic() - started_monotonic, 3))
            raise

    def resume_thread(self, thread_id: str) -> dict[str, Any]:
        result = self.request("thread/resume", {"threadId": thread_id, "excludeTurns": True})
        thread = result.get("thread", result)
        if thread.get("id") != thread_id:
            raise AppServerError("thread/resume returned a different thread ID")
        status = thread.get("status")
        status_type = status.get("type") if isinstance(status, dict) else status
        if status_type not in ("idle", "notLoaded"):
            raise AppServerError(f"Mapped thread is not idle (status={status_type!r})")
        return thread

    def start_turn(self, thread_id: str, instruction: str) -> str:
        if not thread_id or not instruction.strip():
            raise ValueError("thread ID and non-empty instruction are required")
        result = self.request(
            "turn/start",
            {"threadId": thread_id, "input": [{"type": "text", "text": instruction}]},
        )
        turn = result.get("turn", {})
        if not turn.get("id"):
            raise AppServerError("turn/start returned no turn ID")
        return turn["id"]

    def wait_turn(self, thread_id: str, turn_id: str, timeout: float = 900) -> dict[str, Any]:
        return wait_for_turn(self, thread_id, turn_id, timeout,
                             rpc_error=AppServerError, approval_error=ApprovalPending)

    def respond_to_approval(self, request_id: int | str, result: dict[str, Any]) -> None:
        """Forward an explicit external approval decision; never called automatically."""
        if request_id not in self.pending_approvals:
            raise KeyError("unknown or already-resolved Codex approval request")
        self._write({"id": request_id, "result": result})
        del self.pending_approvals[request_id]

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)

    def __enter__(self) -> "CodexAppServer":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

