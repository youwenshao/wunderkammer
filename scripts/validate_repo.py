#!/usr/bin/env python3
"""Validate the curated UI/UX library repo."""
import json, re, subprocess, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
if len(sys.argv) > 1 and sys.argv[1] == '--root' and len(sys.argv) > 2:
    ROOT = Path(sys.argv[2]).resolve()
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
        aw = fm.get('awwwards')
        if aw is not None:
            if not isinstance(aw, dict):
                err('resources/%s awwwards must be a mapping' % f.name)
            else:
                for key in ('page_url', 'live_url'):
                    if key in aw and aw[key] is not None and not isinstance(aw[key], str):
                        err('resources/%s awwwards.%s must be a string' % (f.name, key))
                for key in ('awards', 'categories', 'tags', 'technologies', 'colors', 'fonts'):
                    if key in aw and not isinstance(aw[key], list):
                        err('resources/%s awwwards.%s must be a list' % (f.name, key))
        narrative = fm.get('narrative')
        if narrative is not None:
            if not isinstance(narrative, dict):
                err('resources/%s narrative must be a mapping' % f.name)
            else:
                for key in ('voice', 'arc'):
                    if key in narrative and not isinstance(narrative[key], list):
                        err('resources/%s narrative.%s must be a list' % (f.name, key))
    except Exception as e:
        err('resources/%s frontmatter: %s' % (f.name, e))

BAND = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')
for d in sorted((ROOT / 'yoink').iterdir()):
    if not d.is_dir(): continue
    for nm in ('tokens.json', 'components.json', 'blueprint.json', 'meta.json'):
        p = d / nm
        if not p.is_file(): err('yoink/%s missing %s' % (d.name, nm)); continue
        try: json.loads(p.read_text())
        except Exception as e: err('yoink/%s/%s invalid JSON: %s' % (d.name, nm, e))
    if not (d / 'desktop.png').is_file(): err('yoink/%s missing desktop.png' % d.name)
    for nm in ('fonts.json', 'libraries.json', 'narrative.json'):
        p = d / nm
        if not p.is_file(): continue
        try:
            payload = json.loads(p.read_text())
        except Exception as e:
            err('yoink/%s/%s invalid JSON: %s' % (d.name, nm, e)); continue
        if not isinstance(payload, (dict, list)):
            err('yoink/%s/%s must be a JSON object or array' % (d.name, nm))
    sections = d / 'sections'
    if sections.exists():
        if not sections.is_dir():
            err('yoink/%s/sections is not a directory' % d.name)
        else:
            stems = {}
            for child in sorted(sections.iterdir()):
                if not child.is_file():
                    err('yoink/%s/sections/%s is not a file' % (d.name, child.name)); continue
                if child.suffix not in ('.tsx', '.json', '.webp') or not BAND.match(child.stem):
                    err('yoink/%s/sections/%s unexpected name' % (d.name, child.name)); continue
                stems.setdefault(child.stem, set()).add(child.suffix)
                if child.suffix == '.json':
                    try:
                        payload = json.loads(child.read_text())
                    except Exception as e:
                        err('yoink/%s/sections/%s invalid JSON: %s' % (d.name, child.name, e)); continue
                    if not isinstance(payload, dict):
                        err('yoink/%s/sections/%s must be a JSON object' % (d.name, child.name))
                elif child.suffix == '.tsx':
                    text = child.read_text(encoding='utf-8')
                    if not text.strip():
                        err('yoink/%s/sections/%s is empty' % (d.name, child.name))
                    if 'data:image' in text or 'data:font' in text or 'data:application' in text:
                        err('yoink/%s/sections/%s contains embedded asset bytes' % (d.name, child.name))
                elif child.suffix == '.webp':
                    raw = child.read_bytes()
                    if len(raw) < 12 or raw[:4] != b'RIFF' or raw[8:12] != b'WEBP':
                        err('yoink/%s/sections/%s is not a WebP file' % (d.name, child.name))
            for stem, suffixes in stems.items():
                missing = {'.tsx', '.json', '.webp'} - suffixes
                if missing:
                    err('yoink/%s/sections/%s missing %s' % (d.name, stem, ', '.join(sorted(missing))))

sites_path = ROOT / 'sites.jsonl'
site_slugs = set()
site_count = 0
if not sites_path.is_file():
    err('sites.jsonl missing')
else:
    for n, line in enumerate(sites_path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip(): continue
        try:
            row = json.loads(line)
        except Exception as e:
            err('sites.jsonl:%d invalid JSON: %s' % (n, e)); continue
        site_count += 1
        for key in ('slug','title','live_url','source','awwwards_url','awards','categories','awwwards_tags','technologies','colors','fonts','score','awarded_on','resource_path','yoink_paths','summary'):
            if key not in row: err('sites.jsonl row %s missing %s' % (row.get('slug'), key))
        slug = row.get('slug')
        if slug in site_slugs: err('duplicate site slug %s' % slug)
        site_slugs.add(slug)
        if row.get('source') not in ('x-like', 'awwwards', 'manual'):
            err('sites.jsonl %s source %s' % (slug, row.get('source')))
        for key in ('awards', 'categories', 'awwwards_tags', 'technologies', 'colors', 'fonts', 'yoink_paths'):
            if key in row and not isinstance(row.get(key), list):
                err('sites.jsonl %s %s must be a list' % (slug, key))
        rp = ROOT / row.get('resource_path', '')
        if not rp.is_file(): err('sites.jsonl %s missing resource %s' % (slug, row.get('resource_path')))
        for pth in row.get('yoink_paths') or []:
            if not (ROOT / pth).is_file(): err('sites.jsonl %s missing yoink path %s' % (slug, pth))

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

print('items indexed: %d, item files: %d, resources: %d, sites: %d, yoink dirs: %d, relative links checked: %d' % (len(rows), len(item_files), len(res_files), site_count, len([d for d in (ROOT/'yoink').iterdir() if d.is_dir()]), checked))
for n in notes: print(n)
if errors:
    print('FAILED: %d error(s)' % len(errors))
    for e in errors[:100]: print(' -', e)
    sys.exit(1)
print('OK: all checks passed')
