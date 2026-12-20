#!/usr/bin/env python3
"""Ingest a yoink output directory into yoink/, resources/, and sites.jsonl."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))

from wunderkammer.ingest import IngestError, ingest_yoink_output  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir")
    parser.add_argument("--live-url", required=True)
    parser.add_argument("--slug")
    parser.add_argument("--source", default="manual", choices=("x-like", "awwwards", "manual"))
    parser.add_argument("--awwwards-json", help="JSON file with Awwwards metadata")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--no-validate", action="store_true")
    parser.add_argument("--no-reindex", action="store_true")
    args = parser.parse_args()
    awwwards = None
    if args.awwwards_json:
        awwwards = json.loads(Path(args.awwwards_json).read_text(encoding="utf-8"))
    try:
        result = ingest_yoink_output(
            Path(args.root),
            Path(args.output_dir),
            live_url=args.live_url,
            slug=args.slug,
            source=args.source,
            awwwards=awwwards,
            validate=not args.no_validate,
            reindex=not args.no_reindex,
        )
    except IngestError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
