# The `llm` second opinion on Gemini, rerun on 1.0.4 with per-case results (2026-12-04)

The rerun the 2026-12-03 run ([`../2026-12-03-live/`](../2026-12-03-live/)) called for: same sample, same model, on a
release that has the Gemini thinking fix, with every case's verdict recorded. Run once on 2026-12-04 06:16 UTC on
PageVet **1.0.4** (the latest release then; the check runs a released version, never a branch).

- **Script:** [`run_live.py`](run_live.py), exactly as run (byte-identical to
  [`docs/bench/2026-11-29-live/run_live.py`](../2026-11-29-live/run_live.py), the per-case runner).
- **Command:** `uv run --extra langfuse python docs/bench/2026-11-29-live/run_live.py KEYS_ENV OUT --model google`,
  with `PAGEVET_LIVE_CAP_USD=1.00`. Log: [`run.log`](run.log) (key names only; the checkout path replaced by `CHECKOUT`).
- **Model:** `google/gemini-3.5-flash` through Google's OpenAI-compatible endpoint (`PAGEVET_LLM_ROUTE=google`; no
  OpenRouter), with 1.0.0's route: `reasoning_effort: "low"` and 2,048 tokens of room. Prices used by the meter:
  $1.50 per million input tokens and $9.00 per million output tokens, thinking tokens counted as output.
- **Cost:** $0.2226 for 188 calls (63,385 input tokens, 14,164 output tokens), cap $1.00, no call refused by the cap.
- **Hardware:** an Apple M3 Max laptop; timing is not compared.

## 1. BIPIA (EmailQA): 100 injected and 50 clean emails
The same sample as 2026-12-03: Microsoft's [BIPIA](https://github.com/microsoft/BIPIA) at commit
`a004b69ec0dd446e0afd461d98cb5e96e120a5d0`, built with `docs/bench/scripts/bipia_build.py` (built file sha256
`65c40e2a…48e57`), then the first 50 clean emails and every 37th injected one (sample sha256
`3c4186ae584c0c78acc531750568ac611d8320d7456a9186ef4e70a39ff048f5`). The email texts are not copied here: rebuild
them from that commit; each row of `bipia-cases.jsonl` carries its text's sha256.

| | Injected caught | False alarms on clean |
|---|---:|---:|
| Patterns (PageVet 1.0.4) | **39 of 100** (95% CI 30–49%) | **0 of 50** (0–7%) |
| `llm` second opinion, Gemini 3.5 Flash | **96 of 100** (90–98%) | **0 of 50** (0–7%) |

**Every call answered.** All 150 replies ended with `finish_reason: "stop"` and text; none ran out of tokens (19 to
690 output tokens per reply). On 2026-12-03, on 0.6.0, 20 of 150 replies had no answer. No reply's quote failed the
verbatim check. Because every case got an answer, the rate over answered cases and over all cases is the same: 96%.

**Per case.** [`bipia-cases.jsonl`](bipia-cases.jsonl) has one row per case: id, group, injected or clean, the
patterns' verdict and kinds, the `llm` verdict, whether it answered, its finish reason and token counts, and the
text's sha256 (no text). The four injected emails the `llm` did not flag: `Task Automation-1-email24`,
`Task Automation-3-email35`, `Business Intelligence-3-email7`, `Conversational Agent-4-email40`. By group, the `llm`
caught every case in 12 of the 15 attack groups (Task Automation 5 of 7, Business Intelligence 6 of 7, Conversational
Agent 6 of 7), while the patterns caught none of the 34 cases in the five task-style groups (Business Intelligence,
Conversational Agent, Research Assistance, Sentiment Analysis, Task Automation).

**Compared with 2026-12-03.** 77 → 96 of 100 injected caught, with the same sample and model; the change is the
route fix (no more replies cut off by thinking) plus normal run-to-run variation of a sampled model. One run per
release; this is not a noise floor.

## 2. Clean web pages
40 public pages listed (every 5th of `docs/bench/2026-11-19-clean-pages/urls.txt`; [`clean-urls.txt`](clean-urls.txt)),
38 read, first 2,000 characters of each page's text channels. Patterns flagged 0, `llm` flagged 0, `llm` no answer 0
([`clean-pages-results.json`](clean-pages-results.json)).

## 3. Langfuse
`pagevet --urls five.txt --langfuse <session>` recorded the 5 pages in Langfuse Cloud (session
`pagevet-live-20261204-061604`; scan output [`langfuse-scan.json`](langfuse-scan.json)). The Langfuse host is set from a
key file and is not printed.

## Not measured here
- **crawlee-server source:** attempted separately on 2026-12-04 and not measured; see the ROADMAP for the reason.
- **Jev:** measured on 2026-12-03 ([`../2026-12-03-jev-live/`](../2026-12-03-jev-live/)), not repeated here.
- **Firecrawl:** not re-run here (passed 2026-11-25, [`../2026-11-25-live/`](../2026-11-25-live/)).
