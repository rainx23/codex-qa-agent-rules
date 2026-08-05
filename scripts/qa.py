#!/usr/bin/env python3
"""Single QA CLI for read-only analysis and existing artifact workflows."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from qa_pipeline import (
    BuildFailure, _expand_source_files, _stage_local_file, build_artifacts,
)
from qa_artifact_builder import (
    build_models, preflight_models_and_rendering, render_analysis_report,
    render_testcase_outline, render_xmind_markdown,
)
from qa_contracts import (
    PROFILE_FORMAL, PROFILE_LOCAL, load_json, load_json_value, read_rule_version,
    summarize_confirmations, validate_requirement_model,
)
from qa_model_normalizer import NormalizationError
from qa_validation import (
    issues_from_messages,
    partition_issues,
    run_task_validation,
    summarize_issues,
    validate_testcase_model_contract,
)
from qa_readonly_workflows import (
    ReadonlyWorkflowError, run_diff_workflow, run_requirement_workflow,
)
from qa_core import CoreBuildError, build_from_raw_input


LOCAL_OUTPUT_NAMES = frozenset({
    "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
    "evidence-traceability.md", "generation-report.md",
})


class ConfirmationError(ValueError):
    """Raised when confirmation evidence cannot be written safely."""


def _expand_issue_messages(
    issues: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Keep every validator message as its own structured CLI issue."""

    expanded: list[dict[str, str]] = []
    for issue in issues:
        messages = str(issue.get("message", "")).splitlines() or [""]
        for message in messages:
            expanded.append({**issue, "message": message})
    return expanded


def split_chat_confirmations(
    points: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    blocking: list[dict[str, Any]] = []
    suggested: list[dict[str, Any]] = []
    for point in points:
        if not isinstance(point, dict) or point.get("status", "pending") != "pending":
            continue
        (blocking if point.get("severity") == "blocking" else suggested).append(
            copy.deepcopy(point)
        )
    return blocking, suggested


def render_chat_confirmation_questions(points: list[dict[str, Any]]) -> str:
    blocking, suggested = split_chat_confirmations(points)
    lines: list[str] = []
    for heading, values in (
        ("请一次性确认以下阻断问题：", blocking),
        ("建议确认项（不阻塞生成）：", suggested),
    ):
        if not values:
            continue
        if lines:
            lines.append("")
        lines.extend([heading, ""])
        lines.extend(
            f"- {item.get('confirmation_id')}：{item.get('question') or item.get('statement')}"
            for item in values
        )
    return "\n".join(lines).rstrip() + ("\n" if lines else "")


def render_user_confirmation_markdown(
    confirmations: list[dict[str, Any]], *, captured_at: str | None = None,
) -> str:
    if not confirmations:
        raise ConfirmationError("至少需要一条用户确认记录")
    timestamp = captured_at or datetime.now().astimezone().isoformat(timespec="seconds")
    lines = ["# 用户确认记录", "", "- source_type: user_confirmation", f"- captured_at: {timestamp}"]
    seen: set[str] = set()
    required = ("confirmation_id", "question", "user_answer", "normalized_conclusion")
    for index, item in enumerate(confirmations):
        missing = [name for name in required if not str(item.get(name, "")).strip()]
        if missing:
            raise ConfirmationError(f"confirmation[{index}] 缺少字段：{', '.join(missing)}")
        confirmation_id = str(item["confirmation_id"]).strip()
        if confirmation_id in seen:
            raise ConfirmationError(f"confirmation_id 重复：{confirmation_id}")
        seen.add(confirmation_id)
        lines.extend([
            "", f"## {confirmation_id}", "",
            f"- confirmation_id: {confirmation_id}",
            f"- 原问题: {str(item['question']).strip()}",
            f"- 用户原始回答: {str(item['user_answer']).strip()}",
            f"- 规范化结论: {str(item['normalized_conclusion']).strip()}",
            f"- captured_at: {timestamp}", "- source_type: user_confirmation",
        ])
    return "\n".join(lines).rstrip() + "\n"


def write_user_confirmation(
    output: Path, confirmations: list[dict[str, Any]], *, captured_at: str | None = None,
) -> Path:
    if output.exists():
        raise ConfirmationError(f"用户确认文件已存在，禁止覆盖：{output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    rendered = render_user_confirmation_markdown(confirmations, captured_at=captured_at)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", delete=False,
            dir=output.parent, prefix=f".{output.name}.", suffix=".tmp",
        ) as handle:
            temporary = Path(handle.name)
            handle.write(rendered)
            handle.flush()
            os.fsync(handle.fileno())
        if output.exists():
            raise ConfirmationError(f"用户确认文件已存在，禁止覆盖：{output}")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return output


def load_confirmation_records(
    *, record_json: list[str] | None = None,
    record_files: list[Path] | None = None,
    read_stdin: bool = False,
) -> list[dict[str, Any]]:
    """Load structured UTF-8 confirmation records without shell quoting."""

    values: list[Any] = [json.loads(value) for value in (record_json or [])]
    for path in record_files or []:
        values.append(json.loads(path.read_text(encoding="utf-8-sig")))
    if read_stdin:
        values.append(json.load(sys.stdin))
    records: list[dict[str, Any]] = []
    for value in values:
        candidates = value if isinstance(value, list) else [value]
        if not all(isinstance(item, dict) for item in candidates):
            raise ConfirmationError("确认记录必须是 JSON 对象或对象数组")
        records.extend(candidates)
    if not records:
        raise ConfirmationError("请通过 --record-file、标准输入或兼容的 --record-json 提供确认记录")
    return records


def run_preflight(
    root: Path,
    requirement_path: Path,
    risk_path: Path,
    testcase_path: Path,
    *,
    diff_path: Path | None = None,
    coverage_plan_path: Path | None = None,
    source_files: list[Path] | None = None,
    generated_at: str | None = None,
) -> list[dict[str, str]]:
    work_root = root / ".qa-work"
    work_root.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="preflight-", dir=work_root))
    try:
        staged_sources = [
            _stage_local_file(work_dir, source, f"sources/{index:03d}-{source.name}")
            for index, source in enumerate(_expand_source_files(source_files or []), 1)
        ]
        requirement = load_json(requirement_path)
        risk = load_json(risk_path)
        testcase = load_json(testcase_path)
        diff = load_json(diff_path) if diff_path else None
        coverage = load_json_value(coverage_plan_path) if coverage_plan_path else []
        if not isinstance(coverage, list):
            raise ValueError("coverage plan 根节点必须是数组")
        relative_sources = [
            path.resolve().relative_to(root).as_posix() for path in staged_sources
        ]
        models = build_models(
            requirement, risk, testcase, diff_source=diff,
            coverage_assignments=coverage, evidence_root=root,
            source_files=relative_sources,
            source_ids=[f"SOURCE-{index:03d}" for index in range(1, len(relative_sources) + 1)],
            generated_at=generated_at,
        )
        contract_issues = validate_testcase_model_contract(models.testcase)
        if contract_issues:
            return contract_issues
        report = render_analysis_report(models, read_rule_version(root))
        outline = render_testcase_outline(models.testcase)
        markdown = render_xmind_markdown(outline)
        issues, _ = preflight_models_and_rendering(root, models, report, markdown, outline)
        blocking, _ = partition_issues(issues)
        return blocking
    except NormalizationError as exc:
        return exc.issues
    except (KeyError, TypeError, ValueError) as exc:
        return _expand_issue_messages([{
            "artifact": "xmind_markdown",
            "json_pointer": "/testcase/cases",
            "error_code": "XMIND_OUTLINE_BUILD_FAILED",
            "message": str(exc),
        }])
    finally:
        import shutil
        shutil.rmtree(work_dir, ignore_errors=True)
        try:
            work_root.rmdir()
        except OSError:
            pass


def _framework_snapshot(root: Path) -> dict[str, str]:
    paths = [root / "AGENTS.md", root / "RULE_VERSION"]
    for directory in (root / "scripts", root / "rules", root / "skills"):
        paths.extend(path for path in directory.rglob("*") if path.is_file())
    return {
        path.resolve().relative_to(root.resolve()).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths if path.is_file()
    }


def _temporary_python_snapshot(root: Path) -> set[str]:
    allowed = {(root / "scripts").resolve(), (root / "tests").resolve()}
    return {
        path.resolve().relative_to(root.resolve()).as_posix()
        for path in root.rglob("*.py") if path.is_file()
        and not any(parent == path.resolve() or parent in path.resolve().parents for parent in allowed)
    }


def run_real_regression(root: Path) -> tuple[dict[str, Any], bool]:
    """Run the fixed real-demand baseline through the existing Local pipeline."""

    manifest_path = root / "tests" / "fixtures" / "real_regression" / "cases.json"
    manifest = load_json(manifest_path)
    cases = manifest.get("cases", [])
    if not isinstance(cases, list) or len(cases) < 10:
        raise ValueError("real regression baseline must contain at least 10 cases")
    framework_before = _framework_snapshot(root)
    python_before = _temporary_python_snapshot(root)
    work_before = {
        path.resolve().relative_to(root.resolve()).as_posix()
        for path in (root / ".qa-work").rglob("*")
    } if (root / ".qa-work").exists() else set()
    results: list[dict[str, Any]] = []
    validation_root = root / ".qa-validation"
    validation_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="real-regression-", dir=validation_root) as temporary:
        temporary_root = Path(temporary)
        for spec in cases:
            case_id = str(spec.get("case_id", "")).strip()
            record: dict[str, Any] = {
                "case_id": case_id, "coverage_types": spec.get("coverage_types", []),
                "expected_outcome": spec.get("expected_outcome", "generated"),
                "build_count": 0, "official_preflight_count": 0,
                "xmind_count": 0, "warning_count": 0, "testcase_count": 0,
                "priority_counts": {"P0": 0, "P1": 0, "P2": 0},
                "blocking_errors": [], "success": False,
            }
            try:
                requirement_path = root / str(spec["requirement"])
                if spec.get("mode") == "requirement_gate":
                    requirement = load_json(requirement_path)
                    errors = validate_requirement_model(
                        requirement, evidence_root=root, profile=PROFILE_LOCAL,
                    )
                    summary = summarize_confirmations(requirement)
                    record["blocking_errors"] = errors
                    expected_outcome = str(record["expected_outcome"])
                    record["success"] = (
                        expected_outcome == "blocked_confirmation"
                        and bool(spec.get("expected_blocking"))
                        and summary["blocking_pending_count"] > 0
                    ) or (
                        expected_outcome == "blocked_contract" and bool(errors)
                    )
                    results.append(record)
                    continue
                risk_path = root / str(spec["risk"])
                testcase_path = root / str(spec["testcase"])
                diff_path = root / str(spec["diff"]) if spec.get("diff") else None
                source_files = [root / str(value) for value in spec.get("source_files", [])]
                output_dir = temporary_root / case_id / "output"
                record["build_count"] = 1
                result = build_artifacts(
                    root, requirement_path=requirement_path, risk_path=risk_path,
                    testcase_path=testcase_path, diff_path=diff_path,
                    output_dir=output_dir, artifact_id=f"regression-{case_id}",
                    source_id=None, source_type="requirement", source_files=source_files,
                    build_audit_path=temporary_root / case_id / "build-audit.json",
                    diagnostic_path=temporary_root / case_id / "diagnostic.json",
                    generated_at="2026-08-05 12:00:00", profile=PROFILE_LOCAL,
                )
                stages = result.get("stages", [])
                record["official_preflight_count"] = sum(
                    stage.get("stage") == "official_preflight" for stage in stages
                )
                record["xmind_count"] = sum(stage.get("stage") == "xmind" for stage in stages)
                record["warning_count"] = len({
                    (warning.get("error_code"), warning.get("message"))
                    for stage in stages
                    for warning in stage.get("details", {}).get("warnings", [])
                })
                testcase = load_json(testcase_path)
                testcase_items = [item for item in testcase.get("cases", []) if isinstance(item, dict)]
                requirement = load_json(requirement_path)
                risk = load_json(risk_path)
                record["testcase_count"] = len(testcase_items)
                record["priority_counts"] = {
                    priority: sum(item.get("test_priority") == priority for item in testcase_items)
                    for priority in ("P0", "P1", "P2")
                }
                names = {path.name for path in output_dir.iterdir()}
                markdown = (output_dir / "testcase.xmind.md").read_text(encoding="utf-8")
                invariants = [
                    names == LOCAL_OUTPUT_NAMES,
                    record["official_preflight_count"] == 1,
                    record["xmind_count"] == 1,
                    len(list(output_dir.glob("*.xmind"))) == 1,
                    len(requirement.get("facts", [])) >= int(spec.get("minimum_facts", 0)),
                    len(risk.get("risk_items", [])) >= int(spec.get("minimum_risks", 0)),
                    len(testcase_items) >= int(spec.get("minimum_testcases", 0)),
                    all(str(entry) in markdown for entry in spec.get("required_entries", [])),
                ]
                record["success"] = all(invariants) and record["expected_outcome"] == "generated"
                if not record["success"]:
                    record["blocking_errors"] = ["REGRESSION_INVARIANT_FAILED"]
            except BuildFailure as exc:
                record["blocking_errors"] = [
                    str(issue.get("error_code", "BUILD_FAILED")) for issue in exc.issues
                ] or [str(exc)]
                record["success"] = str(record["expected_outcome"]).startswith("blocked_")
            except (KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
                record["blocking_errors"] = [str(exc)]
            results.append(record)
    work_after = {
        path.resolve().relative_to(root.resolve()).as_posix()
        for path in (root / ".qa-work").rglob("*")
    } if (root / ".qa-work").exists() else set()
    framework_change_count = sum(
        framework_before.get(path) != digest
        for path, digest in _framework_snapshot(root).items()
    ) + len(set(framework_before) - set(_framework_snapshot(root)))
    generated = [item for item in results if item["expected_outcome"] == "generated"]
    correct = [item for item in results if item["success"]]
    summary = {
        "requirement_count": len(results),
        "first_success_count": len(correct),
        "first_success_rate": len(correct) / len(results) if results else 0,
        "generated_success_count": sum(item["success"] and item["xmind_count"] == 1 for item in results),
        "correctly_blocked_count": sum(
            item["success"] and str(item["expected_outcome"]).startswith("blocked_")
            for item in results
        ),
        "blocking_failure_count": sum(not item["success"] for item in results),
        "warning_requirement_count": sum(item["warning_count"] > 0 for item in results),
        "average_testcase_count": (
            sum(item["testcase_count"] for item in generated) / len(generated) if generated else 0
        ),
        "official_preflight_total": sum(item["official_preflight_count"] for item in results),
        "xmind_total": sum(item["xmind_count"] for item in results),
        "temporary_residual_count": len(work_after - work_before) + len(_temporary_python_snapshot(root) - python_before),
        "framework_change_count": framework_change_count,
        "cases": results,
    }
    passed = (
        len(results) >= 10 and len(correct) == len(results)
        and all(item["official_preflight_count"] == 1 for item in generated)
        and all(item["xmind_count"] == 1 for item in generated)
        and summary["temporary_residual_count"] == 0
        and framework_change_count == 0
    )
    return summary, passed


def _add_model_inputs(parser: argparse.ArgumentParser, *, required: bool = True) -> None:
    parser.add_argument("--requirement", required=required, type=Path)
    parser.add_argument("--diff", type=Path)
    parser.add_argument("--risk", required=required, type=Path)
    parser.add_argument("--testcase", required=required, type=Path)


def _add_build_inputs(parser: argparse.ArgumentParser) -> None:
    _add_model_inputs(parser, required=False)
    parser.add_argument("--engine", choices=("legacy", "v6"), default="legacy", help=argparse.SUPPRESS)
    parser.add_argument("--input-dir", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--draft-file", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--coverage-plan", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--artifact-id")
    parser.add_argument("--source-id", action="append")
    parser.add_argument("--source-type", default="requirement")
    parser.add_argument("--source-file", action="append", default=[], type=Path)
    parser.add_argument("--source-text", action="append", default=[])
    parser.add_argument("--source-url", action="append", default=[])
    parser.add_argument("--relation", choices=("新增", "补充", "替代", "废弃"), default="新增")
    parser.add_argument("--supersedes")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--generated-at")


def _add_requirement_workflow_inputs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--input", required=True, type=Path, help="需求文件或目录")
    parser.add_argument("--output", required=True, type=Path, help="只读工作流输出目录")
    parser.add_argument("--draft-file", required=True, type=Path, help="Agent 生成的单一 Markdown 草稿")
    parser.add_argument("--requirement-file", type=Path, help="输入为目录时显式指定其中的需求文件")
    parser.add_argument("--confirmation", type=Path, help="可选 user-confirmation.md")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="QA 日常统一入口")
    commands = parser.add_subparsers(dest="command", required=True)
    confirm = commands.add_parser("confirm", help="保存用户确认 Evidence")
    confirm.add_argument("--output", required=True, type=Path)
    confirm.add_argument("--record-file", action="append", default=[], type=Path)
    confirm.add_argument("--record-stdin", action="store_true")
    confirm.add_argument("--record-json", action="append", default=[], help="兼容入口；日常流程请使用 --record-file")
    confirm.add_argument("--captured-at")
    _add_requirement_workflow_inputs(
        commands.add_parser("review", help="校验并发布只读需求预审")
    )
    _add_requirement_workflow_inputs(
        commands.add_parser("analyze", help="校验并发布只读需求分析")
    )
    diff = commands.add_parser("diff", help="校验并发布只读代码 Diff 分析")
    diff.add_argument("--repo", type=Path, help="只读分析的 Git 仓库；与 --diff-file 二选一")
    diff.add_argument("--diff-file", type=Path, help="已有 patch/diff 文件；与 --repo 二选一")
    diff.add_argument("--base", help="Git 基准分支或提交；--repo 时必填")
    diff.add_argument("--head", help="Git 目标分支或提交，默认 HEAD")
    diff.add_argument("--output", required=True, type=Path)
    diff.add_argument("--draft-file", required=True, type=Path, help="Agent 生成的单一 diff-draft.md")
    preflight = commands.add_parser("preflight", help="只执行内存预检")
    _add_model_inputs(preflight)
    preflight.add_argument("--coverage-plan", type=Path)
    preflight.add_argument("--source-file", action="append", default=[], type=Path)
    preflight.add_argument("--generated-at")
    _add_build_inputs(commands.add_parser("build", help="生成 Local 五项产物"))
    _add_build_inputs(commands.add_parser("archive", help="生成 Formal 归档产物"))
    commands.add_parser("regression", help="运行固定真实需求稳定性基准集")
    validate = commands.add_parser("validate", help="校验当前完整产物")
    _add_model_inputs(validate, required=False)
    validate.add_argument("--report", type=Path)
    validate.add_argument("--xmind-markdown", type=Path)
    validate.add_argument("--xmind", type=Path)
    validate.add_argument("--manifest", type=Path)
    validate.add_argument("--index", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    try:
        if args.command == "confirm":
            records = load_confirmation_records(
                record_json=args.record_json,
                record_files=args.record_file,
                read_stdin=args.record_stdin,
            )
            print(write_user_confirmation(args.output, records, captured_at=args.captured_at))
            return 0
        if args.command in {"review", "analyze"}:
            result = run_requirement_workflow(
                root, command=args.command, input_path=args.input,
                output_dir=args.output, draft_file=args.draft_file,
                requirement_file=args.requirement_file,
                confirmation_file=args.confirmation,
            )
            print(json.dumps({
                "status": result.status,
                "output_dir": str(result.output_dir),
                "files": list(result.files),
            }, ensure_ascii=False, indent=2))
            return 2 if result.blocking else 0
        if args.command == "diff":
            result = run_diff_workflow(
                root, repo=args.repo, base=args.base, head=args.head,
                diff_file=args.diff_file, output_dir=args.output,
                draft_file=args.draft_file,
            )
            print(json.dumps({
                "status": result.status,
                "output_dir": str(result.output_dir),
                "files": list(result.files),
            }, ensure_ascii=False, indent=2))
            return 0
        if args.command == "preflight":
            issues = run_preflight(
                root, args.requirement, args.risk, args.testcase,
                diff_path=args.diff, coverage_plan_path=args.coverage_plan,
                source_files=args.source_file, generated_at=args.generated_at,
            )
            if issues:
                print(
                    json.dumps(
                        summarize_issues(_expand_issue_messages(issues)),
                        ensure_ascii=False,
                        indent=2,
                    ),
                    file=sys.stderr,
                )
                return 1
            print("PASS in-memory QA preflight")
            return 0
        if args.command == "regression":
            summary, passed = run_real_regression(root)
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0 if passed else 1
        if args.command in {"build", "archive"}:
            if args.command == "archive" and args.engine != "legacy":
                raise ValueError("archive does not support the temporary v6 engine")
            if args.engine == "v6" and args.command == "build":
                if args.input_dir is None or args.draft_file is None:
                    raise ValueError("build --engine v6 requires --input-dir and --draft-file")
                if any(value is not None for value in (args.requirement, args.risk, args.testcase, args.diff, args.coverage_plan)):
                    raise ValueError("build --engine v6 does not accept legacy semantic model inputs")
                artifact_id = args.artifact_id or args.input_dir.resolve().name
                if args.output_dir is None:
                    output_dir = root / "qa-output" / "local" / artifact_id
                    if output_dir.exists() and any(output_dir.iterdir()):
                        timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
                        output_dir = output_dir.with_name(f"{artifact_id}-{timestamp}")
                else:
                    output_dir = args.output_dir
                result = build_from_raw_input(
                    root, input_dir=args.input_dir, draft_file=args.draft_file,
                    output_dir=output_dir, artifact_id=artifact_id,
                    generated_at=args.generated_at,
                )
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return 0
            if any(value is None for value in (args.requirement, args.risk, args.testcase)):
                raise ValueError("legacy build/archive requires --requirement, --risk and --testcase")
            artifact_id = args.artifact_id or args.requirement.resolve().parent.name
            if args.output_dir is None:
                if args.command == "build":
                    output_dir = root / "qa-output" / "local" / artifact_id
                    if output_dir.exists() and any(output_dir.iterdir()):
                        timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
                        output_dir = output_dir.with_name(f"{artifact_id}-{timestamp}")
                else:
                    output_dir = root / "testcases" / artifact_id
            else:
                output_dir = args.output_dir
            result = build_artifacts(
                root, requirement_path=args.requirement, diff_path=args.diff,
                risk_path=args.risk, testcase_path=args.testcase,
                coverage_plan_path=args.coverage_plan, output_dir=output_dir,
                artifact_id=artifact_id,
                source_id=args.source_id, source_type=args.source_type,
                source_files=args.source_file, relation=args.relation,
                supersedes=args.supersedes, index_path=args.index, audit_path=args.audit,
                generated_at=args.generated_at,
                profile=PROFILE_LOCAL if args.command == "build" else PROFILE_FORMAL,
                source_texts=args.source_text, source_urls=args.source_url,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        validation_profile = (
            PROFILE_FORMAL if args.manifest is not None or args.index is not None
            else PROFILE_LOCAL
        )
        if validation_profile == PROFILE_LOCAL and any(
            value is None for value in (
                args.requirement, args.risk, args.testcase, args.report,
                args.xmind_markdown, args.xmind,
            )
        ):
            raise ValueError(
                "Local validate requires --requirement, --risk, --testcase, "
                "--report, --xmind-markdown and --xmind"
            )
        if validation_profile == PROFILE_FORMAL and (args.manifest is None or args.index is None):
            raise ValueError("Formal validate requires --manifest and --index")
        errors = run_task_validation(
            args.manifest, args.index, profile=validation_profile,
            requirement=args.requirement, diff=args.diff, risk=args.risk,
            testcase=args.testcase, report=args.report,
            xmind_markdown=args.xmind_markdown, xmind=args.xmind,
        )
        if errors:
            print(
                json.dumps(
                    summarize_issues(issues_from_messages("validation", errors)),
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
        if not errors:
            print(f"PASS current QA artifacts: profile={validation_profile}")
        return 1 if errors else 0
    except CoreBuildError as exc:
        print(json.dumps({
            "status": "blocked", "engine": "v6", "issues": exc.issues or [
                {"code": "CORE_BUILD_FAILED", "message": str(exc)}
            ],
        }, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    except BuildFailure as exc:
        if exc.issues:
            print(
                json.dumps(
                    summarize_issues(_expand_issue_messages(exc.issues)),
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
        else:
            print(f"FAIL {exc}", file=sys.stderr)
        return 1
    except (ConfirmationError, ReadonlyWorkflowError, OSError, ValueError, json.JSONDecodeError) as exc:
        issue = {
            "artifact": "cli",
            "error_code": "CLI_REQUEST_FAILED",
            "json_pointer": "/",
            "message": str(exc),
            "tc_id": None,
            "dimension": None,
            "details": {},
        }
        print(json.dumps(summarize_issues([issue]), ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
