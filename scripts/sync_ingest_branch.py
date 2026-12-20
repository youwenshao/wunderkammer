#!/usr/bin/env python3
"""Commit catalogue files onto ingest/awwwards. Never commits or pushes main."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))

from wunderkammer.sync_branch import SyncError, sync_ingest_branch  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--message", default="Ingest yoink catalogue updates")
    parser.add_argument("--push", action="store_true")
    args = parser.parse_args()
    try:
        result = sync_ingest_branch(Path(args.root), message=args.message, push=args.push)
    except SyncError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
