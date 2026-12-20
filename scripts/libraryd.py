#!/usr/bin/env python3
"""Run the catalogue HTTP API and MCP server."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))

from wunderkammer.libraryd import LibraryState, serve  # noqa: E402
from wunderkammer.sqlite_index import rebuild_library  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--host", default=os.environ.get("LIBRARYD_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("LIBRARYD_PORT", "8787")))
    parser.add_argument("--token", default=os.environ.get("LIBRARYD_TOKEN", ""))
    parser.add_argument("--daily-cap", type=int, default=int(os.environ.get("YOINK_DAILY_CAP", "40")))
    args = parser.parse_args()
    root = Path(args.root)
    library_db = root / ".index" / "library.sqlite"
    runtime_db = root / ".index" / "runtime.sqlite"
    if not library_db.is_file():
        rebuild_library(root, library_db)
    if args.host not in ("127.0.0.1", "localhost", "::1") and not args.token:
        print("refusing to bind a non-loopback address without LIBRARYD_TOKEN", file=sys.stderr)
        return 2
    state = LibraryState(root, library_db, runtime_db, args.token or None, args.daily_cap)
    server = serve(state, args.host, args.port)
    print(f"libraryd listening on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
