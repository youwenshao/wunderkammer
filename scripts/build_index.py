#!/usr/bin/env python3
"""Rebuild index.jsonl from items/*.md frontmatter (keeps summaries from existing index when present)."""
import json
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
old = {}
idx = ROOT / 'index.jsonl'
if idx.exists():
    for line in idx.read_text(encoding='utf-8').splitlines():
        if line.strip():
            r = json.loads(line); old[r['id']] = r
rows = []
for f in sorted((ROOT / 'items').glob('*.md')):
    s = f.read_text(encoding='utf-8')
    fm = yaml.safe_load(s[4:s.find('\n---', 4)])
    prev = old.get(fm['id'], {})
    rows.append({
        'id': fm['id'], 'title': fm['title'], 'kind': fm['kind'], 'tags': fm.get('tags', []),
        'relevance': fm['relevance'], 'author': fm['author'], 'posted_at': fm['posted_at'],
        'post_url': fm['post_url'], 'external_urls': fm.get('external_urls', []),
        'resource_slugs': fm.get('resource_slugs', []), 'item_path': 'items/' + f.name,
        'yoink_paths': fm.get('yoink_paths', []),
        'summary': prev.get('summary') or fm['title'],
    })
order = {r['id']: i for i, r in enumerate(old.values())}
rows.sort(key=lambda r: order.get(r['id'], len(order)))
idx.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
print('wrote %d rows to index.jsonl' % len(rows))
