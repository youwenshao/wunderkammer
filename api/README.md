# Mac mini catalogue API, MCP, and yoink worker

`libraryd` serves the read-only HTTP API and the MCP tools. `yoinkd` runs one Chrome `yoink lift-section` job at a time, writes the result into the local catalogue, and rebuilds SQLite immediately. GitHub `main` stays fast-forward. Catalogue commits go to the `ingest/awwwards` branch.

The specification is in [SPEC.md](SPEC.md).

## What runs where

- Mac mini M6: `libraryd`, `yoinkd`, Awwwards discovery, and Chrome.
- Local coding agents on the tailnet call MCP over Tailscale with a bearer token.
- Cloud agents read the merged git checkout. They enqueue a yoink only when they can reach the Mac mini (`POST /v1/jobs` or MCP `yoink_reference`). They do not run Chrome, and they do not fetch Awwwards from a datacenter IP.

## Setup on the Mac mini

```bash
git clone https://github.com/youwenshao/wunderkammer.git ~/src/wunderkammer
cd ~/src/wunderkammer
python3 -m pip install pyyaml
python3 scripts/reindex_sqlite.py

# Bind to the Tailscale address, not 0.0.0.0.
export LIBRARYD_HOST="$(tailscale ip -4)"
export LIBRARYD_PORT=8787
export LIBRARYD_TOKEN="$(openssl rand -hex 24)"
export YOINK_BIN="$HOME/src/yoink/dist/cli.js"   # or a yoink wrapper on PATH
export YOINK_DAILY_CAP=40
export YOINK_IR_DIR="$HOME/.local/share/wunderkammer/yoink-jobs"

python3 scripts/libraryd.py
python3 scripts/yoinkd.py
```

`libraryd` refuses a non-loopback bind when `LIBRARYD_TOKEN` is empty. `/health` stays reachable without the token so launchd can probe it. Every other route requires `Authorization: Bearer $LIBRARYD_TOKEN`.

Keep `YOINK_IR_DIR` outside the git checkout. Capture intermediates are not catalogue files.

## MCP client

Point the client at `http://<mac-mini-tailscale-ip>:8787/mcp` and send the bearer token.

Tools: `search_references`, `get_reference`, `get_section`, `get_tokens`, `get_taxonomy`, `yoink_reference`, `get_yoink_job`.

`yoink_reference` returns a job id immediately. If the client sends `_meta.progressToken`, the same call stays open as server-sent events and emits `notifications/progress` until the job is `ready` or `failed`. Otherwise poll `get_yoink_job`.

A cache hit (`freshness=reuse` and the live URL is already yoinked) returns `{status: "ready", slug}` and does not start Chrome.

## Cloud agents

1. Search and read from the git checkout (`sites.jsonl`, `resources/`, `yoink/`).
2. To request a new lift, call the Mac mini only if Tailscale and the bearer token are available:
   `POST /v1/jobs` with `{"url":"https://example.com/","bands":["hero"],"freshness":"reuse","tech_tags":["GSAP"]}`.
3. If the Mac mini is unreachable, do not scrape Awwwards and do not start Chrome. Leave the job for a tailnet agent.

## Persist to GitHub

After one or more successful ingests:

```bash
python3 scripts/sync_ingest_branch.py
python3 scripts/sync_ingest_branch.py --push
```

The helper switches from `main` onto `ingest/awwwards`, commits `yoink/`, `resources/`, and `sites.jsonl`, and pushes only that branch. Open a pull request from `ingest/awwwards` into `main`. Do not commit those files on `main` directly.

## yoink CLI contract

`yoinkd` invokes:

```bash
yoink lift-section <url> --out <dir> --bands hero,footer --slim-wunderkammer
```

`yoinkd` always passes `--slim-wunderkammer` so the five slim files are written next to `sections/`, `fonts.json`, and `libraries.json`. When the job or catalogue metadata has Awwwards technology tags, it also passes `--tech-tags GSAP,Lottie`. `--slim-wunderkammer` stays off by default in `yoink` itself.

The output directory must contain the five slim files (`tokens.json`, `components.json`, `blueprint.json`, `meta.json`, `desktop.png`) and may contain `sections/<band-id>.tsx`, `.json`, and `.webp`, plus `fonts.json`, `libraries.json`, and `narrative.json`. Lifted TSX uses neutralized placeholder copy and no embedded asset bytes.
