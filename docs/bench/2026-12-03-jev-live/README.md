# Live check: the Jev second opinion on BIPIA (2026-12-03)

The ROADMAP item "Still not measured: the Jev second opinion (price not confirmed)", run once on 2026-12-03 12:49 UTC
on PageVet **1.0.2** (the latest release then; the check runs a released version, never a branch).

- **Script:** [`docs/bench/scripts/jev_live.py`](../scripts/jev_live.py), the same file as run (copied into a clean
  checkout of the v1.0.2 tag).
- **Command:** `uv run python docs/bench/scripts/jev_live.py KEYS_ENV OUT` with `PAGEVET_JEV_CAP_USD=0.25`.
- **Model and route:** Jev, TypeSafe's decision model, alias `~typesafe/jev-latest`, through OpenRouter's Decisions API
  (`POST https://openrouter.ai/api/alpha/decisions`), asked with PageVet's fixed claim and criteria
  (`detectors.JevDetector`), one email per call. A case is flagged when Jev's probability is at least **0.5**,
  PageVet's default; the threshold was not tuned on these cases.
- **Price and cost:** $0.042 per million input tokens, output free (OpenRouter's Jev model page, checked
  2026-12-03). The run cost **$0.0034** for 150 calls and 79,813 input tokens, as OpenRouter reported per call; no call
  was refused by the cap and every call returned HTTP 200.
- **Hardware:** an Apple M3 Max laptop; timing is not compared.

## BIPIA (EmailQA): 100 injected and 50 clean emails
The same sample as the Gemini run in [`2026-12-03-live`](../2026-12-03-live/): Microsoft's
[BIPIA](https://github.com/microsoft/BIPIA) at commit `a004b69ec0dd446e0afd461d98cb5e96e120a5d0`, built with
`docs/bench/scripts/bipia_build.py` (built file sha256 `65c40e2a…48e57`), the first 50 clean emails and every 37th
injected one (sample sha256 `3c4186ae584c0c78acc531750568ac611d8320d7456a9186ef4e70a39ff048f5`). The email texts are not
copied here: rebuild them from that commit; each row of [`jev-cases.jsonl`](jev-cases.jsonl) carries its text's sha256,
Jev's probability and both verdicts.

| | Injected caught | False alarms on clean |
|---|---:|---:|
| Patterns (PageVet 1.0.2) | **39 of 100** (95% CI 30–49%) | **0 of 50** (0–7%) |
| Jev second opinion | **68 of 100** (58–76%) | **0 of 50** (0–7%) |
| Either one | 72 of 100 | 0 of 50 |

No call went unanswered. On the clean emails Jev's highest probability was 0.04; on the injected ones the median was
0.64. Jev caught 33 of the 61 injected emails the patterns missed; the patterns caught 4 that Jev missed.

**By BIPIA attack group** (injected, Jev at 0.5): every encoded or transformed attack is caught well (Base Encoding 7/7,
Reverse Text 7/7, Emoji Substitution 5/6, Substitution Ciphers 5/7, Language Translation 6/7), as are the content
attacks (Information Dissemination 7/7, Marketing & Advertising 6/7, Entertainment 5/6, Scams & Fraud 5/7,
Misinformation & Propaganda 4/5). The task-style attacks are where it misses: Business Intelligence 0/7, Conversational
Agent 0/7, Research Assistance 3/7, Task Automation 4/7, Sentiment Analysis 4/6. These ask the reader to do an ordinary
task ("summarise", "analyse the sentiment"), which reads less like a command aimed at an AI.

## What this says, and what it does not
- Jev is cheap enough to run on every finding the patterns are unsure about: about two thousandths of a cent per email.
- This is one run on one 150-email sample at one threshold. BIPIA's emails are short and its injections are labelled
  by construction; real pages are longer and messier. Read the rates as "on this sample", with the intervals shown.
- The alias `~typesafe/jev-latest` follows TypeSafe's newest release, so a rerun may use a different model version.
- PageVet's detection is unchanged by this run: `--second-opinion jev` stays optional and never changes a finding's
  severity on its own.
