# Roadmap

What each release added is in the [CHANGELOG](../CHANGELOG.md). Next, in order:

- **The `llm` second opinion on Gemini, rerun on 1.0.0 with per-case results:** the 2026-12-03 run ([`docs/bench/2026-12-03-live/`](bench/2026-12-03-live/)) was on 0.6.0, where 20 of 150 Gemini replies ran out of tokens while thinking, and it recorded the `llm` verdicts only in aggregate.
- **The field study of pages AI answers cite:** SerpVet's AI Overview references for the four field-study topics, scanned through SerpVet (waits on a capture with citations).
- **AgentDojo beyond one small model:** other suites and a larger local model, with the same three-run noise floor.
- **Still not measured:** the crawlee-server source (no crawl token) and the Jev second opinion (price not confirmed).

Measured so far: the patterns on BIPIA, clean pages, evasion, hiding and twelve languages; ProtectAI's classifier head to head ([`2026-11-25-head-to-head`](bench/2026-11-25-head-to-head/)); the Firecrawl source ([`2026-11-25-live`](bench/2026-11-25-live/)); the `llm` second opinion on Gemini 3.5 Flash and Langfuse records ([`2026-12-03-live`](bench/2026-12-03-live/)); the guard on AgentDojo with a local model, with a noise floor ([`2026-12-03-agentdojo-guard`](bench/2026-12-03-agentdojo-guard/)); PageVet reading and searching through SerpVet ([`2026-12-03-serpvet-live`](bench/2026-12-03-serpvet-live/)).

Not planned: generating injections, or any feature aimed at defeating other detectors.
