from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa import main, resolve_artifact_context


class ArtifactIdentityContextTests(unittest.TestCase):
    def create_draft(self, root: Path, artifact_id: str, *, nested: str | None = None) -> Path:
        parent = root / ".qa-work"
        if nested:
            parent /= nested
        draft = parent / artifact_id / "build-draft.json"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("{}", encoding="utf-8")
        return draft.resolve()

    def test_explicit_artifact_id_matches_strictly(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            requested = self.create_draft(root, "case-v2")
            self.create_draft(root, "other")
            artifact_id, draft = resolve_artifact_context(root, root / "input", "case-v2")
            self.assertEqual("case-v2", artifact_id)
            self.assertEqual(requested, draft)

    def test_omitted_id_prefers_input_directory_name(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            expected = self.create_draft(root, "case")
            self.create_draft(root, "case-v2")
            artifact_id, draft = resolve_artifact_context(root, root / "case", None)
            self.assertEqual("case", artifact_id)
            self.assertEqual(expected, draft)

    def test_omitted_id_recovers_unique_versioned_draft(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            expected = self.create_draft(root, "case-v2")
            artifact_id, draft = resolve_artifact_context(root, root / "case", None)
            self.assertEqual("case-v2", artifact_id)
            self.assertEqual(expected, draft)

    def test_multiple_drafts_require_explicit_artifact_id(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.create_draft(root, "case-v1")
            self.create_draft(root, "case-v2")
            with self.assertRaises(ValueError) as failed:
                resolve_artifact_context(root, root / "case", None)
            message = str(failed.exception)
            self.assertIn("Available artifact IDs: case-v1, case-v2", message)
            self.assertIn("Pass --artifact-id explicitly", message)

    def test_missing_explicit_id_never_falls_back(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.create_draft(root, "case-v2")
            with self.assertRaises(ValueError) as failed:
                resolve_artifact_context(root, root / "case", "missing")
            self.assertIn("BuildDocument not found for artifact: missing", str(failed.exception))
            self.assertNotIn("case-v2", str(failed.exception))

    def test_recovered_identity_is_passed_to_lint_build_and_archive(self) -> None:
        recovered_draft = Path("C:/temporary/.qa-work/case-v2/build-draft.json")
        commands = (
            (
                ["lint", "--input", "case"],
                "lint_draft",
                {"status": "passed", "issues": [], "warnings": []},
            ),
            (["build", "--input", "case", "--output", "out"], "build_from_raw_input", {"status": "passed"}),
            (["archive", "--input", "case", "--output", "out"], "archive_artifacts", {"status": "passed"}),
        )
        for argv, target, result in commands:
            with self.subTest(command=argv[0]), patch(
                "qa.resolve_artifact_context", return_value=("case-v2", recovered_draft)
            ), patch(f"qa.{target}", return_value=result) as action, redirect_stdout(io.StringIO()):
                self.assertEqual(0, main(argv))
                self.assertEqual("case-v2", action.call_args.kwargs["artifact_id"])
                self.assertEqual(recovered_draft, action.call_args.kwargs["draft_file"])


if __name__ == "__main__":
    unittest.main()
