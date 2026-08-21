from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_repo import _read_skill_metadata, validate_skill_metadata


class RiskModelTestcaseIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.skill_dir = ROOT / "skills" / "qa-testcase-design"
        self.skill_text = (self.skill_dir / "SKILL.md").read_text(encoding="utf-8")

    def test_metadata_adds_only_risk_model_input_contract(self) -> None:
        self.assertEqual([], validate_skill_metadata(self.skill_dir))
        metadata, errors = _read_skill_metadata(self.skill_dir / "skill-meta.yaml")
        self.assertEqual([], errors)
        self.assertEqual("testcase_generation", metadata["capability"])
        self.assertEqual(["RequirementInput", "RiskModel", "BuildDocument"], metadata["input"])
        self.assertEqual([
            "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
            "evidence-traceability.md", "generation-report.md",
        ], metadata["output"])
        self.assertEqual([], metadata["dependencies"])

    def test_risk_focus_pass_is_optional_and_requirement_authoritative(self) -> None:
        self.assertIn("## Optional Risk Focus Pass", self.skill_text)
        self.assertIn("未提供 RiskModel 时完全跳过", self.skill_text)
        self.assertIn("### Requirement > RiskModel", self.skill_text)
        self.assertIn("Requirement、当前有效用户确认和明确 Diff/代码事实始终高于 RiskModel", self.skill_text)
        self.assertIn("不得因缺少 RiskModel 提问、Blocking 或自动调用风险分析 Skill", self.skill_text)

    def test_risk_focus_is_limited_to_existing_planning_surfaces(self) -> None:
        self.assertIn("Scenario Planning、Data Planning 和 Test Focus", self.skill_text)
        self.assertIn("不扩展测试范围", self.skill_text)
        self.assertIn("风险类型不能直接把对应维度标记为 `included`", self.skill_text)
        self.assertIn("不得自动生成性能测试全集", self.skill_text)

    def test_conflict_deduplication_and_non_mechanical_rules_are_explicit(self) -> None:
        self.assertIn("RiskModel 与 Requirement 冲突时", self.skill_text)
        self.assertIn("### 风险去重与非机械生成", self.skill_text)
        self.assertIn("不执行“一项风险生成一个 TC”", self.skill_text)
        self.assertIn("已有测试点已覆盖相同风险原因、影响区域和诊断目标时不得复制", self.skill_text)

    def test_risk_model_does_not_enter_runtime_or_artifact_contracts(self) -> None:
        self.assertIn(
            "RiskModel 不写入 `BuildDocument`、Evidence、Artifact、XMind、Local Five Files 或 Formal Archive",
            self.skill_text,
        )
        document = (ROOT / "scripts/qa_core/document.py").read_text(encoding="utf-8")
        self.assertNotIn("RiskModel", document)
        self.assertNotRegex(document, r"(?m)^\s*risks\s*:")
        validation = (ROOT / "scripts/qa_core/validation.py").read_text(encoding="utf-8")
        self.assertIn(
            '"requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",',
            validation,
        )
        self.assertIn('"evidence-traceability.md", "generation-report.md",', validation)


if __name__ == "__main__":
    unittest.main()
