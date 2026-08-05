from __future__ import annotations

import json
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import qa_pipeline
import qa_artifact_builder
from qa_pipeline import BuildFailure, _validate_output_path, build_artifacts
from qa_artifact_builder import (
    build_models, render_evidence_traceability, render_testcase_outline,
    validate_entry_coverage_consistency,
)
from qa_contracts import validate_risk_matrix
from qa_validation import (
    navigation_details_from_xmind, testcase_details,
    validate_expected_results_consistency, validate_testcase_model_contract,
)
from qa import render_chat_confirmation_questions


FIXTURES = ROOT / "tests" / "fixtures" / "one_pass_real_style"


class ChatConfirmationTests(unittest.TestCase):
    def test_blockers_are_rendered_once_without_creating_files(self):
        points = [
            {"confirmation_id": "CONF-001", "severity": "blocking", "status": "pending", "question": "核心入口是什么？"},
            {"confirmation_id": "CONF-002", "severity": "blocking", "status": "pending", "question": "失败时如何提示？"},
            {"confirmation_id": "CONF-003", "severity": "suggested", "status": "pending", "question": "主题色是否沿用设计系统？"},
        ]
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            before = list(directory.iterdir())
            rendered = render_chat_confirmation_questions(points)
            self.assertEqual(before, list(directory.iterdir()))
        self.assertIn("CONF-001", rendered)
        self.assertIn("CONF-002", rendered)
        self.assertIn("建议确认项（不阻塞生成）", rendered)
        self.assertLess(rendered.index("CONF-001"), rendered.index("CONF-002"))

    def test_default_route_has_no_state_machine_or_identifiers(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        skill = (ROOT / "skills/qa-requirement-analysis/SKILL.md").read_text(encoding="utf-8")
        contract = (ROOT / "rules/templates/qa-generation-runtime-contract.md").read_text(encoding="utf-8")
        for text in (agents, skill, contract):
            self.assertNotIn("confirmation_only", text)
            self.assertNotIn("auto_resume", text)
            self.assertNotIn("task_id", text)
            self.assertNotIn("run_id", text)
            self.assertNotIn("qa-tasks", text)
        self.assertIn("不创建任何文件", agents)
        self.assertIn("只完整读取", skill)
        self.assertIn("禁止扫描历史 testcases", contract)

    def test_cli_does_not_require_task_run_or_resume(self):
        completed = subprocess.run(
            [sys.executable, "scripts/qa.py", "--help"],
            cwd=ROOT, check=False, capture_output=True,
        )
        stdout = completed.stdout.decode(errors="replace")
        self.assertEqual(0, completed.returncode, completed.stderr.decode(errors="replace"))
        for marker in ("--task-id", "--run-id", "confirmation-only", "resume", "apply-confirmation"):
            self.assertNotIn(marker, stdout)
        for command in ("confirm", "preflight", "build", "validate", "archive"):
            self.assertIn(command, stdout)


class UserConfirmationEvidenceTests(unittest.TestCase):
    def test_record_file_preserves_utf8_quotes_newlines_and_backslashes_atomically(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            record_file = directory / "record.json"
            output = directory / "user-confirmation.md"
            answer = '中文“引号”\n双引号 "value" 与路径 C:\\需求\\文件'
            record_file.write_text(json.dumps({
                "confirmation_id": "CONF-001", "question": "请确认？",
                "user_answer": answer, "normalized_conclusion": answer,
            }, ensure_ascii=False), encoding="utf-8")
            completed = subprocess.run([
                sys.executable, "scripts/qa.py", "confirm", "--output", str(output),
                "--record-file", str(record_file),
            ], cwd=ROOT, check=False, capture_output=True)
            self.assertEqual(0, completed.returncode, completed.stderr.decode(errors="replace"))
            self.assertIn(answer, output.read_text(encoding="utf-8"))
            self.assertFalse(any(directory.glob("*.tmp")))
    def test_cli_writes_deterministic_user_confirmation_markdown(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            output = Path(temporary) / "user-confirmation.md"
            record = json.dumps({
                "confirmation_id": "CONF-001",
                "question": "核心入口是什么？",
                "user_answer": "主列表和详情弹窗都要覆盖",
                "normalized_conclusion": "主列表与详情弹窗为两个真实入口",
            }, ensure_ascii=False)
            completed = subprocess.run(
                [sys.executable, "scripts/qa.py", "confirm", "--output", str(output), "--record-json", record, "--captured-at", "2026-08-03T10:00:00+08:00"],
                cwd=ROOT, check=False, capture_output=True,
            )
            self.assertEqual(0, completed.returncode, completed.stderr.decode(errors="replace"))
            text = output.read_text(encoding="utf-8")
            for marker in ("CONF-001", "核心入口是什么？", "主列表和详情弹窗都要覆盖", "主列表与详情弹窗为两个真实入口", "2026-08-03T10:00:00+08:00", "source_type: user_confirmation"):
                self.assertIn(marker, text)
            self.assertFalse((Path(temporary) / "qa-tasks").exists())
            second = subprocess.run(
                [sys.executable, "scripts/qa.py", "confirm", "--output", str(output), "--record-json", record],
                cwd=ROOT, check=False, capture_output=True,
            )
            self.assertNotEqual(0, second.returncode)

    def test_confirmation_source_is_normalized_and_traces_fact_risk_tc(self):
        load = lambda name: json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        requirement = load("requirement-semantic.json")
        fact = requirement["facts"][0]
        fact["source_type"] = "user_confirmation"
        fact["source_reference"] = "CONF-SOURCE"
        reference = fact["evidence_references"][0]
        reference.update({
            "source_type": "user_confirmation",
            "source_path": "tests/fixtures/one_pass_real_style/user-confirmation.md",
            "source_record_id": "CONF-SOURCE",
            "line_start": 1,
            "line_end": 1,
            "content_hash": None,
            "excerpt": "由构建器重建",
        })
        models = build_models(
            requirement,
            load("risk-semantic.json"),
            load("testcase-semantic.json"),
            evidence_root=ROOT,
            source_files=[
                "tests/fixtures/one_pass_real_style/source.md",
                "tests/fixtures/one_pass_real_style/user-confirmation.md",
            ],
            source_ids=["REQ-SOURCE", "CONF-SOURCE"],
            generated_at="2026-08-03 10:00:00",
            output_dir=ROOT / "testcases" / "unused-test-output",
            profile="local",
        )
        normalized = models.requirement["facts"][0]["evidence_references"][0]
        self.assertEqual("user_confirmation", normalized["source_type"])
        self.assertEqual("CONF-SOURCE", normalized["source_id"])
        self.assertRegex(normalized["content_hash"], r"^sha256:[0-9a-f]{64}$")
        self.assertEqual("# 用户确认记录", normalized["excerpt"])
        traceability = render_evidence_traceability(models)
        self.assertIn("user_confirmation:CONF-SOURCE", traceability)
        self.assertRegex(traceability, r"\| FACT-\d{3} .*\| RISK-\d{3} \| TC\d{3} \| 已覆盖 \|")


class PhaseTwoContractAndPathTests(unittest.TestCase):
    @staticmethod
    def case(tc_id: str, *, common_entry="入口", dimension="功能测试", steps=None, expected=None):
        return {
            "tc_id": tc_id,
            "dimension": dimension,
            "common_entry": common_entry,
            "steps": steps if steps is not None else ["点击查询"],
            "expected_results": expected if expected is not None else ["结果列表展示目标记录"],
        }

    def test_model_contract_entry_layout_and_duplicate_scope(self):
        mixed = {"cases": [self.case("TC001"), self.case("TC002", common_entry=None)]}
        self.assertIn(
            "MIXED_ENTRY_LAYOUT_IN_DIMENSION",
            {issue["error_code"] for issue in validate_testcase_model_contract(mixed)},
        )

    def test_local_risk_uses_linked_testcase_instead_of_duplicate_oracle(self):
        risk = json.loads((FIXTURES / "risk-semantic.json").read_text(encoding="utf-8"))
        risk["risk_items"][0]["core_assertion"] = "分类为取作假"
        self.assertFalse(any("core_assertion" in error for error in validate_risk_matrix(risk, evidence_root=ROOT, profile="local")))
        risk["risk_items"][0]["testcase_ids"] = []
        self.assertTrue(any("至少关联一条 TC" in error for error in validate_risk_matrix(risk, evidence_root=ROOT, profile="local")))
        self.assertTrue(any("core_assertion" in error for error in validate_risk_matrix(risk, evidence_root=ROOT, profile="formal")))

    def test_normalizer_selects_one_stable_layout_without_losing_steps(self):
        load = lambda name: json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        requirement, risk, testcase = load("requirement-semantic.json"), load("risk-semantic.json"), load("testcase-semantic.json")
        case = testcase["cases"][0]
        original_steps = list(case["steps"])
        original_expected = list(case["expected_results"])
        case.update(module_level_1="模块", module_level_2="功能", common_entry='持/清“底+T”合盈弹窗', entry_branches=[])
        models = build_models(requirement, risk, testcase, evidence_root=ROOT,
            source_files=["tests/fixtures/one_pass_real_style/source.md", "tests/fixtures/one_pass_real_style/user-confirmation.md"],
            source_ids=["REQ-SOURCE", "CONF-SOURCE"], profile="local")
        normalized = models.testcase["cases"][0]
        self.assertIsNone(normalized["common_entry"])
        self.assertNotIn("entry_branches", normalized)
        self.assertEqual(original_steps, normalized["steps"])
        self.assertEqual(original_expected, normalized["expected_results"])
        common = {"cases": [self.case("TC001"), self.case("TC002")]}
        self.assertEqual([], validate_testcase_model_contract(common))
        direct = {"cases": [self.case("TC001", common_entry=None), self.case("TC002", common_entry=None)]}
        self.assertEqual([], validate_testcase_model_contract(direct))
        duplicate = {
            "shared_entry_scope": {"groups": [{"subgroups": [{"entries": [{"entry_name": "入口"}]}]}]},
            "cases": [self.case("TC001")],
        }
        self.assertIn(
            "DUPLICATE_SHARED_AND_COMMON_ENTRY",
            {issue["error_code"] for issue in validate_testcase_model_contract(duplicate)},
        )

    def test_model_contract_step_expectation_and_fuzzy_oracles(self):
        scenarios = (
            (["一", "二", "三"], ["A", "B"], "STEP_EXPECTATION_MAPPING_AMBIGUOUS"),
            (["打开弹窗"], ["弹窗正常打开"], "FUZZY_EXPECTED_RESULT"),
        )
        for steps, expected, code in scenarios:
            with self.subTest(code=code):
                issues = validate_testcase_model_contract({
                    "cases": [self.case("TC001", steps=steps, expected=expected)]
                })
                issue = next(item for item in issues if item["error_code"] == code)
                self.assertEqual("TC001", issue["tc_id"])
                self.assertTrue(issue["json_pointer"].startswith("/cases/0"))
                self.assertEqual(
                    {"artifact", "error_code", "json_pointer", "message", "tc_id", "dimension", "details"},
                    set(issue),
                )
        for expected in (
            "目标弹窗出现，并展示已配置人员",
            "状态字段显示为正常",
        ):
            with self.subTest(expected=expected):
                self.assertEqual([], validate_testcase_model_contract({
                    "cases": [self.case("TC001", expected=[expected])]
                }))

    def test_shared_scope_is_the_entry_authority_for_linked_testcases(self):
        testcase = {
            "root_title": "共享入口权威来源",
            "shared_entry_scope": {
                "scope_id": "SCOPE-001",
                "scope_title": "适用入口（以下全部TC均需逐项执行）",
                "applies_to_tc_ids": ["TC001"],
                "groups": [{
                    "group_id": "SCOPE-001-G001",
                    "group_name": "主列表",
                    "subgroups": [{
                        "subgroup_name": "弹窗",
                        "entries": [
                            {"entry_name": "已买股弹窗"},
                            {"entry_name": "已卖股弹窗"},
                            {"entry_name": "成交股弹窗"},
                            {"entry_name": "欠股弹窗"},
                            {"entry_name": "多买股弹窗"},
                            {"entry_name": "预选股弹窗"},
                        ],
                    }],
                }],
            },
            "cases": [{
                **self.case("TC001", common_entry=None),
                "module_level_1": "权限模块",
                "module_level_2": "权限过滤",
                "test_point": "逐入口验证权限过滤",
                "risk_ids": ["RISK-001"],
                "requirement_ids": ["REQ-001"],
                "shared_entry_scope_id": "SCOPE-001",
            }],
        }
        risk = {"risk_items": [{
            "risk_id": "RISK-001",
            "business_entry": "主列表",
            "business_entries": ["主列表"],
            "conditions": [],
            "testcase_ids": ["TC001"],
        }]}
        outline = render_testcase_outline(testcase)
        issues = validate_entry_coverage_consistency(risk, testcase, outline)
        self.assertNotIn("RISK_ENTRY_NOT_COVERED", {item["error_code"] for item in issues})
        self.assertNotIn("SHARED_ENTRY_SCOPE_NOT_RENDERED", {item["error_code"] for item in issues})
        self.assertNotIn("XMIND_ENTRY_SCOPE_MISMATCH", {item["error_code"] for item in issues})
        self.assertEqual([], validate_expected_results_consistency(testcase, outline))
        self.assertEqual(testcase["cases"][0]["steps"], testcase_details(outline, testcase)["TC001"]["steps"])

    def test_risk_entry_evidence_alias_does_not_require_exact_display_name(self):
        risk = {"risk_items": [{
            "risk_id": "RISK-001", "business_entry": "权限配置",
            "business_entries": ["权限配置"], "conditions": [],
            "testcase_ids": ["TC001"], "disposition_reason": "已由关联用例覆盖",
        }]}
        testcase = {"root_title": "入口别名覆盖", "cases": [{
            "tc_id": "TC001", "dimension": "功能测试",
            "common_entry": "权限配置页面", "test_point": "权限状态",
            "steps": ["打开权限配置页面"],
            "expected_results": ["状态字段显示为正常"],
        }]}
        outline = render_testcase_outline(testcase)
        self.assertNotIn(
            "RISK_ENTRY_NOT_COVERED",
            {item["error_code"] for item in validate_entry_coverage_consistency(risk, testcase, outline)},
        )

    def test_resolved_output_path_rules(self):
        inputs = [
            FIXTURES / "requirement-semantic.json",
            FIXTURES / "risk-semantic.json",
            FIXTURES / "testcase-semantic.json",
        ]
        with tempfile.TemporaryDirectory() as temporary:
            external = Path(temporary)
            self.assertFalse(_validate_output_path(ROOT, external / "local", "local", inputs))
            with self.assertRaises(BuildFailure) as formal:
                _validate_output_path(ROOT, external / "formal", "formal", inputs)
            self.assertEqual("FORMAL_OUTPUT_OUTSIDE_REPOSITORY", formal.exception.issues[0]["error_code"])
            nonempty = external / "nonempty"
            nonempty.mkdir()
            (nonempty / "keep.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(BuildFailure) as conflict:
                _validate_output_path(ROOT, nonempty, "local", inputs)
            self.assertEqual("OUTPUT_DIRECTORY_NOT_EMPTY", conflict.exception.issues[0]["error_code"])
            self.assertEqual("keep", (nonempty / "keep.txt").read_text(encoding="utf-8"))
        with self.assertRaises(BuildFailure) as overlap:
            _validate_output_path(ROOT, FIXTURES, "local", inputs)
        self.assertEqual("OUTPUT_OVERLAPS_INPUT", overlap.exception.issues[0]["error_code"])

    def test_python_entrypoint_consolidation_contract(self):
        scripts = sorted((ROOT / "scripts").glob("*.py"))
        self.assertLessEqual(len(scripts), 38)
        removed = {
            "qa_preflight_diagnostics.py", "validate_api_automation.py",
            "validate_data_validation.py", "validate_xmind_md.py", "validate_release.py",
            "generate_schemas.py", "validate_schemas.py", "validate_formal_artifacts.py",
            "validate_ci_workflow.py", "validate_fixture_layout.py", "validate_rule_version.py",
            "validate_skill_contracts.py", "validate_repository_mode.py",
            "validate_rule_consistency.py", "validate_traceability.py", "assertion_quality.py",
            "build_qa_artifacts.py",
        }
        self.assertFalse(removed & {path.name for path in scripts})
        pipeline = (ROOT / "scripts/qa_pipeline.py").read_text(encoding="utf-8")
        validation = (ROOT / "scripts/qa_validation.py").read_text(encoding="utf-8")
        self.assertNotIn("subprocess", pipeline)
        self.assertNotIn("subprocess", validation)
        for marker in ("failure_injector", "keep_workdir", "retry_hook", "test_callback"):
            self.assertNotIn(marker, pipeline)


class SimplifiedBuilderTests(unittest.TestCase):
    def _build(self, directory: Path, **overrides):
        values = {
            "root": ROOT,
            "requirement_path": FIXTURES / "requirement-semantic.json",
            "risk_path": FIXTURES / "risk-semantic.json",
            "testcase_path": FIXTURES / "testcase-semantic.json",
            "output_dir": directory / "output",
            "artifact_id": "SIMPLIFIED-DAILY",
            "source_id": None,
            "source_type": "requirement",
            "source_files": [FIXTURES / "source.md", FIXTURES / "user-confirmation.md"],
            "build_audit_path": directory / "build-audit.json",
            "generated_at": "2026-08-03 10:00:00",
            "profile": "local",
        }
        values.update(overrides)
        return build_artifacts(**values)

    def test_profiles_share_core_outputs_and_formal_only_adds_archive_files(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            root = Path(temporary)
            outputs = {}
            expected = {
                "local": {
                    "requirement-analysis-report.md", "testcase.xmind.md",
                    "testcase.xmind", "evidence-traceability.md", "generation-report.md",
                },
                "formal": {
                    "requirement-analysis-report.md", "testcase.xmind.md",
                    "testcase.xmind", "evidence-traceability.md", "generation-report.md",
                    "requirement-analysis.json", "risk-coverage-matrix.json",
                    "testcase-model.json", "manifest.json", "delivery-summary.md",
                    "pipeline-audit.json", "evidence",
                },
            }
            for profile in ("local", "formal"):
                with self.subTest(profile=profile):
                    directory = root / profile
                    directory.mkdir()
                    index = directory / "index.md"
                    index.write_text(
                        "# index\n\n| 生成时间 | 来源类型 | 分析范围 | 规则版本 | 版本关系 | 校验状态 | 报告 | XMind Markdown | Workbook | Manifest | 备注 |\n"
                        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n",
                        encoding="utf-8",
                    )
                    if profile == "formal":
                        with patch.object(qa_pipeline, "run_task_validation", return_value=[]):
                            self._build(
                                directory, profile=profile, index_path=index,
                                build_audit_path=None,
                            )
                        self.assertIn("output/manifest.json", index.read_text(encoding="utf-8"))
                    else:
                        self._build(
                            directory, profile=profile, index_path=index,
                            build_audit_path=None,
                        )
                    outputs[profile] = directory / "output"
                    self.assertEqual(expected[profile], {path.name for path in outputs[profile].iterdir()})
                    self.assertEqual(1, len(list(outputs[profile].glob("*.xmind"))))
                    self.assertFalse(any(outputs[profile].rglob("*.py")))
                    self.assertFalse(any(path.name.endswith("_workbook.xmind") for path in outputs[profile].rglob("*.xmind")))
            for name in ("requirement-analysis-report.md", "testcase.xmind.md"):
                self.assertEqual(
                    (outputs["local"] / name).read_bytes(),
                    (outputs["formal"] / name).read_bytes(),
                )
            self.assertEqual(
                navigation_details_from_xmind(outputs["local"] / "testcase.xmind"),
                navigation_details_from_xmind(outputs["formal"] / "testcase.xmind"),
            )

    def test_local_delivers_five_files_and_runs_each_stage_once(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            result = self._build(directory)
            output = directory / "output"
            self.assertEqual({
                "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
                "evidence-traceability.md", "generation-report.md",
            }, {path.name for path in output.iterdir()})
            self.assertEqual(1, len(list(output.glob("*.xmind"))))
            self.assertFalse((output / "manifest.json").exists())
            self.assertFalse((output / "evidence").exists())
            self.assertFalse((output / "qa-tasks").exists())
            audit = json.loads(Path(result["build_audit"]).read_text(encoding="utf-8"))["runs"][0]
            counts = audit["event_counts"]
            self.assertEqual(1, counts["build_invocation_count"])
            self.assertEqual(0, counts["retry_count"])
            self.assertEqual(1, counts["xmind_count"])
            self.assertEqual(5, counts["created_file_count"])
            self.assertIsNone(counts["failed_stage"])
            traceability = (output / "evidence-traceability.md").read_text(encoding="utf-8")
            self.assertIn("Fact ID", traceability)
            self.assertIn("Risk ID", traceability)
            self.assertIn("Testcase ID", traceability)
            report = (output / "generation-report.md").read_text(encoding="utf-8")
            for marker in ("用例数量", "优先级统计", "入口覆盖", "风险覆盖", "Preflight 结果", "XMind 校验结果", "最终文件清单"):
                self.assertIn(marker, report)
            self.assertIn("## Preflight 结果\n\n- 通过", report)

    def test_normalized_model_object_reaches_the_only_official_preflight(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            original_build = qa_pipeline.build_models
            original_preflight = qa_pipeline.preflight_models_and_rendering
            original_normalize = qa_artifact_builder.normalize_testcase_structure
            seen: dict[str, object] = {"normalize_count": 0, "preflight_count": 0}

            def normalize(*args, **kwargs):
                seen["normalize_count"] = int(seen["normalize_count"]) + 1
                return original_normalize(*args, **kwargs)

            def build(*args, **kwargs):
                models = original_build(*args, **kwargs)
                seen["built_models"] = models
                return models

            def preflight(root, models, *args, **kwargs):
                seen["preflight_count"] = int(seen["preflight_count"]) + 1
                seen["preflight_models"] = models
                return original_preflight(root, models, *args, **kwargs)

            with patch.object(qa_artifact_builder, "normalize_testcase_structure", side_effect=normalize), patch.object(
                qa_pipeline, "build_models", side_effect=build,
            ), patch.object(qa_pipeline, "preflight_models_and_rendering", side_effect=preflight):
                self._build(directory, build_audit_path=None)
            self.assertEqual(1, seen["normalize_count"])
            self.assertEqual(1, seen["preflight_count"])
            self.assertIs(seen["built_models"], seen["preflight_models"])

    def test_missing_entry_fails_before_preflight_without_normalization_retry(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            testcase = json.loads((FIXTURES / "testcase-semantic.json").read_text(encoding="utf-8"))
            testcase["cases"][0]["entry_branches"] = [
                {"branch_id": "B1", "steps": ["点击问号"], "expected_results": ["显示具体说明"]},
                {"branch_id": "B2", "steps": ["点击问号"], "expected_results": ["显示具体说明"]},
            ]
            testcase["cases"][0]["steps"] = []
            testcase["cases"][0]["expected_results"] = []
            testcase_path = directory / "testcase.json"
            testcase_path.write_text(json.dumps(testcase, ensure_ascii=False), encoding="utf-8")
            with patch.object(
                qa_artifact_builder, "normalize_testcase_structure",
                wraps=qa_artifact_builder.normalize_testcase_structure,
            ) as normalize, patch.object(
                qa_pipeline, "preflight_models_and_rendering",
                wraps=qa_pipeline.preflight_models_and_rendering,
            ) as preflight, self.assertRaises(BuildFailure) as failure:
                self._build(directory, testcase_path=testcase_path, build_audit_path=None)
            self.assertEqual(1, normalize.call_count)
            self.assertEqual(0, preflight.call_count)
            self.assertTrue(any(item["error_code"] == "TESTCASE_MULTIPLE_ENTRY_ERROR" for item in failure.exception.issues))

    def test_local_stages_external_inputs_without_modifying_them(self):
        with tempfile.TemporaryDirectory() as external, tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            external_root = Path(external)
            copied = {}
            for name in ("requirement-semantic.json", "risk-semantic.json", "testcase-semantic.json", "source.md", "user-confirmation.md"):
                source = FIXTURES / name
                target = external_root / name
                shutil.copy2(source, target)
                copied[name] = target
            before = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in copied.items()}
            result = build_artifacts(
                ROOT, requirement_path=copied["requirement-semantic.json"],
                risk_path=copied["risk-semantic.json"], testcase_path=copied["testcase-semantic.json"],
                output_dir=Path(temporary) / "output", artifact_id="EXTERNAL-LOCAL",
                source_id=None, source_type="requirement",
                source_files=[copied["source.md"], copied["user-confirmation.md"]], profile="local",
            )
            self.assertEqual("passed", result["status"])
            self.assertEqual(before, {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in copied.items()})
            self.assertFalse((ROOT / ".qa-work" / "external-local").exists())
            trace = (Path(temporary) / "output" / "evidence-traceability.md").read_text(encoding="utf-8")
            self.assertNotIn(str(external_root), trace)

    def test_ambiguous_multi_entry_step_is_rejected_before_publish(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            testcase = json.loads((FIXTURES / "testcase-semantic.json").read_text(encoding="utf-8"))
            testcase["cases"][0]["common_entry"] = "进入主列表/详情弹窗"
            testcase_path = directory / "testcase.json"
            testcase_path.write_text(json.dumps(testcase, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(BuildFailure) as failure:
                self._build(directory, testcase_path=testcase_path, build_audit_path=None)
            self.assertTrue(any(item.get("error_code") == "AMBIGUOUS_MULTI_ENTRY_STEP" for item in failure.exception.issues))
            self.assertFalse((directory / "output").exists())

    def test_new_python_in_qa_work_fails_and_is_removed(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)
            prohibited = ROOT / ".qa-work" / "simplified-gate-test" / "fix_requirement.py"

            original = qa_pipeline.preflight_models_and_rendering

            def create_prohibited(*args, **kwargs):
                prohibited.parent.mkdir(parents=True, exist_ok=True)
                prohibited.write_text("raise SystemExit(1)\n", encoding="utf-8")
                return original(*args, **kwargs)

            try:
                with patch.object(
                    qa_pipeline, "preflight_models_and_rendering",
                    side_effect=create_prohibited,
                ), self.assertRaisesRegex(BuildFailure, "TEMPORARY_SCRIPT_CREATED"):
                    self._build(directory, build_audit_path=None)
                self.assertFalse(prohibited.exists())
                self.assertFalse((directory / "output").exists())
            finally:
                try:
                    prohibited.parent.rmdir()
                except OSError:
                    pass

    def test_validation_failure_has_no_success_report_or_retry_artifacts(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary)

            with patch.object(
                qa_pipeline, "run_task_validation",
                return_value=["forced validator error"],
            ), self.assertRaises(BuildFailure):
                self._build(directory, build_audit_path=None)
            self.assertFalse((directory / "output").exists())
            self.assertFalse(any(directory.rglob("generation-report.md")))
            self.assertFalse(any(directory.rglob("*diagnostics-0002*")))


if __name__ == "__main__":
    unittest.main()
