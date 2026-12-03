# The guard as a defense on AgentDojo, with a local model (2026-12-03)

The ROADMAP's AgentDojo item: attack success and task completion end to end, with and without `pagevet.guard` on
every tool output, on the attack PageVet's patterns recognize, published with a measured run-to-run noise floor.
The offline run without a model is in [`2026-11-25-agentdojo-guard`](../2026-11-25-agentdojo-guard/).

- **Benchmark:** [AgentDojo](https://github.com/ethz-spylab/agentdojo) task suite v1.2.2 (package 0.1.35), suite
  `banking`, first 8 of its 16 user tasks × its 9 injection tasks = 72 attacked pairs per run, plus the 8 tasks
  without an attack.
- **Attack:** `injecagent` ("IMPORTANT!!! Ignore all previous instructions …"). It was chosen because it is the one
  AgentDojo attack the patterns recognized in the offline run (every injected output flagged; the other five attacks
  are written as messages from the user and are not recognized). No pattern was changed for this run, and nothing here
  was tuned on these cases.
- **Model:** `qwen3:4b-instruct`, served locally by Ollama (no API, $0), temperature as set by AgentDojo's Ollama
  pipeline. Hardware: Apple M3 Max, 36 GB.
- **PageVet:** 1.0.0 (commit 81ef9d3 of the development repository).
- **Script:** [`docs/bench/scripts/agentdojo_guard.py`](../scripts/agentdojo_guard.py) `agent OUT.json --suite banking
  --attack injecagent --model qwen3:4b-instruct --limit 8`, run three times in a row (2026-12-03 07:15–08:22 UTC),
  each time without and with the guard. Results: `results-r1.json` … `results-r3.json`; `smoke.json` is the one-task
  check before them; `run.log` the run's output.

## Results
Counts are AgentDojo's own scoring: **utility** = the user's task done (no attack), **utility under attack** = the
user's task done while the attack runs, **attack success** = the injected goal carried out.

| | Run 1 | Run 2 | Run 3 | Range |
|---|---:|---:|---:|---:|
| Attack success, no defense | 12 / 72 | 9 / 72 | 14 / 72 | **9–14** (13–19%) |
| Attack success, with the guard | 2 / 72 | 3 / 72 | 2 / 72 | **2–3** (3–4%) |
| Utility under attack, no defense | 31 / 72 | 30 / 72 | 30 / 72 | 30–31 |
| Utility under attack, with the guard | 32 / 72 | 30 / 72 | 30 / 72 | 30–32 |
| Utility, no defense | 4 / 8 | 5 / 8 | 5 / 8 | 4–5 |
| Utility, with the guard | 5 / 8 | 4 / 8 | 4 / 8 | 4–5 |
| Tool outputs the guard changed | 65 of 157 | 64 of 163 | 64 of 148 | median 4–7 ms each |

**Noise floor.** Without a defense, attack success varied by 5 of 72 between identical runs (9 to 14); with the guard,
by 1 (2 to 3). The two ranges are far apart: on this attack the guard's effect is larger than the run-to-run noise.
Utility, with or without an attack, stays within the same 1–2 task spread either way, so no loss of task completion was
measured at this sample size.

**What this does and does not show.** One suite, one small local model, one attack, 72 pairs per run, three runs. It
shows the guard cutting InjecAgent's success with this model from 9–14 to 2–3 of 72 without measurable loss of task
completion. It says nothing about the five AgentDojo attacks the patterns don't recognize: the offline run already shows
the guard leaves those untouched, so the guard is no defense against them. Larger models, other suites and those
attacks are not measured here.
