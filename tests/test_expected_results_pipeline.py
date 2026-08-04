from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import qa_pipeline
from qa_pipeline import BuildFailure, build_artifacts
from md_to_xmind import convert_outline
from qa_artifact_builder import (
    build_step_expectation_groups,
    build_models,
    preflight_models_and_rendering,
    render_analysis_report,
    render_testcase_outline,
    render_xmind_markdown,
    normalize_testcase_structure,
)
from qa_contracts import read_rule_version
from qa_validation import (
    Node,
    canonicalize_expected_result,
    deduplicate_issues,
    descendant_paths,
    model_issues_from_messages,
    testcase_details,
    validate_expected_results_consistency,
    validate_markdown_text,
    validate_xmind_archive,
)
from validate_models import validate_loaded_models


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

    def test_step_expectation_group_cardinality_contract(self):
        for expected_count in (1, 2, 3):
            expected = [f"字段{index}显示为可观察值" for index in range(expected_count)]
            groups = build_step_expectation_groups(["执行唯一步骤"], expected)
            self.assertEqual(expected, groups[0]["expected_results"])
        groups = build_step_expectation_groups(
            ["执行第一步", "执行第二步"], ["结果一可见", "结果二可见"],
        )
        self.assertEqual([["结果一可见"], ["结果二可见"]], [
            group["expected_results"] for group in groups
        ])

    def test_model_contract_accepts_one_step_multiple_expectations(self):
        from qa_validation import validate_testcase_model_contract

        for expected_count in (1, 2, 3):
            model = self.model([
                f"字段{index}显示为可观察值" for index in range(expected_count)
            ])
            self.assertNotIn(
                "STEP_EXPECTATION_COUNT_MISMATCH",
                [issue["error_code"] for issue in validate_testcase_model_contract(model)],
            )

    def test_model_contract_rejects_ambiguous_and_missing_mappings(self):
        from qa_validation import validate_testcase_model_contract

        scenarios = (
            (["步骤一", "步骤二"], ["结果一", "结果二", "结果三"], "STEP_EXPECTATION_MAPPING_AMBIGUOUS"),
            (["步骤一", "步骤二", "步骤三"], ["结果一", "结果二"], "STEP_EXPECTATION_MAPPING_AMBIGUOUS"),
            (["步骤一"], [], "TESTCASE_EXPECTED_RESULT_MISSING"),
            ([], ["结果一"], "TESTCASE_STEP_MISSING"),
        )
        for steps, expected, error_code in scenarios:
            model = self.model(expected)
            model["cases"][0]["steps"] = steps
            model["cases"][0]["expected_results"] = expected
            issues = validate_testcase_model_contract(model)
            issue = next(item for item in issues if item["error_code"] == error_code)
            self.assertEqual("TC001", issue["details"]["tc_id"])
            self.assertIn("steps_pointer", issue["details"])
            self.assertIn("expected_results_pointer", issue["details"])

    def test_generic_popup_is_expanded_before_official_preflight(self):
        testcase = self.model(["相关弹窗显示保存后的字段顺序"])
        testcase["cases"][0]["steps"] = ["保存后重新进入相关弹窗"]
        risk = {"risk_items": [{
            "business_entries": ["主列表预选股弹窗", "分配做T汇总弹窗"],
        }]}
        log: list[dict] = []
        normalize_testcase_structure({}, risk, testcase, log)
        case = testcase["cases"][0]
        self.assertEqual([], case["steps"])
        self.assertEqual(
            ["主列表预选股弹窗", "分配做T汇总弹窗"],
            [branch["entry_name"] for branch in case["entry_branches"]],
        )
        self.assertTrue(all(
            branch["steps"] and branch["expected_results"]
            for branch in case["entry_branches"]
        ))
        outline = render_testcase_outline(testcase)
        self.assertEqual([], validate_expected_results_consistency(testcase, outline))

        from qa_validation import validate_testcase_model_contract
        testcase["cases"][0]["entry_branches"][1]["entry_name"] = "持/清“底+T”合盈弹窗"
        testcase["cases"][0]["entry_branches"][1]["steps"] = [
            "保存后退出个性化设置并进入持/清“底+T”合盈弹窗"
        ]
        self.assertNotIn(
            "AMBIGUOUS_MULTI_ENTRY_STEP",
            {issue["error_code"] for issue in validate_testcase_model_contract(testcase)},
        )

    def test_preservation_oracle_does_not_require_snapshot(self):
        from qa_contracts import expectation_quality_error

        for expected in (
            "原有勾选状态保持不变",
            "原字段显示顺序保持不变",
            "原字段数据和计算口径保持不变",
            "最新市值列的原排序规则保持不变",
            "最新市值字段所在位置与改名前保持一致",
        ):
            self.assertIsNone(expectation_quality_error(expected))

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
        from qa_validation import validate_testcase_model_contract

        model = self.model()
        model["cases"][0]["steps"] = ["执行第一步", "执行第二步"]
        model["cases"][0]["expected_results"].append("第三个字段值等于 1")
        self.assertIn(
            "STEP_EXPECTATION_MAPPING_AMBIGUOUS",
            [issue["error_code"] for issue in validate_testcase_model_contract(model)],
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

    def test_local_does_not_inherit_formal_evidence_state_chain(self):
        models = build_models(
            json.loads((REAL_STYLE / "requirement-semantic.json").read_text(encoding="utf-8")),
            json.loads((REAL_STYLE / "risk-semantic.json").read_text(encoding="utf-8")),
            json.loads((REAL_STYLE / "testcase-semantic.json").read_text(encoding="utf-8")),
        )
        reference = models.requirement["facts"][0]["evidence_references"][0]
        reference["source_type"] = "user_confirmation"
        reference["source_record_id"] = "chat:local-profile-regression"
        reference["storage_type"] = "file"
        reference["source_path"] = reference.get("source_path") or reference.get("snapshot_path")
        reference["snapshot_path"] = None
        reference["evidence_status"] = "stale"
        reference["stale_reason"] = "Local 可使用已注册源文件，Formal 仍要求 current snapshot"
        local = validate_loaded_models(
            models.requirement, models.diff, models.risk, models.testcase,
            evidence_root=ROOT, profile="local",
        )
        formal = validate_loaded_models(
            models.requirement, models.diff, models.risk, models.testcase,
            evidence_root=ROOT, profile="formal",
        )
        self.assertFalse(any("storage_type=snapshot" in error or "不得单独支撑 confirmed" in error for error in local))
        self.assertTrue(any("storage_type=snapshot" in error or "不得单独支撑 confirmed" in error for error in formal))

    def test_direct_module_nodes_do_not_become_entry_branches_or_steps(self):
        model = {
            "root_title": "八条用例模块层级回归",
            "cases": [{
                "tc_id": f"TC{index:03d}",
                "dimension": "功能测试",
                "common_entry": None,
                "module_level_1": "权限模块",
                "module_level_2": f"功能节点{index}",
                "test_point": f"测试点{index}",
                "steps": [f"执行步骤{index}"],
                "expected_results": [f"字段{index}显示为已授权"],
                "risk_ids": [f"RISK-{index:03d}"],
                "requirement_ids": [f"REQ-{index:03d}"],
            } for index in range(1, 9)],
        }
        outline = render_testcase_outline(model)
        rendered = testcase_details(outline, model)
        self.assertEqual([], validate_expected_results_consistency(model, outline))
        for case in model["cases"]:
            actual = rendered[case["tc_id"]]
            self.assertNotIn("entry_branches", actual)
            self.assertEqual(case["steps"], actual["steps"])
            self.assertEqual(case["expected_results"], actual["expected_results"])
            self.assertNotIn(case["module_level_1"], actual["steps"])
            self.assertNotIn(case["module_level_2"], actual["steps"])

    def test_same_contract_root_is_reported_once(self):
        issues = [{
            "artifact": "testcase_model",
            "error_code": "STEP_EXPECTATION_COUNT_MISMATCH",
            "json_pointer": "/cases/0",
            "tc_id": "TC001",
            "dimension": "功能测试",
            "message": message,
            "details": {},
        } for message in ("模型阶段", "Outline 阶段重复包装")]
        self.assertEqual(1, len(deduplicate_issues(issues)))

    def test_normal_model_contract_error_never_uses_generic_preflight_code(self):
        issues = model_issues_from_messages([
            "requirement: $.facts[0].evidence_references 数量不足 1"
        ])
        self.assertEqual("EVIDENCE_REFERENCE_REQUIRED", issues[0]["error_code"])
        self.assertEqual("/facts/0/evidence_references", issues[0]["json_pointer"])
        self.assertNotEqual("MODEL_PREFLIGHT_FAILED", issues[0]["error_code"])


class StatelessFailureGuardTests(unittest.TestCase):
    def load(self, name: str) -> dict:
        return json.loads((REAL_STYLE / name).read_text(encoding="utf-8"))

    def invoke(self, directory: Path, testcase_path: Path, output_name: str = "output"):
        with patch.object(qa_pipeline, "run_task_validation", return_value=[]):
            return build_artifacts(
                ROOT,
            requirement_path=REAL_STYLE / "requirement-semantic.json",
            risk_path=REAL_STYLE / "risk-semantic.json",
            testcase_path=testcase_path,
            output_dir=directory / output_name,
            artifact_id="QA-STATELESS-FAILURE",
            source_id="REQ-STYLE-001",
            source_type="requirement",
            source_files=[REAL_STYLE / "source.md"],
            generated_at="2026-07-24 10:00:00",
            )

    def blocked_testcase(self) -> dict:
        testcase = self.load("testcase-semantic.json")
        testcase["cases"][0]["expected_results"] = ["显示正常"]
        return testcase

    def test_failure_writes_no_state_audit_or_second_diagnostic(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            testcase_path = directory / "testcase.json"
            testcase_path.write_text(
                json.dumps(self.blocked_testcase(), ensure_ascii=False), encoding="utf-8"
            )
            with self.assertRaises(BuildFailure) as first:
                self.invoke(directory, testcase_path)
            with self.assertRaises(BuildFailure) as second:
                self.invoke(directory, testcase_path, "output-2")
            self.assertIsNone(first.exception.audit_path)
            self.assertIsNone(second.exception.diagnostic_path)
            self.assertFalse(any(directory.rglob("run-state.json")))
            self.assertFalse(any(directory.rglob("*diagnostics-0002*")))

    def test_builder_and_runtime_expose_no_retry_state(self):
        source = (ROOT / "scripts/qa_pipeline.py").read_text(encoding="utf-8")
        contract = (ROOT / "rules/templates/qa-generation-runtime-contract.md").read_text(encoding="utf-8")
        self.assertNotIn("--retry-reason", source)
        self.assertNotIn("--allow-retry", source)
        self.assertNotIn("while ", source)
        for marker in (
            "第一次失败立即停止",
            "不得修改源模型",
            "不得创建任何文件或调用 Builder",
            "user-confirmation.md",
            "testcase.xmind",
        ):
            self.assertIn(marker, contract)

    def test_source_contract_still_contains_semantic_quality_fields(self):
        text = (ROOT / "rules/templates/qa-source-models.md").read_text(encoding="utf-8")
        for marker in ("confirmation_points", "fact_ids", "test_dimension_assessment", "scope_dispositions"):
            self.assertIn(marker, text)


if __name__ == "__main__":
    unittest.main()
