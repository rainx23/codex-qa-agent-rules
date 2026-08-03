from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_manifest
from qa_artifact_builder import build_models, render_analysis_report, render_xmind_markdown
from qa_contracts import read_rule_version
from qa_validation import validate_markdown_text


MODELS = ROOT / "tests" / "fixtures" / "models"


class SingleSourceRenderingTests(unittest.TestCase):
    def load(self, name: str) -> dict:
        return json.loads((MODELS / name).read_text(encoding="utf-8"))

    def models(self):
        return build_models(
            self.load("requirement-analysis.json"),
            self.load("risk-coverage-matrix.json"),
            self.load("testcase-model.json"),
            diff_source=self.load("diff-impact.json"),
        )

    def test_report_fixed_sections_and_versions_are_renderer_owned(self):
        text = render_analysis_report(self.models(), read_rule_version(ROOT))
        markers = [
            "报告模式：需求与Diff联动",
            "Schema Version: 2.0.0",
            f"Rule Version: {read_rule_version(ROOT)}",
            "# 本次分析范围",
            "## 规则拆解",
            "## 证据来源",
            "## 待确认点",
            "## 风险点",
            "## 测试维度扫描",
            "## 测试点摘要",
            "## 需求-Diff-测试点追踪矩阵",
        ]
        positions = [text.index(marker) for marker in markers]
        self.assertEqual(sorted(positions), positions)

    def test_traceability_rows_are_rendered_directly_from_models(self):
        text = render_analysis_report(self.models(), read_rule_version(ROOT))
        self.assertIn("- 未发现明确疑似缺陷。", text)
        self.assertIn(
            "| REQ-POINT-001 | 需求原文 | CHG-001 | 已覆盖 | RISK-001 | TC001 |",
            text,
        )
        self.assertIn(
            "| REQ-POINT-002 | 需求原文 | CHG-002 | 已覆盖 | RISK-002 | TC002 |",
            text,
        )

    def test_xmind_markdown_uses_testcase_model_steps_and_expectations(self):
        models = self.models()
        text = render_xmind_markdown(models.testcase)
        outline = validate_markdown_text(text)
        self.assertEqual({"TC001", "TC002"}, {item.title for item in outline.tc_nodes})
        for case in models.testcase["cases"]:
            for value in [*case["steps"], *case["expected_results"]]:
                self.assertIn(f"- {value}", text)

    def test_manifest_validation_reuses_one_markdown_outline(self):
        original = validate_manifest.validate_markdown_file
        with patch.object(
            validate_manifest, "validate_markdown_file", wraps=original
        ) as parser:
            _, errors = validate_manifest.validate_manifest_file(
                ROOT / "tests" / "fixtures" / "artifacts" / "manifest-example.json"
            )
        self.assertEqual([], errors)
        parser.assert_called_once()


if __name__ == "__main__":
    unittest.main()
