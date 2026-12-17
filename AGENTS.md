# AGENTS.md - retrieval guide for brainstorming / coding agents

## Goal
Use this library as taste and pattern memory when designing or implementing software UI/UX. Prefer structured files over rereading raw X JSON.

## Fast path
1. Read `taxonomy.yaml` for allowed `kind`, `tag` and `relevance` values.
2. Scan `index.jsonl` (one JSON object per line). Filter with jq/rg or in code.
3. Open the matching `item_path` Markdown file for the summary, verbatim post text and listed points.
4. For each `resource_slugs` entry, open `resources/<slug>.md` (token digest, component inventory, screenshot, which items mention it).
5. If `yoink_paths` is non-empty, read `yoink/<slug>/tokens.json` first (palette roles, typography roles, spacing, radii, shadows, motion). Use `components.json` for recurring UI structures, `blueprint.json` for page bands, and `desktop.png` for a visual reference.

## Record shapes
- `index.jsonl` row: `id`, `title`, `kind`, `tags[]`, `relevance`, `author`, `posted_at`, `post_url`, `external_urls[]`, `resource_slugs[]`, `item_path`, `yoink_paths[]`, `summary`.
- Item frontmatter adds `media_types[]` and `source`.
- Resource frontmatter: `slug`, `host`, `urls[]`, `mention_count`, `yoink_status` (`succeeded`, `failed`, `timeout`, `not_attempted`, `not_attempted_github`), `yoink_url`, `yoink_slug`.

## Query recipes
```bash
jq -c 'select(.kind=="technique")' index.jsonl
jq -c 'select(.tags | index("motion")) | {title, item_path}' index.jsonl
jq -c 'select(.yoink_paths | length > 0) | .resource_slugs' index.jsonl
rg -l 'yoink_status: "succeeded"' resources
rg -n -i 'glass' index.jsonl items resources
```

## What not to do
- Do not invent design tokens that are not in `yoink/*/tokens.json` or clearly stated in an item.
- Titles and summaries are derived from post text; the verbatim post is in each item under "Original text".
- Do not treat yoink outputs as site clones; they are token/structure summaries plus one screenshot.
- Do not treat borderline items as hard requirements; they are weaker signal.
- A resource with `yoink_status` other than `succeeded` has no extract; see `yoink_manifest.json` for the failure reason.

## Updating
When new likes arrive, add new `items/*.md` and `resources/*.md`, then run `python3 scripts/build_index.py` and `python3 scripts/validate_repo.py`. Keep `raw/x_likes/sync_state.json` current.
