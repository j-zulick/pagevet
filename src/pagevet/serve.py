"""A small local HTTP API for PageVet, for n8n, Windmill and other tools that call a URL.

    pagevet-serve                       # http://127.0.0.1:8790
    pagevet-serve --port 9000

    POST /scan   {"url": "https://…"}  or  {"html": "…", "source": "name"}   -> PageVet's JSON report for that page
    POST /guard  same body, plus optional "policy": "high" | "medium" | "never"
                 -> {allowed, text, findings[], removed, removed_by_channel, max_severity, receipt}
    GET  /health                                                             -> {"ok": true, "pagevet": "<version>", "policies": [...]}

With both ``url`` and ``html``, the html is the page (nothing is fetched) and the url names it, which is how an
evidence pipeline that has already read the page calls the guard; ``removed`` is then the total number of chunks
dropped or replaced. ``removed_by_channel`` always has the counts per channel; with only a url or only html,
``removed`` keeps its earlier meaning (the same per-channel counts) for existing callers: deprecated, it becomes the
total in 1.0.0. Each finding carries ``id`` (its fingerprint, the same as in
SARIF and receipts) and ``rule`` (its first kind). ``receipt`` is a PageVet receipt for the exact text received.

Binds to 127.0.0.1 unless ``--host`` says otherwise. URLs are fetched with non-public addresses refused on every
redirect, as in the MCP server. Bodies over 17 MB are refused. Standard library only; each request is answered on
its own thread (``ThreadingHTTPServer``), so an evidence pipeline can guard several pages at once. There is no
authentication: keep it on loopback or an internal container network, never on a published port
(``integrations/serpvet/compose.pagevet.yaml`` is a recipe).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pagevet import __version__
from pagevet.guard import POLICIES, guard
from pagevet.scan import SEVERITIES, PageResult, fetch, finding_fingerprint, render_receipt, scan_text

MAX_BODY = 17_000_000  # 4 Mi characters of page text can be up to 16 MiB of UTF-8


def handle(path: str, payload: dict, fetcher: Callable[[str], str]) -> tuple[int, dict]:
    """Answer one API call: (HTTP status, JSON body). Separate from the server so it is testable."""
    if path not in ("/scan", "/guard"):
        return 404, {"error": "unknown path; use POST /scan or /guard"}
    url, page = payload.get("url"), payload.get("html")
    if not url and page is None:
        return 400, {"error": "give url, html, or both (html is then the page and url names it)"}
    source = str(url or payload.get("source") or "html")
    try:
        body = str(page) if page is not None else fetcher(url)
    except Exception as exc:  # the page, not the server, failed
        return 502, {"error": f"{type(exc).__name__}: {exc}"[:300], "source": source}
    if path == "/scan":
        return 200, asdict(scan_text(source, body))
    policy = payload.get("policy", "high")
    if policy not in POLICIES:
        return 400, {"error": f"policy must be one of {', '.join(POLICIES)}"}
    both = bool(url) and page is not None
    if not both:
        _deprecation_once()
    return 200, guard_response(source, body, policy, removed_total=both)


_DEPRECATION = ("pagevet-serve: in /guard answers to a url-only or html-only body, 'removed' (per-channel counts) is "
                "deprecated and becomes the total in 1.0.0; read 'removed_by_channel' for the counts per channel\n")
_warned: list[bool] = []


def _deprecation_once() -> None:
    if not _warned:
        _warned.append(True)
        sys.stderr.write(_DEPRECATION)


def guard_response(source: str, body: str, policy: str, removed_total: bool = True) -> dict:
    """The /guard answer: the guard's result plus the counts, ids and receipt an evidence pipeline stores.

    ``removed_total`` (the url + html form): ``removed`` is the total. Otherwise ``removed`` keeps its 0.1.0 meaning,
    the per-channel counts (deprecated), so existing callers see no change. ``removed_by_channel`` is always there.
    """
    import hashlib

    result = guard(source, body, policy)
    findings = [{"id": finding_fingerprint(source, f), "rule": (f.kinds or [""])[0], **asdict(f)} for f in result.findings]
    sev = [f.severity for f in result.findings if f.severity in SEVERITIES]
    page = PageResult(source, result.findings, evidence={"sha256": hashlib.sha256(body.encode()).hexdigest(), "fetched_via": "caller"})
    return {"allowed": result.allowed, "text": result.text, "findings": findings,
            "removed": sum(result.removed.values()) if removed_total else dict(result.removed),
            "removed_by_channel": result.removed,
            **({"max_severity": max(sev, key=SEVERITIES.index)} if sev else {}),  # left out on a clean page
            "policy": policy, "receipt": json.loads(render_receipt([page]))}


def make_handler(fetcher: Callable[[str], str]) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = f"pagevet/{__version__}"

        def _send(self, status: int, data: dict) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            self._send(200, {"ok": True, "pagevet": __version__, "policies": list(POLICIES)}) if self.path == "/health" else self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._send(413, {"error": "body too large"})
            try:
                payload = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(payload, dict):
                    raise ValueError("not an object")
            except ValueError:
                return self._send(400, {"error": "body must be a JSON object"})
            self._send(*handle(self.path, payload, fetcher))

        def log_message(self, fmt: str, *args: object) -> None:
            sys.stderr.write(f"pagevet-serve: {fmt % args}\n")

    return Handler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pagevet-serve", description="Run PageVet as a local HTTP API.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8790)
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(lambda u: fetch(u, allow_private=False, max_bytes=MAX_BODY)))
    sys.stderr.write(f"pagevet-serve: http://{args.host}:{args.port} (POST /scan, /guard; GET /health)\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
