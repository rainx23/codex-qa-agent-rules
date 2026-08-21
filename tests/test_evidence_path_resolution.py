from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_core import CoreBuildError, build_from_raw_input
from qa_core.build import _prepare_document, _resolve_evidence_source


EXCERPT = "将客户列表中的“客户简称”调整为“客户名称”，查询行为不变。"


class EvidencePathResolutionTests(unittest.TestCase):
    def make_case(self, base: Path, raw_path: str) -> tuple[Path, Path, Path, Path]:
        workspace = base / "workspace"
        repository_root = workspace / "rule" / "codex-qa-agent-rules"
        repository_root.mkdir(parents=True)
        input_dir = workspace / "qa-inputs" / "case"
        input_dir.mkdir(parents=True)
        requirement = input_dir / "requirement-source.md"
        requirement.write_text(EXCERPT + "\n", encoding="utf-8")
        data = json.loads(
            (ROOT / "tests/fixtures/build_document/simple-field.json").read_text(encoding="utf-8")
        )
        data["testcases"][0]["source_refs"][0]["path"] = raw_path
        draft = base / "draft" / "build-draft.json"
        draft.parent.mkdir()
        draft.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return repository_root, input_dir, requirement, draft

    def run_build(
        self, base: Path, repository_root: Path, input_dir: Path, draft: Path,
    ) -> tuple[dict, Path]:
        output = base / "output"
        result = build_from_raw_input(
            repository_root,
            input_dir=input_dir,
            draft_file=draft,
            output_dir=output,
            artifact_id="path-resolution",
        )
        return result, output

    def test_input_directory_relative_path_builds_markdown_and_xmind(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repository_root, input_dir, requirement, draft = self.make_case(
                base, "requirement-source.md"
            )
            result, output = self.run_build(base, repository_root, input_dir, draft)
            self.assertEqual("passed", result["status"])
            self.assertTrue((output / "testcase.xmind.md").is_file())
            self.assertTrue((output / "testcase.xmind").is_file())
            trace = (output / "evidence-traceability.md").read_text(encoding="utf-8")
            self.assertIn(str(requirement.resolve()), trace)

    def test_absolute_path_remains_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repository_root, input_dir, requirement, draft = self.make_case(base, "placeholder")
            data = json.loads(draft.read_text(encoding="utf-8"))
            data["testcases"][0]["source_refs"][0]["path"] = str(requirement.resolve())
            draft.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            result, output = self.run_build(base, repository_root, input_dir, draft)
            self.assertEqual("passed", result["status"])
            self.assertTrue((output / "testcase.xmind").is_file())

    def test_missing_relative_path_fails_before_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repository_root, input_dir, _, draft = self.make_case(base, "missing.md")
            output = base / "output"
            with self.assertRaises(CoreBuildError) as failed:
                build_from_raw_input(
                    repository_root, input_dir=input_dir, draft_file=draft,
                    output_dir=output, artifact_id="missing",
                )
            self.assertIn("EVIDENCE_SOURCE_MISSING", {item["code"] for item in failed.exception.issues})
            self.assertIn("Evidence source not found", str(failed.exception))
            self.assertFalse(output.exists())
            self.assertFalse((repository_root / ".qa-work").exists())

    def test_workspace_relative_path_with_external_input_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repository_root, input_dir, _, draft = self.make_case(
                base, "qa-inputs/case/requirement-source.md"
            )
            result, output = self.run_build(base, repository_root, input_dir, draft)
            self.assertEqual("passed", result["status"])
            self.assertEqual(5, len([path for path in output.iterdir() if path.is_file()]))

    def test_all_supported_source_ref_locations_are_normalized(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repository_root, input_dir, requirement, draft = self.make_case(
                base, "requirement-source.md"
            )
            data = json.loads(draft.read_text(encoding="utf-8"))
            ref = {"path": "requirement-source.md", "excerpt": EXCERPT}
            data["requirement_facts"] = [{
                "fact_id": "RF-001", "type": "behavior", "title": "字段名称调整",
                "source_refs": [dict(ref)],
            }]
            data["scenario_requirements"] = [{
                "scenario_id": "SC-001", "title": "字段展示", "example": "客户名称",
                "source_refs": [dict(ref)],
            }]
            draft.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            document, _, _ = _prepare_document(
                repository_root=repository_root,
                input_dir=input_dir,
                draft_file=draft,
                artifact_id="multiple-locations",
            )
            expected = str(requirement.resolve())
            self.assertEqual(expected, document.testcases[0]["source_refs"][0]["path"])
            self.assertEqual(expected, document.requirement_facts[0]["source_refs"][0]["path"])
            self.assertEqual(expected, document.scenario_requirements[0]["source_refs"][0]["path"])

    def test_stale_absolute_path_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            stale = str((base / "deleted" / "requirement-source.md").resolve())
            repository_root, input_dir, _, draft = self.make_case(base, stale)
            with self.assertRaises(CoreBuildError) as failed:
                _prepare_document(
                    repository_root=repository_root,
                    input_dir=input_dir,
                    draft_file=draft,
                    artifact_id="stale-absolute",
                )
            self.assertEqual(["EVIDENCE_SOURCE_MISSING"], [
                item["code"] for item in failed.exception.issues
            ])

    def test_multiple_exact_candidates_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            workspace = base / "workspace"
            input_dir = workspace / "project" / "input"
            first = input_dir / "x.txt"
            second = input_dir / "project" / "input" / "x.txt"
            for path in (first, second):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("source", encoding="utf-8")
            with self.assertRaises(CoreBuildError) as failed:
                _resolve_evidence_source(
                    "project/input/x.txt",
                    input_dir=input_dir,
                    repository_root=workspace / "repo",
                    source_paths={first.resolve(), second.resolve()},
                )
            self.assertEqual("EVIDENCE_SOURCE_AMBIGUOUS", failed.exception.issues[0]["code"])


if __name__ == "__main__":
    unittest.main()
