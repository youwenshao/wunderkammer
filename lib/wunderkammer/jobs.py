"""SQLite job queue for one-at-a-time yoink work."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone


def utc_day(ts: float | None = None) -> str:
    return datetime.fromtimestamp(ts or time.time(), tz=timezone.utc).strftime("%Y-%m-%d")


def normalize_tech_tags(tags) -> list[str]:
    if not tags:
        return []
    if isinstance(tags, str):
        parts = tags.split(",")
    else:
        parts = list(tags)
    cleaned = []
    for part in parts:
        text = str(part).strip()
        if text and text not in cleaned:
            cleaned.append(text)
    return cleaned


def enqueue_job(conn, url: str, bands: list[str], freshness: str = "reuse", tech_tags=None) -> dict:
    job_id = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO jobs(job_id, url, bands_json, freshness, status, progress, stage, created_at, tech_tags_json)
           VALUES (?,?,?,?, 'queued', 0, 'queued', ?, ?)""",
        (job_id, url, json.dumps(bands), freshness, time.time(), json.dumps(normalize_tech_tags(tech_tags))),
    )
    conn.commit()
    return get_job(conn, job_id)


def get_job(conn, job_id: str) -> dict | None:
    row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
    if not row:
        return None
    return {
        "job_id": row["job_id"],
        "url": row["url"],
        "bands": json.loads(row["bands_json"]),
        "tech_tags": json.loads(row["tech_tags_json"] or "[]"),
        "freshness": row["freshness"],
        "status": row["status"],
        "progress": row["progress"],
        "stage": row["stage"],
        "slug": row["slug"],
        "error": row["error"],
    }


def started_today(conn, day: str | None = None) -> int:
    day = day or utc_day()
    row = conn.execute("SELECT started FROM job_days WHERE day = ?", (day,)).fetchone()
    return int(row["started"]) if row else 0


def claim_job(conn) -> dict | None:
    row = conn.execute(
        "SELECT job_id FROM jobs WHERE status = 'queued' ORDER BY created_at LIMIT 1"
    ).fetchone()
    if not row:
        return None
    now = time.time()
    conn.execute(
        "UPDATE jobs SET status = 'running', stage = 'starting', started_at = ? WHERE job_id = ? AND status = 'queued'",
        (now, row["job_id"]),
    )
    if conn.total_changes == 0:
        conn.commit()
        return None
    day = utc_day(now)
    conn.execute(
        """INSERT INTO job_days(day, started) VALUES (?, 1)
           ON CONFLICT(day) DO UPDATE SET started = started + 1""",
        (day,),
    )
    conn.commit()
    return get_job(conn, row["job_id"])


def update_job(conn, job_id: str, **fields) -> None:
    allowed = {"status", "progress", "stage", "slug", "error", "finished_at"}
    sets = []
    values = []
    for key, value in fields.items():
        if key not in allowed:
            raise ValueError(key)
        sets.append(f"{key} = ?")
        values.append(value)
    values.append(job_id)
    conn.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE job_id = ?", values)
    conn.commit()
