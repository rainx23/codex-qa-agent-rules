from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_validation import ValidationError, validate_markdown_cli as validate_cli, validate_markdown_text

VALID = (ROOT / "tests/fixtures/valid_case_xmind.md").read_text(encoding="utf-8")


class XMindValidatorTests(unittest.TestCase):
    def assert_invalid(self, text: str, token: str) -> None:
        with self.assertRaisesRegex(ValidationError, token):
            validate_markdown_text(text)

    def test_01_valid_markdown(self):
        outline = validate_markdown_text(VALID)
        self.assertEqual("客户查询结果", outline.root.title)
        self.assertEqual(["TC001", "TC002"], [node.title for node in outline.tc_nodes])

    def test_02_multiple_roots(self):
        self.assert_invalid(VALID + "- 第二根\n", "根节点必须唯一")

    def test_03_tc_gap(self):
        self.assert_invalid(VALID.replace("TC002", "TC003"), "全局连续")

    def test_04_tc_duplicate(self):
        self.assert_invalid(VALID.replace("TC002", "TC001"), "全局连续|重复")

    def test_05_illegal_dimension(self):
        self.assert_invalid(VALID.replace("功能测试", "随意测试"), "非法测试维度")

    def test_05_removed_dimensions_are_illegal(self):
        for removed in ("导出测试", "兼容性测试"):
            with self.subTest(removed=removed):
                self.assert_invalid(VALID.replace("功能测试", removed), "非法测试维度")

    def test_06_tab_indentation(self):
        self.assert_invalid(VALID.replace("    - 功能测试", "\t- 功能测试"), "Tab")

    def test_07_non_four_space_indentation(self):
        self.assert_invalid(VALID.replace("    - 功能测试", "  - 功能测试"), "4 空格")

    def test_08_level_jump(self):
        self.assert_invalid(VALID.replace("    - 功能测试", "        - 功能测试"), "一次最多增加一级")

    def test_09_label_node(self):
        self.assert_invalid(VALID.replace("条件过滤", "测试点：条件过滤"), "标签式节点")

    def test_10_fuzzy_expectation(self):
        self.assert_invalid(VALID.replace("返回集合仅包含该客户编号对应记录", "返回结果正确"), "模糊断言")

    def test_confirmed_rule_placeholder_is_a_fuzzy_expectation(self):
        self.assert_invalid(
            VALID.replace("返回集合仅包含该客户编号对应记录", "按已确认规则处理"),
            "模糊断言",
        )

    def test_vague_existing_rule_is_rejected_without_baseline_gate(self):
        expected = "返回集合仅包含该客户编号对应记录"
        self.assert_invalid(VALID.replace(expected, "各统计项按现有统计口径一致"), "VAGUE_EXISTING_RULE_ASSERTION")
        self.assertEqual(2, len(validate_markdown_text(VALID.replace(expected, "其他功能不受影响")).tc_nodes))

    def test_vague_relation_oracles_are_rejected(self):
        expected = "返回集合仅包含该客户编号对应记录"
        for vague in (
            "按关系判断", "按关系得到可观察结果", "根据关系判断可见性",
            "根据对应关系处理", "关系生效", "权限结果正确", "按配置结果展示",
        ):
            with self.subTest(vague=vague):
                self.assert_invalid(VALID.replace(expected, vague), "VAGUE_RELATION_ORACLE")

    def test_explicit_relation_oracle_is_allowed(self):
        expected = "返回集合仅包含该客户编号对应记录"
        text = VALID.replace(expected, "任一角色属于目标集合时股票可见；全部角色均不属于目标集合时股票不可见")
        self.assertEqual(2, len(validate_markdown_text(text).tc_nodes))

    def test_explicit_baseline_and_field_oracle_are_allowed(self):
        step = "输入已确认的客户编号并查询"
        expected = "返回集合仅包含该客户编号对应记录"
        text = VALID.replace(step, "使用同一账号和查询条件记录变更前基线后重新查询").replace(
            expected, "变更前后行数、可见范围和金额逐项一致"
        )
        self.assertEqual(2, len(validate_markdown_text(text).tc_nodes))

    def test_one_step_allows_multiple_direct_expected_children(self):
        expected = "返回集合仅包含该客户编号对应记录"
        text = VALID.replace(
            f"                        - {expected}",
            f"                        - {expected}\n"
            "                        - 客户编号列显示已确认的客户编号",
        )
        outline = validate_markdown_text(text)
        step = outline.tc_nodes[0].children[0].children[0]
        self.assertEqual(2, len(step.children))

    def test_baseline_preservation_phrases_are_not_a_separate_gate(self):
        expected = "返回集合仅包含该客户编号对应记录"
        for value in ("保持原样", "结果不变", "原数据保持不变", "原排序规则保持不变"):
            with self.subTest(value=value):
                self.assertEqual(2, len(validate_markdown_text(VALID.replace(expected, value)).tc_nodes))
        self.assert_invalid(VALID.replace(expected, "数据正确"), "模糊断言")

    def test_11_semantic_duplicate_fields(self):
        text = """- 字段校验
    - 功能测试
        - 字段设置入口
            - TC001
                - 姓名必填
                    - 姓名留空后提交
                        - 阻止提交并标识必填
        - 另一个字段入口
            - TC002
                - 手机号必填
                    - 手机号留空后提交
                        - 阻止提交并标识必填
"""
        self.assert_invalid(text, "同规则重复用例")

    def test_12_unconfirmed_rule_is_not_fixed_across_nodes(self):
        text = VALID.replace("条件过滤", "未知状态待确认").replace(
            "返回集合仅包含该客户编号对应记录", "默认过滤未知状态"
        )
        self.assert_invalid(text, "未确认口径")

    def test_fixed_hierarchy_rejects_extra_group(self):
        text = VALID.replace(
            "            - TC001",
            "            - 额外分组\n                - TC001",
            1,
        )
        self.assert_invalid(text, "公共入口下只能包含 TC|层级")

    def test_local_file_rejects_table_json_and_code_fence(self):
        for prefix in ("| 表格 |\n", "{\"key\": 1}\n", "~~~text\n"):
            self.assert_invalid(prefix + VALID, "禁止代码块、表格、JSON")

    def test_tc_number_is_exactly_three_digits(self):
        self.assertEqual("TC001", validate_markdown_text(VALID).tc_nodes[0].title)
        self.assert_invalid(VALID.replace("TC001", "TC01"), "严格为 TC 加三位数字")
        self.assert_invalid(VALID.replace("TC001", "TC0001"), "严格为 TC 加三位数字")

    def test_normal_status_is_observable_but_vague_normal_is_rejected(self):
        expected = "返回集合仅包含该客户编号对应记录"
        observable = VALID.replace(expected, "任务状态由处理中变更为正常")
        self.assertEqual(2, len(validate_markdown_text(observable).tc_nodes))
        self.assert_invalid(VALID.replace(expected, "页面正常"), "模糊断言")
        self.assertEqual(2, len(validate_markdown_text(VALID.replace(expected, "状态值为 NORMAL")).tc_nodes))

    def test_permission_and_data_source_context_prevent_false_duplicate_error(self):
        text = """- 上下文差异
    - 权限测试
        - 权限入口
            - TC001
                - 正式环境有权限查询
                    - 使用数据源A并以有权限用户查询
                        - 返回有权限范围内记录
            - TC002
                - 模拟环境无权限查询
                    - 使用数据源B并以无权限用户查询
                        - 拒绝返回越权记录
"""
        self.assertEqual([], validate_markdown_text(text).warnings)

    def test_suspected_duplicate_is_warning_and_strict_promotes_failure(self):
        text = """- 字段校验
    - 功能测试
        - 字段设置入口
            - TC001
                - 姓名必填
                    - 姓名留空后提交
                        - 阻止提交并标识必填
        - 另一个字段入口
            - TC002
                - 手机号必填校验
                    - 手机号留空以后提交
                        - 阻止提交并在字段旁标识必填
"""
        outline = validate_markdown_text(text)
        self.assertTrue(any("疑似重复" in warning for warning in outline.warnings))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "warning_xmind.md"
            path.write_text(text, encoding="utf-8")
            self.assertEqual(0, validate_cli([str(path)]))
            self.assertEqual(1, validate_cli([str(path), "--strict"]))

    def test_multi_entry_grouped_structure_is_valid_and_keeps_single_tc(self):
        path = ROOT / "tests/fixtures/multi_entry_valid_xmind.md"
        outline = validate_markdown_text(path.read_text(encoding="utf-8"), path)
        self.assertEqual(["TC001"], [node.title for node in outline.tc_nodes])
        self.assertEqual(3, len(outline.tc_nodes[0].children[0].children))

    def test_multi_entry_branch_allows_multiple_step_expected_pairs(self):
        text = (ROOT / "tests/fixtures/multi_entry_valid_xmind.md").read_text(encoding="utf-8")
        marker = "                        - 打开模拟交易清仓股弹窗"
        addition = (
            "                        - 在模拟入口执行第二个独立组合\n"
            "                            - 第二个组合返回明确可见股票集合\n"
        )
        text = text.replace(marker, addition + marker, 1)
        outline = validate_markdown_text(text)
        self.assertEqual(["TC001"], [node.title for node in outline.tc_nodes])

    def test_multi_entry_direct_structure_is_valid(self):
        path = ROOT / "tests/fixtures/multi_entry_direct_valid_xmind.md"
        outline = validate_markdown_text(path.read_text(encoding="utf-8"), path)
        self.assertEqual(1, len(outline.tc_nodes))

    def test_multi_entry_structure_boundaries_fail(self):
        for name, token in (
            ("multi_entry_mixed_invalid_xmind.md", "层级必须严格|入口必须是独立"),
            ("multi_entry_single_branch_invalid_xmind.md", "至少需要两个入口"),
            ("multi_entry_joined_line_invalid_xmind.md", "拼接在同一步骤"),
            ("multi_entry_branch_recompressed_invalid_xmind.md", "拼接在同一步骤"),
        ):
            self.assert_invalid(
                (ROOT / "tests/fixtures" / name).read_text(encoding="utf-8"),
                token,
            )

    def test_regular_combination_operation_is_not_multi_entry_error(self):
        text = VALID.replace("输入已确认的客户编号并查询", "输入股票代码和交易日期后查询")
        self.assertEqual(2, len(validate_markdown_text(text).tc_nodes))

    def test_single_entry_punctuation_fields_and_navigation_are_not_compressed(self):
        step = "输入已确认的客户编号并查询"
        valid_steps = (
            "打开历程弹窗，检查买卖时额、买卖时均价、买卖股数。",
            "打开历程弹窗，将列宽缩小，页面展示为「1333,1300万9...」。",
            "打开历程弹窗，缩小列宽，观察左右数值，继续缩小列宽。",
            "进入投资股票分析页面，打开底仓股历程弹窗，检查买卖时额。",
            "进入主列表页面，切换已卖股票页签，打开历程弹窗。",
            "打开变仓股弹窗，检查变仓额、变仓股数。",
        )
        for action in valid_steps:
            with self.subTest(action=action):
                self.assertEqual(2, len(validate_markdown_text(VALID.replace(step, action)).tc_nodes))

    def test_explicit_parallel_entry_lists_are_compressed(self):
        step = "输入已确认的客户编号并查询"
        invalid_steps = (
            "分别打开预选中股票弹窗、成交股弹窗，检查历程字段。",
            "依次进入页面A、页面B执行相同操作。",
            "在弹窗A、弹窗B、弹窗C分别检查字段。",
            "打开多个相关弹窗检查结果。",
        )
        for action in invalid_steps:
            with self.subTest(action=action):
                self.assert_invalid(VALID.replace(step, action), "拼接在同一步骤")

    def test_semantic_compaction_symbols_are_valid_without_length_gate(self):
        step = "输入已确认的客户编号并查询"
        expected = "返回集合仅包含该客户编号对应记录"
        compact = VALID.replace(step, "查询 role_type=30 AND enabled_flag=1 的记录").replace(
            expected, "role_type∈{10,20,30} 的目标记录状态由未配置→已配置"
        )
        self.assertEqual(2, len(validate_markdown_text(compact).tc_nodes))

        long_but_complete = VALID.replace(
            step,
            "对已确认客户编号执行查询并保留业务对象、核心条件和操作主体" * 30,
        )
        self.assertEqual(2, len(validate_markdown_text(long_but_complete).tc_nodes))

    def test_truncation_markers_are_rejected(self):
        step = "输入已确认的客户编号并查询"
        for truncated in ("检查其他页面...", "验证其他字段……", "其余逻辑...", "剩余场景……"):
            with self.subTest(truncated=truncated):
                self.assert_invalid(VALID.replace(step, truncated), "截断或省略")

    def test_ui_literals_allow_real_ellipsis_without_hiding_semantic_truncation(self):
        step = "输入已确认的客户编号并查询"
        expected = "返回集合仅包含该客户编号对应记录"
        valid_steps = (
            "页面展示文本为「1333,1300万9...」",
            "页面展示文本为「133...,130...」",
            "页面展示文本为「1300万……」",
            "第一次显示「1333,1300万9...」，第二次显示「133...,130...」",
            "将列宽缩小，直到页面展示为「133...,130...」",
        )
        for literal in valid_steps:
            with self.subTest(literal=literal):
                self.assertEqual(2, len(validate_markdown_text(VALID.replace(step, literal)).tc_nodes))
        self.assertEqual(
            2,
            len(validate_markdown_text(VALID.replace(expected, "买卖时额显示为「1333,1300万9...」")).tc_nodes),
        )
        direct = """- 列宽展示
    - 功能测试
        - TC001
            - 买卖时额模块
                - 列宽收缩
                    - 将列宽缩小，直到页面展示为「133...,130...」
                        - 买卖时额文本与已确认 UI 字面量逐字符一致
"""
        self.assertEqual(["TC001"], [node.title for node in validate_markdown_text(direct).tc_nodes])

        invalid_steps = (
            "页面显示「1333,1300万9...」，其他情况...",
            "页面显示「1333,1300万9...",
            "页面显示「前缀「1333,1300万9...」",
            "验证“其他情况...”",
        )
        for truncated in invalid_steps:
            with self.subTest(truncated=truncated):
                self.assert_invalid(VALID.replace(step, truncated), "截断或省略")

    def test_ambiguous_and_or_warns_but_parenthesized_expression_passes(self):
        step = "输入已确认的客户编号并查询"
        ambiguous = validate_markdown_text(VALID.replace(step, "按 A AND B OR C 查询"))
        self.assertTrue(any("AND/OR" in warning and "括号" in warning for warning in ambiguous.warnings))
        explicit = validate_markdown_text(VALID.replace(step, "按 (A AND B) OR C 查询"))
        self.assertFalse(any("AND/OR" in warning for warning in explicit.warnings))


if __name__ == "__main__":
    unittest.main()
