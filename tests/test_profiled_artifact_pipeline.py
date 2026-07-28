from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build_qa_artifacts
import validate_task
from validate_delivery_summary import validate_summary
from build_qa_artifacts import (
    BuildFailure,
    _formal_validation_results,
    _validate_output_profile,
    build_artifacts,
    resolve_profile,
)


MODELS = ROOT / "tests/fixtures/models"
SOURCE = ROOT / "tests/fixtures/sources/requirement.md"


class ProfileRoutingTests(unittest.TestCase):
    def test_ordinary_requests_default_to_local(self):
        for request in (
            "分析需求并编写测试用例",
            "生成完整测试用例",
            "生成并校验 XMind",
            "生成正式 XMind 产物",
        ):
            with self.subTest(request=request):
                self.assertEqual("local", resolve_profile(request))

    def test_only_explicit_archive_request_routes_formal(self):
        for request in (
            "请执行正式归档",
            "使用 formal 模式",
            "生成 Manifest",
            "更新 testcases/index.md",
            "生成 Evidence Bundle",
            "执行完整归档 Audit",
        ):
            with self.subTest(request=request):
                self.assertEqual("formal", resolve_profile(request))


class ProfiledBuildTests(unittest.TestCase):
    def _build(
        self,
        directory: Path,
        *,
        artifact_id: str,
        profile: str = "local",
        formal_validator=build_qa_artifacts.run_task_validation,
    ):
        return build_artifacts(
            ROOT,
            requirement_path=MODELS / "requirement-analysis.json",
            diff_path=MODELS / "diff-impact.json",
            risk_path=MODELS / "risk-coverage-matrix.json",
            testcase_path=MODELS / "testcase-model.json",
            output_dir=directory / "output",
            artifact_id=artifact_id,
            source_id="REQ-001",
            source_type="requirement",
            source_files=[SOURCE],
            index_path=directory / "index.md",
            build_audit_path=directory / "build-audit.json",
            generated_at="2026-07-27 00:00:00",
            profile=profile,
            formal_validator=formal_validator,
        )

    def test_local_outputs_only_core_artifacts_and_does_not_touch_index(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            index = directory / "index.md"
            index.write_text("unchanged\n", encoding="utf-8")
            with patch.object(build_qa_artifacts, "update_index") as update, patch.object(
                build_qa_artifacts, "render_delivery_summary"
            ) as render_summary:
                result = self._build(
                    directory,
                    artifact_id="QA-PROFILE-LOCAL-SUCCESS",
                )
            names = {
                path.name
                for path in (directory / "output").iterdir()
                if path.is_file()
            }
            self.assertEqual("local", result["profile"])
            self.assertEqual(
                {
                    "requirement-analysis.json",
                    "diff-impact.json",
                    "risk-coverage-matrix.json",
                    "testcase-model.json",
                    "requirement-analysis.md",
                    "qa-profile-local-success.xmind.md",
                    "qa-profile-local-success.xmind",
                },
                names,
            )
            self.assertFalse((directory / "output/evidence").exists())
            self.assertEqual("unchanged\n", index.read_text(encoding="utf-8"))
            update.assert_not_called()
            render_summary.assert_not_called()
            self.assertFalse((ROOT / ".qa-work/qa-profile-local-success").exists())
            validation = subprocess.run(
                [
                    sys.executable,
                    "scripts/validate_task.py",
                    "--profile", "local",
                    "--requirement", result["paths"]["requirement"],
                    "--diff", result["paths"]["diff"],
                    "--risk", result["paths"]["risk"],
                    "--testcase", result["paths"]["testcase"],
                    "--report", result["paths"]["report"],
                    "--xmind-markdown", result["paths"]["markdown"],
                    "--xmind", result["paths"]["xmind"],
                ],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(
                0, validation.returncode, validation.stdout + validation.stderr
            )
            self.assertIn("SUMMARY profile=local passed=1", validation.stdout)

    def test_formal_adds_archive_artifacts_without_second_xmind(self):
        validator = Mock(return_value=[])
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            (directory / "index.md").write_text("unchanged\n", encoding="utf-8")
            with patch.object(build_qa_artifacts, "update_index"), patch.object(
                build_qa_artifacts,
                "render_delivery_summary",
                return_value="summary\n",
            ), patch.object(build_qa_artifacts, "validate_summary", return_value=[]):
                result = self._build(
                    directory,
                    artifact_id="QA-PROFILE-FORMAL-SUCCESS",
                    profile="formal",
                    formal_validator=validator,
                )
            output = directory / "output"
            self.assertEqual("formal", result["profile"])
            self.assertTrue((output / "manifest.json").is_file())
            self.assertTrue((output / "delivery-summary.md").is_file())
            self.assertTrue((output / "pipeline-audit.json").is_file())
            self.assertTrue((output / "evidence").is_dir())
            self.assertEqual(1, len(list(output.glob("*.xmind"))))
            validator.assert_called_once()
            self.assertFalse((ROOT / ".qa-work/qa-profile-formal-success").exists())

    def test_validator_failure_is_fail_fast_and_writes_no_success_summary(self):
        validator = Mock(return_value=["validator failed"])
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            index = directory / "index.md"
            index.write_text("unchanged\n", encoding="utf-8")
            with patch.object(build_qa_artifacts, "update_index"), patch.object(
                build_qa_artifacts, "render_delivery_summary"
            ) as render_summary:
                with self.assertRaisesRegex(BuildFailure, "validate_task 失败"):
                    self._build(
                        directory,
                        artifact_id="QA-PROFILE-FORMAL-FAIL",
                        profile="formal",
                        formal_validator=validator,
                    )
            self.assertFalse((directory / "output").exists())
            self.assertEqual("unchanged\n", index.read_text(encoding="utf-8"))
            render_summary.assert_not_called()
            self.assertFalse((ROOT / ".qa-work/qa-profile-formal-fail").exists())

    def test_summary_results_are_derived_from_validation_records(self):
        results = _formal_validation_results(
            [{"stage": "git_diff_check", "status": "failed"}],
            preflight_passed=True,
            manifest_passed=True,
            index_passed=True,
        )
        self.assertEqual("通过", results["Requirement Model"])
        self.assertEqual("失败", results["git diff --check"])

    def test_output_guard_rejects_python_and_duplicate_xmind(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary)
            xmind = output / "case.xmind"
            xmind.write_bytes(b"xmind")
            paths = {"xmind": xmind}
            script = output / "run_build.py"
            script.write_text("pass\n", encoding="utf-8")
            with self.assertRaisesRegex(BuildFailure, "TEMPORARY_SCRIPT_CREATED"):
                _validate_output_profile(output, "local", paths)
            script.unlink()
            (output / "case_workbook.xmind").write_bytes(b"xmind")
            with self.assertRaisesRegex(BuildFailure, "DUPLICATE_XMIND_ARTIFACT"):
                _validate_output_profile(output, "local", paths)
            (output / "case_workbook.xmind").unlink()
            (output / "manifest.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(
                BuildFailure, "OUTPUT_FILE_NOT_ALLOWED_FOR_PROFILE"
            ):
                _validate_output_profile(output, "local", paths)

    def test_formal_validate_task_stops_after_first_validator_error(self):
        records: list[dict] = []
        with patch.object(
            validate_task,
            "validate_manifest_file",
            return_value=({}, ["manifest invalid"]),
        ), patch.object(validate_task, "validate_current_index_entry") as index_check, patch.object(
            validate_task, "_run_command"
        ) as command:
            errors = validate_task.run_task_validation(
                Path("manifest.json"),
                Path("index.md"),
                ["tests.test_example"],
                records,
            )
        self.assertEqual(["manifest invalid"], errors)
        self.assertEqual(["validate_manifest_bundle"], [item["stage"] for item in records])
        index_check.assert_not_called()
        command.assert_not_called()


class CoveragePlanCliTests(unittest.TestCase):
    def test_array_root_coverage_plan_is_accepted_by_cli(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            coverage = directory / "coverage.json"
            coverage.write_text("[]\n", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    "scripts/preflight_qa_artifacts.py",
                    "--requirement", str(MODELS / "requirement-analysis.json"),
                    "--diff", str(MODELS / "diff-impact.json"),
                    "--risk", str(MODELS / "risk-coverage-matrix.json"),
                    "--testcase", str(MODELS / "testcase-model.json"),
                    "--coverage-plan", str(coverage),
                ],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn('"status": "passed"', result.stdout)


class SummaryTruthTests(unittest.TestCase):
    def _summary(self, status: str, result_line: str) -> str:
        return "\n".join(
            [
                "## 处理结果",
                f"validation_status：{status}",
                "sql_status：不适用",
                "## 待确认点",
                "- 无",
                "## 主要交付文件",
                "- 未生成",
                "## 追踪和校验文件",
                "- 未生成",
                "## 测试维度覆盖",
                "- 不适用",
                "## 校验结果",
                result_line,
                "## 未执行事项",
                "- 未执行",
            ]
        )

    def test_false_success_and_status_mismatch_have_stable_codes(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            manifest = Path(temporary) / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "validation_status": "failed",
                        "analysis_model_paths": [],
                        "testcase_model_path": None,
                        "draft_testcase_model_path": None,
                        "xmind_md_path": None,
                        "draft_xmind_md_path": None,
                        "xmind_path": None,
                    }
                ),
                encoding="utf-8",
            )
            false_success = validate_summary(
                self._summary("failed", "- 全部通过"), manifest
            )
            mismatch = validate_summary(
                self._summary("passed", "- Manifest：失败"), manifest
            )
        self.assertTrue(any("FALSE_SUCCESS_SUMMARY" in item for item in false_success))
        self.assertTrue(
            any("VALIDATION_STATUS_MISMATCH" in item for item in mismatch)
        )


if __name__ == "__main__":
    unittest.main()
