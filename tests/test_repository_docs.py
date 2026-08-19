from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_repository_docs import REQUIRED_README_DIRECTORIES, validate_repository, validate_skill_catalog
from qa import build_parser as build_qa_parser


def create_repository(root: Path) -> None:
    (root / "RULE_VERSION").write_text("2.4.0\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text(
        "# 版本历史\n\nRULE_VERSION 是唯一版本来源。\n\n"
        "## [2.4.0] - 2026-07-17\n\n### Added\n\n- Test.\n\n"
        "## [2.3.0] - 日期待确认\n\n### Baseline\n",
        encoding="utf-8",
    )
    rule = root / "rules/core/repository-documentation-rules.md"
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_text("小内容修改豁免\n不得根据当前文件状态编造历史版本\n历史信息不足\n", encoding="utf-8")
    for relative in REQUIRED_README_DIRECTORIES:
        path = root / relative / "README.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Test\n\n## 目录定位\n\nTest.\n\n## 维护约束\n\nTest.\n", encoding="utf-8")

    (root / ".codebuddy/skills").mkdir(parents=True, exist_ok=True)
    (root / "CODEBUDDY.md").write_text(
        "# CodeBuddy\n\n"
        "@AGENTS.md\n\n"
        "读取 AGENTS.md。\n\n"
        "包装入口位于 .codebuddy/skills/。\n\n"
        "发布前运行 scripts/qa_repo.py release。\n",
        encoding="utf-8",
    )


class RepositoryDocumentationTests(unittest.TestCase):
    def validate_fixture(self, mutate=None) -> list[str]:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            create_repository(root)
            if mutate:
                mutate(root)
            return validate_repository(root)

    def test_valid_repository_passes(self):
        self.assertEqual([], self.validate_fixture())

    def test_missing_readme_fails(self):
        self.assertTrue(any("skills 缺少 README.md" in item for item in self.validate_fixture(lambda root: (root / "skills/README.md").unlink())))

    def test_empty_readme_fails(self):
        self.assertTrue(any("README.md 为空" in item for item in self.validate_fixture(lambda root: (root / "tests/README.md").write_text("", encoding="utf-8"))))

    def test_missing_changelog_fails(self):
        self.assertTrue(any("缺少 CHANGELOG.md" in item for item in self.validate_fixture(lambda root: (root / "CHANGELOG.md").unlink())))

    def test_missing_current_version_fails(self):
        self.assertTrue(any("缺少当前 RULE_VERSION" in item for item in self.validate_fixture(lambda root: (root / "CHANGELOG.md").write_text("RULE_VERSION\n## [2.3.0] - 2026-07-16\n", encoding="utf-8"))))

    def test_duplicate_version_fails(self):
        self.assertTrue(any("重复版本" in item for item in self.validate_fixture(lambda root: (root / "CHANGELOG.md").write_text((root / "CHANGELOG.md").read_text(encoding="utf-8") + "\n## [2.4.0] - 2026-07-16\n", encoding="utf-8"))))

    def test_invalid_version_format_fails(self):
        self.assertTrue(any("版本标题或日期格式错误" in item for item in self.validate_fixture(lambda root: (root / "CHANGELOG.md").write_text("RULE_VERSION\n## [2.4] - 2026-07-17\n", encoding="utf-8"))))

    def test_invalid_date_fails(self):
        self.assertTrue(any("日期不是" in item for item in self.validate_fixture(lambda root: (root / "CHANGELOG.md").write_text("RULE_VERSION\n## [2.4.0] - 2026/07/17\n", encoding="utf-8"))))

    def test_version_order_fails(self):
        self.assertTrue(any("未按从新到旧排序" in item for item in self.validate_fixture(lambda root: (root / "CHANGELOG.md").write_text("RULE_VERSION\n## [2.3.0] - 2026-07-16\n## [2.4.0] - 2026-07-17\n", encoding="utf-8"))))

    def test_readme_history_fails(self):
        self.assertTrue(any("独立完整版本历史" in item for item in self.validate_fixture(lambda root: (root / "skills/README.md").write_text("## 目录定位\n## 维护约束\n## [2.4.0]\n", encoding="utf-8"))))

    def test_governance_rule_contains_exemption_and_history_guards(self):
        self.assertTrue(any("缺少规则" in item for item in self.validate_fixture(lambda root: (root / "rules/core/repository-documentation-rules.md").write_text("", encoding="utf-8"))))

    def test_root_readme_skill_catalog_matches_actual_directories(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("qa-one", "qa-two"):
                path = root / "skills" / name / "SKILL.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"---\nname: {name}\n---\n", encoding="utf-8")
            (root / "README.md").write_text(
                "# Test\n\n## 2 个 QA Skills\n\n"
                "- [one](skills/qa-one/SKILL.md)\n- [two](skills/qa-two/SKILL.md)\n",
                encoding="utf-8",
            )
            self.assertEqual([], validate_skill_catalog(root))
            (root / "README.md").write_text(
                "# Test\n\n## 2 个 QA Skills\n\n- [one](skills/qa-one/SKILL.md)\n",
                encoding="utf-8",
            )
            self.assertTrue(any("清单与实际" in item for item in validate_skill_catalog(root)))

    def test_current_root_readme_covers_user_workflows_before_cli(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8-sig")
        required = (
            "## 核心能力", "## 快速开始", "## Codex / CodeBuddy 提示词用法", "## 需求输入", "## 完整工作流程",
            "## 待确认机制", "## 正式输出", "## XMind 结构保证",
            "## Codex 与 CodeBuddy", "## 5 个 QA Skills", "## 维护者与调试",
            "需求预审", "需求分析", "测试用例与 XMind", "代码 Diff 分析",
            "requirement-source.md", "user-confirmation.md",
            "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
            "evidence-traceability.md", "generation-report.md",
            "以下提示词 Codex 和 CodeBuddy 通用", "MCP 当前禅道需求",
            "聊天文字/截图/附件", "用户无需提前创建",
            "以上待确认内容已经确认完成",
        )
        for marker in required:
            self.assertIn(marker, text)
        self.assertLess(text.index("## 快速开始"), text.index("## 维护者与调试"))
        for dimension in ("功能测试", "数据测试", "异常测试", "权限测试", "导出测试", "兼容性测试", "回归测试", "SQL验证"):
            self.assertIn(dimension, text)
        for label in ("前置条件", "操作步骤", "预期结果", "优先级"):
            self.assertIn(f'“{label}”', text)
        self.assertIn("普通用户不需要提供或维护", text)
        self.assertIn("CodeBuddy：.codebuddy/skills 薄包装 → 根正式 Skill → rules/core", text)

    def test_current_root_readme_distinguishes_local_formal_and_user_blocking(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8-sig")
        for marker in (
            "### Local 与 Formal", "默认交付 Local", "Formal 正式归档",
            "只有用户明确要求", "业务 Blocking", "user-confirmation.md",
        ):
            self.assertIn(marker, text)

    def test_current_root_readme_recommends_conversation_sources_over_local_input(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8-sig")
        prompt_start = text.index("### 推荐提示词清单")
        prompt_end = text.index("### Local 与 Formal", prompt_start)
        prompt_section = text[prompt_start:prompt_end]
        self.assertNotIn("qa-inputs/<需求名称>", prompt_section)
        self.assertIn("`qa-inputs` 只是可选的本地文件输入方式", text)
        for marker in ("禅道 MCP", "当前聊天文字", "截图", "附件", "Agent 负责保存确认 Evidence"):
            self.assertIn(marker, text)
        prompt_rows = [line for line in prompt_section.splitlines() if line.startswith("| ")][2:]
        self.assertEqual(15, len(prompt_rows))
        for row in prompt_rows:
            self.assertEqual(2, row.count(" |"), row)

    def test_current_readmes_do_not_advertise_removed_capabilities(self):
        root_text = (ROOT / "README.md").read_text(encoding="utf-8-sig")
        for marker in (
            "API Automation", "Knowledge Management", "Execution Instances",
            "Testcase Value Assessment", "Schema Export", "禅道专项 Profile",
        ):
            self.assertNotIn(marker, root_text)

        rules_text = (ROOT / "rules/README.md").read_text(encoding="utf-8-sig")
        for marker in ("profiles/", "templates/", "qa_contracts", "schema-check"):
            self.assertNotIn(marker, rules_text)

    def test_current_root_readme_relative_links_exist(self):
        path = ROOT / "README.md"
        text = path.read_text(encoding="utf-8-sig")
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
            relative = target.split("#", 1)[0]
            if relative and "://" not in relative:
                self.assertTrue((path.parent / relative).resolve().exists(), target)

    def test_current_root_readme_cli_catalog_matches_qa_parser(self):
        parser = build_qa_parser()
        subparsers = next(action for action in parser._actions if hasattr(action, "choices") and action.choices)
        actual = set(subparsers.choices)
        text = (ROOT / "README.md").read_text(encoding="utf-8-sig")
        listed = set(re.findall(r"python scripts/qa\.py ([a-z-]+)", text))
        self.assertEqual(actual, listed)

    def test_active_markdown_links_and_skill_rule_references_exist(self):
        roots = (ROOT / "README.md", ROOT / "AGENTS.md", ROOT / "CODEBUDDY.md", ROOT / "skills", ROOT / "rules", ROOT / "docs")
        markdown = []
        for entry in roots:
            markdown.extend([entry] if entry.is_file() else entry.rglob("*.md"))
        for path in markdown:
            text = path.read_text(encoding="utf-8-sig")
            for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
                relative = target.split("#", 1)[0]
                if relative and "://" not in relative:
                    self.assertTrue((path.parent / relative).resolve().exists(), f"{path}: {target}")
        for skill in (ROOT / "skills").glob("*/SKILL.md"):
            text = skill.read_text(encoding="utf-8-sig")
            for target in re.findall(r"(?:\.\./)+rules/[\w./-]+\.md", text):
                self.assertTrue((skill.parent / target).resolve().is_file(), f"{skill}: {target}")

    def test_active_docs_do_not_advertise_removed_contracts_or_commands(self):
        paths = [ROOT / "README.md", ROOT / "AGENTS.md", *(ROOT / "skills").glob("*/SKILL.md"), *(ROOT / "rules").rglob("*.md"), *(ROOT / "docs").rglob("*.md")]
        text = "\n".join(path.read_text(encoding="utf-8-sig") for path in paths)
        for marker in (
            "analysis-report-contract.md", "evidence-rules.md", "traceability-rules.md",
            "qa_contracts.py", "qa_artifact_builder.py", "structured-model-contract.md",
            "schema-check", "--mode requirement", "--mode diff", "--mode combined",
        ):
            self.assertNotIn(marker, text)
        self.assertNotRegex(text, r"qa\.py (?:build|archive)[^\n`]*--draft-file")

    def test_compact_rules_preserve_current_quality_boundaries(self):
        evidence = (ROOT / "rules/core/evidence-traceability.md").read_text(encoding="utf-8")
        for marker in ("每条最终 TC", "严格子串匹配", "集合和顺序", "二进制", "evidence/", "哈希"):
            self.assertIn(marker, evidence)
        xmind = (ROOT / "rules/core/xmind-structure.md").read_text(encoding="utf-8")
        for marker in ("TC001", "2～5", "6 个以上", "共享入口", "多个平级预期", "完整树", "一个 XMind"):
            self.assertIn(marker, xmind)
        confirmation = (ROOT / "rules/core/confirmation-gate.md").read_text(encoding="utf-8")
        for marker in ("blocking", "确认前不得生成", "用户原始回答", "不得自行替用户确认"):
            self.assertIn(marker, confirmation)

    def test_sql_validation_rule_is_independent_conditional_and_complete(self):
        sql_rule = (ROOT / "rules/core/sql-validation-rules.md").read_text(encoding="utf-8")
        for marker in (
            "真实 Evidence", "无法从当前 Evidence 唯一确定时", "必须 Blocking",
            "确认前不得生成 SQL 用例", "完整 SQL", "Markdown 和 XMind 必须完整保留 SQL",
            "关键字使用小写", "前置逗号", "默认不使用 `select *`",
            "必须使用有效 `where`", "默认不使用 `limit`", "`t1`、`t2`、`t3`",
            "CTE 使用 `v_` 前缀", "数据库方言", "先聚合再 Join",
            "`<field>`", "`xxx`", "`TODO`", "不得输出伪 SQL",
        ):
            self.assertIn(marker, sql_rule)
        quality = (ROOT / "rules/core/testcase-quality-rules.md").read_text(encoding="utf-8")
        self.assertEqual(1, quality.count("sql-validation-rules.md"))
        self.assertNotIn("CTE 使用 `v_`", quality)
        skill = (ROOT / "skills/qa-testcase-design/SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(1, skill.count("sql-validation-rules.md"))
        for marker in ("命中“SQL验证”维度时，再读取", "非 SQL 任务不加载", "不生成 SQL 用例", "集中 Blocking"):
            self.assertIn(marker, skill)

    def test_execution_scope_rules_preserve_visibility_without_environment_inference(self):
        quality = (ROOT / "rules/core/testcase-quality-rules.md").read_text(encoding="utf-8")
        for marker in (
            "用户明确列出的独立执行范围", "独立可识别、可执行、可诊断",
            "用户明确允许合并", "独立执行范围与 UI 入口分别规划", "不生成机械笛卡尔积",
        ):
            self.assertIn(marker, quality)
        finance = (ROOT / "rules/profiles/finance-trading.md").read_text(encoding="utf-8")
        for marker in (
            "业务差异和验收可见性", "默认使用独立 TC", "不得再次询问是否都要覆盖",
            "用户明确允许合并", "不得只在步骤中写", "不自动充当 UI 入口",
            "不得由本 Profile 补出正式或模拟",
        ):
            self.assertIn(marker, finance)
        skill = (ROOT / "skills/qa-testcase-design/SKILL.md").read_text(encoding="utf-8")
        self.assertLess(skill.index("## Execution Scope Planning"), skill.index("## 入口结构规划"))
        for marker in (
            "正式/模拟、角色、平台、环境、新旧流程", "无需展开步骤即可识别",
            "执行范围不是 UI 入口", "不得复制成范围乘入口的笛卡尔树",
            "Profile 不能补充 Evidence 未出现的范围",
        ):
            self.assertIn(marker, skill)

    def test_dimension_scope_rules_gate_profile_candidates_and_define_boundaries(self):
        quality = (ROOT / "rules/core/testcase-quality-rules.md").read_text(encoding="utf-8")
        for marker in (
            "## Dimension Scope Planning", "`included`", "`excluded`", "`not_applicable`",
            "Profile 只提出候选风险", "具体值验证 UI 展示边界", "明确错误路径",
            "普通列宽收缩不自动构成兼容性测试", "不要求每个需求机械生成回归 TC",
            "不得变成八维用户问卷",
        ):
            self.assertIn(marker, quality)
        profiles = (ROOT / "rules/profiles/README.md").read_text(encoding="utf-8")
        for marker in (
            "Profile 仅扫描候选风险", "Profile 文件本身不是 TC Evidence",
            "用户明确排除的维度不得被任何 Profile 重新加入",
        ):
            self.assertIn(marker, profiles)
        for name in ("web-ui.md","finance-trading.md","api.md","nonfunctional.md"):
            self.assertNotIn("Profile 仅扫描候选风险",(ROOT/"rules/profiles"/name).read_text(encoding="utf-8"))
        skill = (ROOT / "skills/qa-testcase-design/SKILL.md").read_text(encoding="utf-8")
        self.assertLess(skill.index("## Execution Scope Planning"),skill.index("## Dimension Scope Planning"))
        self.assertLess(skill.index("## Dimension Scope Planning"),skill.index("## 入口结构规划"))
        for marker in ("覆盖固定八维的 `dimension_scope`","只有 `included` 维度可以接收","Lint 会验证显式 Requirement Coverage、Dimension Scope"):
            self.assertIn(marker,skill)
        analysis = (ROOT / "skills/qa-requirement-analysis/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("现有业务范围、排除项、风险和测试策略",analysis)
        self.assertIn("不新增固定报告章节",analysis)

    def test_concrete_scenario_rules_require_examples_only_for_explicit_contracts(self):
        quality = (ROOT / "rules/core/testcase-quality-rules.md").read_text(encoding="utf-8")
        for marker in (
            "## Concrete Scenario Planning", "具体数据或状态", "优先原样复用",
            "最小安全示例可由 Agent 设计", "没有 Evidence 时不得自行写死",
            "最小 Scenario Matrix", "多个有序 `expected_results`",
            "禁止新增“测试数据”", "不因出现数字自动改为数据测试",
            "不得通过“是否包含数字”",
        ):
            self.assertIn(marker,quality)
        web = (ROOT / "rules/profiles/web-ui.md").read_text(encoding="utf-8")
        self.assertIn("按 Core Concrete Scenario Planning",web)
        finance = (ROOT / "rules/profiles/finance-trading.md").read_text(encoding="utf-8")
        self.assertIn("不得据此推断精度、单位换算或数据一致性规则",finance)
        skill = (ROOT / "skills/qa-testcase-design/SKILL.md").read_text(encoding="utf-8")
        self.assertLess(skill.index("## 入口结构规划"),skill.index("## Scenario/Data Planning"))
        for marker in (
            "`scenario_requirements`", "稳定 `scenario_id`", "对应 TC 使用 `scenario_refs`",
            "不得新增 XMind 固定节点", "不生成机械笛卡尔积", "缺少 Scenario Contract 时不猜测场景",
        ):
            self.assertIn(marker,skill)
        runtime = (ROOT / "rules/templates/qa-generation-runtime-contract.md").read_text(encoding="utf-8")
        for marker in ("需要强制具体场景时，`scenario_requirements`", "不得创建独立 Requirement Facts、Coverage Map、Scenario 或 Test Data 文件", "Scenario Contract"):
            self.assertIn(marker,runtime)
        analysis = (ROOT / "skills/qa-requirement-analysis/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("关系场景/关键状态",analysis)
        self.assertIn("风险推导场景写成用户确认事实",analysis)

    def test_requirement_coverage_contract_keeps_fact_inventory_atomic_and_internal(self):
        quality = (ROOT / "rules/core/testcase-quality-rules.md").read_text(encoding="utf-8")
        for marker in (
            "## Requirement Coverage Contract", "`execution_scope`", "`entry`", "`field`",
            "`behavior`", "`scenario`", "`exclusion`", "required|superseded",
            "不能压缩成“多个入口”", "requirement_fact_inventory", "不意味着一 Fact 一 TC",
            "不得从最终 TC 反推 Facts",
        ):
            self.assertIn(marker,quality)
        evidence = (ROOT / "rules/core/evidence-traceability.md").read_text(encoding="utf-8")
        for marker in ("Source → Requirement Fact → Planning/TC", "TC → Source → Hash", "不得互相替代"):
            self.assertIn(marker,evidence)
        confirmation = (ROOT / "rules/core/confirmation-gate.md").read_text(encoding="utf-8")
        self.assertIn("更新最终 Requirement Fact Inventory",confirmation)
        self.assertIn("`superseded`",confirmation)
        analysis = (ROOT / "skills/qa-requirement-analysis/SKILL.md").read_text(encoding="utf-8")
        for marker in ("## Requirement Fact Inventory", "逐项建 Fact", "数量不能替代名称", "Profile、Skill 和 Core Rule 不能生成 Fact"):
            self.assertIn(marker,analysis)
        design = (ROOT / "skills/qa-testcase-design/SKILL.md").read_text(encoding="utf-8")
        self.assertLess(design.index("Requirement Analysis 的最终 Inventory"),design.index("## Execution Scope Planning"))
        self.assertLess(design.index("## Scenario/Data Planning"),design.index("## Requirement Fact Coverage Check"))
        for marker in ("requirement_fact_refs", "entry_fact_refs", "不从 Testcase 反推 Facts", "不得只记录 count"):
            self.assertIn(marker,design)
        runtime = (ROOT / "rules/templates/qa-generation-runtime-contract.md").read_text(encoding="utf-8")
        for marker in ("`requirement_facts`", "不自动抽取、补全或从 TC 反推 Facts", "不得创建独立 Requirement Facts"):
            self.assertIn(marker,runtime)

    def test_runtime_contract_maps_authority_validators_invariants_and_issue_inventory(self):
        runtime = (ROOT / "rules/templates/qa-generation-runtime-contract.md").read_text(encoding="utf-8")
        for marker in (
            "## 内部 Contract Map", "Authoritative", "Reference", "Derived",
            "## Validator 与 Issue Taxonomy", "qa_core.validation", "qa_validation",
            "repository validation", "Business Blocking 仅为 `UNRESOLVED_BLOCKING`",
            "NOT_PLANNED 表示", "NOT_COVERED 表示", "## Architecture Invariants",
            "Requirement Facts 不从 TC 反推", "document.testcases` 是 Canonical Order",
            "Lint 与 Build 共用", "一个 XMind和五个 Local 文件",
        ):
            self.assertIn(marker,runtime)
        sources = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (ROOT/"scripts/qa.py",ROOT/"scripts/qa_core/build.py",ROOT/"scripts/qa_core/validation.py")
        )
        actual_codes=set(re.findall(r'["\']code["\']\s*:\s*["\']([A-Z][A-Z0-9_]+)',sources))
        documented_codes=set(re.findall(r"`([A-Z][A-Z0-9_]+)`",runtime))
        self.assertEqual(set(),actual_codes-documented_codes)

    def test_active_version_profile_and_conversation_contracts(self):
        active = [ROOT / "AGENTS.md", *(ROOT / "skills").glob("*/SKILL.md"), *(ROOT / "rules").rglob("*.md"), *(ROOT / "scripts").rglob("*.py")]
        text = "\n".join(path.read_text(encoding="utf-8-sig") for path in active)
        self.assertNotRegex(text, r"\bv6\b|Local v6|formal_outputs")
        self.assertEqual("8.7.1", (ROOT / "RULE_VERSION").read_text(encoding="utf-8").strip())
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("## 对话返回原则", agents)
        for marker in ("完整 CLI JSON", "内部 BuildDocument", "尚未生成 XMind"):
            self.assertIn(marker, agents)
        for name in ("qa-testcase-design", "qa-code-diff-analysis"):
            skill = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            for profile in ("web-ui.md", "finance-trading.md", "api.md", "permission-security.md", "nonfunctional.md"):
                self.assertEqual(1, skill.count(profile))
            self.assertIn("不得机械", skill)
        for skill in (ROOT / "skills").glob("*/SKILL.md"):
            content = skill.read_text(encoding="utf-8")
            self.assertNotRegex(content, r"(?s)## (?:输入与)?对话返回.*(?:SHA-256|stage_counts|\.qa-work)")


if __name__ == "__main__":
    unittest.main()
