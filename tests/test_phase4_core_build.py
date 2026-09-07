from __future__ import annotations
import json
import io
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from qa import build_parser, load_confirmation_records, main, resolve_build_draft, validate_regression_expectations
from qa_core import BuildDocument, CoreBuildError, build_from_raw_input, lint_draft
from qa_core.validation import classify_source, final_validate_once, normalize_once, preflight_once, read_text_source, validate_output_directory
from qa_pipeline import BuildFailure, archive_artifacts, validate_formal_archive, validate_testcase_index
from analysis_contract import ANALYSIS_SECTION_TITLES

RAW=ROOT/"tests/fixtures/raw_input_regression"
DRAFTS=ROOT/"tests/fixtures/build_document"
GOLDEN_E2E="requirement-coverage-contract"

def outline_testcase_ids(nodes):
    ids=[]
    def visit(node):
        if re.fullmatch(r"TC\d{3}",str(node.get("title"))): ids.append(node["title"])
        for child in node.get("children",[]): visit(child)
    for node in nodes: visit(node)
    return ids

def artifact_testcase_ids(output):
    markdown_ids=re.findall(r"(?m)^\s*- (TC\d{3})$",(output/"testcase.xmind.md").read_text(encoding="utf-8"))
    evidence_ids=re.findall(r"(?m)^## (TC\d{3})",(output/"evidence-traceability.md").read_text(encoding="utf-8"))
    with zipfile.ZipFile(output/"testcase.xmind") as archive:
        content=json.loads(archive.read("content.json").decode("utf-8"))
    def titles(node):
        return [node.get("title"),*(title for child in node.get("children",{}).get("attached",[]) for title in titles(child))]
    xmind_ids=[title for title in titles(content[0]["rootTopic"]) if re.fullmatch(r"TC\d{3}",str(title))]
    return markdown_ids,xmind_ids,evidence_ids

def order_testcase(point,group,dimension="功能测试",**values):
    testcase={
        "primary_dimension":dimension,
        "business_path":[group],
        "test_point":point,
        "steps":[{"action":f"执行{point}","expected_results":[f"页面显示{point}对应结果"]}],
    }
    testcase.update(values)
    return testcase

def planned_dimensions(*,included=("功能测试",),excluded=()):
    return [
        {
            "dimension":dimension,
            "status":"included" if dimension in included else "excluded" if dimension in excluded else "not_applicable",
            "reason":f"测试规划依据：{dimension}",
        }
        for dimension in ("功能测试","数据测试","异常测试","权限测试","非功能测试","回归测试","SQL验证")
    ]

class Phase5DefaultCoreTests(unittest.TestCase):
    def handoff(self,name):
        path=ROOT/".qa-work"/"tests"/name/"build-draft.json"
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(DRAFTS/f"{name}.json",path)
        return path

    def lint_handoff(self,artifact,data):
        path=ROOT/".qa-work"/"lint-tests"/artifact/"build-draft.json"
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
        return path

    def run_lint(self,input_dir,artifact):
        output,error=io.StringIO(),io.StringIO()
        with redirect_stdout(output),redirect_stderr(error):
            code=main(["lint","--input",str(input_dir),"--artifact-id",artifact])
        payload=json.loads((output if code==0 else error).getvalue())
        return code,payload

    def cleanup_lint_handoff(self,draft):
        shutil.rmtree(draft.parent,ignore_errors=True)
        for parent in (draft.parent.parent,ROOT/".qa-work"):
            try: parent.rmdir()
            except OSError: pass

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
        lint_args=build_parser().parse_args(["lint","--input","in","--artifact-id","draft-one"])
        self.assertEqual("lint",lint_args.command)
        self.assertFalse(hasattr(lint_args,"draft_file"))
        self.assertFalse(hasattr(lint_args,"output"))
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["build","--engine","legacy","--input","in","--output","out"])

    def test_lint_valid_draft_is_read_only_and_preserves_handoff(self):
        artifact="lint-read-only"
        data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        before=draft.read_bytes()
        try:
            code,payload=self.run_lint(RAW/"simple-field",artifact)
            self.assertEqual(0,code)
            self.assertEqual("passed",payload["status"])
            self.assertEqual([],payload["issues"])
            self.assertTrue(draft.is_file())
            self.assertEqual(before,draft.read_bytes())
            self.assertEqual(["build-draft.json"],[path.name for path in draft.parent.iterdir()])
            self.assertEqual([],list(draft.parent.rglob("*.xmind")))
        finally:
            self.cleanup_lint_handoff(draft)

    def test_lint_detects_deterministic_technical_errors_before_build(self):
        base=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        cases=(
            ("ui-literal",lambda d:d["testcases"][0]["steps"][0].update(action="页面显示「1333,130..."),"MARKDOWN_VALIDATION_FAILED"),
            ("truncation",lambda d:d["testcases"][0]["steps"][0].update(action="检查其他场景..."),"MARKDOWN_VALIDATION_FAILED"),
            ("compressed",lambda d:d["testcases"][0]["steps"][0].update(action="分别打开A弹窗、B弹窗检查"),"MARKDOWN_VALIDATION_FAILED"),
            ("fuzzy",lambda d:d["testcases"][0]["steps"][0].update(expected_results=["页面无异常"]),"MARKDOWN_VALIDATION_FAILED"),
            ("source-refs",lambda d:d["testcases"][0].update(source_refs=[]),"TC_SOURCE_REF_MISSING"),
            ("excerpt",lambda d:d["testcases"][0]["source_refs"][0].update(excerpt="源文件中不存在的摘录"),"TC_EXCERPT_NOT_FOUND"),
            ("dimension",lambda d:d["testcases"][0].update(primary_dimension="不存在维度"),"INVALID_PRIMARY_DIMENSION"),
            ("expected",lambda d:d["testcases"][0]["steps"][0].update(expected_results=[]),"UNOBSERVABLE_EXPECTED"),
            ("entry-branch",lambda d:d["testcases"][0].update(steps=[],entry_branches=[{"name":"","steps":[{"action":"执行入口一操作","expected_results":["页面显示入口一结果"]}]},{"name":"入口二","steps":[{"action":"执行入口二操作","expected_results":["页面显示入口二结果"]}]}]),"ENTRY_BRANCH_NOT_EXECUTABLE"),
        )
        for name,mutate,expected_code in cases:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False)); mutate(data)
                artifact=f"lint-invalid-{name}"; draft=self.lint_handoff(artifact,data)
                try:
                    code,payload=self.run_lint(RAW/"simple-field",artifact)
                    self.assertEqual(1,code)
                    self.assertEqual("failed",payload["status"])
                    self.assertIn(expected_code,{item["code"] for item in payload["issues"]})
                    self.assertTrue(all(item["category"]=="technical" for item in payload["issues"]))
                    self.assertTrue(draft.is_file())
                finally:
                    self.cleanup_lint_handoff(draft)

    def test_lint_business_blocking_uses_exit_two(self):
        artifact="lint-business-blocking"
        data=json.loads((DRAFTS/"unresolved-blocking.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        try:
            code,payload=self.run_lint(RAW/"unresolved-blocking",artifact)
            self.assertEqual(2,code)
            self.assertEqual("blocked",payload["status"])
            blocking=next(item for item in payload["issues"] if item["code"]=="UNRESOLVED_BLOCKING")
            self.assertEqual("business_blocking",blocking["category"])
            self.assertTrue(draft.is_file())
        finally:
            self.cleanup_lint_handoff(draft)

    def test_lint_invalid_document_root_is_technical_and_keeps_draft(self):
        artifact="lint-invalid-root"
        draft=ROOT/".qa-work"/"lint-tests"/artifact/"build-draft.json"
        draft.parent.mkdir(parents=True,exist_ok=True)
        draft.write_text("[]",encoding="utf-8")
        try:
            code,payload=self.run_lint(RAW/"simple-field",artifact)
            self.assertEqual(1,code)
            self.assertEqual("failed",payload["status"])
            self.assertEqual("LINT_REQUEST_FAILED",payload["issues"][0]["code"])
            self.assertEqual("technical",payload["issues"][0]["category"])
            self.assertTrue(draft.is_file())
        finally:
            self.cleanup_lint_handoff(draft)

    def test_dimension_scope_lint_enforces_excluded_and_not_applicable(self):
        base=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        cases=(
            ("included",planned_dimensions(),0,None),
            ("excluded",planned_dimensions(included=(),excluded=("功能测试",)),1,"EXCLUDED_DIMENSION_HAS_TESTCASE"),
            ("not-applicable",planned_dimensions(included=()),1,"TESTCASE_OUTSIDE_DIMENSION_SCOPE"),
            ("included-without-own-tc",planned_dimensions(included=("功能测试","回归测试")),0,None),
            ("incomplete",planned_dimensions()[:-1],1,"DIMENSION_SCOPE_INCOMPLETE"),
            ("invalid-status",[{**item,"status":"maybe"} if item["dimension"]=="功能测试" else item for item in planned_dimensions()],1,"DIMENSION_SCOPE_INVALID"),
            ("missing-reason",[{**item,"reason":""} if item["dimension"]=="功能测试" else item for item in planned_dimensions()],1,"DIMENSION_SCOPE_INVALID"),
        )
        for name,scope,expected_exit,expected_code in cases:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False)); data["dimension_scope"]=scope
                artifact=f"lint-dimension-scope-{name}"; draft=self.lint_handoff(artifact,data)
                try:
                    code,payload=self.run_lint(RAW/"simple-field",artifact)
                    self.assertEqual(expected_exit,code)
                    if expected_code:
                        self.assertIn(expected_code,{item["code"] for item in payload["issues"]})
                        self.assertTrue(all(item["category"]=="technical" for item in payload["issues"]))
                    else:
                        self.assertEqual("passed",payload["status"])
                finally:
                    self.cleanup_lint_handoff(draft)

    def test_legacy_draft_derives_only_used_dimensions_as_included(self):
        data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        self.assertNotIn("dimension_scope",data)
        document=BuildDocument.from_dict(data); normalize_once(document)
        statuses={item["dimension"]:item["status"] for item in document.dimension_scope}
        self.assertEqual("included",statuses["功能测试"])
        self.assertTrue(all(statuses[dimension]=="not_applicable" for dimension in statuses if dimension!="功能测试"))
        self.assertEqual("legacy_derived",document.generation_metadata["dimension_scope_mode"])

    def test_profile_file_cannot_be_testcase_business_evidence(self):
        data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        data["dimension_scope"]=planned_dimensions()
        data["testcases"][0]["source_refs"]=[{
            "path":str(ROOT/"rules/profiles/web-ui.md"),
            "excerpt":"只扫描需求、Diff、代码或历史缺陷命中的能力",
        }]
        artifact="lint-profile-is-not-evidence"; draft=self.lint_handoff(artifact,data)
        try:
            code,payload=self.run_lint(RAW/"simple-field",artifact)
            self.assertEqual(1,code)
            self.assertIn("EVIDENCE_SOURCE_MISSING",{item["code"] for item in payload["issues"]})
        finally:
            self.cleanup_lint_handoff(draft)

    def test_direct_evidence_maps_export_to_functional_and_supports_nonfunctional(self):
        cases=(
            ("功能测试","用户可将当前筛选结果导出为文件。","点击导出当前筛选结果","生成包含当前筛选结果的文件"),
            ("数据测试","金额精度按四舍五入保留四位小数。","输入金额1.23456元并提交","金额显示为1.2346元"),
            ("异常测试","接口返回500时页面展示服务暂不可用提示。","模拟接口返回500","页面显示服务暂不可用提示"),
            ("非功能测试","本次修改1280px viewport下的responsive布局。","在1280px viewport打开页面","目标区域按新responsive布局排列"),
        )
        with tempfile.TemporaryDirectory() as temp:
            for index,(dimension,evidence,action,expected) in enumerate(cases):
                with self.subTest(dimension=dimension):
                    input_dir=Path(temp)/f"input-{index}"; input_dir.mkdir()
                    source=input_dir/"requirement-source.md"; source.write_text(evidence,encoding="utf-8")
                    data={
                        "requirement":{"title":f"{dimension}证据"},
                        "fact_candidate_groups":[],
                        "dimension_scope":planned_dimensions(included=(dimension,)),
                        "testcases":[order_testcase(dimension,dimension,dimension,source_refs=[{"path":str(source),"excerpt":evidence}],steps=[{"action":action,"expected_results":[expected]}])],
                    }
                    artifact=f"lint-risk-supported-{index}"; draft=self.lint_handoff(artifact,data)
                    try:
                        code,payload=self.run_lint(input_dir,artifact)
                        self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                    finally:
                        self.cleanup_lint_handoff(draft)

    def test_boundary_and_metric_success_criteria_gate_four_regressions(self):
        numeric=json.loads((DRAFTS/"numeric-boundaries.json").read_text(encoding="utf-8"))
        self.assertEqual(
            "请补充字段的最小值、最大值、边界是否包含，以及超出范围后的处理方式。",
            numeric["blocking_questions"][0]["question"],
        )
        numeric_draft=self.lint_handoff("lint-vague-boundary",numeric)
        try:
            code,payload=self.run_lint(RAW/"numeric-boundaries","lint-vague-boundary")
            self.assertEqual(2,code); self.assertEqual("blocked",payload["status"])
            self.assertIn("UNRESOLVED_BLOCKING",{item["code"] for item in payload["issues"]})
        finally:
            self.cleanup_lint_handoff(numeric_draft)

        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp)/"clear-boundary"; input_dir.mkdir()
            source=input_dir/"requirement-source.md"
            evidence="字段允许输入 1~100，包含 1 和 100；输入 0 或 101 时提示「请输入1-100之间的整数」。"
            source.write_text(evidence,encoding="utf-8")
            clear_boundary={
                "requirement":{"title":"明确数值边界"},
                "fact_candidate_groups":[],
                "dimension_scope":planned_dimensions(included=("数据测试","异常测试")),
                "testcases":[
                    order_testcase("合法边界 1 和 100","数值边界","数据测试",source_refs=[{"path":str(source),"excerpt":evidence}],steps=[{"action":"分别输入 1 和 100 后提交","expected_results":["输入 1 或 100 时均提交成功"]}]),
                    order_testcase("边界外 0 和 101","数值边界","异常测试",source_refs=[{"path":str(source),"excerpt":evidence}],steps=[{"action":"分别输入 0 和 101 后提交","expected_results":["输入 0 或 101 时页面提示「请输入1-100之间的整数」"]}]),
                ],
            }
            boundary_draft=self.lint_handoff("lint-clear-boundary",clear_boundary)
            try:
                code,payload=self.run_lint(input_dir,"lint-clear-boundary")
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
            finally:
                self.cleanup_lint_handoff(boundary_draft)

            vague_metric_dir=Path(temp)/"vague-metric"; vague_metric_dir.mkdir()
            metric_source=vague_metric_dir/"requirement-source.md"
            metric_evidence="验证指标值与口径一致。"
            metric_source.write_text(metric_evidence,encoding="utf-8")
            vague_metric={
                "requirement":{"title":"模糊指标口径"},
                "fact_candidate_groups":[],
                "blocking_questions":[{"question":"请补充指标的计算公式、统计范围或其他可用于判断结果正确性的明确规则。"}],
                "dimension_scope":planned_dimensions(included=("数据测试",)),
                "testcases":[order_testcase("指标口径","指标","数据测试",source_refs=[{"path":str(metric_source),"excerpt":metric_evidence}],steps=[{"action":"查看指标","expected_results":["指标值与口径一致"]}])],
            }
            metric_draft=self.lint_handoff("lint-vague-metric",vague_metric)
            try:
                code,payload=self.run_lint(vague_metric_dir,"lint-vague-metric")
                self.assertEqual(2,code); self.assertEqual("blocked",payload["status"])
                self.assertIn("UNRESOLVED_BLOCKING",{item["code"] for item in payload["issues"]})
                self.assertNotIn("SQL",vague_metric["blocking_questions"][0]["question"])
            finally:
                self.cleanup_lint_handoff(metric_draft)

        metric=json.loads((DRAFTS/"metric-without-sql.json").read_text(encoding="utf-8"))
        metric_document=BuildDocument.from_dict(json.loads(json.dumps(metric,ensure_ascii=False)))
        normalize_once(metric_document)
        statuses={item["dimension"]:item["status"] for item in metric_document.dimension_scope}
        self.assertEqual("included",statuses["数据测试"])
        self.assertEqual("not_applicable",statuses["SQL验证"])
        metric_draft=self.lint_handoff("lint-clear-metric-without-sql",metric)
        try:
            code,payload=self.run_lint(RAW/"metric-without-sql","lint-clear-metric-without-sql")
            self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
        finally:
            self.cleanup_lint_handoff(metric_draft)

    def test_scenario_contract_lint_checks_coverage_example_and_evidence_without_digit_heuristics(self):
        base=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        base["dimension_scope"]=planned_dimensions()
        source_ref=json.loads(json.dumps(base["testcases"][0]["source_refs"][0],ensure_ascii=False))
        contract={"scenario_id":"field-label","title":"字段文案展示","example":"客户名称","source_refs":[source_ref]}
        cases=[]
        valid=json.loads(json.dumps(base,ensure_ascii=False)); valid["scenario_requirements"]=[contract]; valid["testcases"][0]["scenario_refs"]=["field-label"]
        cases.append(("valid",valid,0,None))
        uncovered=json.loads(json.dumps(valid,ensure_ascii=False)); uncovered["testcases"][0]["scenario_refs"]=[]
        cases.append(("uncovered",uncovered,1,"REQUIRED_SCENARIO_NOT_COVERED"))
        missing_example=json.loads(json.dumps(valid,ensure_ascii=False)); missing_example["scenario_requirements"][0]["example"]="客户全称"
        cases.append(("missing-example",missing_example,1,"REQUIRED_SCENARIO_EXAMPLE_MISSING"))
        invalid_evidence=json.loads(json.dumps(valid,ensure_ascii=False)); invalid_evidence["scenario_requirements"][0]["source_refs"][0]["excerpt"]="未由TC Evidence支持"
        cases.append(("invalid-evidence",invalid_evidence,1,"SCENARIO_CONTRACT_INVALID"))
        hidden_title=json.loads(json.dumps(valid,ensure_ascii=False)); hidden_title["scenario_requirements"][0]["title"]="具体客户名称场景"
        cases.append(("hidden-title",hidden_title,1,"REQUIRED_SCENARIO_TITLE_NOT_VISIBLE"))
        no_contract=json.loads(json.dumps(base,ensure_ascii=False)); no_contract["testcases"][0]["scenario_refs"]=["field-label"]
        cases.append(("refs-without-contract",no_contract,1,"SCENARIO_CONTRACT_INVALID"))
        for name,data,expected_exit,expected_code in cases:
            with self.subTest(name=name):
                artifact=f"lint-scenario-{name}"; draft=self.lint_handoff(artifact,data)
                try:
                    code,payload=self.run_lint(RAW/"simple-field",artifact)
                    self.assertEqual(expected_exit,code)
                    if expected_code:
                        self.assertIn(expected_code,{item["code"] for item in payload["issues"]})
                    else:
                        self.assertEqual("passed",payload["status"])
                finally:
                    self.cleanup_lint_handoff(draft)

    def test_lint_fail_fix_lint_pass_then_single_build_and_validate(self):
        artifact="lint-fix-build"
        data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        data["testcases"][0]["steps"][0]["action"]="页面显示「1333,1300万9...」，其他情况..."
        draft=self.lint_handoff(artifact,data)
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                first,payload=self.run_lint(RAW/"simple-field",artifact)
                self.assertEqual(1,first); self.assertEqual("failed",payload["status"])
                data["testcases"][0]["steps"][0]["action"]="页面显示「1333,1300万9...」，左右数值可见位数保持一致。"
                draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
                second,payload=self.run_lint(RAW/"simple-field",artifact)
                self.assertEqual(0,second); self.assertEqual("passed",payload["status"])
                self.assertTrue(draft.is_file())
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/"simple-field"),"--output",str(output),"--artifact-id",artifact]))
                    self.assertEqual(0,main(["validate","--input",str(output)]))
                self.assertFalse(draft.exists())
                self.assertEqual(5,len([path for path in output.iterdir() if path.is_file()]))
                self.assertEqual(1,len(list(output.glob("*.xmind"))))
            finally:
                self.cleanup_lint_handoff(draft)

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

    def test_catalog_has_twenty_one_success_and_five_blockers(self):
        expected=[json.loads(path.read_text(encoding="utf-8")) for path in RAW.glob("*/expected.json")]
        self.assertEqual(21,sum(item["expected_status"]=="passed" for item in expected))
        self.assertEqual(5,sum(item["expected_status"]=="blocked" for item in expected))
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

    def test_ui_literal_ellipsis_build_preserves_real_text_in_all_artifacts(self):
        expected_values=(
            "初始列宽下买卖时额显示为「1333,1300万999」",
            "第一次收缩后买卖时额显示为「1333,1300万9...」",
            "第二次收缩后买卖时额显示为「1333,1300万...」",
            "继续收缩后买卖时额显示为「133...,130...」",
        )
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"ui-literal-output"
            result=build_from_raw_input(
                ROOT,
                input_dir=RAW/"ui-literal-ellipsis",
                draft_file=self.handoff("ui-literal-ellipsis"),
                output_dir=output,
                artifact_id="ui-literal-ellipsis",
            )
            self.assertEqual("passed",result["status"])
            self.assertEqual("passed",validate_output_directory(output,repository_root=ROOT)["status"])
            markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
            evidence=(output/"evidence-traceability.md").read_text(encoding="utf-8")
            with zipfile.ZipFile(output/"testcase.xmind") as archive:
                content=json.loads(archive.read("content.json").decode("utf-8"))
            def titles(node):
                return [node.get("title"),*(title for child in node.get("children",{}).get("attached",[]) for title in titles(child))]
            xmind_titles=titles(content[0]["rootTopic"])
            for value in expected_values:
                self.assertIn(value,markdown)
                self.assertIn(value,xmind_titles)
            self.assertIn("1333,1300万9...",evidence)
            self.assertNotIn("三个英文句点组成的省略标记",markdown)
            self.assertNotIn("<ellipsis>",markdown)

    def test_single_entry_rich_step_build_is_not_misclassified_as_multiple_entries(self):
        action="打开历程弹窗，将列宽逐步缩小，确认页面展示为「1333,1300万9...」，左右数值保持均衡截断。"
        expected="历程弹窗中的买卖时额显示为「1333,1300万9...」"
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"single-entry-rich-step"
            result=build_from_raw_input(
                ROOT,
                input_dir=RAW/"single-entry-rich-step",
                draft_file=self.handoff("single-entry-rich-step"),
                output_dir=output,
                artifact_id="single-entry-rich-step",
            )
            self.assertEqual("passed",result["status"])
            self.assertEqual("passed",validate_output_directory(output,repository_root=ROOT)["status"])
            markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
            with zipfile.ZipFile(output/"testcase.xmind") as archive:
                content=json.loads(archive.read("content.json").decode("utf-8"))
            def titles(node):
                return [node.get("title"),*(title for child in node.get("children",{}).get("attached",[]) for title in titles(child))]
            xmind_titles=titles(content[0]["rootTopic"])
            for value in (action,expected):
                self.assertIn(value,markdown)
                self.assertIn(value,xmind_titles)

    def test_single_entry_requirement_fact_planning_contract(self):
        base=json.loads((DRAFTS/"direct-single.json").read_text(encoding="utf-8"))
        second={"fact_id":"RF-ENTRY-TARGET","type":"entry","title":"目标功能","status":"required","source_refs":[{"path":"tests/fixtures/raw_input_regression/direct-single/requirement-source.md","excerpt":"从首页进入目标功能"}]}
        cases=[]
        cases.append(("single-visible",base,"passed",None))
        data=json.loads(json.dumps(base,ensure_ascii=False)); data["testcases"][0]["requirement_fact_refs"]=[]; cases.append(("single-unreferenced",data,"failed","REQUIREMENT_FACT_NOT_PLANNED"))
        data=json.loads(json.dumps(base,ensure_ascii=False)); data["testcases"][0].update(business_path=["首页"],test_point="目标页面展示"); cases.append(("single-hidden",data,"failed","REQUIREMENT_FACT_NOT_PLANNED"))
        data=json.loads(json.dumps(base,ensure_ascii=False)); data["requirement_facts"].append(second); data["requirement_fact_inventory"]["entry"]=2
        second_case=json.loads(json.dumps(base["testcases"][0],ensure_ascii=False)); second_case.update(business_path=["目标功能"],test_point="目标功能",requirement_fact_refs=["RF-ENTRY-TARGET"]); data["testcases"].append(second_case)
        cases.append(("multiple-independent-single",data,"passed",None))
        data=json.loads(json.dumps(base,ensure_ascii=False)); data["requirement_facts"].append(second); data["requirement_fact_inventory"]["entry"]=2; data["testcases"][0].update(business_path=["单入口直达","目标功能"],test_point="两个入口展示",requirement_fact_refs=["RF-ENTRY-DIRECT","RF-ENTRY-TARGET"]); cases.append(("two-direct",data,"failed","REQUIREMENT_FACT_NOT_PLANNED"))
        data=json.loads(json.dumps(data,ensure_ascii=False)); data["testcases"][0].update(steps=[],entry_branches=[{"name":"单入口直达","requirement_fact_refs":["RF-ENTRY-DIRECT"],"steps":[{"action":"从首页进入单入口直达","expected_results":["页面显示单入口直达"]}]},{"name":"目标功能","requirement_fact_refs":["RF-ENTRY-TARGET"],"steps":[{"action":"从首页进入目标功能","expected_results":["页面显示目标功能"]}]}]); cases.append(("two-branches",data,"passed",None))
        data=json.loads(json.dumps(base,ensure_ascii=False)); data["testcases"][0].update(steps=[],entry_branches=[{"name":"单入口直达","requirement_fact_refs":["RF-ENTRY-DIRECT"],"steps":[{"action":"从首页进入单入口直达","expected_results":["页面显示单入口直达"]}]}]); cases.append(("one-branch",data,"failed","MARKDOWN_VALIDATION_FAILED"))
        for name,data,status,code in cases:
            with self.subTest(name=name):
                draft=self.lint_handoff(f"single-entry-planning-{name}",data)
                try:
                    result=lint_draft(ROOT,input_dir=RAW/"direct-single",draft_file=draft,artifact_id=name)
                    self.assertEqual(status,result["status"],result)
                    if code: self.assertIn(code,{item["code"] for item in result["issues"]})
                    if name == "one-branch": self.assertTrue(any("多入口结构至少需要两个入口分支" in item["message"] for item in result["issues"]))
                finally: self.cleanup_lint_handoff(draft)

        shared=json.loads((DRAFTS/f"{GOLDEN_E2E}.json").read_text(encoding="utf-8")); draft=self.lint_handoff("single-entry-planning-shared",shared)
        try:
            result=lint_draft(ROOT,input_dir=RAW/GOLDEN_E2E,draft_file=draft,artifact_id="shared-entry-scope")
            self.assertEqual("passed",result["status"],result)
        finally: self.cleanup_lint_handoff(draft)

    def test_shared_scope_single_entry_step_with_field_commas_stays_valid(self):
        with tempfile.TemporaryDirectory() as temp:
            data=json.loads((DRAFTS/"shared-global.json").read_text(encoding="utf-8"))
            data["testcases"][0]["steps"][0]["action"]="打开历程弹窗，检查字段A、字段B"
            draft=Path(temp)/"build-draft.json"
            draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            output=Path(temp)/"shared-scope"
            result=build_from_raw_input(
                ROOT,
                input_dir=RAW/"shared-global",
                draft_file=draft,
                output_dir=output,
                artifact_id="shared-scope-single-entry-step",
            )
            self.assertEqual("passed",result["status"])
            self.assertIn("打开历程弹窗，检查字段A、字段B",(output/"testcase.xmind.md").read_text(encoding="utf-8"))

    def test_explicit_formal_and_simulation_scopes_are_visible_linted_and_independent(self):
        name="trading-environment-visibility"; artifact="lint-trading-environment-visibility"
        data=json.loads((DRAFTS/f"{name}.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                code,payload=self.run_lint(RAW/name,artifact)
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/name),"--output",str(output),"--artifact-id",artifact]))
                    self.assertEqual(0,main(["validate","--input",str(output)]))
                markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
                self.assertEqual(["正式交易","模拟交易"],re.findall(r"(?m)^        - (正式交易|模拟交易)$",markdown))
                self.assertEqual(["TC001","TC002"],artifact_testcase_ids(output)[0])
                self.assertIn("「1333,1300万9...」",markdown)
                with zipfile.ZipFile(output/"testcase.xmind") as archive:
                    content=json.loads(archive.read("content.json").decode("utf-8"))
                def titles(node):
                    return [node.get("title"),*(title for child in node.get("children",{}).get("attached",[]) for title in titles(child))]
                xmind_titles=titles(content[0]["rootTopic"])
                for value in ("正式交易","模拟交易","「1333,1300万9...」"):
                    self.assertTrue(any(value in str(title) for title in xmind_titles))
            finally:
                self.cleanup_lint_handoff(draft)

    def test_execution_scope_coverage_requires_independent_structure_or_confirmed_merge(self):
        base=json.loads((DRAFTS/f"{GOLDEN_E2E}.json").read_text(encoding="utf-8"))

        def combine_scopes(data, path, confirmation=None):
            if confirmation:
                data["requirement"]["confirmed_scope"].append(confirmation)
            for testcase in data["testcases"]:
                testcase["business_path"]=[path]
                testcase["test_point"] += "（正式交易与模拟交易共同验证）"
                refs=testcase["requirement_fact_refs"]
                for fact_id in ("RF-EXEC-FORMAL","RF-EXEC-SIM"):
                    if fact_id not in refs:
                        refs.append(fact_id)

        cases=(
            ("not-allowed",lambda data:combine_scopes(data,"正式交易 + 模拟交易","正式交易和模拟交易不允许合并，需要分别验证。"),1),
            ("not-mergeable",lambda data:combine_scopes(data,"正式交易 + 模拟交易","正式交易和模拟交易不可合并。"),1),
            ("cannot-merge",lambda data:combine_scopes(data,"正式交易 + 模拟交易","两个执行范围不能合并验收。"),1),
            ("merge-forbidden",lambda data:combine_scopes(data,"正式交易 + 模拟交易","禁止合并两个执行范围。"),1),
            ("combined-without-confirmation",lambda data:combine_scopes(data,"正式交易 + 模拟交易"),1),
            ("independent",lambda data:None,0),
            ("confirmed-merge",lambda data:combine_scopes(data,"正式交易 + 模拟交易","正式交易和模拟交易行为一致，允许合并验证。"),0),
        )
        for name,mutate,expected_code in cases:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False)); mutate(data)
                artifact=f"lint-execution-scope-{name}"; draft=self.lint_handoff(artifact,data)
                try:
                    code,payload=self.run_lint(RAW/GOLDEN_E2E,artifact)
                    self.assertEqual(expected_code,code)
                    if expected_code:
                        messages=[item["message"] for item in payload["issues"]]
                        self.assertTrue(any("最终结构中独立可识别" in message for message in messages))
                    else:
                        self.assertEqual("passed",payload["status"])
                finally:
                    self.cleanup_lint_handoff(draft)

    def test_execution_scope_facts_are_atomic_before_merge_planning(self):
        atomic_titles=("模拟交易","正式交易","委托交易")

        def scope_document(titles, *, merge=False, confirmation=None):
            excerpt="\n".join(f"- {title}" for title in titles)
            fact_ids=[f"RF-EXEC-{index:03d}" for index in range(1,len(titles)+1)]
            if merge:
                testcases=[order_testcase(
                    "三个执行范围共同验证"," + ".join(titles),
                    requirement_fact_refs=fact_ids,
                    source_refs=[{"path":"requirement-source.md","excerpt":excerpt}],
                )]
            else:
                testcases=[order_testcase(
                    f"{title}独立验证",title,
                    requirement_fact_refs=[fact_id],
                    source_refs=[{"path":"requirement-source.md","excerpt":f"- {title}"}],
                ) for title,fact_id in zip(titles,fact_ids)]
            requirement={"title":"Execution Scope 原子化","summary":"验证原子 Fact","confirmed_scope":[]}
            if confirmation:
                requirement["confirmed_scope"].append(confirmation)
            return {
                "requirement":requirement,
                "fact_candidate_groups":[],
                "source_inventory":{"execution_scope":{"items":list(titles),"source_refs":[{"path":"requirement-source.md","excerpt":excerpt}]}},
                "requirement_facts":[{
                    "fact_id":fact_id,"type":"execution_scope","title":title,"status":"required",
                    "source_refs":[{"path":"requirement-source.md","excerpt":f"- {title}"}],
                } for title,fact_id in zip(titles,fact_ids)],
                "requirement_fact_inventory":{"execution_scope":len(titles)},
                "dimension_scope":planned_dimensions(),
                "testcases":testcases,
            },excerpt

        cases=(
            ("composite",("模拟交易、正式交易、委托交易",),False,None,"failed","REQUIREMENT_FACT_INVALID"),
            ("atomic-independent",atomic_titles,False,None,"passed",None),
            ("atomic-merge",atomic_titles,True,"三个执行范围允许合并验证。","passed",None),
            ("atomic-merge-denied",atomic_titles,True,"三个执行范围不允许合并，需要分别验证。","failed","REQUIREMENT_FACT_NOT_COVERED"),
        )
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            for name,titles,merge,confirmation,status,issue_code in cases:
                with self.subTest(name=name):
                    data,evidence=scope_document(titles,merge=merge,confirmation=confirmation)
                    input_dir=base/name; input_dir.mkdir()
                    (input_dir/"requirement-source.md").write_text(evidence,encoding="utf-8")
                    draft=input_dir/"build-draft.json"; draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
                    result=lint_draft(ROOT,input_dir=input_dir,draft_file=draft,artifact_id=f"scope-{name}")
                    self.assertEqual(status,result["status"],result)
                    if issue_code:
                        self.assertIn(issue_code,{item["code"] for item in result["issues"]})

    def test_independent_execution_scopes_need_distinct_first_draft_diagnostic_signatures(self):
        evidence="- 模拟交易\n- 正式交易"
        facts=[
            {"fact_id":"RF-EXEC-SIM","type":"execution_scope","title":"模拟交易","status":"required","source_refs":[{"path":"requirement-source.md","excerpt":"- 模拟交易"}]},
            {"fact_id":"RF-EXEC-FORMAL","type":"execution_scope","title":"正式交易","status":"required","source_refs":[{"path":"requirement-source.md","excerpt":"- 正式交易"}]},
        ]
        def build(points):
            testcases=[]
            for point,(scope,fact) in zip(points,(("模拟交易","RF-EXEC-SIM"),("正式交易","RF-EXEC-FORMAL"))):
                testcases.append(order_testcase(point,scope,requirement_fact_refs=[fact],source_refs=[{"path":"requirement-source.md","excerpt":f"- {scope}"}],steps=[{"action":"打开已卖股票弹窗并查看命中热点","expected_results":["命中热点展示对应内容"]}]))
            return {"requirement":{"title":"跨范围诊断","confirmed_scope":[]},"fact_candidate_groups":[],"source_inventory":{"execution_scope":{"items":["模拟交易","正式交易"],"source_refs":[{"path":"requirement-source.md","excerpt":evidence}]}},"requirement_facts":facts,"requirement_fact_inventory":{"execution_scope":2},"dimension_scope":planned_dimensions(),"testcases":testcases}
        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp); (input_dir/"requirement-source.md").write_text(evidence,encoding="utf-8")
            duplicate=input_dir/"duplicate"/"build-draft.json"; duplicate.parent.mkdir(); duplicate.write_text(json.dumps(build(["高频命中展示","高频命中展示"]),ensure_ascii=False),encoding="utf-8")
            failed=lint_draft(ROOT,input_dir=input_dir,draft_file=duplicate,artifact_id="duplicate-scopes")
            self.assertEqual("failed",failed["status"]); self.assertIn("MARKDOWN_VALIDATION_FAILED",{item["code"] for item in failed["issues"]})
            distinct=input_dir/"distinct"/"build-draft.json"; distinct.parent.mkdir(); distinct.write_text(json.dumps(build(["【模拟】高频命中展示","【正式】高频命中展示"]),ensure_ascii=False),encoding="utf-8")
            self.assertEqual("passed",lint_draft(ROOT,input_dir=input_dir,draft_file=distinct,artifact_id="distinct-scopes")["status"])

    def test_nested_requirement_shapes_return_actionable_lint_issues(self):
        def base_document():
            return {
                "requirement":{"title":"嵌套结构校验","summary":"验证结构","analysis_sections":[],"confirmed_scope":[]},
                "fact_candidate_groups":[],
                "dimension_scope":planned_dimensions(),
                "testcases":[order_testcase(
                    "页面展示","页面",source_refs=[{"path":"requirement-source.md","excerpt":"验证嵌套结构。"}],
                    steps=[{"action":"打开页面","expected_results":["页面展示目标内容"]}],
                )],
            }

        def add_shared(data, mapping):
            entries=["持仓列表","持仓详情","股票卡片","历程弹窗","汇总弹窗","导出预览"]
            data["requirement"]["shared_entry_scope"]=[{
                "name":"列表弹窗","groups":[{"name":"共享入口","entries":entries,"entry_fact_refs":mapping}],
            }]
            if mapping:
                data["requirement_facts"]=[{
                    "fact_id":"RF-ENTRY-001","type":"entry","title":"持仓列表",
                    "source_refs":[{"path":"requirement-source.md","excerpt":"验证嵌套结构。"}],
                }]
                data["requirement_fact_inventory"]={"entry":1}

        cases=[]
        data=base_document(); data["requirement"]["analysis_sections"]={"title":"范围","content":"页面"}; cases.append(("analysis-object",data,"failed","analysis_sections 必须是"))
        data=base_document(); data["requirement"]["analysis_sections"]=[{"title":"范围","content":"页面"}]; cases.append(("analysis-array",data,"passed",None))
        data=base_document(); data["requirement"]["confirmed_scope"]="页面"; cases.append(("scope-string",data,"failed","confirmed_scope 必须是字符串数组"))
        data=base_document(); data["requirement"]["confirmed_scope"]=["页面"]; cases.append(("scope-array",data,"passed",None))
        data=base_document(); data["requirement"]["shared_entry_scope"]={"name":"列表弹窗","groups":[]}; cases.append(("shared-object",data,"failed","shared_entry_scope 必须是 section 对象数组"))
        data=base_document(); add_shared(data,{}); cases.append(("shared-array",data,"passed",None))
        data=base_document(); add_shared(data,["RF-ENTRY-001"]); cases.append(("mapping-array",data,"failed","入口名称 → Requirement Fact ID"))
        data=base_document(); add_shared(data,{"持仓列表":"RF-ENTRY-001"}); cases.append(("mapping-object",data,"passed",None))

        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp)/"input"; input_dir.mkdir()
            (input_dir/"requirement-source.md").write_text("验证嵌套结构。",encoding="utf-8")
            for name,data,status,message in cases:
                with self.subTest(name=name):
                    draft_dir=Path(temp)/name; draft_dir.mkdir()
                    draft=draft_dir/"build-draft.json"; draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
                    result=lint_draft(ROOT,input_dir=input_dir,draft_file=draft,artifact_id=name)
                    self.assertEqual(status,result["status"],result)
                    if message:
                        self.assertTrue(any(message in item["message"] for item in result["issues"]))

    def test_formal_simulation_shared_entries_do_not_create_cartesian_tree(self):
        name="trading-environment-shared-entries"; artifact="lint-trading-shared-entries"
        data=json.loads((DRAFTS/f"{name}.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        entries=("持仓列表","持仓详情","股票卡片","历程弹窗","汇总弹窗","导出预览")
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                code,payload=self.run_lint(RAW/name,artifact)
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/name),"--output",str(output),"--artifact-id",artifact]))
                markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
                self.assertEqual(1,markdown.count("适用入口（以下全部TC均需逐项执行）"))
                for entry in entries:
                    self.assertEqual(1,len(re.findall(rf"(?m)^\s*- {re.escape(entry)}$",markdown)))
                self.assertEqual(["TC001","TC002"],artifact_testcase_ids(output)[0])
                self.assertEqual(["正式交易","模拟交易"],re.findall(r"(?m)^        - (正式交易|模拟交易)$",markdown))
            finally:
                self.cleanup_lint_handoff(draft)

    def test_dimension_scope_real_trading_ui_regression_honors_explicit_exclusions(self):
        name="dimension-scope-trading-ui"; artifact="lint-dimension-scope-trading-ui"
        data=json.loads((DRAFTS/f"{name}.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                code,payload=self.run_lint(RAW/name,artifact)
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/name),"--output",str(output),"--artifact-id",artifact]))
                    self.assertEqual(0,main(["validate","--input",str(output)]))
                markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
                dimensions=re.findall(r"(?m)^    - (功能测试|数据测试|异常测试|权限测试|非功能测试|回归测试|SQL验证)$",markdown)
                self.assertEqual(["功能测试","回归测试"],dimensions)
                self.assertNotIn("dimension_scope",markdown); self.assertNotIn("维度规划",markdown)
                self.assertIn("正式交易",markdown); self.assertIn("模拟交易",markdown)
                self.assertIn("「1333,1300万9...」",markdown)
                self.assertEqual(["TC001","TC002","TC003"],artifact_testcase_ids(output)[0])
                for entry in ("主列表历程弹窗","持仓详情历程弹窗"):
                    self.assertGreaterEqual(markdown.count(entry),2)
                self.assertEqual("passed",validate_output_directory(output,repository_root=ROOT)["status"])
            finally:
                self.cleanup_lint_handoff(draft)

    def test_dimension_execution_entry_matrix_uses_three_tcs_and_one_shared_tree(self):
        name="dimension-scope-shared-matrix"; artifact="lint-dimension-scope-shared-matrix"
        data=json.loads((DRAFTS/f"{name}.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        entries=("持仓列表","持仓详情","股票卡片","历程弹窗","汇总弹窗","导出预览")
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                code,payload=self.run_lint(RAW/name,artifact)
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/name),"--output",str(output),"--artifact-id",artifact]))
                markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
                self.assertEqual(["TC001","TC002","TC003"],artifact_testcase_ids(output)[0])
                self.assertEqual(1,markdown.count("适用入口（以下全部TC均需逐项执行）"))
                for entry in entries:
                    self.assertEqual(1,len(re.findall(rf"(?m)^\s*- {re.escape(entry)}$",markdown)))
                dimensions=re.findall(r"(?m)^    - (功能测试|数据测试|异常测试|权限测试|非功能测试|回归测试|SQL验证)$",markdown)
                self.assertEqual(["功能测试","回归测试"],dimensions)
            finally:
                self.cleanup_lint_handoff(draft)

    def test_concrete_scenario_trading_regression_is_directly_executable(self):
        name="concrete-scenario-trading"; artifact="lint-concrete-scenario-trading"
        data=json.loads((DRAFTS/f"{name}.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        examples=("1333,1300万999","1300万999,1333","1300万999,1200万888")
        stages=("1333,1300万999","1333,1300万9...","1333,1300万...","133...,130...")
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                code,payload=self.run_lint(RAW/name,artifact)
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/name),"--output",str(output),"--artifact-id",artifact]))
                    self.assertEqual(0,main(["validate","--input",str(output)]))
                markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
                self.assertEqual(7,len(artifact_testcase_ids(output)[0]))
                self.assertEqual(["功能测试","回归测试"],re.findall(r"(?m)^    - (功能测试|数据测试|异常测试|权限测试|非功能测试|回归测试|SQL验证)$",markdown))
                for value in examples:
                    self.assertIn(f"「{value}」",markdown)
                positions=[markdown.index(f"「{value}」") for value in stages]
                self.assertEqual(sorted(positions),positions)
                for title in ("左短右长时优先收缩右侧","左长右短时优先收缩左侧","左右等长时均衡共同收缩"):
                    self.assertGreaterEqual(markdown.count(title),2)
                with zipfile.ZipFile(output/"testcase.xmind") as archive:
                    content=json.loads(archive.read("content.json").decode("utf-8"))
                def titles(node):
                    return [str(node.get("title")),*(title for child in node.get("children",{}).get("attached",[]) for title in titles(child))]
                xmind_text="\n".join(titles(content[0]["rootTopic"]))
                for value in examples:
                    self.assertIn(f"「{value}」",xmind_text)
            finally:
                self.cleanup_lint_handoff(draft)

    def test_concrete_scenarios_share_six_entries_without_matrix_duplication(self):
        name="concrete-scenario-shared-entries"; artifact="lint-concrete-scenario-shared"
        data=json.loads((DRAFTS/f"{name}.json").read_text(encoding="utf-8"))
        draft=self.lint_handoff(artifact,data)
        entries=("持仓列表","持仓详情","股票卡片","历程弹窗","汇总弹窗","导出预览")
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                code,payload=self.run_lint(RAW/name,artifact)
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/name),"--output",str(output),"--artifact-id",artifact]))
                markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
                self.assertEqual(3,len(artifact_testcase_ids(output)[0]))
                self.assertEqual(1,markdown.count("适用入口（以下全部TC均需逐项执行）"))
                for entry in entries:
                    self.assertEqual(1,len(re.findall(rf"(?m)^\s*- {re.escape(entry)}$",markdown)))
                for value in ("1333,1300万999","1300万999,1333","1300万999,1200万888"):
                    self.assertIn(f"「{value}」",markdown)
                self.assertEqual(1,len(re.findall(r"(?m)^        - 正式交易 \+ 模拟交易$",markdown)))
            finally:
                self.cleanup_lint_handoff(draft)

    def test_requirement_coverage_contract_detects_upstream_omissions(self):
        base=json.loads((DRAFTS/f"{GOLDEN_E2E}.json").read_text(encoding="utf-8"))
        mutations=[]
        mutations.append(("duplicate-fact",lambda d:d["requirement_facts"].append(json.loads(json.dumps(d["requirement_facts"][0],ensure_ascii=False))),"REQUIREMENT_FACT_INVALID"))
        mutations.append(("invalid-type",lambda d:d["requirement_facts"][0].update(type="unknown"),"REQUIREMENT_FACT_INVALID"))
        mutations.append(("invalid-source",lambda d:d["requirement_facts"][0]["source_refs"][0].update(excerpt="不存在的事实摘录"),"REQUIREMENT_FACT_SOURCE_INVALID"))
        mutations.append(("unknown-ref",lambda d:d["testcases"][0]["requirement_fact_refs"].append("RF-UNKNOWN"),"UNKNOWN_REQUIREMENT_FACT_REF"))
        mutations.append(("missing-field",lambda d:[tc["requirement_fact_refs"].remove("RF-FIELD-PRICE") for tc in d["testcases"] if "RF-FIELD-PRICE" in tc.get("requirement_fact_refs",[])],"REQUIREMENT_FACT_NOT_COVERED"))
        mutations.append(("missing-behavior",lambda d:[tc["requirement_fact_refs"].remove("RF-BEHAVIOR-BALANCED") for tc in d["testcases"] if "RF-BEHAVIOR-BALANCED" in tc.get("requirement_fact_refs",[])],"REQUIREMENT_FACT_NOT_COVERED"))
        mutations.append(("missing-simulation",lambda d:[tc["requirement_fact_refs"].remove("RF-EXEC-SIM") for tc in d["testcases"] if "RF-EXEC-SIM" in tc.get("requirement_fact_refs",[])],"REQUIREMENT_FACT_NOT_COVERED"))
        mutations.append(("missing-entry-plan",lambda d:d["requirement"]["shared_entry_scope"][0]["groups"][0]["entry_fact_refs"].pop("汇总-T0股弹窗-历程"),"REQUIREMENT_FACT_NOT_PLANNED"))
        mutations.append(("inventory-count-mismatch",lambda d:d["requirement_fact_inventory"].update(entry=8),"REQUIREMENT_FACT_INVENTORY_MISMATCH"))
        mutations.append(("lost-exclusion",lambda d:next(item for item in d["dimension_scope"] if item["dimension"]=="非功能测试").update(status="included"),"REQUIREMENT_FACT_NOT_PLANNED"))
        mutations.append(("missing-scenario-example",lambda d:next(item for item in d["scenario_requirements"] if item["scenario_id"]=="left-short-right-long").update(example="未进入TC的具体示例"),"REQUIRED_SCENARIO_EXAMPLE_MISSING"))
        mutations.append(("compressed-entry",lambda d:d["testcases"][-1]["steps"][0].update(action="分别打开A弹窗、B弹窗检查字段"),"MARKDOWN_VALIDATION_FAILED"))
        for name,mutate,expected_code in mutations:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False)); mutate(data)
                artifact=f"lint-requirement-fact-{name}"; draft=self.lint_handoff(artifact,data)
                try:
                    code,payload=self.run_lint(RAW/GOLDEN_E2E,artifact)
                    self.assertEqual(1,code)
                    self.assertIn(expected_code,{item["code"] for item in payload["issues"]})
                    self.assertTrue(all(item["category"]=="technical" for item in payload["issues"]))
                    if name in {"duplicate-fact","invalid-type","invalid-source","inventory-count-mismatch"}:
                        self.assertNotIn("REQUIREMENT_FACT_NOT_COVERED",{item["code"] for item in payload["issues"]})
                finally:
                    self.cleanup_lint_handoff(draft)

    def test_source_inventory_reconciles_explicit_items_by_type_and_name(self):
        base=json.loads((DRAFTS/f"{GOLDEN_E2E}.json").read_text(encoding="utf-8"))
        complete_draft=self.lint_handoff("lint-source-inventory-complete",base)
        try:
            code,payload=self.run_lint(RAW/GOLDEN_E2E,"lint-source-inventory-complete")
            self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
        finally:
            self.cleanup_lint_handoff(complete_draft)

        cases=(
            ("entry","RF-ENTRY-07","入口","汇总-T0股弹窗-历程"),
            ("field","RF-FIELD-PRICE","字段","买卖时均价"),
            ("scenario","RF-SCENARIO-EQUAL","场景","左右等长"),
            ("execution-scope","RF-EXEC-SIM","执行范围","模拟交易"),
        )
        for name,fact_id,label,title in cases:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False))
                data["requirement_facts"]=[fact for fact in data["requirement_facts"] if fact["fact_id"]!=fact_id]
                artifact=f"lint-source-inventory-missing-{name}"; draft=self.lint_handoff(artifact,data)
                try:
                    code,payload=self.run_lint(RAW/GOLDEN_E2E,artifact)
                    self.assertEqual(1,code); self.assertEqual("failed",payload["status"])
                    issue=next(item for item in payload["issues"] if item["code"]=="REQUIREMENT_FACT_MISSING")
                    self.assertIn(f"{label}「{title}」",issue["message"])
                    self.assertEqual(data["requirement_facts"],json.loads(draft.read_text(encoding="utf-8"))["requirement_facts"])
                finally:
                    self.cleanup_lint_handoff(draft)

        same_count=json.loads(json.dumps(base,ensure_ascii=False))
        replacement=next(fact for fact in same_count["requirement_facts"] if fact["fact_id"]=="RF-ENTRY-07")
        replacement.update(title="汇总-T0底仓弹窗-历程",source_refs=[{"path":"tests/fixtures/raw_input_regression/requirement-coverage-contract/requirement-source.md","excerpt":"6. 汇总-T0底仓弹窗-历程"}])
        draft=self.lint_handoff("lint-source-inventory-same-count",same_count)
        try:
            code,payload=self.run_lint(RAW/GOLDEN_E2E,"lint-source-inventory-same-count")
            self.assertEqual(1,code)
            issue=next(item for item in payload["issues"] if item["code"]=="REQUIREMENT_FACT_MISSING")
            self.assertIn("入口「汇总-T0股弹窗-历程」",issue["message"])
        finally:
            self.cleanup_lint_handoff(draft)

    def test_pre_normalization_candidate_groups_guard_conflict_and_unknown(self):
        def candidate_group(resolution, *, impact=True, question="", refs=None, confirmation=False, fact_type="execution_scope"):
            candidates=[{"value":["模拟","正式"],"source_ref":{"path":"requirement-source.md","excerpt":"执行范围说明。"},"evidence_kind":"explicit"}]
            if resolution == "conflict": candidates.append({"value":["模拟","正式","委托"],"source_ref":{"path":"requirement-source.md","excerpt":"执行范围说明。"},"evidence_kind":"explicit"})
            if confirmation: candidates.append({"value":["模拟","正式"],"source_ref":{"path":"requirement-source.md","excerpt":"执行范围说明。"},"evidence_kind":"confirmation"})
            return {"semantic_slot":"execution_scope" if fact_type=="execution_scope" else "filter_rule.trigger_concept.selectFlag","fact_type":fact_type,"candidates":candidates,"resolution":resolution,"material_impact":impact,"blocking_question":question,"final_fact_refs":refs or []}

        def document(group=None, *, blocking=False, final=False):
            data={"requirement":{"title":"候选事实门禁"},"fact_candidate_groups":[],"dimension_scope":planned_dimensions(),"testcases":[order_testcase("候选事实验证","页面",source_refs=[{"path":"requirement-source.md","excerpt":"执行范围说明。"}])]}
            if group is not None: data["fact_candidate_groups"]=[group]
            if blocking: data["blocking_questions"]=[{"question":group["blocking_question"]}]
            if final:
                data["requirement_facts"]=[{"fact_id":"RF-EXEC-001","type":"execution_scope","title":"模拟交易","status":"required","source_refs":[{"path":"requirement-source.md","excerpt":"执行范围说明。"}]}]
                data["requirement_fact_inventory"]={"execution_scope":1}; data["testcases"][0]["requirement_fact_refs"]=["RF-EXEC-001"]; data["testcases"][0]["business_path"]=["模拟交易"]
            return data

        question="最终执行范围以哪个来源为准？"
        cases=(
            ("consistent",document(candidate_group("consistent",refs=["RF-EXEC-001"]),final=True),"passed",None),
            ("compatible",document(candidate_group("compatible",refs=["RF-EXEC-001"]),final=True),"passed",None),
            ("scope-conflict",document(candidate_group("conflict",question=question),blocking=True),"blocked","UNRESOLVED_BLOCKING"),
            ("example-unknown",document(candidate_group("unknown",question="selectFlag是否参与过滤？",fact_type="behavior"),blocking=True),"blocked","UNRESOLVED_BLOCKING"),
            ("conflict-with-final",document(candidate_group("conflict",question=question,refs=["RF-EXEC-001"]),blocking=True,final=True),"blocked","REQUIREMENT_FACT_INVALID"),
            ("conflict-without-question",document(candidate_group("conflict")),"failed","REQUIREMENT_FACT_INVALID"),
            ("confirmation-resolved",document(candidate_group("consistent",refs=["RF-EXEC-001"],confirmation=True),final=True),"passed",None),
            ("candidate-detection-empty",document(),"passed",None),
        )
        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp); (input_dir/"requirement-source.md").write_text("执行范围说明。",encoding="utf-8")
            for name,data,status,code in cases:
                with self.subTest(name=name):
                    draft=self.lint_handoff(f"candidate-{name}",data)
                    try:
                        result=lint_draft(ROOT,input_dir=input_dir,draft_file=draft,artifact_id=name)
                        self.assertEqual(status,result["status"],result)
                        if code: self.assertIn(code,{item["code"] for item in result["issues"]})
                    finally: self.cleanup_lint_handoff(draft)

        missing=document(); missing.pop("fact_candidate_groups")
        with self.assertRaisesRegex(ValueError,"fact_candidate_groups is required"):
            BuildDocument.from_dict(missing)
        with self.assertRaisesRegex(TypeError,"fact_candidate_groups"):
            BuildDocument(requirement={})

    def test_explicit_evidence_lists_reconcile_to_source_inventory_without_document_scan(self):
        base=json.loads((DRAFTS/f"{GOLDEN_E2E}.json").read_text(encoding="utf-8"))
        cases=(
            ("numbered-missing","entry","汇总-T0股弹窗-历程"),
            ("bullet-missing","field","买卖时均价"),
        )
        for name,fact_type,title in cases:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False))
                data["source_inventory"][fact_type]["items"].remove(title)
                artifact=f"lint-evidence-inventory-{name}"; draft=self.lint_handoff(artifact,data)
                before=draft.read_text(encoding="utf-8")
                try:
                    code,payload=self.run_lint(RAW/GOLDEN_E2E,artifact)
                    self.assertEqual(1,code); self.assertEqual("failed",payload["status"])
                    issue=next(item for item in payload["issues"] if item["code"]=="SOURCE_INVENTORY_MISSING")
                    self.assertIn(f"「{title}」",issue["message"])
                    self.assertEqual(before,draft.read_text(encoding="utf-8"))
                finally:
                    self.cleanup_lint_handoff(draft)

        same_count=json.loads(json.dumps(base,ensure_ascii=False))
        items=same_count["source_inventory"]["entry"]["items"]
        items[items.index("汇总-T0股弹窗-历程")]="买卖时额"
        draft=self.lint_handoff("lint-evidence-inventory-same-count",same_count)
        try:
            code,payload=self.run_lint(RAW/GOLDEN_E2E,"lint-evidence-inventory-same-count")
            self.assertEqual(1,code)
            issue=next(item for item in payload["issues"] if item["code"]=="SOURCE_INVENTORY_MISSING")
            self.assertIn("「汇总-T0股弹窗-历程」",issue["message"])
        finally:
            self.cleanup_lint_handoff(draft)

        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp)/"ordinary-list"; input_dir.mkdir()
            source=input_dir/"requirement-source.md"
            evidence="验证页面标题展示。\n\n说明：\n- 已上线\n- 产品已确认\n- 附件见文档"
            source.write_text(evidence,encoding="utf-8")
            data={
                "requirement":{"title":"普通说明列表"},
                "fact_candidate_groups":[],
                "dimension_scope":planned_dimensions(),
                "testcases":[order_testcase("页面标题展示","页面",source_refs=[{"path":str(source),"excerpt":"验证页面标题展示。"}],steps=[{"action":"打开页面","expected_results":["页面显示需求指定标题"]}])],
            }
            draft=self.lint_handoff("lint-ordinary-list-not-inventory",data)
            try:
                code,payload=self.run_lint(input_dir,"lint-ordinary-list-not-inventory")
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                self.assertNotIn("source_inventory",json.loads(draft.read_text(encoding="utf-8")))
            finally:
                self.cleanup_lint_handoff(draft)

    def test_source_inventory_requires_items_and_evidence_refs_when_present(self):
        base=json.loads((DRAFTS/f"{GOLDEN_E2E}.json").read_text(encoding="utf-8"))
        cases=(
            ("legacy-array",lambda d:d["source_inventory"].update(entry=["汇总卡片-变仓股弹窗"]),"REQUIREMENT_FACT_INVALID"),
            ("missing-items",lambda d:d["source_inventory"]["entry"].pop("items"),"REQUIREMENT_FACT_INVALID"),
            ("missing-source-refs",lambda d:d["source_inventory"]["entry"].pop("source_refs"),"REQUIREMENT_FACT_SOURCE_INVALID"),
            ("empty-source-refs",lambda d:d["source_inventory"]["entry"].update(source_refs=[]),"REQUIREMENT_FACT_SOURCE_INVALID"),
        )
        for name,mutate,expected_code in cases:
            with self.subTest(name=name):
                data=json.loads(json.dumps(base,ensure_ascii=False)); mutate(data)
                artifact=f"lint-source-inventory-contract-{name}"; draft=self.lint_handoff(artifact,data)
                before=draft.read_text(encoding="utf-8")
                try:
                    code,payload=self.run_lint(RAW/GOLDEN_E2E,artifact)
                    self.assertEqual(1,code); self.assertEqual("failed",payload["status"])
                    self.assertIn(expected_code,{item["code"] for item in payload["issues"]})
                    self.assertEqual(before,draft.read_text(encoding="utf-8"))
                finally:
                    self.cleanup_lint_handoff(draft)

    def test_superseded_requirement_fact_does_not_force_obsolete_coverage(self):
        data=json.loads((DRAFTS/f"{GOLDEN_E2E}.json").read_text(encoding="utf-8"))
        old_fact=json.loads(json.dumps(data["requirement_facts"][0],ensure_ascii=False))
        old_fact.update(fact_id="RF-EXEC-OLD",title="旧正式交易范围",status="superseded")
        data["requirement_facts"].append(old_fact)
        artifact="lint-superseded-requirement-fact"; draft=self.lint_handoff(artifact,data)
        try:
            code,payload=self.run_lint(RAW/GOLDEN_E2E,artifact)
            self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
        finally:
            self.cleanup_lint_handoff(draft)

    def test_golden_e2e_requirement_coverage_preserves_all_phase_invariants(self):
        name=GOLDEN_E2E; artifact="lint-requirement-coverage-contract"
        data=json.loads((DRAFTS/f"{name}.json").read_text(encoding="utf-8"))
        document=BuildDocument.from_dict(json.loads(json.dumps(data,ensure_ascii=False))); normalize_once(document)
        document_ids=[item["testcase_id"] for item in document.testcases]
        draft=self.lint_handoff(artifact,data)
        entries=tuple(data["requirement"]["shared_entry_scope"][0]["groups"][0]["entries"])
        fields=("买卖时额","买卖时均价","买卖股数","变仓额","变仓股数")
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"output"
            try:
                code,payload=self.run_lint(RAW/name,artifact)
                self.assertEqual(0,code); self.assertEqual("passed",payload["status"])
                with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                    self.assertEqual(0,main(["build","--input",str(RAW/name),"--output",str(output),"--artifact-id",artifact]))
                    self.assertEqual(0,main(["validate","--input",str(output)]))
                markdown=(output/"testcase.xmind.md").read_text(encoding="utf-8")
                markdown_ids,xmind_ids,evidence_ids=artifact_testcase_ids(output)
                self.assertEqual(document_ids,markdown_ids)
                self.assertEqual(document_ids,xmind_ids)
                self.assertEqual(document_ids,evidence_ids)
                self.assertEqual(1,markdown.count("适用入口（以下全部TC均需逐项执行）"))
                for entry in entries:
                    self.assertEqual(1,len(re.findall(rf"(?m)^\s*- {re.escape(entry)}$",markdown)))
                for field in fields:
                    self.assertIn(field,markdown)
                for value in ("1333,1300万999","1300万999,1333","1300万999,1200万888"):
                    self.assertIn(f"「{value}」",markdown)
                self.assertIn("正式交易",markdown); self.assertIn("模拟交易",markdown)
                self.assertEqual(["功能测试","回归测试"],re.findall(r"(?m)^    - (功能测试|数据测试|异常测试|权限测试|非功能测试|回归测试|SQL验证)$",markdown))
                self.assertEqual({"execution_scope":2,"entry":9,"field":5,"behavior":2,"scenario":3,"exclusion":3},data["requirement_fact_inventory"])
                self.assertEqual({"execution_scope","entry","field","scenario"},set(data["source_inventory"]))
                statuses={item["dimension"]:item["status"] for item in data["dimension_scope"]}
                self.assertEqual("excluded",statuses["数据测试"]); self.assertEqual("excluded",statuses["异常测试"]); self.assertEqual("excluded",statuses["非功能测试"])
                self.assertNotIn("RF-",markdown); self.assertNotIn("requirement_facts",markdown)
                self.assertEqual(5,len([path for path in output.iterdir() if path.is_file()]))
                self.assertEqual(1,len(list(output.glob("*.xmind"))))
            finally:
                self.cleanup_lint_handoff(draft)

    def test_lint_and_build_share_deterministic_contract_and_markdown_preflight(self):
        base=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        base["dimension_scope"]=planned_dimensions()
        cases=(
            ("dimension",lambda d:next(item for item in d["dimension_scope"] if item["dimension"]=="功能测试").update(status="excluded")),
            ("markdown",lambda d:d["testcases"][0]["steps"][0].update(action="分别打开A弹窗、B弹窗检查")),
        )
        with tempfile.TemporaryDirectory() as temp:
            for name,mutate in cases:
                with self.subTest(name=name):
                    data=json.loads(json.dumps(base,ensure_ascii=False)); mutate(data)
                    draft=Path(temp)/name/"build-draft.json"; draft.parent.mkdir(); draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
                    lint_result=lint_draft(ROOT,input_dir=RAW/"simple-field",draft_file=draft,artifact_id=f"same-source-{name}")
                    self.assertEqual("failed",lint_result["status"])
                    lint_codes={item["code"] for item in lint_result["issues"]}
                    with self.assertRaises(CoreBuildError) as build_error:
                        build_from_raw_input(ROOT,input_dir=RAW/"simple-field",draft_file=draft,output_dir=Path(temp)/f"out-{name}",artifact_id=f"same-source-{name}")
                    self.assertEqual(lint_codes,{item["code"] for item in build_error.exception.issues})

    def test_regression_command_enforces_all_cases_and_cleans_work(self):
        self.assertEqual(0,main(["regression"]))
        self.assertFalse((ROOT/".qa-work").exists())

    def test_confirmation_record_file_preserves_chinese_on_windows(self):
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
            source=Path(temp)/"中文-confirmation-records.json"; output=Path(temp)/"用户确认.md"
            source.write_text(json.dumps(record,ensure_ascii=False),encoding="utf-8")
            self.assertEqual(0, main(["confirm", "--output", str(output), "--record-file", str(source)])); self.assertFalse(source.exists())
            rendered = output.read_text(encoding="utf-8-sig")
            for sentence in sentences: self.assertIn(sentence, rendered)
            self.assertNotIn("???", rendered); self.assertIn(record["user_answer"], rendered)

    def test_confirmation_rejects_obvious_corruption_but_allows_question(self):
        valid = {"confirmation_id":"C1", "question":"是否继续?", "user_answer":"可以吗? 可以。", "normalized_conclusion":"可以。"}
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/"valid.json"; source.write_text(json.dumps(valid,ensure_ascii=False),encoding="utf-8")
            self.assertEqual([valid],load_confirmation_records(record_file=source))
            broken=Path(temp)/"broken.json"; broken.write_text(json.dumps(dict(valid,user_answer="????????")),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"编码损坏"): load_confirmation_records(record_file=broken)

    def test_multiple_blocking_answers_are_written_by_one_confirm_array(self):
        records=[
            {"confirmation_id":"CONF-001","question":"是否包含委托？","user_answer":"不包含委托。","normalized_conclusion":"仅覆盖模拟和正式。"},
            {"confirmation_id":"CONF-002","question":"selectFlag是否过滤？","user_answer":"只取30。","normalized_conclusion":"仅展示selectFlag=30。"},
            {"confirmation_id":"CONF-003","question":"气泡如何展示？","user_answer":"鼠标悬浮展示。","normalized_conclusion":"气泡通过悬浮展示。"},
        ]
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/"records.json"; output=Path(temp)/"user-confirmation.md"
            source.write_text(json.dumps(records,ensure_ascii=False),encoding="utf-8")
            self.assertEqual(0,main(["confirm","--output",str(output),"--record-file",str(source)])); self.assertEqual(["user-confirmation.md"],[path.name for path in Path(temp).iterdir()])
            rendered=output.read_text(encoding="utf-8")
            for record in records:
                self.assertIn(record["question"],rendered); self.assertIn(record["user_answer"],rendered); self.assertIn(record["normalized_conclusion"],rendered)

    def test_utf8_sig_record_file_is_consumed_without_long_term_residual(self):
        records=[
            {"confirmation_id":"CONF-001","question":"是否包含委托？","user_answer":"不包含。","normalized_conclusion":"仅模拟和正式。"},
            {"confirmation_id":"CONF-002","question":"selectFlag是否过滤？","user_answer":"只取30。","normalized_conclusion":"仅展示30。"},
        ]
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/"中文、selectFlag=30.json"; output=Path(temp)/"user-confirmation.md"
            source.write_text(json.dumps(records,ensure_ascii=False),encoding="utf-8-sig")
            self.assertEqual(0,main(["confirm","--output",str(output),"--record-file",str(source)])); self.assertEqual(["user-confirmation.md"],[path.name for path in Path(temp).iterdir()])
            rendered=output.read_text(encoding="utf-8")
            for record in records: self.assertIn(record["user_answer"],rendered)

    def test_confirmation_resolution_is_final_fact_authority_for_scope_and_filter(self):
        evidence="模拟/正式与模拟/正式/委托存在冲突；selectFlag样例为30。"
        with tempfile.TemporaryDirectory() as temp:
            input_dir=Path(temp); source=input_dir/"requirement-source.md"; source.write_text(evidence,encoding="utf-8")
            scope_facts=[
                {"fact_id":"RF-SIM","type":"execution_scope","title":"模拟","status":"required","source_refs":[{"path":str(source),"excerpt":"模拟/正式"}]},
                {"fact_id":"RF-FORMAL","type":"execution_scope","title":"正式","status":"required","source_refs":[{"path":str(source),"excerpt":"模拟/正式"}]},
                {"fact_id":"RF-DELEGATE","type":"execution_scope","title":"委托","status":"superseded","source_refs":[{"path":str(source),"excerpt":"模拟/正式/委托"}]},
                {"fact_id":"RF-FILTER","type":"behavior","title":"trigger_concept仅展示selectFlag=30对象的name，无匹配显示-","status":"required","source_refs":[{"path":str(source),"excerpt":"selectFlag样例为30"}]},
            ]
            groups=[
                {"semantic_slot":"execution_scope","fact_type":"execution_scope","candidates":[{"value":["模拟","正式"],"source_ref":{"path":str(source),"excerpt":"模拟/正式"},"evidence_kind":"explicit"},{"value":["模拟","正式","委托"],"source_ref":{"path":str(source),"excerpt":"模拟/正式/委托"},"evidence_kind":"explicit"},{"value":["模拟","正式"],"source_ref":{"path":str(source),"excerpt":"模拟/正式"},"evidence_kind":"confirmation"}],"resolution":"consistent","material_impact":True,"blocking_question":"","final_fact_refs":["RF-SIM","RF-FORMAL"]},
                {"semantic_slot":"filter_rule.trigger_concept.selectFlag","fact_type":"behavior","candidates":[{"value":"30","source_ref":{"path":str(source),"excerpt":"selectFlag样例为30"},"evidence_kind":"example"},{"value":"仅30","source_ref":{"path":str(source),"excerpt":"selectFlag样例为30"},"evidence_kind":"confirmation"}],"resolution":"consistent","material_impact":True,"blocking_question":"","final_fact_refs":["RF-FILTER"]},
            ]
            testcases=[order_testcase("【模拟】高频命中展示","模拟",requirement_fact_refs=["RF-SIM","RF-FILTER"],source_refs=[{"path":str(source),"excerpt":evidence}]),order_testcase("【正式】高频命中展示","正式",requirement_fact_refs=["RF-FORMAL","RF-FILTER"],source_refs=[{"path":str(source),"excerpt":evidence}])]
            data={"requirement":{"title":"确认Authority"},"fact_candidate_groups":groups,"requirement_facts":scope_facts,"requirement_fact_inventory":{"execution_scope":2,"behavior":1},"dimension_scope":planned_dimensions(),"testcases":testcases}
            draft=input_dir/"build-draft.json"; draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            result=lint_draft(ROOT,input_dir=input_dir,draft_file=draft,artifact_id="confirmation-authority")
            self.assertEqual("passed",result["status"],result)
            self.assertEqual({"模拟","正式","trigger_concept仅展示selectFlag=30对象的name，无匹配显示-"},{fact["title"] for fact in scope_facts if fact["status"]=="required"})

    def test_confirmation_stdin_is_not_a_public_cli_input(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["confirm", "--output", "confirmation.md", "--record-stdin"])
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["confirm", "--output", "confirmation.md", "--record-json", "{}"])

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
                "fact_candidate_groups":[],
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

    def test_interleaved_business_group_order_is_shared_by_all_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp); input_dir=base/"input"; input_dir.mkdir()
            source=input_dir/"requirement-source.md"
            source.write_text("验证同一维度交错业务分组。",encoding="utf-8")
            testcases=[order_testcase(point,group) for point,group in (("A1","A"),("B1","B"),("A2","A"))]
            for testcase in testcases:
                testcase["source_refs"]=[{"path":str(source),"excerpt":"验证同一维度交错业务分组。"}]
            data={"requirement":{"title":"交错分组回归","summary":"验证顺序","confirmed_scope":["交错分组"],"analysis_sections":[]},"fact_candidate_groups":[],"testcases":testcases}
            document=BuildDocument.from_dict(json.loads(json.dumps(data,ensure_ascii=False)))
            normalize_once(document)
            expected_points=["A1","A2","B1"]
            expected_ids=["TC001","TC002","TC003"]
            self.assertEqual(expected_points,[item["test_point"] for item in document.testcases])
            self.assertEqual(expected_ids,[item["testcase_id"] for item in document.testcases])
            self.assertEqual(expected_ids,outline_testcase_ids(document.ordered_outline))

            draft=base/"build-draft.json"; draft.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            output=base/"output"
            build_from_raw_input(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,artifact_id="interleaved-groups")
            markdown_ids,xmind_ids,evidence_ids=artifact_testcase_ids(output)
            self.assertEqual(expected_ids,markdown_ids)
            self.assertEqual(expected_ids,xmind_ids)
            self.assertEqual(expected_ids,evidence_ids)

    def test_complex_interleaving_uses_first_seen_groups_and_stable_members(self):
        cases=(
            (
                (("A1","A"),("B1","B"),("A2","A"),("C1","C"),("B2","B"),("A3","A")),
                ["A1","A2","A3","B1","B2","C1"],
            ),
            ((("A3","A"),("A1","A"),("A2","A")),["A3","A1","A2"]),
        )
        for raw,expected in cases:
            with self.subTest(raw=raw):
                document=BuildDocument.from_dict({"requirement":{"title":"顺序"},"fact_candidate_groups":[],"testcases":[order_testcase(point,group) for point,group in raw]})
                normalize_once(document)
                self.assertEqual(expected,[item["test_point"] for item in document.testcases])
                self.assertEqual([f"TC{index:03d}" for index in range(1,len(expected)+1)],outline_testcase_ids(document.ordered_outline))

    def test_dimension_order_precedes_first_seen_business_group_order(self):
        raw=(
            order_testcase("P-A1","A","权限测试"),
            order_testcase("F-B1","B","功能测试"),
            order_testcase("P-B1","B","权限测试"),
            order_testcase("F-A1","A","功能测试"),
            order_testcase("P-A2","A","权限测试"),
            order_testcase("F-B2","B","功能测试"),
        )
        document=BuildDocument.from_dict({"requirement":{"title":"跨维度顺序"},"fact_candidate_groups":[],"testcases":list(raw)})
        normalize_once(document)
        self.assertEqual(
            ["F-B1","F-B2","F-A1","P-A1","P-A2","P-B1"],
            [item["test_point"] for item in document.testcases],
        )
        self.assertEqual(
            ["功能测试"]*3+["权限测试"]*3,
            [item["primary_dimension"] for item in document.testcases],
        )
        self.assertEqual([f"TC{index:03d}" for index in range(1,7)],outline_testcase_ids(document.ordered_outline))

    def test_group_reordering_preserves_entry_branch_step_and_expected_order(self):
        branch_template=[
            {"name":"入口3","steps":[{"action":"步骤3","expected_results":["预期3-2","预期3-1"]}]},
            {"name":"入口1","steps":[{"action":"步骤1","expected_results":["预期1"]}]},
            {"name":"入口2","steps":[{"action":"步骤2","expected_results":["预期2"]}]},
        ]
        testcases=[]
        for point,group in (("A1","A"),("B1","B"),("A2","A")):
            branches=json.loads(json.dumps(branch_template,ensure_ascii=False))
            testcases.append(order_testcase(point,group,entry_branches=branches,steps=[]))
        originals={item["test_point"]:json.loads(json.dumps(item["entry_branches"],ensure_ascii=False)) for item in testcases}
        document=BuildDocument.from_dict({"requirement":{"title":"多入口顺序"},"fact_candidate_groups":[],"testcases":testcases})
        normalize_once(document)
        self.assertEqual(["A1","A2","B1"],[item["test_point"] for item in document.testcases])
        for testcase in document.testcases:
            self.assertEqual(originals[testcase["test_point"]],testcase["entry_branches"])

    def test_direct_layout_keeps_outline_top_level_first_seen_order(self):
        testcases=[
            order_testcase("A1","A"),
            order_testcase("D1","直接入口1",layout="direct"),
            order_testcase("A2","A"),
            order_testcase("B1","B"),
            order_testcase("D2","直接入口2",layout="direct"),
            order_testcase("B2","B"),
        ]
        document=BuildDocument.from_dict({"requirement":{"title":"Direct 顺序"},"fact_candidate_groups":[],"testcases":testcases})
        normalize_once(document)
        self.assertEqual(["A1","A2","D1","B1","B2","D2"],[item["test_point"] for item in document.testcases])
        self.assertEqual([f"TC{index:03d}" for index in range(1,7)],outline_testcase_ids(document.ordered_outline))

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
        document = BuildDocument.from_dict({"requirement":data["requirement"], "fact_candidate_groups":[], "testcases":[first, functional_a, functional_b, second]})
        normalize_once(document)
        self.assertEqual(["场景A", "场景B", "场景C", "场景D"], [item["test_point"] for item in document.testcases])
        self.assertTrue(all([branch["name"] for branch in item["entry_branches"]] == original_branches for item in document.testcases))

    def test_unknown_dimension_sorts_last_and_still_blocks_preflight(self):
        data=json.loads((DRAFTS/"simple-field.json").read_text(encoding="utf-8"))
        unknown=json.loads(json.dumps(data["testcases"][0],ensure_ascii=False)); unknown["primary_dimension"]="不存在的维度"
        document=BuildDocument.from_dict({"requirement":data["requirement"],"fact_candidate_groups":[],"testcases":[unknown,data["testcases"][0]]})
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
            self.assertEqual([],validate_testcase_index(index))
            self.assertIn("| Artifact | Archive | Manifest |",index.read_text(encoding="utf-8"))

    def test_testcase_index_schema_rejects_legacy_mixed_and_malformed_tables(self):
        cases=(
            ("standard","# Testcase Index\n\n| Artifact | Archive | Manifest |\n| --- | --- | --- |\n",True),
            ("legacy-eleven","# 测试分析输出索引\n\n| 生成时间 | 来源类型 | 分析范围 | 规则版本 | 版本关系 | 校验状态 | 报告 | XMind Markdown | Workbook | Manifest | 备注 |\n| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n",False),
            ("wrong-order","| Archive | Artifact | Manifest |\n| --- | --- | --- |\n",False),
            ("missing-column","| Artifact | Archive |\n| --- | --- |\n",False),
            ("bad-separator","| Artifact | Archive | Manifest |\n| --- | --- | value |\n",False),
            ("four-column-row","| Artifact | Archive | Manifest |\n| --- | --- | --- |\n| one | archive | manifest | extra |\n",False),
        )
        with tempfile.TemporaryDirectory() as temp:
            index=Path(temp)/"index.md"
            for name,text,valid in cases:
                with self.subTest(name=name):
                    index.write_text(text,encoding="utf-8")
                    errors=validate_testcase_index(index)
                    self.assertEqual(valid,not errors)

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
                index.write_text("# Testcase Index\n\n| Artifact | Archive | Manifest |\n| --- | --- | --- |\n",encoding="utf-8"); before=index.read_bytes()
                with patch(target,side_effect=error),self.assertRaises((BuildFailure,PermissionError)):
                    archive_artifacts(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,index_path=index,artifact_id=name)
                self.assertFalse(output.exists()); self.assertEqual(before,index.read_bytes())
                self.assertEqual([],list(base.glob(f".{output.name}.staging-*")))

    def test_formal_rejects_invalid_existing_index_without_publish_or_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp); input_dir,draft,output,index=self.formal_bundle(base)
            index.write_text("# 旧索引\n\n| 生成时间 | 来源类型 | 分析范围 | 规则版本 | 版本关系 | 校验状态 | 报告 | XMind Markdown | Workbook | Manifest | 备注 |\n| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n",encoding="utf-8")
            before=index.read_bytes()
            with self.assertRaises(BuildFailure) as error:
                archive_artifacts(ROOT,input_dir=input_dir,draft_file=draft,output_dir=output,index_path=index,artifact_id="invalid-index")
            self.assertIn("ARCHIVE_INDEX_UPDATE_FAILED",{item["code"] for item in error.exception.issues})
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
