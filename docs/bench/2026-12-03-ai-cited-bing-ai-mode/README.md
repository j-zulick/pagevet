# Field study: pages AI answers cite (2026-12-03)

Pages a web search returns for pages AI answers cite, scanned for text aimed at AI models and for pages that treat AI crawlers differently from a browser. Every number below is computed from `results.json` by `pagevet-study report`.

Filter these pages by outcome, crawler and finding in the [field-study explorer](https://j-zulick.github.io/pagevet/#ds=field&f.study=pages+AI+answers+cite) (or offline: `pagevet-study explore --out site/`).

## Method

- **Queries (4):** best front brake rotors; best running shoes; best crm software for small business; home solar panels cost.
- **Search results:** 38 URLs, saved in [`search-results.json`](search-results.json).
- **URL list:** `pagevet-discover --from-json search-results.json --max-per-host 4` → 38 URLs ([`urls.txt`](urls.txt)).
- **Scan:** PageVet 1.0.2, `pagevet --urls urls.txt --fetch-css --compare-agents --via serpvet --format json`, robots.txt respected (pages read through a SerpVet gateway; each page's evidence keeps SerpVet's final URL, redirects and fetch time). Results: [`results.json`](results.json).

## Results

| | Pages |
|---|---:|
| URLs scanned | 38 |
| Read | 31 |
| Not read: HTTP 403 | 4 |
| Not read: other error | 3 |

**Text aimed at AI models** (pages read, by their most severe finding outside the crawler comparison):

- None found on the 31 pages read.

**AI share links** (links or buttons that open an AI assistant with a pre-filled prompt): 1 of 31 (3%) readable pages have one (ChatGPT 1, Claude 1, Perplexity 1, Grok 1 pages); 0 with a prompt that gives the assistant instructions (findings in the "AI share links" channel).

**AI crawlers refused:** 14 of 31 (45%) readable pages refuse at least one of GPTBot, ClaudeBot, PerplexityBot; 9 refuse all three.

| Response to the AI crawler | GPTBot | ClaudeBot | PerplexityBot |
|---|---:|---:|---:|
| HTTP 403 | 10 | 10 | 8 |
| HTTP 429 | 2 | 1 | 1 |

**Different content for an AI crawler:** 1 page(s) served a crawler visible text under 90% similar to the browser's copy: `https://www.thedrive.com/reviews/27627/best-brake-rotors`.

**Instructions served only to an AI crawler:** 0.

## What this says

<!-- notes: written by hand, kept by `pagevet-study report` -->
**What this study is: Bing AI Mode.** The sources Bing's AI Mode showed with its answers to the same four queries as PageVet's earlier field studies. A second answer engine beside Google's AI Overview ([`2026-12-03-ai-cited-pages`](../2026-12-03-ai-cited-pages/), [`2026-12-03-ai-cited-google-look2`](../2026-12-03-ai-cited-google-look2/)). This study is kept out of the field-study totals and the explorer on purpose: its pages are sources an AI answer cited, not search results, so pooling them with the six search-result studies in [`FIELD-STUDIES.md`](../FIELD-STUDIES.md) would mix two different samples. The text above the Results is `pagevet-study report`'s standard wording for a search study: here "Pages a web search returns" and "Search results" mean the AI Mode sources (38 URLs, see "Where the URLs come from" below), and the explorer link finds no pages, because the explorer reads only `*-field-*` studies.

**Where the URLs come from.** On 2026-12-03 between 12:30 and 12:32 UTC each query was asked once at
`bing.com/copilotsearch` (Bing's AI Mode) in the Claude desktop app's built-in browser, desktop, English, Bing choosing
the location. Each answer lists the sources it drew on and marks a few inline citations; both were read from the page
(listed sources plus inline citations, 38 URLs: brake rotors 10, running shoes 9, small-business CRM 10, home solar 9;
each capture marks which were cited inline, two per answer). The capture files are in [`capture/`](capture/);
`integrations/serpvet/from_serpvet.py capture/0*.json --kinds ai_overview,answer` made `search-results.json` and
[`cited-provenance.json`](cited-provenance.json). Perplexity was tried first and now asks for a sign-in, so it is not
in this sample. No paid search API was used.

**One look, and a different engine.** Only 5 of Bing's 38 sources were also cited by Google's AI Overview that morning
(running shoes 2, CRM 2, solar 1, brake rotors 0), so the two engines draw on largely different pages for the same
questions. One look per query; answers change between runs and places.

**What the scan found.** No text aimed at AI models on the 31 pages read, and no AI share link that gives an assistant
instructions (one page has share buttons for four assistants). More of Bing's sources turn AI crawlers away than
Google's: 14 of 31 refuse at least one of GPTBot, ClaudeBot and PerplexityBot and 9 refuse all three. Most answers are
HTTP 403; the four HTTP 429 answers are rate limits, which may say more about the moment than about a policy. The Drive's
rotor review served an AI crawler text under 90% similar to the browser's copy, a lead to check by hand. Unread: 4 HTTP
403 and 3 other fetch errors.
<!-- end notes -->

## Limits

- **Sample:** one day, one search engine, 38 URLs. A field sample, not a census.
- **Unread pages:** 7 pages were not read. Pages that refused PageVet were not retried through another crawler or a browser, and robots.txt was respected; hidden content on them is unmeasured.
- **Fetching:** through SerpVet's reader: the bytes it received for plain HTTP reads; pages where it returned only extracted text are marked `body: text` and their hidden HTML is unmeasured.
- **Crawler comparison:** by user agent only, from one address. Cloaking by IP address looks identical, and a crawler's real IP ranges may be treated differently from PageVet's. Rotating ads or product modules can make content differ without intent.
- **Detection:** "none found" means none of PageVet's patterns matched. Held-out catch rates are in [docs/EVASION.md](../../EVASION.md); reworded instructions are missed.
