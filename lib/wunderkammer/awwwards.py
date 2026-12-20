"""Polite single-axis Awwwards listing and detail adapter."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

LISTING_TTL_SECONDS = 12 * 60 * 60
DETAIL_TTL_SECONDS = 7 * 24 * 60 * 60
MIN_INTERVAL_SECONDS = 2.0
BASE = "https://www.awwwards.com"

AWARD_PATHS = {
    "sotd": "/websites/sites_of_the_day/",
    "sites of the day": "/websites/sites_of_the_day/",
    "sites_of_the_day": "/websites/sites_of_the_day/",
    "sotm": "/websites/sites_of_the_month/",
    "sites of the month": "/websites/sites_of_the_month/",
    "soty": "/websites/sites_of_the_year/",
    "sites of the year": "/websites/sites_of_the_year/",
    "nominees": "/websites/nominees/",
    "nominee": "/websites/nominees/",
    "honorable": "/websites/",
    "honorable mention": "/websites/",
    "developer": "/websites/",
}

TECH_PATHS = {
    "gsap": "/websites/gsap-animation/",
    "webgl": "/websites/webgl/",
    "react": "/websites/react/",
    "three.js": "/websites/3d/",
    "threejs": "/websites/3d/",
    "framer": "/websites/framer-motion/",
    "framer motion": "/websites/framer-motion/",
    "webflow": "/websites/webflow/",
    "wordpress": "/websites/wordpress/",
    "shopify": "/websites/shopify/",
}

CAPTCHA_MARKERS = ("recaptcha", "captcha", "cf-challenge", "just a moment", "attention required")


class DiscoveryDegraded(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def slugify_axis(value: str) -> str:
    text = value.strip().lower().replace("&", " ")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text


def listing_url(*, award: str | None = None, category: str | None = None, tag: str | None = None, technology: str | None = None, page: int = 1) -> str:
    axes = [name for name, value in (("award", award), ("category", category), ("tag", tag), ("technology", technology)) if value]
    if len(axes) > 1:
        raise ValueError("single_axis_required")
    path = "/websites/"
    if award:
        path = AWARD_PATHS.get(award.strip().lower(), "/websites/")
    elif category:
        path = f"/websites/{slugify_axis(category)}/"
    elif tag:
        path = f"/websites/{slugify_axis(tag)}/"
    elif technology:
        key = technology.strip().lower()
        path = TECH_PATHS.get(key, f"/websites/{slugify_axis(technology)}/")
    url = urljoin(BASE, path)
    if page > 1:
        url = url + ("&" if "?" in url else "?") + f"page={page}"
    return url


def looks_blocked(status: int, body: str) -> str | None:
    if status in (403, 429):
        return f"http_{status}"
    low = body[:4000].lower()
    if any(marker in low for marker in CAPTCHA_MARKERS) and "/sites/" not in low:
        return "captcha"
    if status >= 400:
        return f"http_{status}"
    return None


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []
        self.title = ""
        self._in_title = False
        self._in_h1 = False
        self.h1 = ""
        self.text_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k: v or "" for k, v in attrs}
        if tag == "a" and attr.get("href"):
            self._href = attr["href"]
            self._text = []
        if tag == "title":
            self._in_title = True
        if tag == "h1":
            self._in_h1 = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._text).strip()))
            self._href = None
            self._text = []
        if tag == "title":
            self._in_title = False
        if tag == "h1":
            self._in_h1 = False

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)
        if self._in_title:
            self.title += data
        if self._in_h1:
            self.h1 += data
        if data.strip():
            self.text_chunks.append(data.strip())


def parse_listing(html: str, page_url: str) -> list[dict]:
    parser = _LinkParser()
    parser.feed(html)
    cards = []
    seen = set()
    for href, text in parser.links:
        absolute = urljoin(page_url, href)
        match = re.search(r"https://www\.awwwards\.com/sites/([a-z0-9-]+)/?", absolute)
        if not match:
            continue
        slug = match.group(1)
        if slug in seen:
            continue
        seen.add(slug)
        cards.append(
            {
                "slug": slug,
                "title": text or slug,
                "awwwards_url": f"{BASE}/sites/{slug}",
                "live_url": None,
                "awards": [],
                "cache": "listing",
            }
        )
    return cards


def parse_detail(html: str, page_url: str) -> dict:
    parser = _LinkParser()
    parser.feed(html)
    live = None
    for href, text in parser.links:
        absolute = urljoin(page_url, href)
        host = urlparse(absolute).hostname or ""
        if host and "awwwards.com" not in host and absolute.startswith("http"):
            if live is None or re.search(r"visit|website|live", text, re.I):
                live = absolute
                if re.search(r"visit|website|live", text, re.I):
                    break
    blob = "\n".join(parser.text_chunks)
    score = None
    score_match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*10", blob)
    if score_match:
        score = float(score_match.group(1))
    colors = sorted(set(re.findall(r"#[0-9A-Fa-f]{6}", html)))
    awards = []
    for label in (
        "Site of the Day",
        "Site of the Month",
        "Site of the Year",
        "Developer Award",
        "Honorable Mention",
    ):
        if re.search(re.escape(label), blob, re.I):
            awards.append(label)
    fonts = []
    font_block = re.search(r"Fonts?\s*</[^>]+>(.{0,400})", html, re.I | re.S)
    if font_block:
        fonts = [part.strip() for part in re.findall(r">([A-Za-z][A-Za-z0-9 .+-]{1,40})<", font_block.group(1)) if part.strip()]
    technologies = []
    for tech in ("GSAP", "Lottie", "Vite", "WebGL", "Three.js", "React", "Next.js", "Lenis", "Locomotive Scroll"):
        if re.search(rf"\b{re.escape(tech)}\b", blob):
            technologies.append(tech)
    description = ""
    desc_match = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', html, re.I)
    if desc_match:
        description = desc_match.group(1)
    slug_match = re.search(r"/sites/([a-z0-9-]+)", page_url)
    return {
        "slug": slug_match.group(1) if slug_match else "",
        "title": parser.h1.strip() or parser.title.strip(),
        "awwwards_url": page_url,
        "live_url": live,
        "score": score,
        "awards": awards,
        "colors": colors,
        "fonts": fonts,
        "technologies": technologies,
        "description": description,
        "categories": [],
        "tags": [],
    }


class AwwwardsClient:
    def __init__(
        self,
        runtime_conn,
        *,
        fetch=None,
        sleep=time.sleep,
        clock=time.time,
        min_interval: float = MIN_INTERVAL_SECONDS,
        listing_ttl: float = LISTING_TTL_SECONDS,
        detail_ttl: float = DETAIL_TTL_SECONDS,
        user_agent: str = "wunderkammer-libraryd/0.2 (personal catalogue; polite cache)",
    ) -> None:
        self.conn = runtime_conn
        self.fetch = fetch or self._default_fetch
        self.sleep = sleep
        self.clock = clock
        self.min_interval = min_interval
        self.listing_ttl = listing_ttl
        self.detail_ttl = detail_ttl
        self.user_agent = user_agent
        self._last_request = 0.0

    def _default_fetch(self, url: str) -> tuple[int, str]:
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent, "Accept": "text/html"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace") if exc.fp else ""
            return exc.code, body

    def _cached(self, key: str, ttl: float) -> dict | None:
        row = self.conn.execute(
            "SELECT fetched_at, parsed_json FROM awwwards_cache WHERE cache_key = ?",
            (key,),
        ).fetchone()
        if not row:
            return None
        if self.clock() - float(row["fetched_at"]) > ttl:
            return None
        return json.loads(row["parsed_json"])

    def _stale(self, key: str) -> dict | None:
        row = self.conn.execute(
            "SELECT parsed_json FROM awwwards_cache WHERE cache_key = ?",
            (key,),
        ).fetchone()
        if not row:
            return None
        return json.loads(row["parsed_json"])

    def _store(self, key: str, kind: str, url: str, status: int, parsed: dict) -> None:
        self.conn.execute(
            """INSERT INTO awwwards_cache(cache_key, kind, url, fetched_at, status, parsed_json)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(cache_key) DO UPDATE SET
                 fetched_at=excluded.fetched_at, status=excluded.status, parsed_json=excluded.parsed_json""",
            (key, kind, url, self.clock(), status, json.dumps(parsed)),
        )
        self.conn.commit()

    def _get(self, url: str) -> tuple[int, str]:
        wait = self.min_interval - (self.clock() - self._last_request)
        if self._last_request and wait > 0:
            self.sleep(wait)
        status, body = self.fetch(url)
        self._last_request = self.clock()
        return status, body

    def listing(self, url: str) -> tuple[list[dict], bool, str | None]:
        key = "listing:" + url
        fresh = self._cached(key, self.listing_ttl)
        if fresh is not None:
            return fresh.get("cards") or [], False, None
        try:
            status, body = self._get(url)
        except Exception as exc:
            stale = self._stale(key)
            return (stale or {}).get("cards") or [], True, f"fetch_error:{exc}"
        blocked = looks_blocked(status, body)
        if blocked:
            stale = self._stale(key)
            return (stale or {}).get("cards") or [], True, blocked
        cards = parse_listing(body, url)
        self._store(key, "listing", url, status, {"cards": cards})
        return cards, False, None

    def detail(self, page_url: str) -> tuple[dict | None, bool, str | None]:
        key = "detail:" + page_url
        fresh = self._cached(key, self.detail_ttl)
        if fresh is not None:
            return fresh, False, None
        try:
            status, body = self._get(page_url)
        except Exception as exc:
            stale = self._stale(key)
            return stale, True, f"fetch_error:{exc}"
        blocked = looks_blocked(status, body)
        if blocked:
            stale = self._stale(key)
            return stale, True, blocked
        parsed = parse_detail(body, page_url)
        self._store(key, "detail", page_url, status, parsed)
        return parsed, False, None
