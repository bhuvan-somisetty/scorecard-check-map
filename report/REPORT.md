# Which Scorecard checks are low most often, and where is help cheap?

Data collected 2026-12-08: the 300 most depended-on packages in each of npm, PyPI, crates.io, Go (1200 packages), mapped to GitHub repos and checked against the public OpenSSF Scorecard API. A check counts as low at 0-4 of 10.

## Findings

- **Fuzzing** differs by ecosystem: low in 97% of npm repos vs 57% of PyPI (95% intervals don't overlap).
- **Maintained** differs by ecosystem: low in 59% of npm repos vs 24% of PyPI (95% intervals don't overlap).
- **Security-Policy** differs by ecosystem: low in 72% of crates.io repos vs 40% of PyPI (95% intervals don't overlap).
- **Code-Review** differs by ecosystem: low in 64% of npm repos vs 40% of Go (95% intervals don't overlap).
- Cheapest help: **Token-Permissions** (62%), **Security-Policy** (56%), **Code-Review** (49%) are often low, and Scorecard rates their fixes as Low effort.
- Most often low overall: **CII-Best-Practices** (97% of 834), **Branch-Protection** (86% of 481), **SAST** (85% of 809).
- **Coverage gap:** CI-Tests, Contributors, Dependency-Update-Tool, Vulnerabilities appear in only 36 of 834 recent public API results, so a pipeline built on the API can't rely on them; vulnerability data has to come from OSV directly.

![Heatmap of low Scorecard checks by ecosystem](check-heatmap.png)

![Low-effort checks that are often low](cheap-fixes.png)

## Coverage

| Ecosystem | Packages | On GitHub | Unique repos | Recent Scorecard | Stale (>90 days) |
| --- | --- | --- | --- | --- | --- |
| npm | 300 | 296 | 229 | 183 | 6 |
| PyPI | 300 | 285 | 279 | 217 | 5 |
| crates.io | 300 | 295 | 252 | 178 | 3 |
| Go | 300 | 300 | 272 | 256 | 10 |

834 repo results are used (a repo that serves several ecosystems counts in each).

## How this reports fairly

- Results are grouped by check and ecosystem. The report never names a project or maintainer; the dataset keeps repo names only so the numbers can be checked.
- Each check's risk comes from Scorecard's `checks.yaml`, and fix effort from the `remediation.effort` of the probes behind it, so the "cheap help" view uses Scorecard's own ratings, not a judgement made here.
- A low score is not proof of risk: for example, Maintained is low for small finished libraries that rarely need commits.

## Limits

- Only packages whose repository is on GitHub can be scored; golang.org/x modules are mapped to their GitHub mirrors.
- Scorecard API results older than 90 days are left out; checks that return -1 (not applicable) are left out of that check.
- Top packages by dependents are a convenience sample, not a random one.
