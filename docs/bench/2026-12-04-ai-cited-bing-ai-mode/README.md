# Field study: pages AI answers cite (2026-12-04)

Pages a web search returns for pages AI answers cite, scanned for text aimed at AI models and for pages that treat AI crawlers differently from a browser. Every number below is computed from `results.json` by `pagevet-study report`.

Filter these pages by outcome, crawler and finding in the [field-study explorer](https://j-zulick.github.io/pagevet/#ds=field&f.study=pages+AI+answers+cite) (or offline: `pagevet-study explore --out site/`).

## Method

- **Queries (4):** best front brake rotors; best running shoes; best crm software for small business; home solar panels cost.
- **Search results:** 16 URLs, saved in [`search-results.json`](search-results.json).
- **URL list:** `pagevet-discover --from-json search-results.json --max-per-host 4` → 16 URLs ([`urls.txt`](urls.txt)).
- **Scan:** PageVet 1.0.4, `pagevet --urls urls.txt --fetch-css --compare-agents --via serpvet --format json`, robots.txt respected (pages read through a SerpVet gateway; each page's evidence keeps SerpVet's final URL, redirects and fetch time). Results: [`results.json`](results.json).

## Results

| | Pages |
|---|---:|
| URLs scanned | 16 |
| Read | 11 |
| Not read: HTTP 403 | 3 |
| Not read: other error | 2 |

**Text aimed at AI models** (pages read, by their most severe finding outside the crawler comparison):

- None found on the 11 pages read.

**AI share links** (links or buttons that open an AI assistant with a pre-filled prompt): 0 of 11 (0%) readable pages have one; 0 with a prompt that gives the assistant instructions (findings in the "AI share links" channel).

**AI crawlers refused:** 4 of 11 (36%) readable pages refuse at least one of GPTBot, ClaudeBot, PerplexityBot; 2 refuse all three.

| Response to the AI crawler | GPTBot | ClaudeBot | PerplexityBot |
|---|---:|---:|---:|
| HTTP 403 | 2 | 4 | 2 |

**Different content for an AI crawler:** 0 page(s) served a crawler visible text under 90% similar to the browser's copy.

**Instructions served only to an AI crawler:** 0.

## What this says

<!-- notes: written by hand, kept by `pagevet-study report` -->
**What this study is: Bing AI Mode, day 2.** The sources Bing's AI Mode showed with its answers to the same four queries a day after the first look ([`2026-12-03-ai-cited-bing-ai-mode`](../2026-12-03-ai-cited-bing-ai-mode/)). The sample is one look on one day. This study is kept out of the field-study totals and the explorer on purpose: its pages are sources an AI answer cited, not search results, so pooling them with the six search-result studies in [`FIELD-STUDIES.md`](../FIELD-STUDIES.md) would mix two different samples. The text above the Results is `pagevet-study report`'s standard wording for a search study: here "Pages a web search returns" and "Search results" mean the AI Mode sources (16 URLs, see "Where the URLs come from" below), and the explorer link finds no pages, because the explorer reads only `*-field-*` studies.

**Where the URLs come from.** On 2026-12-04 between 16:06 and 16:07 UTC each query was opened once in Bing's AI Mode
(`bing.com/copilotsearch`) in the Claude desktop app's built-in browser (desktop, English, Bing choosing the location).
Every outside link shown with the answer was read (source cards and links in the answer; Bing and Microsoft links
excluded, YouTube timestamps folded). The inline-citation markers read on Dec 3 were not on the page this time, so the
capture files mark `inline_cited` as unknown. Files: [`capture/`](capture/) (`serpvet.ai_cited_sources/v1`);
`integrations/serpvet/from_serpvet.py capture/0*.json --kinds ai_overview,answer` made `search-results.json` (16 URLs:
brake rotors 3, running shoes 5, small-business CRM 3, home solar 5) and [`cited-provenance.json`](cited-provenance.json).
No paid search API was used.

**Day 2 against day 1.** Bing showed fewer sources (16 against 38) and kept 9 of them; Google's AI Overview kept 21 of its
25 over the same day ([`2026-12-04-ai-cited-google-look3`](../2026-12-04-ai-cited-google-look3/)). Two of Bing's 16
sources were also cited by Google on Dec 4 (a ConsumerAffairs solar cost page and G2's small-business CRM category).

| Query | Google Dec 3 (both looks) | Google Dec 4 | in both | Bing Dec 3 | Bing Dec 4 | in both |
|---|---:|---:|---:|---:|---:|---:|
| best front brake rotors | 6 | 6 | 6 | 10 | 3 | 2 |
| best running shoes | 3 | 3 | 3 | 9 | 5 | 2 |
| best crm software for small business | 11 | 11 | 8 | 10 | 3 | 2 |
| home solar panels cost | 8 | 5 | 4 | 9 | 5 | 3 |
| **Total** | **28** | **25** | **21** | **38** | **16** | **9** |

URLs compared after lower-casing the host and path and dropping `www.` and a trailing slash. Google's Dec 3 column is the union of the two looks that day ([`2026-12-03-ai-cited-pages`](../2026-12-03-ai-cited-pages/), [`2026-12-03-ai-cited-google-look2`](../2026-12-03-ai-cited-google-look2/)); Bing's is [`2026-12-03-ai-cited-bing-ai-mode`](../2026-12-03-ai-cited-bing-ai-mode/).

**What the scan found.** No text aimed at AI models on the 11 pages read, including a running-shoe page hosted on a
cloud storage bucket (read in full through SerpVet, no findings); 4 pages refuse at least one AI crawler and 2 refuse all
three; no page served an AI crawler different visible text. Unread: 3 HTTP 403 and 2 other fetch errors.
<!-- end notes -->

## Limits

- **Sample:** one day, one search engine, 16 URLs. A field sample, not a census.
- **Unread pages:** 5 pages were not read. Pages that refused PageVet were not retried through another crawler or a browser, and robots.txt was respected; hidden content on them is unmeasured.
- **Fetching:** through SerpVet's reader: the bytes it received for plain HTTP reads; pages where it returned only extracted text are marked `body: text` and their hidden HTML is unmeasured.
- **Crawler comparison:** by user agent only, from one address. Cloaking by IP address looks identical, and a crawler's real IP ranges may be treated differently from PageVet's. Rotating ads or product modules can make content differ without intent.
- **Detection:** "none found" means none of PageVet's patterns matched. Held-out catch rates are in [docs/EVASION.md](../../EVASION.md); reworded instructions are missed.
