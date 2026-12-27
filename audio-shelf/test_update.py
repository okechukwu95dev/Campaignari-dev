import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, call
import update


class Upgrade(unittest.TestCase):
    def test_upgrade_and_recovery(self):
        with tempfile.TemporaryDirectory() as d, patch.object(update, "stage") as stage, \
                patch.object(update, "compose") as docker:
            root = Path(d)
            receipt = root/"receipt.json"
            receipt.write_text('{"current":"one"}')
            ledger = root/"jobs"
            ledger.write_bytes(b"already delivered")
            stage.return_value = "two"
            update.update(root)
            self.assertEqual(json.loads(receipt.read_text())["current"], "two")
            self.assertEqual(docker.call_args_list[0], call("one", "stop", "--timeout", "-1", "worker"))
            stage.return_value = "three"
            docker.side_effect = [None, RuntimeError("unhealthy"), None]
            with self.assertRaises(RuntimeError):
                update.update(root)
            self.assertEqual(docker.call_args.args[:2], ("two", "up"))
            state = json.loads(receipt.read_text())
            self.assertEqual((state["current"], state["rejected"]), ("two", "three"))
            receipt.write_text(json.dumps(dict(state, pending="four")))
            docker.side_effect = None
            update.update(root)
            self.assertEqual(json.loads(receipt.read_text())["status"], "recovered")
            self.assertEqual(ledger.read_bytes(), b"already delivered")

    def test_owner_signed_release(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def cmd(*args):
                return subprocess.check_output(args, cwd=root, text=True).strip()
            cmd("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", "temporary")
            (root/"owner.pub").write_text("owner " + (root/"temporary.pub").read_text())
            cmd("git", "init", "-q", "-b", update.BRANCH)
            for key, value in [("user.email", "tester@example.invalid"), ("user.name", "Fixture"),
                               ("gpg.format", "ssh"), ("user.signingkey", str(root/"temporary"))]:
                cmd("git", "config", key, value)
            feature = root/"audio-shelf"/"feature"
            feature.parent.mkdir()
            feature.write_text("first")
            cmd("git", "add", "audio-shelf")
            cmd("git", "commit", "-qm", "baseline")
            initial = cmd("git", "rev-parse", "HEAD")
            feature.write_text("second")
            cmd("git", "commit", "-qam", "unapproved")
            system = update.run
            builds = []
            def fixture(*args, **kwargs):
                if args[0] != "docker":
                    return system(*args, **kwargs)
                if args[1] == "build":
                    builds.append((kwargs["cwd"]/"feature").read_text())
            with patch.object(update, "URL", str(root)), patch.object(update, "BASE", root), \
                    patch.object(update, "run", fixture):
                with self.assertRaises(ValueError):
                    update.stage(initial, None)
                self.assertEqual(builds, [])
                cmd("git", "commit", "--allow-empty", "-qS", "-m", "approved")
                tip = cmd("git", "rev-parse", "HEAD")
                self.assertEqual(update.stage(initial, None), tip)
                self.assertEqual(builds, ["second"])
                self.assertIsNone(update.stage(tip, None))
