# Booking promises: what to keep, qualify or hold

For the web lead. Evidence: synthetic fixture evidence. Each decision below was checked against the page and the written policy; nothing was measured on a live site.

## Keep: "Every booked tune-up includes a free safety check."

- What to do: Keep the sentence as it is.
- Source: service-policy.md, section "Safety checks" (version 2026-11-30): "Every booked tune-up includes a free safety check of brakes, tires and headset."
- Scope: this decision covers only the sentence above on booking.html (claim `safety-check`).
- Owner: Lead mechanic
- Recheck: if the "Safety checks" section of service-policy.md changes after version 2026-11-30, or the page sentence is edited. Run `python .agents/skills/review-page-claim/check_review.py examples/review-page-claim/hollow-ridge-cycles/review.json` and confirm it prints OK.

## Qualify: "Book online and get your tune-up back in 48 hours."

- What to do: Change the sentence to the wording below so it carries the policy's condition.
- New wording: "Book a standard tune-up online and get it back within 48 hours of drop-off when every part is in stock."
- Qualification the page leaves out: "when every part is in stock"
- Source: service-policy.md, section "Turnaround" (version 2026-11-30): "Standard tune-ups booked online are ready within 48 hours of drop-off when every part is in stock."
- Scope: this decision covers only the sentence above on booking.html (claim `tune-up-48h`).
- Owner: Service manager
- Recheck: after the page wording is changed, and if the "Turnaround" section of service-policy.md changes after version 2026-11-30. Run `python .agents/skills/review-page-claim/check_review.py examples/review-page-claim/hollow-ridge-cycles/review.json` and confirm it prints OK.

## Hold: "Cancel any booking for a full refund of your deposit."

- What to do: Take the sentence down, or leave it unpublished, until the owner writes the missing policy.
- Source: none. service-policy.md (version 2026-11-30) has no "Deposits and cancellations" section.
- Missing evidence: A written deposit and cancellation policy: whether a deposit is taken, the cancellation window, and whether the refund is full.
- Scope: this decision covers only the sentence above on booking.html (claim `deposit-refund`).
- Owner: Shop owner
- Recheck: when the Shop owner adds the "Deposits and cancellations" section of service-policy.md. Run `python .agents/skills/review-page-claim/check_review.py examples/review-page-claim/hollow-ridge-cycles/review.json` and confirm it prints OK.
