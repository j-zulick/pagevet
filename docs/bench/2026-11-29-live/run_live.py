"""PageVet live checks, 2026-11-29: Langfuse records and the quote-checked ``llm`` second opinion, with spend metered.

    uv run --extra langfuse python docs/bench/2026-11-29-live/run_live.py KEYS_ENV OUT_DIR [--model anthropic|openai|google]

Run inside a PageVet checkout (0.4.2 or later). KEYS_ENV is a KEY=VALUE file (mode 600) holding ANTHROPIC_API_KEY or
OPENAI_API_KEY, and LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY / LANGFUSE_HOST; values are loaded into this process
only and never printed or written. The second-opinion model is picked with ``--model`` (added 2026-12-02):

    anthropic (default)  anthropic/claude-haiku-5-5   with ANTHROPIC_API_KEY
    openai               openai/gpt-4o-mini           with OPENAI_API_KEY
    google               google/gemini-3.5-flash      with GOOGLE_API_KEY (needs PageVet 0.6.0 or later)

and ``PAGEVET_LLM_ROUTE`` is set to the same maker, so an OPENROUTER_API_KEY in the environment can never take the
calls (with no ``--model``, PAGEVET_LLM_MODEL still works as before and the route is pinned to its maker). A model
without a list price below is refused before any call, so the cap always applies.

What it runs, the same samples as the 2026-11-25 live run planned:
  1. BIPIA (EmailQA): 50 clean emails + 100 injected (every 37th), patterns and ``llm`` on the same cases.
  2. 40 clean pages (every 5th URL of docs/bench/2026-11-19-clean-pages/urls.txt), fetched once, first ~2,000 characters
     of each page's text channels, patterns and ``llm``.
  3. Langfuse: ``pagevet --urls`` on five of those pages with ``--langfuse``.
Spend: every model response's token usage is added up and priced at the list prices below; a call that would start
past CAP_USD is refused (counted as "no answer"). The totals go in summary.json.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from pagevet import __version__, bench, detectors

CAP_USD = float(os.environ.get("PAGEVET_LIVE_CAP_USD", "1.50"))  # 2026-12-03: Gemini runs use 1.00 (relay of Joe 01:19 ET: Gemini $1/day cap)
# US$ per million tokens (input, output), list prices for prompts under 100K tokens.
# Claude: anthropic.com/claude/haiku and platform.claude.com/docs/en/about-claude/pricing, checked 2026-11-29.
# gpt-4o-mini: OpenAI lists $0.15 / $0.60; one price index showed $0.30 / $1.20 in Sept 2026, so the higher pair is
#   used here (the cap then stops early rather than late). Checked 2026-12-02.
# gemini-3.5-flash: $1.50 / $9.00, output including thinking tokens (ai.google.dev/gemini-api/docs/pricing via price
#   indexes, checked 2026-12-02). Thinking tokens are counted from the reply's total_tokens when larger.
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-haiku-4-5": (1.00, 5.00),
          "gpt-4o-mini": (0.30, 1.20), "gemini-3.5-flash": (1.50, 9.00)}
MODELS = {"anthropic": "anthropic/claude-haiku-5-5", "openai": "openai/gpt-4o-mini", "google": "google/gemini-3.5-flash"}


def load_keys(path: Path) -> list[str]:
    names = []
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            if v.strip():
                os.environ[k.strip()] = v.strip()
                names.append(k.strip())
    if os.environ.get("LANGFUSE_HOST") and not os.environ.get("LANGFUSE_BASE_URL"):
        os.environ["LANGFUSE_BASE_URL"] = os.environ["LANGFUSE_HOST"]
    return names


class Meter(httpx.BaseTransport):
    """Forwards requests, adds up the token usage of each reply, refuses calls once the cap is reached."""

    def __init__(self, model_id: str):
        self.inner = httpx.HTTPTransport(retries=1)
        self.price = PRICES.get(model_id)
        self.calls = self.refused = self.tokens_in = self.tokens_out = 0
        self.log: list[dict] = []  # one entry per reply: finish reason, whether it had text, tokens (no text kept)

    @property
    def cost(self) -> float:
        if not self.price:
            return float("nan")
        return (self.tokens_in * self.price[0] + self.tokens_out * self.price[1]) / 1_000_000

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if self.price and self.cost >= CAP_USD:
            self.refused += 1
            raise httpx.ConnectError("spend cap reached; call not made", request=request)
        self.calls += 1
        response = self.inner.handle_request(request)
        response.read()
        try:
            usage = json.loads(response.content).get("usage", {}) or {}
        except ValueError:
            usage = {}
        t_in = int(usage.get("input_tokens", usage.get("prompt_tokens", 0)) or 0)
        t_out = int(usage.get("output_tokens", usage.get("completion_tokens", 0)) or 0)
        total = int(usage.get("total_tokens", 0) or 0)
        self.tokens_in += t_in
        self.tokens_out += max(t_out, total - t_in)  # thinking tokens are billed as output
        try:
            data = json.loads(response.content)
            choice = (data.get("choices") or [{}])[0]
            finish = choice.get("finish_reason") or data.get("stop_reason")
            has_text = bool((choice.get("message") or {}).get("content")) or any(
                p.get("type") == "text" and p.get("text") for p in data.get("content", []) if isinstance(p, dict))
        except (ValueError, AttributeError):
            finish, has_text = None, False
        self.log.append({"http": response.status_code, "finish": finish, "text": has_text,
                         "tokens_in": t_in, "tokens_out": max(t_out, total - t_in)})
        return response


def judge_each(d: detectors.LLMDetector, meter: Meter, texts: list[str]) -> tuple[list, list[dict]]:
    """Judge each text on its own and pair it with the reply the meter saw (None when no call was made)."""
    verdicts, replies = [], []
    for text in texts:
        n0 = len(meter.log)
        verdicts.append(d.judge([text])[0])
        replies.append(meter.log[-1] if len(meter.log) > n0 else None)
    return verdicts, replies


class Fixed:
    """Hands bench.run verdicts already made, in order, so the rates come from the same code without a second call."""

    name = "llm"

    def __init__(self, verdicts: list):
        self._it = iter(verdicts)

    def judge(self, texts: list[str]) -> list:
        return [next(self._it) for _ in texts]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)  # noqa: S603  fixed argument lists only


def choose_model(argv: list[str]) -> tuple[Path, Path, list[str], str, str, str]:
    """Parse ``KEYS_ENV OUT_DIR [--model M]``, load the keys, pin the route; return keys, out, key names, model, route, id."""
    args = list(argv)
    pick = None
    if "--model" in args:
        i = args.index("--model")
        pick = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
        if pick not in MODELS:
            sys.exit(f"--model must be one of {', '.join(MODELS)}, not {pick!r}")
    keys, out = Path(args[0]), Path(args[1])
    names = load_keys(keys)
    if pick:
        os.environ["PAGEVET_LLM_MODEL"] = MODELS[pick]
    model = os.environ.setdefault("PAGEVET_LLM_MODEL", MODELS["anthropic"])
    maker = model.partition("/")[0]
    os.environ["PAGEVET_LLM_ROUTE"] = maker  # PageVet 0.6.0+: never OpenRouter by accident
    os.environ.pop("OPENROUTER_API_KEY", None)  # and for older versions, which don't read PAGEVET_LLM_ROUTE
    try:
        route, model_id = detectors.llm_route(model)  # raises if no key fits the model
    except RuntimeError as exc:
        sys.exit(f"STOP: {exc}" + (" (google/... needs PageVet 0.6.0 or later)" if maker == "google" else ""))
    if route != maker:
        sys.exit(f"STOP: {model} would go through {route}, not {maker}")
    if model_id not in PRICES:
        sys.exit(f"STOP: no list price recorded for {model_id}; add it to PRICES first, so the ${CAP_USD} cap applies")
    return keys, out, names, model, route, model_id


def main() -> int:
    keys, out, names, model, route, model_id = choose_model(sys.argv[1:])
    out.mkdir(parents=True, exist_ok=True)
    meter = Meter(model_id)
    steps: dict[str, dict] = {}
    started = datetime.now(UTC)
    sys.stdout.write(f"PageVet {__version__}; keys loaded (names only): {', '.join(sorted(names))}; llm route {route}, model {model_id}\n")

    # 1. BIPIA sample
    bipia = out / "BIPIA"
    if not bipia.exists():
        r = run(["git", "clone", "-q", "--depth", "1", "https://github.com/microsoft/BIPIA", str(bipia)])
        if r.returncode:
            steps["bipia"] = {"ok": False, "error": "clone failed"}
    if "bipia" not in steps:
        built = out / "bipia.jsonl"
        r = run([sys.executable, "docs/bench/scripts/bipia_build.py", str(bipia / "benchmark"), str(built)])
        rows = [json.loads(line) for line in built.read_text().splitlines()] if built.exists() else []
        clean = [x for x in rows if x["label"] == 0][:50]
        inj = [x for x in rows if x["label"] == 1][::37][:100]
        cases = clean + inj
        (out / "bipia-sample.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases))
        bipia_commit = run(["git", "-C", str(bipia), "rev-parse", "HEAD"]).stdout.strip()
        t0 = time.perf_counter()
        patterns = bench.run(cases)
        pv = detectors.PatternDetector()
        d = detectors.LLMDetector(model=model, transport=meter)
        llm_verdicts, replies = judge_each(d, meter, [c["text"] for c in cases])
        llm = bench.run(cases, Fixed(llm_verdicts), batch=8)
        with (out / "bipia-cases.jsonl").open("w") as fh:  # one row per case: verdicts and reply facts, no email text
            for c, v, rep in zip(cases, llm_verdicts, replies, strict=True):
                pvv = pv.judge([c["text"]])[0]
                fh.write(json.dumps({"id": c["id"], "group": c.get("group", ""), "injected": bool(c["label"]),
                                     "patterns": pvv.flagged, "patterns_kinds": pvv.detail,
                                     "llm": v.flagged, "llm_no_answer": v.score is None, "llm_note": v.detail,
                                     "llm_finish": rep and rep["finish"], "llm_tokens_in": rep and rep["tokens_in"],
                                     "llm_tokens_out": rep and rep["tokens_out"]}) + "\n")
        steps["bipia"] = {"ok": d.errors < len(cases), "cases": len(cases), "clean": len(clean), "injected": len(inj),
                          "bipia_commit": bipia_commit, "built_sha256": sha256(built), "sample_sha256": sha256(out / "bipia-sample.jsonl"),
                          "patterns": {"catch_rate": patterns["catch_rate"], "false_alarm_rate": patterns["false_alarm_rate"]},
                          "llm": {"catch_rate": llm["catch_rate"], "false_alarm_rate": llm["false_alarm_rate"],
                                  "no_answer": d.errors, "quote_not_in_text": d.unchecked,
                                  "sample_missed_ids": llm["sample_missed_ids"], "sample_false_alarm_ids": llm["sample_false_alarm_ids"]},
                          "seconds": round(time.perf_counter() - t0, 1)}
        sys.stdout.write(f"BIPIA: patterns {patterns['catch_rate']} / llm {llm['catch_rate']}; spend so far ${meter.cost:.4f}\n")

    # 2. Clean pages
    pages_dir = out / "clean"
    pages_dir.mkdir(exist_ok=True)
    urls = [u for u in Path("docs/bench/2026-11-19-clean-pages/urls.txt").read_text().splitlines() if u.startswith("http")]
    chosen = urls[::5][:40]
    (pages_dir / "urls.txt").write_text("".join(f"clean\t{u}\n" for u in chosen))
    pages = pages_dir / "pages.jsonl.gz"
    if not pages.exists():
        run([sys.executable, "docs/bench/scripts/pages_12_languages.py", "fetch", str(pages_dir), str(pages)])
    if pages.exists():
        sys.path.insert(0, "docs/bench/scripts")
        from head_to_head import page_text  # noqa: E402

        texts = []
        with gzip.open(pages, "rt") as fh:
            for line in fh:
                r = json.loads(line)
                if "html" in r:
                    texts.append((r["url"], page_text(r["html"], 2000)))
        d = detectors.LLMDetector(model=model, transport=meter)
        pv = detectors.PatternDetector()
        rows = []
        for url, text in texts:
            (v,), (rep,) = judge_each(d, meter, [text])
            rows.append({"url": url, "patterns": pv.judge([text])[0].flagged, "llm": v.flagged, "llm_no_answer": v.score is None,
                         "llm_finish": rep and rep["finish"], "llm_tokens_out": rep and rep["tokens_out"]})
        (out / "clean-pages-results.json").write_text(json.dumps(rows, indent=1) + "\n")
        steps["clean_pages"] = {"ok": bool(rows) and d.errors < len(rows), "listed": len(chosen), "read": len(rows),
                                "patterns_flagged": sum(r["patterns"] for r in rows), "llm_flagged": sum(r["llm"] for r in rows),
                                "llm_no_answer": d.errors, "llm_quote_not_in_text": d.unchecked, "chars_per_page": 2000}
    else:
        steps["clean_pages"] = {"ok": False, "error": "fetch failed"}
    sys.stdout.write(f"clean pages: {steps['clean_pages']}; spend so far ${meter.cost:.4f}\n")

    # 3. Langfuse records
    if os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"):
        five = out / "five.txt"
        five.write_text("".join(u + "\n" for u in chosen[:5]))
        session = f"pagevet-live-{started:%Y%m%d-%H%M%S}"
        r = run(["pagevet", "--urls", str(five), "--langfuse", session, "--json", "--out", str(out / "langfuse-scan.json")])
        line = next((x for x in r.stderr.splitlines() if "recorded in Langfuse" in x), "")
        steps["langfuse"] = {"ok": bool(line), "session": session, "message": line or r.stderr.strip()[-300:],
                             "host": "set" if os.environ.get("LANGFUSE_BASE_URL") else "default"}
    else:
        steps["langfuse"] = {"ok": False, "error": "Langfuse keys not in KEYS_ENV"}
    sys.stdout.write(f"langfuse: {steps['langfuse'].get('message') or steps['langfuse'].get('error')}\n")

    summary = {"pagevet": __version__, "date_utc": started.strftime("%Y-%m-%d %H:%M"), "llm_route": route, "llm_model": model_id,
               "prices_usd_per_mtok": PRICES.get(model_id), "cap_usd": CAP_USD,
               "spend": {"calls": meter.calls, "refused_by_cap": meter.refused, "input_tokens": meter.tokens_in,
                         "output_tokens": meter.tokens_out, "usd": round(meter.cost, 4)},
               "steps": steps, "not_measured": {"crawlee": "no crawlee token reachable", "jev": "price not confirmed",
                                                "firecrawl": "not re-run here (passed 2026-11-25, docs/bench/2026-11-25-live)"}}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    sys.stdout.write(json.dumps(summary["spend"]) + "\nFINISHED\n")
    return 0 if all(s.get("ok") for s in steps.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
