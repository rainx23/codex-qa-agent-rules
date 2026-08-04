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

import qa_pipeline
from qa_pipeline import BuildFailure, build_artifacts
from qa import run_preflight
from qa_artifact_builder import build_models
from qa_model_normalizer import NormalizationError, normalize_source_models
from qa_validation import SHARED_ENTRY_SCOPE_TITLE, validate_testcase_model_contract
from validate_models import validate_loaded_models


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

    def test_evidence_content_hash_mismatch_is_rejected(self):
        requirement, risk, testcase = self.real_style_models()
        reference = requirement["facts"][0]["evidence_references"][0]
        reference.update({
            "content_hash": "bad",
            "captured_at": "2026-07-24T10:00:00+08:00",
            "excerpt": "模型填写的错误 excerpt",
        })
        with self.assertRaises(NormalizationError) as raised:
            self.normalize(requirement, risk, testcase)
        self.assertIn(
            "SOURCE_CONTENT_MISMATCH",
            {item["error_code"] for item in raised.exception.issues},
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

    def test_invocation_requirement_document_supplies_missing_fact_evidence(self):
        requirement, risk, testcase = self.real_style_models()
        requirement["facts"][0]["evidence_references"] = []
        requirement["acceptance_criteria"][0]["evidence_references"] = []
        risk["risk_items"][0]["evidence_references"] = []
        normalized_requirement, normalized_risk, _, _ = self.normalize(
            requirement, risk, testcase
        )
        evidence = normalized_requirement["facts"][0]["evidence_references"]
        self.assertEqual(1, len(evidence))
        self.assertEqual("requirement", evidence[0]["source_type"])
        self.assertRegex(evidence[0]["content_hash"], r"^sha256:[0-9a-f]{64}$")
        self.assertEqual(
            evidence,
            normalized_requirement["acceptance_criteria"][0]["evidence_references"],
        )
        self.assertEqual(evidence, normalized_risk["risk_items"][0]["evidence_references"])

    def test_user_confirmation_document_supplies_resolution_and_fact_evidence(self):
        requirement, risk, testcase = self.real_style_models()
        fact = requirement["facts"][0]
        fact.update({
            "source_type": "user_confirmation",
            "source_reference": "CONF-001",
            "evidence_references": [],
        })
        requirement["confirmation_points"] = [{
            "confirmation_id": "CONF-001",
            "severity": "blocking",
            "statement": "确认字段样式",
            "fact_ids": [fact["fact_id"]],
            "status": "resolved",
        }]
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            path = Path(temporary) / "user-confirmation.md"
            path.write_text(
                "# 用户确认记录\n\n## CONF-001\n\n"
                "- 原问题: 字段是否按需求加粗？\n"
                "- 用户原始回答: 是的\n"
                "- 规范化结论: 桌面端订单摘要卡片的已完成数量使用 font-weight: 600。\n"
                "- captured_at: 2026-08-03T17:40:16+08:00\n",
                encoding="utf-8",
            )
            relative = path.relative_to(ROOT).as_posix()
            normalized, _, _, _ = normalize_source_models(
                requirement, risk, testcase,
                root=ROOT,
                source_files=[relative],
                source_ids=["CONF-SOURCE"],
                generated_at="2026-08-03 17:40:16",
            )
        point = normalized["confirmation_points"][0]
        evidence = normalized["facts"][0]["evidence_references"]
        self.assertEqual("user_confirmation", evidence[0]["source_type"])
        self.assertEqual("CONF-001", evidence[0]["confirmation_id"])
        self.assertEqual("字段是否按需求加粗？", point["question"])
        self.assertEqual("2026-08-03 17:40:16", point["resolved_at"])
        resolution_evidence = point["resolution_evidence_references"][0]
        for field in (
            "source_id", "source_type", "snapshot_path", "line_start",
            "line_end", "content_hash", "excerpt", "confirmation_id",
        ):
            self.assertEqual(evidence[0][field], resolution_evidence[field])

    def test_without_invocation_sources_formal_evidence_contract_remains_strict(self):
        requirement, risk, testcase = self.real_style_models()
        requirement["facts"][0]["evidence_references"] = []
        errors = validate_loaded_models(
            requirement, None, risk, testcase, evidence_root=ROOT, profile="formal"
        )
        self.assertTrue(any("Evidence" in error or "evidence" in error for error in errors))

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
        normalized = self.normalize(requirement, risk, testcase)
        issues = validate_testcase_model_contract(normalized[2])
        self.assertTrue(any(
            item["error_code"] == "FUZZY_EXPECTED_RESULT"
            for item in issues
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
                    sys.executable, "scripts/qa.py", "preflight",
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
        payload = json.loads(result.stderr)
        self.assertEqual(1, payload["total_error_count"])
        self.assertIn("预期必须改为可观察断言", payload["errors"][0]["message"])
        self.assertNotIn("�", result.stderr)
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
            with patch.object(
                qa_pipeline, "run_task_validation", formal
            ), self.assertRaises(BuildFailure) as raised:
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
                    build_audit_path=directory_path / "build-audit.json",
                    diagnostic_path=directory_path / "preflight-diagnostics.json",
                    generated_at="2026-07-24 10:00:00",
                )
            self.assertFalse(output.exists())
            audit = json.loads(raised.exception.audit_path.read_text(encoding="utf-8"))
            self.assertEqual(1, audit["run_count"])
            run = audit["runs"][0]
            self.assertEqual("blocked", run["status"])
            self.assertEqual("model_contract", run["event_counts"]["failed_stage"])
            self.assertEqual(0, run["event_counts"]["created_file_count"])
            self.assertEqual(0, run["event_counts"]["retry_count"])
            self.assertTrue(raised.exception.diagnostic_path.is_file())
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
                qa_pipeline, "validate_manifest_file",
                return_value=({"validation_status": "passed"}, []),
            ), patch.object(
                qa_pipeline, "update_index"
            ), patch.object(
                qa_pipeline, "render_delivery_summary",
                return_value="summary\n",
            ), patch.object(
                qa_pipeline, "validate_summary", return_value=[]
            ), patch.object(
                qa_pipeline, "run_task_validation", formal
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
                    profile="formal",
                    generated_at="2026-07-24 10:00:00",
                )
            audit = json.loads(Path(result["audit"]).read_text(encoding="utf-8"))
            self.assertEqual(1, audit["run_count"])
            self.assertEqual(1, sum(
                stage["stage"] == "validate" for stage in audit["runs"][0]["stages"]
            ))
            render = next(item for item in audit["runs"][0]["stages"] if item["stage"] == "render")
            publish = next(item for item in audit["runs"][0]["stages"] if item["stage"] == "publish")
            self.assertEqual([], render["created_files"])
            self.assertNotIn("json_patch_count", publish)
            self.assertNotIn("historical_testcase_read_count", publish)
        formal.assert_called_once()


if __name__ == "__main__":
    unittest.main()
