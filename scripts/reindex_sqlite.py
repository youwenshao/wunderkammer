#!/usr/bin/env python3
"""Rebuild .index/library.sqlite from the catalogue files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))

from wunderkammer.sqlite_index import rebuild_library  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--db", default="")
    args = parser.parse_args()
    root = Path(args.root)
    db = Path(args.db) if args.db else root / ".index" / "library.sqlite"
    stats = rebuild_library(root, db)
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
