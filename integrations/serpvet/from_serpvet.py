"""Turn SerpVet exports into PageVet's study input, so PageVet scans the pages search results and AI answers cite.

    python integrations/serpvet/from_serpvet.py serp.json answers.json --out search-results.json
    python integrations/serpvet/from_serpvet.py serp.json --kinds ai_overview,answer --out cited.json --provenance cited-provenance.json
    pagevet-study run "used trucks" --from-json search-results.json --out docs/bench/2026-12-03-field-used-trucks

Reads any JSON that SerpVet writes and that names a query: a Tavily-compatible ``/search`` answer, a ``research_search``
or ``search_and_read`` result, a ``serp`` snapshot (organic results, the AI Overview's references, People Also Ask
sources), an answer-engine row (``engine``, ``query``, ``citations``), a ``geo``/``track`` report, or a list of any of
these. Every http(s) URL under a ``url``, ``link``, ``source_url`` or ``final_url`` field is collected for the nearest
enclosing ``query`` and labelled by where it sat:

    ai_overview      references of Google's AI Overview (or AI Mode)
    answer           citations of an answer engine (the row's ``engine`` is kept in the provenance)
    people_also_ask  sources of People Also Ask answers
    search           organic results and everything else

The output is ``{"query": ["url", ...]}``: the input of ``pagevet-discover --from-json`` and ``pagevet-study run
--from-json``. ``--provenance`` also writes one row per (query, url, kind, engine), so a study's findings can be traced
back to the AI answer that cited the page. Nothing is fetched here; SerpVet's own data is not changed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KINDS = ("ai_overview", "answer", "people_also_ask", "search")
URL_KEYS = ("url", "link", "source_url", "final_url")
KIND_OF_KEY = {"ai_overview": "ai_overview", "ai_mode": "ai_overview", "references": None, "citations": "answer",
               "answers": "answer", "people_also_ask": "people_also_ask"}


def _is_http(value: object) -> bool:
    return isinstance(value, str) and value.startswith(("http://", "https://"))


def collect(data: object, query: str | None = None, kind: str = "search", engine: str | None = None) -> list[dict]:
    """Every (query, url, kind, engine) row under ``data``, in document order."""
    rows: list[dict] = []
    if isinstance(data, list):
        for item in data:
            rows += collect(item, query, kind, engine)
        return rows
    if not isinstance(data, dict):
        return rows
    if isinstance(data.get("query"), str) and data["query"].strip():
        query = data["query"].strip()
    if isinstance(data.get("engine"), str) and isinstance(data.get("citations"), list):
        engine, kind = data["engine"], ("ai_overview" if data["engine"].startswith("google_ai") else "answer")
    if query:
        for key in URL_KEYS:
            if _is_http(data.get(key)):
                rows.append({"query": query, "url": data[key], "kind": kind, **({"engine": engine} if engine else {})})
                break  # one URL per object: final_url and url name the same page
    for key, value in data.items():
        if isinstance(value, (dict, list)):
            sub = KIND_OF_KEY.get(key) or kind
            if key == "citations" and kind in ("ai_overview", "answer"):
                sub = kind  # an engine row's citations keep the row's kind (AI Mode counts as the AI Overview)
            rows += collect(value, query, sub, engine)
    return rows


def to_study_input(rows: list[dict], kinds: tuple[str, ...] = KINDS) -> dict[str, list[str]]:
    """``{"query": [urls]}``, keeping first-seen order and dropping repeats within a query."""
    out: dict[str, list[str]] = {}
    for r in rows:
        if r["kind"] in kinds and r["url"] not in out.setdefault(r["query"], []):
            out[r["query"]].append(r["url"])
    return {q: urls for q, urls in out.items() if urls}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="from_serpvet", description="SerpVet exports -> PageVet study input {query: [urls]}.")
    parser.add_argument("files", nargs="+", help="SerpVet JSON exports")
    parser.add_argument("--kinds", default=",".join(KINDS), help=f"which URLs to keep, comma-separated (default: all of {', '.join(KINDS)})")
    parser.add_argument("--out", metavar="FILE", help="write the study input to FILE (default: stdout)")
    parser.add_argument("--provenance", metavar="FILE", help="also write one row per (query, url, kind, engine) to FILE")
    args = parser.parse_args(argv)
    kinds = tuple(k.strip() for k in args.kinds.split(",") if k.strip())
    unknown = [k for k in kinds if k not in KINDS]
    if unknown:
        parser.error(f"unknown kind(s): {', '.join(unknown)}")
    rows = []
    for f in args.files:
        rows += collect(json.loads(Path(f).read_text(encoding="utf-8")))
    rows = [r for r in rows if r["kind"] in kinds]
    study = to_study_input(rows, kinds)
    text = json.dumps(study, indent=1) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    if args.provenance:
        Path(args.provenance).write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    counts = {k: sum(r["kind"] == k for r in rows) for k in kinds}
    sys.stderr.write(f"from_serpvet: {sum(map(len, study.values()))} URL(s) for {len(study)} quer{'y' if len(study) == 1 else 'ies'} "
                     f"({', '.join(f'{k} {n}' for k, n in counts.items())})\n")
    return 0 if study else 2


if __name__ == "__main__":
    raise SystemExit(main())
