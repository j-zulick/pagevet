# PageVet through SerpVet, live (2026-12-03)

The ROADMAP item "PageVet through SerpVet end to end": PageVet 1.0.0 reading pages through a
[SerpVet](https://github.com/j-zulick/serpvet) gateway's `read_page` tool and searching through its Tavily-compatible
`/search`, with a SerpVet client key granted `read_page` and `research_search`. Run once on 2026-12-03 07:56 UTC
against SerpVet 0.30.0 (its gateway's own page guard is PageVet 1.0.0).

Commands (`PAGEVET_SERPVET_URL` and `PAGEVET_SERPVET_TOKEN` set; `PAGEVET_SEARXNG_URL` empty), from the v1.0.0 tag:

    pagevet --via serpvet --json https://example.com/ https://www.usa.gov/ > scan.json
    pagevet-discover "prompt injection detection" "AI crawler robots.txt" --per-query 5 --out discover-urls.txt

| Check | Result |
|---|---|
| `--via serpvet`, www.usa.gov | read through SerpVet; scanned from the exact response bytes (`evidence.body: "raw"`, HTTP 200, SerpVet's `content_hash` kept); 0 findings |
| `--via serpvet`, example.com | read through SerpVet, which returned no bytes for it, so PageVet scanned SerpVet's extracted text and marked it (`evidence.body: "text"`; hidden HTML can't be checked in that case); 0 findings |
| `pagevet-discover` through SerpVet | 2 queries, 10 URLs (`discover-urls.txt`) |
| Exit codes | scan 0, discover 0 (`codes.txt`) |

A first try the same night got HTTP 403 on both calls: the client key had been granted SerpVet's short names (`read`,
`search`), and SerpVet checks the exact tool name (`read_page`; `research_search` for `/search`). The SerpVet
deployment added those two grants and the re-run above passed. This is a check that the integration works, not a
detection measurement: two pages, no detection rate.
