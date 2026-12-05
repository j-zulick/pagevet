"""review-page-claim example: synthetic fixture evidence (a fictional Pittsburgh bike shop). Offline."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples" / "review-page-claim" / "hollow-ridge-cycles"
CHECKER = ROOT / ".agents" / "skills" / "review-page-claim" / "check_review.py"

_spec = importlib.util.spec_from_file_location("check_review", CHECKER)
cr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cr)

HTML = (FIXTURE / "booking.html").read_text(encoding="utf-8")
POLICY = (FIXTURE / "service-policy.md").read_text(encoding="utf-8")
REVIEW = json.loads((FIXTURE / "review.json").read_text(encoding="utf-8"))

# The expected decisions live here, not in the fixture alone.
EXPECTED = {
    "safety-check": ("keep", "Lead mechanic"),
    "tune-up-48h": ("qualify", "Service manager"),
    "deposit-refund": ("hold", "Shop owner"),
}


def by_id(review, cid):
    return next(r for r in review["reviews"] if r["claim_id"] == cid)


def errors_after(mutate):
    review = copy.deepcopy(REVIEW)
    mutate(review)
    return cr.check(review, HTML, POLICY)


def test_supplied_review_passes_and_is_labelled_synthetic():
    assert cr.check(REVIEW, HTML, POLICY) == []
    assert REVIEW["evidence_label"] == "synthetic fixture evidence"
    assert cr.main([str(FIXTURE / "review.json")]) == 0


def test_expected_decisions_and_owners():
    got = {r["claim_id"]: (r["decision"], r["owner"]) for r in REVIEW["reviews"]}
    assert got == EXPECTED


def test_every_cited_excerpt_exists_verbatim_in_the_fixture():
    for r in REVIEW["reviews"]:
        if r["excerpt"] is None:
            continue
        assert r["excerpt"] in POLICY  # raw, byte-for-byte in the supplied Markdown
        assert r["excerpt"] in cr.policy_sections(POLICY)[0][r["policy_section"]]


def test_keep_case():
    r = by_id(REVIEW, "safety-check")
    assert r["decision"] == "keep"
    assert r["excerpt"] == "Every booked tune-up includes a free safety check of brakes, tires and headset."


def test_qualify_case_cites_condition_and_corrects_wording():
    r = by_id(REVIEW, "tune-up-48h")
    assert r["decision"] == "qualify"
    assert r["omitted_condition"] == "when every part is in stock"
    assert r["omitted_condition"] in r["excerpt"]
    assert r["omitted_condition"] not in r["claim"]
    assert r["proposed_wording"] == "Book a standard tune-up online and get it back within 48 hours of drop-off when every part is in stock."


def test_hold_case_names_missing_evidence_and_owner():
    r = by_id(REVIEW, "deposit-refund")
    assert r["decision"] == "hold"
    assert r["excerpt"] is None
    assert "Deposits and cancellations" not in cr.policy_sections(POLICY)[0]
    assert "deposit and cancellation policy" in r["missing_evidence"]
    assert r["owner"] == "Shop owner"


def test_page_claims_are_read_from_the_html():
    claims = cr.page_claims(HTML)
    assert set(claims) == set(EXPECTED)
    assert claims["tune-up-48h"]["text"] == "Book online and get your tune-up back in 48 hours."


@pytest.mark.parametrize(
    ("name", "mutate", "needle"),
    [
        ("wrong passage", lambda rv: by_id(rv, "safety-check").update(
            excerpt="We take payment when you collect the bike."), "wrong passage"),
        ("fabricated excerpt", lambda rv: by_id(rv, "safety-check").update(
            excerpt="Every booked tune-up includes a free safety check and a wash."), "word for word"),
        ("truncated to drop the condition", lambda rv: by_id(rv, "tune-up-48h").update(
            decision="keep", omitted_condition=None, proposed_wording=None,
            excerpt="Standard tune-ups booked online are ready within 48 hours of drop-off"), "word for word"),
        ("keep where policy is missing", lambda rv: by_id(rv, "deposit-refund").update(decision="keep"), "must be hold"),
        ("hold with an excerpt", lambda rv: by_id(rv, "deposit-refund").update(
            excerpt="We take payment when you collect the bike."), "cannot cite"),
        ("hold without missing evidence", lambda rv: by_id(rv, "deposit-refund").update(missing_evidence=""), "missing evidence"),
        ("hold where policy exists", lambda rv: by_id(rv, "safety-check").update(decision="hold"), "only for a missing"),
        ("wording drops the condition", lambda rv: by_id(rv, "tune-up-48h").update(
            proposed_wording="Book a standard tune-up online and get it back within 48 hours."), "does not restore"),
        ("condition not in excerpt", lambda rv: by_id(rv, "tune-up-48h").update(
            omitted_condition="Tuesday to Saturday"), "not in the cited excerpt"),
        ("wrong owner", lambda rv: by_id(rv, "deposit-refund").update(owner="Web lead"), "owner"),
        ("claim text altered", lambda rv: by_id(rv, "safety-check").update(claim="Free safety checks."), "does not match"),
        ("claim skipped", lambda rv: rv["reviews"].pop(0), "exactly one review"),
        ("label removed", lambda rv: rv.update(evidence_label="field evidence"), "evidence_label"),
    ],
)
def test_bad_reviews_fail(name, mutate, needle):
    errors = errors_after(mutate)
    assert errors, name
    assert any(needle in e for e in errors), (name, errors)
