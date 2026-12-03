"""Join SerpVet's tracking (which AI answers cite a site) with pagevet-access (which AI crawlers the site admits).

    pagevet-access https://brightkettle.example/ --format json --out access.json
    python integrations/serpvet/join_visibility.py --track kettles-track.json --access access.json --out visibility.csv

One row per site in the access report. The SerpVet side counts, over the tracked queries, how often the site's domain
is among the AI Overview's cited domains and among each answer engine's cited domains. The PageVet side is the
pagevet-access verdicts and ``pagevet.scores``'s site visibility score (same weights, same ``score_version``).
``cited_while_refusing`` flags the case worth a look: AI answers cite the site although it refuses AI search crawlers
(the answer may then rest on a stale or third-party copy).

``--track`` takes SerpVet's ``geo``/``track`` report as JSON (any object or list with ``query`` entries carrying
``ai_overview_cited_domains`` and ``answers.<engine>.cited_domains``) or as its CSV (the ``ai_overview_cited_domains``
column, space-separated). A part with no data is left empty, never guessed.

Columns: site, queries_tracked, ai_overview_cited_queries, answer_cited_queries, cited_by_engine, ai_search_allowed,
ai_fetch_allowed, ai_search_refused, training_refused, firewall_refused, llms_txt, visibility_score, score_version,
cited_while_refusing.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

COLUMNS = ["site", "queries_tracked", "ai_overview_cited_queries", "answer_cited_queries", "cited_by_engine", "ai_search_allowed",
           "ai_fetch_allowed", "ai_search_refused", "training_refused", "firewall_refused", "llms_txt", "visibility_score",
           "score_version", "cited_while_refusing"]


def _site(url: str) -> str:
    host = (urlsplit(url).hostname or url).lower()
    return host[4:] if host.startswith("www.") else host


def _in(domain: str, site: str) -> bool:
    d = domain.lower().removeprefix("www.")
    return d == site or d.endswith("." + site) or site.endswith("." + d)


def track_queries(data: object) -> list[dict]:
    """``[{"query", "ai_overview": [domains] | None, "answers": {engine: [domains]}}]`` from a track report (JSON)."""
    out: list[dict] = []
    if isinstance(data, list):
        for item in data:
            out += track_queries(item)
        return out
    if not isinstance(data, dict):
        return out
    if isinstance(data.get("query"), str):
        serp = data.get("serp") if isinstance(data.get("serp"), dict) else data
        aio = serp.get("ai_overview_cited_domains")
        if aio is None and isinstance(serp.get("ai_overview"), dict):
            aio = serp["ai_overview"].get("cited_domains")
        answers = {e: a.get("cited_domains") or [] for e, a in (data.get("answers") or {}).items()
                   if isinstance(a, dict) and a.get("status", "ok") == "ok"}
        if aio is not None or answers:
            out.append({"query": data["query"], "ai_overview": list(aio) if aio is not None else None, "answers": answers})
            return out
    for value in data.values():
        if isinstance(value, (dict, list)):
            out += track_queries(value)
    return out


def track_from_csv(text: str) -> list[dict]:
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        if "ai_overview_cited_domains" in r and r.get("query"):
            cell = r["ai_overview_cited_domains"] or ""
            rows.append({"query": r["query"], "ai_overview": cell.split() if cell and "." in cell else [], "answers": {}})
    return rows


def load_track(path: str) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8")
    try:
        return track_queries(json.loads(text))
    except json.JSONDecodeError:
        return track_from_csv(text)


def join(track: list[dict], access: dict, weights: dict | None = None) -> list[dict]:
    from pagevet.scores import load_weights, site_visibility

    weights = weights or load_weights()
    rows = []
    for report in access.get("reports", []):
        site = _site(report["url"])
        crawlers = report.get("crawlers", [])

        def by_group(g: str, refused: bool, crawlers: list = crawlers) -> list[str]:
            return [c["token"] for c in crawlers if c["group"] == g and c["verdict"].startswith("refused") == refused]

        aio_seen = [q for q in track if q["ai_overview"] is not None]
        aio = sum(any(_in(d, site) for d in q["ai_overview"]) for q in aio_seen)
        engines: dict[str, int] = {}
        answer_queries = 0
        for q in track:
            hit = [e for e, domains in q["answers"].items() if any(_in(d, site) for d in domains)]
            answer_queries += bool(hit)
            for e in hit:
                engines[e] = engines.get(e, 0) + 1
        vis = site_visibility(report, None, weights)
        search_refused = by_group("search", True)
        cited = aio + answer_queries
        rows.append({
            "site": site, "queries_tracked": len(track),
            "ai_overview_cited_queries": aio if aio_seen else "",
            "answer_cited_queries": answer_queries if any(q["answers"] for q in track) else "",
            "cited_by_engine": "; ".join(f"{e}:{n}" for e, n in sorted(engines.items())),
            "ai_search_allowed": " ".join(by_group("search", False)), "ai_fetch_allowed": " ".join(by_group("fetch", False)),
            "ai_search_refused": " ".join(search_refused), "training_refused": " ".join(by_group("training", True)),
            "firewall_refused": " ".join(c["token"] for c in crawlers if c["verdict"] == "refused by server"),
            "llms_txt": "yes" if report.get("llms_txt", {}).get("llms.txt", {}).get("present") else "no",
            "visibility_score": "" if vis["score"] is None else vis["score"], "score_version": weights["score_version"],
            "cited_while_refusing": "yes" if cited and search_refused else ("no" if track else ""),
        })
    return rows


def render_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="join_visibility", description="SerpVet citations x pagevet-access crawler access, per site.")
    parser.add_argument("--track", metavar="FILE", action="append", default=[], help="SerpVet geo/track report (JSON or CSV); repeatable")
    parser.add_argument("--access", metavar="FILE", required=True, help="pagevet-access --format json")
    parser.add_argument("--format", choices=("csv", "json"), default="csv")
    parser.add_argument("--out", metavar="FILE", help="write to FILE (default: stdout)")
    args = parser.parse_args(argv)
    track = [q for f in args.track for q in load_track(f)]
    rows = join(track, json.loads(Path(args.access).read_text(encoding="utf-8")))
    text = render_csv(rows) if args.format == "csv" else json.dumps(rows, indent=1) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    sys.stderr.write(f"join_visibility: {len(rows)} site(s), {len(track)} tracked quer{'y' if len(track) == 1 else 'ies'}\n")
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
