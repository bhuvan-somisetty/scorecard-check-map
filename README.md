# Scorecard check map

Which OpenSSF Scorecard checks are low most often across npm, PyPI, crates.io and Go, and where
is help cheap? A small, rerunnable study for the OpenSSF BEAR work on inherited supply chain risk.

**Live page: https://bhuvan-somisetty.github.io/scorecard-check-map/** · Report: [`report/REPORT.md`](report/REPORT.md)

[![The live page: headline numbers and finding cards](report/page-preview.png)](https://bhuvan-somisetty.github.io/scorecard-check-map/)

## Key findings (data from 2026-12-08, rerun 2026-12-11)

- **Ecosystems differ.** Fuzzing is low in 96% of npm repos vs 59% of PyPI; Maintained in 59% of npm vs 24% of
  PyPI; Security-Policy in 74% of crates.io vs 41% of PyPI; Code-Review in 64% of npm vs 39% of Go
  (95% intervals don't overlap).
- **Help is cheap in places.** Token-Permissions (63%), Security-Policy (56%) and Code-Review (50%) are often low,
  and Scorecard rates their fixes as Low effort.
- **The public API has a gap.** Vulnerabilities, Dependency-Update-Tool, CI-Tests and Contributors appear in only
  36 of 921 recent results, so a BEAR pipeline should take vulnerability data from OSV directly.

**Corrections.** *2026-12-10:* repository names were lowercased before the Scorecard lookup, and the API matches
names case-sensitively, so repos such as `microsoft/TypeScript` and `BurntSushi/*` looked unscored.
*2026-12-11:* retrying only on a miss was not enough, because a lowercase name can also return an old result
(`microsoft/tslib` returns one from 2022, `Microsoft/tslib` one from November 2026). Lookups now ask with the
name deps.dev reports first. Results older than 90 days were already left out; with the fix only 6 repos are
stale instead of 24, and 921 recent results are used instead of 903. Every share moved by 1 point or less and no
finding changed. The same casing problem was found in the community pilot in
[ossf/wg-bear#40](https://github.com/ossf/wg-bear/pull/40).

Rerunning `python run.py` regenerates every number, chart and the page from fresh data.

## The live page

- Headline numbers and one card per finding.
- An interactive heatmap of checks by ecosystem: hover or focus a cell for counts and the 95% interval.
- A "where help is cheap" ranking with Scorecard's own risk level on each check.
- Method, fair-reporting rules, limits, and links to download every CSV.
- Built from the data by `checkmap/report.py` into `docs/`, served by GitHub Pages.

![Heatmap of low Scorecard checks by ecosystem](report/check-heatmap.png)

## What it answers

The BEAR mentorship project asks three questions. This covers the first one and the
"fair reporting" design question:

- **Common security gaps:** which Scorecard checks fail most often, and does this differ between ecosystems?
- **Fair reporting:** how to show where help is needed without shaming maintainers. Results are grouped
  by check and ecosystem, and each check carries Scorecard's own risk and fix-effort ratings, so the
  "cheap help" view points at fixes, not at people.

It complements an earlier check on the "Thresholds" question:
[scorecard-thresholds-check](https://github.com/bhuvan-somisetty/scorecard-thresholds-check).

## Method

1. **Sample:** the 300 most depended-on packages in each ecosystem (ecosyste.ms `dependent_packages_count`),
   ranked the same way everywhere because the Go proxy has no download counts. Repository URLs are mapped
   to GitHub; `golang.org/x/*` modules map to their `github.com/golang/*` mirrors.
2. **Scorecard:** the latest result per unique repo from the public API (`api.securityscorecards.dev`).
   Results older than 90 days are left out, so all numbers come from recent Scorecard v5 runs.
3. **Low:** a check is low at 0-4 of 10. A score of -1 (not applicable or inconclusive) is left out of that
   check's count. Shares come with 95% Wilson intervals; an ecosystem difference is only called out when
   the intervals don't overlap.
4. **Risk and fix effort:** risk from Scorecard's
   [`checks.yaml`](https://github.com/ossf/scorecard/blob/main/docs/checks/internal/checks.yaml); fix effort
   from the `remediation.effort` of the probes behind each check
   ([`probes/entries.go`](https://github.com/ossf/scorecard/blob/main/probes/entries.go)), using the most
   common effort and taking the higher one on a tie.

## Data

| File | What it holds |
| --- | --- |
| `data/sample.csv` | Packages, their rank, dependents and GitHub repo |
| `data/scorecard_checks.csv` | One row per repo and check: score, Scorecard date and version |
| `data/check_meta.csv` | Risk and fix effort per check |
| `data/check_low_rates.csv` | Low share per check and ecosystem, with intervals |
| `data/check_presence.csv` | How many recent results include each check |
| `data/coverage.csv` | Packages, repos and Scorecard coverage per ecosystem |

## Run it

```
pip install -r requirements.txt
python run.py                      # about 1,000 API calls on the first run, cached after that
python -m unittest discover -s tests -t .
```

## Limits

- Only GitHub-hosted repos can be scored, and some popular repos have no Scorecard result.
- Top packages by dependents are a convenience sample, not a random one.
- A low score is not proof of risk. Maintained, for example, is low for small finished libraries.
- The public API currently includes Vulnerabilities, Dependency-Update-Tool, CI-Tests and Contributors
  for only a few repos, so those checks are reported as a coverage gap, not ranked.

## License

Apache-2.0
