from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_artifact_builder import build_condition_coverage, build_models
from qa_contracts import validate_model_links


MODELS = ROOT / "tests" / "fixtures" / "models"


class DeterministicArtifactBuilderTests(unittest.TestCase):
    def load(self, name: str) -> dict:
        return json.loads((MODELS / name).read_text(encoding="utf-8"))

    def test_deterministic_fields_and_ids_are_injected_by_code(self):
        requirement = self.load("requirement-analysis.json")
        risk = self.load("risk-coverage-matrix.json")
        testcase = self.load("testcase-model.json")
        requirement["facts"][0]["fact_id"] = "FACT-099"
        requirement["acceptance_criteria"][0]["fact_ids"] = ["FACT-099"]
        risk["risk_items"][0]["fact_ids"] = ["FACT-099"]
        testcase["cases"][0]["tc_id"] = "TC099"
        risk["risk_items"][0]["testcase_ids"] = ["TC099"]
        built = build_models(requirement, risk, testcase)
        self.assertEqual("2.0.0", built.requirement["schema_version"])
        self.assertEqual(["FACT-001", "FACT-002"], [
            item["fact_id"] for item in built.requirement["facts"]
        ])
        self.assertEqual(["TC001", "TC002"], [
            item["tc_id"] for item in built.testcase["cases"]
        ])
        self.assertEqual(["FACT-001"], built.risk["risk_items"][0]["fact_ids"])
        self.assertEqual(["TC001"], built.risk["risk_items"][0]["testcase_ids"])

    def test_risk_summary_business_entries_and_evidence_are_derived(self):
        requirement = self.load("requirement-analysis.json")
        risk = self.load("risk-coverage-matrix.json")
        testcase = self.load("testcase-model.json")
        risk["risk_items"][0]["business_entry"] = "不存在入口"
        risk["risk_items"][0]["evidence_references"] = []
        built = build_models(requirement, risk, testcase)
        first = built.risk["risk_items"][0]
        self.assertEqual(first["business_entries"][0], first["business_entry"])
        self.assertEqual(
            requirement["facts"][0]["evidence_references"],
            first["evidence_references"],
        )
        self.assertEqual({
            "risk_count": 2,
            "p0_risk_count": 1,
            "covered_risk_count": 2,
        }, built.risk["coverage_summary"])
        self.assertEqual(0, built.testcase["branch_count"])

    def test_condition_coverage_derives_one_based_indices_and_summary(self):
        requirement = {
            "condition_matrix": {
                "required_combinations": [{
                    "combination_id": "COMB-01",
                    "dimension_values": {"environment": "simulation"},
                    "covered_by_tc_ids": [],
                }],
                "excluded_combinations": [],
                "coverage_summary": {},
            }
        }
        testcase = {
            "cases": [{
                "tc_id": "TC001",
                "entry_branches": [
                    {
                        "branch_id": "TC001-B01",
                        "entry_name": "模拟入口",
                        "steps": ["打开指标卡"],
                        "expected_results": ["标题加粗且指标值不变"],
                    },
                    {
                        "branch_id": "TC001-B02",
                        "entry_name": "正式入口",
                        "steps": ["打开指标卡"],
                        "expected_results": ["标题加粗且指标值不变"],
                    },
                ],
            }]
        }
        build_condition_coverage(requirement, testcase, [{
            "combination_id": "COMB-01",
            "tc_id": "TC001",
            "business_entry": "模拟入口",
            "step": "打开指标卡",
            "expected_result": "标题加粗且指标值不变",
            "expected_match_state": "标题加粗且数值不变",
        }])
        coverage = testcase["cases"][0]["condition_coverage"][0]
        self.assertEqual(1, coverage["step_index"])
        self.assertEqual(1, coverage["expected_index"])
        self.assertEqual("TC001-B01", coverage["branch_id"])
        self.assertNotIn("scope_path", coverage)
        self.assertNotIn(None, coverage.values())
        self.assertEqual(["TC001"], requirement["condition_matrix"]["required_combinations"][0]["covered_by_tc_ids"])
        self.assertEqual({
            "required_combination_count": 1,
            "covered_combination_count": 1,
            "excluded_combination_count": 0,
        }, requirement["condition_matrix"]["coverage_summary"])

    def test_shared_scope_path_is_required_and_never_none(self):
        requirement = {
            "condition_matrix": {
                "required_combinations": [{
                    "combination_id": "COMB-01",
                    "dimension_values": {"metric": "a"},
                    "covered_by_tc_ids": [],
                }],
                "excluded_combinations": [],
            }
        }
        testcase = {"cases": [{
            "tc_id": "TC001",
            "shared_entry_scope_id": "SCOPE-001",
            "steps": ["打开卡片"],
            "expected_results": ["标题加粗"],
        }]}
        with self.assertRaisesRegex(ValueError, "非空 scope_path"):
            build_condition_coverage(requirement, testcase, [{
                "combination_id": "COMB-01",
                "tc_id": "TC001",
                "scope_path": None,
                "expected_result": "标题加粗",
            }])

    def test_same_input_build_is_idempotent(self):
        args = (
            self.load("requirement-analysis.json"),
            self.load("risk-coverage-matrix.json"),
            self.load("testcase-model.json"),
        )
        first = build_models(*copy.deepcopy(args))
        second = build_models(*copy.deepcopy(args))
        self.assertEqual(first, second)
        self.assertEqual(
            [],
            validate_model_links(first.requirement, None, first.risk, first.testcase),
        )


if __name__ == "__main__":
    unittest.main()
