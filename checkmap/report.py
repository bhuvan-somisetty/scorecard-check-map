"""Charts, a short report and a static web page, all built from the CSVs in data/.

Numbers in the text are computed here from the data, so a rerun updates everything.
The report names checks and ecosystems, never individual projects or maintainers.
"""

import csv
import datetime
import json
import os
import shutil
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
# Fixed IDs and no date in the SVGs, so a rerun on the same data changes nothing.
matplotlib.rcParams["svg.hashsalt"] = "scorecard-check-map"
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from . import analyze  # noqa: E402

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e1"
BLUE = "#2a78d6"
RAMP = LinearSegmentedColormap.from_list(
    "blue", ["#f3f8fe", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
)
SMALL_N = 30
RISK_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pooled_rates(sample: list[dict], checks: list[dict], ranked: list[str], today: datetime.date) -> list[dict]:
    """Low share per check across all unique repos in the sample (recent results only)."""
    repos = {r["repo"] for r in sample if r["repo"]}
    scores = defaultdict(dict)
    for row in checks:
        if row["repo"] in repos and (today - datetime.date.fromisoformat(row["scorecard_date"])).days <= analyze.MAX_AGE_DAYS:
            scores[row["repo"]][row["check"]] = int(row["score"])
    out = []
    for check in ranked:
        values = [s[check] for s in scores.values() if check in s and s[check] >= 0]
        low = sum(1 for v in values if v < analyze.LOW_BELOW)
        lo, hi = analyze.wilson(low, len(values))
        out.append({"check": check, "n": len(values), "low": low,
                    "share": low / len(values) if values else 0, "ci_low": lo, "ci_high": hi})
    return out


def heatmap(rates: list[dict], ecosystems: list[str], order: list[str], out: Path) -> None:
    cell = {(r["ecosystem"], r["check"]): r for r in rates}
    fig, ax = plt.subplots(figsize=(8.2, 0.42 * len(order) + 1.9), dpi=160)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for y, check in enumerate(order):
        for x, eco in enumerate(ecosystems):
            r = cell.get((eco, check))
            if not r or r["low_share"] == "":
                continue
            share, n = float(r["low_share"]), int(r["repos_scored"])
            ax.add_patch(plt.Rectangle((x + 0.03, y + 0.06), 0.94, 0.88, color=RAMP(share), lw=0))
            label = f"{share * 100:.0f}%" + ("*" if n < SMALL_N else "")
            ax.text(x + 0.5, y + 0.5, label, ha="center", va="center", fontsize=9,
                    color="white" if share > 0.55 else INK)
    ax.set_xlim(0, len(ecosystems))
    ax.set_ylim(len(order), 0)
    ax.set_xticks([i + 0.5 for i in range(len(ecosystems))], ecosystems, fontsize=10, color=INK)
    ax.xaxis.tick_top()
    ax.set_yticks([i + 0.5 for i in range(len(order))], order, fontsize=9.5, color=INK)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.text(0.01, 0.985, "Which Scorecard checks are low most often, by ecosystem",
             fontsize=13, fontweight="bold", color=INK, va="top")
    fig.text(0.01, 0.945, "Share of scored repos with the check at 0-4 (of 10). * fewer than 30 repos scored.",
             fontsize=8.5, color=INK2, va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    for ext in ("svg", "png"):
        fig.savefig(out.with_suffix("." + ext), facecolor=SURFACE, metadata={"Date": None} if ext == "svg" else None)
    plt.close(fig)


def cheap_fixes(pooled: list[dict], meta: dict[str, dict], out: Path) -> list[dict]:
    rows = [p for p in pooled if meta.get(p["check"], {}).get("fix_effort") == "Low"
            and meta[p["check"]]["risk"] in ("Critical", "High", "Medium") and p["share"] >= 0.2]
    rows.sort(key=lambda p: p["share"])
    fig, ax = plt.subplots(figsize=(8.2, max(3.4, 0.6 * len(rows) + 2.0)), dpi=160)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for y, p in enumerate(rows):
        ax.plot([p["ci_low"] * 100, p["ci_high"] * 100], [y, y], color=BLUE, lw=2, solid_capstyle="round")
        ax.plot(p["share"] * 100, y, "o", color=BLUE, ms=8, mec=SURFACE, mew=2)
        ax.text(p["ci_high"] * 100 + 2, y, f"{p['share'] * 100:.0f}%  (risk {meta[p['check']]['risk']})",
                va="center", fontsize=9, color=INK)
    ax.set_yticks(range(len(rows)), [p["check"] for p in rows], fontsize=10, color=INK)
    ax.set_xlim(0, 115)
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"], fontsize=9, color=INK2)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.text(0.01, 0.985, "Where help is cheap: low-effort fixes that are often missing",
             fontsize=13, fontweight="bold", color=INK, va="top")
    fig.text(0.01, 0.9, "Checks whose fixes Scorecard rates as Low effort. Dot = share of repos at 0-4, line = 95% interval.",
             fontsize=8.5, color=INK2, va="top")
    ax.set_ylim(-0.6, len(rows) - 0.4)
    fig.tight_layout(rect=(0, 0, 1, 0.82))
    for ext in ("svg", "png"):
        fig.savefig(out.with_suffix("." + ext), facecolor=SURFACE, metadata={"Date": None} if ext == "svg" else None)
    plt.close(fig)
    return rows[::-1]


def biggest_gaps(rates: list[dict], ecosystems: list[str], order: list[str]) -> list[dict]:
    """Per check, the highest and lowest ecosystem, kept only when their 95% intervals don't overlap."""
    cell = {(r["ecosystem"], r["check"]): r for r in rates}
    gaps = []
    for check in order:
        rows = [cell[(e, check)] for e in ecosystems
                if (e, check) in cell and cell[(e, check)]["low_share"] != "" and int(cell[(e, check)]["repos_scored"]) >= SMALL_N]
        if len(rows) < 2:
            continue
        hi = max(rows, key=lambda r: float(r["low_share"]))
        lo = min(rows, key=lambda r: float(r["low_share"]))
        if float(lo["ci_high"]) < float(hi["ci_low"]):
            gaps.append({"check": check, "high": hi, "low": lo,
                         "gap": float(hi["low_share"]) - float(lo["low_share"])})
    return sorted(gaps, key=lambda g: -g["gap"])


def build(data: Path, root: Path, today: datetime.date | None = None) -> None:
    today = today or datetime.date.today()
    sample, checks = _read(data / "sample.csv"), _read(data / "scorecard_checks.csv")
    rates, coverage = _read(data / "check_low_rates.csv"), _read(data / "coverage.csv")
    presence = _read(data / "check_presence.csv")
    meta = {m["check"]: m for m in _read(data / "check_meta.csv")}
    ecosystems = [c["ecosystem"] for c in coverage]
    ranked = sorted({r["check"] for r in rates})

    pooled = pooled_rates(sample, checks, ranked, today)
    order = [p["check"] for p in sorted(pooled, key=lambda p: -p["share"])]

    figures = root / "report"
    figures.mkdir(exist_ok=True)
    heatmap(rates, ecosystems, order, figures / "check-heatmap")
    cheap = cheap_fixes(pooled, meta, figures / "cheap-fixes")
    gaps = biggest_gaps(rates, ecosystems, order)
    sparse = [p for p in presence if float(p["share"]) < analyze.MIN_CHECK_COVERAGE]
    recent_total = sum(int(c["repos_with_recent_scorecard"]) for c in coverage)

    lines = [
        "# Which Scorecard checks are low most often, and where is help cheap?",
        "",
        f"Data collected {today.isoformat()}: the {coverage[0]['packages']} most depended-on packages in each of "
        f"{', '.join(ecosystems)} ({sum(int(c['packages']) for c in coverage)} packages), mapped to GitHub repos and "
        "checked against the public OpenSSF Scorecard API. A check counts as low at 0-4 of 10.",
        "",
        "## Findings",
        "",
    ]
    for g in gaps[:4]:
        lines.append(
            f"- **{g['check']}** differs by ecosystem: low in {float(g['high']['low_share']) * 100:.0f}% of "
            f"{g['high']['ecosystem']} repos vs {float(g['low']['low_share']) * 100:.0f}% of {g['low']['ecosystem']} "
            "(95% intervals don't overlap)."
        )
    if cheap:
        listed = ", ".join(f"**{c['check']}** ({c['share'] * 100:.0f}%)" for c in cheap[:3])
        lines.append(
            f"- Cheapest help: {listed} are often low, and Scorecard rates their fixes as Low effort."
        )
    common = sorted(pooled, key=lambda p: -p["share"])[:3]
    lines.append(
        "- Most often low overall: "
        + ", ".join(f"**{p['check']}** ({p['share'] * 100:.0f}% of {p['n']})" for p in common) + "."
    )
    if sparse:
        names = ", ".join(p["check"] for p in sparse)
        counts = sorted({int(p["results_with_check"]) for p in sparse})
        count_text = str(counts[0]) if len(counts) == 1 else f"{counts[0]}-{counts[-1]}"
        lines.append(
            f"- **Coverage gap:** {names} appear in only {count_text} of "
            f"{len(_recent_repos(checks, today))} recent public API results, so a pipeline built on the API "
            "can't rely on them; vulnerability data has to come from OSV directly."
        )
    lines += [
        "",
        "![Heatmap of low Scorecard checks by ecosystem](check-heatmap.png)",
        "",
        "![Low-effort checks that are often low](cheap-fixes.png)",
        "",
        "## Coverage",
        "",
        "| Ecosystem | Packages | On GitHub | Unique repos | Recent Scorecard | Stale (>90 days) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in coverage:
        lines.append(f"| {c['ecosystem']} | {c['packages']} | {c['packages_on_github']} | {c['unique_repos']} | "
                     f"{c['repos_with_recent_scorecard']} | {c['repos_with_stale_scorecard']} |")
    lines += [
        "",
        f"{recent_total} repo results are used (a repo that serves several ecosystems counts in each).",
        "",
        "## How this reports fairly",
        "",
        "- Results are grouped by check and ecosystem. The report never names a project or maintainer; "
        "the dataset keeps repo names only so the numbers can be checked.",
        "- Each check's risk comes from Scorecard's `checks.yaml`, and fix effort from the `remediation.effort` "
        "of the probes behind it, so the \"cheap help\" view uses Scorecard's own ratings, not a judgement made here.",
        "- A low score is not proof of risk: for example, Maintained is low for small finished libraries that "
        "rarely need commits.",
        "",
        "## Limits",
        "",
        "- Only packages whose repository is on GitHub can be scored; golang.org/x modules are mapped to their GitHub mirrors.",
        "- Scorecard API results older than 90 days are left out; checks that return -1 (not applicable) are left out of that check.",
        "- Top packages by dependents are a convenience sample, not a random one.",
    ]
    (figures / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    site = root / "docs"
    site.mkdir(exist_ok=True)
    for stale in ("check-heatmap.svg", "cheap-fixes.svg"):
        (site / stale).unlink(missing_ok=True)
    data = _page_data(pooled, rates, ecosystems, order, gaps, cheap, sparse, coverage, meta, checks, today)
    template = (Path(__file__).parent / "page_template.html").read_text(encoding="utf-8")
    page = (template.replace("__DATA__", json.dumps(data, separators=(",", ":")))
            .replace("__DATE__", today.strftime("%B %-d, %Y") if os.name != "nt" else today.strftime("%B %d, %Y").replace(" 0", " "))
            .replace("__REPO_URL__", REPO_URL)
            .replace("__SITE_URL__", SITE_URL)
            .replace("__OG_DESCRIPTION__", data["og_description"]))
    (site / "index.html").write_text(page, encoding="utf-8")
    (site / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    og_image(data, site / "og-image.png")


REPO_URL = "https://github.com/bhuvan-somisetty/scorecard-check-map"
SITE_URL = "https://bhuvan-somisetty.github.io/scorecard-check-map/"
RAW_URL = "https://raw.githubusercontent.com/bhuvan-somisetty/scorecard-check-map/main/data/"

# A 3x3 grid of cells in the heatmap's blues, one cell in the page accent: a tiny check map.
FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect width="32" height="32" rx="7" fill="#172c45"/>
<g transform="translate(6 6)">
<rect x="0" y="0" width="6" height="6" rx="1.5" fill="#9ec5f4"/><rect x="7" y="0" width="6" height="6" rx="1.5" fill="#3987e5"/><rect x="14" y="0" width="6" height="6" rx="1.5" fill="#cde2fb"/>
<rect x="0" y="7" width="6" height="6" rx="1.5" fill="#3987e5"/><rect x="7" y="7" width="6" height="6" rx="1.5" fill="#ff693d"/><rect x="14" y="7" width="6" height="6" rx="1.5" fill="#6da7ec"/>
<rect x="0" y="14" width="6" height="6" rx="1.5" fill="#cde2fb"/><rect x="7" y="14" width="6" height="6" rx="1.5" fill="#6da7ec"/><rect x="14" y="14" width="6" height="6" rx="1.5" fill="#9ec5f4"/>
</g>
</svg>
"""


def _recent_repos(checks: list[dict], today: datetime.date) -> set[str]:
    return {r["repo"] for r in checks if (today - datetime.date.fromisoformat(r["scorecard_date"])).days <= analyze.MAX_AGE_DAYS}


def _page_data(pooled, rates, ecosystems, order, gaps, cheap, sparse, coverage, meta, checks, today) -> dict:
    cells = {}
    for r in rates:
        if r["low_share"] == "":
            continue
        cells[f"{r['ecosystem']}|{r['check']}"] = {
            "share": float(r["low_share"]), "n": int(r["repos_scored"]), "low": int(r["repos_low"]),
            "lo": float(r["ci_low"]), "hi": float(r["ci_high"]),
        }

    packages = sum(int(c["packages"]) for c in coverage)
    repos = len({r["repo"] for r in checks})
    recent = len(_recent_repos(checks, today))
    stats = [
        {"value": f"{packages:,}", "label": "most depended-on packages"},
        {"value": str(len(ecosystems)), "label": "ecosystems: " + ", ".join(ecosystems)},
        {"value": f"{recent:,}", "label": "recent Scorecard results"},
        {"value": str(len(order)), "label": "checks compared"},
    ]

    def pc(v):
        return f"{float(v) * 100:.0f}%"

    cards = []
    for g in gaps[:4]:
        hi, lo = g["high"], g["low"]
        cards.append({
            "kicker": g["check"],
            "big": f'<span class="hi">{pc(hi["low_share"])}</span> {hi["ecosystem"]} <span class="vs">vs</span> {pc(lo["low_share"])} {lo["ecosystem"]}',
            "text": f"Share of repos with {g['check']} at 0-4. The 95% intervals don't overlap.",
        })
    if cheap:
        top = cheap[0]
        others = ", ".join(f"{c['check']} ({c['share'] * 100:.0f}%)" for c in cheap[1:3])
        cards.append({
            "kicker": "Where help is cheap", "wide": True,
            "big": f'<span class="hi">{top["share"] * 100:.0f}%</span> of repos are low on {top["check"]}',
            "text": f"Scorecard rates the fix as Low effort and the risk as {meta[top['check']]['risk']}. Next: {others}.",
        })
    if sparse:
        counts = sorted({int(p["results_with_check"]) for p in sparse})
        cards.append({
            "kicker": "Coverage gap in the public API", "wide": True,
            "big": f'<span class="hi">{counts[-1]}</span> of {recent} results include Vulnerabilities',
            "text": ", ".join(p["check"] for p in sparse) + " are missing from most recent public Scorecard results, "
                    "so a pipeline built on the API has to get vulnerability data from OSV directly.",
        })

    cheap_rows = [{
        "check": c["check"], "share": round(c["share"], 4), "low": c["low"], "n": c["n"],
        "lo": round(c["ci_low"], 4), "hi": round(c["ci_high"], 4),
        "risk": meta[c["check"]]["risk"], "effort": meta[c["check"]]["fix_effort"],
    } for c in cheap]

    downloads = [{"name": n, "url": RAW_URL + n} for n in (
        "sample.csv", "scorecard_checks.csv", "check_low_rates.csv", "check_meta.csv", "coverage.csv")]
    top_gap = gaps[0] if gaps else None
    og = (f"{packages:,} packages across {', '.join(ecosystems)}. " +
          (f"{top_gap['check']} is low in {pc(top_gap['high']['low_share'])} of {top_gap['high']['ecosystem']} repos vs "
           f"{pc(top_gap['low']['low_share'])} of {top_gap['low']['ecosystem']}." if top_gap else ""))
    return {"stats": stats, "cards": cards, "ecosystems": ecosystems, "order": order, "cells": cells,
            "cheap": cheap_rows, "coverage": coverage, "downloads": downloads, "og_description": og}


def og_image(data: dict, out: Path) -> None:
    """1200x630 link preview in the page colours."""
    fig = plt.figure(figsize=(12, 6.3), dpi=100)
    fig.patch.set_facecolor("#172c45")
    fig.text(0.06, 0.84, "OPENSSF BEAR  ·  INHERITED SUPPLY CHAIN RISK", color="#9fb4c9", fontsize=15, family="DejaVu Sans")
    fig.text(0.06, 0.65, "Which Scorecard checks are", color="#e9f0f5", fontsize=36, family="DejaVu Serif", weight="bold")
    fig.text(0.06, 0.54, "low most often, and", color="#e9f0f5", fontsize=36, family="DejaVu Serif", weight="bold")
    fig.text(0.06, 0.43, "where is help cheap?", color="#ff693d", fontsize=36, family="DejaVu Serif", weight="bold")
    x = 0.06
    for s in data["stats"][:3]:
        fig.text(x, 0.2, s["value"], color="#e9f0f5", fontsize=34, family="DejaVu Serif", weight="bold")
        fig.text(x, 0.13, s["label"].split(":")[0], color="#9fb4c9", fontsize=14, family="DejaVu Sans")
        x += 0.3
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
