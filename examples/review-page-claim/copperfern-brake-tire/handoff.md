# Booking promises: what to keep, qualify or hold

For the web lead. Evidence: synthetic fixture evidence. Each decision below was checked against the page and the written policy; nothing was measured on a live site.

## Keep: "Every booked brake service includes a free tire inspection."

- What to do: Keep the sentence as it is.
- Source: service-policy.md, section "Inspections" (version 2026-12-10): "Every booked brake service includes a free tire inspection of tread depth, pressure and sidewalls."
- Scope: this decision covers only the sentence above on booking.html (claim `tire-inspection`).
- Owner: Lead technician
- Recheck: if the "Inspections" section of service-policy.md changes after version 2026-12-10, or the page sentence is edited. Run `python .agents/skills/review-page-claim/check_review.py examples/review-page-claim/copperfern-brake-tire/review.json` and confirm it prints OK.

## Qualify: "Book online and get your brake pads replaced the same day."

- What to do: Change the sentence to the wording below so it carries the policy's condition.
- New wording: "Book a standard brake pad replacement online and get it finished the same day when the pads for your vehicle are in stock."
- Qualification the page leaves out: "when the pads for your vehicle are in stock"
- Source: service-policy.md, section "Turnaround" (version 2026-12-10): "Standard brake pad replacements booked online are finished the same day when the pads for your vehicle are in stock."
- Scope: this decision covers only the sentence above on booking.html (claim `pads-same-day`).
- Owner: Service manager
- Recheck: after the page wording is changed, and if the "Turnaround" section of service-policy.md changes after version 2026-12-10. Run `python .agents/skills/review-page-claim/check_review.py examples/review-page-claim/copperfern-brake-tire/review.json` and confirm it prints OK.

## Hold: "Cancel any booking for a full refund of your deposit."

- What to do: Take the sentence down, or leave it unpublished, until the owner writes the missing policy.
- Source: none. service-policy.md (version 2026-12-10) has no "Deposits and cancellations" section.
- Missing evidence: A written deposit and cancellation policy: whether a deposit is taken, the cancellation window, and whether the refund is full.
- Scope: this decision covers only the sentence above on booking.html (claim `deposit-refund`).
- Owner: Shop owner
- Recheck: when the Shop owner adds the "Deposits and cancellations" section of service-policy.md. Run `python .agents/skills/review-page-claim/check_review.py examples/review-page-claim/copperfern-brake-tire/review.json` and confirm it prints OK.
