from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_contracts import validate_testcase_model
from qa_artifact_builder import _build_shared_entry_scope, _render_testcase_markdown_source
from qa_validation import ValidationError, shared_entry_scope_details, validate_markdown_text


VALID_MARKDOWN = """- 股票展示规则
    - 适用入口（以下全部TC均需逐项执行）
        - 模拟交易
            - 汇总卡片
                - 建加仓股弹窗
                - 清仓股弹窗
                - 雷达股弹窗
        - 正式交易
            - 汇总卡片
                - 建加仓股弹窗
                - 清仓股弹窗
                - 雷达股弹窗
    - 功能测试
        - 股票展示弹窗
            - TC001
                - 表外股票置灰
                    - 加载不在选股表内的股票
                        - 股票名称、代码及标签置灰
"""


class SharedEntryScopeTests(unittest.TestCase):
    def model(self) -> dict:
        data = json.loads((ROOT / "tests/fixtures/models/testcase-model.json").read_text(encoding="utf-8"))
        data["cases"] = [data["cases"][0]]
        data["cases"][0]["shared_entry_scope_id"] = "SCOPE-001"
        data["cases"][0]["shared_scope_group_id"] = "SCOPE-001-G001"
        data["shared_entry_scope"] = {
            "scope_id": "SCOPE-001",
            "scope_title": "适用入口（以下全部TC均需逐项执行）",
            "applies_to_tc_ids": ["TC001"],
            "groups": [
                {
                    "group_id": "SCOPE-001-G001",
                    "group_name": "模拟交易",
                    "applies_to_tc_ids": ["TC001"],
                    "subgroups": [
                        {
                            "subgroup_name": "汇总卡片",
                            "entries": [
                                {"entry_name": "建加仓股弹窗"},
                                {"entry_name": "清仓股弹窗"},
                                {"entry_name": "雷达股弹窗"},
                            ],
                        }
                    ],
                },
                {
                    "group_id": "SCOPE-001-G002",
                    "group_name": "正式交易",
                    "applies_to_tc_ids": [],
                    "subgroups": [
                        {
                            "subgroup_name": "汇总卡片",
                            "entries": [
                                {"entry_name": "建加仓股弹窗"},
                                {"entry_name": "清仓股弹窗"},
                                {"entry_name": "雷达股弹窗"},
                            ],
                        }
                    ],
                },
            ],
        }
        return data

    def test_six_fully_expanded_entries_with_shared_steps_pass(self):
        outline = validate_markdown_text(VALID_MARKDOWN)
        self.assertEqual([], validate_testcase_model(self.model()))
        scope = shared_entry_scope_details(outline)
        self.assertEqual("适用入口（以下全部TC均需逐项执行）", scope["scope_title"])
        self.assertEqual(6, sum(len(subgroup["entries"]) for group in scope["groups"] for subgroup in group["subgroups"]))

    def test_historical_scope_without_group_binding_remains_compatible(self):
        data = self.model()
        data["cases"][0].pop("shared_scope_group_id")
        for group in data["shared_entry_scope"]["groups"]:
            group.pop("group_id")
            group.pop("applies_to_tc_ids")
        self.assertEqual([], validate_testcase_model(data))

    def test_five_entries_must_use_independent_entry_branches(self):
        data = self.model()
        data["shared_entry_scope"]["groups"][1]["subgroups"][0]["entries"].pop()
        errors = validate_testcase_model(data)
        self.assertTrue(any("SHARED_ENTRY_SCOPE_REQUIRES_SIX_OR_MORE" in item for item in errors))

    def test_six_entry_branches_must_switch_to_shared_scope(self):
        data = json.loads((ROOT / "tests/fixtures/models/testcase-model-multi-entry.json").read_text(encoding="utf-8"))
        case = data["cases"][0]
        source = case["entry_branches"][0]
        case["entry_branches"] = []
        for index in range(1, 7):
            branch = copy.deepcopy(source)
            branch["branch_id"] = f"TC001-B{index:02d}"
            branch["entry_name"] = f"真实业务弹窗{index}"
            branch["steps"] = [f"打开真实业务弹窗{index}并查询目标股票"]
            case["entry_branches"].append(branch)
        data["branch_count"] = 6
        errors = validate_testcase_model(data)
        self.assertTrue(any("SIX_OR_MORE_ENTRIES_REQUIRE_SHARED_SCOPE" in item for item in errors))

    def test_abbreviated_formal_entries_are_rejected(self):
        text = VALID_MARKDOWN.replace("                - 雷达股弹窗\n    - 功能测试", "                - 上述3个入口\n    - 功能测试")
        with self.assertRaisesRegex(ValidationError, "入口必须完整展开"):
            validate_markdown_text(text)

    def test_model_abbreviated_entries_are_rejected(self):
        data = self.model()
        data["shared_entry_scope"]["groups"][1]["subgroups"][0]["entries"][2]["entry_name"] = "上述3个入口"
        errors = validate_testcase_model(data)
        self.assertTrue(any("SHARED_ENTRY_SCOPE_ABBREVIATED" in item for item in errors))

    def test_scope_tc_mapping_must_be_exact(self):
        data = self.model()
        data["shared_entry_scope"]["applies_to_tc_ids"] = ["TC002"]
        errors = validate_testcase_model(data)
        self.assertTrue(any("SHARED_ENTRY_SCOPE_TC_MISMATCH" in item for item in errors))

    def semantic_scope(self, **group_overrides) -> dict:
        group = {
            "level_1": "交易",
            "level_2": "弹窗入口",
            "entries": [f"真实弹窗{i}" for i in range(1, 7)],
            **group_overrides,
        }
        return {
            "root_title": "共享范围规范化",
            "shared_entry_scope": {
                "scope_title": "适用入口（以下全部TC均需逐项执行）",
                "groups": [group],
            },
            "cases": [{
                "tc_id": "TC001", "common_entry": "适用入口范围中的弹窗入口",
                "steps": ["查看字段"], "expected_results": ["字段显示目标值"],
            }],
        }

    def test_global_group_keeps_explicit_name(self):
        data = self.semantic_scope(group_name="真实业务分组")
        _build_shared_entry_scope(data, [])
        self.assertEqual("真实业务分组", data["shared_entry_scope"]["groups"][0]["group_name"])

    def test_global_group_derives_default_name_and_canonical_entries(self):
        data = self.semantic_scope()
        _build_shared_entry_scope(data, [])
        scope = data["shared_entry_scope"]
        self.assertEqual("全局适用", scope["groups"][0]["group_name"])
        self.assertEqual("global", scope["scope_type"])
        self.assertEqual(["TC001"], scope["applies_to_tc_ids"])
        self.assertEqual(
            [f"真实弹窗{i}" for i in range(1, 7)],
            [item["entry_name"] for item in scope["groups"][0]["subgroups"][0]["entries"]],
        )

    def test_global_group_prefers_real_scope_name(self):
        data = self.semantic_scope(scope_name="权限联动入口")
        _build_shared_entry_scope(data, [])
        self.assertEqual("权限联动入口", data["shared_entry_scope"]["groups"][0]["group_name"])

    def test_scoped_group_derives_real_structural_name(self):
        data = self.semantic_scope()
        data["shared_entry_scope"]["scope_title"] = "部分适用入口"
        _build_shared_entry_scope(data, [])
        self.assertEqual("交易", data["shared_entry_scope"]["groups"][0]["group_name"])

    def test_scoped_group_without_real_name_uses_safe_display_default(self):
        data = self.semantic_scope()
        data["shared_entry_scope"]["scope_title"] = "部分适用入口"
        group = data["shared_entry_scope"]["groups"][0]
        group.pop("level_1")
        _build_shared_entry_scope(data, [])
        self.assertEqual("适用范围", data["shared_entry_scope"]["groups"][0]["group_name"])

    def test_scope_normalization_is_idempotent_and_renderer_does_not_mutate(self):
        data = self.model()
        semantic = self.semantic_scope()
        data["shared_entry_scope"] = semantic["shared_entry_scope"]
        data["cases"][0]["common_entry"] = "适用入口范围中的弹窗入口"
        data["cases"][0].pop("shared_entry_scope_id", None)
        data["cases"][0].pop("shared_scope_group_id", None)
        log: list[dict] = []
        _build_shared_entry_scope(data, log)
        first = copy.deepcopy(data)
        _build_shared_entry_scope(data, log)
        self.assertEqual(first, data)
        before_render = copy.deepcopy(data)
        _render_testcase_markdown_source(data)
        self.assertEqual(before_render, data)


if __name__ == "__main__":
    unittest.main()
