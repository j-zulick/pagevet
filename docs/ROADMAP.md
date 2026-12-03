# Roadmap

What each release added is in the [CHANGELOG](../CHANGELOG.md). Next, in order:

- **AgentDojo with a local model:** attack success and task completion end to end, with and without the guard, on the attack the patterns recognize (InjecAgent's); published only with a measured run-to-run noise floor ([`docs/bench/2026-11-25-agentdojo-guard/`](bench/2026-11-25-agentdojo-guard/)).
- **The `llm` second opinion on Gemini, rerun on 1.0.0 with per-case results:** the 2026-12-03 run ([`docs/bench/2026-12-03-live/`](bench/2026-12-03-live/)) was on 0.6.0, where 20 of 150 Gemini replies ran out of tokens while thinking, and it recorded the `llm` verdicts only in aggregate.
- **PageVet through SerpVet end to end:** `pagevet --via serpvet` and SerpVet search with a SerpVet client key, and the guard records of a SerpVet research job, measured from PageVet's side.
- **Still not measured:** the crawlee-server source (no crawl token) and the Jev second opinion (price not confirmed).

Measured so far: the patterns on BIPIA, clean pages, evasion, hiding and twelve languages; ProtectAI's classifier head to head ([`2026-11-25-head-to-head`](bench/2026-11-25-head-to-head/)); the Firecrawl source ([`2026-11-25-live`](bench/2026-11-25-live/)); the `llm` second opinion on Gemini 3.5 Flash and Langfuse records ([`2026-12-03-live`](bench/2026-12-03-live/)).

Not planned: generating injections, or any feature aimed at defeating other detectors.
