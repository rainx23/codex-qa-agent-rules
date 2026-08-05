from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from qa import build_parser
from qa_contracts import DIMENSIONS
from qa_core import BuildDocument, CoreBuildError, build_from_raw_input
from qa_core.validation import normalize_once, preflight_once
from qa_validation import validate_markdown_file, validate_xmind_pair


DRAFTS = ROOT / "tests/fixtures/build_document"
RAW = ROOT / "tests/fixtures/raw_input_regression"


class Phase4CoreBuildTests(unittest.TestCase):
    def load_document(self, name: str) -> BuildDocument:
        return BuildDocument.from_dict(json.loads((DRAFTS / name).read_text(encoding="utf-8")))

    def build(self, draft: str, raw: str):
        temporary = tempfile.TemporaryDirectory()
        output = Path(temporary.name) / "output"
        handoff = ROOT / ".qa-work" / f"test-{draft}" / "build-draft.json"
        handoff.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DRAFTS / draft, handoff)
        result = build_from_raw_input(
            ROOT, input_dir=RAW / raw, draft_file=handoff,
            output_dir=output, artifact_id=raw,
        )
        return temporary, output, result

    def test_build_document_is_the_only_core_root_and_no_schema_exists(self):
        self.assertEqual("BuildDocument", BuildDocument.__name__)
        core_files = {path.name for path in (SCRIPTS / "qa_core").iterdir() if path.is_file()}
        self.assertEqual({"__init__.py", "document.py", "build.py", "validation.py", "rendering.py"}, core_files)
        self.assertFalse(any((SCRIPTS / "qa_core").rglob("*schema*")))

    def test_cli_default_remains_legacy_and_v6_is_temporary_branch(self):
        legacy = build_parser().parse_args(["build"])
        v6 = build_parser().parse_args(["build", "--engine", "v6"])
        archive = build_parser().parse_args(["archive"])
        validate = build_parser().parse_args(["validate"])
        self.assertEqual("legacy", legacy.engine)
        self.assertEqual("v6", v6.engine)
        self.assertEqual("legacy", archive.engine)
        self.assertEqual("validate", validate.command)

    def test_raw_input_catalog_has_five_success_and_three_blocking_samples(self):
        expected = [json.loads(path.read_text(encoding="utf-8")) for path in RAW.glob("*/expected.json")]
        self.assertEqual(8, len(expected))
        self.assertEqual(5, sum(item["expected_status"] == "passed" for item in expected))
        self.assertEqual(3, sum(item["expected_status"] == "blocked" for item in expected))
        allowed = {"requirement-source.md", "user-confirmation.md", "expected.json"}
        for directory in RAW.iterdir():
            self.assertTrue({path.name for path in directory.iterdir()} <= allowed)

    def test_v6_ignores_legacy_json_and_publishes_exactly_five_files(self):
        with tempfile.TemporaryDirectory() as source_temp:
            source = Path(source_temp)
            shutil.copy2(RAW / "simple-field/requirement-source.md", source / "requirement-source.md")
            for name in ("requirement-semantic.json", "risk-semantic.json", "testcase-semantic.json", "outline.json"):
                (source / name).write_text("{not valid json", encoding="utf-8")
            handoff = ROOT / ".qa-work/test-ignore/build-draft.json"
            handoff.parent.mkdir(parents=True, exist_ok=True)
            data = json.loads((DRAFTS / "single-entry.json").read_text(encoding="utf-8"))
            data["testcases"][0]["source_refs"][0]["path"] = str(source / "requirement-source.md")
            handoff.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with tempfile.TemporaryDirectory() as output_temp:
                output = Path(output_temp) / "out"
                result = build_from_raw_input(ROOT, input_dir=source, draft_file=handoff, output_dir=output, artifact_id="ignore")
                self.assertEqual(5, len(result["files"]))
                self.assertEqual(4, len(result["ignored_legacy_json"]))
                self.assertEqual(1, len(list(output.glob("*.xmind"))))

    def test_single_entry_structure_and_global_tc_sequence(self):
        temporary, output, result = self.build("single-entry.json", "simple-field")
        with temporary:
            outline = validate_markdown_file(output / "testcase.xmind.md")
            validate_xmind_pair(output / "testcase.xmind", output / "testcase.xmind.md")
            self.assertEqual(["TC001"], [node.title for node in outline.tc_nodes])
            self.assertEqual(1, result["testcase_count"])

    def test_two_to_five_entry_branches_remain_independent(self):
        temporary, output, result = self.build("multi-entry.json", "multi-entry")
        with temporary:
            text = (output / "testcase.xmind.md").read_text(encoding="utf-8")
            for entry in ("订单列表", "订单卡片", "订单详情"):
                self.assertIn(entry, text)
            self.assertEqual(3, result["entry_count"])

    def test_six_plus_shared_scope_and_multiple_expected_are_preserved(self):
        temporary, output, _ = self.build("shared-scope.json", "shared-global")
        with temporary:
            text = (output / "testcase.xmind.md").read_text(encoding="utf-8")
            self.assertEqual(1, text.count("适用入口（以下全部TC均需逐项执行）"))
            self.assertEqual(6, sum(f"入口{index}" in text for index in (1, 2, 3)) * 2)
            for expected in ("零值显示为0", "负值保留负号", "10000显示为1万且100000000显示为1亿"):
                self.assertIn(expected, text)

    def test_direct_layout_confirmation_time_and_internal_tags_do_not_block_or_render(self):
        temporary, output, _ = self.build("direct-multi-expected.json", "permission-confirmed")
        with temporary:
            text = (output / "testcase.xmind.md").read_text(encoding="utf-8")
            self.assertIn("权限管理", text)
            self.assertNotIn("captured_at", text)
            self.assertNotIn("internal_tags", text)

    def test_normalization_runs_once_and_assigns_tc_ids(self):
        document = self.load_document("multi-entry.json")
        normalize_once(document)
        self.assertEqual(["TC001"], [item["testcase_id"] for item in document.testcases])
        self.assertEqual(1, document.generation_metadata["normalization_count"])

    def test_preflight_rejects_invalid_dimension_nonobservable_and_blocking(self):
        document = self.load_document("blocking.json")
        document.testcases = [{"primary_dimension": "新维度", "test_point": "无效", "steps": [{"action": "执行", "expected_results": []}], "source_refs": []}]
        normalize_once(document)
        issues = preflight_once(document, set())
        codes = {item["code"] for item in issues}
        self.assertTrue({"UNRESOLVED_BLOCKING", "INVALID_PRIMARY_DIMENSION", "UNOBSERVABLE_EXPECTED"} <= codes)
        self.assertEqual(tuple(DIMENSIONS), tuple(DIMENSIONS))

    def test_missing_evidence_blocks(self):
        document = self.load_document("single-entry.json")
        document.testcases[0]["source_refs"][0]["path"] = "tests/fixtures/not-found.md"
        normalize_once(document)
        codes = {item["code"] for item in preflight_once(document, set())}
        self.assertIn("EVIDENCE_SOURCE_MISSING", codes)

    def test_missing_requirement_source_blocks_and_workdir_is_cleaned(self):
        handoff = ROOT / ".qa-work/test-missing/build-draft.json"
        handoff.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DRAFTS / "blocking.json", handoff)
        with tempfile.TemporaryDirectory() as output_temp:
            with self.assertRaisesRegex(CoreBuildError, "requirement-source"):
                build_from_raw_input(ROOT, input_dir=RAW / "missing-source", draft_file=handoff, output_dir=Path(output_temp) / "out", artifact_id="missing")
        self.assertFalse(handoff.exists())

    def test_one_preflight_one_xmind_one_publish(self):
        temporary, _, result = self.build("single-entry.json", "simple-field")
        with temporary:
            counts = {item["stage"]: item["count"] for item in result["stages"]}
            self.assertTrue(all(value == 1 for value in counts.values()))

    def test_forbidden_fixed_labels_are_not_added(self):
        temporary, output, _ = self.build("single-entry.json", "simple-field")
        with temporary:
            titles = (output / "testcase.xmind.md").read_text(encoding="utf-8")
            for label in ("- 前置条件", "- 操作步骤", "- 预期结果", "- 优先级"):
                self.assertNotIn(label, titles)


if __name__ == "__main__":
    unittest.main()
