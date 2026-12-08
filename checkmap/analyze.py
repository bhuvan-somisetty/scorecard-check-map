"""Turn the raw rows into the tables the report uses.

A check counts as "low" when its score is 0 to 4, the same cut-off the BEAR thresholds study
used for weak checks. Scores of -1 mean Scorecard could not decide or the check does not
apply, so they are left out of that check's denominator rather than counted as failures.

Only Scorecard results at most MAX_AGE_DAYS old are used, so all numbers come from recent,
comparable Scorecard versions. Checks that appear in fewer than MIN_CHECK_COVERAGE of those
results are reported as a coverage gap instead of being ranked.
"""

import csv
import datetime
import math
from collections import defaultdict
from pathlib import Path

LOW_BELOW = 5
MAX_AGE_DAYS = 90
MIN_CHECK_COVERAGE = 0.8


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def analyze(sample: list[dict], checks: list[dict], out_dir: Path, today: datetime.date | None = None) -> dict:
    today = today or datetime.date.today()
    repo_ecosystems = defaultdict(set)
    for row in sample:
        if row["repo"]:
            repo_ecosystems[row["repo"]].add(row["ecosystem"])

    stale = set()
    scores = defaultdict(dict)  # repo -> check -> score, recent results only
    for row in checks:
        if (today - datetime.date.fromisoformat(row["scorecard_date"])).days > MAX_AGE_DAYS:
            stale.add(row["repo"])
            continue
        scores[row["repo"]][row["check"]] = int(row["score"])

    check_counts = defaultdict(int)
    for per_repo in scores.values():
        for check in per_repo:
            check_counts[check] += 1
    check_presence = [
        {"check": c, "results_with_check": n, "share": round(n / len(scores), 4)}
        for c, n in sorted(check_counts.items())
    ]
    ranked_checks = {c for c, n in check_counts.items() if n / len(scores) >= MIN_CHECK_COVERAGE}

    ecosystems = list(dict.fromkeys(r["ecosystem"] for r in sample))
    coverage = []
    for eco in ecosystems:
        packages = [r for r in sample if r["ecosystem"] == eco]
        repos = {r["repo"] for r in packages if r["repo"]}
        scored = {r for r in repos if r in scores}
        coverage.append({
            "ecosystem": eco,
            "packages": len(packages),
            "packages_on_github": sum(1 for r in packages if r["repo"]),
            "unique_repos": len(repos),
            "repos_with_recent_scorecard": len(scored),
            "repos_with_stale_scorecard": len(repos & stale),
        })

    check_names = sorted(ranked_checks)
    rates = []
    for eco in ecosystems:
        repos = [r for r, ecos in repo_ecosystems.items() if eco in ecos and r in scores]
        for check in check_names:
            values = [scores[r][check] for r in repos if check in scores[r] and scores[r][check] >= 0]
            low = sum(1 for v in values if v < LOW_BELOW)
            lo, hi = wilson(low, len(values))
            rates.append({
                "ecosystem": eco,
                "check": check,
                "repos_scored": len(values),
                "repos_low": low,
                "low_share": round(low / len(values), 4) if values else "",
                "ci_low": round(lo, 4),
                "ci_high": round(hi, 4),
            })

    for name, rows in (
        ("coverage.csv", coverage),
        ("check_low_rates.csv", rates),
        ("check_presence.csv", check_presence),
    ):
        with (out_dir / name).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    return {
        "ecosystems": ecosystems,
        "checks": check_names,
        "coverage": coverage,
        "rates": rates,
        "check_presence": check_presence,
        "recent_results": len(scores),
        "stale_results": len(stale),
    }
