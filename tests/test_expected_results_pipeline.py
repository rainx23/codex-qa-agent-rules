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

from build_qa_artifacts import BuildFailure, build_artifacts
from md_to_xmind import convert_outline
from qa_artifact_builder import (
    build_models,
    preflight_models_and_rendering,
    render_analysis_report,
    render_testcase_outline,
    render_xmind_markdown,
)
from qa_contracts import read_rule_version
from qa_validation import (
    Node,
    canonicalize_expected_result,
    descendant_paths,
    validate_expected_results_consistency,
    validate_markdown_text,
    validate_xmind_archive,
)


REAL_STYLE = ROOT / "tests/fixtures/one_pass_real_style"


class ExpectedResultsPipelineTests(unittest.TestCase):
    def model(self, expected_results: list[str] | None = None) -> dict:
        return {
            "root_title": "订单摘要多预期脱敏测试",
            "cases": [{
                "tc_id": "TC001",
                "dimension": "功能测试",
                "common_entry": "桌面端订单摘要卡片",
                "test_point": "已完成数量样式和布局",
                "steps": ["打开订单摘要卡片并检查已完成数量字段"],
                "expected_results": expected_results or [
                    "已完成数量字段的 font-weight: 600",
                    "已完成数量字段完整显示且不覆盖相邻金额字段",
                ],
                "risk_ids": ["RISK-003"],
                "requirement_ids": ["AC-003"],
            }],
        }

    def outline(self, model: dict | None = None):
        return render_testcase_outline(model or self.model())

    def expected_nodes(self, outline) -> list[Node]:
        return [path[-1] for path in descendant_paths(outline.tc_nodes[0])]

    def issues(self, model: dict, outline) -> list[dict]:
        return validate_expected_results_consistency(model, outline)

    def test_single_expected_model_markdown_outline_and_workbook_match(self):
        model = self.model(["已完成数量字段的 font-weight: 600"])
        outline = self.outline(model)
        markdown = render_xmind_markdown(outline)
        reparsed = validate_markdown_text(markdown)
        self.assertEqual([], self.issues(model, reparsed))
        with tempfile.TemporaryDirectory() as directory:
            xmind = Path(directory) / "case.xmind"
            convert_outline(Path("<memory>"), outline, xmind)
            validate_xmind_archive(
                xmind,
                expected_root=outline.root.title,
                expected_tc_count=1,
                expected_node_count=len(outline.nodes),
            )

    def test_multiple_expected_results_keep_count_and_order(self):
        model = self.model()
        outline = self.outline(model)
        self.assertEqual(2, len(self.expected_nodes(outline)))
        self.assertEqual([], self.issues(model, outline))

    def test_chinese_and_english_punctuation_are_format_equivalent(self):
        self.assertEqual(
            canonicalize_expected_result("字段值：600，状态为已完成。"),
            canonicalize_expected_result("字段值: 600, 状态为已完成."),
        )

    def test_numbering_prefixes_are_format_equivalent(self):
        base = "已完成数量字段的 font-weight: 600"
        for value in ("1. " + base, "（1）" + base, "- " + base):
            self.assertEqual(
                canonicalize_expected_result(base),
                canonicalize_expected_result(value),
            )

    def test_crlf_lf_and_display_wrap_are_format_equivalent(self):
        self.assertEqual(
            canonicalize_expected_result("字段完整显示\r\n且不覆盖相邻字段"),
            canonicalize_expected_result("字段完整显示 且不覆盖相邻字段"),
        )

    def test_markdown_spacing_and_trailing_space_do_not_misreport(self):
        model = self.model()
        markdown = render_xmind_markdown(self.outline(model))
        outline = validate_markdown_text(
            markdown.replace("\n", "   \r\n").rstrip() + "\r\n"
        )
        self.assertEqual([], self.issues(model, outline))

    def test_xmind_fixed_display_prefix_does_not_misreport(self):
        model = self.model()
        outline = self.outline(model)
        node = self.expected_nodes(outline)[0]
        node.title = "预期结果：" + node.title
        self.assertEqual([], self.issues(model, outline))

    def test_missing_expected_result_fails_with_count_code(self):
        model = self.model()
        outline = self.outline(model)
        outline.tc_nodes[0].children[0].children[0].children.pop()
        issues = self.issues(model, outline)
        self.assertEqual("EXPECTED_RESULT_COUNT_MISMATCH", issues[0]["error_code"])

    def test_extra_expected_result_fails_with_count_code(self):
        model = self.model()
        outline = self.outline(model)
        step = outline.tc_nodes[0].children[0].children[0]
        step.children.append(Node("新增的模型外预期字段值等于 1", 99, step.level + 1))
        issues = self.issues(model, outline)
        self.assertEqual("EXPECTED_RESULT_COUNT_MISMATCH", issues[0]["error_code"])

    def test_order_change_fails_without_sorting(self):
        model = self.model()
        outline = self.outline(model)
        nodes = self.expected_nodes(outline)
        nodes[0].title, nodes[1].title = nodes[1].title, nodes[0].title
        issues = self.issues(model, outline)
        self.assertTrue(all(
            issue["error_code"] == "EXPECTED_RESULT_ORDER_MISMATCH"
            for issue in issues
        ))

    def test_key_number_change_fails(self):
        model = self.model()
        outline = self.outline(model)
        self.expected_nodes(outline)[0].title = (
            "已完成数量字段的 font-weight: 400"
        )
        self.assertEqual(
            "EXPECTED_RESULT_CONTENT_MISMATCH",
            self.issues(model, outline)[0]["error_code"],
        )

    def test_field_name_change_fails(self):
        model = self.model()
        outline = self.outline(model)
        self.expected_nodes(outline)[0].title = "未完成数量字段的 font-weight: 600"
        self.assertTrue(self.issues(model, outline))

    def test_observable_assertion_cannot_be_replaced_by_vague_text(self):
        model = self.model()
        outline = self.outline(model)
        self.expected_nodes(outline)[0].title = "显示正常"
        issue = self.issues(model, outline)[0]
        self.assertEqual("EXPECTED_RESULT_CONTENT_MISMATCH", issue["error_code"])

    def test_one_expected_split_into_two_fails(self):
        model = self.model(["字段值等于 600 且状态为已完成"])
        outline = self.outline(model)
        step = outline.tc_nodes[0].children[0].children[0]
        step.children = [
            Node("字段值等于 600", 10, step.level + 1),
            Node("状态为已完成", 11, step.level + 1),
        ]
        self.assertEqual(
            "EXPECTED_RESULT_COUNT_MISMATCH",
            self.issues(model, outline)[0]["error_code"],
        )

    def test_two_expected_results_merged_into_one_fails(self):
        model = self.model()
        outline = self.outline(model)
        step = outline.tc_nodes[0].children[0].children[0]
        step.children = [Node(
            "已完成数量字段的 font-weight: 600 且字段完整显示",
            10,
            step.level + 1,
        )]
        self.assertEqual(
            "EXPECTED_RESULT_COUNT_MISMATCH",
            self.issues(model, outline)[0]["error_code"],
        )

    def test_diagnostic_contains_raw_canonical_index_pointer_and_difference(self):
        model = self.model()
        outline = self.outline(model)
        self.expected_nodes(outline)[0].title = "字段 font-weight: 400"
        issue = self.issues(model, outline)[0]
        for field in (
            "tc_id", "json_pointer", "expected_index", "model_raw_value",
            "model_canonical_value", "xmind_raw_value",
            "xmind_canonical_value", "mismatch_type", "first_difference",
            "markdown_line", "xmind_node_path",
        ):
            self.assertIn(field, issue)
        self.assertEqual(
            "/testcase/cases/0/expected_results/0",
            issue["json_pointer"],
        )

    def test_ambiguous_multi_step_link_is_rejected(self):
        model = self.model()
        model["cases"][0]["steps"] = ["执行第一步", "执行第二步"]
        model["cases"][0]["expected_results"].append("第三个字段值等于 1")
        outline = self.outline(model)
        self.assertIn(
            "EXPECTED_RESULT_STEP_LINK_MISMATCH",
            [issue["error_code"] for issue in self.issues(model, outline)],
        )

    def test_tc003_sanitized_fixture_passes_first_preflight(self):
        requirement = json.loads(
            (REAL_STYLE / "requirement-semantic.json").read_text(encoding="utf-8")
        )
        risk = json.loads(
            (REAL_STYLE / "risk-semantic.json").read_text(encoding="utf-8")
        )
        testcase = json.loads(
            (
                REAL_STYLE / "testcase-tc003-multi-expected-semantic.json"
            ).read_text(encoding="utf-8")
        )
        fact = copy.deepcopy(requirement["facts"][0])
        fact.update({
            "fact_id": "F-DRAFT-03",
            "statement": "已完成数量加粗后仍保持相邻金额字段位置",
        })
        requirement["facts"].append(fact)
        requirement["acceptance_criteria"].append({
            "criterion_id": "AC-DRAFT-03",
            "statement": "已完成数量字重、完整显示和相邻字段位置均满足基线",
            "fact_ids": ["F-DRAFT-03"],
            "risk_ids": ["R-DRAFT-03"],
            "evidence_references": [],
        })
        risk_item = copy.deepcopy(risk["risk_items"][0])
        risk_item.update({
            "risk_id": "R-DRAFT-03",
            "risk_title": "多断言渲染遗漏",
            "requirement_ids": ["AC-DRAFT-03"],
            "fact_ids": ["F-DRAFT-03"],
            "core_action": "检查字重、完整显示和相邻字段位置",
            "core_assertion": "三个可观察断言均保留",
            "merge_key": "订单摘要卡片|已完成数量|多断言",
            "testcase_ids": ["CASE-DRAFT-03"],
        })
        risk["risk_items"].append(risk_item)
        models = build_models(
            requirement,
            risk,
            testcase,
            evidence_root=ROOT,
            source_files=[
                "tests/fixtures/one_pass_real_style/source.md"
            ],
            generated_at="2026-07-24 10:00:00",
        )
        outline = render_testcase_outline(models.testcase)
        markdown = render_xmind_markdown(outline)
        report = render_analysis_report(models, read_rule_version(ROOT))
        issues, reused = preflight_models_and_rendering(
            ROOT, models, report, markdown, outline
        )
        self.assertIs(outline, reused)
        self.assertEqual([], issues)


class BlockedRetryGuardTests(unittest.TestCase):
    def load(self, name: str) -> dict:
        return json.loads((REAL_STYLE / name).read_text(encoding="utf-8"))

    def invoke(
        self,
        directory: Path,
        testcase_path: Path,
        *,
        allow_retry: bool = False,
        retry_reason: str | None = None,
    ):
        return build_artifacts(
            ROOT,
            requirement_path=REAL_STYLE / "requirement-semantic.json",
            risk_path=REAL_STYLE / "risk-semantic.json",
            testcase_path=testcase_path,
            output_dir=directory / "output",
            artifact_id="QA-RETRY-GUARD",
            source_id="REQ-STYLE-001",
            source_type="requirement",
            source_files=[REAL_STYLE / "source.md"],
            index_path=directory / "index.md",
            build_audit_path=directory / "build-audit.json",
            generated_at="2026-07-24 10:00:00",
            allow_retry=allow_retry,
            retry_reason=retry_reason,
            formal_validator=Mock(return_value=[]),
        )

    def blocked_testcase(self, value: str) -> dict:
        testcase = self.load("testcase-semantic.json")
        testcase["cases"][0]["expected_results"] = [value]
        return testcase

    def test_second_default_invocation_reuses_blocked_diagnostic(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            (directory / "index.md").write_text("unchanged\n", encoding="utf-8")
            testcase_path = directory / "testcase.json"
            testcase_path.write_text(
                json.dumps(self.blocked_testcase("显示正常"), ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaises(BuildFailure) as first:
                self.invoke(directory, testcase_path)
            with self.assertRaises(BuildFailure) as second:
                self.invoke(directory, testcase_path)
            audit = json.loads(
                (directory / "build-audit.json").read_text(encoding="utf-8")
            )
            self.assertEqual(1, audit["run_count"])
            self.assertEqual(
                first.exception.diagnostic_path,
                second.exception.diagnostic_path,
            )
            self.assertEqual(1, audit["runs"][0]["preflight_run_count"])
            self.assertEqual(0, audit["runs"][0]["validate_task_run_count"])

    def test_explicit_unchanged_retry_is_rejected_without_new_run(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            (directory / "index.md").write_text("unchanged\n", encoding="utf-8")
            testcase_path = directory / "testcase.json"
            testcase_path.write_text(
                json.dumps(self.blocked_testcase("显示正常"), ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaises(BuildFailure):
                self.invoke(directory, testcase_path)
            with self.assertRaisesRegex(BuildFailure, "Hash 未变化"):
                self.invoke(
                    directory,
                    testcase_path,
                    allow_retry=True,
                    retry_reason="人工确认后重试",
                )
            audit = json.loads(
                (directory / "build-audit.json").read_text(encoding="utf-8")
            )
            self.assertEqual(1, audit["run_count"])

    def test_changed_explicit_retry_records_hashes_and_reason(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            (directory / "index.md").write_text("unchanged\n", encoding="utf-8")
            testcase_path = directory / "testcase.json"
            testcase_path.write_text(
                json.dumps(self.blocked_testcase("显示正常"), ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaises(BuildFailure):
                self.invoke(directory, testcase_path)
            testcase_path.write_text(
                json.dumps(self.blocked_testcase("符合预期"), ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaises(BuildFailure):
                self.invoke(
                    directory,
                    testcase_path,
                    allow_retry=True,
                    retry_reason="修正可观察断言",
                )
            audit = json.loads(
                (directory / "build-audit.json").read_text(encoding="utf-8")
            )
            self.assertEqual(2, audit["run_count"])
            retry = audit["runs"][1]
            self.assertEqual("qa-build-0001", retry["retry_of_run_id"])
            self.assertEqual("修正可观察断言", retry["retry_reason"])
            self.assertTrue(retry["external_source_model_change_detected"])
            self.assertNotEqual(
                audit["runs"][0]["testcase_model_hash"],
                retry["testcase_model_hash"],
            )
            self.assertEqual(0, retry["builder_internal_patch_count"])
            self.assertEqual(0, retry["formal_artifact_patch_count"])

    def test_retry_requires_reason_and_never_loops(self):
        source = (
            ROOT / "scripts/build_qa_artifacts.py"
        ).read_text(encoding="utf-8")
        self.assertNotIn("while ", source)
        self.assertNotIn("for retry", source)
        self.assertIn("--retry-reason", source)

    def test_runtime_contract_requires_stop_and_explicit_retry(self):
        text = (
            ROOT / "rules/templates/qa-generation-runtime-contract.md"
        ).read_text(encoding="utf-8")
        for marker in (
            "blocked build audit",
            "不执行第二次 preflight",
            "--allow-retry --retry-reason",
            "expected_results",
            "唯一 Outline",
        ):
            self.assertIn(marker, text)

    def test_source_contract_contains_first_generation_fields(self):
        text = (
            ROOT / "rules/templates/qa-source-models.md"
        ).read_text(encoding="utf-8")
        for marker in (
            "confirmation_points",
            "statement",
            "fact_ids",
            "test_dimension_assessment",
            "condition_matrix_applicability",
            "scope_dispositions",
            "risk_directions",
            "Evidence excerpt",
        ):
            self.assertIn(marker, text)

    def test_success_and_blocked_audit_fields_are_declared_in_builder(self):
        source = (
            ROOT / "scripts/build_qa_artifacts.py"
        ).read_text(encoding="utf-8")
        for marker in (
            "requirement_model_hash",
            "risk_model_hash",
            "testcase_model_hash",
            "source_model_paths",
            "invocation_id",
            "retry_of_run_id",
            "retry_reason",
            "external_source_model_change_detected",
            "builder_internal_patch_count",
            "formal_artifact_patch_count",
        ):
            self.assertIn(marker, source)


if __name__ == "__main__":
    unittest.main()
