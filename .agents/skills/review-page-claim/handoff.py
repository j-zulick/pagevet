"""Turn a checked review-page-claim result into a plain-language handoff for a web lead.

Stdlib only, offline, no model. Three steps, each a file you can read:

    python handoff.py compact review.json  > handoff.compact.jsonl   # one line per claim, required fields only
    python handoff.py render  handoff.compact.jsonl > handoff.md     # plain-language handoff for the web lead
    python handoff.py check   handoff.compact.jsonl review.json [handoff.md]   # exit 1 on any error

The compact form keeps only what the web lead needs to keep, qualify or hold each claim: the exact source sentence,
its scope, the qualification (qualify only), the missing evidence (hold only), the owner and when to recheck.
`check` rebuilds those fields from review.json, the page and the policy and fails if any is missing or changed, so a
handoff that silently drops a qualification cannot pass.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_review as cr  # noqa: E402

SCHEMA = "pagevet-review-page-claim-handoff/v1"
CHECKER = ".agents/skills/review-page-claim/check_review.py"
REQUIRED = {
    "keep": ("id", "decision", "source", "scope", "owner", "recheck"),
    "qualify": ("id", "decision", "source", "scope", "qualification", "wording", "owner", "recheck"),
    "hold": ("id", "decision", "source", "scope", "missing", "owner", "recheck"),
}


def policy_version(policy_md: str) -> str | None:
    m = re.search(r"Policy version (\S+?)\.?\s", policy_md)
    return m.group(1) if m else None


def _load(review_path: Path):
    review = json.loads(review_path.read_text(encoding="utf-8"))
    base = review_path.parent
    html = (base / review["page"]).read_text(encoding="utf-8")
    policy = (base / review["policy"]).read_text(encoding="utf-8")
    return review, html, policy


def compact(review: dict, policy_md: str, review_ref: str = "review.json") -> list[dict]:
    """Minimal per-claim records: only the fields a web lead acts on."""
    version = policy_version(policy_md)
    out = []
    for r in review["reviews"]:
        d = r["decision"]
        rec = {
            "id": r["claim_id"],
            "decision": d,
            "source": {
                "file": review["policy"],
                "section": r["policy_section"],
                "version": version,
                "sentence": r.get("excerpt"),
            },
            "scope": {"page": review["page"], "page_text": r["claim"]},
            "owner": r["owner"],
        }
        if d == "qualify":
            rec["qualification"] = r["omitted_condition"]
            rec["wording"] = r["proposed_wording"]
        if d == "hold":
            rec["missing"] = r["missing_evidence"]
        section = f'the "{r["policy_section"]}" section of {review["policy"]}'
        if d == "keep":
            when = f"if {section} changes after version {version}, or the page sentence is edited"
        elif d == "qualify":
            when = f"after the page wording is changed, and if {section} changes after version {version}"
        else:
            when = f"when the {r['owner']} adds {section}"
        rec["recheck"] = {"when": when, "command": f"python {CHECKER} {review_ref}"}
        out.append(rec)
    return out


def dumps_compact(records: list[dict], label: str) -> str:
    head = json.dumps({"schema": SCHEMA, "evidence_label": label}, ensure_ascii=False, separators=(",", ":"))
    lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in records]
    return "\n".join([head, *lines]) + "\n"


def loads_compact(text: str) -> tuple[dict, list[dict]]:
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    return rows[0], rows[1:]


ACTION = {
    "keep": "Keep the sentence as it is.",
    "qualify": "Change the sentence to the wording below so it carries the policy's condition.",
    "hold": "Take the sentence down, or leave it unpublished, until the owner writes the missing policy.",
}


def render(header: dict, records: list[dict]) -> str:
    lines = [
        "# Booking promises: what to keep, qualify or hold",
        "",
        f"For the web lead. Evidence: {header['evidence_label']}. Each decision below was checked against the page and "
        "the written policy; nothing was measured on a live site.",
        "",
    ]
    for r in records:
        s, sc = r["source"], r["scope"]
        lines += [f'## {r["decision"].capitalize()}: "{sc["page_text"]}"', "", f"- What to do: {ACTION[r['decision']]}"]
        if r["decision"] == "qualify":
            lines += [
                f'- New wording: "{r.get("wording")}"',
                f'- Qualification the page leaves out: "{r.get("qualification")}"',
            ]
        if s["sentence"]:
            lines.append(f'- Source: {s["file"]}, section "{s["section"]}" (version {s["version"]}): "{s["sentence"]}"')
        else:
            lines.append(f'- Source: none. {s["file"]} (version {s["version"]}) has no "{s["section"]}" section.')
        if r["decision"] == "hold":
            lines.append(f"- Missing evidence: {r.get('missing')}")
        lines += [
            f"- Scope: this decision covers only the sentence above on {sc['page']} (claim `{r['id']}`).",
            f"- Owner: {r['owner']}",
            f"- Recheck: {r['recheck']['when']}. Run `{r['recheck']['command']}` and confirm it prints OK.",
            "",
        ]
    return "\n".join(lines)


def check(compact_text: str, review: dict, html: str, policy: str, handoff_md: str | None = None, review_ref: str = "review.json") -> list[str]:
    errors = [f"review.json: {e}" for e in cr.check(review, html, policy)]
    header, got = loads_compact(compact_text)
    if header.get("schema") != SCHEMA:
        errors.append(f"compact: schema must be {SCHEMA}")
    if header.get("evidence_label") != review.get("evidence_label"):
        errors.append("compact: evidence_label differs from review.json")
    want = {r["id"]: r for r in compact(review, policy, review_ref)}
    seen = set()
    for r in got:
        cid = r.get("id")
        if cid not in want:
            errors.append(f"compact: unknown claim {cid!r}")
            continue
        seen.add(cid)
        w = want[cid]
        for key in REQUIRED[w["decision"]]:
            if r.get(key) in (None, "", {}):
                errors.append(f"{cid}: required field '{key}' is missing")
            elif r[key] != w[key]:
                errors.append(f"{cid}: field '{key}' does not match the checked review")
        extra = set(r) - set(REQUIRED[w["decision"]])
        if extra:
            errors.append(f"{cid}: unexpected fields {sorted(extra)}")
        if w["decision"] == "qualify" and r.get("qualification"):
            if r["qualification"] not in (r.get("source") or {}).get("sentence", ""):
                errors.append(f"{cid}: qualification is not in the source sentence")
            if r["qualification"] not in (r.get("wording") or ""):
                errors.append(f"{cid}: new wording does not carry the qualification")
    for cid in sorted(set(want) - seen):
        errors.append(f"compact: claim {cid!r} is missing")
    if handoff_md is not None:
        must = []
        for w in want.values():
            must += [w["scope"]["page_text"], w["owner"], w["recheck"]["when"]]
            if w["source"]["sentence"]:
                must.append(w["source"]["sentence"])
            if w["decision"] == "qualify":
                must += [w["qualification"], w["wording"]]
            if w["decision"] == "hold":
                must.append(w["missing"])
        for text in must:
            if text not in handoff_md:
                errors.append(f"handoff.md: missing required text {text!r}")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("compact", "render", "check"):
        sys.stderr.write(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "compact":
        review, _, policy = _load(Path(argv[1]))
        sys.stdout.write(dumps_compact(compact(review, policy, argv[1]), review["evidence_label"]))
        return 0
    if cmd == "render":
        header, records = loads_compact(Path(argv[1]).read_text(encoding="utf-8"))
        sys.stdout.write(render(header, records))
        return 0
    if len(argv) < 3:
        sys.stderr.write(__doc__)
        return 2
    review, html, policy = _load(Path(argv[2]))
    md = Path(argv[3]).read_text(encoding="utf-8") if len(argv) > 3 else None
    errors = check(Path(argv[1]).read_text(encoding="utf-8"), review, html, policy, md, argv[2])
    if errors:
        for e in errors:
            sys.stdout.write(f"FAIL {e}\n")
        return 1
    sys.stdout.write(f"OK handoff: {len(review['reviews'])} claims, every required field carried ({review['evidence_label']})\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
