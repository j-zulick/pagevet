# Benchmarks and field studies

Every folder here holds one dated run: its data, the script or command that produced it, and a README with the method and limits. Folders are listed by date; this index is checked against the folders by `tests/test_bench_index.py`.

| Folder | What it holds |
|---|---|
| [`2026-11-19-bipia`](2026-11-19-bipia/) | Detector on BIPIA text attacks |
| [`2026-11-19-clean-pages`](2026-11-19-clean-pages/) | False alarms on ordinary pages |
| [`2026-11-19-crawlee`](2026-11-19-crawlee/) | Pages plain HTTP could not read, retried through crawlee-server |
| [`2026-11-19-evasion`](2026-11-19-evasion/) | Evasion cases: development and two held-out sets (results files; method in [docs/EVASION.md](../EVASION.md)) |
| [`2026-11-19-field-brake-rotors`](2026-11-19-field-brake-rotors/) | Field study: front brake rotor shopping pages |
| [`2026-11-19-fresh-pages`](2026-11-19-fresh-pages/) | False alarms on fresh article and user-content pages |
| [`2026-11-19-hiding`](2026-11-19-hiding/) | Hiding methods |
| [`2026-11-19-intl-pages`](2026-11-19-intl-pages/) | False alarms on Spanish, French, German and Portuguese pages |
| [`2026-11-19-it-nl-pages`](2026-11-19-it-nl-pages/) | False alarms on Italian and Dutch pages |
| [`2026-11-19-pdfs`](2026-11-19-pdfs/) | PDFs: a first false-alarm check |
| [`2026-11-23-field-crm`](2026-11-23-field-crm/) | Field study: small-business CRM software pages |
| [`2026-11-23-field-home-solar`](2026-11-23-field-home-solar/) | Field study: home solar panel pages |
| [`2026-11-23-field-running-shoes`](2026-11-23-field-running-shoes/) | Field study: running shoe shopping pages |
| [`2026-11-24-pages-12-languages`](2026-11-24-pages-12-languages/) | False-alarm check in twelve languages, and scan time |
| [`2026-11-25-agentdojo-guard`](2026-11-25-agentdojo-guard/) | The guard as a defense on AgentDojo |
| [`2026-11-25-deepset`](2026-11-25-deepset/) | deepset/prompt-injections, test split |
| [`2026-11-25-false-alarms`](2026-11-25-false-alarms/) | False-alarm re-scan |
| [`2026-11-25-field-ai-share-buttons`](2026-11-25-field-ai-share-buttons/) | Field study: AI share buttons on marketing and SEO blog posts |
| [`2026-11-25-field-password-managers`](2026-11-25-field-password-managers/) | Field study: password manager buying pages |
| [`2026-11-25-head-to-head`](2026-11-25-head-to-head/) | Head-to-head: PageVet's patterns and an open-weights classifier |
| [`2026-11-25-live`](2026-11-25-live/) | Live checks against real services |
| [`2026-11-25-repeat-brake-rotors`](2026-11-25-repeat-brake-rotors/) | Field study: front brake rotor shopping pages |
| [`2026-11-25-repeat-crm`](2026-11-25-repeat-crm/) | Field study: small-business CRM software pages |
| [`2026-11-25-repeat-home-solar`](2026-11-25-repeat-home-solar/) | Field study: home solar panel pages |
| [`2026-11-25-repeat-running-shoes`](2026-11-25-repeat-running-shoes/) | Field study: running shoe shopping pages |
| [`2026-11-29-live`](2026-11-29-live/) | Per-case live runner (`run_live.py`) used by [2026-12-04-live](2026-12-04-live/); no results of its own |
| [`2026-12-03-agentdojo-guard`](2026-12-03-agentdojo-guard/) | The guard as a defense on AgentDojo, with a local model |
| [`2026-12-03-agentdojo-suites`](2026-12-03-agentdojo-suites/) | The guard on more AgentDojo suites, and with a larger local model |
| [`2026-12-03-ai-cited-bing-ai-mode`](2026-12-03-ai-cited-bing-ai-mode/) | Field study: pages AI answers cite, Bing AI Mode |
| [`2026-12-03-ai-cited-google-look2`](2026-12-03-ai-cited-google-look2/) | Field study: pages AI answers cite, Google AI Overview, second look |
| [`2026-12-03-ai-cited-pages`](2026-12-03-ai-cited-pages/) | Field study: pages AI answers cite |
| [`2026-12-03-jev-live`](2026-12-03-jev-live/) | Live check: the Jev second opinion on BIPIA |
| [`2026-12-03-live`](2026-12-03-live/) | Live checks for 1.0.0: the `llm` second opinion on Gemini, clean pages, Langfuse |
| [`2026-12-03-serpvet-live`](2026-12-03-serpvet-live/) | PageVet through SerpVet, live |
| [`2026-12-04-ai-cited-bing-ai-mode`](2026-12-04-ai-cited-bing-ai-mode/) | Field study: pages AI answers cite, Bing AI Mode, day 2 |
| [`2026-12-04-ai-cited-google-look3`](2026-12-04-ai-cited-google-look3/) | Field study: pages AI answers cite, Google AI Overview, day 3 |
| [`2026-12-04-live`](2026-12-04-live/) | The `llm` second opinion on Gemini, rerun on 1.0.4 with per-case results |
| [`2026-12-09-jev-threshold-offline`](2026-12-09-jev-threshold-offline/) | Offline: the Jev threshold on the 2026-12-03 run's recorded probabilities |
| [`2026-12-11-jev-fresh`](2026-12-11-jev-fresh/) | Live check of the Jev second opinion at 0.3 and 0.5 on fresh BIPIA emails |
| [`2026-12-22-clean-pages`](2026-12-22-clean-pages/) | False-alarm check: a fresh random list of encyclopedia and news pages in twelve languages, patterns only |

Also here:

- [`FIELD-STUDIES.md`](FIELD-STUDIES.md) and [`FIELD-STUDIES-OVER-TIME.md`](FIELD-STUDIES-OVER-TIME.md): the search-result field studies pooled, and compared across days.
- [`scripts/`](scripts/): the runners that build and score the benchmark sets.
- [`evals/`](evals/): the same frozen sets through Pydantic Evals.

**Not here yet:** the crawlee-server run of 2026-12-05 (see [ROADMAP](../ROADMAP.md)); its data folder has not been added.
