from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FORMAL = (
    "qa-requirement-review",
    "qa-requirement-analysis",
    "qa-testcase-design",
    "qa-code-diff-analysis",
)
INTERNAL = ("qa-artifact-validation",)
OPTIONAL = ("qa-knowledge-management", "qa-api-automation")
DIMENSIONS = (
    "功能测试",
    "数据测试",
    "异常测试",
    "权限测试",
    "导出测试",
    "兼容性测试",
    "回归测试",
    "SQL验证",
)


def metadata(path: Path) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8")
    block = text.split("---\n", 2)[1]
    fields = dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
    return fields["name"].strip(), fields["description"].strip()


class PhaseTwoSkillRoutingTests(unittest.TestCase):
    def test_four_formal_workflows_exist_and_share_xmind_authority(self) -> None:
        for name in FORMAL:
            path = ROOT / "skills" / name / "SKILL.md"
            self.assertTrue(path.is_file(), name)
            text = path.read_text(encoding="utf-8")
            self.assertIn("rules/core/xmind-structure.md", text, name)
            self.assertIn("正式用户工作流之一", text, name)

    def test_support_optional_and_compatibility_are_not_formal_workflows(self) -> None:
        for name in (*INTERNAL, *OPTIONAL):
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertNotIn("正式用户工作流之一", text, name)

    def test_every_skill_has_a_matching_thin_codebuddy_wrapper(self) -> None:
        official = sorted((ROOT / "skills").glob("*/SKILL.md"))
        wrappers = sorted((ROOT / ".codebuddy/skills").glob("*/SKILL.md"))
        self.assertEqual([p.parent.name for p in official], [p.parent.name for p in wrappers])
        for source, wrapper in zip(official, wrappers):
            source_name, source_description = metadata(source)
            wrapper_name, wrapper_description = metadata(wrapper)
            self.assertEqual((source_name, source_description), (wrapper_name, wrapper_description))
            text = wrapper.read_text(encoding="utf-8")
            self.assertIn(
                f"@${{CODEBUDDY_SKILL_DIR}}/../../../skills/{source_name}/SKILL.md",
                text,
            )
            self.assertIn("唯一权威", text)
            self.assertLess(len(text.splitlines()), 25)
            self.assertNotIn("xmind-structure.md", text)
            self.assertNotIn("适用入口（以下全部TC均需逐项执行）", text)

    def test_agents_routes_only_the_four_formal_workflows(self) -> None:
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for name in FORMAL:
            self.assertIn(f"skills/{name}/SKILL.md", agents)
        self.assertNotIn("- 功能测试\n", agents)
        self.assertNotIn("    - 功能测试", agents)

    def test_xmind_dimensions_have_one_executable_order(self) -> None:
        contract = (ROOT / "rules/core/xmind-structure.md").read_text(encoding="utf-8")
        positions = [contract.index(f"{index}. {dimension}") for index, dimension in enumerate(DIMENSIONS, 1)]
        self.assertEqual(positions, sorted(positions))
        for name in FORMAL:
            if name == "qa-testcase-design":
                continue
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertFalse(all(dimension in text for dimension in DIMENSIONS), name)

    def test_no_skill_or_wrapper_defines_fixed_field_nodes(self) -> None:
        forbidden_node = re.compile(
            r"^\s*-\s+(?:前置条件|操作步骤|预期结果|优先级)(?:[:：])?\s*$",
            re.MULTILINE,
        )
        paths = [
            *(ROOT / "skills").glob("*/SKILL.md"),
            *(ROOT / ".codebuddy/skills").glob("*/SKILL.md"),
            ROOT / "AGENTS.md",
        ]
        for path in paths:
            self.assertIsNone(forbidden_node.search(path.read_text(encoding="utf-8")), path)


if __name__ == "__main__":
    unittest.main()
