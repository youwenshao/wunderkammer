"""One-at-a-time yoink worker. Local IR stays outside git."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from wunderkammer.ingest import IngestError, ingest_yoink_output
from wunderkammer.jobs import claim_job, get_job, started_today, update_job
from wunderkammer.sites import slug_from_host


class WorkerError(Exception):
    pass


def default_ir_root() -> Path:
    return Path(os.environ.get("YOINK_IR_DIR", Path.home() / ".local" / "share" / "wunderkammer" / "yoink-jobs"))


def run_lift_section(url: str, out_dir: Path, bands: list[str], *, yoink_bin: str, timeout: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [yoink_bin, "lift-section", url, "--out", str(out_dir), "--bands", ",".join(bands)]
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
