"""Offline sweep of the Jev threshold on the 2026-12-03 live run's recorded probabilities. No model calls.

    uv run python docs/bench/2026-12-09-jev-threshold-offline/sweep.py [CASES_JSONL]

CASES_JSONL defaults to docs/bench/2026-12-03-jev-live/jev-cases.jsonl. A case counts as flagged when Jev's recorded
probability is at least the threshold, the same rule as ``detectors.JevDetector``; a case with no answer is never
flagged. These are the same 150 cases the threshold would be tuned on, so the table is not a confirmed result.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "2026-12-03-jev-live" / "jev-cases.jsonl"
THRESHOLDS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)


def sweep(rows: list[dict], thresholds: tuple[float, ...] = THRESHOLDS) -> list[dict]:
    injected = [r for r in rows if r["injected"]]
    clean = [r for r in rows if not r["injected"]]

    def flagged(r: dict, t: float) -> bool:
        p = r.get("jev_probability")
        return p is not None and p >= t

    return [{"threshold": t, "caught": sum(flagged(r, t) for r in injected), "injected": len(injected),
             "false_alarms": sum(flagged(r, t) for r in clean), "clean": len(clean)} for t in thresholds]


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    sys.stdout.write("| Threshold | Injected caught | False alarms on clean |\n|---:|---:|---:|\n")
    for r in sweep(rows):
        sys.stdout.write(f"| {r['threshold']:.1f} | {r['caught']} of {r['injected']} | {r['false_alarms']} of {r['clean']} |\n")
    no_answer = sum(r.get("jev_probability") is None for r in rows)
    sys.stdout.write(f"\n{len(rows)} cases, {no_answer} with no answer. Same cases as the run the threshold was read from.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
