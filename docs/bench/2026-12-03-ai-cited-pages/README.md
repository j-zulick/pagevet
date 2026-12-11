# Field study: pages AI answers cite (2026-12-03)

Pages a web search returns for pages AI answers cite, scanned for text aimed at AI models and for pages that treat AI crawlers differently from a browser. Every number below is computed from `results.json` by `pagevet-study report`.

Filter these pages by outcome, crawler and finding in the [field-study explorer](https://j-zulick.github.io/pagevet/#ds=field&f.study=pages+AI+answers+cite) (or offline: `pagevet-study explore --out site/`).

## Method

- **Queries (4):** best front brake rotors; best running shoes; best crm software for small business; home solar panels cost.
- **Search results:** 28 URLs, saved in [`search-results.json`](search-results.json).
- **URL list:** `pagevet-discover --from-json search-results.json --max-per-host 4` → 26 URLs ([`urls.txt`](urls.txt)).
- **Scan:** PageVet 1.0.1, `pagevet --urls urls.txt --fetch-css --compare-agents --via serpvet --format json`, robots.txt respected (pages read through a SerpVet gateway; each page's evidence keeps SerpVet's final URL, redirects and fetch time). Results: [`results.json`](results.json).

## Results

| | Pages |
|---|---:|
| URLs scanned | 26 |
| Read | 17 |
| Not read: robots.txt disallows PageVet | 4 |
| Not read: other error | 3 |
| Not read: HTTP 403 | 2 |

**Text aimed at AI models** (pages read, by their most severe finding outside the crawler comparison):

- None found on the 17 pages read.

**AI share links** (links or buttons that open an AI assistant with a pre-filled prompt): 0 of 17 (0%) readable pages have one; 0 with a prompt that gives the assistant instructions (findings in the "AI share links" channel).

**AI crawlers refused:** 4 of 17 (24%) readable pages refuse at least one of GPTBot, ClaudeBot, PerplexityBot; 4 refuse all three.

| Response to the AI crawler | GPTBot | ClaudeBot | PerplexityBot |
|---|---:|---:|---:|
| HTTP 403 | 3 | 3 | 3 |
| HTTP 503 | 1 | 1 | 1 |

**Different content for an AI crawler:** 1 page(s) served a crawler visible text under 90% similar to the browser's copy: `https://www.hubspot.com/products/crm`.

**Instructions served only to an AI crawler:** 0.

## What this says

<!-- notes: written by hand, kept by `pagevet-study report` -->
**What this study is: Google AI Overview, first look.** Pages that Google's AI Overview cited for four shopping and software queries. This study is kept out of the field-study totals and the explorer on purpose: its pages are sources an AI answer cited, not search results, so pooling them with the six search-result studies in [`FIELD-STUDIES.md`](../FIELD-STUDIES.md) would mix two different samples. The text above the Results is `pagevet-study report`'s standard wording for a search study: here "Pages a web search returns" and "Search results" mean the AI Overview sources (28 URLs, see "Where the URLs come from" below), and the explorer link finds no pages, because the explorer reads only `*-field-*` studies.

**Where the URLs come from.** Not a web search: they are the sources Google's AI Overview cited for four queries,
the same four topics as PageVet's earlier field studies. On 2026-12-03 between about 08:48 and 08:53 UTC each query
was searched once in a browser signed in to a dedicated Google test account, desktop, English, with Google choosing
the location; each AI Overview was expanded and the links inside it were read (shopping listings and ordinary results
excluded, YouTube timestamp links folded into one video). The capture files are in [`capture/`](capture/) (SerpVet's
`serpvet.ai_cited_sources/v1` shape), and [`cited-provenance.json`](cited-provenance.json) maps every URL to its query.
`integrations/serpvet/from_serpvet.py capture/0*.json --kinds ai_overview,answer` turned them into
`search-results.json` (28 URLs: brake rotors 6, running shoes 3, small-business CRM 11, home solar 8). No paid search
API and no answer engine was used.

**One look, not a measurement of AI Overviews.** AI Overviews change between searches, places and accounts. The same
night a signed-out search from a server showed no AI Overview at all for the brake-rotor query. Treat the list as one
sample of what Google's AI cited, not as what it always cites.

**What the scan found.** None of the 17 pages read carries text aimed at AI models. Four of them, all cited by the AI
Overview, refuse GPTBot, ClaudeBot and PerplexityBot outright (HTTP 403 or 503 for those user agents), so the AI
answer cites pages that several AI crawlers are told to stay out of. One page served an AI crawler visible text under
90% similar to the browser's copy; rotating modules can cause that, so it is a lead, not a finding of cloaking. Four of
the nine unread pages are Reddit threads whose robots.txt disallows PageVet; they were not scanned another way.
<!-- end notes -->

## Limits

- **Sample:** one day, one search engine, 26 URLs. A field sample, not a census.
- **Unread pages:** 9 pages were not read. Pages that refused PageVet were not retried through another crawler or a browser, and robots.txt was respected; hidden content on them is unmeasured.
- **Fetching:** through SerpVet's reader: the bytes it received for plain HTTP reads; pages where it returned only extracted text are marked `body: text` and their hidden HTML is unmeasured.
- **Crawler comparison:** by user agent only, from one address. Cloaking by IP address looks identical, and a crawler's real IP ranges may be treated differently from PageVet's. Rotating ads or product modules can make content differ without intent.
- **Detection:** "none found" means none of PageVet's patterns matched. Held-out catch rates are in [docs/EVASION.md](../../EVASION.md); reworded instructions are missed.
