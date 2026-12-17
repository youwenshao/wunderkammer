import { useEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import type { Catalogue, Filters, ViewName } from "./types";
import {
  labelize,
  matchesQuery,
  parseLocation,
  postHaystack,
  postSort,
  resourceHaystack,
  siteSort,
  toSearch,
} from "./model";
import { PostCard, PostDrawer } from "./posts";
import { SiteCard, SiteDrawer } from "./sites";
import { Drawer } from "./drawer";

function MoonIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
      <path
        d="M10.5 1.5a6.5 6.5 0 1 0 4 11.2A6.5 6.5 0 0 1 10.5 1.5Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
      />
    </svg>
  );
}

function SunIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
      <circle cx="8" cy="8" r="2.4" fill="none" stroke="currentColor" strokeWidth="1.3" />
      <path
        d="M8 1.5v1.6M8 12.9v1.6M1.5 8h1.6M12.9 8h1.6M3.2 3.2l1.1 1.1M11.7 11.7l1.1 1.1M12.8 3.2l-1.1 1.1M4.3 11.7l-1.1 1.1"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
      />
    </svg>
  );
}

function readTheme(): "light" | "dark" {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

export function App() {
  const [theme, setTheme] = useState<"light" | "dark">(readTheme);
  const [data, setData] = useState<Catalogue | null>(null);
  const [error, setError] = useState(false);
  const [filters, setFilters] = useState<Filters>(() => parseLocation(window.location.search));
  const filtersRef = useRef(filters);
  filtersRef.current = filters;
  const [tagsOpen, setTagsOpen] = useState(false);
  const tagRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const stored = localStorage.getItem("wk-theme");
      if (stored === "light" || stored === "dark") return;
      const next = media.matches ? "dark" : "light";
      document.documentElement.dataset.theme = next;
      setTheme(next);
    };
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetch(`${import.meta.env.BASE_URL}data/catalogue.json`)
      .then((response) => {
        if (!response.ok) throw new Error(String(response.status));
        return response.json() as Promise<Catalogue>;
      })
      .then((catalogue) => {
        if (!cancelled) setData(catalogue);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onPop = () => {
      const next = parseLocation(window.location.search);
      filtersRef.current = next;
      setFilters(next);
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (!tagsOpen) return;
    function onPointer(event: MouseEvent) {
      if (!tagRef.current?.contains(event.target as Node)) setTagsOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setTagsOpen(false);
    }
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [tagsOpen]);

  function write(next: Filters, mode: "push" | "replace") {
    filtersRef.current = next;
    setFilters(next);
    const url = `${window.location.pathname}${toSearch(next)}`;
    const current = `${window.location.pathname}${window.location.search}`;
    if (url === current) return;
    const drawerOpen = Boolean(next.post || next.site);
    const state =
      mode === "push"
        ? { wkDrawer: drawerOpen }
        : { wkDrawer: Boolean(drawerOpen && window.history.state?.wkDrawer) };
    if (mode === "push") window.history.pushState(state, "", url);
    else window.history.replaceState(state, "", url);
  }

  function update(partial: Partial<Filters>, mode: "push" | "replace") {
    write({ ...filtersRef.current, ...partial }, mode);
  }

  function openFromGrid(partial: Partial<Filters>) {
    const inDrawer = Boolean(filtersRef.current.post || filtersRef.current.site);
    update(partial, inDrawer ? "replace" : "push");
  }

  function closeDrawer() {
    if (window.history.state?.wkDrawer) {
      window.history.back();
      return;
    }
    update({ post: null, site: null }, "replace");
  }

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("wk-theme", next);
    setTheme(next);
  }

  const postsById = useMemo(() => new Map((data?.posts ?? []).map((post) => [post.id, post])), [data]);
  const resourcesBySlug = useMemo(() => new Map((data?.resources ?? []).map((resource) => [resource.slug, resource])), [data]);

  const kinds = useMemo(() => {
    const counts = new Map<string, number>();
    for (const post of data?.posts ?? []) counts.set(post.kind, (counts.get(post.kind) || 0) + 1);
    return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }, [data]);

  const tags = useMemo(() => {
    const counts = new Map<string, number>();
    for (const post of data?.posts ?? []) {
      for (const tag of post.tags) counts.set(tag, (counts.get(tag) || 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }, [data]);

  const visiblePosts = useMemo(() => {
    if (!data) return [];
    const filtered = data.posts.filter((post) => {
      if (filters.kind && post.kind !== filters.kind) return false;
      if (filters.relevance && post.relevance !== filters.relevance) return false;
      if (filters.yoink === "yes" && post.yoinkSlugs.length === 0) return false;
      if (filters.yoink === "no" && post.yoinkSlugs.length > 0) return false;
      if (filters.tags.length > 0 && !filters.tags.every((tag) => post.tags.includes(tag))) return false;
      if (filters.q && !matchesQuery(postHaystack(post), filters.q)) return false;
      return true;
    });
    return postSort(filtered, filters.sort);
  }, [data, filters]);

  const visibleSites = useMemo(() => {
    if (!data) return [];
    const filtered = data.resources.filter((resource) => {
      if (filters.type && resource.kind !== filters.type) return false;
      if (filters.yoink === "yes" && resource.yoinkStatus !== "succeeded") return false;
      if (filters.yoink === "no" && resource.yoinkStatus === "succeeded") return false;
      if (filters.q && !matchesQuery(resourceHaystack(resource, postsById), filters.q)) return false;
      return true;
    });
    return siteSort(filtered, filters.sort);
  }, [data, filters, postsById]);

  useEffect(() => {
    const post = filters.post ? postsById.get(filters.post) : undefined;
    const site = !post && filters.site ? resourcesBySlug.get(filters.site) : undefined;
    const record = post?.title || site?.title;
    document.title = record ? `${record} — Wunderkammer` : "Wunderkammer";
  }, [filters.post, filters.site, postsById, resourcesBySlug]);

  const openPost = filters.post ? postsById.get(filters.post) : undefined;
  const openSite = !openPost && filters.site ? resourcesBySlug.get(filters.site) : undefined;
  const missingRecord = data && ((filters.post && !openPost) || (!openPost && filters.site && !openSite));

  const websiteCount = data?.resources.filter((resource) => resource.kind === "website").length ?? 0;
  const githubCount = data?.resources.filter((resource) => resource.kind === "github").length ?? 0;
  const seal = filters.view === "sites" ? String(data?.resources.length ?? "") : String(data?.posts.length ?? "");
  const sortValue =
    filters.view === "sites"
      ? filters.sort === "name" || filters.sort === "host"
        ? filters.sort
        : "cited"
      : filters.sort === "old" || filters.sort === "title" || filters.sort === "author"
        ? filters.sort
        : "new";

  const filtersActive = Boolean(
    filters.q || filters.kind || filters.tags.length || filters.relevance || filters.yoink || filters.type,
  );

  function setView(view: ViewName) {
    if (filtersRef.current.view === view && !filtersRef.current.post && !filtersRef.current.site) return;
    update({ view, post: null, site: null }, "push");
  }

  function onKindKey(event: ReactKeyboardEvent<HTMLDivElement>) {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    const order = ["", ...kinds.map(([kind]) => kind)];
    const index = Math.max(0, order.indexOf(filters.kind));
    const delta = event.key === "ArrowRight" ? 1 : -1;
    const next = order[(index + delta + order.length) % order.length] ?? "";
    event.preventDefault();
    update({ kind: next }, "replace");
    window.requestAnimationFrame(() => {
      document.querySelector<HTMLButtonElement>(`[data-kind="${CSS.escape(next)}"]`)?.focus();
    });
  }

  const shown = filters.view === "posts" ? visiblePosts.length : visibleSites.length;
  const total = filters.view === "posts" ? (data?.posts.length ?? 0) : (data?.resources.length ?? 0);

  return (
    <>
      <a className="skip" href="#catalogue">
        Skip to catalogue
      </a>
      <header className="top">
        <div className="wrap top-inner">
          <div className="mast">
            <div className="brand">
              {seal ? (
                <div className="seal" aria-hidden="true">
                  <span>{seal}</span>
                </div>
              ) : null}
              <div>
                <h1 className="wordmark">Wunderkammer</h1>
                <p className="deck">A cabinet of interface curiosities.</p>
              </div>
            </div>
            <div className="mast-tools">
              <nav className="views" aria-label="Catalogue">
                <button
                  type="button"
                  className="view-link"
                  aria-current={filters.view === "posts" ? "page" : undefined}
                  onClick={() => setView("posts")}
                >
                  Posts
                </button>
                <button
                  type="button"
                  className="view-link"
                  aria-current={filters.view === "sites" ? "page" : undefined}
                  onClick={() => setView("sites")}
                >
                  Sites & repos
                </button>
              </nav>
              <button
                type="button"
                className="icon-btn"
                onClick={toggleTheme}
                aria-label={theme === "dark" ? "Switch to light catalogue" : "Switch to dark catalogue"}
              >
                {theme === "dark" ? <SunIcon /> : <MoonIcon />}
              </button>
            </div>
          </div>
          <div className="tools">
            <div className="search">
              <input
                type="search"
                value={filters.q}
                placeholder={
                  filters.view === "posts"
                    ? "Search titles, authors, tags, urls"
                    : "Search sites, type, posts"
                }
                aria-label="Search the catalogue"
                onChange={(event) => update({ q: event.target.value }, "replace")}
              />
              {filters.q ? (
                <button type="button" className="clear" aria-label="Clear search" onClick={() => update({ q: "" }, "replace")}>
                  ×
                </button>
              ) : null}
            </div>
            <select
                className="select"
                aria-label="Sort"
                value={sortValue}
                onChange={(event) => update({ sort: event.target.value }, "replace")}
              >
                {filters.view === "posts" ? (
                  <>
                    <option value="new">Newest</option>
                    <option value="old">Oldest</option>
                    <option value="title">Title</option>
                    <option value="author">Author</option>
                  </>
                ) : (
                  <>
                    <option value="cited">Most cited</option>
                    <option value="name">Name</option>
                    <option value="host">Host</option>
                  </>
                )}
              </select>
            <select
              className="select"
              aria-label="Yoink extract"
              value={filters.yoink}
              onChange={(event) => update({ yoink: event.target.value }, "replace")}
            >
              <option value="">Any extract</option>
              <option value="yes">With extract</option>
              <option value="no">Without extract</option>
            </select>
            {filters.view === "posts" ? (
              <select
                className="select"
                aria-label="Relevance"
                value={filters.relevance}
                onChange={(event) => update({ relevance: event.target.value }, "replace")}
              >
                <option value="">Any relevance</option>
                <option value="core">Core</option>
                <option value="borderline">Borderline</option>
              </select>
            ) : (
              <select
                className="select"
                aria-label="Type"
                value={filters.type}
                onChange={(event) => update({ type: event.target.value }, "replace")}
              >
                <option value="">Websites and repos</option>
                <option value="website">Websites</option>
                <option value="github">GitHub</option>
              </select>
            )}
            {filters.view === "posts" ? (
              <div className="tag-pop" ref={tagRef}>
                <button
                  type="button"
                  className="text-btn"
                  aria-expanded={tagsOpen}
                  aria-pressed={filters.tags.length > 0}
                  onClick={() => setTagsOpen((open) => !open)}
                >
                  Tags{filters.tags.length ? ` ${filters.tags.length}` : ""}
                </button>
                {tagsOpen ? (
                  <div className="tag-menu" role="group" aria-label="Tags">
                    {tags.map(([tag, count]) => (
                      <label key={tag}>
                        <input
                          type="checkbox"
                          checked={filters.tags.includes(tag)}
                          onChange={() => {
                            const next = filters.tags.includes(tag)
                              ? filters.tags.filter((item) => item !== tag)
                              : [...filters.tags, tag];
                            update({ tags: next }, "replace");
                          }}
                        />
                        <span>{labelize(tag)}</span>
                        <span className="tag-count">{count}</span>
                      </label>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}
            <p className="count" aria-live="polite">
              {data ? `${shown} of ${total}` : "Loading"}
            </p>
          </div>
          {filters.view === "posts" && kinds.length > 0 ? (
            <div className="kinds" role="radiogroup" aria-label="Kind" onKeyDown={onKindKey}>
              <button
                type="button"
                className="chip"
                role="radio"
                data-kind=""
                aria-checked={filters.kind === ""}
                onClick={() => update({ kind: "" }, "replace")}
              >
                All kinds
              </button>
              {kinds.map(([kind, count]) => (
                <button
                  key={kind}
                  type="button"
                  className="chip"
                  role="radio"
                  data-kind={kind}
                  aria-checked={filters.kind === kind}
                  onClick={() => update({ kind }, "replace")}
                >
                  {labelize(kind)} {count}
                </button>
              ))}
            </div>
          ) : null}
          {filters.tags.length > 0 && filters.view === "posts" ? (
            <div className="selected-tags">
              {filters.tags.map((tag) => (
                <button key={tag} type="button" className="chip" aria-pressed="true" onClick={() => {
                  update({ tags: filters.tags.filter((item) => item !== tag) }, "replace");
                }}>
                  {labelize(tag)} ×
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </header>
      <main className="wrap stage" id="catalogue">
        {!data && !error ? <p className="status">Opening the cabinet…</p> : null}
        {error ? (
          <p className="status">The catalogue file is missing. From web/, run npm run catalogue.</p>
        ) : null}
        {data && filters.view === "posts" ? (
          visiblePosts.length > 0 ? (
            <div className="grid">
              {visiblePosts.map((post) => (
                <PostCard key={post.id} post={post} onOpen={(id) => openFromGrid({ post: id, site: null })} />
              ))}
            </div>
          ) : (
            <div className="empty">
              <p>No posts match this shelf.</p>
              {filtersActive ? (
                <button
                  type="button"
                  className="text-btn"
                  onClick={() => update({ q: "", kind: "", tags: [], relevance: "", yoink: "" }, "replace")}
                >
                  Clear filters
                </button>
              ) : null}
            </div>
          )
        ) : null}
        {data && filters.view === "sites" ? (
          visibleSites.length > 0 ? (
            <div className="grid sites">
              {visibleSites.map((resource) => (
                <SiteCard
                  key={resource.slug}
                  resource={resource}
                  onOpen={(slug) => openFromGrid({ site: slug, post: null })}
                />
              ))}
            </div>
          ) : (
            <div className="empty">
              <p>No sites match this shelf.</p>
              {filtersActive ? (
                <button
                  type="button"
                  className="text-btn"
                  onClick={() => update({ q: "", type: "", yoink: "" }, "replace")}
                >
                  Clear filters
                </button>
              ) : null}
            </div>
          )
        ) : null}
        {data ? (
          <p className="colophon">
            {data.posts.length} curated posts · {websiteCount} websites · {githubCount} repositories. Extracts refresh
            when the catalogue is rebuilt.
          </p>
        ) : null}
      </main>
      {openPost && data ? (
        <PostDrawer
          key={openPost.id}
          post={openPost}
          resources={openPost.resourceSlugs
            .map((slug) => resourcesBySlug.get(slug))
            .filter((resource): resource is NonNullable<typeof resource> => Boolean(resource))}
          theme={theme}
          onClose={closeDrawer}
          onOpenSite={(slug) => openFromGrid({ site: slug, post: null })}
          onTag={(tag) => {
            update({ view: "posts", post: null, site: null, tags: [tag] }, "replace");
          }}
        />
      ) : null}
      {openSite && data ? (
        <SiteDrawer
          key={openSite.slug}
          resource={openSite}
          posts={openSite.mentionIds
            .map((id) => postsById.get(id))
            .filter((post): post is NonNullable<typeof post> => Boolean(post))}
          onClose={closeDrawer}
          onOpenPost={(id) => openFromGrid({ post: id, site: null })}
        />
      ) : null}
      {missingRecord ? (
        <Drawer label="Missing record" onClose={closeDrawer}>
          <h2 className="record-title">This record is not in the cabinet.</h2>
          <p className="quiet">The link does not match a curated post or resource.</p>
        </Drawer>
      ) : null}
    </>
  );
}
