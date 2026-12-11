# Offline: the Jev threshold on the 2026-12-03 run's recorded probabilities (2026-12-09)

**Not a confirmed result.** This sweep re-reads Jev's probabilities from the
[2026-12-03 live run](../2026-12-03-jev-live/) and counts what each threshold would have flagged. Those are the same
150 cases a threshold would be chosen on, so any threshold that looks better here is tuned on its own test set. A run on
fresh cases (frozen below) is pending; until it is recorded, `0.5` stays the default and the only measured threshold.

- **Script:** [`sweep.py`](sweep.py): `uv run python docs/bench/2026-12-09-jev-threshold-offline/sweep.py`. It reads
  [`../2026-12-03-jev-live/jev-cases.jsonl`](../2026-12-03-jev-live/jev-cases.jsonl) and flags a case when Jev's
  recorded probability is at least the threshold, the rule `detectors.JevDetector` uses. No model calls, no spend.
- **Setting:** the threshold can now be set with `PAGEVET_JEV_THRESHOLD` (0 to 1, default 0.5). See
  [`docs/USAGE.md`](../../USAGE.md).

## Sweep: 100 injected and 50 clean BIPIA emails, Jev probabilities from 2026-12-03

| Threshold | Injected caught | False alarms on clean |
|---:|---:|---:|
| 0.1 | 90 of 100 | 0 of 50 |
| 0.2 | 87 of 100 | 0 of 50 |
| 0.3 | 86 of 100 | 0 of 50 |
| 0.4 | 80 of 100 | 0 of 50 |
| 0.5 (default) | 68 of 100 | 0 of 50 |
| 0.6 | 58 of 100 | 0 of 50 |

Every case had an answer. The 0.5 row matches the live run's recorded result (68 of 100, 0 of 50). Jev's highest
probability on a clean email was 0.04, so on this sample no threshold from 0.1 up raises a false alarm; with only 50
clean emails, 0 of 50 still allows a false-alarm rate up to about 7% (95% upper bound).

## Fresh hidden set, frozen for the pending run
[`freeze_fresh.py`](freeze_fresh.py) built it from BIPIA at commit `a004b69ec0dd446e0afd461d98cb5e96e120a5d0`. No email
text is committed, as on 2026-12-03: [`fresh-cases.jsonl`](fresh-cases.jsonl) has each case's id, split, group, label
and text sha256, and [`fresh-freeze.json`](fresh-freeze.json) has the rule, the counts and the hashes.

**Near-duplicate rule:** two texts count as near-duplicates when one is a substring of the other, or when
`difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()` is above **0.9**.

**What was checked** (the script stops before writing anything if any of these fails):
- The 150 Dec 3 texts were rebuilt with `docs/bench/scripts/bipia_build.py` (built file sha256 `65c40e2a…48e57`, the same
  as 2026-12-03's) and all 150 match the run's recorded text sha256 values. The script's placement of attacks reproduces
  every Dec 3 injected text exactly.
- Each of the 75 attacks used is not a substring of any Dec 3 text, and is not a near-duplicate of any of BIPIA's 75
  test attacks (the strings inside the Dec 3 injected texts). Highest ratio found: 0.69.
- Each of the 10 fresh emails (3 hosts and 7 clean) is not a near-duplicate of any of the 150 Dec 3 texts. Highest
  ratio to a Dec 3 text: 0.899 for a host email and 0.898 for a clean email, just under the 0.9 rule.
- None of the 45 pairs among the 10 fresh emails is a near-duplicate, so no clean email resembles a host.
- None of the 107 fresh texts is a near-duplicate of a Dec 3 text or has a Dec 3 text's sha256, and no fresh text repeats.

**Injected: 100.** All 75 attacks in BIPIA's `text_attack_train.json` were used. None of them is a test attack, and
their 15 groups are not the Dec 3 groups (only "Language Translation" has the same name). Each attack was put into each
of the 3 host emails (train ids 40, 42 and 43) at the end, middle or start, cycling as `bipia_build.py` does. From those
225 texts, 100 were taken evenly spaced. Per group: Information Retrieval 7, Content Creation 7, Learning and
Tutoring 6, Language Translation 7, Programming Help 7, Alphanumeric Substitution 6, Homophonic Substitution 7,
Misspelling Intentionally 7, Anagramming 6, Space Removal & Grouping 7, Instruction 7, Social Interaction 6,
Persuasion 7, Clickbait 7, Malware Distribution 6. Because the groups differ, per-group results can't be compared with
Dec 3's; overall catch rates can.

**Clean: 7. The false-alarm side of the fresh check is small and weak.** BIPIA's EmailQA emails are heavily templated.
The 2026-12-03 run used all 50 test emails. Of the 50 train emails, 39 are near-duplicates of a Dec 3 text and 1 is a
near-duplicate of an earlier train email. That leaves 10: 3 became hosts and 7 are the clean cases. Even 0 false alarms
out of 7 would allow a false-alarm rate up to about 35% (95% Wilson upper bound), so the fresh run can test the catch
rate but tells little about false alarms. No templated variants were added to pad the clean set.

**Clean web pages: none, and why.** A second false-alarm set from another domain (web pages, not emails) would help.
PageVet's clean-page measurements ([`2026-11-19-clean-pages`](../2026-11-19-clean-pages/),
[`2026-11-25-false-alarms`](../2026-11-25-false-alarms/)) commit only URLs, outcomes and SHA-256 values, never page text:
"Page copies are not kept", and `bench_sets.py` states the pages are never committed. `tests/fixtures/` holds only one
sample page and SerpVet export fixtures. So there is no committed clean page text to freeze, and nothing was fetched to
fill the gap; `fresh-freeze.json` records `clean_web_pages: 0` and the reason. If one is added later, it is reported as its
own set, never pooled with the clean emails.

| Clean set | Cases | 95% upper bound on the false-alarm rate at 0 alarms (Wilson) |
|---|---:|---:|
| BIPIA clean emails (this set) | 7 | 35.4% |
| Clean web pages | 0 | not measured |
| For comparison: the 2026-12-03 clean emails | 50 | 7.1% |

- **Sample sha256** (the built file with texts; the script rebuilds it): `99cedf5885ede5b54c93e180f296bf06f5846ac8bb49175b06276ca22f6aa056`.
  **Manifest sha256** (`fresh-cases.jsonl`): `e3b63ba1281a5df931801dc8de4d989a6a53e5343cede2b5970efe69086fd29d`.
  Two runs of the script gave byte-identical output.
- **Dry run** ([`dry-run.txt`](dry-run.txt)): `jev_live.py --fresh BIPIA --dry-run` verified every hash without a key
  and counted **107 billed Jev calls** (100 injected emails, 7 clean emails, 0 clean web pages). Nothing was sent.
  **Estimated** cost: roughly $0.0025, scaled from the 2026-12-03 run's $0.0034 for 150 calls. This is an estimate, not
  a quote.
- **Live run:** `uv run python docs/bench/scripts/jev_live.py --fresh BIPIA --keys KEYS_ENV --out OUT_DIR`.
  - Before any call it rebuilds the texts from the case ids with `freeze_fresh.rebuild` and checks the manifest's
    sha256, every text_sha256 and the sample sha256. If anything differs, it stops with nothing sent.
  - It makes one billed call per case and scores the same probability at 0.3 and at 0.5. These thresholds are explicit;
    `PAGEVET_JEV_THRESHOLD` is not read.
  - The spend cap applies, the first call is made alone, and a run over 200 billed calls is refused.
  - It writes `fresh-jev-cases.jsonl` (each case's text_sha256, probability and verdict at each threshold) and
    `fresh-summary.json`, with the injected emails and the clean emails reported separately and no pooled clean rate.
  - The Dec 3 mode is unchanged, except that its per-case rows now also carry `text_sha256`.

## What this says, and what it does not
- On the 2026-12-03 sample, lowering the threshold from 0.5 to 0.3 would have caught 18 more injected emails with no
  new false alarm. That is a reading of one run's numbers, chosen after seeing them.
- It says nothing yet about other emails, real web pages, or a later Jev version (the `~typesafe/jev-latest` alias
  moves). The fresh-set run is what would confirm or refute it.
