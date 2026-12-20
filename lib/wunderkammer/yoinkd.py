"""One-at-a-time yoink worker. Local IR stays outside git."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from wunderkammer.ingest import IngestError, ingest_yoink_output
from wunderkammer.jobs import claim_job, get_job, normalize_tech_tags, started_today, update_job
from wunderkammer.sites import slug_from_host
from wunderkammer.sqlite_index import connect


class WorkerError(Exception):
    pass


def default_ir_root() -> Path:
    return Path(os.environ.get("YOINK_IR_DIR", Path.home() / ".local" / "share" / "wunderkammer" / "yoink-jobs"))


def lift_section_command(
    yoink_bin: str,
    url: str,
    out_dir: Path,
    bands: list[str],
    tech_tags: list[str] | None = None,
) -> list[str]:
    cmd = [
        yoink_bin,
        "lift-section",
        url,
        "--out",
        str(out_dir),
        "--bands",
        ",".join(bands),
        "--slim-wunderkammer",
    ]
    tags = normalize_tech_tags(tech_tags)
    if tags:
        cmd.extend(["--tech-tags", ",".join(tags)])
    return cmd


def resolve_tech_tags(job: dict, library_db: Path, runtime_conn) -> list[str]:
    tags = normalize_tech_tags(job.get("tech_tags"))
    if tags:
        return tags
    url = job["url"]
    if library_db.is_file():
        library = connect(library_db)
        try:
            row = library.execute(
                "SELECT technologies_json FROM sites WHERE live_url = ? OR awwwards_url = ?",
                (url, url),
            ).fetchone()
        finally:
            library.close()
        if row:
            tags = normalize_tech_tags(json.loads(row["technologies_json"] or "[]"))
            if tags:
                return tags
    for cached in runtime_conn.execute(
        "SELECT parsed_json FROM awwwards_cache WHERE kind = 'detail'"
    ):
        parsed = json.loads(cached["parsed_json"])
        if parsed.get("live_url") == url or parsed.get("awwwards_url") == url:
            tags = normalize_tech_tags(parsed.get("technologies"))
            if tags:
                return tags
    return []


def run_lift_section(
    url: str,
    out_dir: Path,
    bands: list[str],
    *,
    yoink_bin: str,
    timeout: int,
    tech_tags: list[str] | None = None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = lift_section_command(yoink_bin, url, out_dir, bands, tech_tags)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise WorkerError(proc.stderr.strip() or proc.stdout.strip() or "yoink lift-section failed")


def process_one(
    root: Path,
    runtime_conn,
    library_db: Path,
    *,
    yoink_bin: str | None = None,
    daily_cap: int = 40,
    timeout: int = 420,
    ir_root: Path | None = None,
    runner=None,
) -> dict | None:
    if started_today(runtime_conn) >= daily_cap:
        return {"status": "daily_cap", "cap": daily_cap}
    job = claim_job(runtime_conn)
    if not job:
        return None
    job_id = job["job_id"]
    ir_root = ir_root or default_ir_root()
    out_dir = ir_root / job_id
    bands = job["bands"] or ["hero"]
    if "hero" not in bands:
        bands = ["hero", *bands]
    tech_tags = resolve_tech_tags(job, library_db, runtime_conn)
    try:
        update_job(runtime_conn, job_id, stage="capture", progress=0.2)
        if runner:
            runner(job["url"], out_dir, bands)
        else:
            run_lift_section(
                job["url"],
                out_dir,
                bands,
                yoink_bin=yoink_bin or os.environ.get("YOINK_BIN", "yoink"),
                timeout=timeout,
                tech_tags=tech_tags,
            )
        update_job(runtime_conn, job_id, stage="persist", progress=0.8)
        host = urlparse(job["url"]).hostname or "site"
        slug = slug_from_host(host)
        result = ingest_yoink_output(
            root,
            out_dir,
            live_url=job["url"],
            slug=slug,
            source="manual",
            reindex=True,
            validate=True,
            db_path=library_db,
        )
        update_job(
            runtime_conn,
            job_id,
            status="ready",
            stage="ready",
            progress=1,
            slug=result["slug"],
            finished_at=time.time(),
        )
    except (WorkerError, IngestError, subprocess.TimeoutExpired, OSError) as exc:
        update_job(
            runtime_conn,
            job_id,
            status="failed",
            stage="failed",
            error=str(exc),
            finished_at=time.time(),
        )
    return get_job(runtime_conn, job_id)


def serve_loop(root: Path, runtime_conn, library_db: Path, **kwargs) -> None:
    while True:
        result = process_one(root, runtime_conn, library_db, **kwargs)
        if result is None or result.get("status") == "daily_cap":
            time.sleep(1.0)
