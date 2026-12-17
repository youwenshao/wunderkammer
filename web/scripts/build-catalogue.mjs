/**
 * Reads the catalogue at the repo root and writes static data + WebP thumbs
 * into web/public. If this folder is built without the repo beside it, an
 * existing public/data/catalogue.json is left as-is.
 */
import { promises as fs } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import YAML from "yaml";
import sharp from "sharp";

const webRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = path.resolve(webRoot, "..");
const publicDir = path.join(webRoot, "public");
const dataDir = path.join(publicDir, "data");
const thumbDir = path.join(publicDir, "thumbs");
const cataloguePath = path.join(dataDir, "catalogue.json");

const indexPath = path.join(repoRoot, "index.jsonl");

async function exists(p) {
  try {
    await fs.access(p);
    return true;
  } catch {
    return false;
  }
}

if (!(await exists(indexPath))) {
  if (await exists(cataloguePath)) {
    console.log("catalogue: repo index not beside web/, keeping existing public/data/catalogue.json");
    process.exit(0);
  }
  console.error("catalogue: missing index.jsonl and no existing catalogue.json");
  process.exit(1);
}

function splitFrontmatter(text) {
  if (!text.startsWith("---\n")) return [{}, text];
  const end = text.indexOf("\n---", 4);
  if (end < 0) return [{}, text];
  const fm = YAML.parse(text.slice(4, end)) ?? {};
  const body = text.slice(end + 4);
  return [fm && typeof fm === "object" ? fm : {}, body];
}

function sectionBody(md, prefix) {
  const lines = md.split("\n");
  let start = -1;
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].startsWith(`## ${prefix}`)) {
      start = i + 1;
      break;
    }
  }
  if (start < 0) return "";
  let end = lines.length;
  for (let i = start; i < lines.length; i++) {
    if (lines[i].startsWith("## ")) {
      end = i;
      break;
    }
  }
  return lines.slice(start, end).join("\n").trim();
}

function bulletPoints(section) {
  const points = [];
  for (const line of section.split("\n")) {
    const m = /^\s*(?:[-*]|\d+\.)\s+(.+)$/.exec(line);
    if (m) points.push(m[1].trim());
  }
  return points;
}

function originalText(md) {
  const fence = /````text\n([\s\S]*?)````/.exec(md) || /```text\n([\s\S]*?)```/.exec(md);
  return fence ? fence[1].trim() : "";
}

function normalizeHex(value) {
  if (typeof value !== "string") return null;
  let s = value.trim().toLowerCase();
  if (!s.startsWith("#")) return null;
  if (s.length === 4) {
    s = `#${s[1]}${s[1]}${s[2]}${s[2]}${s[3]}${s[3]}`;
  }
  if (s.length === 9) {
    const alpha = Number.parseInt(s.slice(7, 9), 16);
    if (Number.isNaN(alpha) || alpha < 230) return null;
    s = s.slice(0, 7);
  }
  return /^#[0-9a-f]{6}$/.test(s) ? s : null;
}

function pickPalette(tokens) {
  const list = Array.isArray(tokens?.palette?.tokens) ? tokens.palette.tokens : [];
  const byHex = new Map();
  for (const token of list) {
    const hex = normalizeHex(token?.hex);
    if (!hex) continue;
    const weight = Number(token.pixelWeight) || Number(token.usageCount) || 0;
    const prev = byHex.get(hex);
    if (!prev || weight > prev.weight) {
      byHex.set(hex, { role: String(token.role || "color"), hex, weight });
    }
  }
  const all = [...byHex.values()];
  const picked = [];
  const used = new Set();
  for (const role of ["surface.canvas", "text.primary", "brand.primary", "accent", "surface.elevated", "border.subtle"]) {
    const hit = all.find((token) => token.role === role && !used.has(token.hex));
    if (hit) {
      picked.push(hit);
      used.add(hit.hex);
    }
  }
  all.sort((a, b) => b.weight - a.weight);
  for (const token of all) {
    if (picked.length >= 6) break;
    if (used.has(token.hex)) continue;
    picked.push(token);
    used.add(token.hex);
  }
  return picked.slice(0, 6).map(({ role, hex }) => ({ role, hex }));
}

function slimStyle(style) {
  if (!style) return null;
  return {
    role: style.role,
    family: style.fontFamily || "",
    size: Number(style.fontSizePx) || 0,
    weight: Number(style.fontWeight) || 400,
    tracking: Number(style.letterSpacingPx) || 0,
    lineHeight: Number(style.lineHeightRatio) || 1.4,
  };
}

function typeOf(tokens) {
  const typo = tokens?.typography || {};
  const families = Array.isArray(typo.fontFamilies?.detectedOriginals)
    ? typo.fontFamilies.detectedOriginals.filter((name) => typeof name === "string" && name.trim())
    : [];
  const styles = Array.isArray(typo.styles) ? typo.styles : [];
  const body = styles.find((style) => style.role === "body") || null;
  const display = styles.find((style) => style.role === "display") || styles.find((style) => style.role === "h1") || null;
  return { families, body: slimStyle(body), display: slimStyle(display) };
}

function componentHighlights(json) {
  const list = Array.isArray(json?.components) ? json.components : [];
  const byCat = new Map();
  for (const component of list) {
    const category = String(component.semanticCategory || component.name || "component");
    const count = Number(component.instanceCount) || 0;
    byCat.set(category, (byCat.get(category) || 0) + count);
  }
  return [...byCat.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([category, count]) => ({ category, count }));
}

function bandRoles(json) {
  const roles = [];
  for (const band of json?.bands || []) {
    if (band?.role && !roles.includes(band.role)) roles.push(String(band.role));
  }
  return roles.slice(0, 6);
}

async function readJson(file) {
  return JSON.parse(await fs.readFile(file, "utf8"));
}

function yoinkSlugFromPath(value) {
  const match = /^yoink\/([^/]+)\//.exec(value || "");
  return match ? match[1] : null;
}

async function loadXMedia() {
  const dirs = [path.join(repoRoot, "raw/x_likes/pages"), path.join(repoRoot, "raw/x_likes")];
  const map = new Map();
  const seenFiles = new Set();
  for (const dir of dirs) {
    if (!(await exists(dir))) continue;
    const entries = await fs.readdir(dir);
    for (const name of entries) {
      if (!/^page_.*\.json$/.test(name)) continue;
      const full = path.join(dir, name);
      if (seenFiles.has(full)) continue;
      seenFiles.add(full);
      const page = JSON.parse(await fs.readFile(full, "utf8"));
      const media = new Map();
      for (const item of page.includes?.media || []) {
        const src = item.type === "photo" ? item.url : item.preview_image_url || item.url;
        if (typeof src === "string" && src) media.set(item.media_key, { type: item.type, src });
      }
      for (const tweet of page.data || []) {
        const keys = tweet.attachments?.media_keys || [];
        const images = keys.map((key) => media.get(key)).filter(Boolean);
        if (images.length && tweet.id) map.set(String(tweet.id), images);
      }
    }
  }
  return map;
}

function mediaLabel(type) {
  if (type === "video") return "Video";
  if (type === "animated_gif") return "GIF";
  return null;
}

async function writeThumb(slug, pngPath) {
  const dest = path.join(thumbDir, `${slug}.webp`);
  const srcStat = await fs.stat(pngPath);
  if (await exists(dest)) {
    const destStat = await fs.stat(dest);
    if (destStat.mtimeMs >= srcStat.mtimeMs && destStat.size > 0) return destStat.size;
  }
  const buffer = await sharp(pngPath)
    .resize({ width: 800, withoutEnlargement: true })
    .webp({ quality: 68, effort: 4 })
    .toBuffer();
  await fs.writeFile(dest, buffer);
  return buffer.length;
}

async function mapPool(items, limit, fn) {
  const results = new Array(items.length);
  let cursor = 0;
  async function worker() {
    while (cursor < items.length) {
      const index = cursor;
      cursor += 1;
      results[index] = await fn(items[index], index);
    }
  }
  const workers = Array.from({ length: Math.min(limit, items.length) }, () => worker());
  await Promise.all(workers);
  return results;
}

const indexText = await fs.readFile(indexPath, "utf8");
const rows = indexText
  .split("\n")
  .map((line) => line.trim())
  .filter(Boolean)
  .map((line) => JSON.parse(line));

const xMedia = await loadXMedia();
await fs.mkdir(dataDir, { recursive: true });
await fs.mkdir(thumbDir, { recursive: true });

const thumbSlugs = new Set();
const thumbJobs = [];
for (const dirent of await fs.readdir(path.join(repoRoot, "yoink"), { withFileTypes: true })) {
  if (!dirent.isDirectory()) continue;
  const png = path.join(repoRoot, "yoink", dirent.name, "desktop.png");
  if (await exists(png)) {
    thumbSlugs.add(dirent.name);
    thumbJobs.push({ slug: dirent.name, png });
  }
}

const thumbBytes = (await mapPool(thumbJobs, 4, (job) => writeThumb(job.slug, job.png))).reduce((sum, n) => sum + n, 0);

const mentions = new Map();
for (const row of rows) {
  for (const slug of row.resource_slugs || []) {
    if (!mentions.has(slug)) mentions.set(slug, []);
    mentions.get(slug).push(row.id);
  }
}

const posts = [];
let yoinkCards = 0;
let xCards = 0;
let typeCards = 0;

for (const row of rows) {
  const itemPath = path.join(repoRoot, row.item_path);
  const raw = await fs.readFile(itemPath, "utf8");
  const [fm, body] = splitFrontmatter(raw);
  const points = bulletPoints(sectionBody(body, "Listed points"));
  const notes = sectionBody(body, "Notes").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  const mediaTypes = Array.isArray(fm.media_types) ? fm.media_types.map(String) : [];
  const yoinkSlugs = [];
  for (const value of row.yoink_paths || []) {
    const slug = yoinkSlugFromPath(value);
    if (slug && !yoinkSlugs.includes(slug)) yoinkSlugs.push(slug);
  }
  const tweetId = String(row.id || "").replace(/^x-/, "");
  const xImages = xMedia.get(tweetId) || [];
  const yoinkSlug = yoinkSlugs.find((slug) => thumbSlugs.has(slug)) || null;
  let media;
  if (yoinkSlug) {
    media = { kind: "yoink", src: `thumbs/${yoinkSlug}.webp`, label: null };
    yoinkCards += 1;
  } else if (xImages.length) {
    const preferred = xImages.find((image) => image.type === "photo") || xImages[0];
    media = { kind: "x", src: preferred.src, label: mediaLabel(preferred.type) };
    xCards += 1;
  } else {
    const label = mediaTypes.includes("video") ? "Video" : null;
    media = { kind: "none", src: null, label };
    typeCards += 1;
  }
  posts.push({
    id: row.id,
    title: row.title,
    kind: row.kind,
    tags: row.tags || [],
    relevance: row.relevance,
    author: row.author,
    postedAt: row.posted_at,
    postUrl: row.post_url,
    externalUrls: row.external_urls || [],
    resourceSlugs: row.resource_slugs || [],
    summary: row.summary || "",
    points,
    original: originalText(body),
    notes,
    yoinkSlugs,
    media,
  });
}

const resourceDir = path.join(repoRoot, "resources");
const resourceFiles = (await fs.readdir(resourceDir)).filter((name) => name.endsWith(".md")).sort();
const resources = [];

for (const file of resourceFiles) {
  const raw = await fs.readFile(path.join(resourceDir, file), "utf8");
  const [fm, body] = splitFrontmatter(raw);
  const slug = String(fm.slug || file.replace(/\.md$/, ""));
  const host = String(fm.host || "");
  const kind = host === "github.com" || slug.startsWith("github-") ? "github" : "website";
  const h1 = /^#\s+(.+)$/m.exec(body)?.[1]?.trim() || slug;
  const title = kind === "github" ? h1.replace(/^github\.com\//, "") : h1;
  const urls = Array.isArray(fm.urls) ? fm.urls.map(String) : [];
  const yoinkStatus = fm.yoink_status ? String(fm.yoink_status) : "not_attempted";
  let palette = [];
  let families = [];
  let typeBody = null;
  let display = null;
  let components = [];
  let bands = [];
  const yoinkDir = path.join(repoRoot, "yoink", slug);
  if (await exists(path.join(yoinkDir, "tokens.json"))) {
    const tokens = await readJson(path.join(yoinkDir, "tokens.json"));
    palette = pickPalette(tokens);
    const type = typeOf(tokens);
    families = type.families;
    typeBody = type.body;
    display = type.display;
  }
  if (await exists(path.join(yoinkDir, "components.json"))) {
    components = componentHighlights(await readJson(path.join(yoinkDir, "components.json")));
  }
  if (await exists(path.join(yoinkDir, "blueprint.json"))) {
    bands = bandRoles(await readJson(path.join(yoinkDir, "blueprint.json")));
  }
  const thumbnail = thumbSlugs.has(slug) ? `thumbs/${slug}.webp` : null;
  resources.push({
    slug,
    title,
    host,
    urls,
    kind,
    yoinkStatus,
    mentionCount: (mentions.get(slug) || []).length,
    mentionIds: mentions.get(slug) || [],
    thumbnail,
    palette,
    families,
    body: typeBody,
    display,
    components,
    bands,
  });
}

const websites = resources.filter((resource) => resource.kind === "website").length;
const github = resources.filter((resource) => resource.kind === "github").length;
const withThumb = resources.filter((resource) => resource.thumbnail).length;

const catalogue = {
  generatedAt: new Date().toISOString(),
  posts,
  resources,
};

await fs.writeFile(cataloguePath, JSON.stringify(catalogue));

const kept = new Set([...thumbSlugs].map((slug) => `${slug}.webp`));
for (const name of await fs.readdir(thumbDir)) {
  if (name.endsWith(".webp") && !kept.has(name)) await fs.unlink(path.join(thumbDir, name));
}

console.log(
  `catalogue: ${posts.length} posts (${yoinkCards} yoink, ${xCards} x media, ${typeCards} type cards), ${resources.length} resources (${websites} websites, ${github} github, ${withThumb} thumbs), ${(thumbBytes / 1024 / 1024).toFixed(1)} MB webp`,
);
