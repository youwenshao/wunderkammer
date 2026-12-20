import type { Filters, Post, Resource, ViewName } from "./types";

export function asset(src: string | null): string | null {
  if (!src) return null;
  if (/^https?:\/\//.test(src)) return src;
  return `${import.meta.env.BASE_URL}${src}`;
}

export function safeHttpUrl(url: string): string | null {
  try {
    const parsed = new URL(url);
    if (parsed.protocol === "https:" || parsed.protocol === "http:") return parsed.toString();
  } catch {
    return null;
  }
  return null;
}

export function labelize(value: string): string {
  const text = value.replace(/-/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}

export function paperIndex(id: string): number {
  let hash = 0;
  for (let i = 0; i < id.length; i += 1) hash = (hash + id.charCodeAt(i) * (i + 1)) % 4;
  return hash;
}

export function norm(value: string): string {
  return value.toLowerCase().normalize("NFKD");
}

export function matchesQuery(haystack: string, query: string): boolean {
  const tokens = norm(query).split(/\s+/).filter(Boolean);
  return tokens.every((token) => haystack.includes(token));
}

export function postHaystack(post: Post): string {
  return norm(
    [
      post.title,
      post.summary,
      post.author,
      post.kind,
      post.relevance,
      post.tags.join(" "),
      post.postUrl,
      post.externalUrls.join(" "),
      post.resourceSlugs.join(" "),
      post.original,
      post.points.join(" "),
    ].join("\n"),
  );
}

export function resourceHaystack(resource: Resource, postsById: Map<string, Post>): string {
  const mentions = resource.mentionIds
    .map((id) => postsById.get(id))
    .filter((post): post is Post => Boolean(post));
  return norm(
    [
      resource.title,
      resource.host,
      resource.slug,
      resource.kind,
      resource.yoinkStatus,
      resource.urls.join(" "),
      resource.families.join(" "),
      resource.components.map((component) => component.category).join(" "),
      resource.palette.map((swatch) => `${swatch.role} ${swatch.hex}`).join(" "),
      mentions.map((post) => `${post.title} ${post.author}`).join("\n"),
    ].join("\n"),
  );
}

const POST_SORTS = new Set(["new", "old", "title", "author"]);
const SITE_SORTS = new Set(["cited", "name", "host"]);

export function parseLocation(search: string): Filters {
  const params = new URLSearchParams(search);
  const view: ViewName = params.get("view") === "sites" ? "sites" : "posts";
  return {
    view,
    q: params.get("q") ?? "",
    kind: params.get("kind") ?? "",
    tags: params.getAll("tag").filter(Boolean),
    relevance: params.get("rel") ?? "",
    yoink: params.get("yoink") ?? "",
    sort: params.get("sort") ?? "",
    type: params.get("type") ?? "",
    post: params.get("post"),
    site: params.get("site"),
  };
}

export function toSearch(filters: Filters): string {
  const params = new URLSearchParams();
  if (filters.view === "sites") params.set("view", "sites");
  if (filters.q) params.set("q", filters.q);
  if (filters.kind) params.set("kind", filters.kind);
  for (const tag of filters.tags) params.append("tag", tag);
  if (filters.relevance) params.set("rel", filters.relevance);
  if (filters.yoink === "yes" || filters.yoink === "no") params.set("yoink", filters.yoink);
  if (filters.view === "posts" && POST_SORTS.has(filters.sort) && filters.sort !== "new") params.set("sort", filters.sort);
  if (filters.view === "sites" && SITE_SORTS.has(filters.sort) && filters.sort !== "cited") params.set("sort", filters.sort);
  if (filters.type === "website" || filters.type === "github") params.set("type", filters.type);
  if (filters.post) params.set("post", filters.post);
  if (filters.site) params.set("site", filters.site);
  const value = params.toString();
  return value ? `?${value}` : "";
}

export function postSort(posts: Post[], sort: string): Post[] {
  const copy = [...posts];
  const byTitle = (a: Post, b: Post) => a.title.localeCompare(b.title, "en", { sensitivity: "base" });
  switch (sort) {
    case "old":
      copy.sort((a, b) => a.postedAt.localeCompare(b.postedAt) || byTitle(a, b));
      break;
    case "title":
      copy.sort(byTitle);
      break;
    case "author":
      copy.sort((a, b) => a.author.localeCompare(b.author, "en", { sensitivity: "base" }) || byTitle(a, b));
      break;
    case "new":
    default:
      copy.sort((a, b) => b.postedAt.localeCompare(a.postedAt) || byTitle(a, b));
      break;
  }
  return copy;
}

export function siteSort(resources: Resource[], sort: string): Resource[] {
  const copy = [...resources];
  const byTitle = (a: Resource, b: Resource) => a.title.localeCompare(b.title, "en", { sensitivity: "base" });
  switch (sort) {
    case "name":
      copy.sort(byTitle);
      break;
    case "host":
      copy.sort((a, b) => a.host.localeCompare(b.host, "en", { sensitivity: "base" }) || byTitle(a, b));
      break;
    case "cited":
    default:
      copy.sort((a, b) => b.mentionCount - a.mentionCount || byTitle(a, b));
      break;
  }
  return copy;
}

export function roleLabel(role: string): string {
  return role.replace(/\./g, " ");
}

export function styleLine(style: { family: string; size: number; weight: number; tracking: number } | null): string {
  if (!style) return "";
  const tracking = style.tracking === 0 ? "tracking 0" : `tracking ${style.tracking}px`;
  return [style.family, style.size ? `${style.size}px` : "", style.weight ? `weight ${style.weight}` : "", tracking]
    .filter(Boolean)
    .join(" · ");
}
