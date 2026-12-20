# Wunderkammer cabinet browser

Static Vite app for the curated posts, sites, and yoink extracts. `npm run build` regenerates `public/data/catalogue.json` and `public/thumbs/*.webp` from the repository root, then writes the production site to `dist/`.

The UI keeps filters and open records in the query string on `/` (`?view=sites`, `?post=…`, `?site=…`). Catalogue data is fetched from `data/catalogue.json`. Thumbnails are served from `thumbs/<slug>.webp`. Vite `base: "./"` keeps those URLs relative to the site root.

## Local development

```bash
cd web
npm ci
npm run dev
```

## Production build

```bash
cd web
npm ci
npm run build
```

## Cloudflare Workers

The Worker is named `wunderkammer` and serves `web/dist` as [Workers Static Assets](https://developers.cloudflare.com/workers/static-assets/). Configuration lives in `web/wrangler.jsonc` so it sits next to `package.json`, the lockfile, and the Vite output. The catalogue build still reads `index.jsonl`, `items/`, `resources/`, `yoink/`, and `raw/` from the repository root, so CI must check out the full repo even when the Workers Builds root directory is `web`.

The custom domain is `wunderkammer.dedededaemon.dev`. The zone `dedededaemon.dev` must already be on the same Cloudflare account. Deploying attaches the hostname; no separate DNS record is required. The site is public: there is no Cloudflare Access gate.

`assets.not_found_handling` is `none` because routing is query-string based on `/`. Hashed `/assets/*` files, `/thumbs/*`, and `/data/catalogue.json` are real files at the site root. Cache headers are in `public/_headers`.

### Deploy from a laptop

```bash
cd web
npm ci
npx wrangler login
npm run deploy
```

`npm run deploy` runs the production build, then `wrangler deploy`. To validate packaging without publishing:

```bash
cd web
npm run build
npx wrangler deploy --dry-run
```

### Cloudflare Workers Builds

Connect `youwenshao/wunderkammer` to a Worker named `wunderkammer` and use:

| Setting | Value |
|---|---|
| Root directory | `web` |
| Build command | `npm run build` |
| Deploy command | `npx wrangler deploy` |
| Production branch | `main` |

Workers Builds installs dependencies from `web/package.json` before the build command. Leave the Preview command at the default (`npx wrangler preview`) if you enable preview builds.

After the first successful deploy, open [https://wunderkammer.dedededaemon.dev/](https://wunderkammer.dedededaemon.dev/) and confirm `/data/catalogue.json` and a thumbnail such as `/thumbs/go-trakyo-io.webp` load from the same origin.
