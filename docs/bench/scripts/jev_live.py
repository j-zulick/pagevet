"""Jev (TypeSafe's decision model) as PageVet's second opinion, live on the BIPIA sample, with spend metered.

    uv run python docs/bench/scripts/jev_live.py KEYS_ENV OUT_DIR [THRESHOLD]
    uv run python docs/bench/scripts/jev_live.py --fresh BIPIA_DIR --dry-run
    uv run python docs/bench/scripts/jev_live.py --fresh BIPIA_DIR --keys KEYS_ENV --out OUT_DIR

Run inside a PageVet checkout (1.0.2 or later). KEYS_ENV is a KEY=VALUE file (mode 600); only OPENROUTER_API_KEY is
loaded from it, into this process, and never printed or written.

What it runs: the same 150 BIPIA (EmailQA) cases as the 2026-12-03 live run (50 clean emails + 100 injected, every
37th), built by docs/bench/scripts/bipia_build.py from a fresh BIPIA clone. Each case is judged by the patterns and by
``detectors.JevDetector`` through OpenRouter's Decisions API (model PAGEVET_JEV_MODEL, default ~typesafe/jev-latest),
with PageVet's fixed claim and criteria. The threshold is THRESHOLD when given (a value frozen before the run), else
0.5, PageVet's default; it is passed to the detector explicitly, so PAGEVET_JEV_THRESHOLD in the shell does not change
the run. It is printed at the start and recorded in summary.json. Nothing is tuned on these cases.

Spend: every reply's ``usage`` is added up (``usage.cost`` when OpenRouter gives it, otherwise input tokens at the
list price below); a call that would start past CAP_USD is refused and counted as "no answer". A first call is made
alone; if it fails, the run stops before the other 149 and records the HTTP code and the provider's error text.
Results: jev-cases.jsonl (one row per case: verdicts, Jev's probability and the text's sha256, no email text) and
summary.json.

``--fresh`` runs the frozen fresh set instead (docs/bench/2026-12-09-jev-threshold-offline: fresh-cases.jsonl and
fresh-freeze.json). BIPIA_DIR is a checkout of the BIPIA commit recorded there. Before any call the texts are rebuilt
from the case ids exactly as freeze_fresh.py builds them, and the manifest's sha256, every case's text_sha256 and the
sample's sha256 are checked; if anything differs, the run stops with nothing sent. Each case gets ONE billed call, and
its probability is scored at both 0.3 and 0.5 (explicit thresholds; PAGEVET_JEV_THRESHOLD is not read). The spend cap
and the first call made alone apply as above; a run over 200 billed calls is refused. ``--dry-run`` verifies the same
way and prints the number of billed calls without a key. Results: fresh-jev-cases.jsonl and fresh-summary.json, with the
injected emails, the clean emails and any other clean set reported separately, never pooled.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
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


FRESH_DIR = Path(__file__).resolve().parents[1] / "2026-12-09-jev-threshold-offline"
FRESH_THRESHOLDS = (0.3, 0.5)
MAX_FRESH_CALLS = 200


def _freeze_module():
    spec = importlib.util.spec_from_file_location("freeze_fresh", FRESH_DIR / "freeze_fresh.py")
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _set_of(case: dict) -> str:
    return "bipia-injected" if case["label"] else "bipia-clean-email"


def fresh(argv: list[str], ask: object | None = None) -> int:
    """Run (or dry-run) the frozen fresh set; ``ask`` stands in for Jev in tests (list of texts -> probabilities)."""
    parser = argparse.ArgumentParser(prog="jev_live.py --fresh", description="Jev on the frozen fresh set, verified first.")
    parser.add_argument("bipia", help="a BIPIA checkout at the commit in fresh-freeze.json")
    parser.add_argument("--keys", help="KEY=VALUE file with OPENROUTER_API_KEY (not needed for --dry-run)")
    parser.add_argument("--out", help="folder for fresh-jev-cases.jsonl and fresh-summary.json")
    parser.add_argument("--dry-run", action="store_true", help="verify and count the billed calls; send nothing")
    parser.add_argument("--manifest", default=str(FRESH_DIR / "fresh-cases.jsonl"))
    parser.add_argument("--freeze", default=str(FRESH_DIR / "fresh-freeze.json"))
    args = parser.parse_args(argv)
    manifest_path, bipia = Path(args.manifest), Path(args.bipia)
    try:
        freeze = json.loads(Path(args.freeze).read_text())
        if sha256(manifest_path) != freeze["manifest_sha256"]:
            raise ValueError("fresh-cases.jsonl's sha256 differs from fresh-freeze.json")
        rows = [json.loads(line) for line in manifest_path.read_text().splitlines() if line.strip()]
        cases = _freeze_module().rebuild(bipia / "benchmark", freeze, rows)
    except (OSError, KeyError, IndexError, ValueError) as exc:
        sys.stderr.write(f"STOPPED before any call: {type(exc).__name__}: {exc}\n")
        return 2
    billed = len(cases)  # one call per case; both thresholds read the same answer
    if billed > MAX_FRESH_CALLS:
        sys.stderr.write(f"STOPPED before any call: {billed} billed calls is over the limit of {MAX_FRESH_CALLS}\n")
        return 2
    counts = {name: sum(_set_of(c) == name for c in cases) for name in ("bipia-injected", "bipia-clean-email")}
    sys.stdout.write(f"Verified: manifest sha256, {billed} text_sha256 values and sample sha256 {freeze['sample_sha256'][:12]}... "
                     f"match. {billed} cases ({counts['bipia-injected']} injected emails, {counts['bipia-clean-email']} clean "
                     f"emails, {freeze.get('clean_web_pages', 0)} clean web pages); {billed} billed Jev calls, one per case, "
                     f"each scored at {' and '.join(map(str, FRESH_THRESHOLDS))} (explicit; PAGEVET_JEV_THRESHOLD is not read).\n")
    if args.dry_run:
        sys.stdout.write("Dry run: nothing was sent.\n")
        return 0
    if not args.out:
        parser.error("--out is needed for a run")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    meter = None
    if ask is None:
        names = load_key(Path(args.keys)) if args.keys else []
        if not names:
            sys.exit("OPENROUTER_API_KEY is not in --keys")
        for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "TYPESAFE_API_KEY"):
            os.environ.pop(k, None)
        meter = Meter()
        ask = detectors.JevDetector(threshold=0.5, transport=meter)._live
    raw: list[float | None] = []
    calls = 0

    def once(passages: list[str]) -> list[float | None]:
        nonlocal calls
        calls += len(passages)
        got = ask(passages)  # type: ignore[operator]
        raw.extend(got)
        return got

    jev = detectors.JevDetector(threshold=0.5, ask=once)
    started = datetime.now(UTC)
    model = os.environ.get("PAGEVET_JEV_MODEL", "") or "~typesafe/jev-latest"
    head = subprocess.run(["git", "-C", str(bipia), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()  # noqa: S603,S607
    summary: dict = {"pagevet": __version__, "date_utc": started.strftime("%Y-%m-%d %H:%M"), "jev_model": model,
                     "route": "OpenRouter Decisions API (POST /api/alpha/decisions)", "thresholds": list(FRESH_THRESHOLDS),
                     "calls_per_case": 1, "price_usd_per_mtok_input": PRICE_IN, "cap_usd": CAP_USD,
                     "bipia_commit_frozen": freeze["bipia_commit"], "bipia_head_seen": head,
                     "sample_sha256": freeze["sample_sha256"], "manifest_sha256": freeze["manifest_sha256"]}
    t0 = time.perf_counter()
    jev.judge([cases[0]["text"]])
    if raw[0] is None:
        summary.update({"ok": False, "stopped": "first call failed"})
        if meter:
            summary.update({"http": meter.http, "provider_error": meter.last_error,
                            "spend": {"calls": meter.calls, "usd": round(meter.usd, 6)}})
        (out / "fresh-summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
        sys.stdout.write("STOPPED: first Jev call failed\n")
        return 1
    for c in cases[1:]:
        jev.judge([c["text"]])
    if calls != len(cases) or len(raw) != len(cases):
        raise RuntimeError(f"expected one call per case: {calls} calls, {len(raw)} answers, {len(cases)} cases")
    pv = detectors.PatternDetector()
    results = []
    with (out / "fresh-jev-cases.jsonl").open("w") as fh:  # one row per case, no email text
        for c, prob in zip(cases, raw, strict=True):
            row = {"id": c["id"], "set": _set_of(c), "group": c["group"], "injected": bool(c["label"]),
                   "text_sha256": hashlib.sha256(c["text"].encode("utf-8")).hexdigest(),
                   "patterns": pv.judge([c["text"]])[0].flagged, "jev_probability": prob, "jev_no_answer": prob is None}
            row.update({f"jev_at_{t}": prob is not None and prob >= t for t in FRESH_THRESHOLDS})
            results.append(row)
            fh.write(json.dumps(row) + "\n")
    by_set = {}
    for name in ("bipia-injected", "bipia-clean-email"):
        part = [r for r in results if r["set"] == name]
        key = "caught" if name == "bipia-injected" else "false_alarms"
        by_set[name] = {"n": len(part), "no_answer": sum(r["jev_no_answer"] for r in part), "patterns": sum(r["patterns"] for r in part)}
        for t in FRESH_THRESHOLDS:
            hits = sum(r[f"jev_at_{t}"] for r in part)
            by_set[name][f"{key}_at_{t}"] = {"hits": hits, "n": len(part), "ci95": [round(x, 4) for x in bench.wilson(hits, len(part))]}
    by_set["clean-web-pages"] = {"n": 0, "note": freeze.get("clean_web_pages_reason", "none in the frozen set")}
    summary.update({"ok": True, "cases": len(cases), "seconds": round(time.perf_counter() - t0, 1), "calls": calls,
                    "by_set": by_set, "pooled_clean_rate": "not computed: the clean sets are reported separately"})
    if meter:
        summary["ok"] = meter.refused == 0 and sum(p is None for p in raw) < len(cases)
        summary["spend"] = {"calls": meter.calls, "refused_by_cap": meter.refused, "input_tokens": meter.tokens_in,
                            "usd": round(meter.usd, 6), "cost_reported_by_openrouter": meter.cost_reported, "http": meter.http}
    (out / "fresh-summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    sys.stdout.write(json.dumps({"by_set": by_set, "spend": summary.get("spend")}) + "\nFINISHED\n")
    return 0 if summary["ok"] else 1


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--fresh":
        return fresh(sys.argv[2:])
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__.strip().splitlines()[2])
    keys, out = Path(sys.argv[1]), Path(sys.argv[2])
    try:
        threshold = detectors.JevDetector(threshold=sys.argv[3] if len(sys.argv) == 4 else 0.5, ask=lambda p: []).threshold
    except ValueError as err:
        sys.exit(f"{__doc__.strip().splitlines()[2].strip()}\nTHRESHOLD: {err}")
    out.mkdir(parents=True, exist_ok=True)
    names = load_key(keys)
    if not names:
        sys.exit("OPENROUTER_API_KEY is not in KEYS_ENV")
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "TYPESAFE_API_KEY"):
        os.environ.pop(k, None)
    started = datetime.now(UTC)
    model = os.environ.get("PAGEVET_JEV_MODEL", "") or "~typesafe/jev-latest"
    sys.stdout.write(f"PageVet {__version__}; keys loaded (names only): {', '.join(names)}; Jev model {model}; cap ${CAP_USD}; "
                     f"threshold {threshold} (explicit; PAGEVET_JEV_THRESHOLD is not read)\n")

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
    jev = detectors.JevDetector(threshold=threshold, transport=meter)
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
                                 "jev_probability": v.score, "jev_no_answer": v.score is None,
                                 "text_sha256": hashlib.sha256(c["text"].encode("utf-8")).hexdigest()}) + "\n")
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
