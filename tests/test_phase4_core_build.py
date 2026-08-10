from __future__ import annotations
import json
import io
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from qa import build_parser, load_confirmation_records, main, resolve_build_draft, validate_regression_expectations
from qa_core import BuildDocument, CoreBuildError, build_from_raw_input
from qa_core.validation import classify_source, final_validate_once, normalize_once, preflight_once, read_text_source, validate_output_directory
from qa_pipeline import BuildFailure, archive_artifacts, validate_formal_archive
from analysis_contract import ANALYSIS_SECTION_TITLES

RAW=ROOT/"tests/fixtures/raw_input_regression"
DRAFTS=ROOT/"tests/fixtures/build_document"

class Phase5DefaultCoreTests(unittest.TestCase):
    def handoff(self,name):
        path=ROOT/".qa-work"/"tests"/name/"build-draft.json"
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(DRAFTS/f"{name}.json",path)
        return path

    def formal_bundle(self,base):
        input_dir=base/"input"; input_dir.mkdir()
        requirement=input_dir/"requirement-source.md"; requirement.write_text("验证正式归档自包含。",encoding="utf-8")
        business=input_dir/"business.json"; business.write_text('{"rule":"归档后仍可验证"}',encoding="utf-8")
        first=input_dir/"requirements"/"rule.txt"; first.parent.mkdir(); first.write_text("第一来源规则",encoding="utf-8")
        second=input_dir/"screens"/"rule.txt"; second.parent.mkdir(); second.write_text("第二来源规则",encoding="utf-8")
        png=input_dir/"screen.png"; png.write_bytes(b"\x89PNG\r\n\x1a\n\xff")
        pdf=input_dir/"guide.pdf"; pdf.write_bytes(b"%PDF-1.7\n\xff")
        data=json.loads((DRAFTS/"wording-and-indicator.json").read_text(encoding="utf-8"))
        data["testcases"][0]["source_refs"]=[
            {"path":str(requirement),"excerpt":"验证正式归档自包含。"},
            {"path":str(business),"excerpt":"归档后仍可验证"},
            {"path":str(first),"excerpt":"第一来源规则"}, {"path":str(png)},
        ]
        data["testcases"][1]["source_refs"]=[
            {"path":str(requirement),"excerpt":"验证正式归档自包含。"},
            {"path":str(second),"excerpt":"第二来源规则"}, {"path":str(pdf)},
        ]
        draft=base/"build-draft.json"; draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
        output,index=base/"formal",base/"index.md"
        return input_dir,draft,output,index

    def test_default_cli_has_no_engine_and_uses_raw_contract(self):
        args=build_parser().parse_args(["build","--input","in","--output","out"])
        self.assertEqual("build",args.command)
        self.assertFalse(hasattr(args,"draft_file"))
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["build","--engine","legacy","--input","in","--output","out"])

    def test_cli_build_and_archive_resolve_internal_draft(self):
        with tempfile.TemporaryDirectory() as temp:
            for command in ("build","archive"):
                artifact=f"auto-{command}"
                draft=ROOT/".qa-work"/artifact/"build-draft.json"
                draft.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(DRAFTS/"simple-field.json",draft)
                output=Path(temp)/command
                argv=[command,"--input",str(RAW/"simple-field"),"--output",str(output),"--artifact-id",artifact]
                if command=="archive": argv.extend(["--index",str(Path(temp)/"index.md")])
                with self.subTest(command=command):
                    self.assertEqual(0,main(argv))
                    self.assertEqual(1,len(list(output.glob("*.xmind"))))
                    self.assertFalse(draft.exists())

    def test_cli_draft_resolution_errors_are_explicit(self):
        artifact="draft-resolution-test"
        work=ROOT/".qa-work"
        with tempfile.TemporaryDirectory() as temp:
            error=io.StringIO()
            with redirect_stderr(error):
                code=main(["build","--input",str(RAW/"simple-field"),"--output",str(Path(temp)/"missing"),"--artifact-id",artifact])
            self.assertEqual(1,code); self.assertIn("BuildDocument not found for artifact",error.getvalue())
            candidates=[work/name/artifact/"build-draft.json" for name in ("one","two")]
            for path in candidates: path.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(DRAFTS/"simple-field.json",path)
            try:
                with self.assertRaisesRegex(ValueError,"Multiple BuildDocument candidates"):
                    resolve_build_draft(ROOT,artifact)
            finally:
                for path in candidates: shutil.rmtree(path.parents[1],ignore_errors=True)
            invalid=work/artifact/"build-draft.json"; invalid.parent.mkdir(parents=True,exist_ok=True); invalid.write_text("[]",encoding="utf-8")
            error=io.StringIO()
            with redirect_stderr(error):
                code=main(["build","--input",str(RAW/"simple-field"),"--output",str(Path(temp)/"invalid"),"--artifact-id",artifact])
            self.assertEqual(1,code); self.assertIn("build-draft.json root must be an object",error.getvalue())

    def test_catalog_has_thirteen_success_and_four_blockers(self):
        expected=[json.loads(path.read_text(encoding="utf-8")) for path in RAW.glob("*/expected.json")]
        self.assertEqual(13,sum(item["expected_status"]=="passed" for item in expected))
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
            report=(output/"generation-report.md").read_text(encoding="utf-8")
            self.assertNotIn("formal_outputs",report); self.assertNotIn('"engine"',report)
            self.assertEqual(5,json.loads(report.split("```json",1)[1].split("```",1)[0])["output_file_count"])
            analysis=(output/"requirement-analysis-report.md").read_text(encoding="utf-8")
            self.assertEqual(list(ANALYSIS_SECTION_TITLES),re.findall(r"(?m)^## (.+)$",analysis))
            self.assertIn("当前证据未涉及",analysis)
            self.assertIn("- 需求：`requirement-source.md`",analysis)

    def test_sql_fixture_preserves_complete_executable_sql_in_markdown_and_xmind(self):
        sql = "select crm_receive_area_attribute from dwd_biz.dwd_biz_waybill_extend_td where waybill_number = ''"
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "sql-output"
            build_from_raw_input(
                ROOT,
                input_dir=RAW/"sql-explicit",
                draft_file=self.handoff("sql-explicit"),
                output_dir=output,
                artifact_id="sql-preservation",
            )
            markdown = (output/"testcase.xmind.md").read_text(encoding="utf-8")
            self.assertIn(sql, markdown)
            self.assertNotIn("select *", markdown.lower())
            with zipfile.ZipFile(output/"testcase.xmind") as archive:
                content = json.loads(archive.read("content.json").decode("utf-8"))

            def titles(node):
                return [node.get("title"), *(title for child in node.get("children", {}).get("attached", []) for title in titles(child))]

            self.assertTrue(any(sql in str(title) for title in titles(content[0]["rootTopic"])))

    def test_regression_command_enforces_all_cases_and_cleans_work(self):
        self.assertEqual(0,main(["regression"]))
        self.assertFalse((ROOT/".qa-work").exists())

    def test_confirmation_record_file_preserves_chinese_for_utf8_and_bom(self):
        sentences = (
            "字段权限明文、监控、敏感均需要验证。",
            "行权限包含不受限、条件受限、无权限。",
        )
        record = {
            "confirmation_id": "CONF-权限-20260807",
            "question": "Please confirm 权限范围 2026?",
            "user_answer": " ".join(sentences) + " Mixed ASCII 123，标点正常。",
            "normalized_conclusion": "；".join(sentences),
        }
        with tempfile.TemporaryDirectory(prefix="中文确认-路径-") as temp:
            root = Path(temp)
            for encoding in ("utf-8", "utf-8-sig"):
                with self.subTest(encoding=encoding):
                    source = root / f"确认-{encoding}.json"
                    output = root / f"user-confirmation-{encoding}.md"
                    source.write_text(json.dumps(record, ensure_ascii=False), encoding=encoding)
                    self.assertEqual(0, main(["confirm", "--output", str(output), "--record-file", str(source)]))
                    rendered = output.read_text(encoding="utf-8-sig")
                    for sentence in sentences:
                        self.assertIn(sentence, rendered)
                    self.assertNotIn("???", rendered)
                    self.assertIn(record["user_answer"], rendered)

    def test_confirmation_rejects_obvious_corruption_but_allows_question(self):
        valid = {"confirmation_id":"C1", "question":"是否继续?", "user_answer":"可以吗? 可以。", "normalized_conclusion":"可以。"}
        self.assertEqual([valid], load_confirmation_records(record_json=[json.dumps(valid, ensure_ascii=False)], record_files=[]))
        broken = dict(valid, user_answer="????????")
        with self.assertRaisesRegex(ValueError, "编码损坏"):
            load_confirmation_records(record_json=[json.dumps(broken)], record_files=[])

    def test_confirmation_stdin_is_not_a_public_cli_input(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["confirm", "--output", "confirmation.md", "--record-stdin"])

    def test_permission_profile_and_skill_keep_evidence_entry_boundary(self):
        profile=(ROOT/"rules/profiles/permission-security.md").read_text(encoding="utf-8")
        skill=(ROOT/"skills/qa-testcase-design/SKILL.md").read_text(encoding="utf-8")
        for marker in ("Profile 示例与真实入口", "不能作为某个 TC 的业务 Evidence", "真实入口数量只根据当前 Evidence 计算"):
            self.assertIn(marker, profile)
        for marker in ("入口结构规划", "2～5 个真实入口", "shared_entry_scope", "步骤文本不得再次拼接"):
            self.assertIn(marker, skill)

    def test_normalize_establishes_one_canonical_order_for_all_artifacts(self):
        dimensions = ("权限测试", "功能测试", "回归测试", "数据测试", "异常测试")
        points = ("场景C", "场景A", "场景E", "场景B", "场景D")
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp); input_dir = base / "input"; input_dir.mkdir()
            source = input_dir / "requirement-source.md"
            source.write_text("验证固定维度稳定排序。", encoding="utf-8")
            data = {
                "requirement": {"title":"顺序回归", "summary":"验证顺序", "confirmed_scope":["固定维度"], "analysis_sections":[]},
                "testcases": [
                    {
                        "testcase_id": "TC999",
                        "primary_dimension": dimension,
                        "business_path": [point],
                        "test_point": point,
                        "steps": [{"action":f"执行{point}操作", "expected_results":[f"{point}返回明确结果"]}],
                        "source_refs": [{"path":str(source), "excerpt":"验证固定维度稳定排序。"}],
                    }
                    for dimension, point in zip(dimensions, points)
                ],
            }
            document = BuildDocument.from_dict(json.loads(json.dumps(data, ensure_ascii=False)))
            normalize_once(document)
            expected_dimensions = ["功能测试", "数据测试", "异常测试", "权限测试", "回归测试"]
            expected_points = ["场景A", "场景B", "场景D", "场景C", "场景E"]
            expected_ids = [f"TC{index:03d}" for index in range(1, 6)]
            self.assertEqual(expected_dimensions, [item["primary_dimension"] for item in document.testcases])
            self.assertEqual(expected_points, [item["test_point"] for item in document.testcases])
            self.assertEqual(expected_ids, [item["testcase_id"] for item in document.testcases])

            draft = base / "build-draft.json"
            draft.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            output = base / "output"
            build_from_raw_input(ROOT, input_dir=input_dir, draft_file=draft, output_dir=output, artifact_id="canonical-order")
            markdown_ids = re.findall(r"(?m)^\s*- (TC\d{3})$", (output/"testcase.xmind.md").read_text(encoding="utf-8"))
            evidence_ids = re.findall(r"(?m)^## (TC\d{3})", (output/"evidence-traceability.md").read_text(encoding="utf-8"))
            with zipfile.ZipFile(output/"testcase.xmind") as archive:
                content = json.loads(archive.read("content.json").decode("utf-8"))
            def titles(node):
                return [node.get("title"), *(title for child in node.get("children", {}).get("attached", []) for title in titles(child))]
            xmind_ids = [title for title in titles(content[0]["rootTopic"]) if re.fullmatch(r"TC\d{3}", str(title))]
            self.assertEqual(expected_ids, markdown_ids)
            self.assertEqual(expected_ids, xmind_ids)
            self.assertEqual(expected_ids, evidence_ids)

    def test_normalize_is_stable_within_dimension_and_preserves_branch_order(self):
        source = RAW/"multi-entry"/"requirement-source.md"
        data = json.loads((DRAFTS/"multi-entry.json").read_text(encoding="utf-8"))
        first = json.loads(json.dumps(data["testcases"][0], ensure_ascii=False))
        second = json.loads(json.dumps(first, ensure_ascii=False))
        first["primary_dimension"] = second["primary_dimension"] = "权限测试"
        first["test_point"], second["test_point"] = "场景C", "场景D"
        functional_a = json.loads(json.dumps(first, ensure_ascii=False)); functional_a.update(primary_dimension="功能测试", test_point="场景A")
        functional_b = json.loads(json.dumps(first, ensure_ascii=False)); functional_b.update(primary_dimension="功能测试", test_point="场景B")
        original_branches = [item["name"] for item in first["entry_branches"]]
        document = BuildDocument.from_dict({"requirement":data["requirement"], "testcases":[first, functional_a, functional_b, second]})
        normalize_once(document)
        self.assertEqual(["场景A", "场景B", "场景C", "场景D"], [item["test_point"] for item in document.testcases])
        self.assertTrue(all([branch["name"] for branch in item["entry_branches"]] == original_branches for item in document.testcases))

    def test_unknown_dimension_sorts_last_and_still_blocks_preflight(self):
        data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        unknown=json.loads(json.dumps(data["testcases"][0],ensure_ascii=False)); unknown["primary_dimension"]="不存在的维度"
        document=BuildDocument.from_dict({"requirement":data["requirement"],"testcases":[unknown,data["testcases"][0]]})
        normalize_once(document)
        self.assertEqual("不存在的维度",document.testcases[-1]["primary_dimension"])
        issues=preflight_once(document,{(RAW/"simple-field"/"requirement-source.md").resolve()})
        self.assertIn("INVALID_PRIMARY_DIMENSION",{item["code"] for item in issues})

    def test_multi_entry_and_shared_global_satisfy_semantic_expectations(self):
        with tempfile.TemporaryDirectory() as temp:
            for name in ("multi-entry", "shared-global", "field-row-permission"):
                with self.subTest(name=name):
                    output=Path(temp)/name
                    result=build_from_raw_input(ROOT,input_dir=RAW/name,draft_file=self.handoff(name),output_dir=output,artifact_id=name)
                    expected=json.loads((RAW/name/"expected.json").read_text(encoding="utf-8"))
                    facts=validate_regression_expectations(result,output,expected)
                    self.assertEqual([],facts["semantic_errors"])
                    self.assertEqual(expected["required_entries"],facts["matched_entries"])

    def test_semantic_expectation_failures_are_specific(self):
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"shared"
            result=build_from_raw_input(ROOT,input_dir=RAW/"shared-global",draft_file=self.handoff("shared-global"),output_dir=output,artifact_id="shared")
            plain_output=Path(temp)/"multi"
            plain_result=build_from_raw_input(ROOT,input_dir=RAW/"multi-entry",draft_file=self.handoff("multi-entry"),output_dir=plain_output,artifact_id="multi")
            checks = (
                (output,result,{"required_entries":["不存在入口"]}, "missing required entries"),
                (output,result,{"required_dimensions":["权限测试"]}, "missing required dimensions"),
                (plain_output,plain_result,{"covers_simulation":True}, "simulation coverage not found"),
                (plain_output,plain_result,{"covers_formal":True}, "formal coverage not found"),
                (output,result,{"expected_testcase_count":2}, "expected testcase count 2"),
                (output,result,{"minimum_testcase_count":2}, "minimum testcase count 2"),
                (output,result,{"expected_file_count":4}, "expected file count 4"),
                (output,result,{"expected_xmind_count":2}, "expected XMind count 2"),
            )
            for case_output,case_result,expected,message in checks:
                with self.subTest(message=message):
                    facts=validate_regression_expectations(case_result,case_output,expected)
                    self.assertTrue(any(message in error for error in facts["semantic_errors"]),facts)

    def test_missing_requirement_and_evidence_block(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(CoreBuildError) as missing:
                build_from_raw_input(ROOT,input_dir=RAW/"missing-source",draft_file=self.handoff("missing-source"),output_dir=Path(temp)/"one",artifact_id="missing")
            self.assertIn("REQUIREMENT_SOURCE_MISSING",{i["code"] for i in missing.exception.issues})
            with self.assertRaises(CoreBuildError) as evidence:
                build_from_raw_input(ROOT,input_dir=RAW/"missing-evidence",draft_file=self.handoff("missing-evidence"),output_dir=Path(temp)/"two",artifact_id="evidence")
            self.assertIn("EVIDENCE_SOURCE_MISSING",{i["code"] for i in evidence.exception.issues})
            base=json.loads((DRAFTS/"missing-evidence.json").read_text(encoding="utf-8"))
            valid_path="tests/fixtures/raw_input_regression/missing-evidence/requirement-source.md"
            variants=(
                ("no-refs",lambda tc:tc.pop("source_refs"),"TC_SOURCE_REF_MISSING"),
                ("no-excerpt",lambda tc:tc.update(source_refs=[{"path":valid_path}]),"TC_EXCERPT_MISSING"),
                ("mismatch",lambda tc:tc.update(source_refs=[{"path":valid_path,"excerpt":"不存在的摘录"}]),"TC_EXCERPT_NOT_FOUND"),
            )
            for name,mutate,code in variants:
                with self.subTest(name=name):
                    data=json.loads(json.dumps(base,ensure_ascii=False)); mutate(data["testcases"][0])
                    draft=Path(temp)/name/"build-draft.json"; draft.parent.mkdir(); draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
                    with self.assertRaises(CoreBuildError) as blocked:
                        build_from_raw_input(ROOT,input_dir=RAW/"missing-evidence",draft_file=draft,output_dir=Path(temp)/f"out-{name}",artifact_id=name)
                    self.assertIn(code,{item["code"] for item in blocked.exception.issues})

    def test_per_testcase_evidence_preflight_rules(self):
        source=RAW/"wording-and-indicator"/"requirement-source.md"
        base=json.loads((DRAFTS/"wording-and-indicator.json").read_text(encoding="utf-8"))
        mutations=(
            ("missing refs",lambda d:d["testcases"][0].pop("source_refs"),"TC_SOURCE_REF_MISSING"),
            ("empty refs",lambda d:d["testcases"][0].update(source_refs=[]),"TC_SOURCE_REF_MISSING"),
            ("missing source",lambda d:d["testcases"][0]["source_refs"][0].update(path=""),"TC_SOURCE_INVALID"),
            ("missing excerpt",lambda d:d["testcases"][0]["source_refs"][0].pop("excerpt"),"TC_EXCERPT_MISSING"),
            ("empty excerpt",lambda d:d["testcases"][0]["source_refs"][0].update(excerpt="  "),"TC_EXCERPT_MISSING"),
            ("excerpt mismatch",lambda d:d["testcases"][0]["source_refs"][0].update(excerpt="含义相近但不是原文"),"TC_EXCERPT_NOT_FOUND"),
            ("partial coverage",lambda d:d["testcases"][1].update(source_refs=[]),"TC_SOURCE_REF_MISSING"),
        )
        for name,mutate,code in mutations:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False)); mutate(data)
                document=BuildDocument.from_dict(data); normalize_once(document)
                issues=preflight_once(document,{source.resolve()})
                self.assertIn(code,{item["code"] for item in issues})
                self.assertTrue(any("TC001" in item["message"] or "TC002" in item["message"] for item in issues))

    def test_evidence_whitespace_normalization_and_multiple_sources_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            requirement=Path(temp)/"requirement-source.md"
            confirmation=Path(temp)/"user-confirmation.md"
            requirement.write_text("第一项需要验证。\n\n第二项   也需要验证。\n",encoding="utf-8")
            confirmation.write_text("用户确认允许执行。\n",encoding="utf-8")
            data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
            data["testcases"][0]["source_refs"]=[
                {"path":str(requirement),"excerpt":"第一项需要验证。\n 第二项 也需要验证。"},
                {"path":str(confirmation),"excerpt":"用户确认允许执行。"},
            ]
            document=BuildDocument.from_dict(data); normalize_once(document)
            self.assertEqual([],preflight_once(document,{requirement.resolve(),confirmation.resolve()}))
            draft=Path(temp)/"build-draft.json"
            draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            output=Path(temp)/"out"
            build_from_raw_input(ROOT,input_dir=Path(temp),draft_file=draft,output_dir=output,artifact_id="multi-source")
            trace=(output/"evidence-traceability.md").read_text(encoding="utf-8")
            self.assertIn("### Source 2",trace)
            self.assertIn("第一项需要验证。 第二项 也需要验证。",trace)
            self.assertIn("用户确认允许执行。",trace)

    def test_source_classification_json_and_binary_evidence(self):
        for suffix in (".md",".txt",".json",".yaml",".yml",".csv",".sql",".log"):
            self.assertEqual("text",classify_source(Path("source"+suffix)))
        for suffix in (".png",".pdf",".xmind",".unknown"):
            self.assertEqual("binary",classify_source(Path("source"+suffix)))
        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp)/"input"; input_dir.mkdir()
            requirement=input_dir/"requirement-source.md"; requirement.write_text("验证结构化配置。",encoding="utf-8")
            business=input_dir/"business.json"; business.write_text('{"rule": "普通用户不可删除"}',encoding="utf-8")
            png=input_dir/"screen.png"; png.write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe")
            pdf=input_dir/"guide.pdf"; pdf.write_bytes(b"%PDF-1.7\n\xff\xfe")
            internal=input_dir/"build-draft.json"; internal.write_bytes(b"\xff\xfe")
            self.assertIsNone(read_text_source(png)); self.assertIsNone(read_text_source(pdf))
            data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
            data["testcases"][0]["source_refs"]=[
                {"path":str(requirement),"excerpt":"验证结构化配置。"},
                {"path":str(business),"excerpt":"普通用户不可删除"},
                {"path":str(png)},
            ]
            draft=Path(temp)/"draft"/"build-draft.json"; draft.parent.mkdir(); draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            output=Path(temp)/"out"
            result=build_from_raw_input(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,artifact_id="source-types")
            trace=(output/"evidence-traceability.md").read_text(encoding="utf-8")
            self.assertEqual("passed",result["status"]); self.assertIn("business.json",trace); self.assertIn("screen.png",trace)
            self.assertNotIn("build-draft.json",trace); self.assertIn("binary attachment",trace)
            document=BuildDocument.from_dict(data); normalize_once(document)
            paths={requirement.resolve(),business.resolve(),png.resolve()}
            texts={path:read_text_source(path) for path in paths}
            document.testcases[0]["source_refs"]=[{"path":str(png)}]
            issues=preflight_once(document,paths,texts)
            self.assertIn("TC_SOURCE_INVALID",{item["code"] for item in issues})
            document.testcases[0]["source_refs"]=[{"path":str(business),"excerpt":"不存在规则"}]
            issues=preflight_once(document,paths,texts)
            self.assertIn("TC_EXCERPT_NOT_FOUND",{item["code"] for item in issues})

    def test_invalid_utf8_text_source_has_business_error(self):
        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp)/"input"; input_dir.mkdir()
            (input_dir/"requirement-source.md").write_text("编码检查",encoding="utf-8")
            (input_dir/"broken.txt").write_bytes(b"\xff\xfe\xfa")
            draft=Path(temp)/"build-draft.json"; shutil.copy2(DRAFTS/"simple-field.json",draft)
            with self.assertRaises(CoreBuildError) as error:
                build_from_raw_input(ROOT,input_dir=input_dir,draft_file=draft,output_dir=Path(temp)/"out",artifact_id="bad-encoding")
            self.assertIn("SOURCE_TEXT_DECODE_FAILED",{item["code"] for item in error.exception.issues})

    def test_final_evidence_tc_set_rejects_missing_and_unknown(self):
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"out"
            build_from_raw_input(ROOT,input_dir=RAW/"wording-and-indicator",draft_file=self.handoff("wording-and-indicator"),output_dir=output,artifact_id="trace-set")
            trace_path=output/"evidence-traceability.md"
            original=trace_path.read_text(encoding="utf-8")
            tc2=original.index("## TC002")
            for name,text,message in (
                ("missing",original[:tc2],"missing testcase: TC002"),
                ("unknown",original.replace("## TC002","## TC099"),"unknown testcase: TC099"),
            ):
                with self.subTest(name=name):
                    trace_path.write_text(text,encoding="utf-8")
                    with self.assertRaisesRegex(ValueError,message):
                        final_validate_once(output,repository_root=ROOT)
            trace_path.write_text(original,encoding="utf-8")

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

    def test_formal_archive_is_self_contained_after_source_deletion(self):
        with tempfile.TemporaryDirectory() as temp:
            input_dir,draft,output,index=self.formal_bundle(Path(temp))
            archive_artifacts(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,index_path=index,artifact_id="self-contained")
            trace=(output/"evidence-traceability.md").read_text(encoding="utf-8")
            self.assertNotIn(str(input_dir),trace); self.assertNotIn(".qa-work",trace); self.assertNotRegex(trace,r"- Source: `[A-Za-z]:[/\\]")
            sources=json.loads((output/"manifest.json").read_text(encoding="utf-8"))["source_files"]
            self.assertEqual(6,len(sources)); self.assertIn("evidence/rule.txt",sources); self.assertIn("evidence/rule-2.txt",sources)
            self.assertIn("evidence/business.json",sources); self.assertIn("evidence/screen.png",sources); self.assertIn("evidence/guide.pdf",sources)
            self.assertEqual(2,trace.count("evidence/requirement-source.md"))
            self.assertEqual(1,len(list((output/"evidence").glob("requirement-source.md"))))
            shutil.rmtree(input_dir)
            self.assertEqual("self-contained",validate_formal_archive(output)["artifact_id"])
            self.assertIn("self-contained",index.read_text(encoding="utf-8"))

    def test_formal_evidence_safety_and_tc_set_failures(self):
        with tempfile.TemporaryDirectory() as temp:
            input_dir,draft,output,index=self.formal_bundle(Path(temp))
            archive_artifacts(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,index_path=index,artifact_id="safety")
            trace_path=output/"evidence-traceability.md"; original=trace_path.read_text(encoding="utf-8")
            source=next((output/"evidence").glob("*.json")); original_bytes=source.read_bytes()
            cases=(
                ("absolute",original.replace("evidence/requirement-source.md",str((output/"evidence/requirement-source.md").resolve()).replace("\\","/"),1),"ARCHIVE_EVIDENCE_ABSOLUTE_PATH"),
                ("escape",original.replace("evidence/requirement-source.md","../requirement-source.md",1),"ARCHIVE_EVIDENCE_PATH_ESCAPE"),
                ("missing",original.replace("evidence/requirement-source.md","evidence/not-found.md",1),"ARCHIVE_EVIDENCE_MISSING"),
                ("missing-tc",original[:original.index("## TC002")],"ARCHIVE_VALIDATION_FAILED"),
                ("unknown-tc",original.replace("## TC002","## TC099"),"ARCHIVE_VALIDATION_FAILED"),
            )
            for name,text,code in cases:
                with self.subTest(name=name):
                    trace_path.write_text(text,encoding="utf-8")
                    with self.assertRaises(BuildFailure) as error: validate_formal_archive(output)
                    self.assertIn(code,{item["code"] for item in error.exception.issues})
            trace_path.write_text(original,encoding="utf-8")
            source.write_bytes(original_bytes+b"tampered")
            with self.assertRaises(BuildFailure) as error: validate_formal_archive(output)
            self.assertIn("ARCHIVE_EVIDENCE_HASH_MISMATCH",{item["code"] for item in error.exception.issues})

    def test_formal_publish_failures_leave_archive_and_index_unchanged(self):
        scenarios=(
            ("validation","qa_pipeline.validate_formal_archive",BuildFailure("validation failed")),
            ("copy","qa_pipeline.shutil.copy2",PermissionError("copy failed")),
            ("index-prepare","qa_pipeline._prepare_index",BuildFailure("index prepare failed")),
            ("index-replace","qa_pipeline._replace_index",PermissionError("index replace failed")),
        )
        for name,target,error in scenarios:
            with self.subTest(name=name),tempfile.TemporaryDirectory() as temp:
                base=Path(temp); input_dir,draft,output,index=self.formal_bundle(base)
                index.write_text("# existing index\n",encoding="utf-8"); before=index.read_bytes()
                with patch(target,side_effect=error),self.assertRaises((BuildFailure,PermissionError)):
                    archive_artifacts(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,index_path=index,artifact_id=name)
                self.assertFalse(output.exists()); self.assertEqual(before,index.read_bytes())
                self.assertEqual([],list(base.glob(f".{output.name}.staging-*")))

    def test_existing_formal_archive_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp); input_dir,draft,output,index=self.formal_bundle(base)
            output.mkdir(); marker=output/"keep.txt"; marker.write_text("keep",encoding="utf-8")
            with self.assertRaises(BuildFailure) as error:
                archive_artifacts(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,index_path=index,artifact_id="existing")
            self.assertIn("ARCHIVE_ALREADY_EXISTS",{item["code"] for item in error.exception.issues})
            self.assertEqual("keep",marker.read_text(encoding="utf-8")); self.assertFalse(index.exists())

if __name__=="__main__": unittest.main()
