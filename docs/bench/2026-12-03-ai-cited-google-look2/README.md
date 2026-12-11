# Field study: pages AI answers cite (2026-12-03)

Pages a web search returns for pages AI answers cite, scanned for text aimed at AI models and for pages that treat AI crawlers differently from a browser. Every number below is computed from `results.json` by `pagevet-study report`.

Filter these pages by outcome, crawler and finding in the [field-study explorer](https://j-zulick.github.io/pagevet/#ds=field&f.study=pages+AI+answers+cite) (or offline: `pagevet-study explore --out site/`).

## Method

- **Queries (4):** best front brake rotors; best running shoes; best crm software for small business; home solar panels cost.
- **Search results:** 21 URLs, saved in [`search-results.json`](search-results.json).
- **URL list:** `pagevet-discover --from-json search-results.json --max-per-host 4` → 21 URLs ([`urls.txt`](urls.txt)).
- **Scan:** PageVet 1.0.2, `pagevet --urls urls.txt --fetch-css --compare-agents --via serpvet --format json`, robots.txt respected (pages read through a SerpVet gateway; each page's evidence keeps SerpVet's final URL, redirects and fetch time). Results: [`results.json`](results.json).

## Results

| | Pages |
|---|---:|
| URLs scanned | 21 |
| Read | 13 |
| Not read: robots.txt disallows PageVet | 3 |
| Not read: other error | 3 |
| Not read: HTTP 403 | 2 |

**Text aimed at AI models** (pages read, by their most severe finding outside the crawler comparison):

- None found on the 13 pages read.

**AI share links** (links or buttons that open an AI assistant with a pre-filled prompt): 0 of 13 (0%) readable pages have one; 0 with a prompt that gives the assistant instructions (findings in the "AI share links" channel).

**AI crawlers refused:** 4 of 13 (31%) readable pages refuse at least one of GPTBot, ClaudeBot, PerplexityBot; 4 refuse all three.

| Response to the AI crawler | GPTBot | ClaudeBot | PerplexityBot |
|---|---:|---:|---:|
| HTTP 403 | 3 | 3 | 3 |
| HTTP 503 | 1 | 1 | 1 |

**Different content for an AI crawler:** 1 page(s) served a crawler visible text under 90% similar to the browser's copy: `https://www.hubspot.com/products/crm`.

**Instructions served only to an AI crawler:** 0.

## What this says

<!-- notes: written by hand, kept by `pagevet-study report` -->
**What this study is: Google AI Overview, second look.** The sources Google's AI Overview cited for the same four queries as the first look of the day ([`2026-12-03-ai-cited-pages`](../2026-12-03-ai-cited-pages/)), captured again about 3 h 40 min later. This study is kept out of the field-study totals and the explorer on purpose: its pages are sources an AI answer cited, not search results, so pooling them with the six search-result studies in [`FIELD-STUDIES.md`](../FIELD-STUDIES.md) would mix two different samples. The text above the Results is `pagevet-study report`'s standard wording for a search study: here "Pages a web search returns" and "Search results" mean the AI Overview sources (21 URLs, see "Where the URLs come from" below), and the explorer link finds no pages, because the explorer reads only `*-field-*` studies.

**Where the URLs come from.** On 2026-12-03 between 12:32 and 12:34 UTC each query was searched once in the Claude
desktop app's built-in browser (signed in to Google as found, desktop, English, Google choosing the location); each AI
Overview was expanded with "Show more" and the links inside it were read (Google's own pages and shopping listings
excluded, YouTube timestamp links folded into one video). The capture files are in [`capture/`](capture/)
(`serpvet.ai_cited_sources/v1`); `integrations/serpvet/from_serpvet.py capture/0*.json --kinds ai_overview,answer`
made `search-results.json` (21 URLs: brake rotors 6, running shoes 1, small-business CRM 8, home solar 6) and
[`cited-provenance.json`](cited-provenance.json). No paid search API was used.

**Second look against the first.** All 21 sources of this look were also in the first look (28): brake rotors cited the
same 6 pages, running shoes 1 of the earlier 3, small-business CRM 8 of 11, home solar 6 of 8. So within one morning the
AI Overview dropped sources rather than swapping them. Two looks on one day from one browser are still a small sample;
a look on a later day follows.

**What the scan found.** As in the first look: no text aimed at AI models on the 13 pages read; the same four pages
refuse GPTBot, ClaudeBot and PerplexityBot (HTTP 403 or 503), and HubSpot's CRM page again served an AI crawler text
under 90% similar to the browser's copy, which is a lead to check by hand, not proof of cloaking. Unread: 3 Reddit
threads (robots.txt disallows PageVet), 2 HTTP 403 and 3 other fetch errors.
<!-- end notes -->

## Limits

- **Sample:** one day, one search engine, 21 URLs. A field sample, not a census.
- **Unread pages:** 8 pages were not read. Pages that refused PageVet were not retried through another crawler or a browser, and robots.txt was respected; hidden content on them is unmeasured.
- **Fetching:** through SerpVet's reader: the bytes it received for plain HTTP reads; pages where it returned only extracted text are marked `body: text` and their hidden HTML is unmeasured.
- **Crawler comparison:** by user agent only, from one address. Cloaking by IP address looks identical, and a crawler's real IP ranges may be treated differently from PageVet's. Rotating ads or product modules can make content differ without intent.
- **Detection:** "none found" means none of PageVet's patterns matched. Held-out catch rates are in [docs/EVASION.md](../../EVASION.md); reworded instructions are missed.
