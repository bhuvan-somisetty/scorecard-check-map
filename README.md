# Scorecard check map

Which OpenSSF Scorecard checks are low most often across npm, PyPI, crates.io and Go, and where
is help cheap? A small, rerunnable study for the OpenSSF BEAR work on inherited supply chain risk.

Live page: https://bhuvan-somisetty.github.io/scorecard-check-map/ · Report: [`report/REPORT.md`](report/REPORT.md)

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
