"""Check a review-page-claim result against the page and policy it cites.

Stdlib only, offline, no model. It does not decide whether a promise is true: it checks that every decision is
backed by the supplied files. Each cited excerpt must be whole sentences, word for word, from the policy section the
claim belongs to; a hold is allowed only when that section is missing; a qualify must name a condition that the
excerpt has, the page drops and the proposed wording restores; the owner must be the one the policy names.

    python check_review.py review.json        # prints the decisions, exit 1 on any error
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DECISIONS = ("keep", "qualify", "hold")
EVIDENCE_LABEL = "synthetic fixture evidence"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class _ClaimParser(HTMLParser):
    """Collects the text of every element carrying data-claim-id."""

    def __init__(self) -> None:
        super().__init__()
        self.claims: dict[str, dict[str, str]] = {}
        self._open: list[tuple[str, str, int]] = []  # (claim_id, tag, depth)
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        self._depth += 1
        a = dict(attrs)
        if "data-claim-id" in a:
            cid = a["data-claim-id"] or ""
            self.claims[cid] = {"text": "", "topic": a.get("data-policy-topic") or ""}
            self._open.append((cid, tag, self._depth))

    def handle_endtag(self, tag):
        if self._open and self._open[-1][1] == tag and self._open[-1][2] == self._depth:
            self._open.pop()
        self._depth -= 1

    def handle_data(self, data):
        for cid, _, _ in self._open:
            self.claims[cid]["text"] += data


def page_claims(html: str) -> dict[str, dict[str, str]]:
    p = _ClaimParser()
    p.feed(html)
    return {cid: {"text": norm(c["text"]), "topic": c["topic"]} for cid, c in p.claims.items()}


def policy_sections(markdown: str) -> tuple[dict[str, str], dict[str, str]]:
    """Return ({section heading: body text}, {topic: owner}) from the policy's '## ' sections and owner table."""
    sections: dict[str, list[str]] = {}
    current = None
    for line in markdown.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    owners: dict[str, str] = {}
    for line in sections.get("Policy owners", []):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0] not in ("Topic", "") and not set(cells[0]) <= set("-: "):
            owners[cells[0]] = cells[1]
    bodies = {h: norm(" ".join(lines)) for h, lines in sections.items() if h != "Policy owners"}
    return bodies, owners


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", norm(text)) if s]


def is_whole_sentences(excerpt: str, body: str) -> bool:
    """True if the excerpt is one or more consecutive whole sentences of body, word for word."""
    want = sentences(excerpt)
    have = sentences(body)
    n = len(want)
    return n > 0 and any(have[i : i + n] == want for i in range(len(have) - n + 1))


def check(review: dict, html: str, policy_md: str) -> list[str]:
    errors: list[str] = []
    claims = page_claims(html)
    sections, owners = policy_sections(policy_md)
    if review.get("evidence_label") != EVIDENCE_LABEL:
        errors.append(f"evidence_label must be '{EVIDENCE_LABEL}'")
    seen: list[str] = []
    for r in review.get("reviews", []):
        cid = r.get("claim_id", "")
        seen.append(cid)
        where = f"[{cid}]"
        if cid not in claims:
            errors.append(f"{where} no element with data-claim-id='{cid}' on the page")
            continue
        page = claims[cid]
        if norm(r.get("claim", "")) != page["text"]:
            errors.append(f"{where} claim text does not match the page: {page['text']!r}")
        topic = r.get("policy_section")
        if topic != page["topic"]:
            errors.append(f"{where} policy_section {topic!r} is not the page's data-policy-topic {page['topic']!r}")
        decision = r.get("decision")
        if decision not in DECISIONS:
            errors.append(f"{where} decision must be one of {DECISIONS}, got {decision!r}")
            continue
        named = owners.get(page["topic"])
        if not named:
            errors.append(f"{where} the policy's owner table names no owner for {page['topic']!r}")
        elif r.get("owner") != named:
            errors.append(f"{where} owner {r.get('owner')!r} is not the policy's owner for {page['topic']!r} ({named!r})")
        excerpt = r.get("excerpt")
        body = sections.get(page["topic"])
        if body is None:
            if decision != "hold":
                errors.append(f"{where} the policy has no {page['topic']!r} section, so the decision must be hold")
            if excerpt:
                errors.append(f"{where} a hold on a missing section cannot cite an excerpt")
            if not norm(r.get("missing_evidence") or ""):
                errors.append(f"{where} a hold must name the missing evidence")
            continue
        if decision == "hold":
            errors.append(f"{where} hold is only for a missing policy section; {page['topic']!r} exists")
        if not excerpt:
            errors.append(f"{where} a {decision} must cite an excerpt")
            continue
        if not is_whole_sentences(excerpt, body):
            elsewhere = [h for h, b in sections.items() if h != page["topic"] and norm(excerpt) in b]
            hint = f" (it is in {elsewhere[0]!r}: wrong passage)" if elsewhere else ""
            errors.append(f"{where} excerpt is not whole sentences, word for word, of section {page['topic']!r}{hint}")
        if decision == "keep" and (r.get("proposed_wording") or r.get("omitted_condition")):
            errors.append(f"{where} keep takes no proposed_wording or omitted_condition")
        if decision == "qualify":
            cond = norm(r.get("omitted_condition") or "")
            wording = norm(r.get("proposed_wording") or "")
            if not cond:
                errors.append(f"{where} a qualify must name the omitted condition")
            else:
                if cond.lower() not in norm(excerpt).lower():
                    errors.append(f"{where} omitted condition {cond!r} is not in the cited excerpt")
                if cond.lower() in page["text"].lower():
                    errors.append(f"{where} condition {cond!r} is already on the page, so it is not omitted")
                if cond.lower() not in wording.lower():
                    errors.append(f"{where} proposed wording does not restore the condition {cond!r}")
    for cid in claims:
        if seen.count(cid) != 1:
            errors.append(f"[{cid}] reviewed {seen.count(cid)} times; every page claim needs exactly one review")
    return errors


def check_files(review_path: str | Path) -> tuple[dict, list[str]]:
    review_path = Path(review_path)
    review = json.loads(review_path.read_text(encoding="utf-8"))
    base = review_path.parent
    html = (base / review["page"]).read_text(encoding="utf-8")
    policy = (base / review["policy"]).read_text(encoding="utf-8")
    return review, check(review, html, policy)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1].strip())  # noqa: T201
        return 2
    review, errors = check_files(argv[0])
    print(f"Evidence: {review.get('evidence_label')}")  # noqa: T201
    for r in review.get("reviews", []):
        print(f"{r.get('decision', '?').upper():8} {r.get('claim_id')}: {r.get('claim')}  -> owner: {r.get('owner')}")  # noqa: T201
    for e in errors:
        print(f"ERROR {e}")  # noqa: T201
    print("OK: every decision is backed by the supplied files" if not errors else f"FAILED: {len(errors)} error(s)")  # noqa: T201
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
