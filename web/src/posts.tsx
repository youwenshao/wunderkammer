import { asset, formatDate, labelize, safeHttpUrl } from "./model";
import type { Post, Resource } from "./types";
import { Picture, Plate } from "./frames";
import { Drawer } from "./drawer";
import { XEmbed } from "./embed";

function postLines(post: Post): string {
  if (post.points[0]) return post.points[0];
  const title = post.title.replace(/\s+/g, " ").trim();
  const line = (post.original || post.summary)
    .split("\n")
    .map((part) => part.trim())
    .find((part) => part && part.replace(/\s+/g, " ") !== title);
  return line || post.title;
}

export function PostCard({ post, onOpen }: { post: Post; onOpen: (id: string) => void }) {
  const src = asset(post.media.src);
  const plate = (
    <Plate id={post.id} kicker={labelize(post.kind)} lines={postLines(post)} label={post.media.label} />
  );
  return (
    <button type="button" className="card" onClick={() => onOpen(post.id)}>
      {src ? <Picture src={src} label={post.media.label} fallback={plate} /> : plate}
      <span className="card-body">
        <span className="card-title">{post.title}</span>
        {post.summary ? <span className="card-summary">{post.summary}</span> : null}
        <span className="card-meta">
          <span>@{post.author}</span>
          <span>{formatDate(post.postedAt)}</span>
          <span>{labelize(post.kind)}</span>
          {post.relevance === "borderline" ? <span>Borderline</span> : null}
          {post.yoinkSlugs.length > 0 ? <span>Extract</span> : null}
        </span>
      </span>
    </button>
  );
}

export function PostDrawer({
  post,
  resources,
  theme,
  onClose,
  onOpenSite,
  onTag,
}: {
  post: Post;
  resources: Resource[];
  theme: "light" | "dark";
  onClose: () => void;
  onOpenSite: (slug: string) => void;
  onTag: (tag: string) => void;
}) {
  const postUrl = safeHttpUrl(post.postUrl);
  return (
    <Drawer label={post.title} onClose={onClose}>
      <p className="kicker">
        <span>{labelize(post.kind)}</span>
        <span>{post.relevance === "core" ? "Core" : "Borderline"}</span>
        <span>{formatDate(post.postedAt)}</span>
      </p>
      <h2 className="record-title">{post.title}</h2>
      <p className="quiet">
        @{post.author}
        {postUrl ? (
          <>
            {" · "}
            <a className="link" href={postUrl} target="_blank" rel="noreferrer">
              View on X
            </a>
          </>
        ) : null}
      </p>
      {post.points.length > 0 ? (
        <>
          <h3>Takeaways</h3>
          <ul className="takeaways">
            {post.points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </>
      ) : null}
      {post.original ? (
        <>
          <h3>Original post</h3>
          <p className="original">{post.original}</p>
        </>
      ) : null}
      {!post.points.length && !post.original && post.summary ? (
        <>
          <h3>Summary</h3>
          <p>{post.summary}</p>
        </>
      ) : null}
      {post.notes ? (
        <>
          <h3>Catalogue note</h3>
          <p>{post.notes}</p>
        </>
      ) : null}
      {post.tags.length > 0 ? (
        <div className="tag-row">
          {post.tags.map((tag) => (
            <button key={tag} type="button" className="chip" onClick={() => onTag(tag)}>
              {labelize(tag)}
            </button>
          ))}
        </div>
      ) : null}
      {post.externalUrls.length > 0 ? (
        <>
          <h3>Links</h3>
          <div className="stack">
            {post.externalUrls.map((url) => {
              const href = safeHttpUrl(url);
              return href ? (
                <a key={url} className="link" href={href} target="_blank" rel="noreferrer">
                  {href}
                </a>
              ) : null;
            })}
          </div>
        </>
      ) : null}
      {resources.length > 0 ? (
        <>
          <h3>Linked resources</h3>
          <div className="stack">
            {resources.map((resource) => (
              <button key={resource.slug} type="button" className="resource-link" onClick={() => onOpenSite(resource.slug)}>
                <ResourceMark resource={resource} />
                <span className="resource-copy">
                  <strong>{resource.title}</strong>
                  <span className="quiet">{resource.host}</span>
                </span>
              </button>
            ))}
          </div>
        </>
      ) : null}
      {postUrl ? (
        <>
          <h3>Post</h3>
          <XEmbed url={postUrl} theme={theme} />
        </>
      ) : null}
    </Drawer>
  );
}

function ResourceMark({ resource }: { resource: Resource }) {
  const thumb = asset(resource.thumbnail);
  if (thumb) return <img className="mini-thumb" src={thumb} alt="" />;
  if (resource.palette.length > 0) {
    return (
      <span className="mini-swatches" aria-hidden="true">
        {resource.palette.map((swatch) => (
          <span key={swatch.hex} style={{ background: swatch.hex }} />
        ))}
      </span>
    );
  }
  return <span className="mini-thumb plate plate-0" aria-hidden="true" />;
}
