"""Idempotent ingest of a yoink output directory into the catalogue."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from wunderkammer.frontmatter import dump_frontmatter, read_frontmatter
from wunderkammer.sites import empty_site, load_sites, slug_from_host, write_sites, yoink_paths_for
from wunderkammer.sqlite_index import rebuild_library

REQUIRED_SLIM = ("tokens.json", "components.json", "blueprint.json", "meta.json", "desktop.png")
OPTIONAL_JSON = ("fonts.json", "libraries.json", "narrative.json")


class IngestError(Exception):
    pass


def _copy_file(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def _validate_output(output_dir: Path) -> None:
    missing = [name for name in REQUIRED_SLIM if not (output_dir / name).is_file()]
    if missing:
        raise IngestError("yoink output missing: " + ", ".join(missing))
    for name in REQUIRED_SLIM:
        if name.endswith(".json"):
            json.loads((output_dir / name).read_text(encoding="utf-8"))
    for name in OPTIONAL_JSON:
        path = output_dir / name
        if path.is_file():
            json.loads(path.read_text(encoding="utf-8"))
    sections = output_dir / "sections"
    if sections.is_dir():
        stems = set()
        for child in sections.iterdir():
            if child.suffix not in {".tsx", ".json", ".webp"}:
                raise IngestError(f"unexpected section file {child.name}")
            stems.add(child.stem)
        for stem in stems:
            for suffix in (".tsx", ".json", ".webp"):
                if not (sections / f"{stem}{suffix}").is_file():
                    raise IngestError(f"section {stem} missing {suffix}")
            json.loads((sections / f"{stem}.json").read_text(encoding="utf-8"))


def _resource_markdown(slug: str, host: str, live_url: str, fm: dict, body: str | None) -> str:
    lines = [
        dump_frontmatter(fm).rstrip(),
        "",
        f"# {host}",
        "",
        "## URLs",
        "",
        f"- <{live_url}>",
        "",
        "## Yoink",
        "",
        f"- Status: `{fm.get('yoink_status')}`",
        f"- Requested URL: <{fm.get('yoink_url') or live_url}>",
        "",
        "### Artifacts",
        "",
        f"- [tokens.json](../yoink/{slug}/tokens.json)",
        f"- [components.json](../yoink/{slug}/components.json)",
        f"- [blueprint.json](../yoink/{slug}/blueprint.json)",
        f"- [desktop.png](../yoink/{slug}/desktop.png) (1440x900 viewport)",
        f"- [meta.json](../yoink/{slug}/meta.json)",
    ]
    yoink_dir_note = []
    for name in OPTIONAL_JSON:
        yoink_dir_note.append(name)
    # Optional links are added by the caller via fm paths after copy; filled below if present.
    if body and "## Mentioned by" in body:
        mentioned = body[body.index("## Mentioned by") :]
        lines.extend(["", mentioned.rstrip(), ""])
    else:
        lines.extend(["", "## Mentioned by", "", "- Ingested site (no X mention).", ""])
    return "\n".join(lines) + "\n"


def _append_optional_links(markdown: str, root: Path, slug: str) -> str:
    directory = root / "yoink" / slug
    extra = []
    for name in OPTIONAL_JSON:
        if (directory / name).is_file():
            extra.append(f"- [{name}](../yoink/{slug}/{name})")
    sections = directory / "sections"
    if sections.is_dir():
        for child in sorted(sections.glob("*.tsx")):
            extra.append(f"- [sections/{child.name}](../yoink/{slug}/sections/{child.name})")
            extra.append(f"- [sections/{child.stem}.json](../yoink/{slug}/sections/{child.stem}.json)")
            extra.append(f"- [sections/{child.stem}.webp](../yoink/{slug}/sections/{child.stem}.webp)")
    if not extra:
        return markdown
    block = "\n".join(extra) + "\n"
    marker = f"- [meta.json](../yoink/{slug}/meta.json)\n"
    if marker in markdown:
        return markdown.replace(marker, marker + block, 1)
    return markdown


def ingest_yoink_output(
    root: Path,
    output_dir: Path,
    *,
    live_url: str,
    slug: str | None = None,
    source: str = "manual",
    awwwards: dict | None = None,
    narrative: dict | None = None,
    reindex: bool = True,
    validate: bool = True,
    db_path: Path | None = None,
) -> dict:
    root = root.resolve()
    output_dir = output_dir.resolve()
    _validate_output(output_dir)
    parsed = urlparse(live_url)
    host = parsed.hostname or ""
    if not host:
        raise IngestError("live_url must include a host")
    slug = slug or slug_from_host(host)
    dest = root / "yoink" / slug
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for name in REQUIRED_SLIM:
        _copy_file(output_dir / name, dest / name)
    for name in OPTIONAL_JSON:
        if (output_dir / name).is_file():
            _copy_file(output_dir / name, dest / name)
    if narrative is not None:
        (dest / "narrative.json").write_text(json.dumps(narrative, indent=2) + "\n", encoding="utf-8")
    sections = output_dir / "sections"
    if sections.is_dir():
        for child in sections.iterdir():
            if child.is_file():
                _copy_file(child, dest / "sections" / child.name)

    resource_path = root / "resources" / f"{slug}.md"
    existing_body = None
    mention_count = 0
    urls = [live_url]
    previous_awwwards = None
    if resource_path.is_file():
        old_fm, existing_body = read_frontmatter(resource_path)
        mention_count = old_fm.get("mention_count") or 0
        urls = list(dict.fromkeys([*(old_fm.get("urls") or []), live_url]))
        previous_awwwards = old_fm.get("awwwards")
    fm = {
        "slug": slug,
        "host": host,
        "urls": urls,
        "mention_count": mention_count,
        "yoink_status": "succeeded",
        "yoink_url": live_url,
        "yoink_slug": slug,
    }
    if awwwards:
        fm["awwwards"] = awwwards
    elif isinstance(previous_awwwards, dict):
        fm["awwwards"] = previous_awwwards
    narrative_fm = narrative
    if narrative_fm is None and (dest / "narrative.json").is_file():
        narrative_fm = json.loads((dest / "narrative.json").read_text(encoding="utf-8"))
    if isinstance(narrative_fm, dict):
        fm["narrative"] = {
            "voice": narrative_fm.get("voice") or [],
            "arc": narrative_fm.get("arc") or [],
        }
    markdown = _resource_markdown(slug, host, live_url, fm, existing_body)
    markdown = _append_optional_links(markdown, root, slug)
    resource_path.write_text(markdown, encoding="utf-8")

    sites_path = root / "sites.jsonl"
    rows = {row["slug"]: row for row in load_sites(sites_path)}
    previous = rows.get(slug) or empty_site()
    meta = awwwards or {}
    title = meta.get("title") or previous.get("title") or host
    rows[slug] = empty_site(
        slug=slug,
        title=title,
        live_url=live_url,
        source=source if source in ("x-like", "awwwards", "manual") else "manual",
        awwwards_url=meta.get("page_url") or previous.get("awwwards_url"),
        awards=meta.get("awards") or previous.get("awards") or [],
        categories=meta.get("categories") or previous.get("categories") or [],
        awwwards_tags=meta.get("tags") or previous.get("awwwards_tags") or [],
        technologies=meta.get("technologies") or previous.get("technologies") or [],
        colors=meta.get("colors") or previous.get("colors") or [],
        fonts=meta.get("fonts") or previous.get("fonts") or [],
        score=meta.get("score", previous.get("score")),
        awarded_on=meta.get("awarded_on") or previous.get("awarded_on"),
        resource_path=f"resources/{slug}.md",
        yoink_paths=yoink_paths_for(root, slug),
        summary=meta.get("description") or previous.get("summary") or title,
    )
    if previous.get("source") == "x-like" and source == "awwwards":
        rows[slug]["source"] = "awwwards"
    write_sites(sites_path, list(rows.values()))

    if validate:
        proc = subprocess.run(
            [sys.executable, str(root / "scripts" / "validate_repo.py"), "--root", str(root)],
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise IngestError(proc.stdout + proc.stderr)

    stats = None
    if reindex:
        stats = rebuild_library(root, db_path or (root / ".index" / "library.sqlite"))
    return {"slug": slug, "resource_path": str(resource_path), "index": stats}
