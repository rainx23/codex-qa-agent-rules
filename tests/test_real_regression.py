from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from qa import build_parser
from qa_validation import make_issue, partition_issues


class RealRegressionContractTests(unittest.TestCase):
    def test_fixed_baseline_has_ten_or_more_cases_and_required_coverage(self):
        manifest = json.loads(
            (ROOT / "tests/fixtures/real_regression/cases.json").read_text(encoding="utf-8")
        )
        cases = manifest["cases"]
        self.assertGreaterEqual(len(cases), 10)
        coverage = {
            value for item in cases for value in item.get("coverage_types", [])
        }
        self.assertTrue({
            "simple_field_change", "wording_change", "single_page_single_entry",
            "multi_page_multi_entry", "simulation_and_formal", "indicator_calculation",
            "list_card_popup", "blocking_confirmation", "no_confirmation",
            "complex_t0_business", "git_diff_test_points",
            "historical_requirement_supplement",
        }.issubset(coverage))
        for item in cases:
            self.assertFalse(Path(item["requirement"]).is_absolute())

    def test_regression_is_the_only_new_cli_entry(self):
        args = build_parser().parse_args(["regression"])
        self.assertEqual("regression", args.command)

    def test_presentation_issues_are_warning_but_core_quality_still_blocks(self):
        issues = [
            make_issue("testcase", "ENTRY_BRANCH_DIAGNOSTIC_NOT_INDEPENDENT", "/cases/0", "措辞"),
            make_issue("testcase", "FUZZY_EXPECTED_RESULT", "/cases/0", "不可观察"),
        ]
        blocking, warnings = partition_issues(issues)
        self.assertEqual(["FUZZY_EXPECTED_RESULT"], [item["error_code"] for item in blocking])
        self.assertEqual(
            ["ENTRY_BRANCH_DIAGNOSTIC_NOT_INDEPENDENT"],
            [item["error_code"] for item in warnings],
        )


if __name__ == "__main__":
    unittest.main()
