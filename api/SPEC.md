# Spec - UI/UX library search API (Mac mini)

Status: specification only; nothing here is implemented yet.

## Base
- Base URL (example): `http://mac-mini.tailnet:8787`
- Protocol: HTTP/JSON, read-only (GET only)
- Auth: Tailscale network isolation (bind to the Tailscale interface only); optional `Authorization: Bearer <token>` for clients

## Sync model
1. Working copy: `~/src/wunderkammer` (git clone of the GitHub repo (`youwenshao/wunderkammer`), which stays canonical).
2. Every 15-60 minutes (launchd) or on webhook: `git pull --ff-only && python3 scripts/build_index.py && python3 scripts/reindex_sqlite.py`.
3. Index DB: `~/src/wunderkammer/.index/library.sqlite` (gitignored, rebuilt from the repo; never edited by hand).
4. If the pull is not fast-forward or validation fails, keep serving the previous index and report it in `/health`.

### Tables (logical)
- `items(id PK, title, kind, relevance, author, posted_at, post_url, item_path, summary, tags_json, external_urls_json, resource_slugs_json, yoink_paths_json)` - loaded from `index.jsonl`
- `item_tags(item_id, tag)`, `item_resources(item_id, slug)` - for exact filters
- `items_fts` - FTS5 over title, summary, tags, original post text and listed points from `items/*.md`
- `resources(slug PK, host, urls_json, mention_count, yoink_status, yoink_slug, body)` - loaded from `resources/*.md` frontmatter
- `resources_fts` - FTS5 over slug, host, urls and body
- `yoink(slug PK, url, theme_polarity, tokens_json, components_json, blueprint_json)` - loaded from `yoink/<slug>/`
- Optional later: `embeddings(doc_id, kind, vector)` via sqlite-vec and a local embedding model

## Endpoints

### GET /health
`{ok, git_sha, indexed_at, item_count, resource_count, yoink_count, stale_reason?}`

### GET /v1/search
Params: `q` (FTS query), `kind` (repeatable), `tag` (repeatable, AND), `relevance` (`core`|`borderline`), `has_yoink` (`true`|`false`), `limit` (1-50, default 20), `offset`.
Response: `{total, results: [{id, title, kind, tags, relevance, summary, item_path, resource_slugs, yoink_paths, score}]}`.

### GET /v1/items/{id}
Index row plus the item Markdown body and frontmatter. 404 if unknown.

### GET /v1/resources
Params: `q`, `yoink_status`, `limit`, `offset`. Lists resource summaries.

### GET /v1/resources/{slug}
Resource frontmatter, Markdown body, yoink status and token digest.

### GET /v1/yoink/{slug}/tokens, /components, /blueprint
Raw JSON artifact, or 404.

### GET /v1/yoink/{slug}/screenshot
`desktop.png` bytes (`image/png`).

### GET /v1/taxonomy
Parsed `taxonomy.yaml`.

## MCP tool mapping
| MCP tool | Endpoint |
|---|---|
| `search_items` | `/v1/search` |
| `get_item` | `/v1/items/{id}` |
| `list_resources` | `/v1/resources` |
| `get_resource` | `/v1/resources/{slug}` |
| `get_yoink_tokens` | `/v1/yoink/{slug}/tokens` |
| `get_taxonomy` | `/v1/taxonomy` |

## Non-goals
- No writes to curated content through the API
- No scraping or yoink runs inside the API process (batch jobs run separately and commit to the repo)
- No public internet binding
