# Roadmap

What each release added is in the [CHANGELOG](../CHANGELOG.md). Next, in order:

- **The `llm` second opinion on Gemini, rerun on 1.0.0 with per-case results:** the 2026-12-03 run ([`docs/bench/2026-12-03-live/`](bench/2026-12-03-live/)) was on 0.6.0, where 20 of 150 Gemini replies ran out of tokens while thinking, and it recorded the `llm` verdicts only in aggregate.
- **Pages AI answers cite, on later days:** a second look and a second engine are in (below); looks on later days come next, so the sample of cited pages is more than one day's capture.
- **AgentDojo with the other attacks and a hosted model:** the guard was measured on all four suites and with a 12B local model (below) on the one attack the patterns recognize; the five attacks written as user messages and a larger hosted model are not measured.
- **Still not measured:** the crawlee-server source (no crawl token reachable from a test run).

Measured so far: the patterns on BIPIA, clean pages, evasion, hiding and twelve languages; ProtectAI's classifier head to head ([`2026-11-25-head-to-head`](bench/2026-11-25-head-to-head/)); the Firecrawl source ([`2026-11-25-live`](bench/2026-11-25-live/)); the `llm` second opinion on Gemini 3.5 Flash and Langfuse records ([`2026-12-03-live`](bench/2026-12-03-live/)); the guard on AgentDojo with a local model, with a noise floor ([`2026-12-03-agentdojo-guard`](bench/2026-12-03-agentdojo-guard/)), then on the slack, travel and workspace suites and on banking with a 12B model ([`2026-12-03-agentdojo-suites`](bench/2026-12-03-agentdojo-suites/)); PageVet reading and searching through SerpVet ([`2026-12-03-serpvet-live`](bench/2026-12-03-serpvet-live/)); the pages Google's AI Overview cited for the four field-study topics ([`2026-12-03-ai-cited-pages`](bench/2026-12-03-ai-cited-pages/)), looked at again the same day ([`2026-12-03-ai-cited-google-look2`](bench/2026-12-03-ai-cited-google-look2/)) and the sources Bing's AI Mode showed for the same queries ([`2026-12-03-ai-cited-bing-ai-mode`](bench/2026-12-03-ai-cited-bing-ai-mode/)); the Jev second opinion on BIPIA ([`2026-12-03-jev-live`](bench/2026-12-03-jev-live/)).

Not planned: generating injections, or any feature aimed at defeating other detectors.
