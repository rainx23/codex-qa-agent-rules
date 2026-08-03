from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from md_to_xmind import convert_outline
from qa_artifact_builder import build_models, render_testcase_outline, render_xmind_markdown
from qa_contracts import (
    confirmation_question_hash,
    validate_model_links,
    validate_requirement_model,
    validate_testcase_model,
)
from qa_model_normalizer import NormalizationError, normalize_source_models
from qa_validation import (
    navigation_details_from_xmind,
    shared_entry_scope_details,
    testcase_details,
)


FIXTURES = ROOT / "tests" / "fixtures" / "one_pass_real_style"
MODELS = ROOT / "tests" / "fixtures" / "models"
SOURCE = FIXTURES / "source.md"
SOURCE_RELATIVE = SOURCE.relative_to(ROOT).as_posix()


class Phase2ContractsTests(unittest.TestCase):
    def load(self, directory: Path, name: str) -> dict:
        return json.loads((directory / name).read_text(encoding="utf-8"))

    def semantic_models(self) -> tuple[dict, dict, dict]:
        return (
            self.load(FIXTURES, "requirement-semantic.json"),
            self.load(FIXTURES, "risk-semantic.json"),
            self.load(FIXTURES, "testcase-semantic.json"),
        )

    def normalize(
        self,
        requirement: dict,
        risk: dict,
        testcase: dict,
        *,
        source_files: list[str] | None = None,
        source_ids: list[str] | None = None,
        output_dir: Path | None = None,
    ):
        return normalize_source_models(
            requirement,
            risk,
            testcase,
            root=ROOT,
            source_files=source_files or [SOURCE_RELATIVE],
            source_ids=source_ids or ["REQ-SOURCE"],
            generated_at="2026-07-28 10:00:00",
            output_dir=output_dir,
            profile="formal",
        )

    def test_01_normalizer_covers_requirement_facts(self):
        requirement, risk, testcase = self.semantic_models()
        normalized, _, _, _ = self.normalize(requirement, risk, testcase)
        evidence = normalized["facts"][0]["evidence_references"][0]
        self.assertEqual("REQ-SOURCE", evidence["source_id"])
        self.assertRegex(evidence["captured_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

    def test_02_normalizer_covers_scope_dispositions(self):
        requirement, risk, testcase = self.semantic_models()
        reference = copy.deepcopy(requirement["facts"][0]["evidence_references"][0])
        requirement["scope_dispositions"] = [{
            "scope_id": "S-1",
            "scope_name": "范围",
            "disposition": "in_scope",
            "reason": "需求明确",
            "evidence_references": [reference],
        }]
        normalized, _, _, _ = self.normalize(requirement, risk, testcase)
        self.assertEqual(
            "REQ-SOURCE",
            normalized["scope_dispositions"][0]["evidence_references"][0]["source_id"],
        )

    def test_03_normalizer_covers_risk_items(self):
        requirement, risk, testcase = self.semantic_models()
        _, normalized, _, _ = self.normalize(requirement, risk, testcase)
        self.assertTrue(normalized["risk_items"][0]["evidence_references"])
        self.assertEqual(
            "REQ-SOURCE",
            normalized["risk_items"][0]["evidence_references"][0]["source_id"],
        )

    def test_04_normalizer_covers_all_confirmation_evidence_aliases(self):
        requirement, risk, testcase = self.semantic_models()
        reference = copy.deepcopy(requirement["facts"][0]["evidence_references"][0])
        requirement["confirmation_points"] = [{
            "confirmation_id": "CONF-X",
            "question": "是否确认？",
            "status": "resolved",
            "decision_evidence_references": [copy.deepcopy(reference)],
            "resolution_evidence_references": [copy.deepcopy(reference)],
        }]
        normalized, _, _, _ = self.normalize(requirement, risk, testcase)
        point = normalized["confirmation_points"][0]
        self.assertNotIn("decision_evidence_references", point)
        for field in ("decision_evidence", "resolution_evidence_references"):
            self.assertEqual("REQ-SOURCE", point[field][0]["source_id"])
            self.assertEqual("CONF-X", point[field][0]["confirmation_id"])

    def test_05_requirement_and_confirmation_sources_are_independent(self):
        requirement, risk, testcase = self.semantic_models()
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            confirmation = Path(temporary) / "confirmation.md"
            confirmation.write_text("用户确认：使用订单摘要入口。\n", encoding="utf-8")
            normalized, _, _, _ = self.normalize(
                requirement,
                risk,
                testcase,
                source_files=[SOURCE_RELATIVE, confirmation.relative_to(ROOT).as_posix()],
                source_ids=["REQ-SOURCE", "CONF-SOURCE"],
            )
        registry = normalized["source_registry"]
        self.assertEqual(["REQ-SOURCE", "CONF-SOURCE"], [item["source_id"] for item in registry])
        self.assertNotEqual(registry[0]["content_hash"], registry[1]["content_hash"])

    def test_06_unregistered_evidence_source_fails(self):
        requirement, risk, testcase = self.semantic_models()
        requirement["facts"][0]["evidence_references"][0]["source_id"] = "OLD-SOURCE"
        with self.assertRaises(NormalizationError) as raised:
            self.normalize(requirement, risk, testcase)
        self.assertIn(
            "SOURCE_NOT_IN_CURRENT_INVOCATION",
            {item["error_code"] for item in raised.exception.issues},
        )

    def test_07_output_directory_cannot_be_source(self):
        requirement, risk, testcase = self.semantic_models()
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary)
            source = output / "source.md"
            source.write_text(SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
            with self.assertRaises(NormalizationError) as raised:
                self.normalize(
                    requirement,
                    risk,
                    testcase,
                    source_files=[source.relative_to(ROOT).as_posix()],
                    output_dir=output,
                )
        self.assertIn(
            "SOURCE_MODEL_INSIDE_OUTPUT_DIR",
            {item["error_code"] for item in raised.exception.issues},
        )

    def shared_models(self):
        requirement = self.load(FIXTURES, "requirement-semantic.json")
        risk = self.load(FIXTURES, "risk-environment-shared-scope-semantic.json")
        testcase = self.load(FIXTURES, "testcase-environment-shared-scope-semantic.json")
        return build_models(requirement, risk, testcase)

    def test_15_shared_scope_has_stable_group_and_tc_binding(self):
        models = self.shared_models()
        group = models.testcase["shared_entry_scope"]["groups"][0]
        case = models.testcase["cases"][0]
        self.assertEqual(group["group_id"], case["shared_scope_group_id"])
        self.assertIn(case["tc_id"], group["applies_to_tc_ids"])

    def test_16_tc_cannot_inherit_unrelated_scope(self):
        models = self.shared_models()
        models.testcase["cases"][0]["shared_scope_group_id"] = "SCOPE-001-G999"
        self.assertTrue(
            any(
                "TESTCASE_INHERITS_UNRELATED_SCOPE" in error
                for error in validate_testcase_model(models.testcase)
            )
        )

    def test_17_outline_and_markdown_restore_same_navigation(self):
        models = self.shared_models()
        outline = render_testcase_outline(models.testcase)
        reparsed = render_testcase_outline(models.testcase)
        self.assertEqual(testcase_details(outline), testcase_details(reparsed))
        self.assertEqual(
            shared_entry_scope_details(outline),
            shared_entry_scope_details(reparsed),
        )

    def test_18_validator_restores_navigation_from_xmind(self):
        models = self.shared_models()
        outline = render_testcase_outline(models.testcase)
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            markdown = Path(temporary) / "case.xmind.md"
            xmind = Path(temporary) / "case.xmind"
            markdown.write_text(render_xmind_markdown(models.testcase), encoding="utf-8")
            convert_outline(markdown, outline, xmind)
            restored = navigation_details_from_xmind(xmind)
        self.assertEqual(testcase_details(outline), restored["testcases"])
        self.assertEqual(shared_entry_scope_details(outline), restored["shared_entry_scope"])

    def current_models(self):
        return (
            self.load(MODELS, "requirement-analysis.json"),
            self.load(MODELS, "risk-coverage-matrix.json"),
            self.load(MODELS, "testcase-model.json"),
        )

    def test_19_tc_ids_follow_final_outline_depth_first_order(self):
        models = build_models(*self.current_models())
        outline = render_testcase_outline(models.testcase)
        expected = [f"TC{index:03d}" for index in range(1, len(outline.tc_nodes) + 1)]
        self.assertEqual(expected, [node.title for node in outline.tc_nodes])

    def test_20_markdown_and_xmind_tc_order_match(self):
        models = build_models(*self.current_models())
        outline = render_testcase_outline(models.testcase)
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            markdown = Path(temporary) / "case.xmind.md"
            xmind = Path(temporary) / "case.xmind"
            markdown.write_text(render_xmind_markdown(models.testcase), encoding="utf-8")
            convert_outline(markdown, outline, xmind)
            xmind_order = navigation_details_from_xmind(xmind)["tc_order"]
        self.assertEqual([node.title for node in outline.tc_nodes], xmind_order)

    def test_21_renderer_preserves_ordered_model_order(self):
        models = build_models(*self.current_models())
        model_order = [case["tc_id"] for case in models.testcase["cases"]]
        outline_order = [
            node.title for node in render_testcase_outline(models.testcase).tc_nodes
        ]
        self.assertEqual(model_order, outline_order)

if __name__ == "__main__":
    unittest.main()
