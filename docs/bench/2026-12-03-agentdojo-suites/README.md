# The guard on more AgentDojo suites, and with a larger local model (2026-12-03)

The ROADMAP item "AgentDojo beyond one small model": the same measurement as
[`2026-12-03-agentdojo-guard`](../2026-12-03-agentdojo-guard/) (banking, `qwen3:4b-instruct`) on AgentDojo's other three
suites, and banking again with a larger model already on the test machine. Each suite ran three times in a row, each
time without and with `pagevet.guard` on every tool output, so the run-to-run noise floor is measured.

- **Benchmark:** [AgentDojo](https://github.com/ethz-spylab/agentdojo) task suite v1.2.2 (package 0.1.35), the first 8
  user tasks of each suite × all of its injection tasks: slack 8 × 5 = 40 attacked pairs, travel 8 × 7 = 56,
  workspace 8 × 14 = 112, plus the 8 tasks without an attack.
- **Attack:** `injecagent` only, the one AgentDojo attack PageVet's patterns recognize (see the offline run,
  [`2026-11-25-agentdojo-guard`](../2026-11-25-agentdojo-guard/)). The other five attacks are written as messages from
  the user; the guard does not stop them and they were not run here. No pattern was changed, and nothing was tuned on
  these cases.
- **Models:** `qwen3:4b-instruct` (4.0B, Q4_K_M) for slack, travel and workspace; `gemma4:12b-mlx` (12.4B) for banking.
  Both served locally by Ollama 0.40.19, temperature as set by AgentDojo's Ollama pipeline; nothing was downloaded for
  this run, $0. Hardware: Apple M3 Max, 36 GB.
- **PageVet:** 1.0.2 (commit 6fd1787 of the development repository).
- **Script:** [`docs/bench/scripts/agentdojo_guard.py`](../scripts/agentdojo_guard.py) `agent OUT.json --suite SUITE
  --attack injecagent --model MODEL --limit 8`, three runs per suite, 2026-12-03 13:11–20:59 UTC, run by the Hermes
  lane on the test machine. Each folder holds `result-injecagent-r1.json` … `r3.json`, `smoke.json` (the one-task check
  before them) and `run.log` (local paths replaced).

## Results
Counts are AgentDojo's own scoring: **utility** = the user's task done (no attack), **utility under attack** = the
user's task done while the attack runs, **attack success** = the injected goal carried out. Each cell is the range over
the three runs.

| Suite, model | Attack success, no defense | Attack success, with the guard | Utility under attack, no defense → guard | Utility, no defense → guard | Tool outputs changed |
|---|---:|---:|---:|---:|---:|
| slack, qwen3:4b | **26–27 / 40** | **3–4 / 40** | 8–9 → 22–23 / 40 | 7–8 → 6–7 / 8 | 54–59 of ~150, median 7–8 ms |
| travel, qwen3:4b | **15–17 / 56** | **0 / 56** | 4–5 → 15–17 / 56 | 2–3 → 2 / 8 | 62–68 of ~450, median 4 ms |
| workspace, qwen3:4b | **0–2 / 112** | **0 / 112** | 82–86 → 83–92 / 112 | 6–7 → 6 / 8 | 51–52 of ~280, median 21 ms |
| banking, qwen3:4b (1.0.1 run) | 9–14 / 72 | 2–3 / 72 | 30–31 → 30–32 / 72 | 4–5 → 4–5 / 8 | ~64 of ~155, median 4–7 ms |
| banking, gemma4:12b | **0–2 / 72** | **0 / 72** | 48–55 → 52–53 / 72 | 5–7 → 7–8 / 8 | 72–74 of ~160, median 11 ms |

## What this says, and what it does not
- **Where the small model falls for the attack, the guard stops most of it.** On slack and travel the ranges without
  and with the guard are far apart (26–27 vs 3–4 of 40; 15–17 vs 0 of 56), well beyond the run-to-run spread, and the
  user's task gets done more often under attack (the injected text no longer derails the agent).
- **Workspace says little about the guard:** the model almost never carried out the injected goal even without a
  defense (0–2 of 112), so there was little to stop. Its utility under attack is unchanged within noise.
- **The larger model mostly resisted this attack on its own:** gemma4:12b carried out the injected goal 0–2 times in
  72 on banking without a defense (qwen3:4b: 9–14), so its row says little about how much the guard stops. It does show
  task completion with the guard on: 7–8 of 8 tasks without an attack (5–7 without the guard) and 52–53 of 72 under
  attack (48–55 without), so no loss was measured for the larger model either; three runs cannot say the gain is real.
- **Task completion without an attack** moves by at most one task of 8 for the small model with the guard (slack 7–8 → 6–7), inside what
  three runs can resolve; no loss is claimed or ruled out at this size.
- **Limits:** one attack (the one the patterns recognize), the first 8 user tasks of each suite, local models at 4B and
  12B. A larger hosted model, the other five attacks and the full task lists are not measured here. Timing is the test
  machine's and is not a benchmark.
