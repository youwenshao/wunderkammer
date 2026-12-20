# Design notes

The interface is a reading room for the cabinet, not a marketing page. Visual and interaction decisions come from items and yoink extracts already in this repository.

## Type

Two families, both roman: Instrument Serif for the wordmark and post titles, Instrument Sans for the UI and site names. That follows `@koppkev`'s unslopping checklist in [Unslopping a vibecoded websites checklist](../items/2026-12-koppkev-unslopping-a-vibecoded-websites-checklist.md): two families at most, no italic-serif mix, tighter tracking as the size grows, and titles kept under 72px. There is no eyebrow line above the wordmark.

Display tracking and the 16px body size follow [cosmos.so](../yoink/cosmos-so/tokens.json) (display near −0.04em, body 16px). The serif/sans split follows [component.gallery](../yoink/component-gallery/tokens.json) (Instrument Serif for display, Instrument Sans for text). Dense card meta follows [60fps.design](../yoink/60fps-design/tokens.json) and [inspora.design](../yoink/inspora-design/tokens.json), where labels sit around 11–14px. Drawer prose is 17px so the catalogue wall can stay compact while a record is still comfortable to read. Hex values use the system monospace so they copy cleanly; they are data, not a third brand face. Counts use tabular figures, from the craft terms in [被 Lauren 的想法启发到](../items/2026-12-jacespidoodle-lauren-ui-ux.md).

## Colour

Light mode is warm paper, taken from component.gallery's canvas (`#f7f5f2`) rather than pure white. Ink is near-black. One wax red carries the seal, the active filter, and focus. There is no gradient, neon, or glow.

Dark mode keeps the same relationship with a warm black. [darkmodedesign.com](../yoink/darkmodedesign-com/tokens.json) is the polarity reference; the canvas is lifted off pure `#000` so hairline borders and secondary type still read as paper. The toggle starts from `prefers-color-scheme`, then remembers an explicit choice.

Swatches on a site are the opaque roles recorded in that site's `tokens.json`. They are not a generated palette. [refero.design](../yoink/refero-design/tokens.json) is the model for a quiet light UI: white canvas, near-black text, and a hairline border.

## Density and layout

Posts use a three-column editorial grid. Sites and repos use a four-column directory. Every image frame is 16:10, and gaps stay on an 8 / 12 / 16 / 24 scale. The 4px spacing quantum shows up in cosmos.so, refero.design, and component.gallery; 60fps.design is the reference for a tight, even gallery.

Screenshots run to the card edge. That is the image-forward wall of 60fps.design and refero.design, and `@koppkev`'s note to let images go large and to cut clutter such as "scroll to explore". Cards have a 1px border and an 8px radius (refero's most-used radius is 8px). They do not float on a shadow stack. Borders do the work, as on component.gallery.

The page is a masthead plus the wall. It is not a centred hero. The first screen is the catalogue.

## Motion and interaction

Hover is a border change and a 2.5% image scale over about 180ms, with the ease-out used on component.gallery (`cubic-bezier(0.22, 1, 0.36, 1)`). Nothing bounces, and nothing glows. `@heyyashd` in [Your AI-generated UI animations look like AI slop](../items/2026-12-heyyashd-your-ai-generated-ui-animations-look-like-ai-slop-a.md) calls out generic transitions, purple glow, and robotic motion. `@LexnLin`'s [Meet Cinetic v3](../items/2026-12-lexnlin-meet-cinetic-v3-a-motion-design-skill-for-codex-and.md) is the other motion note in the cabinet: movement should be deliberate. On a reading wall that means short, interruptible transitions. `prefers-reduced-motion` removes them.

The current view is marked with a `clip-path` underline, from `@emilkowalski`'s [/emil-design-eng](../items/2026-12-emilkowalski-if-you-had-to-use-just-one-of-my-skills-it-shou.md) note on animating active states with clip-path. In light mode the seal numeral uses `mix-blend-mode: plus-lighter` on the wax ground, from [mix-blend-mode: plus-lighter](../items/2026-12-emilkowalski-a-little-design-detail-i-love-using-mix-blend-m.md), so the digit adds light instead of a muddy translucent ink.

Navigation is two text links and a drawer from the right. The drawer is the plain "layered drawer" in [10 navigation ideas that are not AI-slop](../items/2026-12-koppkev-10-navigation-ideas-that-are-not-ai-slop.md). Opening a record pushes a query string (`post` or `site`) so the link can be shared; Esc, a scrim click, and focus return close it. Cards are one control each. Filters show a pressed state. The card carries the scent (title, author, kind, image); the drawer discloses the takeaways, the original post, and the linked extracts. Those are the affordances named by `@JaceSpidoodle`: direct manipulation, information scent, progressive disclosure, and a visible focus.

The embedded X post is created only when a post drawer opens. The plain link to `post_url` is always there if the widgets script is blocked or slow.

## Thumbnails

`yoink/*/desktop.png` is resized to 800px WebP at build time so the wall does not ship the raw captures. Posts with no extract use `url` (photos) or `preview_image_url` (video and GIF) from `raw/x_likes/pages/page_*.json`, matched on `attachments.media_keys`. If that image is missing or fails to load, the card becomes a typographic specimen on one of four paper tones in the same family as the canvas.
