from __future__ import annotations

import contextlib
import io
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from qa_repo import ci_check, release, validate_workflow


class CiAndRepositoryModeTests(unittest.TestCase):
    def test_ci_workflow_static_contract(self):
        path = ROOT / ".github/workflows/qa-rules-validation.yml"
        self.assertTrue(path.is_file())
        self.assertEqual([], validate_workflow(path))

    def test_push_and_pull_request_paths_cover_all_governed_content(self):
        text=(ROOT/".github/workflows/qa-rules-validation.yml").read_text(encoding="utf-8")
        path_sets=[set(re.findall(r'"([^"]+)"',raw)) for raw in re.findall(r"paths:\s*\[([^\]]+)\]",text)]
        self.assertEqual(2,len(path_sets)); self.assertEqual(path_sets[0],path_sets[1])
        self.assertTrue({"CODEBUDDY.md",".codebuddy/**","docs/**","testcases/**"}<=path_sets[0])

    def test_release_ci_check_has_no_repository_mode_config_dependency(self):
        self.assertFalse((ROOT / "rules-repository.json").exists())
        self.assertEqual([], ci_check(ROOT))

    def test_ci_runs_one_complete_release_chain(self):
        text = (ROOT / ".github/workflows/qa-rules-validation.yml").read_text(encoding="utf-8")
        self.assertEqual(1, text.count("python scripts/qa_repo.py release"))
        self.assertNotIn("python scripts/qa.py regression", text)
        self.assertNotIn("python -m unittest discover", text)
        self.assertNotIn("python scripts/qa_repo.py formal-scan", text)
        self.assertIn("git diff --exit-code", text)

    def test_release_reports_failing_stage_and_stops(self):
        output = io.StringIO()
        with mock.patch("qa_repo.compile_check", return_value=["broken"]), \
             mock.patch("qa_repo.regression_check") as regression, \
             contextlib.redirect_stdout(output):
            self.assertEqual(["compile: broken"], release(ROOT))
        self.assertIn("[compile] failed", output.getvalue())
        regression.assert_not_called()


if __name__ == "__main__":
    unittest.main()
