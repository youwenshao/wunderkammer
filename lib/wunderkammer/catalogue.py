"""Read helpers over the SQLite catalogue."""

from __future__ import annotations

import json
from pathlib import Path

from wunderkammer.sqlite_index import fts_query


def _loads(value, default):
    if not value:
        return default
    return json.loads(value)


def search_local(conn, query: str, *, limit: int = 20, filters: dict | None = None) -> list[dict]:
    filters = filters or {}
    limit = max(1, min(int(limit), 50))
    match = fts_query(query or "")
    rows = []
    if match:
        site_rows = conn.execute(
            """SELECT s.* FROM sites_fts f JOIN sites s ON s.slug = f.slug
               WHERE sites_fts MATCH ? LIMIT ?""",
            (match, limit),
        ).fetchall()
        item_rows = conn.execute(
            """SELECT i.* FROM items_fts f JOIN items i ON i.id = f.id
               WHERE items_fts MATCH ? LIMIT ?""",
            (match, limit),
        ).fetchall()
        resource_rows = conn.execute(
            """SELECT r.* FROM resources_fts f JOIN resources r ON r.slug = f.slug
               WHERE resources_fts MATCH ? LIMIT ?""",
            (match, limit),
        ).fetchall()
    else:
        site_rows = conn.execute("SELECT * FROM sites ORDER BY slug LIMIT ?", (limit,)).fetchall()
        item_rows = []
        resource_rows = []

    for row in site_rows:
        card = site_card(row)
        if _site_matches(card, filters):
            rows.append(card)
    for row in item_rows:
        rows.append(
            {
                "slug": row["id"],
                "title": row["title"],
                "source": "x-like",
                "kind": "item",
                "live_url": row["post_url"],
                "summary": row["summary"],
                "cache": "yoinked" if _loads(row["yoink_paths_json"], []) else "metadata",
                "item_path": row["item_path"],
            }
        )
    for row in resource_rows:
        if any(card.get("slug") == row["slug"] for card in rows):
            continue
        rows.append(
            {
                "slug": row["slug"],
                "title": row["host"] or row["slug"],
                "source": "local",
                "kind": "resource",
                "live_url": (_loads(row["urls_json"], []) or [None])[0],
                "summary": row["yoink_status"],
                "cache": "yoinked" if row["yoink_slug"] else "metadata",
            }
        )
    return rows[:limit]


def _site_matches(card: dict, filters: dict) -> bool:
    if filters.get("has_lift") is True and card.get("cache") != "lifted":
        return False
    if filters.get("has_lift") is False and card.get("cache") == "lifted":
        return False
    checks = (
        ("award", "awards"),
        ("category", "categories"),
        ("tag", "awwwards_tags"),
        ("technology", "technologies"),
        ("font", "fonts"),
        ("color", "colors"),
    )
    for filt, field in checks:
        wanted = filters.get(filt)
        if not wanted:
            continue
        values = [str(v).lower() for v in card.get(field) or []]
        if str(wanted).lower() not in values and not any(str(wanted).lower() in v for v in values):
            return False
    element = filters.get("element")
    if element and element.lower() not in (card.get("summary") or "").lower() and element.lower() not in " ".join(card.get("awwwards_tags") or []).lower():
        return False
    return True


def site_card(row) -> dict:
    cache = "lifted" if row["has_lift"] else ("yoinked" if _loads(row["yoink_paths_json"], []) else "metadata")
    return {
        "slug": row["slug"],
        "title": row["title"],
        "source": row["source"],
        "kind": "site",
        "live_url": row["live_url"],
        "awwwards_url": row["awwwards_url"],
        "awards": _loads(row["awards_json"], []),
        "categories": _loads(row["categories_json"], []),
        "awwwards_tags": _loads(row["awwwards_tags_json"], []),
        "technologies": _loads(row["technologies_json"], []),
        "colors": _loads(row["colors_json"], []),
        "fonts": _loads(row["fonts_json"], []),
        "score": row["score"],
        "summary": row["summary"],
        "cache": cache,
    }


def get_site(conn, slug: str) -> dict | None:
    row = conn.execute("SELECT * FROM sites WHERE slug = ?", (slug,)).fetchone()
    if not row:
        return None
    card = site_card(row)
    card["resource_path"] = row["resource_path"]
    card["yoink_paths"] = _loads(row["yoink_paths_json"], [])
    return card


def get_tokens(conn, slug: str) -> dict | None:
    row = conn.execute("SELECT tokens_json FROM yoink WHERE slug = ?", (slug,)).fetchone()
    if not row:
        return None
    return json.loads(row["tokens_json"])


def get_blueprint(conn, slug: str) -> dict | None:
    row = conn.execute("SELECT blueprint_json FROM yoink WHERE slug = ?", (slug,)).fetchone()
    if not row:
        return None
    return json.loads(row["blueprint_json"])


def get_section(conn, root: Path, slug: str, band: str) -> dict:
    row = conn.execute(
        "SELECT * FROM sections WHERE slug = ? AND (band_id = ? OR role = ?)",
        (slug, band, band),
    ).fetchone()
    if row:
        return {
            "slug": slug,
            "band_id": row["band_id"],
            "role": row["role"],
            "lift": "ready",
            "copy": "neutralized",
            "tsx": row["tsx"],
            "meta": json.loads(row["meta_json"]),
        }
    blueprint = get_blueprint(conn, slug)
    if blueprint:
        for band_row in blueprint.get("bands") or []:
            if band_row.get("id") == band or band_row.get("role") == band:
                return {
                    "slug": slug,
                    "band_id": band_row.get("id"),
                    "role": band_row.get("role"),
                    "lift": "missing",
                    "band": band_row,
                }
    return {"slug": slug, "band_id": band, "lift": "missing"}


def find_existing_slug(conn, url: str) -> str | None:
    row = conn.execute(
        "SELECT slug FROM sites WHERE live_url = ? OR awwwards_url = ?",
        (url, url),
    ).fetchone()
    if row:
        return row["slug"]
    row = conn.execute("SELECT slug FROM yoink WHERE url = ?", (url,)).fetchone()
    return row["slug"] if row else None
