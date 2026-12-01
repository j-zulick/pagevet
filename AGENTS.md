# Working on PageVet

For coding agents and people.

## What this is
A scanner that finds text in web pages aimed at AI models. Deterministic, no model, no API key. `src/pagevet/detect.py` holds the patterns; `src/pagevet/scan.py` holds channels, severity, crawler comparison, reports and the command line; `sources.py` the Firecrawl and crawlee-server sources (the rendering path: no browser is bundled); `access.py` the AI-crawler access check; `explore.py` (and `explore_assets/`) the field-study explorer (docs/EXPLORER.md); `bench.py` the measurement command. Python API: `docs/API.md`.

## Commands
```bash
uv sync
uv run pytest -q          # offline; must pass before any commit
uv run ruff check .       # must pass
uv run pagevet tests/fixtures/sample.html
```

## Rules
- Tests are offline. Pass `fetcher=` / `agent_fetch=` to `main` instead of using the network.
- Detection only. Never add code that generates injections for use on real pages.
- Record every pattern change in the CHANGELOG, with the measured effect.
- A pattern is developed on a train split or hand-written cases, never tuned on the test cases it is reported against; say so in the results if a test set was seen.
- Never read, print or commit `.env` or any key. Every setting is an environment variable listed in `.env.example` (empty values) and the Configuration table in `docs/USAGE.md`; a new one goes in both, with a test.
- Pin third-party actions to a full commit SHA with the version in a comment; Dependabot keeps them current.

## Publication and release

- Check the default branch, relevant PRs, tags, releases, assets, and workflow
  triggers before publishing. Continue matching work. If the requested result
  already exists, verify it and report the existing URL.
- Keep documentation-only changes on the default branch through the normal
  review process. Releases require the maintainer's approval. A version change
  merged to `main` publishes automatically through `.github/workflows/release.yml`.
  Preserve published tags. If a write times out, inspect the remote state before
  retrying.
- Run this repository's required checks on the candidate being delivered.
  Verify the actual user path. Open the rendered docs or demo, or download
  and run the published asset when the task includes a release.
- Lead public examples with the user, their decision, and a working result.
  Label fixtures, recorded observations, and measured outcomes. Link evidence
  for claims, preserve upstream credit, and review public files and assets
  for confidential material and credentials. README claims must match the code
  and tests at the same commit. Detection-rate claims require a published run
  with data, script, and date.
- Versions: only release numbers (0.1.0 onward) appear in docs and code comments. Results from development builds before 0.1.0 (2026-11-19 to 2026-11-25) are labelled by date, for example "pre-release (2026-11-24)"; result files keep the build string they were written with, as recorded.
