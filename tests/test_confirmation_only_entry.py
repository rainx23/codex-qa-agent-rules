from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURE = ROOT / "tests/fixtures/confirmation_only"
FAILURE_FIXTURE = ROOT / "tests/fixtures/failed_real_runs/stock_t0_bold_v8_confirmation_loop"
sys.path.insert(0, str(SCRIPTS))

from build_qa_artifacts import (  # noqa: E402
    BuildFailure, build_artifacts, build_confirmation_only,
)
from file_hash_utils import stable_file_content_hash  # noqa: E402


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class ConfirmationOnlyEntryTests(unittest.TestCase):
    def run_confirmation(self, directory: Path, **overrides):
        arguments = {
            "confirmation_input_path": FIXTURE / "confirmation-input.json",
            "source_files": [FIXTURE / "requirement-source.txt"],
            "output_dir": directory / "output",
            "task_id": "confirmation-entry-test",
            "run_id": "run-001",
            "generated_at": "2026-08-03T10:00:00+08:00",
        }
        arguments.update(overrides)
        return build_confirmation_only(ROOT, **arguments)

    def test_cli_creates_one_minimal_checkpoint_and_no_downstream_artifacts(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            command = [
                sys.executable, str(SCRIPTS / "build_qa_artifacts.py"),
                "confirmation-only",
                "--confirmation-input", str(FIXTURE / "confirmation-input.json"),
                "--source-file", str(FIXTURE / "requirement-source.txt"),
                "--output-dir", str(directory / "output"),
                "--task-id", "cli-confirmation-test",
                "--run-id", "cli-run-001",
                "--generated-at", "2026-08-03T10:00:00+08:00",
            ]
            result = subprocess.run(
                command, cwd=ROOT, text=True, capture_output=True, encoding="utf-8"
            )
            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual("waiting_for_confirmation", payload["status"])
            output = directory / "output"
            files = {
                path.relative_to(output).as_posix()
                for path in output.rglob("*") if path.is_file()
            }
            self.assertEqual({
                "confirmation-summary.md",
                "requirement-analysis-checkpoint.json",
                "run-state.json",
                "sources/SOURCE-001-requirement-source.txt",
            }, files)
            self.assertFalse(any(path.suffix == ".py" for path in output.rglob("*")))
            self.assertFalse((ROOT / ".qa-work/cli-confirmation-test").exists())

    def test_hash_lines_excerpt_and_source_ids_are_bound_by_script(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            self.run_confirmation(directory)
            checkpoint = load_json(directory / "output/requirement-analysis-checkpoint.json")
            source = checkpoint["source_registry"][0]
            reference = checkpoint["confirmation_points"][0]["source_reference"]
            snapshot = ROOT / source["snapshot_path"]
            self.assertEqual("SOURCE-001", source["source_id"])
            self.assertEqual("snapshot:run-001:SOURCE-001", source["source_record_id"])
            self.assertEqual(stable_file_content_hash(snapshot), source["content_hash"])
            self.assertEqual((2, 2), (reference["line_start"], reference["line_end"]))
            self.assertEqual(
                "查询范围是否包含冻结股份与未交收股份，原始需求没有说明。",
                reference["excerpt"],
            )
            self.assertEqual(source["content_hash"], reference["content_hash"])
            self.assertEqual("Asia/Shanghai", reference["captured_timezone"])

    def test_validation_failure_is_single_shot_and_checkpoint_is_not_rewritten(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            validator = Mock(return_value=["FIRST_VALIDATION_ERROR"])
            with self.assertRaisesRegex(BuildFailure, "FIRST_VALIDATION_ERROR"):
                self.run_confirmation(directory, checkpoint_validator=validator)
            checkpoint = directory / "output/requirement-analysis-checkpoint.json"
            before = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
            state = load_json(directory / "output/run-state.json")
            self.assertEqual(1, state["official_entry_invocation_count"])
            self.assertEqual(1, state["checkpoint_write_count"])
            self.assertEqual(1, state["confirmation_validation_count"])
            self.assertEqual(0, state["confirmation_render_count"])
            self.assertEqual("FIRST_VALIDATION_ERROR", state["first_error"])
            validator.assert_called_once()
            with self.assertRaisesRegex(BuildFailure, "CONFIRMATION_RUN_ALREADY_EXECUTED"):
                self.run_confirmation(directory, checkpoint_validator=validator)
            self.assertEqual(before, hashlib.sha256(checkpoint.read_bytes()).hexdigest())
            validator.assert_called_once()

    def test_success_writes_validates_and_renders_exactly_once(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            validator = Mock(return_value=[])
            renderer = Mock(return_value="confirmation summary\n")
            self.run_confirmation(
                directory,
                checkpoint_validator=validator,
                confirmation_renderer=renderer,
            )
            state = load_json(directory / "output/run-state.json")
            self.assertEqual(1, state["checkpoint_write_count"])
            self.assertEqual(1, state["confirmation_validation_count"])
            self.assertEqual(1, state["confirmation_render_count"])
            validator.assert_called_once()
            renderer.assert_called_once()

    def test_python_gate_covers_every_forbidden_business_location(self):
        guards = (
            ROOT / "temporary-python-guard.py",
            ROOT / ".qa-work/__confirmation_guard__/fix.py",
            ROOT / "qa-tasks/__confirmation_guard__/fix.py",
            ROOT / "testcases/__confirmation_guard__/fix.py",
            ROOT / "temp-sources/__confirmation_guard__/fix.py",
        )
        for guard in guards:
            with self.subTest(guard=guard.relative_to(ROOT).as_posix()):
                guard.parent.mkdir(parents=True, exist_ok=True)
                guard.write_text("raise SystemExit('must never run')\n", encoding="utf-8")
                try:
                    with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
                        with self.assertRaisesRegex(BuildFailure, "TEMPORARY_SCRIPT_CREATED"):
                            self.run_confirmation(Path(temporary))
                finally:
                    guard.unlink()
                    if guard.parent.name == "__confirmation_guard__":
                        guard.parent.rmdir()
                    try:
                        (ROOT / ".qa-work").rmdir()
                    except OSError:
                        pass

    def test_blocking_checkpoint_cannot_enter_full_builder(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            self.run_confirmation(directory)
            checkpoint = directory / "output/requirement-analysis-checkpoint.json"
            with self.assertRaisesRegex(BuildFailure, "BLOCKING_CONFIRMATION_PENDING"):
                build_artifacts(
                    ROOT,
                    requirement_path=checkpoint,
                    risk_path=directory / "must-not-exist-risk.json",
                    testcase_path=directory / "must-not-exist-testcase.json",
                    coverage_plan_path=directory / "must-not-exist-coverage.json",
                    output_dir=directory / "downstream",
                    artifact_id="must-not-generate",
                    source_id="SOURCE-001",
                    source_type="requirement",
                    source_files=[FIXTURE / "requirement-source.txt"],
                )
            self.assertFalse((directory / "downstream").exists())

    def test_checkpoint_excludes_complete_requirement_fields(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            self.run_confirmation(directory)
            checkpoint = load_json(directory / "output/requirement-analysis-checkpoint.json")
            for field in (
                "acceptance_criteria", "test_dimension_assessment", "condition_matrix",
                "risk_directions", "risks", "coverage_plan", "manifest", "evidence_bundle",
            ):
                self.assertNotIn(field, checkpoint)

    def test_failed_smoke_fixture_hashes_and_scripts_are_non_executable(self):
        inventory = load_json(FAILURE_FIXTURE / "inventory.json")
        for item in inventory["files"]:
            path = FAILURE_FIXTURE / item["fixture_path"]
            with self.subTest(path=path.name):
                self.assertEqual(item["size"], path.stat().st_size)
                self.assertEqual(item["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertFalse(any(FAILURE_FIXTURE.rglob("*.py")))

    def test_runtime_contract_prevents_history_and_unrelated_profile_loading(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        skill = (ROOT / "skills/qa-requirement-analysis/SKILL.md").read_text(encoding="utf-8")
        contract = (ROOT / "rules/templates/qa-confirmation-runtime-contract.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("qa-confirmation-runtime-contract.md", agents)
        self.assertIn("qa-confirmation-runtime-contract.md", skill)
        for forbidden in ("历史 testcases", "其他 smoke-inputs", "无关 qa-knowledge"):
            self.assertIn(forbidden, contract)
        self.assertIn("只加载一个", contract)
        self.assertIn("不得读取完整 Schema", contract)


if __name__ == "__main__":
    unittest.main()
