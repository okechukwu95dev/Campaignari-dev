"""Install/rollback a pinned adapter file, only with the worker stopped.

No service, database, credentials or Git configuration is touched. The caller
must quiesce the existing worker and exclude concurrent installations first.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

BASE = "3b182251a8942dee059e7f360a3d7076abb99b12534394dab1a9f056d2899a3e"
CANDIDATE = "aec1a7ab6591ec2b64e380cdc1ce9b7f456d1197ae30d45be7d0b76f89087a67"


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def replace_file(path: Path, data: bytes) -> None:
    fd, name = tempfile.mkstemp(prefix=".adapter-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def run(mode: str, tools: Path, backup: Path | None = None):
    target = (tools / "codex_app_server.py").resolve(strict=True)
    source = Path(__file__).resolve().with_name("codex_app_server.py")
    if target == source or target.parent != tools.resolve():
        raise ValueError("use a separate, existing deployment tools directory")
    payload = source.read_bytes()
    if digest(payload) != CANDIDATE:
        raise ValueError("candidate hash mismatch")
    current = target.read_bytes()
    current_hash = digest(current)
    if current_hash not in {BASE, CANDIDATE}:
        raise ValueError("deployment hash mismatch; no changes made")
    if mode == "check":
        return {"state": "base" if current_hash == BASE else "candidate", "sha256_lf": current_hash}
    if mode not in {"apply", "rollback"} or backup is None:
        raise ValueError("apply/rollback requires a backup file path")
    backup = backup.resolve()
    if backup in {target, source}:
        raise ValueError("backup must be a separate private file")
    if mode == "apply":
        if current_hash == CANDIDATE:
            if not backup.is_file() or digest(backup.read_bytes()) != BASE:
                raise ValueError("candidate already installed but verified rollback backup missing")
            return {"state": "already_installed", "sha256_lf": CANDIDATE}
        if backup.exists():
            if backup.read_bytes() != current:
                raise ValueError("backup exists with different bytes; choose a new backup path")
        else:
            backup.parent.mkdir(parents=True, exist_ok=True)
            with backup.open("xb") as stream:
                stream.write(current)
                stream.flush()
                os.fsync(stream.fileno())
        replace_file(target, payload)
        if digest(target.read_bytes()) != CANDIDATE:
            replace_file(target, current)
            raise RuntimeError("candidate verification failed; original restored")
        return {"state": "installed", "sha256_lf": CANDIDATE}
    if current_hash == BASE:
        return {"state": "already_rolled_back", "sha256_lf": BASE}
    original = backup.read_bytes()
    if digest(original) != BASE:
        raise ValueError("rollback backup hash mismatch")
    replace_file(target, original)
    if digest(target.read_bytes()) != BASE:
        raise RuntimeError("rollback verification failed")
    return {"state": "rolled_back", "sha256_lf": BASE}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check", "apply", "rollback"))
    parser.add_argument("--tools", required=True, type=Path)
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.mode, args.tools, args.backup), sort_keys=True))


if __name__ == "__main__":
    main()
