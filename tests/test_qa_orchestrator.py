from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_repo import _read_skill_metadata, validate_skill_metadata


class QAOrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.skill_dir = ROOT / "skills" / "qa-orchestrator"
        self.skill_text = (self.skill_dir / "SKILL.md").read_text(encoding="utf-8")

    def test_orchestrator_files_exist(self) -> None:
        for relative in ("SKILL.md", "skill-meta.yaml", "agents/openai.yaml"):
            self.assertTrue((self.skill_dir / relative).is_file(), relative)
        self.assertTrue((ROOT / ".codebuddy/skills/qa-orchestrator/SKILL.md").is_file())

    def test_orchestrator_metadata_is_valid_internal_planning_capability(self) -> None:
        self.assertEqual([], validate_skill_metadata(self.skill_dir))
        metadata, errors = _read_skill_metadata(self.skill_dir / "skill-meta.yaml")
        self.assertEqual([], errors)
        self.assertEqual("workflow_planning", metadata["capability"])
        self.assertEqual("WorkflowPlan", metadata["output"][0])

    def test_orchestrator_can_discover_existing_metadata_without_skill_bodies(self) -> None:
        metadata = []
        for path in sorted((ROOT / "skills").glob("*/skill-meta.yaml")):
            value, errors = _read_skill_metadata(path)
            self.assertEqual([], errors, path)
            metadata.append(value)
        capabilities = {
            value["capability"]
            for value in metadata
            if value["capability"] != "workflow_planning"
        }
        self.assertTrue({
            "requirement_analysis", "impact_analysis", "testcase_generation",
            "testcase_validation", "quality_analysis",
        }.issubset(capabilities))
        self.assertIn("skills/*/skill-meta.yaml", self.skill_text)
        self.assertIn("不要读取其他 Skill 的 `SKILL.md`", self.skill_text)

    def test_matching_precedence_and_related_skill_rule_are_explicit(self) -> None:
        positions = [
            self.skill_text.index("1. `capability`"),
            self.skill_text.index("2. `usage`"),
            self.skill_text.index("3. `description`"),
            self.skill_text.index("4. `priority`"),
        ]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("`related_skills` 只表达弱关联，不得自动加入 Workflow", self.skill_text)
        self.assertIn("`capability: workflow_planning` 视为内部规划能力", self.skill_text)

    def test_workflow_plan_contract_and_four_scenarios_are_present(self) -> None:
        for field in ("task_type:", "confidence:", "steps:", "order:", "skill:", "purpose:", "input:", "output:"):
            self.assertIn(field, self.skill_text)
        for task_type in ("requirement_analysis", "testcase_generation", "impact_analysis", "testcase_validation"):
            self.assertIn(f"task_type: {task_type}", self.skill_text)
        for model in ("RequirementModel", "RequirementAnalysisModel", "ChangeSetModel", "ImpactAnalysisModel", "TestCaseModel", "ValidationReportModel"):
            self.assertIn(model, self.skill_text)
        self.assertNotIn("requirement-analysis-report.md", self.skill_text)
        self.assertNotIn("testcase.xmind", self.skill_text)

    def test_orchestrator_is_plan_only_and_framework_free(self) -> None:
        self.assertIn("只生成工作流计划（WorkflowPlan）", self.skill_text)
        self.assertIn("不得执行计划中的 Skill", self.skill_text)
        self.assertNotIn("LangChain", self.skill_text)
        self.assertNotIn("LangGraph", self.skill_text)
        self.assertIn("不得实现状态管理、执行器、多 Agent 通信或重试机制", self.skill_text)


if __name__ == "__main__":
    unittest.main()
