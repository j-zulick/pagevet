"""A small local HTTP API for PageVet, for n8n, Windmill and other tools that call a URL.

    pagevet-serve                       # http://127.0.0.1:8790
    pagevet-serve --port 9000

    POST /scan   {"url": "https://…"}  or  {"html": "…", "source": "name"}   -> PageVet's JSON report for that page
    POST /guard  same body, plus optional "policy": "high" | "medium" | "never"
                 -> {allowed, text, findings[], removed, removed_by_channel, max_severity, receipt}
    GET  /health                                                             -> {"ok": true, "pagevet": "<version>", "policies": [...]}

With both ``url`` and ``html``, the html is the page (nothing is fetched) and the url names it, which is how an
evidence pipeline that has already read the page calls the guard; ``removed`` is then the total number of chunks
dropped or replaced. ``removed`` is that total in every answer (since 1.0.0; before, a url-only or html-only body got
the per-channel counts there), and ``removed_by_channel`` has the counts per channel. Each finding carries ``id`` (its fingerprint, the same as in
SARIF and receipts) and ``rule`` (its first kind). ``receipt`` is a PageVet receipt for the exact text received.

Binds to 127.0.0.1 unless ``--host`` says otherwise. URLs are fetched with non-public addresses refused on every
redirect, as in the MCP server. Bodies over 17 MB are refused. Standard library only; each request is answered on
its own thread (``ThreadingHTTPServer``), so an evidence pipeline can guard several pages at once. There is no
authentication: keep it on loopback or an internal container network, never on a published port
(``integrations/serpvet/compose.pagevet.yaml`` is a recipe).

After Ctrl-C, calls that have already arrived get about 5 seconds in all to finish, the running ones first; then the server
closes. A caller that arrives in that time may still be answered or be closed without an answer. A second Ctrl-C stops the wait.
"""

from __future__ import annotations

import argparse
import json
import os
import selectors
import signal
import socket
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext, suppress
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pagevet import __version__
from pagevet.guard import POLICIES, guard
from pagevet.scan import SEVERITIES, PageResult, fetch, finding_fingerprint, render_receipt, scan_text

STOP_WAIT = 5.0  # seconds a call that has arrived gets after Ctrl-C
MAX_BODY = 17_000_000  # 4 Mi characters of page text can be up to 16 MiB of UTF-8


def handle(path: str, payload: dict, fetcher: Callable[[str], str],
           turn: AbstractContextManager[None] | None = None) -> tuple[int, dict]:
    """Answer one API call: (HTTP status, JSON body). Separate from the server so it is testable. The scan runs in ``turn``."""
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
    policy = payload.get("policy", "high")
    if path == "/guard" and policy not in POLICIES:
        return 400, {"error": f"policy must be one of {', '.join(POLICIES)}"}
    with turn or nullcontext():
        return 200, asdict(scan_text(source, body)) if path == "/scan" else guard_response(source, body, policy)


def guard_response(source: str, body: str, policy: str) -> dict:
    """The /guard answer: the guard's result plus the counts, ids and receipt an evidence pipeline stores.

    ``removed`` is the total number of chunks dropped or replaced; ``removed_by_channel`` has the counts per channel.
    """
    import hashlib

    result = guard(source, body, policy)
    findings = [{"id": finding_fingerprint(source, f), "rule": (f.kinds or [""])[0], **asdict(f)} for f in result.findings]
    sev = [f.severity for f in result.findings if f.severity in SEVERITIES]
    page = PageResult(source, result.findings, evidence={"sha256": hashlib.sha256(body.encode()).hexdigest(), "fetched_via": "caller"})
    return {"allowed": result.allowed, "text": result.text, "findings": findings,
            "removed": sum(result.removed.values()),
            "removed_by_channel": result.removed,
            **({"max_severity": max(sev, key=SEVERITIES.index)} if sev else {}),  # left out on a clean page
            "policy": policy, "receipt": json.loads(render_receipt([page]))}


def _log(line: str) -> None:
    sys.stderr.write(f"pagevet-serve: {line}\n")


def make_handler(fetcher: Callable[[str], str]) -> type[BaseHTTPRequestHandler]:
    """A request handler for any ``http.server`` server; only ``Server`` lets running calls finish when it stops."""

    class Handler(BaseHTTPRequestHandler):
        server_version = f"pagevet/{__version__}"

        def _send(self, status: int, data: dict) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def handle(self) -> None:
            if not isinstance(self.server, Server):
                return super().handle()
            with suppress(ValueError):  # a TLS socket can't peek; its call counts from here
                self.connection.recv(1, socket.MSG_PEEK)  # wait for the first byte and leave it there, so ``stop`` sees it too
            with self.server.answering(self.connection):
                super().handle()

        def do_GET(self) -> None:  # noqa: N802
            self._send(200, {"ok": True, "pagevet": __version__, "policies": list(POLICIES)}) if self.path == "/health" else self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            turn = self.server.turn() if isinstance(self.server, Server) else None
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._send(413, {"error": "body too large"})
            try:
                payload = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(payload, dict):
                    raise ValueError("not an object")
            except ValueError:
                return self._send(400, {"error": "body must be a JSON object"})
            self._send(*handle(self.path, payload, fetcher, turn))

        def log_message(self, fmt: str, *args: object) -> None:
            getattr(self.server, "log", _log)(fmt % args)

    return Handler


class Server(ThreadingHTTPServer):
    """Python 3.14 and older queue 5 waiting connections, so macOS resets some of 8 parallel calls."""

    request_queue_size = max(128, ThreadingHTTPServer.request_queue_size)

    def __init__(self, *args: object, **kwargs: object) -> None:
        self._calls, self._changed, self._stderr = 0, threading.Condition(), threading.Lock()
        self._unread: set[socket.socket] = set()  # accepted, and no thread has seen a byte from it yet
        self._stopping, self._scans, self._late = False, 0, deque()
        self.presses = 0
        self._loop = threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True)
        super().__init__(*args, **kwargs)

    def process_request(self, request: socket.socket, client_address: object) -> None:
        with self._changed:
            self._unread.add(request)
        try:
            super().process_request(request, client_address)
        except (RuntimeError, MemoryError) as exc:  # no thread to be had; http.server would log it here, and a full stderr would stop the server
            self.shutdown_request(request)
            self._log_now(f"a call was closed without an answer: {str(exc) or type(exc).__name__}")

    def shutdown_request(self, request: socket.socket) -> None:
        with self._changed:  # before it is closed: ``_arrived`` can only look at open ones
            self._unread.discard(request)
        super().shutdown_request(request)

    @contextmanager
    def answering(self, request: socket.socket | None = None) -> Iterator[None]:
        """Count a call from its first byte to its answer, so ``stop`` can wait for it. An idle connection isn't one."""
        with self._changed:
            self._calls += 1
            self._unread.discard(request)
        try:
            yield
        finally:
            with self._changed:
                self._calls -= 1
                self._changed.notify_all()

    def turn(self) -> AbstractContextManager[None]:
        """What a call scans in. Ask for it when the call begins: one that begins after Ctrl-C waits for the running scans,
        then goes one at a time in order. All at once, they would slow each other and the running ones down until none
        finishes in time.
        """
        return self._turn(self._stopping)

    @contextmanager
    def _turn(self, late: bool) -> Iterator[None]:
        with self._changed:
            if late:
                me = object()
                self._late.append(me)
                while self._scans or self._late[0] is not me:
                    self._changed.wait()
                self._late.popleft()
            self._scans += 1
        try:
            yield
        finally:
            with self._changed:
                self._scans -= 1
                self._changed.notify_all()

    def _arrived(self) -> int:
        """Calls to wait for: those being answered, and those whose bytes are here but whose thread hasn't got to them."""
        # As in socketserver: the default selector needs a file descriptor of its own, and a busy server may have none left.
        with self._changed, getattr(selectors, "PollSelector", selectors.SelectSelector)() as waiting:
            for request in self._unread:
                waiting.register(request, selectors.EVENT_READ)
            return self._calls + (len(waiting.select(0)) if self._unread else 0)

    def handle_timeout(self) -> None:
        self._queue_empty = True

    def _accept_queued(self, end: float) -> None:
        """Accept the connections the system has already queued; closing the server would reset them.

        At most one queue's length and not past ``end``, so many or slow calls can't hold up the stop.
        """
        self.timeout, self._queue_empty = 0, False
        for _ in range(self.request_queue_size):
            if self._queue_empty or self.presses > 1 or time.monotonic() >= end or self.fileno() < 0:
                break
            self.handle_request()

    def log(self, line: str) -> None:
        with self._stderr, suppress(OSError):  # whoever read stderr may be gone (Ctrl-C also stops a "| tee"); still answer
            _log(line)

    def _log_now(self, line: str) -> None:
        """Log from the thread that accepts calls or stops the server: leave the line out rather than wait for stderr."""
        if self._stderr.acquire(blocking=False):
            try:
                # As in socketserver: the default selector needs a file descriptor of its own, and there may be none left.
                with suppress(OSError, ValueError), getattr(selectors, "PollSelector", selectors.SelectSelector)() as selector:
                    selector.register(sys.stderr, selectors.EVENT_WRITE)
                    if selector.select(0):
                        _log(line[:200])  # short enough for a pipe that has room at all
            finally:
                self._stderr.release()

    def handle_error(self, request: object, client_address: object) -> None:
        with self._stderr, suppress(OSError):
            super().handle_error(request, client_address)

    def press(self, *_: object) -> None:
        """The Ctrl-C handler: only count it. A KeyboardInterrupt could land anywhere, also halfway through stopping."""
        self.presses += 1

    def run(self) -> bool:
        """Accept calls on a side thread until ``press``. False if that thread failed (Python has printed why)."""
        self._loop.start()
        while self._loop.is_alive() and not self.presses:
            self._loop.join(0.1)
        return bool(self.presses)

    def _tell(self) -> bool:
        if left := self._arrived():
            # On its own thread: a full stderr pipe would block the write, and with it the stop.
            line = f"finishing {left} call(s); press Ctrl-C again to stop now"
            try:
                threading.Thread(target=self.log, args=(line,), daemon=True).start()
            except (RuntimeError, MemoryError):  # no thread to be had
                self._log_now(line)
        return bool(left)

    def _wait(self, busy: Callable[[], int], end: float) -> None:
        with self._changed:
            while busy() and self.presses < 2 and (rest := end - time.monotonic()) > 0:
                self._changed.wait(min(rest, 0.1))

    def stop(self, wait: float = STOP_WAIT) -> bool:
        """Give the calls that arrived ``wait`` seconds (less on a second ``press``), then close and silence stderr.

        Python aborts ("Fatal Python error: _enter_buffered_busy") when it exits while a thread is writing to stderr.
        The lock is therefore kept: a call that is still running can't log any more. False when a thread is stuck
        writing to a full pipe, so the lock could not be had.
        """
        self._stopping = True
        if self._loop.is_alive():
            self.shutdown()
        told = self._tell()
        end = time.monotonic() + wait  # only now: on a loaded server the steps above can take a second
        self._wait(lambda: self._scans, end)  # first, because taking in more calls slows the running scans down
        self._accept_queued(end)
        self.server_close()
        if not told:
            self._tell()
        self._wait(self._arrived, end)
        return self._stderr.acquire(timeout=0.5)


def main(argv: list[str] | None = None) -> int:
    """The ``pagevet-serve`` command. Ctrl-C ends the process, so a program that embeds the server uses ``Server``."""
    parser = argparse.ArgumentParser(prog="pagevet-serve", description="Run PageVet as a local HTTP API.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8790)
    args = parser.parse_args(argv)
    server = Server((args.host, args.port), make_handler(lambda u: fetch(u, allow_private=False, max_bytes=MAX_BODY)))
    counting = signal.getsignal(signal.SIGINT) is signal.default_int_handler and threading.current_thread() is threading.main_thread()
    if counting:
        signal.signal(signal.SIGINT, server.press)
    server.log(f"http://{args.host}:{args.port} (POST /scan, /guard; GET /health)")
    try:
        if not server.run():
            return 1
    except KeyboardInterrupt:  # from a caller's own handler
        pass
    if not server.stop() or counting:
        # Leave now. A normal exit would put Python's own Ctrl-C handling back, so one more press could end in an error,
        # and it would wait for a stuck stderr. Answers that made the wait are already sent, and nothing else is open.
        os._exit(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
