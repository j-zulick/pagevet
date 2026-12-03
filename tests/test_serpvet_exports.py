"""integrations/serpvet: SerpVet exports -> study input (from_serpvet.py), and SerpVet citations x crawler access
(join_visibility.py). Synthetic data only, in the shapes SerpVet writes (tests/fixtures/serpvet/exports/)."""

from __future__ import annotations

import csv
import importlib.util
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ROOT / "tests/fixtures/serpvet/exports"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "integrations/serpvet" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _crawler(token, group, verdict):
    return {"token": token, "operator": "x", "group": group, "verdict": verdict, "robots": "", "robots_rule": "", "probe": "",
            "status": 200, "page_signals": "", "note": ""}


ACCESS = {"tool": "pagevet-access", "reports": [
    {"url": "https://www.brightkettle.example/", "llms_txt": {"llms.txt": {"present": True}}, "crawlers": [
        _crawler("OAI-SearchBot", "search", "allowed"), _crawler("PerplexityBot", "search", "refused by robots.txt"),
        _crawler("ChatGPT-User", "fetch", "allowed"), _crawler("GPTBot", "training", "refused by robots.txt")]},
    {"url": "https://steamco.example/", "llms_txt": {}, "crawlers": [
        _crawler("OAI-SearchBot", "search", "allowed"), _crawler("PerplexityBot", "search", "allowed"),
        _crawler("ChatGPT-User", "fetch", "refused by server")]},
    {"url": "https://nowhere.example/", "llms_txt": {}, "crawlers": [_crawler("OAI-SearchBot", "search", "allowed")]}]}


def test_from_serpvet_collects_each_kind_per_query(tmp_path, capsys):
    m = _load("from_serpvet")
    out, prov = tmp_path / "study.json", tmp_path / "prov.json"
    files = [str(EXPORTS / f) for f in ("serp-snapshot.json", "answers.json", "tavily-search.json")]
    assert m.main([*files, "--out", str(out), "--provenance", str(prov)]) == 0
    study = json.loads(out.read_text())
    assert study == {
        "best gooseneck kettle": ["https://steamco.example/gooseneck", "https://brightkettle.example/gooseneck",
                                  "https://reviews.example/kettles-2026", "https://forum.example/t/123", "https://potline.example/blog/kettles"],
        "quiet kettle for office": ["https://brightkettle.example/quiet"],
        "electric kettle temperature control": ["https://steamco.example/temp", "https://potline.example/temp"]}
    rows = json.loads(prov.read_text())
    kinds = {(r["url"], r["kind"], r.get("engine")) for r in rows}
    assert ("https://reviews.example/kettles-2026", "ai_overview", None) in kinds
    assert ("https://reviews.example/kettles-2026", "answer", "perplexity") in kinds
    assert ("https://brightkettle.example/quiet", "ai_overview", "google_ai_mode") in kinds
    assert ("https://forum.example/t/123", "people_also_ask", None) in kinds
    assert "ai_overview 3" in capsys.readouterr().err


def test_from_serpvet_keeps_only_the_cited_pages_when_asked(tmp_path):
    m = _load("from_serpvet")
    out = tmp_path / "cited.json"
    assert m.main([str(EXPORTS / "serp-snapshot.json"), str(EXPORTS / "answers.json"), "--kinds", "ai_overview,answer", "--out", str(out)]) == 0
    assert json.loads(out.read_text()) == {
        "best gooseneck kettle": ["https://reviews.example/kettles-2026", "https://brightkettle.example/gooseneck",
                                  "https://potline.example/blog/kettles"],
        "quiet kettle for office": ["https://brightkettle.example/quiet"]}


def test_from_serpvet_output_feeds_pagevet_discover(tmp_path):
    from pagevet import discover

    m = _load("from_serpvet")
    study, urls = tmp_path / "s.json", tmp_path / "urls.txt"
    m.main([str(EXPORTS / "tavily-search.json"), "--out", str(study)])
    assert discover.main(["--from-json", str(study), "--out", str(urls)]) == 0
    assert "https://potline.example/temp" in urls.read_text().splitlines()


def test_from_serpvet_with_nothing_to_keep(tmp_path, capsys):
    m = _load("from_serpvet")
    empty = tmp_path / "e.json"
    empty.write_text('{"note": "no queries here", "url": "https://x.example/"}')
    assert m.main([str(empty)]) == 2


def test_join_visibility_per_site(tmp_path):
    m = _load("join_visibility")
    access = tmp_path / "access.json"
    access.write_text(json.dumps(ACCESS))
    out = tmp_path / "v.csv"
    assert m.main(["--track", str(EXPORTS / "track.json"), "--access", str(access), "--out", str(out)]) == 0
    rows = {r["site"]: r for r in csv.DictReader(io.StringIO(out.read_text()))}
    assert list(next(iter(rows.values()))) == m.COLUMNS
    bright = rows["brightkettle.example"]
    assert bright["queries_tracked"] == "3" and bright["ai_overview_cited_queries"] == "1" and bright["answer_cited_queries"] == "2"
    assert bright["cited_by_engine"] == "chatgpt:1; perplexity:1"
    assert bright["ai_search_refused"] == "PerplexityBot" and bright["training_refused"] == "GPTBot" and bright["llms_txt"] == "yes"
    assert bright["cited_while_refusing"] == "yes"
    steam = rows["steamco.example"]
    assert steam["ai_overview_cited_queries"] == "1" and steam["answer_cited_queries"] == "0"
    assert steam["firewall_refused"] == "ChatGPT-User" and steam["cited_while_refusing"] == "no"
    assert rows["nowhere.example"]["ai_overview_cited_queries"] == "0"

    from pagevet import scores
    for site, report in zip(("brightkettle.example", "steamco.example"), ACCESS["reports"][:2], strict=True):
        assert rows[site]["visibility_score"] == str(scores.site_visibility(report, None, scores.load_weights())["score"])
        assert rows[site]["score_version"] == str(scores.load_weights()["score_version"])


def test_join_visibility_reads_the_track_csv_and_leaves_missing_parts_empty(tmp_path):
    m = _load("join_visibility")
    access = tmp_path / "access.json"
    access.write_text(json.dumps(ACCESS))
    out = tmp_path / "v.json"
    assert m.main(["--track", str(EXPORTS / "track.csv"), "--access", str(access), "--format", "json", "--out", str(out)]) == 0
    bright = next(r for r in json.loads(out.read_text()) if r["site"] == "brightkettle.example")
    assert bright["queries_tracked"] == 2 and bright["ai_overview_cited_queries"] == 1
    assert bright["answer_cited_queries"] == ""   # the CSV has no per-domain answer citations: not measured
    no_track = m.join([], ACCESS)
    assert no_track[0]["ai_overview_cited_queries"] == "" and no_track[0]["cited_while_refusing"] == ""
