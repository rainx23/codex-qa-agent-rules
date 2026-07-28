from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build_qa_artifacts import BuildFailure, _validate_output_profile
from qa_contracts import validate_requirement_model
from qa_validation import validate_markdown_file, validate_xmind_archive
from validate_delivery_summary import validate_summary


FIXTURE = (
    ROOT / "tests" / "fixtures" / "failed_real_runs"
    / "main_20260725_ad_hoc_build"
)


class FailedRealRunRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = json.loads(
            (FIXTURE / "inventory.json").read_text(encoding="utf-8")
        )

    def test_01_migrated_files_match_original_hashes(self):
        for item in self.inventory["files"]:
            with self.subTest(path=item["fixture_path"]):
                path = FIXTURE / item["fixture_path"]
                self.assertEqual(item["size"], path.stat().st_size)
                self.assertEqual(
                    item["sha256"],
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                )

    def test_02_temp_source_python_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary)
            (output / "artifact.xmind").write_bytes(
                (FIXTURE / "manifest-target.xmind").read_bytes()
            )
            (output / "run_build.py").write_text(
                (FIXTURE / "run_build.py.txt").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(BuildFailure, "TEMPORARY_SCRIPT_CREATED"):
                _validate_output_profile(
                    output, "local", {"xmind": output / "artifact.xmind"}
                )

    def test_03_ad_hoc_builder_bypasses_official_entry(self):
        text = (FIXTURE / "run_build.py.txt").read_text(encoding="utf-8")
        self.assertIn("from qa_artifact_builder import", text)
        self.assertNotIn("from build_qa_artifacts import build_artifacts", text)
        self.assertIn("write_text(", text)

    def test_04_two_xmind_and_workbook_suffix_are_preserved(self):
        xmind = list(FIXTURE.glob("*.xmind"))
        self.assertEqual(2, len(xmind))
        original_names = {
            item["original_path"] for item in self.inventory["files"]
        }
        self.assertTrue(
            any(name.endswith("_workbook.xmind") for name in original_names)
        )

    def test_05_manifest_targets_incomplete_xmind(self):
        manifest = json.loads((FIXTURE / "manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(str(manifest["xmind_path"]).endswith(".xmind"))
        incomplete = validate_xmind_archive(FIXTURE / "manifest-target.xmind")
        complete = validate_xmind_archive(FIXTURE / "duplicate-workbook.xmind")
        self.assertEqual(0, incomplete["tc_count"])
        self.assertEqual(9, complete["tc_count"])

    def test_06_markdown_and_manifest_xmind_tc_count_mismatch(self):
        outline = validate_markdown_file(FIXTURE / "artifact.xmind.md")
        workbook = validate_xmind_archive(FIXTURE / "manifest-target.xmind")
        self.assertEqual(9, len(outline.tc_nodes))
        self.assertNotEqual(len(outline.tc_nodes), workbook["tc_count"])

    def test_07_validator_failure_cannot_have_success_summary(self):
        payload = json.loads(
            (FIXTURE / "delivery-summary.json").read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            manifest = Path(temporary) / "manifest.json"
            data = json.loads((FIXTURE / "manifest.json").read_text(encoding="utf-8"))
            data.update(
                validation_status="failed",
                analysis_model_paths=[],
                testcase_model_path=None,
                xmind_md_path=None,
                xmind_path=None,
            )
            manifest.write_text(
                json.dumps(data, ensure_ascii=False), encoding="utf-8"
            )
            errors = validate_summary(payload["markdown"], manifest)
        self.assertTrue(any("FALSE_SUCCESS_SUMMARY" in error for error in errors))

    def test_08_success_status_was_hardcoded(self):
        text = (FIXTURE / "run_build.py.txt").read_text(encoding="utf-8")
        self.assertRegex(text, r'"Requirement Model":\s*"通过"')
        self.assertIn("if manifest_errors:", text)
        self.assertIn("render_delivery_summary(", text)

    def test_09_local_run_contains_formal_only_files(self):
        originals = {item["original_path"] for item in self.inventory["files"]}
        self.assertTrue(any(path.endswith("/manifest.json") for path in originals))
        self.assertTrue(
            any(path.endswith("/delivery-summary.json") for path in originals)
        )

    def test_10_skipped_confirmation_has_no_user_source(self):
        requirement = json.loads(
            (FIXTURE / "requirement-analysis.json").read_text(encoding="utf-8")
        )
        point = next(
            item for item in requirement["confirmation_points"]
            if item["confirmation_id"] == "CONF-001"
        )
        self.assertEqual("skipped", point["status"])
        decision = point["decision_evidence"][0]
        self.assertEqual("user_confirmation", decision["source_type"])
        self.assertFalse(decision.get("source_id"))
        self.assertFalse(decision.get("snapshot_path"))
        self.assertFalse(decision.get("source_record_id"))
        self.assertFalse(decision.get("content_hash"))
        self.assertTrue(
            any(
                "UNAUTHORIZED_CONFIRMATION_SKIP" in error
                or "CONFIRMATION_STATE_CONFLICT" in error
                for error in validate_requirement_model(requirement)
            )
        )

    def test_11_xmind_depth_first_tc_order_is_not_continuous(self):
        result = validate_xmind_archive(FIXTURE / "duplicate-workbook.xmind")
        titles: list[str] = []

        def collect(node: dict):
            if re.fullmatch(r"TC\d{3}", node["title"]):
                titles.append(node["title"])
            for child in node["children"]:
                collect(child)

        collect(result["tree"])
        self.assertEqual(9, len(titles))
        self.assertNotEqual(
            [f"TC{index:03d}" for index in range(1, 10)],
            titles,
        )

    def test_12_fixture_contains_no_executable_python(self):
        self.assertEqual([], list(FIXTURE.rglob("*.py")))


if __name__ == "__main__":
    unittest.main()
