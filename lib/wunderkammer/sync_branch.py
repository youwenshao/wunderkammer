"""Commit catalogue ingest onto ingest/awwwards. Never writes main."""

from __future__ import annotations

import subprocess
from pathlib import Path

INGEST_BRANCH = "ingest/awwwards"
INGEST_PATHS = ("yoink", "resources", "sites.jsonl")


class SyncError(Exception):
    pass


def _git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
    )
    if check and proc.returncode != 0:
        raise SyncError(proc.stderr.strip() or proc.stdout.strip() or "git failed")
    return proc


def current_branch(root: Path) -> str:
    return _git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def sync_ingest_branch(root: Path, *, message: str = "Ingest yoink catalogue updates", push: bool = False) -> dict:
    root = root.resolve()
    branch = current_branch(root)
    if branch == "main":
        exists = _git(root, "show-ref", "--verify", "--quiet", f"refs/heads/{INGEST_BRANCH}", check=False)
        if exists.returncode == 0:
            _git(root, "switch", INGEST_BRANCH)
        else:
            _git(root, "switch", "-c", INGEST_BRANCH)
    elif branch != INGEST_BRANCH:
        raise SyncError(f"refusing to sync from branch {branch}; use main or {INGEST_BRANCH}")

    if current_branch(root) == "main":
        raise SyncError("refusing to commit on main")

    _git(root, "add", "--", *INGEST_PATHS)
    staged = _git(root, "diff", "--cached", "--name-only").stdout.strip()
    if not staged:
        return {"branch": INGEST_BRANCH, "committed": False, "pushed": False, "files": []}

    _git(root, "commit", "-m", message)
    pushed = False
    if push:
        # Push only the ingest branch. Never main.
        _git(root, "push", "-u", "origin", INGEST_BRANCH)
        pushed = True
    return {
        "branch": INGEST_BRANCH,
        "committed": True,
        "pushed": pushed,
        "files": staged.splitlines(),
    }
