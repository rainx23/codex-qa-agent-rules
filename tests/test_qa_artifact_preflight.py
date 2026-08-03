from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_qa_artifacts
from build_qa_artifacts import BuildFailure, build_artifacts
from qa import run_preflight


MODELS = ROOT / "tests" / "fixtures" / "models"


class QaArtifactPreflightTests(unittest.TestCase):
    def test_valid_fixture_preflight_passes(self):
        errors = run_preflight(
            ROOT,
            MODELS / "requirement-analysis.json",
            MODELS / "risk-coverage-matrix.json",
            MODELS / "testcase-model.json",
            diff_path=MODELS / "diff-impact.json",
        )
        self.assertEqual([], errors)

    def test_preflight_failure_returns_structured_errors_and_skips_validate_task(self):
        requirement = json.loads(
            (MODELS / "requirement-analysis.json").read_text(encoding="utf-8")
        )
        requirement["condition_matrix"] = {
            "dimensions": [],
            "combination_generation": {"mode": "grouped_cross_product", "groups": []},
            "required_combinations": [{
                "combination_id": "COMB-01",
                "dimension_values": {"metric": "a"},
                "covered_by_tc_ids": [],
            }],
            "excluded_combinations": [],
            "coverage_summary": {},
        }
        requirement["condition_matrix_required"] = True
        formal = Mock(return_value=[])
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            directory = Path(directory)
            requirement_path = directory / "requirement.json"
            requirement_path.write_text(json.dumps(requirement, ensure_ascii=False), encoding="utf-8")
            output = directory / "output"
            with patch.object(
                build_qa_artifacts, "run_task_validation", formal
            ), self.assertRaises(BuildFailure):
                build_artifacts(
                    ROOT,
                    requirement_path=requirement_path,
                    diff_path=MODELS / "diff-impact.json",
                    risk_path=MODELS / "risk-coverage-matrix.json",
                    testcase_path=MODELS / "testcase-model.json",
                    output_dir=output,
                    artifact_id="QA-PREFLIGHT-FAIL",
                    source_id="REQ-001",
                    source_type="requirement",
                    source_files=[ROOT / "tests/fixtures/sources/requirement.md"],
                )
            self.assertFalse(output.exists())
        formal.assert_not_called()

    def test_normal_build_invokes_formal_validate_task_once_and_writes_truthful_audit(self):
        formal = Mock(return_value=[])
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            directory = Path(directory)
            output = directory / "output"
            index = directory / "index.md"
            index.write_text("# isolated index\n", encoding="utf-8")
            manifest_data = {"validation_status": "passed"}
            with patch.object(
                build_qa_artifacts, "validate_manifest_file",
                return_value=(manifest_data, []),
            ), patch.object(
                build_qa_artifacts, "update_index"
            ), patch.object(
                build_qa_artifacts, "render_delivery_summary",
                return_value="summary\n",
            ), patch.object(
                build_qa_artifacts, "validate_summary", return_value=[]
            ), patch.object(
                build_qa_artifacts, "run_task_validation", formal
            ):
                result = build_artifacts(
                    ROOT,
                    requirement_path=MODELS / "requirement-analysis.json",
                    diff_path=MODELS / "diff-impact.json",
                    risk_path=MODELS / "risk-coverage-matrix.json",
                    testcase_path=MODELS / "testcase-model.json",
                    output_dir=output,
                    artifact_id="QA-ONE-PASS-TEST",
                    source_id="REQ-001",
                    source_type="requirement",
                    source_files=[ROOT / "tests/fixtures/sources/requirement.md"],
                    index_path=index,
                    build_audit_path=directory / "build-audit.json",
                    profile="formal",
                    generated_at="2026-07-24 00:00:00",
                )
            audit = json.loads(Path(result["audit"]).read_text(encoding="utf-8"))
            build_audit = json.loads(
                Path(result["build_audit"]).read_text(encoding="utf-8")
            )
            self.assertEqual(1, audit["run_count"])
            self.assertEqual(1, build_audit["run_count"])
            self.assertEqual(1, audit["runs"][0]["validate_task_run_count"])
            self.assertEqual(
                1, build_audit["runs"][0]["preflight_run_count"]
            )
            self.assertEqual(
                1, build_audit["runs"][0]["validate_task_run_count"]
            )
            self.assertIn(
                "requirement_model_hash", build_audit["runs"][0]
            )
            self.assertNotIn("external_source_model_change_detected", build_audit["runs"][0])
            self.assertEqual(
                ["load", "normalize", "render", "preflight", "xmind", "validate", "publish", "archive"],
                [item["stage"] for item in audit["runs"][0]["stages"]],
            )
            publish = next(item for item in audit["runs"][0]["stages"] if item["stage"] == "publish")
            self.assertEqual(0, publish["json_patch_count"])
            self.assertEqual(0, publish["temporary_python_script_count"])
            self.assertEqual(0, publish["historical_testcase_read_count"])
            self.assertEqual(
                1, publish["markdown_file_write_count"]
            )
            self.assertFalse(any(output.rglob("*.py")))
        formal.assert_called_once()


if __name__ == "__main__":
    unittest.main()
