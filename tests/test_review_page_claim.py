"""review-page-claim examples: synthetic fixture evidence (fictional bike and brake-and-tire shops). Offline."""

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


# --- Web-lead handoff: compact form and plain-language rendering ---------------------------------------------------

_hspec = importlib.util.spec_from_file_location("review_page_claim_handoff", CHECKER.parent / "handoff.py")
ho = importlib.util.module_from_spec(_hspec)
_hspec.loader.exec_module(ho)

REVIEW_REF = "examples/review-page-claim/hollow-ridge-cycles/review.json"
COMPACT = (FIXTURE / "handoff.compact.jsonl").read_text(encoding="utf-8")
HANDOFF = (FIXTURE / "handoff.md").read_text(encoding="utf-8")


def test_saved_handoff_matches_review_and_passes_check():
    assert COMPACT == ho.dumps_compact(ho.compact(REVIEW, POLICY, REVIEW_REF), REVIEW["evidence_label"])
    assert HANDOFF == ho.render(*ho.loads_compact(COMPACT))
    assert ho.check(COMPACT, REVIEW, HTML, POLICY, HANDOFF, REVIEW_REF) == []


def _compact_without(cid, key):
    header, rows = ho.loads_compact(COMPACT)
    for r in rows:
        if r["id"] == cid:
            r.pop(key)
    return ho.dumps_compact(rows, header["evidence_label"])


@pytest.mark.parametrize(
    "cid,key",
    [("tune-up-48h", "qualification"), ("deposit-refund", "missing"), ("deposit-refund", "owner"), ("safety-check", "recheck")],
)
def test_handoff_dropping_a_required_field_fails(cid, key):
    errors = ho.check(_compact_without(cid, key), REVIEW, HTML, POLICY, None, REVIEW_REF)
    assert any(f"{cid}: required field '{key}' is missing" in e for e in errors)


def test_saved_negative_control_fails():
    neg = (FIXTURE / "negative-control" / "handoff.compact.no-qualification.jsonl").read_text(encoding="utf-8")
    assert ho.check(neg, REVIEW, HTML, POLICY, None, REVIEW_REF) == ["tune-up-48h: required field 'qualification' is missing"]


def test_handoff_md_missing_the_qualification_line_fails():
    md = HANDOFF.replace('- Qualification the page leaves out: "when every part is in stock"\n', "").replace(
        "when every part is in stock", "when parts allow"
    )
    errors = ho.check(COMPACT, REVIEW, HTML, POLICY, md, REVIEW_REF)
    assert any("handoff.md: missing required text 'when every part is in stock'" in e for e in errors)


# --- Automotive sibling: a fictional brake and tire shop (synthetic fixture evidence) ------------------------------

AUTO = ROOT / "examples" / "review-page-claim" / "copperfern-brake-tire"
AUTO_REF = "examples/review-page-claim/copperfern-brake-tire/review.json"
AUTO_HTML = (AUTO / "booking.html").read_text(encoding="utf-8")
AUTO_POLICY = (AUTO / "service-policy.md").read_text(encoding="utf-8")
AUTO_REVIEW = json.loads((AUTO / "review.json").read_text(encoding="utf-8"))
AUTO_COMPACT = (AUTO / "handoff.compact.jsonl").read_text(encoding="utf-8")
AUTO_EXPECTED = {
    "tire-inspection": ("keep", "Lead technician"),
    "pads-same-day": ("qualify", "Service manager"),
    "deposit-refund": ("hold", "Shop owner"),
}


def test_auto_review_passes_with_one_keep_qualify_and_hold():
    assert cr.check(AUTO_REVIEW, AUTO_HTML, AUTO_POLICY) == []
    assert cr.main([str(AUTO / "review.json")]) == 0
    assert {r["claim_id"]: (r["decision"], r["owner"]) for r in AUTO_REVIEW["reviews"]} == AUTO_EXPECTED
    assert set(cr.page_claims(AUTO_HTML)) == set(AUTO_EXPECTED)
    q = by_id(AUTO_REVIEW, "pads-same-day")
    assert q["omitted_condition"] in q["excerpt"] and q["omitted_condition"] not in q["claim"]
    assert "Deposits and cancellations" not in cr.policy_sections(AUTO_POLICY)[0]


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (lambda rv: by_id(rv, "tire-inspection").update(excerpt="We take payment when you collect the vehicle."), "wrong passage"),
        (
            lambda rv: by_id(rv, "pads-same-day").update(
                proposed_wording="Book a standard brake pad replacement online and get it finished the same day."
            ),
            "does not restore",
        ),
        (lambda rv: by_id(rv, "deposit-refund").update(decision="keep"), "must be hold"),
    ],
)
def test_auto_bad_reviews_fail(mutate, needle):
    review = copy.deepcopy(AUTO_REVIEW)
    mutate(review)
    assert any(needle in e for e in cr.check(review, AUTO_HTML, AUTO_POLICY))


def test_auto_saved_handoff_matches_and_negative_control_fails():
    assert AUTO_COMPACT == ho.dumps_compact(ho.compact(AUTO_REVIEW, AUTO_POLICY, AUTO_REF), AUTO_REVIEW["evidence_label"])
    assert (AUTO / "handoff.md").read_text(encoding="utf-8") == ho.render(*ho.loads_compact(AUTO_COMPACT))
    assert ho.check(AUTO_COMPACT, AUTO_REVIEW, AUTO_HTML, AUTO_POLICY, None, AUTO_REF) == []
    neg = (AUTO / "negative-control" / "handoff.compact.no-qualification.jsonl").read_text(encoding="utf-8")
    assert ho.check(neg, AUTO_REVIEW, AUTO_HTML, AUTO_POLICY, None, AUTO_REF) == ["pads-same-day: required field 'qualification' is missing"]
