from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_qa_artifacts
from build_qa_artifacts import BuildFailure, build_artifacts
from file_hash_utils import stable_file_content_hash
from preflight_qa_artifacts import run_preflight
from qa_artifact_builder import build_models
from qa_model_normalizer import NormalizationError, normalize_source_models
from qa_validation import SHARED_ENTRY_SCOPE_TITLE


MODELS = ROOT / "tests" / "fixtures" / "models"
REAL_STYLE = ROOT / "tests" / "fixtures" / "one_pass_real_style"


class SourceModelNormalizationTests(unittest.TestCase):
    def load(self, directory: Path, name: str) -> dict:
        return json.loads((directory / name).read_text(encoding="utf-8"))

    def current_models(self) -> tuple[dict, dict, dict]:
        return (
            self.load(MODELS, "requirement-analysis.json"),
            self.load(MODELS, "risk-coverage-matrix.json"),
            self.load(MODELS, "testcase-model.json"),
        )

    def real_style_models(self) -> tuple[dict, dict, dict]:
        return (
            self.load(REAL_STYLE, "requirement-semantic.json"),
            self.load(REAL_STYLE, "risk-semantic.json"),
            self.load(REAL_STYLE, "testcase-semantic.json"),
        )

    def normalize(self, requirement: dict, risk: dict, testcase: dict):
        return normalize_source_models(
            requirement,
            risk,
            testcase,
            root=ROOT,
            source_files=["tests/fixtures/one_pass_real_style/source.md"],
            generated_at="2026-07-24 10:00:00",
        )

    def test_legacy_fact_and_criterion_fields_are_mapped_and_removed(self):
        requirement, risk, testcase = self.real_style_models()
        fact = requirement["facts"][0]
        fact["fact_category"] = fact.pop("category")
        criterion = requirement["acceptance_criteria"][0]
        criterion["description"] = criterion.pop("statement")
        criterion["related_fact_ids"] = criterion.pop("fact_ids")
        normalized, _, _, log = self.normalize(requirement, risk, testcase)
        self.assertEqual("confirmed", normalized["facts"][0]["category"])
        self.assertNotIn("fact_category", normalized["facts"][0])
        self.assertIn("statement", normalized["acceptance_criteria"][0])
        self.assertIn("fact_ids", normalized["acceptance_criteria"][0])
        self.assertNotIn("description", normalized["acceptance_criteria"][0])
        self.assertTrue(any("fact_category -> category" in item["action"] for item in log))

    def test_new_and_legacy_field_conflict_fails(self):
        requirement, risk, testcase = self.real_style_models()
        requirement["facts"][0]["fact_category"] = "inferred"
        with self.assertRaises(NormalizationError) as raised:
            self.normalize(requirement, risk, testcase)
        self.assertEqual(
            "NORMALIZATION_FIELD_CONFLICT",
            raised.exception.issues[0]["error_code"],
        )

    def test_evidence_hash_time_excerpt_and_line_range_are_code_bound(self):
        requirement, risk, testcase = self.real_style_models()
        reference = requirement["facts"][0]["evidence_references"][0]
        reference.update({
            "content_hash": "bad",
            "captured_at": "2026-07-24T10:00:00+08:00",
            "excerpt": "模型填写的错误 excerpt",
        })
        normalized, _, _, _ = self.normalize(requirement, risk, testcase)
        actual = normalized["facts"][0]["evidence_references"][0]
        self.assertEqual(stable_file_content_hash(REAL_STYLE / "source.md"), actual["content_hash"])
        self.assertEqual("2026-07-24 10:00:00", actual["captured_at"])
        self.assertEqual(3, actual["line_start"])
        self.assertEqual(3, actual["line_end"])
        self.assertEqual(
            "桌面端订单摘要卡片的“已完成数量”使用 `font-weight: 600`。",
            actual["excerpt"],
        )

    def test_acceptance_and_risk_evidence_are_derived_from_confirmed_fact(self):
        requirement, risk, testcase = self.real_style_models()
        normalized_requirement, normalized_risk, _, _ = self.normalize(
            requirement, risk, testcase
        )
        fact_evidence = normalized_requirement["facts"][0]["evidence_references"]
        self.assertEqual(
            fact_evidence,
            normalized_requirement["acceptance_criteria"][0]["evidence_references"],
        )
        self.assertEqual(
            fact_evidence,
            normalized_risk["risk_items"][0]["evidence_references"],
        )

    def test_unconfirmed_fact_cannot_support_confirmed_risk(self):
        requirement, risk, testcase = self.real_style_models()
        requirement["facts"][0]["category"] = "inferred"
        with self.assertRaises(NormalizationError) as raised:
            self.normalize(requirement, risk, testcase)
        self.assertTrue(any(
            item["error_code"] == "CONFIRMED_RISK_USES_UNCONFIRMED_FACT"
            for item in raised.exception.issues
        ))

    def test_testcase_defaults_and_fixed_shared_scope_title_are_injected(self):
        requirement, risk, testcase = self.real_style_models()
        testcase["shared_entry_scope"] = {
            "scope_id": "SCOPE-001",
            "scope_title": "旧标题",
            "applies_to_tc_ids": ["CASE-DRAFT-01"],
            "groups": [{
                "group_name": "卡片",
                "subgroups": [{
                    "subgroup_name": "桌面端",
                    "entries": [
                        {"entry_name": f"订单卡片入口{i}"} for i in range(1, 7)
                    ],
                }],
            }],
        }
        testcase["cases"][0]["shared_entry_scope_id"] = "SCOPE-001"
        normalized = build_models(
            requirement,
            risk,
            testcase,
            evidence_root=ROOT,
            source_files=["tests/fixtures/one_pass_real_style/source.md"],
            generated_at="2026-07-24 10:00:00",
        )
        case = normalized.testcase["cases"][0]
        self.assertEqual([], case["change_ids"])
        self.assertEqual([], case["historical_defect_ids"])
        self.assertTrue(case["deduplication_key"])
        self.assertIsNone(case["module_level_1"])
        self.assertIsNone(case["module_level_2"])
        self.assertEqual(
            SHARED_ENTRY_SCOPE_TITLE,
            normalized.testcase["shared_entry_scope"]["scope_title"],
        )

    def test_one_real_branch_uses_single_entry_mode_without_fake_branch(self):
        requirement, risk, testcase = self.real_style_models()
        case = testcase["cases"][0]
        case["entry_branches"] = [{
            "entry_name": "桌面端订单摘要卡片",
            "steps": case.pop("steps"),
            "expected_results": case.pop("expected_results"),
        }]
        normalized = build_models(
            requirement,
            risk,
            testcase,
            evidence_root=ROOT,
            source_files=["tests/fixtures/one_pass_real_style/source.md"],
            generated_at="2026-07-24 10:00:00",
        )
        self.assertNotIn("entry_branches", normalized.testcase["cases"][0])
        self.assertEqual(
            "桌面端订单摘要卡片",
            normalized.testcase["cases"][0]["common_entry"],
        )

    def test_fuzzy_expectation_fails_before_markdown_rendering(self):
        requirement, risk, testcase = self.real_style_models()
        testcase["cases"][0]["expected_results"] = ["正常"]
        with self.assertRaises(NormalizationError) as raised:
            self.normalize(requirement, risk, testcase)
        self.assertTrue(any(
            item["error_code"] == "FUZZY_EXPECTED_RESULT"
            for item in raised.exception.issues
        ))

    def test_current_templates_do_not_contain_legacy_model_fields(self):
        roots = (
            ROOT / "skills",
            ROOT / "rules/core",
            ROOT / "rules/templates",
        )
        contract_files = [
            path
            for root in roots
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in {".md", ".json"}
        ]
        for field in (
            "fact_category", "risk_description", "risk_implication",
            "risk_category", "related_fact_ids",
        ):
            offenders = [
                str(path.relative_to(ROOT))
                for path in contract_files
                if f'"{field}"' in path.read_text(encoding="utf-8")
            ]
            self.assertEqual([], offenders, f"deprecated JSON key {field}")

    def test_real_style_fixture_passes_first_preflight(self):
        errors = run_preflight(
            ROOT,
            REAL_STYLE / "requirement-semantic.json",
            REAL_STYLE / "risk-semantic.json",
            REAL_STYLE / "testcase-semantic.json",
            source_files=[REAL_STYLE / "source.md"],
            generated_at="2026-07-24 10:00:00",
        )
        self.assertEqual([], errors)

    def test_utf8_cli_diagnostic_is_readable_and_grouped(self):
        requirement, risk, testcase = self.real_style_models()
        testcase["cases"][0]["expected_results"] = ["正常"]
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            testcase_path = Path(directory) / "testcase.json"
            testcase_path.write_text(
                json.dumps(testcase, ensure_ascii=False), encoding="utf-8"
            )
            env = {**os.environ, "PYTHONUTF8": "1"}
            result = subprocess.run(
                [
                    sys.executable, "scripts/preflight_qa_artifacts.py",
                    "--requirement", str(REAL_STYLE / "requirement-semantic.json"),
                    "--risk", str(REAL_STYLE / "risk-semantic.json"),
                    "--testcase", str(testcase_path),
                    "--source-file", str(REAL_STYLE / "source.md"),
                    "--generated-at", "2026-07-24 10:00:00",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
            )
        self.assertEqual(1, result.returncode)
        payload = json.loads(result.stdout.split("SUMMARY", 1)[0])
        self.assertEqual(1, payload["total_error_count"])
        self.assertIn("预期必须改为可观察断言", payload["errors"][0]["message"])
        self.assertNotIn("�", result.stdout)
        self.assertIn("error_count_by_code", payload)

    def test_preflight_failure_appends_blocked_audit_without_formal_writes(self):
        requirement, risk, testcase = self.real_style_models()
        testcase["cases"][0]["expected_results"] = ["正常"]
        formal = Mock(return_value=[])
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            directory_path = Path(directory)
            testcase_path = directory_path / "testcase.json"
            testcase_path.write_text(
                json.dumps(testcase, ensure_ascii=False), encoding="utf-8"
            )
            output = directory_path / "formal-output"
            index = directory_path / "index.md"
            index.write_text("unchanged\n", encoding="utf-8")
            first_diagnostic = None
            for invocation_number in (1, 2):
                with self.assertRaises(BuildFailure) as raised:
                    build_artifacts(
                        ROOT,
                        requirement_path=REAL_STYLE / "requirement-semantic.json",
                        risk_path=REAL_STYLE / "risk-semantic.json",
                        testcase_path=testcase_path,
                        output_dir=output,
                        artifact_id="QA-BLOCKED-AUDIT",
                        source_id="REQ-STYLE-001",
                        source_type="requirement",
                        source_files=[REAL_STYLE / "source.md"],
                        index_path=index,
                        generated_at="2026-07-24 10:00:00",
                        formal_validator=formal,
                    )
                self.assertFalse(output.exists())
                audit = json.loads(
                    raised.exception.audit_path.read_text(encoding="utf-8")
                )
                self.assertEqual(1, audit["run_count"])
                run = audit["runs"][-1]
                self.assertEqual("blocked", run["status"])
                self.assertEqual(1, run["preflight_run_count"])
                self.assertEqual(0, run["validate_task_run_count"])
                self.assertEqual(0, run["written_artifact_count"])
                self.assertFalse(run["index_updated"])
                self.assertTrue(raised.exception.diagnostic_path.is_file())
                if invocation_number == 1:
                    first_diagnostic = raised.exception.diagnostic_path
                else:
                    self.assertEqual(
                        first_diagnostic, raised.exception.diagnostic_path
                    )
            self.assertEqual("unchanged\n", index.read_text(encoding="utf-8"))
        formal.assert_not_called()

    def test_real_style_build_calls_formal_validation_once(self):
        formal = Mock(return_value=[])
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            directory_path = Path(directory)
            output = directory_path / "output"
            index = directory_path / "index.md"
            index.write_text("# isolated\n", encoding="utf-8")
            with patch.object(
                build_qa_artifacts, "validate_manifest_file",
                return_value=({"validation_status": "passed"}, []),
            ), patch.object(
                build_qa_artifacts, "update_index"
            ), patch.object(
                build_qa_artifacts, "render_delivery_summary",
                return_value="summary\n",
            ), patch.object(
                build_qa_artifacts, "validate_summary", return_value=[]
            ):
                result = build_artifacts(
                    ROOT,
                    requirement_path=REAL_STYLE / "requirement-semantic.json",
                    risk_path=REAL_STYLE / "risk-semantic.json",
                    testcase_path=REAL_STYLE / "testcase-semantic.json",
                    output_dir=output,
                    artifact_id="QA-REAL-STYLE",
                    source_id="REQ-STYLE-001",
                    source_type="requirement",
                    source_files=[REAL_STYLE / "source.md"],
                    index_path=index,
                    generated_at="2026-07-24 10:00:00",
                    formal_validator=formal,
                )
            audit = json.loads(Path(result["audit"]).read_text(encoding="utf-8"))
            self.assertEqual(1, audit["run_count"])
            self.assertEqual(1, audit["runs"][0]["validate_task_run_count"])
            self.assertEqual(1, audit["runs"][0]["stages"][1]["markdown_parse_count"])
            self.assertEqual(0, audit["runs"][0]["stages"][2]["json_patch_count"])
            self.assertEqual(0, audit["runs"][0]["stages"][2]["historical_testcase_read_count"])
        formal.assert_called_once()


if __name__ == "__main__":
    unittest.main()
