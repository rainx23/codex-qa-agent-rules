#!/usr/bin/env python3
"""Single-pass Local build and Formal archive transaction pipeline."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from build_testcase_index import update as update_index
from md_to_xmind import convert_outline
from qa_artifact_builder import (
    atomic_write_json,
    atomic_write_text,
    build_manifest_data,
    build_models,
    preflight_models_and_rendering,
    render_analysis_report,
    render_evidence_traceability,
    render_testcase_outline,
    render_xmind_markdown,
)
from qa_contracts import (
    PROFILE_FORMAL, PROFILE_LOCAL, PROFILES,
    load_json, load_json_value, read_rule_version,
)
from qa_model_normalizer import NormalizationError
from qa_validation import (
    ValidationError,
    deduplicate_issues,
    issues_from_messages,
    make_issue,
    model_issues_from_messages,
    run_task_validation,
    summarize_issues, partition_issues,
    validate_testcase_model_contract,
)
from render_delivery_summary import render_delivery_summary
from validate_delivery_summary import validate_summary
from validate_manifest import validate_manifest_file


class BuildFailure(ValueError):
    def __init__(
        self,
        message: str,
        issues: list[dict[str, str]] | None = None,
        *,
        audit_path: Path | None = None,
        diagnostic_path: Path | None = None,
    ):
        super().__init__(message)
        self.issues = issues or []
        self.audit_path = audit_path
        self.diagnostic_path = diagnostic_path


def _relative(root: Path, path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(resolved)


def _record(stage: str, started: float, status: str, **extra: Any) -> dict[str, Any]:
    issue_count = int(extra.pop("error_count", extra.pop("issue_count", 0)))
    created_files = list(extra.pop("created_files", []))
    supplied_details = extra.pop("details", {})
    details = dict(supplied_details) if isinstance(supplied_details, dict) else {"value": supplied_details}
    details.update(extra)
    return {
        "stage": stage,
        "status": status,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "duration_ms": round((time.perf_counter() - started) * 1000),
        "issue_count": issue_count,
        "created_files": created_files,
        "details": details,
    }


def _json_hash(value: Any) -> str:
    payload = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _source_model_metadata(
    root: Path,
    *,
    artifact_id: str,
    requirement_path: Path,
    requirement_source: dict[str, Any],
    risk_path: Path,
    risk_source: dict[str, Any],
    testcase_path: Path,
    testcase_source: dict[str, Any],
    diff_path: Path | None,
    diff_source: dict[str, Any] | None,
) -> dict[str, Any]:
    paths = {
        "requirement": _relative(root, requirement_path),
        "risk": _relative(root, risk_path),
        "testcase": _relative(root, testcase_path),
    }
    if diff_path is not None:
        paths["diff"] = _relative(root, diff_path)
    return {
        "artifact_id": artifact_id,
        "requirement_model_hash": _json_hash(requirement_source),
        "risk_model_hash": _json_hash(risk_source),
        "testcase_model_hash": _json_hash(testcase_source),
        "diff_model_hash": _json_hash(diff_source) if diff_source is not None else None,
        "source_model_paths": paths,
    }


def _stage_evidence_snapshots(
    root: Path,
    output_dir: Path,
    source_files: list[Path],
    work_dir: Path,
) -> tuple[list[str], list[tuple[Path, str]]]:
    """Create UTF-8 snapshots in a temporary mirror of their final bundle paths."""

    stage_root = work_dir / "evidence-stage"
    output_relative = _relative(root, output_dir)
    seen_names: set[str] = set()
    staged: list[tuple[Path, str]] = []
    snapshot_relatives: list[str] = []
    for source in source_files:
        resolved = source.resolve()
        if resolved != root and root not in resolved.parents:
            raise BuildFailure(f"Evidence 来源必须位于仓库内：{source}")
        if not resolved.is_file():
            raise BuildFailure(f"Evidence 来源不存在：{source}")
        name = resolved.name
        if name in seen_names:
            raise BuildFailure(f"Evidence 快照文件名冲突：{name}")
        seen_names.add(name)
        try:
            text = resolved.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise BuildFailure(f"Evidence 来源不是 UTF-8：{source}") from exc
        relative = f"{output_relative}/evidence/{name}"
        staged_path = stage_root / Path(relative)
        atomic_write_text(staged_path, text)
        snapshot_relatives.append(relative)
        staged.append((staged_path, relative))
    return snapshot_relatives, staged


def _rewrite_evidence_to_snapshots(
    models: Any,
    mapping: dict[str, str],
) -> Any:
    """Rewrite all in-memory Evidence paths after preflight, before first write."""

    changes: list[dict[str, Any]] = []

    def value_hash(value: Any) -> str:
        payload = json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return "sha256:" + hashlib.sha256(payload).hexdigest()

    def visit(value: Any, pointer: str) -> None:
        if isinstance(value, dict):
            if pointer.startswith("/requirement/source_registry/"):
                current = value.get("source_path")
                if isinstance(current, str) and current in mapping:
                    value["snapshot_path"] = mapping[current]
            for field in ("source_path", "snapshot_path"):
                current = value.get(field)
                if isinstance(current, str) and current in mapping:
                    if (
                        pointer.startswith("/requirement/source_registry/")
                        and field == "source_path"
                    ):
                        continue
                    replacement = mapping[current]
                    value[field] = replacement
                    changes.append({
                        "action_type": "deterministic_normalization",
                        "stage": "snapshot_evidence",
                        "artifact": pointer.strip("/").split("/", 1)[0] or "models",
                        "json_pointer": f"{pointer}/{field}",
                        "reason": "rewrote Evidence reference to self-contained bundle snapshot",
                        "action": f"{current} -> {replacement}",
                        "before_hash": value_hash(current),
                        "after_hash": value_hash(replacement),
                    })
            for key, child in value.items():
                visit(child, f"{pointer}/{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, f"{pointer}/{index}")

    requirement = copy.deepcopy(models.requirement)
    diff = copy.deepcopy(models.diff)
    risk = copy.deepcopy(models.risk)
    testcase = copy.deepcopy(models.testcase)
    for name, model in (
        ("requirement", requirement),
        ("diff", diff),
        ("risk", risk),
        ("testcase", testcase),
    ):
        if model is not None:
            visit(model, f"/{name}")
    for fact in requirement.get("facts", []):
        reference = fact.get("source_reference")
        if not isinstance(reference, str):
            continue
        for original, snapshot in mapping.items():
            if reference.startswith(original + ":"):
                before = reference
                fact["source_reference"] = snapshot + reference[len(original):]
                changes.append({
                    "action_type": "deterministic_normalization",
                    "stage": "snapshot_evidence",
                    "artifact": "requirement",
                    "json_pointer": f"/requirement/facts/{fact.get('fact_id')}/source_reference",
                    "reason": "rewrote Fact source_reference to bundle snapshot",
                    "action": f"{before} -> {fact['source_reference']}",
                    "before_hash": value_hash(before),
                    "after_hash": value_hash(fact["source_reference"]),
                })
                break
    return type(models)(
        requirement,
        diff,
        risk,
        testcase,
        tuple([*models.normalization_log, *changes]),
    )


def _write_pipeline_audit(
    path: Path,
    root: Path,
    manifest: Path,
    stages: list[dict[str, Any]],
    status: str,
    invocation: dict[str, Any],
) -> None:
    resolved = path.resolve()
    if resolved != root.resolve() and root.resolve() not in resolved.parents:
        raise BuildFailure(f"pipeline audit 必须位于仓库内：{path}")
    payload = {
        "schema_version": "1.0.0",
        "generated_by": "scripts/qa_pipeline.py",
        "run_count": 1,
        "runs": [{
            "run_id": "qa-build-0001",
            "recorded_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "manifest": _relative(root, manifest),
            "status": status,
            **invocation,
            "stages": stages,
        }],
    }
    atomic_write_json(resolved, payload)


def _write_blocked_build_audit(
    *,
    root: Path,
    output_dir: Path,
    issues: list[dict[str, str]],
    stages: list[dict[str, Any]],
    normalization_log: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    build_audit_path: Path | None,
    diagnostic_path: Path | None,
    invocation: dict[str, Any],
) -> tuple[Path | None, Path | None]:
    failed_stage = next(
        (
            str(item.get("stage"))
            for item in stages
            if item.get("status") == "failed"
        ),
        "unknown",
    )
    invocation["event_counts"] = _summarize_stage_events(
        stages, profile=str(invocation.get("profile", PROFILE_LOCAL))
    )
    if build_audit_path is None and diagnostic_path is None:
        return None, None
    audit = build_audit_path.resolve() if build_audit_path is not None else None
    if audit is None:
        diagnostic = diagnostic_path.resolve() if diagnostic_path is not None else None
        assert diagnostic is not None
        if diagnostic != root and root not in diagnostic.parents:
            raise BuildFailure(f"diagnostic 必须位于仓库内：{diagnostic}")
        atomic_write_json(diagnostic, {"status": "blocked", **summarize_issues(issues)})
        return None, diagnostic
    for candidate, label in ((audit, "build audit"),):
        if candidate != root and root not in candidate.parents:
            raise BuildFailure(f"{label} 必须位于仓库内：{candidate}")
    diagnostic = (
        diagnostic_path
        or output_dir.parent
        / f"{output_dir.name}.preflight-diagnostics.json"
    ).resolve()
    if diagnostic != root and root not in diagnostic.parents:
        raise BuildFailure(f"diagnostic 必须位于仓库内：{diagnostic}")
    if diagnostic.exists():
        raise BuildFailure(f"diagnostic 路径已存在，禁止覆盖历史记录：{diagnostic}")
    atomic_write_json(diagnostic, {
        "status": "blocked",
        **summarize_issues(issues),
    })
    run = {
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "status": "blocked",
        **invocation,
        "event_counts": _summarize_stage_events(
            stages, profile=str(invocation.get("profile", PROFILE_LOCAL))
        ),
        "diagnostic_path": _relative(root, diagnostic),
        "normalization_log": list(normalization_log),
        "stages": stages,
    }
    atomic_write_json(audit, {
        "schema_version": "1.0.0",
        "generated_by": "scripts/qa_pipeline.py",
        "run_count": 1,
        "runs": [run],
    })
    return audit, diagnostic


def _summarize_stage_events(
    stages: list[dict[str, Any]],
    *,
    profile: str,
    created_files: list[str] | None = None,
) -> dict[str, Any]:
    """Derive audit counters from the stage events instead of mutable globals."""

    files = list(dict.fromkeys(created_files or []))
    return {
        "profile": profile,
        "build_invocation_count": 1,
        "stage_count": len(stages),
        "failed_stage": next(
            (stage["stage"] for stage in stages if stage["status"] == "failed"), None
        ),
        "created_file_count": len(files),
        "xmind_count": sum(path.lower().endswith(".xmind") for path in files),
        "retry_count": 0,
        "total_duration_ms": sum(int(stage.get("duration_ms", 0)) for stage in stages),
    }


def _write_success_build_audit(
    *,
    root: Path,
    output_dir: Path,
    build_audit_path: Path | None,
    stages: list[dict[str, Any]],
    invocation: dict[str, Any],
) -> Path | None:
    if build_audit_path is None:
        return None
    audit = build_audit_path.resolve()
    if audit != root and root not in audit.parents:
        raise BuildFailure(f"build audit 必须位于仓库内：{audit}")
    run = {
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "status": "passed",
        **invocation,
        "diagnostic_path": None,
        "stages": stages,
    }
    atomic_write_json(audit, {
        "schema_version": "1.0.0",
        "generated_by": "scripts/qa_pipeline.py",
        "run_count": 1,
        "runs": [run],
    })
    return audit


def _load_coverage(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    value = load_json_value(path)
    if not isinstance(value, list):
        raise BuildFailure("coverage plan 根节点必须是数组")
    return value


def _path_issue(code: str, message: str, *, details: dict[str, Any]) -> BuildFailure:
    issue = make_issue("output", code, "/output_dir", message, details=details)
    return BuildFailure(f"{code}: {message}", [issue])


def _validate_output_path(
    root: Path,
    output_dir: Path,
    profile: str,
    input_paths: list[Path],
) -> bool:
    """Validate resolved Local/Formal paths and return pre-run existence."""

    resolved_root = root.resolve()
    resolved_output = output_dir.resolve()
    existed = resolved_output.exists()
    if profile == PROFILE_FORMAL and resolved_output != resolved_root and resolved_root not in resolved_output.parents:
        raise _path_issue(
            "FORMAL_OUTPUT_OUTSIDE_REPOSITORY",
            "archive 只能写入当前仓库；推荐 testcases/<artifact-id>/。普通本地生成请使用 qa.py build。",
            details={"command": "archive", "output_dir": str(resolved_output)},
        )
    for input_path in input_paths:
        resolved_input = input_path.resolve()
        task_dir = resolved_input.parent
        if (
            resolved_output == task_dir
            or resolved_output in task_dir.parents
        ):
            raise _path_issue(
                "OUTPUT_OVERLAPS_INPUT",
                f"输出目录与输入任务目录重叠：{resolved_output} <-> {task_dir}",
                details={"output_dir": str(resolved_output), "input_path": str(resolved_input)},
            )
    if existed and any(resolved_output.iterdir()):
        raise _path_issue(
            "OUTPUT_DIRECTORY_NOT_EMPTY",
            f"显式输出目录已存在且非空，禁止覆盖：{resolved_output}",
            details={"output_dir": str(resolved_output)},
        )
    return existed


def _validate_output_profile(output_dir: Path, profile: str, paths: dict[str, Path]) -> None:
    files = [path for path in output_dir.rglob("*") if path.is_file()]
    python_files = [path for path in files if path.suffix.lower() == ".py"]
    if python_files:
        raise _path_issue(
            "TEMPORARY_SCRIPT_CREATED",
            "输出目录禁止 Python 脚本：" + ", ".join(path.name for path in python_files),
            details={"files": [str(path) for path in python_files]},
        )
    xmind_files = [path for path in files if path.suffix.lower() == ".xmind"]
    if len(xmind_files) != 1:
        raise _path_issue(
            "DUPLICATE_XMIND_ARTIFACT",
            f"最终必须且只能有一个 .xmind，实际 {len(xmind_files)}",
            details={"files": [str(path) for path in xmind_files]},
        )
    if any(path.name.endswith("_workbook.xmind") for path in xmind_files):
        raise _path_issue(
            "DUPLICATE_XMIND_ARTIFACT", "禁止残留 *_workbook.xmind",
            details={"files": [str(path) for path in xmind_files]},
        )

    allowed_keys = ["report", "markdown", "xmind", "traceability", "generation_report"]
    if profile == PROFILE_FORMAL:
        allowed_keys.extend(["requirement", "diff", "risk", "testcase"])
    allowed = {
        paths[key].resolve() for key in allowed_keys if key in paths
    }
    if profile == PROFILE_FORMAL:
        allowed.update(
            paths[key].resolve()
            for key in ("manifest", "summary", "audit")
            if key in paths
        )
        unexpected = [
            path for path in files
            if path.resolve() not in allowed and "evidence" not in path.relative_to(output_dir).parts
        ]
    else:
        unexpected = [path for path in files if path.resolve() not in allowed]
    if unexpected:
        raise _path_issue(
            "OUTPUT_FILE_NOT_ALLOWED",
            f"profile={profile} 禁止输出："
            + ", ".join(path.relative_to(output_dir).as_posix() for path in unexpected),
            details={"files": [str(path) for path in unexpected]},
        )


def _formal_validation_results(
    records: list[dict[str, Any]],
    *,
    preflight_passed: bool,
    manifest_passed: bool,
    index_passed: bool,
) -> dict[str, str]:
    stage_status = {
        str(item.get("stage")): item.get("status")
        for item in records
        if isinstance(item, dict)
    }
    passed = "通过"
    failed = "失败"
    return {
        "Requirement Model": passed if preflight_passed else failed,
        "Risk Matrix": passed if preflight_passed else failed,
        "Testcase Model": passed if preflight_passed else failed,
        "XMind Markdown": passed if preflight_passed else failed,
        "XMind Workbook 完整性": passed if preflight_passed else failed,
        "Manifest": passed if manifest_passed else failed,
        "Index": passed if index_passed else failed,
        "正式产物统一扫描": (
            passed if stage_status.get("validate_formal_artifacts") == "passed"
            else "本轮未运行"
        ),
        "全量单元测试": (
            failed if any(
                name.startswith("unittest:") and status == "failed"
                for name, status in stage_status.items()
            ) else "本轮未运行"
        ),
        "git diff --check": (
            passed if stage_status.get("git_diff_check") == "passed"
            else failed if stage_status.get("git_diff_check") == "failed"
            else "本轮未运行"
        ),
    }


def _flatten_shared_entries(testcase: dict[str, Any]) -> list[str]:
    entries: list[str] = []

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            name = value.get("entry_name")
            if isinstance(name, str) and name.strip():
                entries.append(name.strip())
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(testcase.get("shared_entry_scope", {}))
    for case in testcase.get("cases", []):
        if not isinstance(case, dict):
            continue
        if case.get("common_entry"):
            entries.append(str(case["common_entry"]))
        for branch in case.get("entry_branches", []):
            if isinstance(branch, dict) and branch.get("entry_name"):
                entries.append(str(branch["entry_name"]))
    return list(dict.fromkeys(entries))


def _render_generation_report(
    models: Any,
    *,
    stages: list[dict[str, Any]],
    output_files: list[Path],
) -> str:
    cases = [
        item for item in models.testcase.get("cases", []) if isinstance(item, dict)
    ]
    risks = [
        item for item in models.risk.get("risk_items", []) if isinstance(item, dict)
    ]
    priorities = Counter(str(item.get("test_priority", "未标记")) for item in cases)
    strategies = Counter(str(item.get("dimension", "未标记")) for item in cases)
    covered_risks = [
        item for item in risks if item.get("disposition_status") == "covered"
    ]
    uncovered_risks = [
        str(item.get("risk_id")) for item in risks
        if item.get("disposition_status") != "covered"
    ]
    suggested = [
        item for item in models.requirement.get("confirmation_points", [])
        if item.get("severity") != "blocking" and item.get("status") == "pending"
    ]
    validation_warnings = deduplicate_issues([
        warning
        for stage in stages
        for warning in stage.get("details", {}).get("warnings", [])
    ])
    lines = [
        "# Generation Report", "",
        "## 用例数量", "", f"- {len(cases)}", "",
        "## 优先级统计", "",
    ]
    lines.extend(f"- {key}: {value}" for key, value in sorted(priorities.items()))
    lines.extend(["", "## 入口覆盖", ""])
    entries = _flatten_shared_entries(models.testcase)
    lines.extend(f"- {entry}" for entry in entries) if entries else lines.append("- 无")
    lines.extend(["", "## 策略类型覆盖", ""])
    lines.extend(f"- {key}: {value}" for key, value in sorted(strategies.items()))
    lines.extend([
        "", "## 风险覆盖", "",
        f"- 已覆盖: {len(covered_risks)}/{len(risks)}",
        "", "## Preflight 结果", "",
        "- 通过" if any(
            item.get("stage") == "official_preflight" and item.get("status") == "passed"
            for item in stages
        ) else "- 未通过",
        "", "## XMind 校验结果", "", "- 通过",
        "", "## 未覆盖项", "",
    ])
    lines.extend(f"- {item}" for item in uncovered_risks) if uncovered_risks else lines.append("- 无")
    lines.extend(["", "## 建议确认项", ""])
    if suggested:
        lines.extend(
            f"- [{item.get('confirmation_id')}] {item.get('question') or item.get('statement')}"
            for item in suggested
        )
    else:
        lines.append("- 无")
    lines.extend(["", "## Warning", ""])
    if validation_warnings:
        lines.extend(
            f"- [{item.get('error_code')}] {item.get('message')}"
            for item in validation_warnings
        )
    else:
        lines.append("- 无")
    lines.extend(["", "## 最终文件清单", ""])
    lines.extend(f"- {path.name}" for path in output_files)
    return "\n".join(lines).rstrip() + "\n"


def _forbidden_python_snapshot(root: Path) -> set[Path]:
    """Return forbidden Python paths without reading file contents.

    Existing files are treated as the caller's preserved workspace state.  The
    build gate rejects only files added after this snapshot.
    """

    candidates = [root / ".qa-work", root / "qa-tasks", root / "testcases", root / "temp-sources"]
    paths = {
        path.resolve()
        for directory in candidates
        if directory.is_dir()
        for path in directory.rglob("*.py")
        if path.is_file()
    }
    paths.update(
        path.resolve()
        for path in root.glob("*.py")
        if path.is_file()
    )
    return paths


def _assert_no_new_temporary_python(root: Path, baseline: set[Path]) -> None:
    created = sorted(
        _forbidden_python_snapshot(root) - baseline,
        key=lambda path: path.as_posix(),
    )
    if created:
        relative_paths = [_relative(root, path) for path in created]
        for path in created:
            path.unlink(missing_ok=True)
        raise _path_issue(
            "TEMPORARY_SCRIPT_CREATED",
            "业务运行只允许 scripts/** 和 tests/** 新增 Python；" + ", ".join(relative_paths),
            details={"files": relative_paths},
        )


def _cleanup_workdir(root: Path, work_dir: Path) -> None:
    shutil.rmtree(work_dir, ignore_errors=True)
    try:
        (root / ".qa-work").rmdir()
    except OSError:
        pass


def _build_artifacts_internal(
    root: Path,
    *,
    requirement_path: Path,
    risk_path: Path,
    testcase_path: Path,
    output_dir: Path,
    artifact_id: str,
    source_id: str | list[str] | None,
    source_type: str,
    source_files: list[Path],
    diff_path: Path | None = None,
    coverage_plan_path: Path | None = None,
    relation: str = "新增",
    supersedes: str | None = None,
    index_path: Path | None = None,
    audit_path: Path | None = None,
    build_audit_path: Path | None = None,
    diagnostic_path: Path | None = None,
    generated_at: str | None = None,
    profile: str = PROFILE_LOCAL,
) -> dict[str, Any]:
    root = root.resolve()
    output_dir = output_dir.resolve()
    python_baseline = _forbidden_python_snapshot(root)
    if profile not in PROFILES:
        raise BuildFailure(f"未知 profile：{profile}")
    archive = profile == PROFILE_FORMAL
    output_existed = _validate_output_path(
        root,
        output_dir,
        profile,
        [
            requirement_path,
            risk_path,
            testcase_path,
            *([diff_path] if diff_path is not None else []),
            *source_files,
        ],
    )
    index_path = (
        (index_path or root / "testcases" / "index.md").resolve()
        if archive else None
    )
    audit_path = (
        (audit_path or output_dir / "pipeline-audit.json").resolve()
        if archive else None
    )
    source_relatives = [_relative(root, path) for path in source_files]
    source_ids = (
        [source_id] if isinstance(source_id, str)
        else list(source_id) if source_id is not None
        else [f"SOURCE-{index:03d}" for index in range(1, len(source_relatives) + 1)]
    )
    if len(source_ids) != len(source_relatives):
        raise BuildFailure("source_id 必须与 source_file 一一对应")
    stages: list[dict[str, Any]] = []

    started = time.perf_counter()
    requirement_source = load_json(requirement_path)
    diff_source = load_json(diff_path) if diff_path else None
    risk_source = load_json(risk_path)
    testcase_source = load_json(testcase_path)
    stages.append(_record("draft_model", started, "passed"))
    model_metadata = _source_model_metadata(
        root,
        artifact_id=artifact_id,
        requirement_path=requirement_path,
        requirement_source=requirement_source,
        risk_path=risk_path,
        risk_source=risk_source,
        testcase_path=testcase_path,
        testcase_source=testcase_source,
        diff_path=diff_path,
        diff_source=diff_source,
    )
    resolved_build_audit = build_audit_path.resolve() if build_audit_path else None
    invocation = dict(model_metadata)
    invocation["profile"] = profile

    started = time.perf_counter()
    try:
        models = build_models(
            requirement_source,
            risk_source,
            testcase_source,
            diff_source=diff_source,
            coverage_assignments=_load_coverage(coverage_plan_path),
            evidence_root=root,
            source_files=source_relatives,
            source_ids=source_ids,
            generated_at=generated_at,
            output_dir=output_dir,
            profile=profile,
        )
        _assert_no_new_temporary_python(root, python_baseline)
        stages.append(_record("normalize_testcase_structure", started, "passed", details={
            "normalization_action_count": len(models.normalization_log),
        }))
    except NormalizationError as exc:
        issues = exc.issues
        stages.append(_record(
            "normalize_testcase_structure",
            started,
            "failed",
            model_write_count=0,
            error_count=len(issues),
            errors=issues,
        ))
        blocked_audit, blocked_diagnostic = _write_blocked_build_audit(
            root=root,
            output_dir=output_dir,
            issues=issues,
            stages=stages,
            normalization_log=[],
            build_audit_path=resolved_build_audit,
            diagnostic_path=diagnostic_path,
            invocation=invocation,
        )
        raise BuildFailure(
            "QA artifact preflight failed",
            issues,
            audit_path=blocked_audit,
            diagnostic_path=blocked_diagnostic,
        ) from exc
    except (KeyError, TypeError, ValueError) as exc:
        issues: list[dict[str, str]] = [{
            "artifact": "models",
            "json_pointer": "/",
            "error_code": "DETERMINISTIC_BUILD_FAILED",
            "message": str(exc),
        }]
        stages.append(_record(
            "normalize_testcase_structure",
            started,
            "failed",
            model_write_count=0,
            error_count=1,
            errors=issues,
        ))
        blocked_audit, blocked_diagnostic = _write_blocked_build_audit(
            root=root,
            output_dir=output_dir,
            issues=issues,
            stages=stages,
            normalization_log=[],
            build_audit_path=resolved_build_audit,
            diagnostic_path=diagnostic_path,
            invocation=invocation,
        )
        raise BuildFailure(
            "QA artifact preflight failed",
            issues,
            audit_path=blocked_audit,
            diagnostic_path=blocked_diagnostic,
        ) from exc
    started = time.perf_counter()
    contract_issues = validate_testcase_model_contract(models.testcase)
    blocking_contract_issues, contract_warnings = partition_issues(contract_issues)
    stages.append(_record(
        "model_contract",
        started,
        "failed" if blocking_contract_issues else "passed",
        error_count=len(blocking_contract_issues),
        details={"issues": blocking_contract_issues, "warnings": contract_warnings},
    ))
    if blocking_contract_issues:
        blocked_audit, blocked_diagnostic = _write_blocked_build_audit(
            root=root,
            output_dir=output_dir,
            issues=blocking_contract_issues,
            stages=stages,
            normalization_log=models.normalization_log,
            build_audit_path=resolved_build_audit,
            diagnostic_path=diagnostic_path,
            invocation=invocation,
        )
        raise BuildFailure(
            "Testcase Model Contract failed",
            blocking_contract_issues,
            audit_path=blocked_audit,
            diagnostic_path=blocked_diagnostic,
        )
    try:
        started = time.perf_counter()
        report_text = render_analysis_report(models, read_rule_version(root))
        outline = render_testcase_outline(models.testcase)
        markdown_text = render_xmind_markdown(outline)
        stages.append(_record("render", started, "passed"))
    except BuildFailure:
        raise
    except (KeyError, TypeError, ValueError, ValidationError) as exc:
        issues = [{
            "artifact": "xmind_markdown",
            "json_pointer": "/testcase/cases",
            "error_code": "XMIND_OUTLINE_BUILD_FAILED",
            "message": str(exc),
        }]
        stages.append(_record(
            "render",
            started,
            "failed",
            model_write_count=0,
            error_count=1,
            errors=issues,
        ))
        blocked_audit, blocked_diagnostic = _write_blocked_build_audit(
            root=root,
            output_dir=output_dir,
            issues=issues,
            stages=stages,
            normalization_log=models.normalization_log,
            build_audit_path=resolved_build_audit,
            diagnostic_path=diagnostic_path,
            invocation=invocation,
        )
        raise BuildFailure(
            "QA artifact preflight failed",
            issues,
            audit_path=blocked_audit,
            diagnostic_path=blocked_diagnostic,
        ) from exc
    started = time.perf_counter()
    _assert_no_new_temporary_python(root, python_baseline)
    issues, outline = preflight_models_and_rendering(
        root, models, report_text, markdown_text, outline, profile=profile
    )
    _assert_no_new_temporary_python(root, python_baseline)
    blocking_issues, preflight_warnings = partition_issues(issues)
    if blocking_issues or outline is None:
        stages.append(_record(
            "official_preflight", started, "failed",
            error_count=len(blocking_issues), errors=blocking_issues,
            details={"warnings": preflight_warnings},
        ))
        blocked_audit, blocked_diagnostic = _write_blocked_build_audit(
            root=root,
            output_dir=output_dir,
            issues=blocking_issues,
            stages=stages,
            normalization_log=models.normalization_log,
            build_audit_path=resolved_build_audit,
            diagnostic_path=diagnostic_path,
            invocation=invocation,
        )
        raise BuildFailure(
            "QA artifact preflight failed",
            blocking_issues,
            audit_path=blocked_audit,
            diagnostic_path=blocked_diagnostic,
        )
    stages.append(_record(
        "official_preflight", started, "passed",
        details={"warnings": preflight_warnings},
    ))

    work_root = root / ".qa-work"
    work_root.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="qa-build-", dir=work_root))
    staged_evidence: list[tuple[Path, str]] = []
    try:
        if archive:
            snapshot_relatives, staged_evidence = _stage_evidence_snapshots(
                root, output_dir, source_files, work_dir
            )
            models = _rewrite_evidence_to_snapshots(
                models,
                dict(zip(source_relatives, snapshot_relatives)),
            )
            source_relatives = snapshot_relatives
        output_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        _cleanup_workdir(root, work_dir)
        raise
    paths = {
        "report": output_dir / "requirement-analysis-report.md",
        "markdown": output_dir / "testcase.xmind.md",
        "xmind": output_dir / "testcase.xmind",
        "traceability": output_dir / "evidence-traceability.md",
        "generation_report": output_dir / "generation-report.md",
    }
    model_dir = output_dir if archive else work_dir / "models"
    paths.update({
        "requirement": model_dir / "requirement-analysis.json",
        "risk": model_dir / "risk-coverage-matrix.json",
        "testcase": model_dir / "testcase-model.json",
    })
    if archive:
        paths["manifest"] = output_dir / "manifest.json"
        paths["summary"] = output_dir / "delivery-summary.md"
        assert audit_path is not None
        paths["audit"] = audit_path
    if models.diff is not None:
        paths["diff"] = model_dir / "diff-impact.json"
    published: list[Path] = []
    evidence_dir = output_dir / "evidence"
    index_original = (
        index_path.read_text(encoding="utf-8-sig")
        if archive and index_path is not None and index_path.is_file()
        else None
    )
    index_updated = False
    publish_record: dict[str, Any] | None = None
    try:
        started = time.perf_counter()
        for staged_path, relative in staged_evidence:
            target = root / Path(relative)
            atomic_write_text(target, staged_path.read_text(encoding="utf-8"))
            published.append(target)
        atomic_write_json(paths["requirement"], models.requirement)
        if archive:
            published.append(paths["requirement"])
        if models.diff is not None:
            atomic_write_json(paths["diff"], models.diff)
            if archive:
                published.append(paths["diff"])
        atomic_write_json(paths["risk"], models.risk)
        if archive:
            published.append(paths["risk"])
        atomic_write_json(paths["testcase"], models.testcase)
        if archive:
            published.append(paths["testcase"])
        atomic_write_text(paths["report"], report_text)
        published.append(paths["report"])
        atomic_write_text(paths["traceability"], render_evidence_traceability(models))
        published.append(paths["traceability"])
        atomic_write_text(paths["markdown"], markdown_text)
        published.append(paths["markdown"])
        staged_xmind = work_dir / paths["xmind"].name
        convert_outline(paths["markdown"], outline, staged_xmind)
        staged_xmind.replace(paths["xmind"])
        published.append(paths["xmind"])
        stages.append(_record("xmind", started, "passed", created_files=[str(paths["xmind"])]))
        _assert_no_new_temporary_python(root, python_baseline)

        if archive:
            assert index_path is not None
            manifest_data = build_manifest_data(
                root,
                models=models,
                artifact_id=artifact_id,
                source_id=source_ids[0],
                source_type=source_type,
                source_files=source_relatives,
                report_path=_relative(root, paths["report"]),
                requirement_path=_relative(root, paths["requirement"]),
                diff_path=_relative(root, paths["diff"]) if models.diff is not None else None,
                risk_path=_relative(root, paths["risk"]),
                testcase_path=_relative(root, paths["testcase"]),
                xmind_md_path=_relative(root, paths["markdown"]),
                xmind_path=_relative(root, paths["xmind"]),
                relation=relation,
                supersedes=supersedes,
                generated_at=generated_at,
            )
            atomic_write_json(paths["manifest"], manifest_data)
            published.append(paths["manifest"])
            _, manifest_errors = validate_manifest_file(
                paths["manifest"], xmind_outline=outline
            )
            if manifest_errors:
                raise BuildFailure("Manifest 构建后复验失败：" + "；".join(manifest_errors))
            update_index(index_path, paths["manifest"])
            index_updated = True
        publish_record = _record("publish", started, "passed")

        validation_errors: list[str] = []
        validation_records: list[dict[str, Any]] = []
        started = time.perf_counter()
        if archive:
            assert index_path is not None
            assert audit_path is not None
            validation_errors = run_task_validation(
                paths["manifest"], index_path, validation_records, outline
            )
        else:
            validation_errors = run_task_validation(
                None,
                None,
                validation_records,
                outline,
                profile=PROFILE_LOCAL,
                requirement=paths["requirement"],
                diff=paths.get("diff"),
                risk=paths["risk"],
                testcase=paths["testcase"],
                report=paths["report"],
                xmind_markdown=paths["markdown"],
                xmind=paths["xmind"],
            )
        validation_issues = model_issues_from_messages(validation_errors)
        blocking_validation_issues, validation_warnings = partition_issues(validation_issues)
        if validation_warnings and not blocking_validation_issues:
            for record in validation_records:
                if record.get("status") == "failed":
                    record["status"] = "passed-with-warning"
                    record["warning_count"] = record.get("error_count", 0)
                    record["error_count"] = 0
        stages.append(_record(
            "validate",
            started,
            "failed" if blocking_validation_issues else "passed",
            run_count=1,
            error_count=len(blocking_validation_issues),
            errors=blocking_validation_issues,
            details={"records": validation_records, "warnings": validation_warnings},
        ))
        if blocking_validation_issues:
            raise BuildFailure(
                f"{'正式' if archive else 'Local'} validate_task 失败："
                + "；".join(validation_errors),
                blocking_validation_issues,
            )
        assert publish_record is not None
        stages.append(publish_record)
        final_core_files = [
            paths["report"], paths["markdown"], paths["xmind"],
            paths["traceability"], paths["generation_report"],
        ]
        generation_report = _render_generation_report(
            models, stages=stages, output_files=final_core_files
        )
        atomic_write_text(paths["generation_report"], generation_report)
        published.append(paths["generation_report"])
        stages[-1]["created_files"] = [
            _relative(root, path) if root == path.resolve() or root in path.resolve().parents else str(path)
            for path in published if path.is_file()
        ]
        if archive:
            summary = render_delivery_summary(
                paths["manifest"],
                validation_results=_formal_validation_results(
                    validation_records,
                    preflight_passed=True,
                    manifest_passed=True,
                    index_passed=True,
                ),
            )
            summary_errors = validate_summary(summary, paths["manifest"])
            if summary_errors:
                raise BuildFailure("delivery summary 复验失败：" + "；".join(summary_errors))
            atomic_write_text(paths["summary"], summary)
            published.append(paths["summary"])
            stages.append(_record("archive", started, "passed"))
            invocation["event_counts"] = _summarize_stage_events(
                stages,
                profile=profile,
                created_files=[_relative(root, path) for path in published if path.is_file()],
            )
            _write_pipeline_audit(
                audit_path, root, paths["manifest"], stages, "passed", invocation
            )
            published.append(audit_path)
        _validate_output_profile(output_dir, profile, paths)
        _assert_no_new_temporary_python(root, python_baseline)
        invocation["event_counts"] = _summarize_stage_events(
            stages,
            profile=profile,
            created_files=[_relative(root, path) for path in published if path.is_file()],
        )
        success_build_audit = _write_success_build_audit(
            root=root,
            output_dir=output_dir,
            build_audit_path=resolved_build_audit,
            stages=stages,
            invocation=invocation,
        )
        delivered_paths = {
            key: str(value) for key, value in paths.items()
            if value.resolve() == output_dir or output_dir in value.resolve().parents
        }
        return {
            "status": "passed",
            "profile": profile,
            "paths": delivered_paths,
            "audit": str(audit_path) if audit_path is not None else None,
            "build_audit": str(success_build_audit) if success_build_audit else None,
            "workdir": None,
            "stages": stages,
        }
    except Exception as exc:
        if index_updated and index_path is not None:
            if index_original is None:
                index_path.unlink(missing_ok=True)
            else:
                atomic_write_text(index_path, index_original)
        # Only this invocation's new version directory is rolled back.
        for path in reversed(published):
            path.unlink(missing_ok=True)
        if evidence_dir.exists():
            try:
                evidence_dir.rmdir()
            except OSError:
                pass
        try:
            if not output_existed and output_dir.exists() and not any(output_dir.iterdir()):
                output_dir.rmdir()
        except OSError:
            pass
        if not any(item.get("status") == "failed" for item in stages):
            stages.append(_record(
                "publish", started, "failed", error_count=1, errors=[str(exc)]
            ))
        try:
            if isinstance(exc, BuildFailure) and exc.audit_path is not None:
                raise RuntimeError("audit already recorded")
            blocked_audit, blocked_diagnostic = _write_blocked_build_audit(
                root=root,
                output_dir=output_dir,
                issues=[{
                    "artifact": "pipeline",
                    "json_pointer": "/",
                    "error_code": "PIPELINE_STAGE_FAILED",
                    "message": str(exc),
                }],
                stages=stages,
                normalization_log=models.normalization_log,
                build_audit_path=resolved_build_audit,
                diagnostic_path=diagnostic_path,
                invocation=invocation,
            )
            if isinstance(exc, BuildFailure):
                exc.audit_path = blocked_audit
                exc.diagnostic_path = blocked_diagnostic
        except Exception:
            pass
        raise
    finally:
        _cleanup_workdir(root, work_dir)


def re_safe_slug(value: str) -> str:
    result = "".join(
        character.lower() if character.isalnum() else "-"
        for character in value
    )
    return "-".join(part for part in result.split("-") if part) or "qa-artifact"


def _expand_source_files(source_files: list[Path]) -> list[Path]:
    expanded: list[Path] = []
    for source in source_files:
        resolved = source.resolve()
        if not resolved.exists():
            raise BuildFailure(f"Evidence 来源不存在或无法读取：{source}")
        if resolved.is_dir():
            expanded.extend(path for path in sorted(resolved.rglob("*")) if path.is_file())
        elif resolved.is_file():
            expanded.append(resolved)
        else:
            raise BuildFailure(f"Evidence 来源不是可读取文件或目录：{source}")
    return expanded


def _stage_local_file(stage_root: Path, source: Path, name: str) -> Path:
    target = stage_root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with source.open("rb") as reader, target.open("xb") as writer:
            shutil.copyfileobj(reader, writer)
    except OSError as exc:
        raise BuildFailure(f"输入文件无法读取或建立 Source Snapshot：{source}") from exc
    return target


def _rewrite_staged_model_source_paths(
    model_paths: list[Path], mapping: dict[str, str],
) -> None:
    def visit(value: Any) -> None:
        if isinstance(value, dict):
            for key, item in list(value.items()):
                if key in {"source_path", "snapshot_path"} and isinstance(item, str) and item in mapping:
                    value[key] = mapping[item]
                else:
                    visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    for path in model_paths:
        model = load_json(path)
        visit(model)
        atomic_write_json(path, model)


def build_artifacts(
    root: Path,
    *, requirement_path: Path, risk_path: Path, testcase_path: Path,
    output_dir: Path, artifact_id: str, source_id: str | list[str] | None,
    source_type: str, source_files: list[Path], diff_path: Path | None = None,
    coverage_plan_path: Path | None = None, relation: str = "新增",
    supersedes: str | None = None, index_path: Path | None = None,
    audit_path: Path | None = None, build_audit_path: Path | None = None,
    diagnostic_path: Path | None = None, generated_at: str | None = None,
    profile: str = PROFILE_LOCAL, source_texts: list[str] | None = None,
    source_urls: list[str] | None = None,
) -> dict[str, Any]:
    """Stage Local inputs before the one official preflight."""

    arguments = {
        "output_dir": output_dir, "artifact_id": artifact_id,
        "source_id": source_id, "source_type": source_type,
        "relation": relation, "supersedes": supersedes,
        "index_path": index_path, "audit_path": audit_path,
        "build_audit_path": build_audit_path, "diagnostic_path": diagnostic_path,
        "generated_at": generated_at, "profile": profile,
    }
    if profile != PROFILE_LOCAL:
        if source_texts or source_urls:
            raise BuildFailure("Formal 请先建立正式 Evidence Bundle，不接受临时对话或链接 Source")
        return _build_artifacts_internal(
            root, requirement_path=requirement_path, risk_path=risk_path,
            testcase_path=testcase_path, source_files=source_files,
            diff_path=diff_path, coverage_plan_path=coverage_plan_path, **arguments,
        )

    root = root.resolve()
    work_parent = root / ".qa-work" / re_safe_slug(artifact_id)
    source_stage = work_parent / "sources"
    if work_parent.exists():
        raise BuildFailure(f"Local 输入准备目录已存在，请清理残留后重试：{work_parent}")
    source_stage.mkdir(parents=True)
    try:
        staged_requirement = _stage_local_file(source_stage, requirement_path.resolve(), "models/requirement-analysis.json")
        staged_risk = _stage_local_file(source_stage, risk_path.resolve(), "models/risk-coverage-matrix.json")
        staged_testcase = _stage_local_file(source_stage, testcase_path.resolve(), "models/testcase-model.json")
        staged_diff = _stage_local_file(source_stage, diff_path.resolve(), "models/diff-impact.json") if diff_path else None
        staged_coverage = _stage_local_file(source_stage, coverage_plan_path.resolve(), "models/coverage-plan.json") if coverage_plan_path else None
        expanded_sources = _expand_source_files(source_files)
        staged_sources: list[Path] = []
        name_counts = Counter(path.name for path in expanded_sources)
        occurrences: Counter[str] = Counter()
        for source in expanded_sources:
            occurrences[source.name] += 1
            name = source.name if name_counts[source.name] == 1 else f"{occurrences[source.name]:03d}-{source.name}"
            staged_sources.append(_stage_local_file(source_stage, source, f"evidence/{name}"))
        for index, content in enumerate(source_texts or [], 1):
            target = source_stage / "evidence" / f"conversation-{index:03d}.md"
            atomic_write_text(target, content)
            staged_sources.append(target)
        for index, url in enumerate(source_urls or [], 1):
            try:
                with urllib.request.urlopen(url, timeout=30) as response:
                    charset = response.headers.get_content_charset() or "utf-8"
                    content = response.read().decode(charset)
            except (OSError, UnicodeError, urllib.error.URLError) as exc:
                raise BuildFailure(f"链接无权限或内容无法获取：{url}") from exc
            target = source_stage / "evidence" / f"link-{index:03d}.md"
            atomic_write_text(target, f"# 链接内容快照\n\n- source_url: {url}\n\n{content}")
            staged_sources.append(target)
        source_mapping: dict[str, str] = {}
        for source, staged in zip(expanded_sources, staged_sources):
            staged_relative = _relative(root, staged)
            if name_counts[source.name] == 1:
                source_mapping[source.name] = staged_relative
            source_mapping[str(source)] = staged_relative
            source_mapping[source.as_posix()] = staged_relative
            source_mapping[str(source.resolve())] = staged_relative
            source_mapping[source.resolve().as_posix()] = staged_relative
            try:
                source_mapping[source.resolve().relative_to(root).as_posix()] = staged_relative
            except ValueError:
                pass
        for model_path in (staged_requirement, staged_risk, staged_testcase, staged_diff):
            if not model_path:
                continue
            model_text = model_path.read_text(encoding="utf-8")
            for source, staged in zip(expanded_sources, staged_sources):
                if name_counts[source.name] == 1:
                    for matched in set(re.findall(r'[^"\n]*' + re.escape(source.name), model_text)):
                        source_mapping[matched] = _relative(root, staged)
        _rewrite_staged_model_source_paths(
            [path for path in (staged_requirement, staged_risk, staged_testcase, staged_diff) if path],
            source_mapping,
        )
        return _build_artifacts_internal(
            root, requirement_path=staged_requirement, risk_path=staged_risk,
            testcase_path=staged_testcase, source_files=staged_sources,
            diff_path=staged_diff, coverage_plan_path=staged_coverage, **arguments,
        )
    finally:
        shutil.rmtree(work_parent, ignore_errors=True)
        try:
            (root / ".qa-work").rmdir()
        except OSError:
            pass
