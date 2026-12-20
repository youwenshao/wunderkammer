"""sites.jsonl catalogue rows for live websites."""

from __future__ import annotations

import json
from pathlib import Path

SITE_SOURCES = ("x-like", "awwwards", "manual")
SITE_REQUIRED = (
    "slug",
    "title",
    "live_url",
    "source",
    "awwwards_url",
    "awards",
    "categories",
    "awwwards_tags",
    "technologies",
    "colors",
    "fonts",
    "score",
    "awarded_on",
    "resource_path",
    "yoink_paths",
    "summary",
)
YOINK_REQUIRED = (
    "tokens.json",
    "components.json",
    "blueprint.json",
    "meta.json",
    "desktop.png",
)


def empty_site(**overrides: object) -> dict:
    row = {
        "slug": "",
        "title": "",
        "live_url": "",
        "source": "manual",
        "awwwards_url": None,
        "awards": [],
        "categories": [],
        "awwwards_tags": [],
        "technologies": [],
        "colors": [],
        "fonts": [],
        "score": None,
        "awarded_on": None,
        "resource_path": "",
        "yoink_paths": [],
        "summary": "",
    }
    row.update(overrides)
    return row


def load_sites(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name}:{line_no} invalid JSON: {exc}") from exc
    return rows


def write_sites(path: Path, rows: list[dict]) -> None:
    ordered = sorted(rows, key=lambda row: row.get("slug") or "")
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ordered)
    path.write_text(text, encoding="utf-8")


def yoink_paths_for(root: Path, slug: str) -> list[str]:
    directory = root / "yoink" / slug
    if not directory.is_dir():
        return []
    paths = []
    for name in YOINK_REQUIRED:
        if (directory / name).is_file():
            paths.append(f"yoink/{slug}/{name}")
    sections = directory / "sections"
    if sections.is_dir():
        for child in sorted(sections.iterdir()):
            if child.is_file():
                paths.append(f"yoink/{slug}/sections/{child.name}")
    for name in ("fonts.json", "libraries.json", "narrative.json"):
        if (directory / name).is_file():
            paths.append(f"yoink/{slug}/{name}")
    return paths


def slug_from_host(host: str) -> str:
    cleaned = host.strip().lower()
    if cleaned.startswith("www."):
        cleaned = cleaned[4:]
    out = []
    for ch in cleaned:
        if ch.isalnum():
            out.append(ch)
        elif out and out[-1] != "-":
            out.append("-")
    return "".join(out).strip("-")
