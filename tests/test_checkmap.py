import datetime
import tempfile
import unittest
from pathlib import Path

from unittest import mock

from checkmap import analyze, meta, sample, scorecard


class ScorecardCasingTest(unittest.TestCase):
    def test_retries_with_the_casing_deps_dev_reports(self):
        responses = {
            "https://api.securityscorecards.dev/projects/github.com/burntsushi/bstr": None,
            "https://api.deps.dev/v3/projects/github.com%2Fburntsushi%2Fbstr":
                {"scorecard": {"repository": {"name": "github.com/BurntSushi/bstr"}}},
            "https://api.securityscorecards.dev/projects/github.com/BurntSushi/bstr": {"score": 6.1, "checks": []},
        }
        with mock.patch.object(scorecard, "get_json", side_effect=responses.get):
            self.assertEqual(scorecard.fetch_one("github.com/burntsushi/bstr")["score"], 6.1)

    def test_no_retry_when_deps_dev_has_no_name(self):
        with mock.patch.object(scorecard, "get_json", return_value=None) as get:
            self.assertIsNone(scorecard.fetch_one("github.com/x/y"))
        self.assertEqual(get.call_count, 2)

    def test_asks_with_the_deps_dev_casing_first(self):
        responses = {
            "https://api.deps.dev/v3/projects/github.com%2Fmicrosoft%2Ftslib":
                {"scorecard": {"repository": {"name": "github.com/Microsoft/tslib"}}},
            "https://api.securityscorecards.dev/projects/github.com/microsoft/tslib": {"score": 5.5, "date": "2022-08-15"},
            "https://api.securityscorecards.dev/projects/github.com/Microsoft/tslib": {"score": 8.1, "date": "2026-11-30"},
        }
        with mock.patch.object(scorecard, "get_json", side_effect=lambda url: responses.get(url)):
            self.assertEqual(scorecard.fetch_one("github.com/microsoft/tslib")["score"], 8.1)


class GithubRepoTest(unittest.TestCase):
    def test_maps_github_urls(self):
        self.assertEqual(sample.github_repo("https://github.com/npm/node-semver"), "github.com/npm/node-semver")
        self.assertEqual(sample.github_repo("https://github.com/Owner/Repo.git"), "github.com/owner/repo")
        self.assertEqual(sample.github_repo("https://github.com/a/b/tree/main/sub"), "github.com/a/b")

    def test_maps_golang_x_to_mirror(self):
        self.assertEqual(sample.github_repo("https://cs.opensource.google/go/x/sys"), "github.com/golang/sys")

    def test_rejects_other_hosts(self):
        self.assertIsNone(sample.github_repo("https://gitlab.com/a/b"))
        self.assertIsNone(sample.github_repo(""))
        self.assertIsNone(sample.github_repo(None))


class WilsonTest(unittest.TestCase):
    def test_bounds(self):
        lo, hi = analyze.wilson(50, 100)
        self.assertAlmostEqual(lo, 0.404, places=3)
        self.assertAlmostEqual(hi, 0.596, places=3)

    def test_edges(self):
        self.assertEqual(analyze.wilson(0, 0), (0.0, 0.0))
        lo, hi = analyze.wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertGreater(hi, 0.0)


class AnalyzeTest(unittest.TestCase):
    def test_low_share_skips_not_applicable_and_stale(self):
        today = datetime.date(2026, 12, 8)
        sample_rows = [
            {"ecosystem": "npm", "rank": "1", "package": "a", "repo": "github.com/x/a"},
            {"ecosystem": "npm", "rank": "2", "package": "b", "repo": "github.com/x/b"},
            {"ecosystem": "npm", "rank": "3", "package": "c", "repo": "github.com/x/c"},
        ]
        checks = [
            {"repo": "github.com/x/a", "scorecard_date": "2026-12-01", "check": "Code-Review", "score": "2"},
            {"repo": "github.com/x/b", "scorecard_date": "2026-12-01", "check": "Code-Review", "score": "-1"},
            {"repo": "github.com/x/c", "scorecard_date": "2023-01-01", "check": "Code-Review", "score": "0"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            result = analyze.analyze(sample_rows, checks, Path(tmp), today=today)
        row = next(r for r in result["rates"] if r["check"] == "Code-Review")
        self.assertEqual(row["repos_scored"], 1)  # -1 and the stale result are left out
        self.assertEqual(row["repos_low"], 1)
        self.assertEqual(result["stale_results"], 1)


class EffortTest(unittest.TestCase):
    def test_most_common_effort(self):
        self.assertEqual(meta.pick_effort(["Low", "Low", "High"]), "Low")

    def test_tie_goes_to_higher_effort(self):
        self.assertEqual(meta.pick_effort(["High", "Low", "High", "Low"]), "High")
        self.assertEqual(meta.pick_effort(["Medium", "Low"]), "Medium")


if __name__ == "__main__":
    unittest.main()
