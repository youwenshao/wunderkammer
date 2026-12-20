"""Minimal valid catalogue fixture for ingest and service tests."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 1x1 lossy WebP
WEBP_1X1 = bytes.fromhex(
    "524946461a0000005745425056503820"
    "0e0000003001009d012a010001000100"
    "020034112500"
)


def write_slim_yoink(directory: Path, url: str = "https://example.test/") -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "tokens.json").write_text(
        json.dumps({"sourceUrl": url, "palette": {"themePolarity": "light", "tokens": [{"role": "surface.canvas"}]}}),
        encoding="utf-8",
    )
    (directory / "components.json").write_text(json.dumps({"components": []}), encoding="utf-8")
    (directory / "blueprint.json").write_text(
        json.dumps(
            {
                "url": url,
                "bands": [
                    {"id": "band-1", "role": "hero", "layoutKind": "stack", "rect": {"height": 900}},
                    {"id": "band-2", "role": "footer", "layoutKind": "stack", "rect": {"height": 240}},
                ],
            }
        ),
        encoding="utf-8",
    )
    (directory / "meta.json").write_text(json.dumps({"status": "succeeded", "url": url}), encoding="utf-8")
    (directory / "desktop.png").write_bytes(b"\x89PNG\r\n\x1a\n")


def write_lift_output(directory: Path, url: str = "https://example.test/") -> None:
    write_slim_yoink(directory, url)
    sections = directory / "sections"
    sections.mkdir()
    (sections / "band-1.tsx").write_text(
        "export function Hero(){return <section className=\"grid gap-6\"><h1>Primary Block</h1></section>}\n",
        encoding="utf-8",
    )
    (sections / "band-1.json").write_text(json.dumps({"id": "band-1", "role": "hero"}), encoding="utf-8")
    (sections / "band-1.webp").write_bytes(WEBP_1X1)
    (directory / "fonts.json").write_text(json.dumps({"fonts": [{"family": "Aeonik", "weight": "400"}]}), encoding="utf-8")
    (directory / "libraries.json").write_text(json.dumps({"libraries": ["gsap"]}), encoding="utf-8")
    (directory / "narrative.json").write_text(json.dumps({"voice": ["editorial"], "arc": ["hero", "footer"]}), encoding="utf-8")


def make_repo(tmp: Path) -> Path:
    root = tmp / "repo"
    (root / "items").mkdir(parents=True)
    (root / "resources").mkdir()
    (root / "yoink" / "example-test").mkdir(parents=True)
    (root / "scripts").mkdir()
    (root / "raw").mkdir()
    shutil.copy(ROOT / "scripts" / "validate_repo.py", root / "scripts" / "validate_repo.py")
    (root / "taxonomy.yaml").write_text(
        "kinds: [showcase]\ntags: [web-design]\nrelevance: [core]\n",
        encoding="utf-8",
    )
    item = root / "items" / "sample.md"
    item.write_text(
        """---
id: "x-1"
title: "Sample"
kind: "showcase"
tags: ["web-design"]
relevance: "core"
author: "tester"
posted_at: "2026-01-01T00:00:00.000Z"
post_url: "https://x.com/tester/status/1"
external_urls: []
resource_slugs: ["example-test"]
yoink_paths: ["yoink/example-test/tokens.json"]
---

# Sample

## Original text

hello catalogue
""",
        encoding="utf-8",
    )
    (root / "index.jsonl").write_text(
        json.dumps(
            {
                "id": "x-1",
                "title": "Sample",
                "kind": "showcase",
                "tags": ["web-design"],
                "relevance": "core",
                "author": "tester",
                "posted_at": "2026-01-01T00:00:00.000Z",
                "post_url": "https://x.com/tester/status/1",
                "external_urls": [],
                "resource_slugs": ["example-test"],
                "item_path": "items/sample.md",
                "yoink_paths": ["yoink/example-test/tokens.json"],
                "summary": "hello catalogue",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    write_slim_yoink(root / "yoink" / "example-test")
    (root / "resources" / "example-test.md").write_text(
        """---
slug: "example-test"
host: "example.test"
urls:
  - "https://example.test/"
mention_count: 1
yoink_status: "succeeded"
yoink_url: "https://example.test/"
yoink_slug: "example-test"
---

# example.test

## Mentioned by

- [x-1](../items/sample.md)
""",
        encoding="utf-8",
    )
    (root / "sites.jsonl").write_text(
        json.dumps(
            {
                "slug": "example-test",
                "title": "example.test",
                "live_url": "https://example.test/",
                "source": "x-like",
                "awwwards_url": None,
                "awards": [],
                "categories": [],
                "awwwards_tags": [],
                "technologies": [],
                "colors": [],
                "fonts": [],
                "score": None,
                "awarded_on": None,
                "resource_path": "resources/example-test.md",
                "yoink_paths": [
                    "yoink/example-test/tokens.json",
                    "yoink/example-test/components.json",
                    "yoink/example-test/blueprint.json",
                    "yoink/example-test/meta.json",
                    "yoink/example-test/desktop.png",
                ],
                "summary": "example fixture",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (root / "yoink_manifest.json").write_text("[]\n", encoding="utf-8")
    return root
