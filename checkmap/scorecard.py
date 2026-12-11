"""Fetch the latest Scorecard result for each unique repository in the sample."""

import csv
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .http import get_json

API = "https://api.securityscorecards.dev/projects/{repo}"
DEPSDEV_PROJECT = "https://api.deps.dev/v3/projects/{key}"
FIELDS = ["repo", "scorecard_date", "scorecard_version", "overall", "check", "score"]


def fetch_one(repo: str) -> dict | None:
    """Return the Scorecard result for repo.

    Repo keys are lowercase, but the Scorecard API matches names case-sensitively:
    github.com/burntsushi/bstr finds nothing, and github.com/microsoft/tslib returns a result
    from 2022 while github.com/Microsoft/tslib returns this month's. So ask with the name
    deps.dev reports for Scorecard first, and fall back to the lowercase key. Only the name is
    taken from deps.dev, never its embedded (possibly older) score. Results older than
    analyze.MAX_AGE_DAYS are left out later, in the analysis.
    """
    project = get_json(DEPSDEV_PROJECT.format(key=urllib.parse.quote(repo, safe="")))
    name = ((project or {}).get("scorecard") or {}).get("repository", {}).get("name")
    if name and name != repo and name.lower() == repo.lower():
        result = get_json(API.format(repo=name))
        if result:
            return result
    return get_json(API.format(repo=repo))


def fetch_scorecards(repos: list[str], out_path: Path, workers: int = 8) -> dict[str, dict | None]:
    unique = sorted(set(r for r in repos if r))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = dict(zip(unique, pool.map(fetch_one, unique)))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for repo, result in results.items():
            if not result:
                continue
            for check in result.get("checks", []):
                writer.writerow({
                    "repo": repo,
                    "scorecard_date": (result.get("date") or "")[:10],
                    "scorecard_version": (result.get("scorecard") or {}).get("version", ""),
                    "overall": result.get("score"),
                    "check": check["name"],
                    "score": check["score"],
                })
    return results
