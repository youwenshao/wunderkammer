import { useState } from "react";
import { asset, labelize, roleLabel, safeHttpUrl, styleLine } from "./model";
import type { Post, Resource } from "./types";
import { Picture, Plate } from "./frames";
import { Drawer } from "./drawer";

function kindLabel(kind: Resource["kind"]): string {
  switch (kind) {
    case "website":
      return "Website";
    case "github":
      return "GitHub";
    default: {
      const exhaustive: never = kind;
      return exhaustive;
    }
  }
}

function statusLine(status: string): string {
  switch (status) {
    case "succeeded":
      return "Extract stored";
    case "failed":
      return "Extract failed";
    case "timeout":
      return "Extract timed out";
    case "not_attempted":
      return "Extract not attempted";
    case "not_attempted_github":
      return "Repositories are not extracted";
    default:
      return labelize(status);
  }
}

export function SiteCard({ resource, onOpen }: { resource: Resource; onOpen: (slug: string) => void }) {
  const src = asset(resource.thumbnail);
  const plate = <Plate id={resource.slug} kicker={kindLabel(resource.kind)} lines={resource.title} />;
  const mentions = resource.mentionCount === 1 ? "1 post" : `${resource.mentionCount} posts`;
  return (
    <button type="button" className="card" onClick={() => onOpen(resource.slug)}>
      {src ? <Picture src={src} label={null} fallback={plate} /> : plate}
      {resource.palette.length > 0 ? (
        <span className="palette-strip" aria-hidden="true">
          {resource.palette.map((swatch) => (
            <span key={`${swatch.role}-${swatch.hex}`} style={{ background: swatch.hex }} />
          ))}
        </span>
      ) : null}
      <span className="card-body">
        <span className="card-title">{resource.title}</span>
        <span className="card-meta">
          <span>{kindLabel(resource.kind)}</span>
          <span>{mentions}</span>
          {resource.yoinkStatus !== "succeeded" && resource.yoinkStatus !== "not_attempted_github" ? (
            <span>{statusLine(resource.yoinkStatus)}</span>
          ) : null}
        </span>
      </span>
    </button>
  );
}

function SwatchButton({ role, hex }: { role: string; hex: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className="swatch"
      onClick={() => {
        void navigator.clipboard.writeText(hex).then(
          () => {
            setCopied(true);
            window.setTimeout(() => setCopied(false), 1400);
          },
          () => setCopied(false),
        );
      }}
      aria-label={`Copy ${hex}`}
    >
      <span className="swatch-chip" style={{ background: hex }} />
      <span>
        <span className="swatch-hex">{copied ? "Copied" : hex}</span>
        <span className="swatch-role">{roleLabel(role)}</span>
      </span>
    </button>
  );
}

export function SiteDrawer({
  resource,
  posts,
  onClose,
  onOpenPost,
}: {
  resource: Resource;
  posts: Post[];
  onClose: () => void;
  onOpenPost: (id: string) => void;
}) {
  const src = asset(resource.thumbnail);
  const visit = resource.urls.map((url) => safeHttpUrl(url)).find((url): url is string => Boolean(url)) ?? null;
  const typeLine = styleLine(resource.display) || styleLine(resource.body);
  return (
    <Drawer label={resource.title} onClose={onClose}>
      {src ? (
        <div className="bleed">
          <img src={src} alt="" />
        </div>
      ) : (
        <Plate id={resource.slug} kicker={kindLabel(resource.kind)} lines={resource.title} />
      )}
      <p className="kicker">
        <span>{kindLabel(resource.kind)}</span>
        <span>{resource.host}</span>
        <span>{statusLine(resource.yoinkStatus)}</span>
      </p>
      <h2 className="record-title">{resource.title}</h2>
      {visit ? (
        <p>
          <a className="link" href={visit} target="_blank" rel="noreferrer">
            {visit}
          </a>
        </p>
      ) : null}
      {resource.urls.length > 1 ? (
        <div className="stack" style={{ marginTop: 8 }}>
          {resource.urls.slice(1).map((url) => {
            const href = safeHttpUrl(url);
            return href ? (
              <a key={url} className="link" href={href} target="_blank" rel="noreferrer">
                {href}
              </a>
            ) : null;
          })}
        </div>
      ) : null}
      <h3>Colour</h3>
      {resource.palette.length > 0 ? (
        <div className="swatches">
          {resource.palette.map((swatch) => (
            <SwatchButton key={`${swatch.role}-${swatch.hex}`} role={swatch.role} hex={swatch.hex} />
          ))}
        </div>
      ) : (
        <p className="quiet">
          {resource.yoinkStatus === "succeeded"
            ? "No opaque colours were recorded in this extract."
            : "Colour swatches appear when a yoink extract is stored."}
        </p>
      )}
      <h3>Type</h3>
      {typeLine || resource.families.length > 0 ? (
        <>
          <p className="specimen" aria-hidden="true">
            Aa
          </p>
          {typeLine ? <p>{typeLine}</p> : null}
          {resource.body && resource.display ? <p className="quiet">{styleLine(resource.body)}</p> : null}
          {resource.families.length > 0 ? (
            <p className="quiet">Detected families: {resource.families.join(", ")}</p>
          ) : null}
        </>
      ) : (
        <p className="quiet">No type roles were recorded for this extract.</p>
      )}
      {resource.components.length > 0 ? (
        <>
          <h3>Components</h3>
          <div className="tag-row">
            {resource.components.map((component) => (
              <span key={component.category} className="chip" aria-hidden="false">
                {labelize(component.category)} · {component.count}
              </span>
            ))}
          </div>
        </>
      ) : null}
      {resource.bands.length > 0 ? (
        <>
          <h3>Page bands</h3>
          <p>{resource.bands.map((band) => labelize(band)).join(" · ")}</p>
        </>
      ) : null}
      <h3>Mentioned by</h3>
      {posts.length > 0 ? (
        <div className="stack">
          {posts.map((post) => (
            <button key={post.id} type="button" className="mention" onClick={() => onOpenPost(post.id)}>
              <span className="resource-copy">
                <strong>{post.title}</strong>
                <span className="quiet">
                  @{post.author} · {labelize(post.kind)}
                </span>
              </span>
            </button>
          ))}
        </div>
      ) : (
        <p className="quiet">No curated post links this resource.</p>
      )}
    </Drawer>
  );
}
