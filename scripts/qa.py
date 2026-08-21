#!/usr/bin/env python3
"""Single QA CLI: raw-input build, validation, archive and read-only workflows."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from console_utils import configure_utf8_console
from qa_core import CoreBuildError, build_from_raw_input, lint_draft
from qa_core.validation import validate_output_directory
from qa_pipeline import BuildFailure, archive_artifacts
from qa_readonly_workflows import ReadonlyWorkflowError, run_diff_workflow, run_requirement_workflow
from qa_validation import DIMENSIONS, SHARED_ENTRY_SCOPE_TITLE, descendant_paths, validate_markdown_file, validate_xmind_pair


class ConfirmationError(ValueError):
    pass


_OBVIOUS_CORRUPTION = re.compile(r"\ufffd|(?<!\?)\?{3,}(?!\?)")


def _reject_obviously_corrupted_confirmation(value: Any) -> None:
    """Reject strong encoding-loss signals without rejecting ordinary question marks."""

    strings: list[str] = []
    if isinstance(value, dict):
        strings.extend(str(item) for item in value.values())
    if any(_OBVIOUS_CORRUPTION.search(item) for item in strings):
        raise ConfirmationError(
            "确认内容疑似发生编码损坏（连续替换问号或 Unicode 替换字符）；"
            "请使用 UTF-8/UTF-8-SIG JSON 文件和 --record-file 重新保存"
        )


def render_user_confirmation_markdown(confirmations: list[dict[str, Any]], *, captured_at: str | None = None) -> str:
    if not confirmations:
        raise ConfirmationError("至少需要一条用户确认记录")
    timestamp = captured_at or datetime.now().astimezone().isoformat(timespec="seconds")
    lines = ["# 用户确认记录", "", "- source_type: user_confirmation", f"- captured_at: {timestamp}"]
    seen: set[str] = set()
    for index, item in enumerate(confirmations):
        required = ("confirmation_id", "question", "user_answer", "normalized_conclusion")
        missing = [name for name in required if not str(item.get(name, "")).strip()]
        if missing:
            raise ConfirmationError(f"confirmation[{index}] 缺少字段：{', '.join(missing)}")
        identifier = str(item["confirmation_id"]).strip()
        if identifier in seen:
            raise ConfirmationError(f"confirmation_id 重复：{identifier}")
        seen.add(identifier)
        lines.extend(["", f"## {identifier}", "", f"- confirmation_id: {identifier}", f"- 原问题: {item['question']}", f"- 用户原始回答: {item['user_answer']}", f"- 规范化结论: {item['normalized_conclusion']}", f"- captured_at: {timestamp}", "- source_type: user_confirmation"])
    return "\n".join(lines).rstrip() + "\n"


def write_user_confirmation(output: Path, confirmations: list[dict[str, Any]], *, captured_at: str | None = None) -> Path:
    if output.exists():
        raise ConfirmationError(f"用户确认文件已存在，禁止覆盖：{output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    text = render_user_confirmation_markdown(confirmations, captured_at=captured_at)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", delete=False, dir=output.parent, prefix=f".{output.name}.", suffix=".tmp") as handle:
        temporary = Path(handle.name); handle.write(text); handle.flush(); os.fsync(handle.fileno())
    try:
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return output


def load_confirmation_records(*, record_json: list[str], record_files: list[Path]) -> list[dict[str, Any]]:
    values: list[Any] = [json.loads(value) for value in record_json]
    values.extend(json.loads(path.read_text(encoding="utf-8-sig")) for path in record_files)
    records: list[dict[str, Any]] = []
    for value in values:
        candidates = value if isinstance(value, list) else [value]
        if not all(isinstance(item, dict) for item in candidates):
            raise ConfirmationError("确认记录必须是 JSON 对象或对象数组")
        for item in candidates:
            _reject_obviously_corrupted_confirmation(item)
        records.extend(candidates)
    if not records:
        raise ConfirmationError("请提供确认记录")
    return records


def _add_requirement_workflow_inputs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--draft-file", required=True, type=Path)
    parser.add_argument("--requirement-file", type=Path)
    parser.add_argument("--confirmation", type=Path)


def _add_build_inputs(parser: argparse.ArgumentParser, *, archive: bool = False) -> None:
    parser.add_argument("--input", required=True, type=Path, help="包含 requirement-source.md 的目录")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--artifact-id")
    parser.add_argument("--generated-at")
    if archive:
        parser.add_argument("--index", type=Path, default=Path("testcases/index.md"))


def _add_lint_inputs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--input", required=True, type=Path, help="包含 requirement-source.md 的目录")
    parser.add_argument("--artifact-id")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="QA 日常统一入口")
    commands = parser.add_subparsers(dest="command", required=True)
    confirm = commands.add_parser("confirm", help="保存用户确认 Evidence")
    confirm.add_argument("--output", required=True, type=Path); confirm.add_argument("--record-file", action="append", default=[], type=Path); confirm.add_argument("--record-json", action="append", default=[]); confirm.add_argument("--captured-at")
    _add_requirement_workflow_inputs(commands.add_parser("review", help="校验并发布需求预审"))
    _add_requirement_workflow_inputs(commands.add_parser("analyze", help="校验并发布需求分析"))
    diff = commands.add_parser("diff", help="校验并发布代码 Diff 分析")
    diff.add_argument("--repo", type=Path); diff.add_argument("--diff-file", type=Path); diff.add_argument("--base"); diff.add_argument("--head"); diff.add_argument("--output", required=True, type=Path); diff.add_argument("--draft-file", required=True, type=Path)
    _add_lint_inputs(commands.add_parser("lint", help="只读检查正式 Build 前的内部草稿"))
    _add_build_inputs(commands.add_parser("build", help="从原始需求生成 Local 五文件"))
    _add_build_inputs(commands.add_parser("archive", help="生成并归档 Formal 产物"), archive=True)
    validate = commands.add_parser("validate", help="验证 Local 五文件")
    validate.add_argument("--input", required=True, type=Path)
    commands.add_parser("regression", help="运行原始输入稳定性基准")
    return parser


def _build_draft_candidates(root: Path, artifact_id: str | None = None) -> list[Path]:
    work_root = root.resolve() / ".qa-work"
    return sorted({
        path.resolve() for path in work_root.rglob("build-draft.json")
        if path.is_file() and (artifact_id is None or path.parent.name == artifact_id)
    }) if work_root.is_dir() else []


def resolve_build_draft(root: Path, artifact_id: str) -> Path:
    """Strictly locate the one internal BuildDocument for an explicit identity."""

    work_root = root.resolve() / ".qa-work"
    expected = work_root / artifact_id / "build-draft.json"
    candidates = _build_draft_candidates(root, artifact_id)
    if not candidates:
        raise ValueError(
            f"BuildDocument not found for artifact: {artifact_id}. "
            f"Run the analysis/confirmation stage before build. Expected internal path: {expected}"
        )
    if len(candidates) != 1:
        raise ValueError(
            f"Multiple BuildDocument candidates found for artifact: {artifact_id}. "
            "Refusing to select one automatically."
        )
    return candidates[0]


def resolve_artifact_context(
    root: Path, input_dir: Path, requested_artifact_id: str | None,
) -> tuple[str, Path]:
    """Resolve Artifact Identity once for Lint, Build or Archive."""

    if requested_artifact_id is not None:
        return requested_artifact_id, resolve_build_draft(root, requested_artifact_id)

    default_id = input_dir.resolve().name
    default_candidates = _build_draft_candidates(root, default_id)
    if len(default_candidates) == 1:
        return default_id, default_candidates[0]
    if len(default_candidates) > 1:
        raise ValueError(
            f"Multiple BuildDocument candidates found for artifact: {default_id}. "
            "Pass --artifact-id explicitly."
        )

    candidates = _build_draft_candidates(root)
    if not candidates:
        return default_id, resolve_build_draft(root, default_id)
    if len(candidates) > 1:
        available = ", ".join(sorted({path.parent.name for path in candidates}))
        raise ValueError(
            "Multiple BuildDocument candidates found while --artifact-id was omitted. "
            f"Available artifact IDs: {available}. Pass --artifact-id explicitly."
        )
    draft_file = candidates[0]
    return draft_file.parent.name, draft_file


def validate_regression_expectations(
    result: dict[str, Any], output_dir: Path, expected: dict[str, Any],
) -> dict[str, Any]:
    """Check declared regression expectations against the published artifact tree."""

    errors: list[str] = []
    files = [path for path in output_dir.iterdir() if path.is_file()] if output_dir.is_dir() else []
    xmind_files = [path for path in files if path.suffix.lower() == ".xmind"]
    facts: dict[str, Any] = {
        "semantic_errors": errors, "actual_testcase_count": 0,
        "actual_dimensions": [], "matched_entries": [],
        "actual_file_count": len(files), "actual_xmind_count": len(xmind_files),
    }
    markdown = output_dir / "testcase.xmind.md"
    structural_entries: set[str] = set()
    coverage_titles: list[str] = []
    if markdown.is_file():
        try:
            outline = validate_markdown_file(markdown)
            if len(xmind_files) == 1:
                validate_xmind_pair(xmind_files[0], markdown)
            facts["actual_testcase_count"] = len(outline.tc_nodes)
            facts["actual_dimensions"] = [
                node.title for node in outline.root.children if node.title in DIMENSIONS
            ]
            shared = next(
                (node for node in outline.root.children if node.title == SHARED_ENTRY_SCOPE_TITLE), None
            )
            if shared:
                structural_entries.update(
                    entry.title
                    for section in shared.children
                    for group in section.children
                    for entry in group.children
                )
                coverage_titles.extend(node.title for node in _walk_regression_nodes(shared))
            for testcase in outline.tc_nodes:
                coverage_titles.extend(node.title for node in _walk_regression_nodes(testcase))
                paths = descendant_paths(testcase)
                if testcase.level == 3 and paths and all(len(path) == 5 for path in paths):
                    structural_entries.update(node.title for node in testcase.children[0].children)
                elif testcase.level == 2 and paths and all(len(path) == 6 for path in paths):
                    structural_entries.update(node.title for node in testcase.children[0].children[0].children)
        except (OSError, ValueError) as exc:
            errors.append(f"final testcase tree invalid: {exc}")
    elif any(expected.get(name) for name in (
        "expected_testcase_count", "minimum_testcase_count", "required_dimensions",
        "required_entries", "required_topics", "covers_simulation", "covers_formal",
    )):
        errors.append("testcase.xmind.md not found")

    actual_count = facts["actual_testcase_count"]
    if "expected_testcase_count" in expected and actual_count != expected["expected_testcase_count"]:
        errors.append(f"expected testcase count {expected['expected_testcase_count']}, actual {actual_count}")
    if "minimum_testcase_count" in expected and actual_count < expected["minimum_testcase_count"]:
        errors.append(f"minimum testcase count {expected['minimum_testcase_count']}, actual {actual_count}")
    missing_dimensions = sorted(set(expected.get("required_dimensions", [])) - set(facts["actual_dimensions"]))
    if missing_dimensions:
        errors.append(f"missing required dimensions: {', '.join(missing_dimensions)}")
    required_entries = expected.get("required_entries", [])
    facts["matched_entries"] = [entry for entry in required_entries if entry in structural_entries]
    missing_entries = [entry for entry in required_entries if entry not in structural_entries]
    if missing_entries:
        errors.append(f"missing required entries: {', '.join(missing_entries)}")
        errors.append(f"expected {len(required_entries)} entries, matched {len(facts['matched_entries'])}")
    tree_text = "\n".join(coverage_titles)
    for key, token, label in (
        ("covers_simulation", "模拟", "simulation"), ("covers_formal", "正式", "formal")
    ):
        if expected.get(key) is True and token not in tree_text:
            errors.append(f"{label} coverage not found")
    missing_topics = [topic for topic in expected.get("required_topics", []) if topic not in coverage_titles]
    if missing_topics:
        errors.append(f"missing required topics: {', '.join(missing_topics)}")
    if "expected_file_count" in expected and len(files) != expected["expected_file_count"]:
        errors.append(f"expected file count {expected['expected_file_count']}, actual {len(files)}")
    if "expected_xmind_count" in expected and len(xmind_files) != expected["expected_xmind_count"]:
        errors.append(f"expected XMind count {expected['expected_xmind_count']}, actual {len(xmind_files)}")
    missing_warnings = sorted(set(expected.get("expected_warning_codes", [])) - set(result.get("warning_codes", [])))
    if missing_warnings:
        errors.append(f"missing expected warning codes: {', '.join(missing_warnings)}")
    return facts


def _walk_regression_nodes(node: Any) -> list[Any]:
    return [node, *(item for child in node.children for item in _walk_regression_nodes(child))]


def run_real_regression(root: Path) -> tuple[dict[str, Any], bool]:
    raw = root / "tests/fixtures/raw_input_regression"
    drafts = root / "tests/fixtures/build_document"
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="qa-raw-regression-") as temporary:
        base = Path(temporary)
        for directory in sorted(path for path in raw.iterdir() if path.is_dir()):
            expected = json.loads((directory / "expected.json").read_text(encoding="utf-8"))
            status = expected["expected_status"]
            record = {"case_id": directory.name, "expected_status": status, "success": False, "preflight_count": 0, "xmind_count": 0, "blocking_codes": [], "semantic_errors": [], "actual_testcase_count": 0, "actual_dimensions": [], "matched_entries": []}
            fixture = drafts / f"{directory.name}.json"
            output_dir = base / directory.name
            handoff = root / ".qa-work" / "regression-drafts" / directory.name / "build-draft.json"
            handoff.parent.mkdir(parents=True, exist_ok=True)
            source_fixture = fixture if fixture.is_file() else drafts / "blocking.json"
            shutil.copy2(source_fixture, handoff)
            try:
                result = build_from_raw_input(root, input_dir=directory, draft_file=handoff, output_dir=output_dir, artifact_id=directory.name)
                counts = {item["stage"]: item["count"] for item in result["stages"]}
                semantic = validate_regression_expectations(result, output_dir, expected)
                record.update(semantic, preflight_count=counts["preflight"], xmind_count=counts["xmind"], success=status == "passed" and all(value == 1 for value in counts.values()) and not semantic["semantic_errors"])
            except CoreBuildError as exc:
                record["blocking_codes"] = [item.get("code") for item in exc.issues]
                semantic = validate_regression_expectations({}, output_dir, expected)
                record.update(semantic)
                expected_codes = set(expected.get("expected_blocking_codes", []))
                if expected.get("expected_code"):
                    expected_codes.add(expected["expected_code"])
                record["success"] = status == "blocked" and expected_codes.issubset(record["blocking_codes"]) and not semantic["semantic_errors"]
            results.append(record)
    summary = {"success_cases": sum(item["expected_status"] == "passed" for item in results), "correctly_blocked": sum(item["expected_status"] == "blocked" and item["success"] for item in results), "unexpected_failures": sum(not item["success"] for item in results), "temporary_residual_count": int((root / ".qa-work").exists()), "cases": results}
    return summary, summary["success_cases"] >= 12 and summary["correctly_blocked"] >= 4 and summary["unexpected_failures"] == 0 and summary["temporary_residual_count"] == 0


def main(argv: list[str] | None = None) -> int:
    configure_utf8_console()
    args = build_parser().parse_args(argv); root = Path(__file__).resolve().parents[1]
    try:
        if args.command == "confirm":
            print(write_user_confirmation(args.output, load_confirmation_records(record_json=args.record_json, record_files=args.record_file), captured_at=args.captured_at)); return 0
        if args.command in {"review", "analyze"}:
            result = run_requirement_workflow(root, command=args.command, input_path=args.input, output_dir=args.output, draft_file=args.draft_file, requirement_file=args.requirement_file, confirmation_file=args.confirmation)
            print(json.dumps({"status": result.status, "output_dir": str(result.output_dir), "files": list(result.files)}, ensure_ascii=False, indent=2)); return 2 if result.blocking else 0
        if args.command == "diff":
            result = run_diff_workflow(root, repo=args.repo, base=args.base, head=args.head, diff_file=args.diff_file, output_dir=args.output, draft_file=args.draft_file)
            print(json.dumps({"status": result.status, "output_dir": str(result.output_dir), "files": list(result.files)}, ensure_ascii=False, indent=2)); return 0
        if args.command == "lint":
            try:
                artifact_id, draft_file = resolve_artifact_context(
                    root, args.input, args.artifact_id
                )
                result = lint_draft(
                    root,
                    input_dir=args.input,
                    draft_file=draft_file,
                    artifact_id=artifact_id,
                )
            except CoreBuildError as exc:
                issues = getattr(exc, "issues", []) or [{"code": "LINT_REQUEST_FAILED", "message": str(exc)}]
                result = {
                    "status": "failed",
                    "issues": [{**issue, "category": "technical"} for issue in issues],
                    "warnings": [],
                }
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                result = {
                    "status": "failed",
                    "issues": [{"code": "LINT_REQUEST_FAILED", "category": "technical", "message": str(exc)}],
                    "warnings": [],
                }
            print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stdout if result["status"] == "passed" else sys.stderr)
            return 0 if result["status"] == "passed" else 2 if result["status"] == "blocked" else 1
        if args.command == "build":
            artifact_id, draft_file = resolve_artifact_context(root, args.input, args.artifact_id)
            result = build_from_raw_input(root, input_dir=args.input, draft_file=draft_file, output_dir=args.output, artifact_id=artifact_id, generated_at=args.generated_at)
            print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
        if args.command == "archive":
            artifact_id, draft_file = resolve_artifact_context(root, args.input, args.artifact_id)
            result = archive_artifacts(root, input_dir=args.input, draft_file=draft_file, output_dir=args.output, artifact_id=artifact_id, index_path=args.index, generated_at=args.generated_at)
            print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
        if args.command == "validate":
            print(json.dumps(validate_output_directory(args.input, repository_root=root), ensure_ascii=False, indent=2)); return 0
        summary, passed = run_real_regression(root); print(json.dumps(summary, ensure_ascii=False, indent=2)); return 0 if passed else 1
    except (CoreBuildError, BuildFailure) as exc:
        print(json.dumps({"status": "blocked", "issues": getattr(exc, "issues", []) or [{"code": "BUILD_FAILED", "message": str(exc)}]}, ensure_ascii=False, indent=2), file=sys.stderr); return 1
    except (ConfirmationError, ReadonlyWorkflowError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "issues": [{"code": "CLI_REQUEST_FAILED", "message": str(exc)}]}, ensure_ascii=False, indent=2), file=sys.stderr); return 1


if __name__ == "__main__":
    raise SystemExit(main())
