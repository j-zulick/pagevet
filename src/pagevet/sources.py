"""Where pages come from: plain HTTP, a Firecrawl service, a SerpVet gateway, or a crawlee-server crawl.

    pagevet --via firecrawl https://example.com/      # rendered HTML, gets past simple bot blocks
    pagevet --via serpvet https://example.com/        # the bytes SerpVet's reader received, with its fetch record
    pagevet --crawl https://example.com/ --max-pages 25

Plain HTTP is the default and needs nothing. The other two use services you run yourself, set by
environment variables (never command-line arguments, so tokens stay out of shell history):

    PAGEVET_FIRECRAWL_URL, PAGEVET_FIRECRAWL_KEY     a Firecrawl instance (API v2: POST /v2/scrape; Firecrawl removed /v1)
    PAGEVET_CRAWL_URL, PAGEVET_CRAWL_TOKEN           a crawlee-server instance (POST /v1/crawl)
    PAGEVET_SERPVET_URL, PAGEVET_SERPVET_TOKEN       a SerpVet gateway (POST /v1/call, tool read_page)

A crawl asks crawlee-server to capture each page, then reads the stored raw body, so every scanned
page carries the capture id, SHA-256 and fetch time that crawlee-server recorded for it.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import httpx

Post = Callable[[str, dict, dict], dict]   # (url, headers, json body) -> parsed JSON
Get = Callable[[str, dict], str]           # (url, headers) -> body text

# crawlee-server answers when the whole crawl is done. By default it crawls for up to 150 s (CRAWL_MAX_SECONDS) and then
# finishes the pages it is on. Versions up to 2.5.9 can need 95 s or more for that when a page or Firecrawl hangs. A crawl
# ahead of it in the queue, a slow sitemap or other settings can also take it past this limit; the error then says it may still be running.
CRAWL_WAIT = 180.0


class SourceError(RuntimeError):
    """A page source is not configured or answered with an error."""


def _post(url: str, headers: dict, body: dict, timeout: float | httpx.Timeout = 120.0) -> dict:
    import httpx

    resp = httpx.post(url, headers=headers, json=body, timeout=timeout)
    if resp.status_code >= 400:
        raise SourceError(f"{url.split('?')[0]} answered HTTP {resp.status_code}")
    return resp.json()


def _post_crawl(url: str, headers: dict, body: dict) -> dict:
    """POST a crawl and wait ``CRAWL_WAIT`` seconds for the answer. A server that can't be reached still fails as in ``_post``."""
    import httpx

    try:
        return _post(url, headers, body, httpx.Timeout(120.0, read=CRAWL_WAIT))
    except httpx.ReadTimeout:
        raise SourceError("the crawl may still be queued or running: crawlee-server timed out, "
                          f"no answer in {CRAWL_WAIT:.0f} s. Wait before retrying") from None


def _get(url: str, headers: dict, timeout: float = 60.0) -> str:
    import httpx

    resp = httpx.get(url, headers=headers, timeout=timeout)
    if resp.status_code >= 400:
        raise SourceError(f"{url.split('?')[0]} answered HTTP {resp.status_code}")
    return resp.text


def _env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SourceError(f"{name} is not set")
    return value.rstrip("/") if name.endswith("_URL") else value


def _http_url(url: str) -> str:
    if not re.match(r"https?://", url, re.I):
        raise ValueError("only http(s) URLs are fetched")
    return url


def firecrawl_fetcher(post: Post = _post) -> Callable[[str], str]:
    """Return a fetcher that reads a page's rendered HTML through Firecrawl (``rawHtml``)."""
    base, key = _env("PAGEVET_FIRECRAWL_URL"), os.environ.get("PAGEVET_FIRECRAWL_KEY", "").strip()
    headers = {"authorization": f"Bearer {key}"} if key else {}

    def fetch(url: str) -> str:
        out = post(f"{base}/v2/scrape", headers, {"url": _http_url(url), "formats": ["rawHtml"]})
        html = (out.get("data") or {}).get("rawHtml")
        if not out.get("success", True) or not isinstance(html, str):
            raise SourceError("Firecrawl returned no rawHtml for this page")
        return html

    return fetch


# --- SerpVet: the page as SerpVet's reader received it -------------------------------------------------------------
#
# SerpVet's read_page with include_raw returns the exact response bytes (plain HTTP reads, up to 2 MB) next to its own
# record of the read: final URL, redirects, fetch time, content hash. PageVet scans those bytes, so a SerpVet research
# job and a PageVet report can point at the same capture. When SerpVet returns no bytes (a rendered read, or a page
# over 2 MB), PageVet scans SerpVet's extracted text instead and says so in the evidence ("body": "text"): hidden
# HTML (CSS-hidden text, comments, attributes) is not in that text, so those channels can't be checked.

SERPVET_TEXT_MAX = 2 * 1024 * 1024    # read_page's own start_char ceiling
SERPVET_PAGE_CHARS = 12000            # read_page's max_chars ceiling


def serpvet_fetcher(post: Post = _post) -> Callable[[str], FetchResult]:
    """Return ``fetch(url) -> FetchResult`` that reads a page through SerpVet's ``read_page`` tool."""
    import base64
    import hashlib
    import time

    base, token = _env("PAGEVET_SERPVET_URL"), _env("PAGEVET_SERPVET_TOKEN")
    headers = {"authorization": f"Bearer {token}", "content-type": "application/json"}

    def call(args: dict) -> dict:
        out = post(f"{base}/v1/call", headers, {"tool": "read_page", "arguments": args})
        if not isinstance(out, dict) or out.get("error") or out.get("status") != "ok":
            status = out.get("status", "no answer") if isinstance(out, dict) else "no answer"
            raise SourceError(f"SerpVet read_page: {status}")
        return out

    def fetch(url: str) -> FetchResult:
        started = time.monotonic()
        first = call({"url": _http_url(url), "include_raw": True, "max_chars": SERPVET_PAGE_CHARS})
        raw = first.get("raw") or {}
        if raw.get("body_base64"):
            body, kind = base64.b64decode(raw["body_base64"]).decode("utf-8", "replace"), "raw"
        else:  # no bytes: page through the extracted text instead
            parts, out = [first.get("text") or ""], first
            while out.get("next_char") and sum(map(len, parts)) < SERPVET_TEXT_MAX:
                out = call({"url": _http_url(url), "start_char": out["next_char"], "max_chars": SERPVET_PAGE_CHARS})
                parts.append(out.get("text") or "")
            body, kind = "".join(parts), "text"
        ms = round((time.monotonic() - started) * 1000)
        evidence = {"sha256": hashlib.sha256(body.encode("utf-8", "replace")).hexdigest(),
                    "fetched_at": first.get("fetched_at", ""), "fetched_via": "serpvet", "body": kind,
                    "final_url": first.get("final_url") or url}
        for key in ("redirects", "content_hash"):
            if first.get(key):
                evidence[key] = first[key]
        if raw.get("http_status"):
            evidence["http_status"] = raw["http_status"]
        return FetchResult(url, body, "serpvet", [{"via": "serpvet", "ok": True, "ms": ms, "reason": ""}],
                           evidence, ms)

    return fetch


@dataclass
class CrawledPage:
    """One page from a crawl, with the evidence crawlee-server recorded for it."""

    url: str
    body: str
    evidence: dict = field(default_factory=dict)


CRAWL_MODES = ("crawl", "page", "sitemap", "map")


def _host(url: str) -> str:
    from urllib.parse import urlsplit

    return urlsplit(url).hostname or ""


def crawl(start_url: str | list[str], max_pages: int = 25, post: Post = _post_crawl, get: Get = _get,
          mode: str = "crawl", report: dict | None = None) -> tuple[list[CrawledPage], list[str]]:
    """Crawl through crawlee-server with page capture on; return (pages, notes).

    ``start_url`` is one URL or up to 10. ``mode`` is crawlee-server's: ``crawl`` follows links,
    ``page`` fetches only the start URLs, ``sitemap`` reads /sitemap.xml, ``map`` uses Firecrawl's
    site map. Only pages crawlee-server stored a capture for are returned; the notes say how many
    it reported without one, which start URLs gave no page, and its status when partial. If
    ``report`` is a dict, crawlee-server's ``failures`` and ``refused`` lists are copied into it.
    """
    starts = [start_url] if isinstance(start_url, str) else list(start_url)
    if not 1 <= len(starts) <= 10:
        raise ValueError("crawlee-server takes 1 to 10 start URLs")
    if mode not in CRAWL_MODES:
        raise ValueError(f"mode must be one of {', '.join(CRAWL_MODES)}")
    base, token = _env("PAGEVET_CRAWL_URL"), _env("PAGEVET_CRAWL_TOKEN")
    headers = {"authorization": f"Bearer {token}"}
    body = {"start_urls": [_http_url(u) for u in starts], "max_pages": max_pages, "capture": True, "mode": mode}
    out = post(f"{base}/v1/crawl", headers, body)
    if report is not None:
        report["failures"] = list(out.get("failures") or [])
        report["refused"] = list(out.get("refused") or [])
    pages: list[CrawledPage] = []
    missing = 0
    for rec in out.get("records") or []:
        cid = rec.get("capture_id")
        if not (isinstance(cid, str) and re.fullmatch(r"[0-9a-f]{48}", cid)):
            missing += 1
            continue
        url = rec.get("listing_url") or rec.get("url") or starts[0]
        evidence = {k: rec[k] for k in ("capture_id", "sha256", "fetched_at", "fetched_via") if rec.get(k)}
        pages.append(CrawledPage(url, get(f"{base}/v1/captures/{cid}", headers), evidence))
    notes = []
    if out.get("status") not in (None, "ok", "complete", "completed"):
        notes.append(f"crawl status: {out.get('status')}")
    if missing:
        notes.append(f"{missing} record(s) had no stored capture and were not scanned")
    if mode == "page":
        got = {_host(p.url) for p in pages}  # a start URL may come back under its redirect target
        unread = [u for u in starts if _host(u) not in got]
        if unread:
            notes.append(f"no page returned for: {', '.join(unread)}")
    return pages, notes


# --- Fetch chain: plain HTTP, then Firecrawl, then crawlee-server -----------------------------------
#
# ``pagevet --via auto``. Plain HTTP is tried first: it is cheap and shows what a simple crawler sees. When it fails,
# is blocked (401, 403, 429, 503) or returns a page built by scripts (little visible text plus an app shell or a
# "please enable JavaScript" notice), the page is read again through your Firecrawl (rendered HTML), then through your
# crawlee-server (page mode, with a stored capture). Each step that isn't configured is skipped and recorded. Every
# result says which fetcher produced it, each attempt, why it fell back, and how long it took.

MIN_VISIBLE_CHARS = 200
BLOCK_STATUS = frozenset({401, 403, 429, 503})
_APP_SHELL = re.compile(r"<div[^>]+\bid=[\"'](?:root|app|__next|__nuxt|svelte|main-app)[\"']", re.I)
_JS_NOTICE = re.compile(r"(?:enable|requires?|turn on)\s+javascript|javascript\s+is\s+(?:disabled|required|off)", re.I)
_DROP = re.compile(r"<(script|style|noscript|template|svg)\b.*?</\1\s*>", re.I | re.S)


def visible_chars(body: str) -> int:
    """Roughly how many characters of text a reader would see in ``body`` (tags, scripts and styles removed)."""
    text = re.sub(r"<[^>]+>", " ", _DROP.sub(" ", body))
    return len(" ".join(text.split()))


def needs_render(body: str) -> str:
    """Return why a plain-HTTP body should be read again rendered, or ``""`` when it looks complete."""
    if "<" not in body:
        return ""  # plain text or JSON: nothing to render
    n = visible_chars(body)
    if n >= MIN_VISIBLE_CHARS:
        return ""
    if _JS_NOTICE.search(body):
        return f"the page asks for JavaScript ({n} visible characters)"
    if _APP_SHELL.search(body) or body.lower().count("<script") >= 3:
        return f"the page is built by scripts ({n} visible characters)"
    if n == 0:
        return "no visible text"
    return ""  # a short page, but complete


def _failure(exc: Exception) -> str:
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if status is None:
        m = re.search(r"\bHTTP (\d{3})\b", str(exc))
        status = int(m.group(1)) if m else None
    if status in BLOCK_STATUS:
        return f"blocked (HTTP {status})"
    if status:
        return f"HTTP {status}"
    return f"failed: {type(exc).__name__}: {str(exc)[:120]}"


@dataclass
class FetchResult:
    """One page read through the chain."""

    url: str
    body: str
    how: str                                   # http | firecrawl | crawlee | serpvet
    attempts: list[dict] = field(default_factory=list)   # {"via", "ok", "ms", "reason"} per step tried or skipped
    evidence: dict = field(default_factory=dict)          # crawlee-server's capture id, SHA-256 and time, when it was used
    ms: int = 0

    def summary(self) -> dict:
        """The ``fetch`` block a report carries: which fetcher won, every attempt, total time."""
        return {"how": self.how, "attempts": self.attempts, "ms": self.ms}


def chain_fetcher(http: Callable[[str], str], firecrawl: Callable[[str], str] | None = None,
                  crawlee: Callable[[str], CrawledPage] | None = None, use_env: bool = True,
                  clock: Callable[[], float] | None = None) -> Callable[[str], FetchResult]:
    """Return ``fetch(url) -> FetchResult`` that tries plain HTTP, then Firecrawl, then crawlee-server.

    ``firecrawl`` and ``crawlee`` default to your services when their environment variables are set (``use_env``);
    otherwise those steps are recorded as not configured. ``crawlee`` returns one :class:`CrawledPage`.
    """
    import time

    tick = clock or time.monotonic
    if use_env and firecrawl is None and os.environ.get("PAGEVET_FIRECRAWL_URL", "").strip():
        firecrawl = firecrawl_fetcher()
    if use_env and crawlee is None and os.environ.get("PAGEVET_CRAWL_URL", "").strip() and os.environ.get("PAGEVET_CRAWL_TOKEN", "").strip():
        def crawlee(url: str) -> CrawledPage:
            pages, notes = crawl(url, 1, mode="page")
            if not pages:
                raise SourceError("; ".join(notes) or "crawlee-server returned no page")
            return pages[0]

    def fetch(url: str) -> FetchResult:
        started = tick()
        attempts: list[dict] = []
        fallback: str | None = None  # a plain-HTTP body kept in case no renderer does better

        def step(via: str, run: Callable[[], tuple[str, dict]]) -> FetchResult | None:
            nonlocal fallback
            t0 = tick()
            try:
                body, evidence = run()
            except Exception as exc:  # recorded, and the chain moves on
                attempts.append({"via": via, "ok": False, "ms": round((tick() - t0) * 1000), "reason": _failure(exc)})
                return None
            reason = needs_render(body)
            if reason and via == "http":
                attempts.append({"via": via, "ok": False, "ms": round((tick() - t0) * 1000), "reason": reason})
                fallback = body
                return None
            attempts.append({"via": via, "ok": True, "ms": round((tick() - t0) * 1000), "reason": ""})
            return FetchResult(url, body, via, attempts, evidence, round((tick() - started) * 1000))

        got = step("http", lambda: (http(url), {}))
        if got:
            return got
        def from_firecrawl(service: Callable[[str], str] = firecrawl) -> tuple[str, dict]:  # type: ignore[assignment]
            return service(url), {}

        def from_crawlee(service: Callable[[str], CrawledPage] = crawlee) -> tuple[str, dict]:  # type: ignore[assignment]
            page = service(url)
            return page.body, dict(page.evidence)

        for via, configured, run in (("firecrawl", firecrawl is not None, from_firecrawl), ("crawlee", crawlee is not None, from_crawlee)):
            if not configured:
                attempts.append({"via": via, "ok": False, "ms": 0, "reason": "not configured"})
                continue
            got = step(via, run)
            if got:
                return got
        if fallback is not None:  # nothing rendered it; scan what plain HTTP returned, and say so
            attempts[0]["ok"] = True
            attempts[0]["reason"] += "; no renderer succeeded, so the plain-HTTP page was scanned"
            return FetchResult(url, fallback, "http", attempts, {}, round((tick() - started) * 1000))
        tried = "; ".join(f"{a['via']}: {a['reason']}" for a in attempts)
        raise SourceError(f"no fetcher could read this page ({tried})")

    return fetch
