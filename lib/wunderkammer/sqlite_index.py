"""Rebuild the gitignored SQLite FTS5 catalogue from repository files."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from wunderkammer.frontmatter import read_frontmatter
from wunderkammer.sites import load_sites

SCHEMA = """
CREATE TABLE items (
  id TEXT PRIMARY KEY,
  title TEXT,
  kind TEXT,
  relevance TEXT,
  author TEXT,
  posted_at TEXT,
  post_url TEXT,
  item_path TEXT,
  summary TEXT,
  tags_json TEXT,
  external_urls_json TEXT,
  resource_slugs_json TEXT,
  yoink_paths_json TEXT
);
CREATE TABLE item_tags (item_id TEXT, tag TEXT);
CREATE TABLE item_resources (item_id TEXT, slug TEXT);
CREATE VIRTUAL TABLE items_fts USING fts5(
  id, title, summary, tags, body
);
CREATE TABLE resources (
  slug TEXT PRIMARY KEY,
  host TEXT,
  urls_json TEXT,
  mention_count INTEGER,
  yoink_status TEXT,
  yoink_slug TEXT,
  body TEXT
);
CREATE VIRTUAL TABLE resources_fts USING fts5(slug, host, urls, body);
CREATE TABLE yoink (
  slug TEXT PRIMARY KEY,
  url TEXT,
  theme_polarity TEXT,
  tokens_json TEXT,
  components_json TEXT,
  blueprint_json TEXT
);
CREATE TABLE sites (
  slug TEXT PRIMARY KEY,
  title TEXT,
  live_url TEXT,
  source TEXT,
  awwwards_url TEXT,
  awards_json TEXT,
  categories_json TEXT,
  awwwards_tags_json TEXT,
  technologies_json TEXT,
  colors_json TEXT,
  fonts_json TEXT,
  score REAL,
  awarded_on TEXT,
  resource_path TEXT,
  yoink_paths_json TEXT,
  summary TEXT,
  has_lift INTEGER
);
CREATE VIRTUAL TABLE sites_fts USING fts5(
  slug, title, summary, live_url, awards, categories, tags, technologies, fonts, colors
);
CREATE TABLE sections (
  slug TEXT,
  band_id TEXT,
  role TEXT,
  tsx TEXT,
  meta_json TEXT,
  PRIMARY KEY (slug, band_id)
);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
"""

RUNTIME_SCHEMA = """
CREATE TABLE IF NOT EXISTS awwwards_cache (
  cache_key TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  url TEXT NOT NULL,
  fetched_at REAL NOT NULL,
  status INTEGER,
  parsed_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY,
  url TEXT NOT NULL,
  bands_json TEXT NOT NULL,
  freshness TEXT NOT NULL,
  status TEXT NOT NULL,
  progress REAL NOT NULL DEFAULT 0,
  stage TEXT,
  slug TEXT,
  error TEXT,
  created_at REAL NOT NULL,
  started_at REAL,
  finished_at REAL,
  tech_tags_json TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS job_days (
  day TEXT PRIMARY KEY,
  started INTEGER NOT NULL
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def connect_runtime(db_path: Path) -> sqlite3.Connection:
    conn = connect(db_path)
    conn.executescript(RUNTIME_SCHEMA)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(jobs)")}
    if "tech_tags_json" not in columns:
        conn.execute("ALTER TABLE jobs ADD COLUMN tech_tags_json TEXT NOT NULL DEFAULT '[]'")
    conn.commit()
    return conn


def _item_body(root: Path, item_path: str) -> str:
    path = root / item_path
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _has_lift(root: Path, slug: str) -> int:
    sections = root / "yoink" / slug / "sections"
    if not sections.is_dir():
        return 0
    return 1 if any(sections.glob("*.tsx")) else 0


def rebuild_library(root: Path, db_path: Path) -> dict:
    root = root.resolve()
    db_path = db_path.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".sqlite.tmp")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(str(tmp))
    conn.executescript(SCHEMA)

    item_count = 0
    for line in (root / "index.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        conn.execute(
            """INSERT INTO items VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                row["id"],
                row.get("title"),
                row.get("kind"),
                row.get("relevance"),
                row.get("author"),
                row.get("posted_at"),
                row.get("post_url"),
                row.get("item_path"),
                row.get("summary"),
                json.dumps(row.get("tags") or []),
                json.dumps(row.get("external_urls") or []),
                json.dumps(row.get("resource_slugs") or []),
                json.dumps(row.get("yoink_paths") or []),
            ),
        )
        for tag in row.get("tags") or []:
            conn.execute("INSERT INTO item_tags VALUES (?,?)", (row["id"], tag))
        for slug in row.get("resource_slugs") or []:
            conn.execute("INSERT INTO item_resources VALUES (?,?)", (row["id"], slug))
        body = _item_body(root, row.get("item_path") or "")
        conn.execute(
            "INSERT INTO items_fts VALUES (?,?,?,?,?)",
            (row["id"], row.get("title") or "", row.get("summary") or "", " ".join(row.get("tags") or []), body),
        )
        item_count += 1

    resource_count = 0
    for path in sorted((root / "resources").glob("*.md")):
        fm, body = read_frontmatter(path)
        slug = fm.get("slug") or path.stem
        conn.execute(
            "INSERT INTO resources VALUES (?,?,?,?,?,?,?)",
            (
                slug,
                fm.get("host"),
                json.dumps(fm.get("urls") or []),
                fm.get("mention_count") or 0,
                fm.get("yoink_status"),
                fm.get("yoink_slug"),
                body,
            ),
        )
        conn.execute(
            "INSERT INTO resources_fts VALUES (?,?,?,?)",
            (slug, fm.get("host") or "", " ".join(fm.get("urls") or []), body),
        )
        resource_count += 1

    yoink_count = 0
    yoink_root = root / "yoink"
    if yoink_root.is_dir():
        for directory in sorted(p for p in yoink_root.iterdir() if p.is_dir()):
            tokens_path = directory / "tokens.json"
            if not tokens_path.is_file():
                continue
            tokens = json.loads(tokens_path.read_text(encoding="utf-8"))
            components = {}
            blueprint = {}
            if (directory / "components.json").is_file():
                components = json.loads((directory / "components.json").read_text(encoding="utf-8"))
            if (directory / "blueprint.json").is_file():
                blueprint = json.loads((directory / "blueprint.json").read_text(encoding="utf-8"))
            polarity = None
            palette = tokens.get("palette") if isinstance(tokens, dict) else None
            if isinstance(palette, dict):
                polarity = palette.get("themePolarity")
            conn.execute(
                "INSERT INTO yoink VALUES (?,?,?,?,?,?)",
                (
                    directory.name,
                    tokens.get("sourceUrl") if isinstance(tokens, dict) else None,
                    polarity,
                    json.dumps(tokens),
                    json.dumps(components),
                    json.dumps(blueprint),
                ),
            )
            yoink_count += 1
            sections_dir = directory / "sections"
            if sections_dir.is_dir():
                for meta_path in sorted(sections_dir.glob("*.json")):
                    band_id = meta_path.stem
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    tsx_path = sections_dir / f"{band_id}.tsx"
                    tsx = tsx_path.read_text(encoding="utf-8") if tsx_path.is_file() else ""
                    role = meta.get("role") if isinstance(meta, dict) else None
                    conn.execute(
                        "INSERT INTO sections VALUES (?,?,?,?,?)",
                        (directory.name, band_id, role, tsx, json.dumps(meta)),
                    )

    site_count = 0
    sites_path = root / "sites.jsonl"
    for row in load_sites(sites_path):
        slug = row["slug"]
        conn.execute(
            """INSERT INTO sites VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                slug,
                row.get("title"),
                row.get("live_url"),
                row.get("source"),
                row.get("awwwards_url"),
                json.dumps(row.get("awards") or []),
                json.dumps(row.get("categories") or []),
                json.dumps(row.get("awwwards_tags") or []),
                json.dumps(row.get("technologies") or []),
                json.dumps(row.get("colors") or []),
                json.dumps(row.get("fonts") or []),
                row.get("score"),
                row.get("awarded_on"),
                row.get("resource_path"),
                json.dumps(row.get("yoink_paths") or []),
                row.get("summary"),
                _has_lift(root, slug),
            ),
        )
        conn.execute(
            "INSERT INTO sites_fts VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                slug,
                row.get("title") or "",
                row.get("summary") or "",
                row.get("live_url") or "",
                " ".join(row.get("awards") or []),
                " ".join(row.get("categories") or []),
                " ".join(row.get("awwwards_tags") or []),
                " ".join(row.get("technologies") or []),
                " ".join(row.get("fonts") or []),
                " ".join(row.get("colors") or []),
            ),
        )
        site_count += 1

    conn.execute("INSERT INTO meta VALUES ('item_count', ?)", (str(item_count),))
    conn.execute("INSERT INTO meta VALUES ('resource_count', ?)", (str(resource_count),))
    conn.execute("INSERT INTO meta VALUES ('yoink_count', ?)", (str(yoink_count),))
    conn.execute("INSERT INTO meta VALUES ('site_count', ?)", (str(site_count),))
    conn.commit()
    conn.close()
    tmp.replace(db_path)
    return {
        "item_count": item_count,
        "resource_count": resource_count,
        "yoink_count": yoink_count,
        "site_count": site_count,
        "db_path": str(db_path),
    }


def fts_query(raw: str) -> str:
    tokens = [tok for tok in "".join(ch if ch.isalnum() else " " for ch in raw).split() if tok]
    if not tokens:
        return ""
    return " AND ".join(f'"{tok}"' for tok in tokens)
