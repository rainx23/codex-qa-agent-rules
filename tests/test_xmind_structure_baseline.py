from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_contracts import DIMENSIONS, TC_PATTERN
from qa_validation import SHARED_ENTRY_SCOPE_TITLE, validate_markdown_text


class XMindStructureBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.baseline = json.loads(
            (ROOT / "tests/fixtures/xmind_structure_baseline.json").read_text(
                encoding="utf-8"
            )
        )

    def test_executable_constants_match_frozen_contract(self) -> None:
        self.assertEqual(self.baseline["dimension_order"], list(DIMENSIONS))
        self.assertEqual(self.baseline["tc_pattern"], TC_PATTERN)
        self.assertEqual(
            self.baseline["shared_scope"]["rendered_label"],
            SHARED_ENTRY_SCOPE_TITLE,
        )

    def test_single_and_multi_entry_fixtures_match_frozen_depths(self) -> None:
        single = validate_markdown_text(
            (ROOT / "tests/fixtures/valid_case_xmind.md").read_text(encoding="utf-8")
        )
        multi = validate_markdown_text(
            (ROOT / "tests/fixtures/multi_entry_valid_xmind.md").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(7, len(self.baseline["layouts"]["grouped_single"]))
        self.assertTrue(all(len(path) == 4 for tc in single.tc_nodes for path in _paths(tc)))
        self.assertEqual(8, len(self.baseline["layouts"]["grouped_multi"]))
        self.assertTrue(all(len(path) == 5 for tc in multi.tc_nodes for path in _paths(tc)))

    def test_business_text_is_rendered_without_fixed_field_labels(self) -> None:
        for fixture in ("valid_case_xmind.md", "multi_entry_valid_xmind.md"):
            text = (ROOT / "tests/fixtures" / fixture).read_text(encoding="utf-8")
            titles = [node.title for node in validate_markdown_text(text).nodes]
            for label in self.baseline["forbidden_fixed_labels"]:
                self.assertNotIn(label, titles)

    def test_one_step_can_keep_multiple_ordered_expected_children(self) -> None:
        outline = validate_markdown_text(
            """- 多预期基线
    - 功能测试
        - 查询入口
            - TC001
                - 返回内容
                    - 发起查询
                        - 返回状态码等于200
                        - 结果列表包含目标记录
"""
        )
        step = next(node for node in outline.nodes if node.title == "发起查询")
        self.assertEqual(
            ["返回状态码等于200", "结果列表包含目标记录"],
            [node.title for node in step.children],
        )


def _paths(node):
    if not node.children:
        return [[node]]
    return [[node, *tail] for child in node.children for tail in _paths(child)]


if __name__ == "__main__":
    unittest.main()
