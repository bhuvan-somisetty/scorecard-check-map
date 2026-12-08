"""Run the whole study: sample -> Scorecard -> check metadata -> analysis -> report.

    python run.py              # uses cached API responses where present
    python run.py --refresh    # ignores the cache for the sample and Scorecard calls
"""

import argparse
from pathlib import Path

from checkmap import analyze, meta, sample, scorecard

DATA = Path(__file__).resolve().parent / "data"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--per-ecosystem", type=int, default=300, help="packages per ecosystem (default 300)")
    args = parser.parse_args()

    rows = sample.build_sample(args.per_ecosystem, DATA / "sample.csv")
    print(f"sample: {len(rows)} packages")

    results = scorecard.fetch_scorecards([r["repo"] for r in rows], DATA / "scorecard_checks.csv")
    print(f"scorecard: {sum(1 for r in results.values() if r)} of {len(results)} repos have a result")

    meta.write_check_meta(DATA / "check_meta.csv")

    summary = analyze.analyze(
        analyze.load_csv(DATA / "sample.csv"),
        analyze.load_csv(DATA / "scorecard_checks.csv"),
        DATA,
    )
    for row in summary["coverage"]:
        print(row)

    try:
        from checkmap import report
    except ImportError:
        return
    report.build(DATA, Path(__file__).resolve().parent)


if __name__ == "__main__":
    main()
