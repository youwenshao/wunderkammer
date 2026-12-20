#!/usr/bin/env python3
"""Add missing x-like site rows from website resources. Never drops Awwwards or manual rows."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))

from wunderkammer.frontmatter import read_frontmatter  # noqa: E402
from wunderkammer.sites import empty_site, load_sites, write_sites, yoink_paths_for  # noqa: E402


def title_from_body(body: str, fallback: str) -> str:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip() or fallback
    return fallback


def main() -> int:
    sites_path = ROOT / "sites.jsonl"
    existing = {row["slug"]: row for row in load_sites(sites_path) if row.get("slug")}
    added = 0
    for resource in sorted((ROOT / "resources").glob("*.md")):
        fm, body = read_frontmatter(resource)
        slug = fm.get("slug") or resource.stem
        host = fm.get("host") or ""
        if host == "github.com" or slug.startswith("github-"):
            continue
        if slug in existing:
            continue
        urls = fm.get("urls") or []
        live = fm.get("yoink_url") or (urls[0] if urls else "")
        status = fm.get("yoink_status") or "unknown"
        existing[slug] = empty_site(
            slug=slug,
            title=title_from_body(body, host or slug),
            live_url=live or "",
            source="x-like",
            resource_path=f"resources/{resource.name}",
            yoink_paths=yoink_paths_for(ROOT, fm.get("yoink_slug") or slug),
            summary=f"{host or slug} ({status})",
        )
        added += 1
    write_sites(sites_path, list(existing.values()))
    print(f"sites.jsonl rows: {len(existing)} (added {added})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
