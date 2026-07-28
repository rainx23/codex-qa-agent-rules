from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build_qa_artifacts import (
    BuildFailure, build_artifacts, re_safe_slug, resolve_profile,
)
from qa_contracts import validate_requirement_model
from qa_validation import (
    navigation_details_from_xmind,
    validate_markdown_file,
    validate_xmind_archive,
)
from validate_delivery_summary import validate_summary
from validate_manifest import validate_manifest_file


REAL_STYLE = ROOT / "tests" / "fixtures" / "one_pass_real_style"
SOURCES = [REAL_STYLE / "source.md", REAL_STYLE / "user-confirmation.md"]


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _business_model(value):
    value = copy.deepcopy(value)

    def visit(item):
        if isinstance(item, dict):
            item.pop("source_path", None)
            item.pop("snapshot_path", None)
            item.pop("source_reference", None)
            for child in item.values():
                visit(child)
        elif isinstance(item, list):
            for child in item:
                visit(child)

    visit(value)
    return value


class RealComplexityProfileE2ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(dir=ROOT)
        cls.directory = Path(cls.temporary.name)
        cls.index = cls.directory / "index.md"
        cls.index.write_text(
            (ROOT / "testcases" / "index.md").read_text(encoding="utf-8-sig"),
            encoding="utf-8",
        )
        common = {
            "root": ROOT,
            "requirement_path": REAL_STYLE / "requirement-semantic.json",
            "risk_path": REAL_STYLE / "risk-environment-shared-scope-semantic.json",
            "testcase_path": REAL_STYLE / "testcase-environment-shared-scope-semantic.json",
            "source_id": ["REQ-SOURCE", "CONF-SOURCE"],
            "source_type": "requirement",
            "source_files": SOURCES,
            "generated_at": "2026-07-28 12:00:00",
        }
        cls.local = build_artifacts(
            **common,
            output_dir=cls.directory / "local",
            artifact_id="PHASE3-REAL-COMPLEXITY-LOCAL",
            build_audit_path=cls.directory / "local-build-audit.json",
            profile="local",
        )
        cls.formal = build_artifacts(
            **common,
            output_dir=cls.directory / "formal",
            artifact_id="PHASE3-REAL-COMPLEXITY-FORMAL",
            build_audit_path=cls.directory / "formal-build-audit.json",
            index_path=cls.index,
            profile="formal",
        )
        cls.local_audit = _read_json(Path(cls.local["build_audit"]))["runs"][-1]
        cls.formal_audit = _read_json(Path(cls.formal["build_audit"]))["runs"][-1]

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def assert_one_pass(self, run: dict, *, formal: bool):
        counts = run["event_counts"]
        expected = {
            "build_invocation_count": 1,
            "preflight_count": 1,
            "validate_task_count": 1,
            "requirement_model_read_count": 1,
            "requirement_model_write_count": 1,
            "risk_matrix_read_count": 1,
            "risk_matrix_write_count": 1,
            "testcase_model_read_count": 1,
            "testcase_model_write_count": 1,
            "markdown_write_count": 1,
            "markdown_parse_count": 1,
            "xmind_generation_count": 1,
            "temporary_python_script_count": 0,
            "json_patch_count": 0,
            "replace_in_file_count": 0,
            "formal_model_patch_count": 0,
            "automatic_retry_count": 0,
        }
        for field, value in expected.items():
            self.assertEqual(value, counts[field], field)
        self.assertEqual(1 if formal else 0, counts["manifest_generation_count"])
        self.assertEqual(1 if formal else 0, counts["index_update_count"])
        self.assertEqual(1 if formal else 0, counts["pipeline_audit_run_count"])
        self.assertIsNone(counts["first_failure_stage"])
        self.assertGreater(counts["total_duration_ms"], 0)

    def test_01_prompt_routes_are_end_to_end_stable(self):
        for request in (
            "根据指定路径分析需求并编写测试用例",
            "生成完整测试用例",
            "生成并校验 XMind",
            "生成正式 XMind 产物",
        ):
            self.assertEqual("local", resolve_profile(request), request)
        for request in (
            "使用 formal 模式",
            "执行正式归档",
            "生成 Manifest",
            "更新 Index",
            "生成 Evidence Bundle",
            "执行完整归档 Audit",
        ):
            self.assertEqual("formal", resolve_profile(request), request)

    def test_02_local_one_pass_counts_and_whitelist(self):
        self.assert_one_pass(self.local_audit, formal=False)
        output = self.directory / "local"
        names = {path.name for path in output.iterdir()}
        self.assertNotIn("manifest.json", names)
        self.assertNotIn("delivery-summary.md", names)
        self.assertNotIn("evidence", names)
        self.assertEqual(1, len(list(output.glob("*.xmind"))))
        self.assertFalse((ROOT / ".qa-work/phase3-real-complexity-local").exists())

    def test_03_formal_one_pass_counts_and_archive_outputs(self):
        self.assert_one_pass(self.formal_audit, formal=True)
        output = self.directory / "formal"
        self.assertTrue((output / "manifest.json").is_file())
        self.assertTrue((output / "delivery-summary.md").is_file())
        self.assertTrue((output / "pipeline-audit.json").is_file())
        self.assertEqual(2, len(list((output / "evidence").iterdir())))
        self.assertEqual(1, len(list(output.glob("*.xmind"))))
        self.assertFalse((ROOT / ".qa-work/phase3-real-complexity-formal").exists())

    def test_04_local_and_formal_share_core_models_and_navigation(self):
        for name in (
            "requirement-analysis.json",
            "risk-coverage-matrix.json",
            "testcase-model.json",
        ):
            self.assertEqual(
                _business_model(_read_json(self.directory / "local" / name)),
                _business_model(_read_json(self.directory / "formal" / name)),
                name,
            )
        local_md = next((self.directory / "local").glob("*.xmind.md"))
        formal_md = next((self.directory / "formal").glob("*.xmind.md"))
        self.assertEqual(
            local_md.read_text(encoding="utf-8"),
            formal_md.read_text(encoding="utf-8"),
        )
        local_xmind = next((self.directory / "local").glob("*.xmind"))
        formal_xmind = next((self.directory / "formal").glob("*.xmind"))
        self.assertEqual(
            validate_xmind_archive(local_xmind)["tree"],
            validate_xmind_archive(formal_xmind)["tree"],
        )
        self.assertEqual(
            navigation_details_from_xmind(local_xmind),
            navigation_details_from_xmind(formal_xmind),
        )

    def test_05_tc_order_scope_confirmation_and_validators_pass(self):
        for profile in ("local", "formal"):
            output = self.directory / profile
            markdown = next(output.glob("*.xmind.md"))
            xmind = next(output.glob("*.xmind"))
            outline = validate_markdown_file(markdown)
            restored = navigation_details_from_xmind(xmind)
            self.assertEqual(
                [f"TC{index:03d}" for index in range(1, len(outline.tc_nodes) + 1)],
                restored["tc_order"],
            )
            self.assertEqual(
                "SCOPE-001-G001",
                restored["shared_entry_scope"]["groups"][0]["group_id"],
            )
            requirement = _read_json(output / "requirement-analysis.json")
            self.assertEqual([], requirement["confirmation_points"])
            self.assertEqual([], validate_requirement_model(requirement, evidence_root=ROOT))
        manifest = self.directory / "formal" / "manifest.json"
        self.assertEqual([], validate_manifest_file(manifest)[1])
        self.assertEqual(
            [],
            validate_summary(
                (self.directory / "formal" / "delivery-summary.md").read_text(
                    encoding="utf-8"
                ),
                manifest,
            ),
        )

    def test_06_formal_manifest_index_and_source_registry_are_consistent(self):
        manifest = _read_json(self.directory / "formal" / "manifest.json")
        self.assertTrue(manifest["xmind_path"].endswith(".xmind"))
        self.assertIn(manifest["artifact_id"], self.index.read_text(encoding="utf-8"))
        requirement = _read_json(self.directory / "formal" / "requirement-analysis.json")
        self.assertEqual(
            ["REQ-SOURCE", "CONF-SOURCE"],
            [item["source_id"] for item in requirement["source_registry"]],
        )
        self.assertTrue(
            all(item.get("snapshot_path") for item in requirement["source_registry"])
        )


class FailureInjectionE2ETests(unittest.TestCase):
    def test_all_stages_fail_fast_and_leave_no_workdir_or_success_summary(self):
        stages = (
            "requirement",
            "risk",
            "testcase",
            "normalizer",
            "markdown",
            "xmind",
            "preflight",
            "validate_task",
            "formal_manifest",
            "formal_index_audit",
        )
        for stage in stages:
            with self.subTest(stage=stage), tempfile.TemporaryDirectory(dir=ROOT) as temporary:
                directory = Path(temporary)
                index = directory / "index.md"
                index.write_text("unchanged\n", encoding="utf-8")
                artifact_id = f"PHASE3-INJECT-{stage}"

                def inject(current: str, target: str = stage):
                    if current == target:
                        raise RuntimeError(f"injected {target}")

                with self.assertRaisesRegex(BuildFailure, "injected failure"):
                    build_artifacts(
                        ROOT,
                        requirement_path=REAL_STYLE / "requirement-semantic.json",
                        risk_path=REAL_STYLE / "risk-environment-shared-scope-semantic.json",
                        testcase_path=REAL_STYLE / "testcase-environment-shared-scope-semantic.json",
                        output_dir=directory / "output",
                        artifact_id=artifact_id,
                        source_id=["REQ-SOURCE", "CONF-SOURCE"],
                        source_type="requirement",
                        source_files=SOURCES,
                        generated_at="2026-07-28 12:00:00",
                        profile=(
                            "formal"
                            if stage in {"formal_manifest", "formal_index_audit"}
                            else "local"
                        ),
                        index_path=index,
                        build_audit_path=directory / "build-audit.json",
                        formal_validator=Mock(return_value=[]),
                        failure_injector=inject,
                    )
                self.assertFalse((directory / "output").exists())
                self.assertEqual("unchanged\n", index.read_text(encoding="utf-8"))
                self.assertFalse(
                    (ROOT / ".qa-work" / re_safe_slug(artifact_id)).exists()
                )
                self.assertFalse((directory / "output/delivery-summary.md").exists())
                run = _read_json(directory / "build-audit.json")["runs"][-1]
                counts = run["event_counts"]
                self.assertEqual(stage, run["failed_stage"])
                self.assertEqual(stage, counts["first_failure_stage"])
                self.assertEqual(1, counts["build_invocation_count"])
                self.assertEqual(0, counts["automatic_retry_count"])
                self.assertEqual(0, counts["json_patch_count"])
                self.assertEqual(0, counts["replace_in_file_count"])
                self.assertEqual(0, counts["formal_model_patch_count"])
                self.assertEqual([], counts["created_files"])


if __name__ == "__main__":
    unittest.main()
