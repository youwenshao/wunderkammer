"""Minimal MCP JSON-RPC surface for the catalogue tools."""

from __future__ import annotations

import json
from pathlib import Path

from wunderkammer import catalogue
from wunderkammer.awwwards import listing_url
from wunderkammer.jobs import enqueue_job, get_job, normalize_tech_tags, started_today

PROTOCOL = "2024-11-05"

TOOLS = [
    {
        "name": "search_references",
        "description": "Search the local catalogue and, when asked, one Awwwards axis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "source": {"type": "string", "enum": ["local", "awwwards", "all"]},
                "award": {"type": "string"},
                "category": {"type": "string"},
                "tag": {"type": "string"},
                "technology": {"type": "string"},
                "color": {"type": "string"},
                "font": {"type": "string"},
                "element": {"type": "string"},
                "has_lift": {"type": "boolean"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_reference",
        "description": "Return one site or resource digest and its band index.",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}, "url": {"type": "string"}},
        },
    },
    {
        "name": "get_section",
        "description": "Return a lifted section, or the blueprint band when the lift is missing.",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}, "band": {"type": "string"}},
            "required": ["slug", "band"],
        },
    },
    {
        "name": "get_tokens",
        "description": "Return tokens.json for a yoink slug.",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}},
            "required": ["slug"],
        },
    },
    {
        "name": "get_taxonomy",
        "description": "Return taxonomy.yaml as JSON.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "yoink_reference",
        "description": "Enqueue a desktop hero plus requested-band lift. Returns immediately unless a progress token asks to wait.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "bands": {"type": "array", "items": {"type": "string"}},
                "freshness": {"type": "string", "enum": ["reuse", "refresh"]},
                "tech_tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["url"],
        },
    },
    {
        "name": "get_yoink_job",
        "description": "Poll a yoink job.",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
        },
    },
]


def _text(payload: dict, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}], "isError": is_error}


class McpApp:
    def __init__(self, root: Path, library, runtime, awwwards, taxonomy: dict, daily_cap: int = 40):
        self.root = root
        self.library = library
        self.runtime = runtime
        self.awwwards = awwwards
        self.taxonomy = taxonomy
        self.daily_cap = daily_cap

    def handle(self, message: dict) -> dict | None:
        method = message.get("method")
        msg_id = message.get("id")
        if method == "notifications/initialized" or msg_id is None and method:
            return None
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": PROTOCOL,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "wunderkammer", "version": "0.2.0"},
                },
            }
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
        if method == "tools/call":
            params = message.get("params") or {}
            result = self.call_tool(params.get("name"), params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"unknown method {method}"}}

    def call_tool(self, name: str, args: dict) -> dict:
        try:
            if name == "search_references":
                return _text(self.search_references(args))
            if name == "get_reference":
                return _text(self.get_reference(args))
            if name == "get_section":
                return _text(catalogue.get_section(self.library, self.root, args["slug"], args["band"]))
            if name == "get_tokens":
                tokens = catalogue.get_tokens(self.library, args["slug"])
                if tokens is None:
                    return _text({"error": "not_found"}, True)
                return _text(tokens)
            if name == "get_taxonomy":
                return _text(self.taxonomy)
            if name == "yoink_reference":
                return _text(self.yoink_reference(args))
            if name == "get_yoink_job":
                job = get_job(self.runtime, args["job_id"])
                if not job:
                    return _text({"error": "not_found"}, True)
                return _text(job)
            return _text({"error": f"unknown tool {name}"}, True)
        except ValueError as exc:
            return _text({"error": str(exc)}, True)
        except KeyError as exc:
            return _text({"error": f"missing {exc}"}, True)

    def search_references(self, args: dict) -> dict:
        source = args.get("source") or "local"
        limit = int(args.get("limit") or 20)
        filters = {key: args.get(key) for key in ("award", "category", "tag", "technology", "color", "font", "element", "has_lift")}
        local = catalogue.search_local(self.library, args.get("query") or "", limit=limit, filters=filters)
        payload = {"results": local, "discovery_degraded": False, "degraded_reason": None}
        if source == "local":
            return payload
        axes = [key for key in ("award", "category", "tag", "technology") if args.get(key)]
        if len(axes) > 1:
            raise ValueError("single_axis_required")
        url = listing_url(
            award=args.get("award"),
            category=args.get("category"),
            tag=args.get("tag"),
            technology=args.get("technology"),
        )
        cards, degraded, reason = self.awwwards.listing(url)
        enriched = []
        for card in cards[:limit]:
            detail, detail_degraded, detail_reason = self.awwwards.detail(card["awwwards_url"])
            if detail_degraded:
                degraded = True
                reason = reason or detail_reason
            if detail:
                card = {**card, **{k: detail.get(k) for k in ("title", "live_url", "score", "awards", "colors", "fonts", "technologies") if detail.get(k)}}
                card["cache"] = "metadata"
            if args.get("color") and args["color"].lower() not in [c.lower() for c in card.get("colors") or []]:
                continue
            if args.get("font") and args["font"].lower() not in " ".join(card.get("fonts") or []).lower():
                continue
            if args.get("query"):
                hay = " ".join(str(card.get(k) or "") for k in ("title", "slug", "live_url")).lower()
                if args["query"].lower() not in hay and not degraded:
                    # Keep listing hits; query filtering is best-effort on titles.
                    if args["query"].lower() not in hay:
                        continue
            enriched.append(card)
        if source == "awwwards":
            payload["results"] = enriched[:limit]
        else:
            seen = {row.get("live_url") for row in local}
            payload["results"] = local + [card for card in enriched if card.get("live_url") not in seen]
            payload["results"] = payload["results"][:limit]
        payload["discovery_degraded"] = degraded
        payload["degraded_reason"] = reason
        return payload

    def get_reference(self, args: dict) -> dict:
        slug = args.get("slug")
        if not slug and args.get("url"):
            slug = catalogue.find_existing_slug(self.library, args["url"])
        if not slug:
            return {"error": "not_found", "yoink_status": "not_yoinked"}
        site = catalogue.get_site(self.library, slug)
        blueprint = catalogue.get_blueprint(self.library, slug)
        tokens = catalogue.get_tokens(self.library, slug)
        bands = []
        if blueprint:
            bands = [
                {"id": b.get("id"), "role": b.get("role"), "layout": b.get("layoutKind"), "height": (b.get("rect") or {}).get("height")}
                for b in blueprint.get("bands") or []
            ]
        fonts = []
        font_path = self.root / "yoink" / slug / "fonts.json"
        if font_path.is_file():
            fonts = json.loads(font_path.read_text(encoding="utf-8"))
        libraries = []
        lib_path = self.root / "yoink" / slug / "libraries.json"
        if lib_path.is_file():
            libraries = json.loads(lib_path.read_text(encoding="utf-8"))
        narrative = None
        narr_path = self.root / "yoink" / slug / "narrative.json"
        if narr_path.is_file():
            narrative = json.loads(narr_path.read_text(encoding="utf-8"))
        return {
            "slug": slug,
            "site": site,
            "yoink_status": "succeeded" if tokens else "not_yoinked",
            "bands": bands,
            "token_roles": [t.get("role") for t in ((tokens or {}).get("palette") or {}).get("tokens") or []],
            "fonts": fonts,
            "libraries": libraries,
            "narrative": narrative,
        }

    def yoink_reference(self, args: dict) -> dict:
        url = args["url"]
        freshness = args.get("freshness") or "reuse"
        bands = list(args.get("bands") or ["hero"])
        if "hero" not in bands:
            bands = ["hero", *bands]
        if freshness == "reuse":
            slug = catalogue.find_existing_slug(self.library, url)
            if slug and catalogue.get_tokens(self.library, slug):
                return {"status": "ready", "slug": slug, "cache": "hit"}
        if started_today(self.runtime) >= self.daily_cap:
            return {"status": "daily_cap", "cap": self.daily_cap}
        tech_tags = normalize_tech_tags(args.get("tech_tags"))
        if not tech_tags:
            slug = catalogue.find_existing_slug(self.library, url)
            site = catalogue.get_site(self.library, slug) if slug else None
            if site:
                tech_tags = normalize_tech_tags(site.get("technologies"))
        job = enqueue_job(self.runtime, url, bands, freshness, tech_tags)
        return {"job_id": job["job_id"], "status": "queued", "bands": bands, "tech_tags": tech_tags}
