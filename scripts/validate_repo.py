#!/usr/bin/env python3
"""Validate the curated UI/UX library repo."""
import json, re, subprocess, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
errors, notes = [], []
def err(m): errors.append(m)

def frontmatter(path):
    s = path.read_text(encoding='utf-8')
    if not s.startswith('---\n'):
        raise ValueError('no frontmatter')
    end = s.find('\n---', 4)
    if end < 0:
        raise ValueError('unterminated frontmatter')
    fm = yaml.safe_load(s[4:end])
    if not isinstance(fm, dict):
        raise ValueError('frontmatter is not a mapping')
    return fm, s

tax = yaml.safe_load((ROOT / 'taxonomy.yaml').read_text())
kinds, tags_ok = set(tax['kinds']), set(tax['tags'])

rows = []
for n, line in enumerate((ROOT / 'index.jsonl').read_text(encoding='utf-8').splitlines(), 1):
    if not line.strip(): continue
    try:
        rows.append(json.loads(line))
    except Exception as e:
        err('index.jsonl:%d invalid JSON: %s' % (n, e))
REQ = ['id','title','kind','tags','relevance','author','posted_at','post_url','external_urls','resource_slugs','item_path','yoink_paths','summary']
ids = set()
for r in rows:
    for k in REQ:
        if k not in r: err('index row %s missing %s' % (r.get('id'), k))
    if r.get('id') in ids: err('duplicate id %s' % r.get('id'))
    ids.add(r.get('id'))
    if r.get('kind') not in kinds: err('%s kind %s not in taxonomy' % (r.get('id'), r.get('kind')))
    for t in r.get('tags', []):
        if t not in tags_ok: err('%s tag %s not in taxonomy' % (r.get('id'), t))
    if r.get('relevance') not in tax['relevance']: err('%s relevance' % r.get('id'))
    ip = ROOT / r.get('item_path', '')
    if not ip.is_file(): err('%s missing item %s' % (r.get('id'), r.get('item_path'))); continue
    for s in r.get('resource_slugs', []):
        if not (ROOT / 'resources' / (s + '.md')).is_file(): err('%s missing resource %s' % (r.get('id'), s))
    for p in r.get('yoink_paths', []):
        if not (ROOT / p).is_file(): err('%s missing yoink path %s' % (r.get('id'), p))

item_files = sorted((ROOT / 'items').glob('*.md'))
if len(item_files) != len(rows): err('items/ has %d files, index has %d rows' % (len(item_files), len(rows)))
indexed = {r.get('item_path') for r in rows}
for f in item_files:
    rel = 'items/' + f.name
    if rel not in indexed: err('orphan item not in index: ' + rel)
    try:
        fm, _ = frontmatter(f)
    except Exception as e:
        err('%s frontmatter: %s' % (rel, e)); continue
    if fm.get('id') not in ids: err('%s id not in index' % rel)

res_files = sorted((ROOT / 'resources').glob('*.md'))
for f in res_files:
    try:
        fm, _ = frontmatter(f)
        if fm.get('slug') != f.stem: err('resources/%s slug mismatch' % f.name)
        ys = fm.get('yoink_slug')
        if ys and not (ROOT / 'yoink' / ys / 'tokens.json').is_file(): err('resources/%s yoink_slug missing' % f.name)
    except Exception as e:
        err('resources/%s frontmatter: %s' % (f.name, e))

for d in sorted((ROOT / 'yoink').iterdir()):
    if not d.is_dir(): continue
    for nm in ('tokens.json', 'components.json', 'blueprint.json', 'meta.json'):
        p = d / nm
        if not p.is_file(): err('yoink/%s missing %s' % (d.name, nm)); continue
        try: json.loads(p.read_text())
        except Exception as e: err('yoink/%s/%s invalid JSON: %s' % (d.name, nm, e))
    if not (d / 'desktop.png').is_file(): err('yoink/%s missing desktop.png' % d.name)

try:
    man = json.loads((ROOT / 'yoink_manifest.json').read_text())
    if not isinstance(man, list): err('yoink_manifest.json not a list')
except Exception as e:
    err('yoink_manifest.json invalid: %s' % e); man = []
for f in (ROOT / 'raw').rglob('*.json'):
    try: json.loads(f.read_text())
    except Exception as e: err('%s invalid JSON: %s' % (f.relative_to(ROOT), e))

LINK = re.compile(r'!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
checked = 0
SKIP_DIRS = {'.git', 'node_modules', 'dist'}
for f in list(ROOT.rglob('*.md')):
    if any(part in SKIP_DIRS for part in f.parts): continue
    text = f.read_text(encoding='utf-8')
    body = re.sub(r'````.*?````', '', text, flags=re.S)
    body = re.sub(r'```.*?```', '', body, flags=re.S)
    for target in LINK.findall(body):
        if re.match(r'^[a-z]+:', target) or target.startswith('#'): continue
        tgt = target.split('#')[0]
        p = (f.parent / tgt).resolve()
        checked += 1
        if not p.exists(): err('broken link in %s -> %s' % (f.relative_to(ROOT), target))

try:
    g = subprocess.run(['git', '-C', str(ROOT), 'status', '--porcelain'], capture_output=True, text=True)
    if g.returncode != 0:
        notes.append('git: not a repository')
    elif g.stdout.strip():
        notes.append('git: uncommitted changes:\n' + g.stdout.strip())
    else:
        notes.append('git: clean')
except FileNotFoundError:
    notes.append('git not installed')

print('items indexed: %d, item files: %d, resources: %d, yoink dirs: %d, relative links checked: %d' % (len(rows), len(item_files), len(res_files), len([d for d in (ROOT/'yoink').iterdir() if d.is_dir()]), checked))
for n in notes: print(n)
if errors:
    print('FAILED: %d error(s)' % len(errors))
    for e in errors[:100]: print(' -', e)
    sys.exit(1)
print('OK: all checks passed')
