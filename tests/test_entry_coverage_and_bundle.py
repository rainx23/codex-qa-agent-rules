from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import qa_pipeline
from qa_pipeline import build_artifacts
from qa_artifact_builder import (
    _build_shared_entry_scope,
    build_effective_entry_coverage,
    render_xmind_markdown,
    validate_entry_coverage_consistency,
)
from qa_validation import validate_markdown_text
from qa import run_preflight
from validate_manifest import validate_manifest_file


REAL_STYLE = ROOT / "tests/fixtures/one_pass_real_style"


class EntryCoverageTests(unittest.TestCase):
    def case(self, tc_id: str, entries: list[str]) -> dict:
        return {
            "tc_id": tc_id,
            "dimension": "功能测试",
            "common_entry": "入口集合",
            "test_point": "入口覆盖",
            "risk_ids": ["RISK-001"],
            "entry_branches": [
                {
                    "branch_id": f"{tc_id}-B{index:02d}",
                    "entry_name": entry,
                    "steps": [f"从{entry}执行检查"],
                    "expected_results": [f"{entry}展示目标字段"],
                }
                for index, entry in enumerate(entries, 1)
            ],
        }

    def risk(
        self,
        entries: list[str],
        reason: str = "由TC001覆盖",
        testcase_ids: list[str] | None = None,
    ) -> dict:
        return {
            "risk_items": [{
                "risk_id": "RISK-001",
                "business_entry": entries[0],
                "business_entries": entries,
                "testcase_ids": testcase_ids or ["TC001"],
                "disposition_reason": reason,
            }],
        }

    def make_testcase(self, cases: list[dict], scope: dict | None = None) -> dict:
        value = {"root_title": "入口覆盖", "cases": cases}
        if scope is not None:
            value["shared_entry_scope"] = scope
        return value

    def outline(self, testcase: dict):
        return validate_markdown_text(
            render_xmind_markdown(testcase), "<entry-coverage-test>"
        )

    def codes(self, risk: dict, testcase: dict, outline=None) -> list[str]:
        return [
            item["error_code"]
            for item in validate_entry_coverage_consistency(
                risk, testcase, outline
            )
        ]

    def test_risk_declares_three_entries_but_tc_covers_two(self):
        testcase = self.make_testcase([self.case("TC001", ["订单列表", "汇总卡片"])])
        issues = validate_entry_coverage_consistency(
            self.risk(["订单列表", "汇总卡片", "持仓详情"]),
            testcase,
            self.outline(testcase),
        )
        missing = next(
            item for item in issues
            if item["error_code"] == "RISK_ENTRY_NOT_COVERED"
        )
        self.assertIn("持仓详情", missing["message"])
        self.assertIn("实际覆盖", missing["message"])

    def test_direct_module_leaf_is_an_exact_effective_entry(self):
        testcase = self.make_testcase([{
            **self.case("TC001", []),
            "common_entry": None,
            "module_level_1": "汇总卡",
            "module_level_2": "分配做T汇总弹窗",
            "entry_branches": None,
            "steps": ["打开弹窗"],
            "expected_results": ["弹窗展示目标股票"],
        }])
        testcase["cases"][0].pop("entry_branches")
        coverage = build_effective_entry_coverage(testcase)
        self.assertEqual(
            ["分配做T汇总弹窗", "汇总卡分配做T汇总弹窗"],
            coverage["TC001"]["entries"],
        )
        self.assertEqual(
            [],
            validate_entry_coverage_consistency(
                self.risk(["分配做T汇总弹窗"]), testcase, self.outline(testcase),
            ),
        )

    def test_direct_module_qualified_path_is_an_exact_effective_entry(self):
        testcase = self.make_testcase([{
            **self.case("TC001", []),
            "common_entry": None,
            "module_level_1": "主列表",
            "module_level_2": "预选股弹窗",
            "entry_branches": None,
            "steps": ["打开弹窗"],
            "expected_results": ["弹窗展示基线股票"],
        }])
        testcase["cases"][0].pop("entry_branches")
        self.assertEqual(
            [],
            validate_entry_coverage_consistency(
                self.risk(["主列表预选股弹窗"]), testcase, self.outline(testcase),
            ),
        )

    def test_direct_module_does_not_use_fuzzy_entry_matching(self):
        testcase = self.make_testcase([{
            **self.case("TC001", []),
            "common_entry": None,
            "module_level_1": "权限配置",
            "module_level_2": "字段条件",
            "entry_branches": None,
            "steps": ["打开配置"],
            "expected_results": ["配置字段展示目标条件"],
        }])
        testcase["cases"][0].pop("entry_branches")
        issues = validate_entry_coverage_consistency(
            self.risk(["权限配置页面"]), testcase, self.outline(testcase),
        )
        self.assertEqual(["RISK_ENTRY_NOT_COVERED"], [
            issue["error_code"] for issue in issues
        ])
        self.assertEqual(["权限配置页面"], issues[0]["details"]["missing_entries"])
        self.assertEqual(
            ["字段条件", "权限配置字段条件"],
            issues[0]["details"]["effective_entries"]["TC001"],
        )
        self.assertTrue(issues[0]["details"]["coverage_sources"]["TC001"])

    def test_global_scope_applies_only_to_declared_cases(self):
        testcase = self.make_testcase(
            [self.case("TC001", []), self.case("TC002", [])],
            {
                "scope_id": "SCOPE-001",
                "scope_title": "适用入口（以下全部TC均需逐项执行）",
                "applies_to_tc_ids": ["TC001"],
                "groups": [{
                    "group_id": "SCOPE-001-G001",
                    "group_name": "共享入口",
                    "subgroups": [{
                        "subgroup_name": "弹窗",
                        "entries": [{"entry_name": f"入口{index}"} for index in range(1, 7)],
                    }],
                }],
            },
        )
        for case in testcase["cases"]:
            case.pop("entry_branches")
            case["common_entry"] = None
            case["module_level_1"] = "模块"
            case["module_level_2"] = case["tc_id"]
        coverage = build_effective_entry_coverage(testcase)
        self.assertEqual(["SCOPE-001"], coverage["TC001"]["scope_ids"])
        self.assertEqual([], coverage["TC002"]["scope_ids"])
        self.assertEqual(["TC002", "模块TC002"], coverage["TC002"]["entries"])

    def test_shared_scope_text_without_structured_scope_fails(self):
        testcase = self.make_testcase([self.case("TC001", ["订单列表", "汇总卡片"])])
        self.assertIn(
            "SHARED_ENTRY_SCOPE_DECLARED_BUT_MISSING",
            self.codes(
                self.risk(
                    ["订单列表", "汇总卡片"],
                    "使用shared_entry_scope覆盖全部2个入口",
                ),
                testcase,
                self.outline(testcase),
            ),
        )

    def test_disposition_entry_count_must_match_structured_count(self):
        testcase = self.make_testcase([self.case("TC001", ["订单列表", "汇总卡片"])])
        self.assertIn(
            "BUSINESS_ENTRY_COUNT_MISMATCH",
            self.codes(
                self.risk(["订单列表", "汇总卡片"], "覆盖全部3个入口"),
                testcase,
                self.outline(testcase),
            ),
        )

    def test_concrete_branches_cover_all_risk_entries(self):
        testcase = self.make_testcase([
            self.case("TC001", ["订单列表", "汇总卡片", "持仓详情"])
        ])
        self.assertEqual(
            [],
            validate_entry_coverage_consistency(
                self.risk(["订单列表", "汇总卡片", "持仓详情"]),
                testcase,
                self.outline(testcase),
            ),
        )

    def shared_testcase(self) -> dict:
        entries = [f"交易工作台-业务视图-{index}" for index in range(1, 7)]
        scope = {
            "scope_id": "SCOPE-001",
            "scope_title": "适用入口（以下全部TC均需逐项执行）",
            "applies_to_tc_ids": ["TC001"],
            "groups": [{
                "group_name": "全部业务入口",
                "subgroups": [{
                    "subgroup_name": "共享入口",
                    "entries": [{"entry_name": entry} for entry in entries],
                }],
            }],
        }
        case = self.case("TC001", [])
        case.pop("entry_branches")
        case["shared_entry_scope_id"] = "SCOPE-001"
        case["steps"] = ["逐项打开共享入口并检查字段"]
        case["expected_results"] = ["每个入口均展示目标字段"]
        return self.make_testcase([case], scope)

    def test_shared_scope_covers_all_entries_and_is_rendered(self):
        testcase = self.shared_testcase()
        entries = [f"交易工作台-业务视图-{index}" for index in range(1, 7)]
        self.assertEqual(
            [],
            validate_entry_coverage_consistency(
                self.risk(
                    entries,
                    "使用shared_entry_scope覆盖全部6个入口",
                ),
                testcase,
                self.outline(testcase),
            ),
        )

    def test_builder_derives_scope_only_from_identical_real_shared_entries(self):
        entries = [f"交易工作台-业务视图-{index}" for index in range(1, 7)]
        first = self.case("DRAFT-01", entries)
        second = self.case("DRAFT-02", entries)
        for case in (first, second):
            for branch in case["entry_branches"]:
                branch["steps"] = ["打开当前共享入口并检查目标字段"]
                branch["expected_results"] = ["目标字段展示确定值"]
        testcase = self.make_testcase([first, second])
        log = []
        _build_shared_entry_scope(testcase, log)
        self.assertEqual(
            ["DRAFT-01", "DRAFT-02"],
            testcase["shared_entry_scope"]["applies_to_tc_ids"],
        )
        self.assertNotIn("entry_branches", first)
        self.assertNotIn("entry_branches", second)
        self.assertTrue(all(
            item["entry_name"].startswith("交易工作台-")
            for item in testcase["shared_entry_scope"]["groups"][0][
                "subgroups"
            ][0]["entries"]
        ))

    def test_builder_derives_scope_for_one_unambiguous_six_entry_case(self):
        entries = [f"交易工作台-业务视图-{index}" for index in range(1, 7)]
        case = self.case("DRAFT-01", entries)
        for branch in case["entry_branches"]:
            branch["steps"] = ["打开当前共享入口并检查目标字段"]
            branch["expected_results"] = ["目标字段展示确定值"]
        testcase = self.make_testcase([case])
        log = []
        _build_shared_entry_scope(testcase, log)
        self.assertEqual(["DRAFT-01"], testcase["shared_entry_scope"]["applies_to_tc_ids"])
        self.assertEqual("SCOPE-001", case["shared_entry_scope_id"])
        self.assertNotIn("entry_branches", case)

    def test_shared_scope_missing_from_markdown_fails(self):
        testcase = self.shared_testcase()
        markdown_model = copy.deepcopy(testcase)
        markdown_model.pop("shared_entry_scope")
        outline = self.outline(markdown_model)
        self.assertIn(
            "SHARED_ENTRY_SCOPE_NOT_RENDERED",
            self.codes(
                self.risk(
                    [f"交易工作台-业务视图-{index}" for index in range(1, 7)],
                    "使用shared_entry_scope覆盖全部6个入口",
                ),
                testcase,
                outline,
            ),
        )

    def test_duplicate_environment_entries_do_not_inflate_count(self):
        testcase = self.make_testcase([self.case(
            "TC001", ["订单列表（模拟交易）", "订单列表（正式交易）"]
        )])
        self.assertIn(
            "BUSINESS_ENTRY_COUNT_MISMATCH",
            self.codes(
                self.risk(["订单列表（模拟交易）", "订单列表（正式交易）"]),
                testcase,
                self.outline(testcase),
            ),
        )

    def test_simulated_and_formal_environments_are_both_required(self):
        case = self.case("TC001", [])
        case.pop("entry_branches")
        case["common_entry"] = "订单列表"
        case["steps"] = ["从订单列表执行检查"]
        case["expected_results"] = ["订单列表展示目标字段"]
        case["environment_refs"] = ["模拟交易", "正式交易"]
        testcase = self.make_testcase([case])
        self.assertEqual(
            [],
            validate_entry_coverage_consistency(
                self.risk(["订单列表"], "覆盖全部1个入口×2交易环境"),
                testcase,
                self.outline(testcase),
            ),
        )
        missing_case = copy.deepcopy(case)
        missing_case["environment_refs"] = ["模拟交易"]
        missing_formal = self.make_testcase([missing_case])
        self.assertIn(
            "RISK_ENTRY_NOT_COVERED",
            self.codes(
                self.risk(["订单列表"], "覆盖全部1个入口×2交易环境"),
                missing_formal,
                None,
            ),
        )

    def test_environment_suffix_is_rejected_in_testcase_entry_name(self):
        testcase = self.make_testcase([self.case(
            "TC001", ["订单列表（模拟交易）", "订单列表（正式交易）"]
        )])
        codes = self.codes(self.risk(["订单列表"]), testcase, self.outline(testcase))
        self.assertEqual(2, codes.count("ENTRY_NAME_CONTAINS_ENVIRONMENT"))

    def test_condition_label_is_rejected_as_entry_name(self):
        testcase = self.make_testcase([
            self.case("TC001", ["订单列表", "黑灰对比场景"])
        ])
        risk = self.risk(["订单列表"])
        risk["risk_items"][0]["conditions"] = ["黑灰对比场景"]
        codes = self.codes(risk, testcase, self.outline(testcase))
        self.assertIn("CONDITION_USED_AS_ENTRY_NAME", codes)
        self.assertIn("TESTCASE_ENTRY_NOT_DECLARED", codes)

    def test_condition_label_is_rejected_in_risk_business_entries(self):
        testcase = self.make_testcase([
            self.case("TC001", ["订单列表", "黑灰对比场景"])
        ])
        risk = self.risk(["订单列表", "黑灰对比场景"])
        risk["risk_items"][0]["conditions"] = ["黑灰对比场景"]
        self.assertIn(
            "CONDITION_USED_AS_BUSINESS_ENTRY",
            self.codes(risk, testcase, self.outline(testcase)),
        )

    def test_testcase_branch_must_be_declared_by_linked_risk(self):
        testcase = self.make_testcase([self.case("TC001", ["订单列表", "未知业务弹窗"])])
        self.assertIn(
            "TESTCASE_ENTRY_NOT_DECLARED",
            self.codes(
                self.risk(["订单列表"]),
                testcase,
                self.outline(testcase),
            ),
        )

    def test_xmind_entry_nodes_must_match_testcase_model(self):
        testcase = self.make_testcase([self.case("TC001", ["订单列表", "汇总卡片"])])
        markdown_model = self.make_testcase([
            self.case("TC001", ["订单列表", "持仓详情"])
        ])
        self.assertIn(
            "XMIND_ENTRY_SCOPE_MISMATCH",
            self.codes(
                self.risk(["订单列表", "汇总卡片"]),
                testcase,
                self.outline(markdown_model),
            ),
        )


class BundleAndAuditTests(unittest.TestCase):
    def test_runtime_contract_keeps_all_one_pass_safety_gates(self):
        text = (
            ROOT / "rules/templates/qa-generation-runtime-contract.md"
        ).read_text(encoding="utf-8")
        for marker in (
            "唯一正式入口",
            "首次 Preflight",
            "最终校验",
            "禁止扫描历史 testcases",
            "修复脚本",
            "两个真实来源",
            "多真实入口规范化",
            "各执行一次",
        ):
            self.assertIn(marker, text)

    def write_models(
        self,
        directory: Path,
        *,
        risk_name: str = "risk-semantic.json",
        testcase_name: str = "testcase-semantic.json",
    ) -> tuple[Path, Path, Path, Path]:
        source = directory / "inputs/source.md"
        source.parent.mkdir(parents=True)
        source.write_text(
            (REAL_STYLE / "source.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        original_source = (
            REAL_STYLE / "source.md"
        ).resolve().relative_to(ROOT).as_posix()
        replacement = source.resolve().relative_to(ROOT).as_posix()

        def replace_paths(value):
            if isinstance(value, dict):
                return {key: replace_paths(item) for key, item in value.items()}
            if isinstance(value, list):
                return [replace_paths(item) for item in value]
            return replacement if value == original_source else value

        paths = []
        for name in ("requirement-semantic.json", risk_name, testcase_name):
            model = json.loads((REAL_STYLE / name).read_text(encoding="utf-8"))
            path = directory / "inputs" / name
            path.write_text(
                json.dumps(replace_paths(model), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            paths.append(path)
        return paths[0], paths[1], paths[2], source

    def build(
        self,
        directory: Path,
        *,
        risk_name: str = "risk-semantic.json",
        testcase_name: str = "testcase-semantic.json",
    ):
        requirement, risk, testcase, source = self.write_models(
            directory,
            risk_name=risk_name,
            testcase_name=testcase_name,
        )
        artifact_id = f"portable-bundle-{directory.name.lower()}"
        output = ROOT / "testcases" / artifact_id
        self.addCleanup(shutil.rmtree, output, True)
        self.addCleanup(
            (ROOT / "testcases" / f"{artifact_id}.build-audit.json").unlink,
            missing_ok=True,
        )
        index = directory / "index.md"
        shutil.copy2(ROOT / "testcases/index.md", index)
        validator = Mock(return_value=[])
        with patch.object(qa_pipeline, "update_index"), patch.object(
            qa_pipeline, "run_task_validation", validator
        ):
            result = build_artifacts(
                ROOT,
                requirement_path=requirement,
                risk_path=risk,
                testcase_path=testcase,
                output_dir=output,
                artifact_id=artifact_id,
                source_id="PORTABLE-BUNDLE",
                source_type="requirement",
                source_files=[source],
                index_path=index,
                build_audit_path=directory / "build-audit.json",
                profile="formal",
                generated_at="2026-07-24 10:00:00",
            )
        return result, output, directory / "inputs", validator

    def test_environment_condition_shared_scope_fixture_passes_first_build(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            result, output, _, validator = self.build(
                Path(temporary),
                risk_name="risk-environment-shared-scope-semantic.json",
                testcase_name="testcase-environment-shared-scope-semantic.json",
            )
            audit = json.loads(
                Path(result["build_audit"]).read_text(encoding="utf-8")
            )
            pipeline = json.loads(Path(result["audit"]).read_text(encoding="utf-8"))
            self.assertEqual("passed", result["status"])
            self.assertEqual(1, audit["run_count"])
            self.assertEqual(1, audit["runs"][0]["event_counts"]["build_invocation_count"])
            self.assertEqual(0, audit["runs"][0]["event_counts"]["retry_count"])
            self.assertEqual(1, pipeline["run_count"])
            self.assertTrue(Path(result["paths"]["xmind"]).exists())
            validator.assert_called_once()

    def test_bundle_snapshots_evidence_and_survives_input_deletion(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            result, output, inputs, validator = self.build(Path(temporary))
            shutil.rmtree(inputs)
            evidence = list((output / "evidence").glob("*"))
            self.assertEqual(["source.md"], [path.name for path in evidence])
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                [f"{output.relative_to(ROOT).as_posix()}/evidence/source.md"],
                manifest["source_files"],
            )
            _, errors = validate_manifest_file(output / "manifest.json")
            self.assertEqual([], errors)
            validator.assert_called_once()
            self.assertEqual("passed", result["status"])

    def test_copied_bundle_validates_without_original_inputs(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            _, output, inputs, _ = self.build(Path(temporary))
            shutil.rmtree(inputs)
            with tempfile.TemporaryDirectory() as portable:
                portable_root = Path(portable)
                copied = portable_root / "testcases" / output.name
                copied.parent.mkdir(parents=True)
                shutil.copytree(output, copied)
                _, errors = validate_manifest_file(copied / "manifest.json")
                self.assertEqual([], errors)

    def test_pipeline_audit_separates_normalization_from_patch_counts(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            result, _, _, _ = self.build(Path(temporary))
            audit = json.loads(Path(result["audit"]).read_text(encoding="utf-8"))
            publish = next(stage for stage in audit["runs"][0]["stages"] if stage["stage"] == "publish")
            self.assertNotIn("source_model_patch_count", publish)
            self.assertNotIn("formal_artifact_patch_count", publish)
            self.assertNotIn("source_model_write_count", publish)
            self.assertEqual(1, audit["run_count"])
            self.assertGreaterEqual(audit["runs"][0]["event_counts"]["stage_count"], 8)


class RealStyleEntryFixtureTests(unittest.TestCase):
    def preflight(self, risk_name: str) -> list[dict[str, str]]:
        return run_preflight(
            ROOT,
            REAL_STYLE / "requirement-semantic.json",
            REAL_STYLE / risk_name,
            REAL_STYLE / "testcase-multi-entry-semantic.json",
            source_files=[REAL_STYLE / "source.md"],
            generated_at="2026-07-24 10:00:00",
        )

    def test_multi_entry_fixture_passes_in_one_preflight(self):
        self.assertEqual([], self.preflight("risk-multi-entry-semantic.json"))

    def test_missing_entry_fixture_reports_exact_entry(self):
        issues = self.preflight("risk-missing-entry-semantic.json")
        self.assertEqual(["RISK_ENTRY_NOT_COVERED"], [
            issue["error_code"] for issue in issues
        ])
        self.assertIn("订单摘要-导出视图", issues[0]["message"])


if __name__ == "__main__":
    unittest.main()
