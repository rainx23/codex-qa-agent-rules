#!/usr/bin/env python3
"""Single QA CLI: raw-input build, validation, archive and read-only workflows."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from console_utils import configure_utf8_console
from qa_core import CoreBuildError, build_from_raw_input
from qa_core.validation import validate_output_directory
from qa_pipeline import BuildFailure, archive_artifacts
from qa_readonly_workflows import ReadonlyWorkflowError, run_diff_workflow, run_requirement_workflow


class ConfirmationError(ValueError):
    pass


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


def load_confirmation_records(*, record_json: list[str], record_files: list[Path], read_stdin: bool) -> list[dict[str, Any]]:
    values: list[Any] = [json.loads(value) for value in record_json]
    values.extend(json.loads(path.read_text(encoding="utf-8-sig")) for path in record_files)
    if read_stdin: values.append(json.load(sys.stdin))
    records: list[dict[str, Any]] = []
    for value in values:
        candidates = value if isinstance(value, list) else [value]
        if not all(isinstance(item, dict) for item in candidates):
            raise ConfirmationError("确认记录必须是 JSON 对象或对象数组")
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
    parser.add_argument("--draft-file", required=True, type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--artifact-id")
    parser.add_argument("--generated-at")
    if archive:
        parser.add_argument("--index", type=Path, default=Path("testcases/index.md"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="QA 日常统一入口")
    commands = parser.add_subparsers(dest="command", required=True)
    confirm = commands.add_parser("confirm", help="保存用户确认 Evidence")
    confirm.add_argument("--output", required=True, type=Path); confirm.add_argument("--record-file", action="append", default=[], type=Path); confirm.add_argument("--record-stdin", action="store_true"); confirm.add_argument("--record-json", action="append", default=[]); confirm.add_argument("--captured-at")
    _add_requirement_workflow_inputs(commands.add_parser("review", help="校验并发布需求预审"))
    _add_requirement_workflow_inputs(commands.add_parser("analyze", help="校验并发布需求分析"))
    diff = commands.add_parser("diff", help="校验并发布代码 Diff 分析")
    diff.add_argument("--repo", type=Path); diff.add_argument("--diff-file", type=Path); diff.add_argument("--base"); diff.add_argument("--head"); diff.add_argument("--output", required=True, type=Path); diff.add_argument("--draft-file", required=True, type=Path)
    _add_build_inputs(commands.add_parser("build", help="从原始需求生成 Local 五文件"))
    _add_build_inputs(commands.add_parser("archive", help="生成并归档 Formal 产物"), archive=True)
    validate = commands.add_parser("validate", help="验证 Local 五文件")
    validate.add_argument("--input", required=True, type=Path)
    commands.add_parser("regression", help="运行原始输入稳定性基准")
    return parser


def run_real_regression(root: Path) -> tuple[dict[str, Any], bool]:
    raw = root / "tests/fixtures/raw_input_regression"
    drafts = root / "tests/fixtures/build_document"
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="qa-raw-regression-") as temporary:
        base = Path(temporary)
        for directory in sorted(path for path in raw.iterdir() if path.is_dir()):
            expected = json.loads((directory / "expected.json").read_text(encoding="utf-8"))
            status = expected["expected_status"]
            record = {"case_id": directory.name, "expected_status": status, "success": False, "preflight_count": 0, "xmind_count": 0, "blocking_codes": []}
            fixture = drafts / f"{directory.name}.json"
            handoff = root / ".qa-work" / "regression-drafts" / directory.name / "build-draft.json"
            handoff.parent.mkdir(parents=True, exist_ok=True)
            source_fixture = fixture if fixture.is_file() else drafts / "blocking.json"
            shutil.copy2(source_fixture, handoff)
            try:
                result = build_from_raw_input(root, input_dir=directory, draft_file=handoff, output_dir=base / directory.name, artifact_id=directory.name)
                counts = {item["stage"]: item["count"] for item in result["stages"]}
                record.update(preflight_count=counts["preflight"], xmind_count=counts["xmind"], success=status == "passed" and all(value == 1 for value in counts.values()))
            except CoreBuildError as exc:
                record["blocking_codes"] = [item.get("code") for item in exc.issues]
                expected_codes = set(expected.get("expected_blocking_codes", []))
                record["success"] = status == "blocked" and expected_codes.issubset(record["blocking_codes"])
            results.append(record)
    summary = {"success_cases": sum(item["expected_status"] == "passed" for item in results), "correctly_blocked": sum(item["expected_status"] == "blocked" and item["success"] for item in results), "unexpected_failures": sum(not item["success"] for item in results), "temporary_residual_count": int((root / ".qa-work").exists()), "cases": results}
    return summary, summary["success_cases"] >= 12 and summary["correctly_blocked"] >= 4 and summary["unexpected_failures"] == 0 and summary["temporary_residual_count"] == 0


def main(argv: list[str] | None = None) -> int:
    configure_utf8_console()
    args = build_parser().parse_args(argv); root = Path(__file__).resolve().parents[1]
    try:
        if args.command == "confirm":
            print(write_user_confirmation(args.output, load_confirmation_records(record_json=args.record_json, record_files=args.record_file, read_stdin=args.record_stdin), captured_at=args.captured_at)); return 0
        if args.command in {"review", "analyze"}:
            result = run_requirement_workflow(root, command=args.command, input_path=args.input, output_dir=args.output, draft_file=args.draft_file, requirement_file=args.requirement_file, confirmation_file=args.confirmation)
            print(json.dumps({"status": result.status, "output_dir": str(result.output_dir), "files": list(result.files)}, ensure_ascii=False, indent=2)); return 2 if result.blocking else 0
        if args.command == "diff":
            result = run_diff_workflow(root, repo=args.repo, base=args.base, head=args.head, diff_file=args.diff_file, output_dir=args.output, draft_file=args.draft_file)
            print(json.dumps({"status": result.status, "output_dir": str(result.output_dir), "files": list(result.files)}, ensure_ascii=False, indent=2)); return 0
        if args.command == "build":
            result = build_from_raw_input(root, input_dir=args.input, draft_file=args.draft_file, output_dir=args.output, artifact_id=args.artifact_id or args.input.resolve().name, generated_at=args.generated_at)
            print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
        if args.command == "archive":
            result = archive_artifacts(root, input_dir=args.input, draft_file=args.draft_file, output_dir=args.output, artifact_id=args.artifact_id or args.input.resolve().name, index_path=args.index, generated_at=args.generated_at)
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
