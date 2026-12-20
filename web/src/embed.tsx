import { useEffect, useRef, useState } from "react";

let pending: Promise<NonNullable<Window["twttr"]>> | null = null;

function loadTwitter(): Promise<NonNullable<Window["twttr"]>> {
  if (window.twttr?.widgets) return Promise.resolve(window.twttr);
  if (pending) return pending;
  const attempt = new Promise<NonNullable<Window["twttr"]>>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://platform.twitter.com/widgets.js";
    script.async = true;
    script.dataset.xWidgets = "true";
    script.onload = () => {
      const started = Date.now();
      const tick = () => {
        if (window.twttr?.widgets) resolve(window.twttr);
        else if (Date.now() - started > 4000) reject(new Error("widgets"));
        else window.setTimeout(tick, 50);
      };
      tick();
    };
    script.onerror = () => reject(new Error("script"));
    document.head.appendChild(script);
  });
  pending = attempt.then(
    (widgets) => widgets,
    (error: unknown) => {
      pending = null;
      throw error;
    },
  );
  return pending;
}

export function XEmbed({ url, theme }: { url: string; theme: "light" | "dark" }) {
  const host = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<"loading" | "ready" | "fallback">("loading");

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    let cancelled = false;
    node.replaceChildren();
    setState("loading");
    const quote = document.createElement("blockquote");
    quote.className = "twitter-tweet";
    quote.setAttribute("data-dnt", "true");
    quote.setAttribute("data-theme", theme);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.textContent = "View the post on X";
    quote.appendChild(anchor);
    node.appendChild(quote);

    let timeout = 0;
    const markReady = () => {
      if (cancelled || !node.querySelector("iframe")) return false;
      window.clearTimeout(timeout);
      setState("ready");
      return true;
    };
    const observer = new MutationObserver(() => {
      markReady();
    });
    observer.observe(node, { childList: true, subtree: true });
    timeout = window.setTimeout(() => {
      if (!cancelled && !markReady()) setState("fallback");
    }, 7000);

    loadTwitter()
      .then((twttr) => {
        if (cancelled) return undefined;
        return twttr.widgets.load(node);
      })
      .then(() => {
        markReady();
      })
      .catch(() => {
        if (cancelled) return;
        window.clearTimeout(timeout);
        if (!node.querySelector("iframe")) setState("fallback");
      });
    return () => {
      cancelled = true;
      observer.disconnect();
      window.clearTimeout(timeout);
    };
  }, [url, theme]);

  return (
    <div className="embed">
      <a className="link" href={url} target="_blank" rel="noreferrer">
        Open the post on X
      </a>
      <div ref={host} className="embed-frame" />
      {state === "loading" ? <p className="quiet">Loading the post…</p> : null}
      {state === "fallback" ? (
        <p className="quiet">The embedded post did not load. The link above opens it on X.</p>
      ) : null}
    </div>
  );
}
