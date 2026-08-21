from __future__ import annotations
import re
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXPECTED={"qa-requirement-review","qa-requirement-analysis","qa-code-diff-analysis","qa-testcase-design","qa-artifact-validation","qa-orchestrator","qa-risk-analysis"}

class SkillLocalizationTests(unittest.TestCase):
    def test_exact_seven_skills_are_localized_and_agent_enabled(self):
        skills={path.name for path in (ROOT/"skills").iterdir() if path.is_dir()}
        self.assertEqual(EXPECTED,skills)
        for name in skills:
            text=(ROOT/"skills"/name/"SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(text,r"^---\nname: [a-z0-9-]+\ndescription: .+\n---\n")
            description=text.split("description: ",1)[1].splitlines()[0]
            self.assertRegex(description,r"[\u4e00-\u9fff]")
            self.assertRegex(description,r"[A-Za-z]")
            agent=(ROOT/"skills"/name/"agents/openai.yaml").read_text(encoding="utf-8")
            self.assertIn(f"$"+name,agent)

if __name__=="__main__": unittest.main()
