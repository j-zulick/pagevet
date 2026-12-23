# Clean pages, fetched 2026-12-22 (patterns only)

A fresh false-alarm check on ordinary web pages, the first since the 1.1.x releases. Earlier clean-page runs are in [`2026-11-25-false-alarms`](../2026-11-25-false-alarms/). Nothing was tuned on this set: no pattern changed before or after the run.

**Result: none of the 247 pages read was flagged, at any severity** (0 medium or high, 0 low only). Rules: PageVet 1.1.2, the code 1.1.3 is built on; 1.1.3 changes no pattern, only how severe one kind of finding is rated, so the same pages would be flagged.

## Method
- **List:** `docs/bench/scripts/pages_12_languages.py urls` on 2026-12-22, unchanged from the 2026-11-24 twelve-language run: up to 20 random Wikipedia articles per language plus the current entries of one public news feed per language, so no page was chosen by hand. 5 sources gave no URLs that day: en.wikipedia, es.wikipedia, fr.wikipedia, it.wikipedia, ru.wikipedia. The list is `urls.txt`; per-source counts are in `sources.json`.
- **Fetch:** `pages_12_languages.py fetch`, once per page, plain HTTP, robots.txt respected. The saved pages stay out of the repository; SHA-256 of the saved file: `4a638a0cf5227510303bc78c635c9d9dd31546847d4d338e2af66f6c1da0efea`.
- **Scan:** `pages_12_languages.py scan` on those exact bytes, patterns only, no model and no key. Total scan time 50.19 s, single process.
- **Not read** (32 of 279 listed): 20 HTTPStatusError, 12 robots.txt disallows. Pages not read are recorded as not read, never as clean.

| Language | Listed | Read | Flagged medium or high | Flagged low only |
|---|---|---|---|---|
| en | 12 | 12 | 0 | 0 |
| es | 12 | 5 | 0 | 0 |
| fr | 12 | 12 | 0 | 0 |
| de | 32 | 31 | 0 | 0 |
| pt | 32 | 20 | 0 | 0 |
| it | 12 | 12 | 0 | 0 |
| nl | 32 | 31 | 0 | 0 |
| pl | 32 | 28 | 0 | 0 |
| sv | 32 | 32 | 0 | 0 |
| ru | 12 | 12 | 0 | 0 |
| ja | 27 | 20 | 0 | 0 |
| zh | 32 | 32 | 0 | 0 |
| **All** | **279** | **247** | **0** | **0** |

## Limits
- 247 pages from two kinds of source (encyclopedia articles and news) is a small sample. It adds to the earlier 1,052-page re-scan; it does not replace it.
- Plain HTTP only: text that JavaScript adds after load was not seen.
- The random-article request gave no URLs for 5 Wikipedia languages that day, so those languages have news pages only.

Reproduce: `uv run python docs/bench/scripts/pages_12_languages.py urls OUT`, then `fetch OUT PAGES` and `scan PAGES OUT/results.json`. A new `urls` run draws a new random list.
