# Spec - UI/UX library search API, MCP, and JIT yoink

Status: implemented for local Mac mini use. `main` remains the canonical merged catalogue.

## Processes

| Process | Role |
|---|---|
| `libraryd` | Read-only HTTP API and MCP. Serves SQLite. Enqueues yoink jobs. Does not launch Chrome. |
| `yoinkd` | Claims one job at a time, runs `yoink lift-section`, ingests the output, rebuilds SQLite. |
| `scripts/sync_ingest_branch.py` | Commits catalogue files to `ingest/awwwards`. Never commits or pushes `main`. |

## Base

- Base URL (example): `http://<tailscale-ip>:8787`
- Bind: Tailscale IPv4, or loopback for local tests. A non-loopback bind requires `LIBRARYD_TOKEN`.
- Auth: `Authorization: Bearer <token>` on every route except `/health`.
- HTTP catalogue routes are GET, plus `POST /v1/jobs` and `POST /mcp`.

## Sync model

1. Working copy: `~/src/wunderkammer`.
2. `libraryd` and `yoinkd` read and write this working copy and `.index/library.sqlite`.
3. A successful yoink is visible to local agents as soon as ingest finishes. It does not wait for GitHub.
4. `scripts/sync_ingest_branch.py` commits `yoink/`, `resources/`, and `sites.jsonl` on `ingest/awwwards`.
5. A pull request merges that branch into `main`. The Mac mini then fast-forwards `main`.
6. `.index/library.sqlite` is rebuilt from the repo. `.index/runtime.sqlite` holds the job queue and the Awwwards cache. Both stay gitignored.
7. Raw capture IR lives in `YOINK_IR_DIR`, outside git.

### Catalogue files

- `index.jsonl` and `items/*.md` stay the X-like catalogue.
- `sites.jsonl` is one row per website: `slug`, `title`, `live_url`, `source` (`x-like`, `awwwards`, `manual`), Awwwards fields, `resource_path`, `yoink_paths`, `summary`.
- `resources/<slug>.md` may include optional `awwwards:` and `narrative:` frontmatter.
- `yoink/<slug>/` still requires `tokens.json`, `components.json`, `blueprint.json`, `meta.json`, and `desktop.png`.
- Optional when present: `sections/<band-id>.tsx`, `sections/<band-id>.json`, `sections/<band-id>.webp`, `fonts.json`, `libraries.json`, `narrative.json`. A band must include all three section files. Section TSX must not embed `data:` asset bytes.

### SQLite

Library database, rebuilt by `scripts/reindex_sqlite.py`:

- `items`, `item_tags`, `item_resources`, `items_fts`
- `resources`, `resources_fts`
- `yoink`
- `sites`, `sites_fts`
- `sections`

Runtime database:

- `jobs`
- `job_days`
- `awwwards_cache`

## HTTP endpoints

### GET /health
`{ok, item_count, resource_count, yoink_count, site_count}`

### GET /v1/search
Params: `q`, `limit`. FTS over items. `{total, results}`.

### GET /v1/items/{id}
Item row plus Markdown body.

### GET /v1/resources and GET /v1/resources/{slug}
Resource listing and one resource row.

### GET /v1/yoink/{slug}/tokens, /components, /blueprint, /screenshot
Stored artifact, or 404.

### GET /v1/taxonomy
Parsed `taxonomy.yaml`.

### POST /v1/jobs
Body: `{url, bands?, freshness?}`. Returns `{job_id, status: "queued"}`. Cloud agents use this when they can reach the Mac mini.

### GET /v1/jobs/{job_id}
Job status.

## MCP

`POST /mcp` speaks JSON-RPC. `initialize`, `tools/list`, and `tools/call` are supported.

| Tool | Behaviour |
|---|---|
| `search_references` | Local FTS first. `source=awwwards` or `all` may fetch one Awwwards axis. |
| `get_reference` | Site digest, band index, fonts, libraries, narrative. |
| `get_section` | Lifted TSX when present, otherwise the blueprint band and `lift: missing`. |
| `get_tokens` | `tokens.json`. |
| `get_taxonomy` | Taxonomy. |
| `yoink_reference` | Cache hit returns immediately. Otherwise enqueues and returns `job_id`. |
| `get_yoink_job` | Poll status, progress, slug, or error. |

When `tools/call` for `yoink_reference` includes `_meta.progressToken`, the response is `text/event-stream` and includes `notifications/progress` until the job finishes.

Default bands are `hero` plus any requested band. Daily cap defaults to 40 started jobs.

## Awwwards discovery

- One axis per request: award, category, tag, or technology. Two axes return `single_axis_required`.
- At most one Awwwards request every 2 seconds.
- Listing cache TTL is 12 hours (inside the 6–24 hour window). Detail cache TTL is 7 days.
- Colour and font filter cached or freshly fetched detail pages. They are not a second live axis.
- HTTP 403, 429, or a captcha page sets `discovery_degraded: true` and returns the last cached payload when one exists.
- The adapter does not solve captchas.

## Lift contract

Lifted code is structural: layout, Tailwind, type, colour, and motion, with neutralized placeholder copy and no asset bytes. `yoinkd` calls `yoink lift-section <url> --out <dir> --bands <comma-separated> --slim-wunderkammer`, and adds `--tech-tags <comma-separated>` when Awwwards technology tags are on the job or in catalogue metadata. `yoink` leaves `--slim-wunderkammer` off unless the caller asks for it.

## Non-goals

- No captcha solving and no Awwwards crawl from cloud agents
- No automatic commit or push to `main`
- No public internet bind
- No verbatim marketing copy or binary assets in lifted sections
