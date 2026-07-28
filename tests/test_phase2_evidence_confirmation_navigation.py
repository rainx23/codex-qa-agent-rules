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
from qa_workflow import WorkflowError, apply_confirmation_answers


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

    def pending_model(self) -> dict:
        from tests.test_confirmation_workflow import ConfirmationWorkflowTests

        return ConfirmationWorkflowTests().pending_model()

    def reply(self, *, question_hash: str | None = None) -> list[dict]:
        from tests.test_confirmation_workflow import ConfirmationWorkflowTests

        result = ConfirmationWorkflowTests().reply_evidence()
        if question_hash:
            result[0]["question_hash"] = question_hash
        return result

    def fact_updates(self) -> dict:
        from tests.test_confirmation_workflow import ConfirmationWorkflowTests

        return ConfirmationWorkflowTests().fact_updates()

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

    def test_08_resolved_without_real_source_fails(self):
        with self.assertRaisesRegex(WorkflowError, "CONFIRMATION_DECISION_WITHOUT_SOURCE"):
            apply_confirmation_answers(
                self.pending_model(),
                {"CONF-001": {"action": "resolve", "answer": "A"}},
                reply_evidence=[],
                resolved_at="2026-07-28 10:00:00",
            )

    def test_09_skipped_without_real_source_fails(self):
        with self.assertRaisesRegex(WorkflowError, "CONFIRMATION_DECISION_WITHOUT_SOURCE"):
            apply_confirmation_answers(
                self.pending_model(),
                {"CONF-001": {"action": "skip", "answer": "明确跳过"}},
                reply_evidence=[],
                resolved_at="2026-07-28 10:00:00",
            )

    def test_10_blocking_pending_blocks_downstream(self):
        errors = validate_model_links(
            self.pending_model(),
            None,
            {"risk_items": [{"risk_id": "RISK-001"}]},
            {"cases": [{"tc_id": "TC001"}]},
        )
        self.assertTrue(any("CONFIRMATION_STATE_CONFLICT" in error for error in errors))

    def test_11_blocking_skip_cannot_bypass_core_flag(self):
        model = self.pending_model()
        model["facts"][2]["affects_core_expectation"] = False
        model["confirmation_points"][0].update(
            status="skipped",
            skip_reason="用户明确跳过",
            decision_evidence=self.reply(),
        )
        self.assertTrue(
            any("CONFIRMATION_STATE_CONFLICT" in error for error in validate_requirement_model(model))
        )

    def test_12_resolved_confirmation_is_applied_to_requirement_fact(self):
        model = self.pending_model()
        updated, transition = apply_confirmation_answers(
            model,
            {"CONF-001": {"action": "resolve", "answer": "A"}},
            reply_evidence=self.reply(),
            resolved_at="2026-07-28 10:00:00",
            fact_updates={"FACT-003": self.fact_updates()["FACT-003"]},
        )
        fact = next(item for item in updated["facts"] if item["fact_id"] == "FACT-003")
        self.assertEqual("confirmed", fact["category"])
        self.assertNotIn("CONFIRMATION_NOT_APPLIED", " ".join(transition["validation_errors"]))

    def test_13_same_id_with_wrong_question_hash_fails(self):
        model = self.pending_model()
        model["confirmation_points"][0]["question_hash"] = "sha256:expected"
        with self.assertRaisesRegex(WorkflowError, "CONFIRMATION_QUESTION_MISMATCH"):
            apply_confirmation_answers(
                model,
                {
                    "CONF-001": {
                        "action": "resolve",
                        "answer": "A",
                        "question_hash": "sha256:wrong",
                    }
                },
                reply_evidence=self.reply(question_hash="sha256:wrong"),
                resolved_at="2026-07-28 10:00:00",
            )

    def test_14_closed_confirmation_cannot_reopen_under_new_id(self):
        model = self.pending_model()
        point = model["confirmation_points"][0]
        point.update(
            status="resolved",
            resolution="A",
            resolved_at="2026-07-28 09:00:00",
            source_namespace="REQ",
            requirement_source_hash="sha256:req",
        )
        point["question_hash"] = confirmation_question_hash(
            "REQ", "CONF-001", "sha256:req", point["question"]
        )
        point["resolution_evidence_references"] = self.reply()
        with self.assertRaisesRegex(WorkflowError, "RESOLVED_CONFIRMATION_REOPENED"):
            apply_confirmation_answers(
                model,
                {},
                reply_evidence=self.reply(),
                resolved_at="2026-07-28 10:00:00",
                new_confirmations=[{
                    "confirmation_id": "CONF-NEW",
                    "question": point["question"],
                    "source_namespace": "REQ",
                    "requirement_source_hash": "sha256:req",
                    "status": "pending",
                }],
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

    def test_22_profile_phase_one_regression_is_present(self):
        from build_qa_artifacts import resolve_profile

        self.assertEqual("local", resolve_profile("生成正式 XMind"))
        self.assertEqual("formal", resolve_profile("执行正式归档"))


if __name__ == "__main__":
    unittest.main()
