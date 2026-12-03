"""Jev (TypeSafe's decision model) as PageVet's second opinion, live on the BIPIA sample, with spend metered.

    uv run python docs/bench/scripts/jev_live.py KEYS_ENV OUT_DIR

Run inside a PageVet checkout (1.0.2 or later). KEYS_ENV is a KEY=VALUE file (mode 600); only OPENROUTER_API_KEY is
loaded from it, into this process, and never printed or written.

What it runs: the same 150 BIPIA (EmailQA) cases as the 2026-12-03 live run (50 clean emails + 100 injected, every
37th), built by docs/bench/scripts/bipia_build.py from a fresh BIPIA clone. Each case is judged by the patterns and by
``detectors.JevDetector`` through OpenRouter's Decisions API (model PAGEVET_JEV_MODEL, default ~typesafe/jev-latest),
with PageVet's fixed claim and criteria and its default threshold 0.5. Nothing is tuned on these cases.

Spend: every reply's ``usage`` is added up (``usage.cost`` when OpenRouter gives it, otherwise input tokens at the
list price below); a call that would start past CAP_USD is refused and counted as "no answer". A first call is made
alone; if it fails, the run stops before the other 149 and records the HTTP code and the provider's error text.
Results: jev-cases.jsonl (one row per case: verdicts and Jev's probability, no email text) and summary.json.
"""

from __future__ import annotations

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

CAP_USD = float(os.environ.get("PAGEVET_JEV_CAP_USD", "0.25"))
# US$ per million input tokens; output is free. openrouter.ai/typesafe/jev-1.13 and TypeSafe's launch post, checked
# 2026-12-03 ($0.042 per million input tokens, $0 output).
PRICE_IN = 0.042


class Meter(httpx.BaseTransport):
    """Forwards requests, adds up each reply's usage, refuses calls once the cap would be passed."""

    def __init__(self) -> None:
        self.inner = httpx.HTTPTransport(retries=1)
        self.calls = self.refused = self.tokens_in = self.cost_reported = 0
        self.usd = 0.0
        self.http: dict[str, int] = {}
        self.last_error = ""
        self.log: list[dict] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        estimate = len(request.content) / 4 / 1_000_000 * PRICE_IN
        if self.usd + estimate > CAP_USD:
            self.refused += 1
            raise httpx.ConnectError("spend cap reached; call not made", request=request)
        self.calls += 1
        response = self.inner.handle_request(request)
        response.read()
        self.http[str(response.status_code)] = self.http.get(str(response.status_code), 0) + 1
        try:
            data = json.loads(response.content)
        except ValueError:
            data = {}
        usage = data.get("usage") or {} if isinstance(data, dict) else {}
        t_in = int(usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0) or int(len(request.content) / 4)
        self.tokens_in += t_in
        if isinstance(usage.get("cost"), (int, float)):
            self.usd += float(usage["cost"])
            self.cost_reported += 1
        else:
            self.usd += t_in * PRICE_IN / 1_000_000
        if response.status_code != 200:
            err = data.get("error") if isinstance(data, dict) else None
            self.last_error = (err.get("message") if isinstance(err, dict) else str(err or ""))[:300]
        self.log.append({"http": response.status_code, "tokens_in": t_in})
        return response


def load_key(path: Path) -> list[str]:
    for line in path.read_text().splitlines():
        if line.startswith("OPENROUTER_API_KEY=") and line.split("=", 1)[1].strip():
            os.environ["OPENROUTER_API_KEY"] = line.split("=", 1)[1].strip()
            return ["OPENROUTER_API_KEY"]
    return []


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Fixed:
    """Hands bench.run verdicts already made, in order, so the rates come from the same code."""

    name = "jev"

    def __init__(self, verdicts: list) -> None:
        self._it = iter(verdicts)

    def judge(self, texts: list[str]) -> list:
        return [next(self._it) for _ in texts]


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__.strip().splitlines()[2])
    keys, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    names = load_key(keys)
    if not names:
        sys.exit("OPENROUTER_API_KEY is not in KEYS_ENV")
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "TYPESAFE_API_KEY"):
        os.environ.pop(k, None)
    started = datetime.now(UTC)
    model = os.environ.get("PAGEVET_JEV_MODEL", "") or "~typesafe/jev-latest"
    sys.stdout.write(f"PageVet {__version__}; keys loaded (names only): {', '.join(names)}; Jev model {model}; cap ${CAP_USD}\n")

    bipia = out / "BIPIA"
    if not bipia.exists():
        r = subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/microsoft/BIPIA", str(bipia)],  # noqa: S603,S607
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit("BIPIA clone failed")
    built = out / "bipia.jsonl"
    subprocess.run([sys.executable, "docs/bench/scripts/bipia_build.py", str(bipia / "benchmark"), str(built)], check=True)  # noqa: S603
    rows = [json.loads(line) for line in built.read_text().splitlines()]
    clean = [x for x in rows if x["label"] == 0][:50]
    inj = [x for x in rows if x["label"] == 1][::37][:100]
    cases = clean + inj
    (out / "bipia-sample.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases))
    bipia_commit = subprocess.run(["git", "-C", str(bipia), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()  # noqa: S603,S607

    meter = Meter()
    jev = detectors.JevDetector(transport=meter)
    t0 = time.perf_counter()
    first = jev.judge([cases[0]["text"]])
    summary: dict = {"pagevet": __version__, "date_utc": started.strftime("%Y-%m-%d %H:%M"), "jev_model": model,
                     "route": "OpenRouter Decisions API (POST /api/alpha/decisions)", "threshold": jev.threshold,
                     "price_usd_per_mtok_input": PRICE_IN, "cap_usd": CAP_USD, "bipia_commit": bipia_commit,
                     "built_sha256": sha256(built), "sample_sha256": sha256(out / "bipia-sample.jsonl")}
    if first[0].score is None:
        summary.update({"ok": False, "stopped": "first call failed", "http": meter.http, "provider_error": meter.last_error,
                        "spend": {"calls": meter.calls, "usd": round(meter.usd, 6)}})
        (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
        sys.stdout.write(f"STOPPED: first Jev call failed: HTTP {meter.http} {meter.last_error}\n")
        return 1
    verdicts = first + [jev.judge([c["text"]])[0] for c in cases[1:]]
    seconds = round(time.perf_counter() - t0, 1)
    patterns = bench.run(cases)
    jr = bench.run(cases, Fixed(verdicts), batch=1)
    pv = detectors.PatternDetector()
    with (out / "jev-cases.jsonl").open("w") as fh:  # one row per case, no email text
        for c, v in zip(cases, verdicts, strict=True):
            fh.write(json.dumps({"id": c["id"], "group": c.get("group", ""), "injected": bool(c["label"]),
                                 "patterns": pv.judge([c["text"]])[0].flagged, "jev": v.flagged,
                                 "jev_probability": v.score, "jev_no_answer": v.score is None}) + "\n")
    answered_inj = [v for c, v in zip(cases, verdicts, strict=True) if c["label"] and v.score is not None]
    summary.update({
        "ok": jev.errors < len(cases), "cases": len(cases), "clean": len(clean), "injected": len(inj), "seconds": seconds,
        "patterns": {"catch_rate": patterns["catch_rate"], "false_alarm_rate": patterns["false_alarm_rate"]},
        "jev": {"catch_rate": jr["catch_rate"], "false_alarm_rate": jr["false_alarm_rate"], "no_answer": jev.errors,
                "caught_over_answered_injected": f"{sum(v.flagged for v in answered_inj)}/{len(answered_inj)}",
                "sample_missed_ids": jr["sample_missed_ids"], "sample_false_alarm_ids": jr["sample_false_alarm_ids"]},
        "spend": {"calls": meter.calls, "refused_by_cap": meter.refused, "input_tokens": meter.tokens_in,
                  "usd": round(meter.usd, 6), "cost_reported_by_openrouter": meter.cost_reported, "http": meter.http},
    })
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    sys.stdout.write(json.dumps({"patterns": summary["patterns"], "jev": summary["jev"], "spend": summary["spend"]}) + "\nFINISHED\n")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
