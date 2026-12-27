"""Trusted host-side poller. Keep this and compose.yaml outside the checkout."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time

BASE = Path(__file__).resolve().parent
URL = "https://github.com/okechukwu95dev/Campaignari-dev.git"
BRANCH = "audio-approved"


def run(*args, cwd=BASE, revision="", timeout=900):
    env = {k: os.environ[k] for k in ("PATH", "HOME", "USERPROFILE", "SYSTEMROOT",
                                      "TEMP", "TMP", "APPDATA", "LOCALAPPDATA") if k in os.environ}
    env.update(REVISION=revision, SETTINGS_DIR=str(BASE/"settings"), GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(args, cwd=cwd, env=env, timeout=timeout, text=True).strip()


def stage(current, rejected):
    if not current or len(current) != 40 or any(ch not in "0123456789abcdef" for ch in current):
        raise ValueError("Missing trusted baseline")
    with tempfile.TemporaryDirectory() as folder:
        def git(*args):
            return run("git", *args, cwd=folder)
        git("init", "-q")
        git("fetch", "--no-tags", URL, "refs/heads/"+BRANCH)
        sha = git("rev-parse", "FETCH_HEAD")
        if sha in (current, rejected):
            return None
        if "gpgsig -----BEGIN SSH SIGNATURE-----" not in git("cat-file", "commit", sha).split("\n\n", 1)[0].splitlines():
            raise ValueError("SSH signature required")
        git("-c", "gpg.format=ssh", "-c", "gpg.ssh.allowedSignersFile="+str(BASE/"owner.pub"),
            "-c", "gpg.ssh.program=ssh-keygen", "verify-commit", sha)
        if current:
            git("merge-base", "--is-ancestor", current, sha)
        git("checkout", sha, "--", "audio-shelf")
        source = Path(folder)/"audio-shelf"
        if source.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
            raise ValueError("Symlink refused")
        tag = "original-audio:"+sha
        run("docker", "build", "-t", tag, ".", cwd=source)
        run("docker", "run", "--rm", "--network=none", tag, "python", "-m", "unittest", "-v")
        return sha


def compose(revision, *args):
    return run("docker", "compose", "--env-file", os.devnull, "-f", str(BASE/"compose.yaml"),
               *args, revision=revision, timeout=None)


def switch(sha):
    compose(sha, "up", "-d", "--no-build", "--wait", "--wait-timeout", "75", "worker")


def update(base=BASE):
    receipt = base/"receipt.json"

    def save(**values):
        state.update(values, when=int(time.time()))
        tmp = receipt.with_suffix(".tmp")
        tmp.write_text(json.dumps(state))
        tmp.replace(receipt)

    with sqlite3.connect(base/"update.lock", timeout=0, isolation_level=None) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        state = json.loads(receipt.read_text())
        old = state["current"]
        if state.get("pending"):
            switch(old)
            save(rejected=state["pending"], pending=None, status="recovered")
            return
        sha = stage(old, state.get("rejected"))
        if sha is None:
            return
        save(pending=sha, status="draining")
        try:
            # SIGTERM stops dequeueing. Never send a timed SIGKILL to an active job.
            compose(old, "stop", "--timeout", "-1", "worker")
            switch(sha)
        except Exception:
            switch(old)
            save(rejected=sha, pending=None, status="rolled back")
            raise
        save(current=sha, previous=old, pending=None, status="healthy")


if __name__ == "__main__":
    while True:
        try:
            update()
        except Exception as error:
            print("Update check failed", type(error).__name__, flush=True)
        time.sleep(900)
