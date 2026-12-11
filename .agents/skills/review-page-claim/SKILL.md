---
name: review-page-claim
description: Review a promise on a web page (booking, delivery, refund, turnaround) against the business's written policy and decide keep, qualify or hold, citing the exact policy passage and the owner who must act. Use when a web lead asks whether page copy is backed by policy or needs correcting.
---

# Review a page claim against its policy

For a web or product lead deciding whether to correct a promise on a page. Deterministic and offline: no model call
is needed to check the result, and nothing is published or sent.

## Inputs
- The page (HTML). Each promise to review carries `data-claim-id` and `data-policy-topic` (the policy section it
  depends on).
- The policy (Markdown). One `## ` section per topic and a `## Policy owners` table (Topic | Owner).

## Decide, one promise at a time
1. Find the policy section named by the promise's `data-policy-topic`.
2. **Hold** if that section does not exist. Cite nothing. Name the missing evidence (what document or fact would
   settle it) and the owner the policy's owner table gives for that topic. Do not guess from other sections.
3. Otherwise copy the supporting passage **word for word, as whole sentences**, from that section only.
4. **Keep** if the passage supports the promise as written, with no condition the page leaves out.
5. **Qualify** if the passage adds a material condition the page omits (stock, time window, scope, eligibility).
   Quote the condition exactly as the policy says it, and propose corrected wording that restores it. Change
   nothing else on the page.
6. Record the owner from the policy's owner table, not one you infer.

## Output
Write `review.json` next to the page and policy (format: `examples/review-page-claim/hollow-ridge-cycles/review.json`):
`claim_id`, `claim`, `decision`, `policy_section`, `excerpt` (null for hold), `omitted_condition` and
`proposed_wording` (qualify only), `missing_evidence` (hold only), `owner`, `reason`, and a top-level
`evidence_label`.

## Check before you report
```bash
python .agents/skills/review-page-claim/check_review.py path/to/review.json
```
It fails if an excerpt is not whole sentences from the right section (a citation to the wrong passage fails), if a
hold is used while the section exists, if a qualify's condition is not in the excerpt or not restored in the wording,
or if the owner is not the policy's. Report only a passing review, with its evidence label.

## Worked example (synthetic fixture evidence)
`examples/review-page-claim/hollow-ridge-cycles/`: a fictional Pittsburgh bike shop. Expected decisions:
`safety-check` keep, `tune-up-48h` qualify ("when every part is in stock"), `deposit-refund` hold (no deposit and
cancellation policy; owner: Shop owner). Tests: `tests/test_review_page_claim.py`.

`examples/review-page-claim/copperfern-brake-tire/`: a fictional independent brake and tire shop, same file layout.
Expected decisions: `tire-inspection` keep, `pads-same-day` qualify ("when the pads for your vehicle are in stock"),
`deposit-refund` hold (owner: Shop owner). Same tests file.

## Hand off to the web lead
After the review passes, turn it into a plain-language handoff and check that nothing required was lost:
```bash
python .agents/skills/review-page-claim/handoff.py compact path/to/review.json > handoff.compact.jsonl
python .agents/skills/review-page-claim/handoff.py render handoff.compact.jsonl > handoff.md
python .agents/skills/review-page-claim/handoff.py check handoff.compact.jsonl path/to/review.json handoff.md
```
The compact form keeps one line per claim: source sentence, scope, qualification (qualify), missing evidence (hold),
owner and recheck. `check` fails if any of them is missing or changed; the worked example's
`negative-control/` drops the qualification and must fail.
