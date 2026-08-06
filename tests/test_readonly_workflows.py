from __future__ import annotations

import contextlib
import hashlib
import io
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from qa import main
from analysis_contract import ANALYSIS_SECTION_TITLES


REVIEW_READY = """# 需求预审

- readiness: ready

## 需求目标

验证已明确的查询行为。

## 已确认事实

- 当前入口和结果均已明确。

## 业务范围

- 查询页面。

## Blocking 待确认点

- 无

## 冲突与歧义

- 无

## 非阻塞风险和建议

- 建议覆盖空结果。

## Readiness 结论

可以进入正式分析。

"""

REVIEW_BLOCKED = REVIEW_READY.replace(
    "- readiness: ready", "- readiness: blocked"
).replace(
    "## Blocking 待确认点\n\n- 无",
    "## Blocking 待确认点\n\n- CONF-001：请确认正式交易是否在测试范围内",
).replace("可以进入正式分析。", "等待用户确认。")

ANALYSIS_READY = """# 需求分析

- readiness: ready

## 需求目标

验证查询行为。

## 已确认事实

- 查询入口明确。

## 业务范围

- 查询页面。

## Blocking 待确认点

- 无

## 业务背景

现有查询功能调整。

## 已确认结论

- 使用当前入口。

## 不在范围内的内容

- 无数据库改造。

## 功能影响

- 查询行为。

## 页面影响

- 查询页面。

## 数据影响

- 返回集合。

## 接口影响

- 无证据表明接口变化。

## 权限影响

- 沿用当前权限。

## 指标影响

- 无指标变化。

## 风险分析

- 空结果风险。

## 回归范围

- 查询与分页。

## 测试策略建议

- 正常、空值和边界。

## SQL/接口/页面验证建议

- 页面观察即可；不机械要求 SQL。
"""

DIFF_DRAFT = """# Diff 分析草稿

## 影响报告

### 比较基线

- 以 CLI 读取的基准和目标为准。

### 变更文件

- service.py
- mapper.sql

### 变更摘要

- 接口查询增加权限配置条件并调整 SQL。

### 前端影响

- 无前端变更证据。

### 后端影响

- 查询分支变化。

### 接口影响

- 返回集合可能变化。

### SQL/数据库影响

- where 条件变化。

### 权限影响

- role 配置参与过滤。

### 配置影响

- permission.enabled 默认值需要验证。

### 缓存和定时任务影响

- 无相关证据。

### 上下游影响

- 查询调用方需要回归。

### 兼容性风险

- 旧配置缺省场景。

### 回归范围

- 查询接口及页面。

### 不受影响范围及依据

- 未修改写入链。

## 测试点

### 测试模块

- 查询模块。

### 测试目标

- 验证权限过滤。

### 测试点

- 有权、无权和缺省配置。

### 优先级建议

- P0 权限隔离。

### 数据准备建议

- 准备不同角色数据。

### 页面/接口/SQL验证建议

- 对照页面、响应集合和只读 SQL。

### 回归建议

- 查询调用方。

## 待确认代码逻辑

- 配置缺失时的默认权限范围需要确认。
"""


class ReadonlyWorkflowCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.temp = Path(self.temporary.name)
        self.requirements = self.temp / "requirements"
        self.requirements.mkdir()
        (self.requirements / "requirement-source.md").write_text(
            "# 查询调整\n\n查询入口保持不变。\n", encoding="utf-8"
        )
        (self.requirements / "requirement-semantic.json").write_text(
            '{"must": "be ignored"}', encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()
        self.assertFalse((ROOT / ".qa-work").exists())

    def write(self, name: str, text: str) -> Path:
        path = self.temp / name
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def invoke(self, arguments: list[str]) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(arguments)
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_safe_outputs(self, output: Path, expected: set[str]) -> None:
        self.assertEqual(expected, {path.name for path in output.iterdir()})
        self.assertFalse(any(output.rglob("*.xmind")))
        self.assertFalse(any(output.rglob("*.json")))
        self.assertFalse(any(output.rglob("*.py")))

    def test_review_file_and_directory_ready_publish_one_file(self) -> None:
        draft = self.write("review.md", REVIEW_READY)
        for index, source in enumerate(
            (self.requirements / "requirement-source.md", self.requirements), 1
        ):
            output = self.temp / f"review-output-{index}"
            code, _, error = self.invoke([
                "review", "--input", str(source), "--output", str(output),
                "--draft-file", str(draft),
            ])
            self.assertEqual(0, code, error)
            self.assert_safe_outputs(output, {"requirement-review.md"})

    def test_requirement_evidence_is_deterministic_for_review_and_analyze(self) -> None:
        confirmation = self.requirements / "user-confirmation.md"
        confirmation.write_text("# 用户确认\n\n已确认当前范围。\n", encoding="utf-8")
        (self.requirements / "business.json").write_text('{"rule":"真实附件"}', encoding="utf-8")
        (self.requirements / "screen.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        forged = "\n## Evidence 来源\n\n- 需求：`C:/fake/wrong.md`\n"
        drafts = {
            "review": REVIEW_READY.replace("## 冲突与歧义", forged + "\n## 冲突与歧义"),
            "analyze": ANALYSIS_READY.replace("## 业务背景", forged + "\n## 业务背景"),
        }
        for command, draft in drafts.items():
            with self.subTest(command=command):
                output = self.temp / f"evidence-{command}"
                code, _, error = self.invoke([
                    command, "--input", str(self.requirements), "--output", str(output),
                    "--draft-file", str(self.write(f"{command}-evidence.md", draft)),
                ])
                self.assertEqual(0, code, error)
                report = next(output.glob("*.md")).read_text(encoding="utf-8")
                self.assertNotIn("C:/fake", report)
                self.assertNotIn(str(self.requirements), report)
                for name in ("requirement-source.md", "user-confirmation.md", "business.json", "screen.png"):
                    self.assertIn(f"`{name}`", report)
                self.assertEqual(1, report.count("## Evidence 来源"))

    def test_review_blocking_returns_two_and_writes_confirmation_template(self) -> None:
        output = self.temp / "review-blocked"
        code, _, error = self.invoke([
            "review", "--input", str(self.requirements), "--output", str(output),
            "--draft-file", str(self.write("blocked-review.md", REVIEW_BLOCKED)),
        ])
        self.assertEqual(2, code, error)
        self.assert_safe_outputs(
            output, {"requirement-review.md", "user-confirmation-template.md"}
        )
        self.assertIn("CONF-001", (output / "user-confirmation-template.md").read_text(encoding="utf-8"))

    def test_review_rejects_reasking_an_existing_confirmation(self) -> None:
        confirmation = self.requirements / "user-confirmation.md"
        confirmation.write_text("# 用户确认\n\n## CONF-001\n\n已确认。\n", encoding="utf-8")
        output = self.temp / "repeated"
        code, _, error = self.invoke([
            "review", "--input", str(self.requirements), "--output", str(output),
            "--draft-file", str(self.write("repeated.md", REVIEW_BLOCKED)),
        ])
        self.assertEqual(1, code)
        self.assertIn("已确认问题不得重复询问", error)
        self.assertFalse(output.exists())

    def test_review_system_failure_returns_one(self) -> None:
        code, _, error = self.invoke([
            "review", "--input", str(self.temp / "missing"),
            "--output", str(self.temp / "unused"),
            "--draft-file", str(self.write("review-failure.md", REVIEW_READY)),
        ])
        self.assertEqual(1, code)
        self.assertIn("CLI_REQUEST_FAILED", error)

    def test_analyze_ready_only_publishes_report_without_sql_or_xmind_requirement(self) -> None:
        output = self.temp / "analysis"
        code, _, error = self.invoke([
            "analyze", "--input", str(self.requirements), "--output", str(output),
            "--draft-file", str(self.write("analysis.md", ANALYSIS_READY)),
        ])
        self.assertEqual(0, code, error)
        self.assert_safe_outputs(output, {"requirement-analysis-report.md"})
        text = (output / "requirement-analysis-report.md").read_text(encoding="utf-8")
        self.assertIn("不机械要求 SQL", text)
        self.assertEqual(list(ANALYSIS_SECTION_TITLES), re.findall(r"(?m)^## (.+)$", text))

    def test_analyze_missing_required_section_is_blocked(self) -> None:
        draft = re.sub(r"(?ms)^## 页面影响\s*$\n.*?(?=^## |\Z)", "", ANALYSIS_READY)
        code, _, error = self.invoke([
            "analyze", "--input", str(self.requirements), "--output", str(self.temp / "missing-section"),
            "--draft-file", str(self.write("missing-section.md", draft)),
        ])
        self.assertEqual(1, code)
        self.assertIn("页面影响", error)

    def test_analyze_blocked_does_not_publish_formal_report(self) -> None:
        blocked = ANALYSIS_READY.replace("readiness: ready", "readiness: blocked").replace(
            "## Blocking 待确认点\n\n- 无",
            "## Blocking 待确认点\n\n- CONF-002：请确认指标统计范围",
        )
        output = self.temp / "analysis-blocked"
        code, _, error = self.invoke([
            "analyze", "--input", str(self.requirements), "--output", str(output),
            "--draft-file", str(self.write("analysis-blocked.md", blocked)),
        ])
        self.assertEqual(2, code, error)
        self.assert_safe_outputs(output, {"user-confirmation-template.md"})

    def test_diff_file_always_publishes_three_markdown_files(self) -> None:
        patch = self.write(
            "change.diff",
            "diff --git a/mapper.sql b/mapper.sql\n--- a/mapper.sql\n+++ b/mapper.sql\n@@ -1 +1 @@\n-old\n+new\n",
        )
        output = self.temp / "diff-file-output"
        code, _, error = self.invoke([
            "diff", "--diff-file", str(patch), "--output", str(output),
            "--draft-file", str(self.write("diff-draft.md", DIFF_DRAFT)),
        ])
        self.assertEqual(0, code, error)
        self.assert_safe_outputs(output, {
            "diff-impact-report.md", "diff-test-points.md", "diff-confirmation-points.md",
        })
        impact = (output / "diff-impact-report.md").read_text(encoding="utf-8")
        for heading in ("接口影响", "SQL/数据库影响", "权限影响", "配置影响"):
            self.assertIn(heading, impact)

    def test_diff_requires_exactly_one_source(self) -> None:
        draft = self.write("diff-missing-draft.md", DIFF_DRAFT)
        code, _, error = self.invoke([
            "diff", "--output", str(self.temp / "missing-source"),
            "--draft-file", str(draft),
        ])
        self.assertEqual(1, code)
        self.assertIn("必须且只能提供一个", error)

    def test_git_diff_honors_base_head_and_does_not_modify_repository(self) -> None:
        repository = self.temp / "repository"
        repository.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=repository, check=True)
        subprocess.run(["git", "config", "user.email", "qa@example.invalid"], cwd=repository, check=True)
        subprocess.run(["git", "config", "user.name", "QA Fixture"], cwd=repository, check=True)
        source = repository / "service.py"
        source.write_text("VALUE = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "service.py"], cwd=repository, check=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=repository, check=True)
        base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
        source.write_text("VALUE = 2\n", encoding="utf-8")
        subprocess.run(["git", "add", "service.py"], cwd=repository, check=True)
        subprocess.run(["git", "commit", "-qm", "head"], cwd=repository, check=True)
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
        before_head = head
        before_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        before_status = subprocess.check_output(["git", "status", "--porcelain"], cwd=repository, text=True)

        output = self.temp / "repo-diff-output"
        code, _, error = self.invoke([
            "diff", "--repo", str(repository), "--base", base, "--head", head,
            "--output", str(output),
            "--draft-file", str(self.write("repo-diff-draft.md", DIFF_DRAFT)),
        ])
        self.assertEqual(0, code, error)
        self.assertEqual(before_head, subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip())
        self.assertEqual(before_hash, hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertEqual(before_status, subprocess.check_output(["git", "status", "--porcelain"], cwd=repository, text=True))
        self.assertIn("service.py", (output / "diff-impact-report.md").read_text(encoding="utf-8"))

    def test_format_only_diff_does_not_gain_fabricated_business_impact(self) -> None:
        draft = DIFF_DRAFT.replace(
            "- 接口查询增加权限配置条件并调整 SQL。", "- 仅空格与格式调整，无业务语义变化。"
        ).replace("- 查询分支变化。", "- 无后端业务变化证据。")
        output = self.temp / "format-output"
        patch = self.write("format.diff", "diff --git a/a.txt b/a.txt\n--- a/a.txt\n+++ b/a.txt\n")
        code, _, error = self.invoke([
            "diff", "--diff-file", str(patch), "--output", str(output),
            "--draft-file", str(self.write("format-draft.md", draft)),
        ])
        self.assertEqual(0, code, error)
        text = (output / "diff-impact-report.md").read_text(encoding="utf-8")
        self.assertIn("无业务语义变化", text)
        self.assertNotIn("自动生成业务影响", text)

    def test_old_diff_skill_and_active_references_are_removed(self) -> None:
        old_name = "qa-diff-" + "impact-analysis"
        self.assertFalse((ROOT / "skills" / old_name).exists())
        self.assertFalse((ROOT / ".codebuddy/skills" / old_name).exists())
        self.assertTrue((ROOT / "skills/qa-code-diff-analysis/SKILL.md").is_file())
        marker = old_name
        found = []
        for base in (ROOT / "skills", ROOT / ".codebuddy", ROOT / "tests", ROOT / "rules"):
            for path in base.rglob("*"):
                if path.is_file() and path.suffix in {".md", ".py", ".yaml", ".yml"}:
                    if marker in path.read_text(encoding="utf-8-sig", errors="replace"):
                        found.append(path)
        self.assertEqual([], found)


if __name__ == "__main__":
    unittest.main()
