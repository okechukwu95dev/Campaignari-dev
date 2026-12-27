"""Exercise real Compose replacement with disposable, networkless containers."""
import json
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch
import uuid

import update

TASK = """
import os, signal, sqlite3, threading
from pathlib import Path
from worker import Queue
stop = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: stop.set())
jobs = Queue(Path('/data'), {}, None)
with sqlite3.connect(jobs.db) as db:
    if os.environ['FEATURE'] == 'first':
        db.execute("INSERT INTO jobs VALUES('1.1','Synthetic01','sent')")
    assert db.execute('SELECT ts,state FROM jobs').fetchall() == [('1.1','sent')]
if os.environ['FEATURE'] != 'broken':
    Path('/tmp/ready').touch()
stop.wait()
"""


def verify():
    with tempfile.TemporaryDirectory() as tmp, patch.object(update, "BASE", Path(tmp)):
        root = Path(tmp)
        spec = {
            "name": "fixture-" + uuid.uuid4().hex,
            "services": {"worker": {
                "image": "audio-test", "pull_policy": "never", "network_mode": "none",
                "environment": {"FEATURE": "${REVISION}"},
                "command": ["python", "-c", TASK],
                "volumes": ["ledger:/data"], "read_only": True, "tmpfs": ["/tmp"],
                "healthcheck": {"test": ["CMD", "test", "-f", "/tmp/ready"],
                                "interval": "1s", "timeout": "1s", "retries": 5}
            }},
            "volumes": {"ledger": {}}
        }
        (root/"compose.yaml").write_text(json.dumps(spec))
        receipt = root/"receipt.json"
        receipt.write_text(json.dumps(dict(current="first")))
        try:
            update.switch("first")
            first = update.compose("first", "ps", "-q", "worker")
            with patch.object(update, "stage", return_value="second"):
                update.update(root)
            second = update.compose("second", "ps", "-q", "worker")
            assert first and second and first != second
            assert json.loads(receipt.read_text())["current"] == "second"
            with patch.object(update, "stage", return_value="broken"):
                try:
                    update.update(root)
                except subprocess.CalledProcessError:
                    pass
                else:
                    raise AssertionError("Unhealthy fixture unexpectedly passed")
            state = json.loads(receipt.read_text())
            assert state["status"] == "rolled back" and state["rejected"] == "broken"
            restored = update.compose("second", "ps", "-q", "worker")
            assert restored and restored != second
            assert update.compose("second", "exec", "-T", "worker", "printenv", "FEATURE") == "second"
            print("Passed replacement, health failure, rollback and ledger persistence")
        finally:
            update.compose("first", "down", "--volumes")


if __name__ == "__main__":
    verify()
