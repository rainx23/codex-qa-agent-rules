from __future__ import annotations
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from qa import build_parser, main
from qa_core import CoreBuildError, build_from_raw_input
from qa_core.validation import validate_output_directory
from qa_pipeline import archive_artifacts

RAW=ROOT/"tests/fixtures/raw_input_regression"
DRAFTS=ROOT/"tests/fixtures/build_document"

class Phase5DefaultCoreTests(unittest.TestCase):
    def handoff(self,name):
        path=ROOT/".qa-work"/"tests"/name/"build-draft.json"
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(DRAFTS/f"{name}.json",path)
        return path

    def test_default_cli_has_no_engine_and_uses_raw_contract(self):
        args=build_parser().parse_args(["build","--input","in","--output","out","--draft-file","draft"])
        self.assertEqual("build",args.command)
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["build","--engine","legacy","--input","in","--output","out"])

    def test_catalog_has_twelve_success_and_four_blockers(self):
        expected=[json.loads(path.read_text(encoding="utf-8")) for path in RAW.glob("*/expected.json")]
        self.assertEqual(12,sum(item["expected_status"]=="passed" for item in expected))
        self.assertEqual(4,sum(item["expected_status"]=="blocked" for item in expected))
        allowed={"requirement-source.md","user-confirmation.md","expected.json"}
        for directory in RAW.iterdir(): self.assertTrue({p.name for p in directory.iterdir()}<=allowed)

    def test_default_build_publishes_exact_five_and_validate_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"out"
            result=build_from_raw_input(ROOT,input_dir=RAW/"simple-field",draft_file=self.handoff("simple-field"),output_dir=output,artifact_id="phase5")
            self.assertEqual(5,len(result["files"]))
            self.assertEqual(1,len(list(output.glob("*.xmind"))))
            self.assertEqual("passed",validate_output_directory(output,repository_root=ROOT)["status"])
            self.assertTrue(all(item["count"]==1 for item in result["stages"]))

    def test_regression_command_enforces_all_cases_and_cleans_work(self):
        self.assertEqual(0,main(["regression"]))
        self.assertFalse((ROOT/".qa-work").exists())

    def test_missing_requirement_and_evidence_block(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(CoreBuildError) as missing:
                build_from_raw_input(ROOT,input_dir=RAW/"missing-source",draft_file=self.handoff("missing-source"),output_dir=Path(temp)/"one",artifact_id="missing")
            self.assertIn("REQUIREMENT_SOURCE_MISSING",{i["code"] for i in missing.exception.issues})
            with self.assertRaises(CoreBuildError) as evidence:
                build_from_raw_input(ROOT,input_dir=RAW/"missing-evidence",draft_file=self.handoff("missing-evidence"),output_dir=Path(temp)/"two",artifact_id="evidence")
            self.assertIn("EVIDENCE_SOURCE_MISSING",{i["code"] for i in evidence.exception.issues})

    def test_formal_reuses_one_core_build(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); output=root/"formal"; index=root/"index.md"
            result=archive_artifacts(ROOT,input_dir=RAW/"simple-field",draft_file=self.handoff("simple-field"),output_dir=output,index_path=index,artifact_id="formal-min")
            self.assertEqual(1,result["preflight_count"])
            self.assertEqual(1,result["xmind_count"])
            audit=json.loads((output/"archive-audit.json").read_text(encoding="utf-8"))
            self.assertEqual(0,audit["formal_preflight_count"])
            self.assertEqual(0,audit["additional_xmind_count"])
            self.assertEqual(1,len(list(output.glob("*.xmind"))))

if __name__=="__main__": unittest.main()
