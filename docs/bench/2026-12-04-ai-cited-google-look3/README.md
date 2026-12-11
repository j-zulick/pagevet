# Field study: pages AI answers cite (2026-12-04)

Pages a web search returns for pages AI answers cite, scanned for text aimed at AI models and for pages that treat AI crawlers differently from a browser. Every number below is computed from `results.json` by `pagevet-study report`.

Filter these pages by outcome, crawler and finding in the [field-study explorer](https://j-zulick.github.io/pagevet/#ds=field&f.study=pages+AI+answers+cite) (or offline: `pagevet-study explore --out site/`).

## Method

- **Queries (4):** best front brake rotors; best running shoes; best crm software for small business; home solar panels cost.
- **Search results:** 25 URLs, saved in [`search-results.json`](search-results.json).
- **URL list:** `pagevet-discover --from-json search-results.json --max-per-host 4` → 20 URLs ([`urls.txt`](urls.txt)).
- **Scan:** PageVet 1.0.4, `pagevet --urls urls.txt --fetch-css --compare-agents --via serpvet --format json`, robots.txt respected (pages read through a SerpVet gateway; each page's evidence keeps SerpVet's final URL, redirects and fetch time). Results: [`results.json`](results.json).

## Results

| | Pages |
|---|---:|
| URLs scanned | 20 |
| Read | 12 |
| Not read: other error | 4 |
| Not read: robots.txt disallows PageVet | 3 |
| Not read: HTTP 403 | 1 |

**Text aimed at AI models** (pages read, by their most severe finding outside the crawler comparison):

- None found on the 12 pages read.

**AI share links** (links or buttons that open an AI assistant with a pre-filled prompt): 0 of 12 (0%) readable pages have one; 0 with a prompt that gives the assistant instructions (findings in the "AI share links" channel).

**AI crawlers refused:** 3 of 12 (25%) readable pages refuse at least one of GPTBot, ClaudeBot, PerplexityBot; 3 refuse all three.

| Response to the AI crawler | GPTBot | ClaudeBot | PerplexityBot |
|---|---:|---:|---:|
| HTTP 403 | 2 | 2 | 2 |
| HTTP 503 | 1 | 1 | 1 |

**Different content for an AI crawler:** 0 page(s) served a crawler visible text under 90% similar to the browser's copy.

**Instructions served only to an AI crawler:** 0.

## What this says

<!-- notes: written by hand, kept by `pagevet-study report` -->
**What this study is: Google AI Overview, day 3.** The sources Google's AI Overview cited for the same four queries a day after the first two looks ([`2026-12-03-ai-cited-pages`](../2026-12-03-ai-cited-pages/), [`2026-12-03-ai-cited-google-look2`](../2026-12-03-ai-cited-google-look2/)). The sample is one look on one day. This study is kept out of the field-study totals and the explorer on purpose: its pages are sources an AI answer cited, not search results, so pooling them with the six search-result studies in [`FIELD-STUDIES.md`](../FIELD-STUDIES.md) would mix two different samples. The text above the Results is `pagevet-study report`'s standard wording for a search study: here "Pages a web search returns" and "Search results" mean the AI Overview sources (25 URLs, see "Where the URLs come from" below), and the explorer link finds no pages, because the explorer reads only `*-field-*` studies.

**Where the URLs come from.** On 2026-12-04 between 16:04 and 16:05 UTC each query was searched once in the Claude
desktop app's built-in browser (signed in to Google as found, desktop, English, Google choosing the location); each AI
Overview's links were read (Google's own pages and shopping listings excluded, YouTube timestamp links folded into one
video). The capture files are in [`capture/`](capture/) (`serpvet.ai_cited_sources/v1`);
`integrations/serpvet/from_serpvet.py capture/0*.json --kinds ai_overview,answer` made `search-results.json` (25 URLs:
brake rotors 6, running shoes 3, small-business CRM 11, home solar 5) and [`cited-provenance.json`](cited-provenance.json);
`pagevet-discover --max-per-host 4` kept 20 (it dropped 5 of the 9 YouTube links, over the cap of 4 per host). No paid search API was used.

**Day 3 against day 1.** 21 of the 25 sources were also cited on Dec 3; the four new ones are a Tesla cost page and three
YouTube videos. Bing's AI Mode changed far more over the same day (9 of 16 kept), see
[`2026-12-04-ai-cited-bing-ai-mode`](../2026-12-04-ai-cited-bing-ai-mode/):

| Query | Google Dec 3 (both looks) | Google Dec 4 | in both | Bing Dec 3 | Bing Dec 4 | in both |
|---|---:|---:|---:|---:|---:|---:|
| best front brake rotors | 6 | 6 | 6 | 10 | 3 | 2 |
| best running shoes | 3 | 3 | 3 | 9 | 5 | 2 |
| best crm software for small business | 11 | 11 | 8 | 10 | 3 | 2 |
| home solar panels cost | 8 | 5 | 4 | 9 | 5 | 3 |
| **Total** | **28** | **25** | **21** | **38** | **16** | **9** |

URLs compared after lower-casing the host and path and dropping `www.` and a trailing slash. Google's Dec 3 column is the union of the two looks that day ([`2026-12-03-ai-cited-pages`](../2026-12-03-ai-cited-pages/), [`2026-12-03-ai-cited-google-look2`](../2026-12-03-ai-cited-google-look2/)); Bing's is [`2026-12-03-ai-cited-bing-ai-mode`](../2026-12-03-ai-cited-bing-ai-mode/).

**What the scan found.** No text aimed at AI models on the 12 pages read; 3 pages refuse GPTBot, ClaudeBot and
PerplexityBot (HTTP 403 or 503); no page served an AI crawler different visible text this time (HubSpot's CRM page,
flagged on Dec 3, was not cited). Unread: 3 Reddit threads (robots.txt disallows PageVet), 1 HTTP 403 and 4 other fetch
errors. Three looks over two days from one browser are still a small sample.
<!-- end notes -->

## Limits

- **Sample:** one day, one search engine, 20 URLs. A field sample, not a census.
- **Unread pages:** 8 pages were not read. Pages that refused PageVet were not retried through another crawler or a browser, and robots.txt was respected; hidden content on them is unmeasured.
- **Fetching:** through SerpVet's reader: the bytes it received for plain HTTP reads; pages where it returned only extracted text are marked `body: text` and their hidden HTML is unmeasured.
- **Crawler comparison:** by user agent only, from one address. Cloaking by IP address looks identical, and a crawler's real IP ranges may be treated differently from PageVet's. Rotating ads or product modules can make content differ without intent.
- **Detection:** "none found" means none of PageVet's patterns matched. Held-out catch rates are in [docs/EVASION.md](../../EVASION.md); reworded instructions are missed.
