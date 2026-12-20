# UI/UX design inspiration library (from @SYWwastooshort likes)

Agent-usable collection of software UI/UX design ideas, sources and tools, curated from Youwen's liked posts on X in 2026, with slim `youwenshao/yoink` extracts (design tokens, component inventory, page blueprint, desktop screenshot) for the linked live websites.

## Scope
- Source: X likes for @SYWwastooshort (user id 1342241049612312576)
- Window: the 980 most recent likes fetched on 2026-12-17 (HKT); the posts were published between 2026-01-12 and 2026-12-17
- Profile like count at fetch time: 2018 (older likes not pulled; see `raw/x_likes/sync_state.json`)
- Curated items: **138** (133 core, 5 borderline)
- Deduplicated resources: **189** (148 website hosts, 41 GitHub repos)
- Yoink: **147** hosts attempted, **135** extracts stored under `yoink/`; final status counts: failed 3, succeeded 135, timeout 9
- Resource yoink status: failed 3, not_attempted 1, not_attempted_github 41, succeeded 135, timeout 9
- Taxonomy: 6 kinds, 19 tags in use (47 defined in `taxonomy.yaml`)
- Note: a retry pass with a 420s timeout was run over the 18 hosts that failed or timed out on the first pass. It recovered 6 of them and was stopped after 13 of the 18 had finished; the 5 not retried (koshish.dev, rive.app, scrolltide.co, shadergradient.co, unicorn.studio) keep their first-pass timeout status. See `yoink_manifest.json`.

## Layout
| Path | Contents |
|---|---|
| `AGENTS.md` | How coding/design agents should retrieve context |
| `index.jsonl` | One compact JSON record per curated item (id, title, kind, tags, paths) |
| `taxonomy.yaml` | Controlled values for `kind`, `tags`, `relevance` |
| `items/` | One Markdown note per curated liked post: YAML frontmatter, summary, verbatim original text, links to resources and yoink extracts |
| `resources/` | One Markdown page per deduplicated resource (website host, or one GitHub repo as `github-<owner>-<repo>`): URLs, yoink status, token digest, component inventory, screenshot, mentioning items |
| `yoink/<slug>/` | Slim yoink outputs: `tokens.json`, `components.json`, `blueprint.json`, `desktop.png` (1440x900), `meta.json` |
| `yoink_manifest.json` | Per-host yoink attempt record (status, duration, error, retry info) |
| `raw/x_likes/` | Raw X API pages and `sync_state.json` |
| `sites.jsonl` | One row per website host (X-like seeds, plus Awwwards or manual ingests) |
| `api/` | Mac mini HTTP API, MCP tools, and the yoink worker |
| `lib/wunderkammer/` | Catalogue index, ingest, Awwwards adapter, `libraryd`, and `yoinkd` |
| `scripts/` | `build_index.py`, `validate_repo.py`, `reindex_sqlite.py`, `ingest_yoink.py`, `libraryd.py`, `yoinkd.py`, `sync_ingest_branch.py` |
| `web/` | Static cabinet browser. Production deploys to Cloudflare Workers at `https://wunderkammer.dedededaemon.dev/` (see `web/README.md`). |

## Kind mix
- inspiration: 46
- showcase: 39
- resource-list: 23
- agent-skill: 13
- tool: 9
- technique: 8

## Selection
- Every post triaged as **core** UI/UX content is included (133).
- A **borderline** post is included only if it links to an external non-X site other than apps.apple.com (5 posts: marked.dev, google/fonts, an 18-repo animation list, five-scenes-in-code, area.tech/openai). Borderline items are weaker signal.
- X returned some truncated GitHub links in one post (@Ethanm876). Where exactly one full URL elsewhere in the fetched likes extends the truncated one, the full URL is used and the item notes the repair.

## Syncing new likes
1. Fetch newer likes with the X API (`getUsersLikedPosts`) and stop when you reach `newest_liked_post_id` in `raw/x_likes/sync_state.json`; older history continues from `last_pagination_token`.
2. Triage new posts, add item notes under `items/`, resource pages under `resources/`.
3. Run `youwenshao/yoink` (capture -> normalize -> distill) on new live hosts and keep the slim artifacts under `yoink/<slug>/`.
4. Run `python3 scripts/build_index.py` and `python3 scripts/validate_repo.py`.

## Validation
`python3 scripts/validate_repo.py` checks JSONL syntax and required fields, YAML frontmatter, taxonomy membership, index/file consistency, `sites.jsonl`, referenced paths, every relative Markdown link and image, JSON validity of yoink artifacts and raw pages, optional section lifts, and git cleanliness. It needs PyYAML (`pip install pyyaml`). Rebuild the local search database with `python3 scripts/reindex_sqlite.py`. Run the tests with `python3 -m unittest discover -s tests -v`.

## Pushing to GitHub
This repository lives at `https://github.com/youwenshao/wunderkammer` (`main`).

```bash
cd /workspace/x-uiux-curation/repo
git remote add origin git@github.com:<you>/<repo>.git
git push -u origin main
```

Do not force-push over a non-empty remote.
