from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_repo import _read_skill_metadata, validate_skill_metadata


class QARiskAnalysisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.skill_dir = ROOT / "skills" / "qa-risk-analysis"
        self.skill_text = (self.skill_dir / "SKILL.md").read_text(encoding="utf-8")

    def test_skill_files_and_codebuddy_wrapper_exist(self) -> None:
        for relative in ("SKILL.md", "skill-meta.yaml", "agents/openai.yaml"):
            self.assertTrue((self.skill_dir / relative).is_file(), relative)
        self.assertTrue((ROOT / ".codebuddy/skills/qa-risk-analysis/SKILL.md").is_file())

    def test_metadata_is_valid_and_uses_exact_relationships(self) -> None:
        self.assertEqual([], validate_skill_metadata(self.skill_dir))
        metadata, errors = _read_skill_metadata(self.skill_dir / "skill-meta.yaml")
        self.assertEqual([], errors)
        self.assertEqual("risk_analysis", metadata["capability"])
        self.assertEqual(["RequirementModel"], metadata["input"])
        self.assertEqual(["RiskModel"], metadata["output"])
        self.assertEqual([], metadata["dependencies"])
        self.assertEqual(["qa-requirement-analysis"], metadata["related_skills"])
        self.assertEqual("all", metadata["domain"])

    def test_risk_model_has_exactly_six_fields(self) -> None:
        section = self.skill_text.split("## 风险分析结果（RiskModel）", 1)[1].split("## 输出格式", 1)[0]
        fields = re.findall(r"^- `([a-z_]+)`$", section, flags=re.MULTILINE)
        self.assertEqual([
            "risk_level", "risk_type", "affected_area",
            "risk_description", "test_focus", "priority",
        ], fields)
        self.assertNotRegex(self.skill_text, r"(?m)^\s*evidence\s*:")

    def test_seven_general_risk_types_are_defined(self) -> None:
        for risk_type in (
            "functional", "data_consistency", "state_transition", "permission",
            "boundary", "exception_recovery", "performance",
        ):
            self.assertIn(f"`{risk_type}`", self.skill_text)

    def test_skill_is_read_only_and_domain_neutral(self) -> None:
        self.assertIn("只执行从需求分析输入到风险分析结果（RiskModel）", self.skill_text)
        self.assertIn("不得生成测试用例", self.skill_text)
        self.assertIn("不得生成测试用例、执行测试", self.skill_text)
        self.assertIn("修改生成产物（Artifact）", self.skill_text)
        for forbidden in ("股票", "物流", "支付", "LangChain", "LangGraph", "RAG"):
            self.assertNotIn(forbidden, self.skill_text)

    def test_metadata_is_discoverable_without_orchestrator_changes(self) -> None:
        discovered = []
        for path in sorted((ROOT / "skills").glob("*/skill-meta.yaml")):
            metadata, errors = _read_skill_metadata(path)
            self.assertEqual([], errors, path)
            discovered.append(metadata)
        self.assertTrue(any(
            item["name"] == "qa-risk-analysis" and item["capability"] == "risk_analysis"
            for item in discovered
        ))


if __name__ == "__main__":
    unittest.main()
