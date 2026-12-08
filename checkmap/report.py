"""Charts, a short report and a static web page, all built from the CSVs in data/.

Numbers in the text are computed here from the data, so a rerun updates everything.
The report names checks and ecosystems, never individual projects or maintainers.
"""

import csv
import datetime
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
    for name in ("check-heatmap.svg", "cheap-fixes.svg"):
        shutil.copy(figures / name, site / name)
    start = lines.index("## Findings") + 2
    findings = lines[start:lines.index("", start)]
    findings_html = "".join(f"<li>{_md_bold(line[2:])}</li>" for line in findings)
    (site / "index.html").write_text(_page(findings_html, coverage, today), encoding="utf-8")


def _recent_repos(checks: list[dict], today: datetime.date) -> set[str]:
    return {r["repo"] for r in checks if (today - datetime.date.fromisoformat(r["scorecard_date"])).days <= analyze.MAX_AGE_DAYS}


def _md_bold(text: str) -> str:
    parts = text.split("**")
    return "".join(f"<strong>{p}</strong>" if i % 2 else p for i, p in enumerate(parts))


def _page(findings_html: str, coverage: list[dict], today: datetime.date) -> str:
    rows = "".join(
        f"<tr><td>{c['ecosystem']}</td><td>{c['packages']}</td><td>{c['unique_repos']}</td>"
        f"<td>{c['repos_with_recent_scorecard']}</td></tr>" for c in coverage
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scorecard check map</title>
<style>
:root {{ --bg:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --line:#e6e5e1; --accent:#2a78d6; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width:860px; margin:0 auto; padding:32px 16px 64px; }}
h1 {{ font-size:28px; line-height:1.2; margin:0 0 8px; }}
.lead {{ color:var(--ink2); margin:0 0 24px; }}
li {{ margin:6px 0; }}
img {{ width:100%; height:auto; border:1px solid var(--line); border-radius:8px; margin:16px 0; background:#fcfcfb; }}
table {{ border-collapse:collapse; width:100%; font-size:15px; }}
th, td {{ text-align:left; padding:6px 8px; border-bottom:1px solid var(--line); }}
a {{ color:var(--accent); }}
footer {{ color:var(--ink2); font-size:14px; margin-top:32px; }}
</style>
</head>
<body>
<main>
<h1>Which Scorecard checks are low most often, and where is help cheap?</h1>
<p class="lead">The most depended-on packages in npm, PyPI, crates.io and Go, checked against the public OpenSSF Scorecard API on {today.isoformat()}. Built for the OpenSSF BEAR study on inherited supply chain risk.</p>
<h2>Findings</h2>
<ul>{findings_html}</ul>
<img src="check-heatmap.svg" alt="Heatmap: share of repos with each Scorecard check at 0-4, by ecosystem">
<img src="cheap-fixes.svg" alt="Dot chart: low-effort Scorecard checks that are often low, with 95% intervals">
<h2>Sample</h2>
<table><thead><tr><th>Ecosystem</th><th>Packages</th><th>Unique repos</th><th>Recent Scorecard</th></tr></thead><tbody>{rows}</tbody></table>
<footer>Data, code and method: <a href="https://github.com/bhuvan-somisetty/scorecard-check-map">github.com/bhuvan-somisetty/scorecard-check-map</a>. Results are grouped by check and ecosystem; no project or maintainer is named.</footer>
</main>
</body>
</html>
"""
