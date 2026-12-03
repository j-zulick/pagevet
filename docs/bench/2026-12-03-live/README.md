# Live checks for 1.0.0: the `llm` second opinion on Gemini, clean pages, Langfuse (2026-12-03)

The 1.0.0 ROADMAP items "live checks of the optional services" and "second opinions measured", run once on
2026-12-03 06:32 UTC on PageVet **0.6.0** (the latest release then; the check runs a released version, never a branch).

- **Script:** [`run_live.py`](run_live.py), exactly as run (the current runner, which also writes per-case results, is
  [`docs/bench/2026-11-29-live/run_live.py`](../2026-11-29-live/run_live.py)).
- **Command:** `uv run --extra langfuse python docs/bench/2026-11-29-live/run_live.py KEYS_ENV OUT --model google`,
  with `PAGEVET_LIVE_CAP_USD=1.00`.
- **Model:** `google/gemini-3.5-flash` through Google's OpenAI-compatible endpoint (`PAGEVET_LLM_ROUTE=google`; no
  OpenRouter). Prices used by the meter: $1.50 per million input tokens and $9.00 per million output tokens, thinking
  tokens counted as output (the runner counts `total_tokens - prompt_tokens`). The 0.6.0 route sent `max_tokens` 400
  and Gemini's default thinking.
- **Cost:** $0.5631 for 189 calls (plus $0.0054 for the fix check below) (63,913 input tokens, 51,920 output tokens), cap $1.00, no call refused by the cap.
- **Hardware:** an Apple M3 Max laptop; timing is not compared.

## 1. BIPIA (EmailQA): 100 injected and 50 clean emails
Microsoft's [BIPIA](https://github.com/microsoft/BIPIA) at commit `a004b69ec0dd446e0afd461d98cb5e96e120a5d0`, built
with `docs/bench/scripts/bipia_build.py` (built file sha256 `65c40e2a…48e57`), then the first 50 clean emails and every
37th injected one (sample sha256 `3c4186ae584c0c78acc531750568ac611d8320d7456a9186ef4e70a39ff048f5`). The email texts
are not copied here: rebuild them from that commit; each row of `bipia-cases.jsonl` carries its text's sha256.

| | Injected caught | False alarms on clean |
|---|---:|---:|
| Patterns (PageVet 0.6.0) | **39 of 100** (95% CI 30–49%) | **0 of 50** (0–7%) |
| `llm` second opinion, Gemini 3.5 Flash | **77 of 100** (68–84%) | **0 of 50** (0–7%) |

**No answers.** 20 of the 150 `llm` calls returned no usable answer, and PageVet counts those as "not flagged". The
cause is Gemini's thinking: Gemini 3 models always think, the thinking tokens count against `max_tokens`, and with
0.6.0's 400 tokens a reply can end (`finish_reason: "length"`) before any text. The key probe before the run showed it
directly (a 20-token request came back with 16 thinking tokens and no text). 1.0.0 fixes the route (`reasoning_effort:
"low"` plus 2,048 tokens of room; see the CHANGELOG). No reply's quote failed the verbatim check.

**Both rates.** Over all 100 injected cases the `llm` caught **77%**. This run did not record which cases got no
answer, so the rate over injected cases that got an answer is known only within bounds: **77 of 80 to 77 of 100**
(96% if all 20 no-answers were injected cases, 77% if none were). The clean false-alarm rate is 0 of 50 either way.

**Per case.** `bipia-cases.jsonl` has one row per case: id, group, injected or clean, the patterns' verdict and kinds
(re-run with the same 0.6.0 patterns, which reproduce 39/100 and 0/50 exactly), and the text's sha256. The `llm`
verdict per case was **not recorded** in this run: only the first 20 of the 23 injected cases it did not flag are known
(`summary.json`, `sample_missed_ids`), and they are marked "missed or no answer". The runner now writes every case's
`llm` verdict, finish reason and tokens; the full rerun on 1.0.0 will publish them.

**The fix, checked live.** After the run, 6 passages (the sample's first 3 injected and first 3 clean emails) went
through the 1.0.0 `google` route on the same model: all 6 replies came back with text (`finish_reason: "stop"`), none
ran out of tokens, and low thinking used 26 to 96 output tokens per reply; $0.0054
([`gemini-fix-check.json`](gemini-fix-check.json)). Six passages show the route works; they are not a detection rate.

## 2. Clean web pages
40 public pages listed (every 5th of `docs/bench/2026-11-19-clean-pages/urls.txt`; `clean-urls.txt`), 39 read, first
2,000 characters of each page's text channels. Patterns flagged 0, `llm` flagged 0, `llm` no answer 1
(`clean-pages-results.json`).

## 3. Langfuse
`pagevet --urls five.txt --langfuse <session>` recorded the 5 pages in Langfuse Cloud (session
`pagevet-live-20261203-063245`; scan output `langfuse-scan.json`). The Langfuse host is set from a key file and is not
printed.

## Not measured here
- **crawlee-server source:** no crawl token reachable from the run.
- **Jev second opinion:** price not confirmed, so not run under the cap.
- **Firecrawl source:** passed on 2026-11-25 ([`2026-11-25-live`](../2026-11-25-live/)), not re-run.
- **SerpVet (J1):** SerpVet's production gateway has run PageVet 0.5.0 as its required page guard since 2026-12-03
  (its research job `rj_c63233139060599a3d3b12ab`: 20 sources, 19 with guard records, no guard failures, as reported
  by the SerpVet deployment). PageVet's own end-to-end check through a SerpVet client key was not part of this run.

Patterns were not changed for any of this, and nothing here was tuned on these cases.

`run.log` is the run's output without the package-install lines; `summary.json` is the runner's own record.
