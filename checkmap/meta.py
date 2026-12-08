"""Risk and fix effort for each Scorecard check, read from Scorecard's own sources.

- Risk comes from docs/checks/internal/checks.yaml (the `risk:` field of each check).
- Fix effort comes from the probes behind each check: probes/entries.go lists them, and
  each probe's def.yml has `remediation.effort`. A check's effort is the most common effort
  among its probes; a tie goes to the higher effort, so no check looks cheaper than it is.
"""

from collections import Counter

import csv
import re
from pathlib import Path

from .http import get_text

RAW = "https://raw.githubusercontent.com/ossf/scorecard/main/"
EFFORT_ORDER = {"Low": 0, "Medium": 1, "High": 2}

# entries.go names its probe groups after the checks, but not always with the same spelling.
GROUP_TO_CHECK = {
    "SecurityPolicy": "Security-Policy",
    "DependencyToolUpdates": "Dependency-Update-Tool",
    "Fuzzing": "Fuzzing",
    "Packaging": "Packaging",
    "License": "License",
    "Contributors": "Contributors",
    "Vulnerabilities": "Vulnerabilities",
    "CodeReview": "Code-Review",
    "SAST": "SAST",
    "DangerousWorkflows": "Dangerous-Workflow",
    "Maintained": "Maintained",
    "CIIBestPractices": "CII-Best-Practices",
    "BinaryArtifacts": "Binary-Artifacts",
    "Webhook": "Webhooks",
    "CITests": "CI-Tests",
    "SBOM": "SBOM",
    "SignedReleases": "Signed-Releases",
    "BranchProtection": "Branch-Protection",
    "PinnedDependencies": "Pinned-Dependencies",
    "TokenPermissions": "Token-Permissions",
}


def check_risks() -> dict[str, str]:
    text = get_text(RAW + "docs/checks/internal/checks.yaml") or ""
    risks, current = {}, None
    for line in text.splitlines():
        name = re.match(r"^  ([A-Z][A-Za-z-]+):\s*$", line)
        if name:
            current = name.group(1)
            continue
        risk = re.match(r"^    risk:\s*(\w+)", line)
        if risk and current:
            risks[current] = risk.group(1)
    return risks


def check_efforts() -> dict[str, str]:
    entries = get_text(RAW + "probes/entries.go") or ""
    efforts = {}
    for group, body in re.findall(r"(\w+) = \[\]ProbeImpl\{(.*?)\}", entries, flags=re.S):
        check = GROUP_TO_CHECK.get(group)
        if not check:
            continue
        probe_efforts = []
        for probe in re.findall(r"(\w+)\.Run", body):
            definition = get_text(RAW + f"probes/{probe}/def.yml") or ""
            effort = re.search(r"^\s+effort:\s*(\w+)", definition, flags=re.M)
            if effort:
                probe_efforts.append(effort.group(1))
        if probe_efforts:
            efforts[check] = pick_effort(probe_efforts)
    return efforts


def pick_effort(probe_efforts: list[str]) -> str:
    """The most common effort; a tie goes to the higher effort."""
    counts = Counter(probe_efforts)
    return max(counts, key=lambda e: (counts[e], EFFORT_ORDER.get(e, -1)))


def write_check_meta(out_path: Path) -> dict[str, dict]:
    risks, efforts = check_risks(), check_efforts()
    meta = {c: {"check": c, "risk": risks.get(c, ""), "fix_effort": efforts.get(c, "")} for c in sorted(risks)}
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["check", "risk", "fix_effort"])
        writer.writeheader()
        writer.writerows(meta.values())
    return meta
