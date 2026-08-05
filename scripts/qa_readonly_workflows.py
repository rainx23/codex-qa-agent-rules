"""Read-only QA workflow handoff, validation and atomic publication.

The Agent owns business reasoning and writes one Markdown draft.  This module
only resolves real inputs, validates the small workflow contract, adds
deterministic source evidence, enforces output whitelists and publishes safely.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


IGNORED_REQUIREMENT_NAMES = frozenset({
    "requirement-semantic.json",
    "risk-semantic.json",
    "testcase-semantic.json",
    "testcase-model.json",
    "risk-coverage-matrix.json",
    "outline.json",
})
REVIEW_OUTPUTS = frozenset({"requirement-review.md", "user-confirmation-template.md"})
ANALYZE_OUTPUTS = frozenset({"requirement-analysis-report.md", "user-confirmation-template.md"})
DIFF_OUTPUTS = frozenset({
    "diff-impact-report.md", "diff-test-points.md", "diff-confirmation-points.md",
})
CONFIRMATION_ID_RE = re.compile(r"\bCONF-\d{3,}\b")


class ReadonlyWorkflowError(ValueError):
    """A safe, user-facing input or handoff failure."""


@dataclass(frozen=True)
class RequirementInput:
    source: Path
    confirmation: Path | None
    attachments: tuple[Path, ...]


@dataclass(frozen=True)
class DiffInput:
    source_label: str
    patch: str
    changed_files: tuple[str, ...]


@dataclass(frozen=True)
class WorkflowResult:
    status: str
    output_dir: Path
    files: tuple[str, ...]
    blocking: bool = False


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def resolve_requirement_input(
    input_path: Path,
    *,
    requirement_file: Path | None = None,
    confirmation_file: Path | None = None,
) -> RequirementInput:
    target = input_path.resolve()
    if not target.exists():
        raise ReadonlyWorkflowError(f"输入不存在：{input_path}")
    if target.is_file():
        source = target
        directory = target.parent
    else:
        directory = target
        if requirement_file is not None:
            candidate = requirement_file
            if not candidate.is_absolute():
                candidate = directory / candidate
            source = candidate.resolve()
            if not source.is_file() or not _is_relative_to(source, directory):
                raise ReadonlyWorkflowError("--requirement-file 必须是输入目录内的真实文件")
        elif (directory / "requirement-source.md").is_file():
            source = (directory / "requirement-source.md").resolve()
        else:
            candidates = sorted(
                path.resolve()
                for path in directory.iterdir()
                if path.is_file()
                and path.suffix.casefold() in {".md", ".txt"}
                and path.name.casefold() not in {
                    "user-confirmation.md", "review-draft.md", "analysis-draft.md",
                }
            )
            if len(candidates) != 1:
                raise ReadonlyWorkflowError(
                    "输入目录缺少 requirement-source.md，且无法唯一识别 Markdown/Text 需求文件"
                )
            source = candidates[0]
    if source.suffix.casefold() not in {".md", ".txt"}:
        raise ReadonlyWorkflowError("需求输入只支持 Markdown 或 Text 文件；内部语义 JSON 不作为输入")

    confirmation = confirmation_file
    if confirmation is None and (directory / "user-confirmation.md").is_file():
        confirmation = directory / "user-confirmation.md"
    if confirmation is not None:
        confirmation = confirmation.resolve()
        if not confirmation.is_file():
            raise ReadonlyWorkflowError(f"确认文件不存在：{confirmation}")

    attachments = tuple(
        path.resolve()
        for path in sorted(directory.iterdir())
        if path.is_file()
        and path.resolve() not in {source, confirmation}
        and path.name.casefold() not in IGNORED_REQUIREMENT_NAMES
        and not path.name.casefold().endswith("-draft.md")
    )
    return RequirementInput(source, confirmation, attachments)


def resolve_diff_input(
    *, repo: Path | None, base: str | None, head: str | None, diff_file: Path | None,
) -> DiffInput:
    if (repo is None) == (diff_file is None):
        raise ReadonlyWorkflowError("--repo 和 --diff-file 必须且只能提供一个")
    if diff_file is not None:
        path = diff_file.resolve()
        if not path.is_file():
            raise ReadonlyWorkflowError(f"Diff 文件不存在：{diff_file}")
        patch = path.read_text(encoding="utf-8-sig", errors="replace")
        files = tuple(dict.fromkeys(re.findall(r"^\+\+\+ b/(.+)$", patch, re.MULTILINE)))
        return DiffInput(f"diff-file:{path}", patch, files)

    repository = repo.resolve()  # type: ignore[union-attr]
    if not repository.is_dir() or not (repository / ".git").exists():
        raise ReadonlyWorkflowError(f"不是 Git 仓库：{repository}")
    if not base:
        raise ReadonlyWorkflowError("使用 --repo 时必须提供 --base")
    target = head or "HEAD"
    command = ["git", "diff", "--no-ext-diff", "--binary", base, target, "--"]
    completed = subprocess.run(
        command, cwd=repository, check=False, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if completed.returncode:
        raise ReadonlyWorkflowError(completed.stderr.strip() or "git diff 读取失败")
    names = subprocess.run(
        ["git", "diff", "--name-only", "--no-ext-diff", base, target, "--"],
        cwd=repository, check=False, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if names.returncode:
        raise ReadonlyWorkflowError(names.stderr.strip() or "git diff 文件清单读取失败")
    return DiffInput(
        f"repo:{repository} base:{base} head:{target}",
        completed.stdout,
        tuple(line for line in names.stdout.splitlines() if line.strip()),
    )


def _read_draft(draft_file: Path, work_dir: Path, expected_name: str) -> str:
    source = draft_file.resolve()
    if not source.is_file():
        raise ReadonlyWorkflowError(f"Agent 草稿不存在：{draft_file}")
    target = work_dir / expected_name
    shutil.copy2(source, target)
    text = target.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ReadonlyWorkflowError("Agent 草稿为空")
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip() + "\n"


def _snapshot_requirement_inputs(inputs: RequirementInput, work_dir: Path) -> None:
    sources = work_dir / "sources"
    sources.mkdir()
    values = [inputs.source]
    if inputs.confirmation:
        values.append(inputs.confirmation)
    values.extend(inputs.attachments)
    for index, source in enumerate(values, 1):
        shutil.copy2(source, sources / f"{index:03d}-{source.name}")


def _section(text: str, heading: str) -> str | None:
    match = re.search(
        rf"(?ms)^##\s+{re.escape(heading)}\s*$\n(?P<body>.*?)(?=^##\s+|\Z)", text,
    )
    return match.group("body").strip() if match else None


def _require_sections(text: str, headings: tuple[str, ...]) -> None:
    missing = [heading for heading in headings if _section(text, heading) is None]
    if missing:
        raise ReadonlyWorkflowError(f"草稿缺少章节：{', '.join(missing)}")


def _readiness(text: str) -> str:
    match = re.search(r"(?mi)^-\s*readiness:\s*(ready|blocked)\s*$", text)
    if not match:
        raise ReadonlyWorkflowError("草稿必须包含 '- readiness: ready' 或 '- readiness: blocked'")
    return match.group(1).casefold()


def _blocking_items(text: str) -> list[str]:
    body = _section(text, "Blocking 待确认点")
    if body is None:
        return []
    items = [
        match.group(1).strip()
        for match in re.finditer(r"(?m)^\s*[-*]\s+(.+?)\s*$", body)
        if match.group(1).strip() not in {"无", "无。", "None", "none"}
    ]
    return items


def _append_requirement_evidence(text: str, inputs: RequirementInput) -> str:
    if _section(text, "Evidence 来源") is not None:
        return text
    lines = [text.rstrip(), "", "## Evidence 来源", "", f"- 需求：`{inputs.source}`"]
    if inputs.confirmation:
        lines.append(f"- 用户确认：`{inputs.confirmation}`")
    lines.extend(f"- 附件：`{path}`" for path in inputs.attachments)
    return "\n".join(lines).rstrip() + "\n"


def _confirmation_template(items: list[str]) -> str:
    lines = ["# 用户确认模板", "", "请逐项填写回答；已有明确结论无需重复确认。"]
    for index, item in enumerate(items, 1):
        confirmation_id = next(iter(CONFIRMATION_ID_RE.findall(item)), f"CONF-{index:03d}")
        question = CONFIRMATION_ID_RE.sub("", item).lstrip("：: -").strip()
        lines.extend([
            "", f"## {confirmation_id}", "", f"- 问题：{question}", "- 用户回答：",
        ])
    return "\n".join(lines).rstrip() + "\n"


def _publish_directory(output_dir: Path, files: dict[str, str], allowed: frozenset[str]) -> None:
    if not files or not set(files) <= allowed:
        raise ReadonlyWorkflowError(f"输出白名单错误：{sorted(files)}")
    destination = output_dir.resolve()
    if destination.exists() and any(destination.iterdir()):
        raise ReadonlyWorkflowError(f"输出目录非空，禁止覆盖：{destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}-publish-", dir=destination.parent))
    try:
        for name, content in files.items():
            path = staging / name
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
        if destination.exists():
            destination.rmdir()
        staging.replace(destination)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def run_requirement_workflow(
    root: Path, *, command: str, input_path: Path, output_dir: Path,
    draft_file: Path, requirement_file: Path | None = None,
    confirmation_file: Path | None = None,
) -> WorkflowResult:
    inputs = resolve_requirement_input(
        input_path, requirement_file=requirement_file, confirmation_file=confirmation_file,
    )
    input_root = input_path.resolve() if input_path.is_dir() else input_path.resolve().parent
    if _is_relative_to(output_dir.resolve(), input_root):
        raise ReadonlyWorkflowError("输出目录不得位于需求输入目录内")
    work_root = root / ".qa-work"
    work_root.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix=f"{command}-", dir=work_root))
    try:
        _snapshot_requirement_inputs(inputs, work_dir)
        draft_name = "review-draft.md" if command == "review" else "analysis-draft.md"
        text = _read_draft(draft_file, work_dir, draft_name)
        common = (
            "需求目标", "已确认事实", "业务范围", "Blocking 待确认点", "Evidence 来源",
        )
        review_only = ("冲突与歧义", "非阻塞风险和建议", "Readiness 结论")
        analysis_only = (
            "业务背景", "已确认结论", "不在范围内的内容", "功能影响", "页面影响",
            "数据影响", "接口影响", "权限影响", "指标影响", "风险分析", "回归范围",
            "测试策略建议", "SQL/接口/页面验证建议",
        )
        _require_sections(text, common + (review_only if command == "review" else analysis_only))
        readiness = _readiness(text)
        blocking = _blocking_items(text)
        if readiness == "blocked" and not blocking:
            raise ReadonlyWorkflowError("readiness=blocked 时必须提供真正 blocking 待确认点")
        if readiness == "ready" and blocking:
            raise ReadonlyWorkflowError("readiness=ready 与 Blocking 待确认点冲突")
        if inputs.confirmation:
            confirmation_text = inputs.confirmation.read_text(encoding="utf-8-sig")
            repeated = sorted(set(CONFIRMATION_ID_RE.findall(confirmation_text)) & {
                item for value in blocking for item in CONFIRMATION_ID_RE.findall(value)
            })
            if repeated:
                raise ReadonlyWorkflowError(f"已确认问题不得重复询问：{', '.join(repeated)}")
        text = _append_requirement_evidence(text, inputs)
        if command == "review":
            files = {"requirement-review.md": text}
            if blocking:
                files["user-confirmation-template.md"] = _confirmation_template(blocking)
            _publish_directory(output_dir, files, REVIEW_OUTPUTS)
        elif blocking:
            files = {"user-confirmation-template.md": _confirmation_template(blocking)}
            _publish_directory(output_dir, files, ANALYZE_OUTPUTS)
        else:
            files = {"requirement-analysis-report.md": text}
            _publish_directory(output_dir, files, ANALYZE_OUTPUTS)
        return WorkflowResult(readiness, output_dir.resolve(), tuple(files), bool(blocking))
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        try:
            work_root.rmdir()
        except OSError:
            pass


def run_diff_workflow(
    root: Path, *, repo: Path | None, base: str | None, head: str | None,
    diff_file: Path | None, output_dir: Path, draft_file: Path,
) -> WorkflowResult:
    source = resolve_diff_input(repo=repo, base=base, head=head, diff_file=diff_file)
    if repo is not None and _is_relative_to(output_dir.resolve(), repo.resolve()):
        raise ReadonlyWorkflowError("输出目录不得位于被分析代码仓库内")
    work_root = root / ".qa-work"
    work_root.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="diff-", dir=work_root))
    try:
        (work_dir / "source.diff").write_text(source.patch, encoding="utf-8", newline="\n")
        text = _read_draft(draft_file, work_dir, "diff-draft.md")
        _require_sections(text, ("影响报告", "测试点", "待确认代码逻辑"))
        impact = _section(text, "影响报告") or ""
        points = _section(text, "测试点") or ""
        confirmations = _section(text, "待确认代码逻辑") or "无待确认点"
        evidence = ["", "## Evidence 来源", "", f"- 比较来源：`{source.source_label}`"]
        evidence.extend(f"- 变更文件：`{name}`" for name in source.changed_files)
        files = {
            "diff-impact-report.md": "# Diff 影响报告\n\n" + impact.rstrip() + "\n" + "\n".join(evidence) + "\n",
            "diff-test-points.md": "# Diff 测试点\n\n" + points.rstrip() + "\n",
            "diff-confirmation-points.md": "# Diff 待确认代码逻辑\n\n" + confirmations.rstrip() + "\n",
        }
        _publish_directory(output_dir, files, DIFF_OUTPUTS)
        return WorkflowResult("ready", output_dir.resolve(), tuple(files))
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        try:
            work_root.rmdir()
        except OSError:
            pass
