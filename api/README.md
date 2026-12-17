# Mac mini search API (planned)

Thin read-only search layer on top of a local git clone of this repo, intended to run on Youwen's Mac mini M6 (32GB) over Tailscale. Specification only; see [SPEC.md](SPEC.md).

## Why
Agents can already grep a checkout. The Mac mini API helps when:
- several agents need the same filtered retrieval without each cloning the repo and its screenshots
- full-text search (and optional embeddings) over items, resources and tokens is useful
- a stable MCP tool surface is wanted (`search_items`, `get_item`, `get_resource`, `get_yoink_tokens`, `get_taxonomy`)

## Source of truth
The GitHub repository (`youwenshao/wunderkammer`) stays canonical. The Mac mini runs `git pull --ff-only` on a schedule and rebuilds a local SQLite index. The API never writes curation content.

## Suggested stack
- Runtime: Python 3.12+ (stdlib `sqlite3` has FTS5) or Node 22+
- DB: SQLite + FTS5; optional sqlite-vec / local embedding model later
- Bind: Tailscale interface only, or `tailscale serve`
- Auth: Tailscale ACLs plus an optional local bearer token

## Setup outline (later)
1. Clone `https://github.com/youwenshao/wunderkammer` on the Mac mini.
2. On the Mac mini: `git clone` it to `~/src/wunderkammer`.
3. Implement the indexer (`scripts/reindex_sqlite.py`) and the endpoints in SPEC.md.
4. Run it under launchd, bound to Tailscale; add the periodic pull.
