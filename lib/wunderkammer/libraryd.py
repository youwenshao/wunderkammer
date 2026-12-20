"""Read-only HTTP API and MCP server for the Mac mini catalogue."""

from __future__ import annotations

import json
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

from wunderkammer import catalogue
from wunderkammer.awwwards import AwwwardsClient
from wunderkammer.jobs import enqueue_job, get_job, normalize_tech_tags
from wunderkammer.mcp_server import McpApp
from wunderkammer.sqlite_index import connect, connect_runtime, fts_query


class LibraryState:
    def __init__(self, root: Path, library_db: Path, runtime_db: Path, token: str | None, daily_cap: int, awwwards: AwwwardsClient | None = None):
        self.root = root
        self.library_db = library_db
        self.runtime_db = runtime_db
        self.token = token
        self.daily_cap = daily_cap
        self.library = connect(library_db)
        self.runtime = connect_runtime(runtime_db)
        self.awwwards = awwwards or AwwwardsClient(self.runtime)
        tax_path = root / "taxonomy.yaml"
        self.taxonomy = yaml.safe_load(tax_path.read_text(encoding="utf-8")) if tax_path.is_file() else {}
        self.mcp = McpApp(root, self.library, self.runtime, self.awwwards, self.taxonomy, daily_cap)


def make_handler(state: LibraryState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def _unauthorized(self) -> bool:
            if not state.token:
                return False
            if self.path.startswith("/health"):
                return False
            header = self.headers.get("Authorization") or ""
            if header == f"Bearer {state.token}":
                return False
            self._send(401, {"error": "unauthorized"})
            return True

        def _send(self, code: int, payload, content_type: str = "application/json") -> None:
            body = payload if isinstance(payload, (bytes, bytearray)) else json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self._unauthorized():
                return
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            path = parsed.path
            try:
                if path == "/health":
                    self._send(200, self._health())
                    return
                if path == "/v1/taxonomy":
                    self._send(200, state.taxonomy)
                    return
                if path == "/v1/search":
                    self._send(200, self._search(qs))
                    return
                if path.startswith("/v1/items/"):
                    self._item(path.split("/")[-1])
                    return
                if path == "/v1/resources":
                    self._send(200, self._resources(qs))
                    return
                if path.startswith("/v1/resources/"):
                    self._resource(path.split("/")[-1])
                    return
                if path.startswith("/v1/yoink/"):
                    self._yoink(path)
                    return
                if path.startswith("/v1/jobs/"):
                    job = get_job(state.runtime, path.split("/")[-1])
                    self._send(200 if job else 404, job or {"error": "not_found"})
                    return
                self._send(404, {"error": "not_found"})
            except sqlite3.Error as exc:
                self._send(503, {"error": str(exc)})

        def do_POST(self) -> None:
            if self._unauthorized():
                return
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            parsed = urlparse(self.path)
            if parsed.path == "/v1/jobs":
                body = json.loads(raw.decode("utf-8") or "{}")
                bands = body.get("bands") or ["hero"]
                if "hero" not in bands:
                    bands = ["hero", *bands]
                job = enqueue_job(
                    state.runtime,
                    body["url"],
                    bands,
                    body.get("freshness") or "reuse",
                    normalize_tech_tags(body.get("tech_tags")),
                )
                self._send(202, {"job_id": job["job_id"], "status": "queued"})
                return
            if parsed.path != "/mcp":
                self._send(404, {"error": "not_found"})
                return
            message = json.loads(raw.decode("utf-8") or "{}")
            progress = ((message.get("params") or {}).get("_meta") or {}).get("progressToken")
            if message.get("method") == "tools/call" and progress and (message.get("params") or {}).get("name") == "yoink_reference":
                self._stream_yoink(message, progress)
                return
            response = state.mcp.handle(message)
            if response is None:
                self.send_response(202)
                self.end_headers()
                return
            self._send(200, response)

        def _stream_yoink(self, message: dict, progress_token) -> None:
            args = (message.get("params") or {}).get("arguments") or {}
            queued = state.mcp.yoink_reference(args)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()

            def emit(payload: dict) -> None:
                self.wfile.write(f"data: {json.dumps(payload)}\n\n".encode("utf-8"))
                self.wfile.flush()

            emit(
                {
                    "jsonrpc": "2.0",
                    "method": "notifications/progress",
                    "params": {"progressToken": progress_token, "progress": 0, "message": queued.get("status")},
                }
            )
            job_id = queued.get("job_id")
            if job_id:
                deadline = time.time() + 420
                while time.time() < deadline:
                    job = get_job(state.runtime, job_id)
                    if not job:
                        break
                    emit(
                        {
                            "jsonrpc": "2.0",
                            "method": "notifications/progress",
                            "params": {
                                "progressToken": progress_token,
                                "progress": job.get("progress") or 0,
                                "message": job.get("stage"),
                            },
                        }
                    )
                    if job.get("status") in ("ready", "failed"):
                        queued = job
                        break
                    time.sleep(0.2)
            emit({"jsonrpc": "2.0", "id": message.get("id"), "result": {"content": [{"type": "text", "text": json.dumps(queued)}], "isError": False}})

        def _health(self) -> dict:
            meta = {row["key"]: row["value"] for row in state.library.execute("SELECT key, value FROM meta")}
            return {
                "ok": True,
                "item_count": int(meta.get("item_count") or 0),
                "resource_count": int(meta.get("resource_count") or 0),
                "yoink_count": int(meta.get("yoink_count") or 0),
                "site_count": int(meta.get("site_count") or 0),
            }

        def _search(self, qs: dict) -> dict:
            query = (qs.get("q") or [""])[0]
            limit = int((qs.get("limit") or ["20"])[0])
            match = fts_query(query)
            if match:
                rows = state.library.execute(
                    """SELECT i.* FROM items_fts f JOIN items i ON i.id = f.id
                       WHERE items_fts MATCH ? LIMIT ?""",
                    (match, limit),
                ).fetchall()
            else:
                rows = state.library.execute("SELECT * FROM items LIMIT ?", (limit,)).fetchall()
            results = []
            for row in rows:
                results.append(
                    {
                        "id": row["id"],
                        "title": row["title"],
                        "kind": row["kind"],
                        "tags": json.loads(row["tags_json"] or "[]"),
                        "relevance": row["relevance"],
                        "summary": row["summary"],
                        "item_path": row["item_path"],
                        "resource_slugs": json.loads(row["resource_slugs_json"] or "[]"),
                        "yoink_paths": json.loads(row["yoink_paths_json"] or "[]"),
                    }
                )
            return {"total": len(results), "results": results}

        def _item(self, item_id: str) -> None:
            row = state.library.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
            if not row:
                self._send(404, {"error": "not_found"})
                return
            body = ""
            path = state.root / row["item_path"]
            if path.is_file():
                body = path.read_text(encoding="utf-8")
            self._send(200, {"id": row["id"], "title": row["title"], "body": body})

        def _resources(self, qs: dict) -> dict:
            limit = int((qs.get("limit") or ["20"])[0])
            rows = state.library.execute("SELECT slug, host, yoink_status FROM resources LIMIT ?", (limit,)).fetchall()
            return {"results": [dict(row) for row in rows]}

        def _resource(self, slug: str) -> None:
            row = state.library.execute("SELECT * FROM resources WHERE slug = ?", (slug,)).fetchone()
            if not row:
                self._send(404, {"error": "not_found"})
                return
            self._send(200, dict(row))

        def _yoink(self, path: str) -> None:
            parts = path.strip("/").split("/")
            # v1/yoink/{slug}/{kind}
            if len(parts) < 4:
                self._send(404, {"error": "not_found"})
                return
            slug, kind = parts[2], parts[3]
            if kind == "screenshot":
                shot = state.root / "yoink" / slug / "desktop.png"
                if not shot.is_file():
                    self._send(404, {"error": "not_found"})
                    return
                self._send(200, shot.read_bytes(), "image/png")
                return
            column = {"tokens": "tokens_json", "components": "components_json", "blueprint": "blueprint_json"}.get(kind)
            if not column:
                self._send(404, {"error": "not_found"})
                return
            row = state.library.execute(f"SELECT {column} AS payload FROM yoink WHERE slug = ?", (slug,)).fetchone()
            if not row:
                self._send(404, {"error": "not_found"})
                return
            self._send(200, json.loads(row["payload"]))

    return Handler


def serve(state: LibraryState, host: str, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(state))
    return server
