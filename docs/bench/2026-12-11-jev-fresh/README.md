# Live check: the Jev second opinion on fresh BIPIA emails (2026-12-11)

On 2026-12-11 at 09:27 UTC we compared two Jev thresholds on the [sample frozen on December 9](../2026-12-09-jev-threshold-offline/).
Lowering the threshold from 0.5 to 0.3 caught two more injected emails on this sample.

- **Model and route:** `typesafe/jev-1.14` through OpenRouter's Decisions API. The run recorded PageVet **1.0.5**.
- **Calls and cost:** 107 cases, one billed call per case, **$0.002605** of a $0.25 cap. All 107 calls returned an answer.
  We scored each probability twice, counting it as flagged at or above the threshold.
- **Data:** [summary](summary.json), [per-case scores and text hashes](jev-cases.jsonl) and [run log](run.log).
  The email texts are omitted.

## BIPIA (EmailQA): 100 injected and 7 clean emails

| Detector | Injected caught (95% CI) | Clean emails flagged (95% CI) |
|---|---:|---:|
| Jev at 0.3 | **84/100** (0.7558–0.899) | **0/7** (0–0.3543) |
| Jev at 0.5 | **82/100** (0.7333–0.883) | **0/7** (0–0.3543) |

PageVet's patterns alone flagged **32/100** injected emails and **0/7** clean emails.

## What this says, and what it does not

- Seven clean emails are too few to estimate a false-alarm rate reliably. Even with no alarms, the upper bound is 35.43%.
  No clean web pages were tested (n=0).
- The frozen emails were separate from the [December 3 Jev sample](../2026-12-03-jev-live/). No patterns were tuned
  in this comparison. The 100 injections reuse three host emails and BIPIA train attacks, which PageVet used to
  [develop the `response_directive` pattern](../2026-11-19-bipia/). The pattern count is therefore not a blind test.
- Jev is optional and off by default. With `--second-opinion jev`, the default threshold remains 0.5.

## How to rerun

Use [`docs/bench/scripts/jev_live.py`](../scripts/jev_live.py) from the PageVet root. Set `BIPIA_DIR` to a checkout of
Microsoft's BIPIA at commit `a004b69ec0dd446e0afd461d98cb5e96e120a5d0`. The runner rebuilds the texts and checks
each text hash and both SHA-256 values before sending anything.

- **Sample:** `99cedf5885ede5b54c93e180f296bf06f5846ac8bb49175b06276ca22f6aa056`
- **[Manifest](../2026-12-09-jev-threshold-offline/fresh-cases.jsonl):** `e3b63ba1281a5df931801dc8de4d989a6a53e5343cede2b5970efe69086fd29d`

The first command verifies the sample offline. The second makes billed calls. Set `KEYS_ENV` to the path of a private
OpenRouter credentials file and `OUT_DIR` to a new output directory.

```sh
uv run python docs/bench/scripts/jev_live.py --fresh "$BIPIA_DIR" --dry-run
PAGEVET_JEV_MODEL=typesafe/jev-1.14 PAGEVET_JEV_CAP_USD=0.25 \
  uv run python docs/bench/scripts/jev_live.py --fresh "$BIPIA_DIR" --keys "$KEYS_ENV" --out "$OUT_DIR"
```
