---
id: "x-2130970294743445794"
title: "Low fps animations are hard to place on the web. In a slider they can easily look broken…"
kind: "showcase"
tags:
  - "components"
  - "interaction"
  - "motion"
relevance: "core"
author: "eduardbodak"
posted_at: "2026-12-10T10:18:04.000Z"
post_url: "https://x.com/eduardbodak/status/2130970294743445794"
external_urls: []
resource_slugs: []
yoink_paths: []
media_types:
  - "video"
source:
  platform: "x"
  post_id: "2130970294743445794"
  liked_in_batch: "2026-likes-980"
---

# Low fps animations are hard to place on the web. In a slider they can easily look broken…

## Summary
Low fps animations are hard to place on the web. In a slider they can easily look broken. If the cards themselves moved at 12 fps, dragging would just feel laggy. It would look like a bug. So everything you control runs every frame and e…

## Source post
- Author: @eduardbodak
- Posted: 2026-12-10T10:18:04.000Z
- URL: https://x.com/eduardbodak/status/2130970294743445794
- Relevance: core
- Media attached: video

## Original text

````text
Low fps animations are hard to place on the web. In a slider they can easily look broken. If the cards themselves moved at 12 fps, dragging would just feel laggy. It would look like a bug.

So everything you control runs every frame and everything that reacts to it runs in steps.

The cards follow your drag at the full frame rate. Only the masks, the frame around the center card and the labels are drawn at 8-12 fps.

The masks only jitter while the row is moving. Once it stops they hold still. The frame around the center card keeps redrawing at 8 fps.

The labels don’t fade in or out. They’re either there or gone, because a fade at 8 fps looks like stuttering, while a hard cut fits the overall style better.

Whatever follows your input stays smooth and low fps goes only on the things that react to it.
````

## Notes

No external link in the post; the design content is in the attached media on X (not downloaded).

