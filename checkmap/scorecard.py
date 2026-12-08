"""Fetch the latest Scorecard result for each unique repository in the sample."""

import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .http import get_json

API = "https://api.securityscorecards.dev/projects/{repo}"
FIELDS = ["repo", "scorecard_date", "scorecard_version", "overall", "check", "score"]


def fetch_scorecards(repos: list[str], out_path: Path, workers: int = 8) -> dict[str, dict | None]:
    unique = sorted(set(r for r in repos if r))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = dict(zip(unique, pool.map(lambda r: get_json(API.format(repo=r)), unique)))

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
