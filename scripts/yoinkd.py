#!/usr/bin/env python3
"""Run the one-at-a-time yoink worker."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))

from wunderkammer.sqlite_index import connect_runtime  # noqa: E402
from wunderkammer.yoinkd import process_one, serve_loop  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--daily-cap", type=int, default=int(os.environ.get("YOINK_DAILY_CAP", "40")))
    parser.add_argument("--yoink-bin", default=os.environ.get("YOINK_BIN", "yoink"))
    parser.add_argument("--timeout", type=int, default=int(os.environ.get("YOINK_TIMEOUT", "420")))
    args = parser.parse_args()
    root = Path(args.root)
    runtime = connect_runtime(root / ".index" / "runtime.sqlite")
    library_db = root / ".index" / "library.sqlite"
    kwargs = {
        "yoink_bin": args.yoink_bin,
        "daily_cap": args.daily_cap,
        "timeout": args.timeout,
    }
    if args.once:
        result = process_one(root, runtime, library_db, **kwargs)
        print(result)
        return 0
    serve_loop(root, runtime, library_db, **kwargs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
