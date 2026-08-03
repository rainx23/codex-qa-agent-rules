from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build_qa_artifacts import BuildFailure, build_artifacts
from qa_artifact_builder import build_models, render_evidence_traceability
from qa_workflow import render_chat_confirmation_questions


FIXTURES = ROOT / "tests" / "fixtures" / "one_pass_real_style"


class ChatConfirmationTests(unittest.TestCase):
    def test_blockers_are_rendered_once_without_creating_files(self):
        points = [
            {"confirmation_id": "CONF-001", "severity": "blocking", "status": "pending", "question": "核心入口是什么？"},
            {"confirmation_id": "CONF-002", "severity": "blocking", "status": "pending", "question": "失败时如何提示？"},
            {"confirmation_id": "CONF-003", "severity": "suggested", "status": "pending", "question": "主题色是否沿用设计系统？"},
        ]
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            before = list(directory.iterdir())
            rendered = render_chat_confirmation_questions(points)
            self.assertEqual(before, list(directory.iterdir()))
        self.assertIn("CONF-001", rendered)
        self.assertIn("CONF-002", rendered)
        self.assertIn("建议确认项（不阻塞生成）", rendered)
        self.assertLess(rendered.index("CONF-001"), rendered.index("CONF-002"))

    def test_default_route_has_no_state_machine_or_identifiers(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        skill = (ROOT / "skills/qa-requirement-analysis/SKILL.md").read_text(encoding="utf-8")
        contract = (ROOT / "rules/templates/qa-generation-runtime-contract.md").read_text(encoding="utf-8")
        for text in (agents, skill, contract):
            self.assertNotIn("confirmation_only", text)
            self.assertNotIn("auto_resume", text)
            self.assertNotIn("task_id", text)
            self.assertNotIn("run_id", text)
            self.assertNotIn("qa-tasks", text)
        self.assertIn("不创建任何文件", agents)
        self.assertIn("只完整读取", skill)
        self.assertIn("禁止扫描历史 testcases", contract)

    def test_cli_does_not_require_task_run_or_resume(self):
        completed = subprocess.run(
            [sys.executable, "scripts/build_qa_artifacts.py", "--help"],
            cwd=ROOT, check=False, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(0, completed.returncode, completed.stderr)
        for marker in ("--task-id", "--run-id", "confirmation-only", "resume", "apply-confirmation"):
            self.assertNotIn(marker, completed.stdout)
        self.assertIn("普通用户无需提供", completed.stdout)


class UserConfirmationEvidenceTests(unittest.TestCase):
    def test_cli_writes_deterministic_user_confirmation_markdown(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary) / "user-confirmation.md"
            record = json.dumps({
                "confirmation_id": "CONF-001",
                "question": "核心入口是什么？",
                "user_answer": "主列表和详情弹窗都要覆盖",
                "normalized_conclusion": "主列表与详情弹窗为两个真实入口",
            }, ensure_ascii=False)
            completed = subprocess.run(
                [sys.executable, "scripts/record_user_confirmation.py", "--output", str(output), "--record-json", record, "--captured-at", "2026-08-03T10:00:00+08:00"],
                cwd=ROOT, check=False, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(0, completed.returncode, completed.stderr)
            text = output.read_text(encoding="utf-8")
            for marker in ("CONF-001", "核心入口是什么？", "主列表和详情弹窗都要覆盖", "主列表与详情弹窗为两个真实入口", "2026-08-03T10:00:00+08:00", "source_type: user_confirmation"):
                self.assertIn(marker, text)
            self.assertFalse((Path(temporary) / "qa-tasks").exists())
            second = subprocess.run(
                [sys.executable, "scripts/record_user_confirmation.py", "--output", str(output), "--record-json", record],
                cwd=ROOT, check=False, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(0, second.returncode)

    def test_confirmation_source_is_normalized_and_traces_fact_risk_tc(self):
        load = lambda name: json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        requirement = load("requirement-semantic.json")
        fact = requirement["facts"][0]
        fact["source_type"] = "user_confirmation"
        fact["source_reference"] = "CONF-SOURCE"
        reference = fact["evidence_references"][0]
        reference.update({
            "source_type": "user_confirmation",
            "source_path": "tests/fixtures/one_pass_real_style/user-confirmation.md",
            "source_record_id": "CONF-SOURCE",
            "line_start": 1,
            "line_end": 1,
            "content_hash": None,
            "excerpt": "由构建器重建",
        })
        models = build_models(
            requirement,
            load("risk-semantic.json"),
            load("testcase-semantic.json"),
            evidence_root=ROOT,
            source_files=[
                "tests/fixtures/one_pass_real_style/source.md",
                "tests/fixtures/one_pass_real_style/user-confirmation.md",
            ],
            source_ids=["REQ-SOURCE", "CONF-SOURCE"],
            generated_at="2026-08-03 10:00:00",
            output_dir=ROOT / "testcases" / "unused-test-output",
            profile="local",
        )
        normalized = models.requirement["facts"][0]["evidence_references"][0]
        self.assertEqual("user_confirmation", normalized["source_type"])
        self.assertEqual("CONF-SOURCE", normalized["source_id"])
        self.assertRegex(normalized["content_hash"], r"^sha256:[0-9a-f]{64}$")
        self.assertEqual("# 用户确认记录", normalized["excerpt"])
        traceability = render_evidence_traceability(models)
        self.assertIn("user_confirmation:CONF-SOURCE", traceability)
        self.assertRegex(traceability, r"\| FACT-\d{3} .*\| RISK-\d{3} \| TC\d{3} \| 已覆盖 \|")


class SimplifiedBuilderTests(unittest.TestCase):
    def _build(self, directory: Path, **overrides):
        values = {
            "root": ROOT,
            "requirement_path": FIXTURES / "requirement-semantic.json",
            "risk_path": FIXTURES / "risk-semantic.json",
            "testcase_path": FIXTURES / "testcase-semantic.json",
            "output_dir": directory / "output",
            "artifact_id": "SIMPLIFIED-DAILY",
            "source_id": None,
            "source_type": "requirement",
            "source_files": [FIXTURES / "source.md", FIXTURES / "user-confirmation.md"],
            "build_audit_path": directory / "build-audit.json",
            "generated_at": "2026-08-03 10:00:00",
            "profile": "local",
        }
        values.update(overrides)
        return build_artifacts(**values)

    def test_local_delivers_five_files_and_runs_each_stage_once(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            result = self._build(directory)
            output = directory / "output"
            self.assertEqual({
                "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
                "evidence-traceability.md", "generation-report.md",
            }, {path.name for path in output.iterdir()})
            self.assertEqual(1, len(list(output.glob("*.xmind"))))
            self.assertFalse((output / "manifest.json").exists())
            self.assertFalse((output / "evidence").exists())
            self.assertFalse((output / "qa-tasks").exists())
            audit = json.loads(Path(result["build_audit"]).read_text(encoding="utf-8"))["runs"][0]
            counts = audit["event_counts"]
            for field in (
                "requirement_model_read_count", "requirement_model_write_count",
                "risk_matrix_read_count", "risk_matrix_write_count",
                "testcase_model_read_count", "testcase_model_write_count",
                "deterministic_normalization_count", "preflight_count",
                "analysis_report_write_count", "markdown_write_count",
                "xmind_generation_count", "validate_task_count",
                "evidence_traceability_write_count", "generation_report_write_count",
            ):
                self.assertEqual(1, counts[field], field)
            self.assertEqual(0, counts["automatic_retry_count"])
            traceability = (output / "evidence-traceability.md").read_text(encoding="utf-8")
            self.assertIn("Fact ID", traceability)
            self.assertIn("Risk ID", traceability)
            self.assertIn("Testcase ID", traceability)
            report = (output / "generation-report.md").read_text(encoding="utf-8")
            for marker in ("用例数量", "优先级统计", "入口覆盖", "风险覆盖", "Preflight 结果", "XMind 校验结果", "最终文件清单"):
                self.assertIn(marker, report)

    def test_ambiguous_multi_entry_step_is_rejected_before_publish(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            testcase = json.loads((FIXTURES / "testcase-semantic.json").read_text(encoding="utf-8"))
            testcase["cases"][0]["common_entry"] = "进入主列表/详情弹窗"
            testcase_path = directory / "testcase.json"
            testcase_path.write_text(json.dumps(testcase, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(BuildFailure) as failure:
                self._build(directory, testcase_path=testcase_path, build_audit_path=None)
            self.assertTrue(any(item.get("error_code") == "AMBIGUOUS_MULTI_ENTRY_STEP" for item in failure.exception.issues))
            self.assertFalse((directory / "output").exists())

    def test_new_python_in_qa_work_fails_and_is_removed(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            prohibited = ROOT / ".qa-work" / "simplified-gate-test" / "fix_requirement.py"

            def inject(stage: str) -> None:
                if stage == "preflight":
                    prohibited.parent.mkdir(parents=True, exist_ok=True)
                    prohibited.write_text("raise SystemExit(1)\n", encoding="utf-8")

            try:
                with self.assertRaisesRegex(BuildFailure, "TEMPORARY_SCRIPT_CREATED"):
                    self._build(directory, failure_injector=inject, build_audit_path=None)
                self.assertFalse(prohibited.exists())
                self.assertFalse((directory / "output").exists())
            finally:
                try:
                    prohibited.parent.rmdir()
                except OSError:
                    pass

    def test_validation_failure_has_no_success_report_or_retry_artifacts(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)

            def fail_validation(*args, **kwargs):
                return ["forced validator error"]

            with self.assertRaises(BuildFailure):
                self._build(directory, formal_validator=fail_validation, build_audit_path=None)
            self.assertFalse((directory / "output").exists())
            self.assertFalse(any(directory.rglob("generation-report.md")))
            self.assertFalse(any(directory.rglob("*diagnostics-0002*")))


if __name__ == "__main__":
    unittest.main()
