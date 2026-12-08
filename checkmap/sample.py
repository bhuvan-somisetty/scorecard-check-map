"""Build the sample: the most depended-on packages in four ecosystems, mapped to GitHub repos.

All four registries are ranked the same way, by how many other packages depend on them
(ecosyste.ms `dependent_packages_count`), because the Go proxy has no download counts and
dependents fit an inherited-risk study better than downloads anyway.
"""

import csv
import re
from pathlib import Path

from .http import get_json

REGISTRIES = {
    "npm": "npmjs.org",
    "PyPI": "pypi.org",
    "crates.io": "crates.io",
    "Go": "proxy.golang.org",
}
API = "https://packages.ecosyste.ms/api/v1/registries/{registry}/packages?sort=dependent_packages_count&order=desc&per_page=100&page={page}"
GITHUB_REPO = re.compile(r"^https?://(?:www\.)?github\.com/([^/\s]+)/([^/\s#?]+)", re.IGNORECASE)
# golang.org/x/* packages point at cs.opensource.google; their GitHub mirrors are what Scorecard scans.
GO_X_REPO = re.compile(r"^https?://(?:cs\.opensource\.google/go/x|go\.googlesource\.com)/([a-z0-9-]+)")


def github_repo(url: str | None) -> str | None:
    """Return "github.com/owner/name" for a repository URL, or None if it is not on GitHub."""
    if not url:
        return None
    match = GITHUB_REPO.match(url.strip())
    if match:
        owner, name = match.group(1), match.group(2)
        name = name.removesuffix(".git")
        return f"github.com/{owner}/{name}".lower()
    match = GO_X_REPO.match(url.strip())
    if match:
        return f"github.com/golang/{match.group(1)}"
    return None


def build_sample(per_ecosystem: int, out_path: Path) -> list[dict]:
    rows = []
    pages = -(-per_ecosystem // 100)
    for ecosystem, registry in REGISTRIES.items():
        packages = []
        for page in range(1, pages + 1):
            packages += get_json(API.format(registry=registry, page=page)) or []
        for rank, package in enumerate(packages[:per_ecosystem], start=1):
            rows.append({
                "ecosystem": ecosystem,
                "rank": rank,
                "package": package["name"],
                "dependent_packages": package.get("dependent_packages_count") or 0,
                "repository_url": package.get("repository_url") or "",
                "repo": github_repo(package.get("repository_url")) or "",
            })

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
