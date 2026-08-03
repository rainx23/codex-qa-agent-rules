#!/usr/bin/env python3
"""Official one-pass QA artifact generation orchestrator."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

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
from qa_contracts import load_json, load_json_value, read_rule_version
from qa_model_normalizer import NormalizationError
from qa_preflight_diagnostics import summarize_issues
from qa_validation import ValidationError
from render_delivery_summary import render_delivery_summary
from validate_delivery_summary import validate_summary
from validate_manifest import validate_manifest_file
from validate_task import run_task_validation


FormalValidator = Callable[..., list[str]]
PROFILE_LOCAL = "local"
PROFILE_FORMAL = "formal"
FORMAL_REQUEST_MARKERS = (
    "正式归档",
    "formal 模式",
    "formal模式",
    "生成 manifest",
    "更新 index",
    "更新 testcases/index.md",
    "生成 evidence bundle",
    "执行完整归档 audit",
)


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


def resolve_profile(
    request_text: str | None = None,
    explicit_profile: str | None = None,
) -> str:
    """Route ordinary generation to Local and only explicit archive intent to Formal."""

    if explicit_profile is not None:
        normalized = explicit_profile.strip().lower()
        if normalized not in {PROFILE_LOCAL, PROFILE_FORMAL}:
            raise BuildFailure(f"未知 profile：{explicit_profile}")
        return normalized
    normalized_request = " ".join((request_text or "").lower().split())
    return (
        PROFILE_FORMAL
        if any(marker in normalized_request for marker in FORMAL_REQUEST_MARKERS)
        else PROFILE_LOCAL
    )


def _relative(root: Path, path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise BuildFailure(f"路径必须位于仓库内：{path}") from exc


def _record(stage: str, started: float, status: str, **extra: Any) -> dict[str, Any]:
    return {
        "stage": stage,
        "status": status,
        "duration_ms": round((time.perf_counter() - started) * 1000),
        **extra,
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
        "builder_internal_patch_count": 0,
        "source_model_patch_count": 0,
        "formal_artifact_patch_count": 0,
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
        "generated_by": "scripts/build_qa_artifacts.py",
        "run_count": 1,
        "runs": [{
            "run_id": "qa-build-0001",
            "recorded_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "manifest": _relative(root, manifest),
            "status": status,
            "validate_task_run_count": sum(
                item.get("stage") == "validate_task" for item in stages
            ),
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
    event_counts = invocation.get("event_counts", {})
    failed_stage = next(
        (
            str(item.get("stage"))
            for item in stages
            if item.get("status") == "failed"
        ),
        "unknown",
    )
    if isinstance(event_counts, dict):
        event_counts["first_failure_stage"] = failed_stage
        event_counts["total_duration_ms"] = sum(
            int(item.get("duration_ms", 0) or 0) for item in stages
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
        "preflight_run_count": 1,
        "validate_task_run_count": 0,
        "failed_stage": failed_stage,
        "error_count": len(issues),
        "diagnostic_path": _relative(root, diagnostic),
        "written_artifact_count": 0,
        "index_updated": False,
        "source_model_write_count": 0,
        "source_model_patch_count": 0,
        "formal_artifact_patch_count": 0,
        "deterministic_normalization_count": len(normalization_log),
        **invocation,
        "normalization_log": list(normalization_log),
        "stages": stages,
    }
    atomic_write_json(audit, {
        "schema_version": "1.0.0",
        "generated_by": "scripts/build_qa_artifacts.py",
        "run_count": 1,
        "runs": [run],
    })
    return audit, diagnostic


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
        "preflight_run_count": sum(
            item.get("stage") == "preflight" for item in stages
        ),
        "validate_task_run_count": sum(
            item.get("stage") == "validate_task"
            and item.get("status") != "skipped"
            for item in stages
        ),
        "failed_stage": None,
        "error_count": 0,
        "diagnostic_path": None,
        "written_artifact_count": sum(
            item.get("stage") == "publish" and item.get("status") == "passed"
            for item in stages
        ),
        "index_updated": bool(
            invocation.get("event_counts", {}).get("index_update_count")
        ),
        **invocation,
        "stages": stages,
    }
    atomic_write_json(audit, {
        "schema_version": "1.0.0",
        "generated_by": "scripts/build_qa_artifacts.py",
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


def _validate_output_profile(output_dir: Path, profile: str, paths: dict[str, Path]) -> None:
    files = [path for path in output_dir.rglob("*") if path.is_file()]
    python_files = [path for path in files if path.suffix.lower() == ".py"]
    if python_files:
        raise BuildFailure(
            "TEMPORARY_SCRIPT_CREATED: 正式输出目录禁止 Python 脚本："
            + ", ".join(path.name for path in python_files)
        )
    xmind_files = [path for path in files if path.suffix.lower() == ".xmind"]
    if len(xmind_files) != 1:
        raise BuildFailure(
            f"DUPLICATE_XMIND_ARTIFACT: 最终必须且只能有一个 .xmind，实际 {len(xmind_files)}"
        )
    if any(path.name.endswith("_workbook.xmind") for path in xmind_files):
        raise BuildFailure("DUPLICATE_XMIND_ARTIFACT: 禁止残留 *_workbook.xmind")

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
        raise BuildFailure(
            f"OUTPUT_FILE_NOT_ALLOWED_FOR_PROFILE: profile={profile} 禁止输出："
            + ", ".join(path.relative_to(output_dir).as_posix() for path in unexpected)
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
            item.get("stage") == "preflight" and item.get("status") == "passed"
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
        raise BuildFailure(
            "TEMPORARY_SCRIPT_CREATED: 业务运行只允许 scripts/** 和 tests/** 新增 Python；"
            + ", ".join(relative_paths)
        )


def _cleanup_workdir(root: Path, work_dir: Path) -> None:
    shutil.rmtree(work_dir, ignore_errors=True)
    try:
        (root / ".qa-work").rmdir()
    except OSError:
        pass


def build_artifacts(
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
    archive: bool | None = None,
    keep_workdir: bool = False,
    formal_validator: FormalValidator = run_task_validation,
    failure_injector: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    pipeline_started = time.perf_counter()
    root = root.resolve()
    output_dir = output_dir.resolve()
    python_baseline = _forbidden_python_snapshot(root)
    profile = resolve_profile(explicit_profile=profile)
    if archive is not None:
        compatibility_profile = PROFILE_FORMAL if archive else PROFILE_LOCAL
        if profile != PROFILE_LOCAL and profile != compatibility_profile:
            raise BuildFailure("profile 与 archive 参数冲突")
        profile = compatibility_profile
    archive = profile == PROFILE_FORMAL
    event_counts: dict[str, Any] = {
        "profile": profile,
        "build_invocation_count": 1,
        "preflight_count": 0,
        "validate_task_count": 0,
        "pipeline_audit_run_count": 0,
        "requirement_model_read_count": 0,
        "requirement_model_write_count": 0,
        "risk_matrix_read_count": 0,
        "risk_matrix_write_count": 0,
        "testcase_model_read_count": 0,
        "testcase_model_write_count": 0,
        "markdown_write_count": 0,
        "markdown_parse_count": 0,
        "xmind_generation_count": 0,
        "manifest_generation_count": 0,
        "index_update_count": 0,
        "temporary_python_script_count": 0,
        "json_patch_count": 0,
        "replace_in_file_count": 0,
        "formal_model_patch_count": 0,
        "automatic_retry_count": 0,
        "evidence_traceability_write_count": 0,
        "generation_report_write_count": 0,
        "analysis_report_write_count": 0,
        "deterministic_normalization_count": 0,
        "created_files": [],
        "first_failure_stage": None,
        "total_duration_ms": 0,
    }
    if output_dir != root and root not in output_dir.parents:
        raise BuildFailure(f"输出目录必须位于仓库内：{output_dir}")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise BuildFailure(f"输出目录必须是新的空版本目录：{output_dir}")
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
    event_counts["requirement_model_read_count"] += 1
    diff_source = load_json(diff_path) if diff_path else None
    risk_source = load_json(risk_path)
    event_counts["risk_matrix_read_count"] += 1
    testcase_source = load_json(testcase_path)
    event_counts["testcase_model_read_count"] += 1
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
    invocation = {
        **model_metadata,
        "invocation_count": 1,
    }
    invocation["profile"] = profile
    invocation["event_counts"] = event_counts

    def inject_failure(stage: str) -> None:
        if failure_injector is None:
            return
        try:
            failure_injector(stage)
        except Exception as exc:
            issues = [{
                "artifact": stage,
                "json_pointer": "/",
                "error_code": "INJECTED_STAGE_FAILURE",
                "message": str(exc),
            }]
            stages.append(_record(
                stage, time.perf_counter(), "failed",
                error_count=1, errors=issues,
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
                f"{stage} injected failure",
                issues,
                audit_path=blocked_audit,
                diagnostic_path=blocked_diagnostic,
            ) from exc

    event_counts["preflight_count"] += 1
    inject_failure("requirement")
    inject_failure("risk")
    inject_failure("testcase")
    inject_failure("normalizer")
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
        event_counts["deterministic_normalization_count"] = 1
        _assert_no_new_temporary_python(root, python_baseline)
    except NormalizationError as exc:
        issues = exc.issues
        stages.append(_record(
            "preflight",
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
            "preflight",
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
    try:
        inject_failure("markdown")
        report_text = render_analysis_report(models, read_rule_version(root))
        outline = render_testcase_outline(models.testcase)
        event_counts["markdown_parse_count"] += 1
        markdown_text = render_xmind_markdown(outline)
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
            "preflight",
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
    stages.append(_record("build_and_render", started, "passed", model_write_count=0))

    started = time.perf_counter()
    inject_failure("preflight")
    _assert_no_new_temporary_python(root, python_baseline)
    issues, outline = preflight_models_and_rendering(
        root, models, report_text, markdown_text, outline
    )
    if issues or outline is None:
        stages.append(_record(
            "preflight", started, "failed", error_count=len(issues), errors=issues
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
        )
    stages.append(_record(
        "preflight", started, "passed", error_count=0, markdown_parse_count=1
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
        if not keep_workdir:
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
    try:
        started = time.perf_counter()
        for staged_path, relative in staged_evidence:
            target = root / Path(relative)
            atomic_write_text(target, staged_path.read_text(encoding="utf-8"))
            published.append(target)
        atomic_write_json(paths["requirement"], models.requirement)
        if archive:
            published.append(paths["requirement"])
        event_counts["requirement_model_write_count"] += 1
        if models.diff is not None:
            atomic_write_json(paths["diff"], models.diff)
            if archive:
                published.append(paths["diff"])
        atomic_write_json(paths["risk"], models.risk)
        if archive:
            published.append(paths["risk"])
        event_counts["risk_matrix_write_count"] += 1
        atomic_write_json(paths["testcase"], models.testcase)
        if archive:
            published.append(paths["testcase"])
        event_counts["testcase_model_write_count"] += 1
        atomic_write_text(paths["report"], report_text)
        published.append(paths["report"])
        event_counts["analysis_report_write_count"] += 1
        atomic_write_text(paths["traceability"], render_evidence_traceability(models))
        published.append(paths["traceability"])
        event_counts["evidence_traceability_write_count"] += 1
        atomic_write_text(paths["markdown"], markdown_text)
        published.append(paths["markdown"])
        event_counts["markdown_write_count"] += 1
        staged_xmind = work_dir / paths["xmind"].name
        inject_failure("xmind")
        convert_outline(paths["markdown"], outline, staged_xmind)
        event_counts["xmind_generation_count"] += 1
        staged_xmind.replace(paths["xmind"])
        published.append(paths["xmind"])
        _assert_no_new_temporary_python(root, python_baseline)

        if archive:
            assert index_path is not None
            inject_failure("formal_manifest")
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
            event_counts["manifest_generation_count"] += 1
            _, manifest_errors = validate_manifest_file(
                paths["manifest"], xmind_outline=outline
            )
            if manifest_errors:
                raise BuildFailure("Manifest 构建后复验失败：" + "；".join(manifest_errors))
            inject_failure("formal_index_audit")
            update_index(index_path, paths["manifest"])
            index_updated = True
            event_counts["index_update_count"] += 1
        stages.append(_record(
            "publish", started, "passed",
            model_write_count=3 + int(models.diff is not None),
            source_model_write_count=3 + int(models.diff is not None),
            source_model_patch_count=0,
            builder_internal_patch_count=0,
            formal_artifact_patch_count=0,
            deterministic_normalization_count=len(models.normalization_log),
            evidence_snapshot_write_count=len(staged_evidence),
            markdown_file_write_count=1,
            json_patch_count=0,
            temporary_python_script_count=0,
            historical_testcase_read_count=0,
            normalization_action_count=len(models.normalization_log),
            normalization_log=list(models.normalization_log),
        ))

        validation_errors: list[str] = []
        validation_records: list[dict[str, Any]] = []
        started = time.perf_counter()
        event_counts["validate_task_count"] += 1
        inject_failure("validate_task")
        if archive:
            assert index_path is not None
            assert audit_path is not None
            validation_errors = formal_validator(
                paths["manifest"], index_path, [], validation_records, outline
            )
        else:
            validation_errors = formal_validator(
                None,
                None,
                [],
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
        stages.append(_record(
            "validate_task",
            started,
            "failed" if validation_errors else "passed",
            run_count=1,
            error_count=len(validation_errors),
            errors=validation_errors,
            details=validation_records,
        ))
        if validation_errors:
            raise BuildFailure(
                f"{'正式' if archive else 'Local'} validate_task 失败："
                + "；".join(validation_errors)
            )
        final_core_files = [
            paths["report"], paths["markdown"], paths["xmind"],
            paths["traceability"], paths["generation_report"],
        ]
        generation_report = _render_generation_report(
            models, stages=stages, output_files=final_core_files
        )
        atomic_write_text(paths["generation_report"], generation_report)
        published.append(paths["generation_report"])
        event_counts["generation_report_write_count"] += 1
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
            event_counts["pipeline_audit_run_count"] += 1
            event_counts["created_files"] = [
                _relative(root, path) for path in published if path.is_file()
            ]
            event_counts["total_duration_ms"] = round(
                (time.perf_counter() - pipeline_started) * 1000
            )
            _write_pipeline_audit(
                audit_path, root, paths["manifest"], stages, "passed", invocation
            )
            published.append(audit_path)
        _validate_output_profile(output_dir, profile, paths)
        _assert_no_new_temporary_python(root, python_baseline)
        event_counts["created_files"] = [
            _relative(root, path) for path in published if path.is_file()
        ]
        event_counts["total_duration_ms"] = round(
            (time.perf_counter() - pipeline_started) * 1000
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
            "workdir": str(work_dir) if keep_workdir else None,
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
            if output_dir.exists() and not any(output_dir.iterdir()):
                output_dir.rmdir()
        except OSError:
            pass
        if not any(item.get("status") == "failed" for item in stages):
            stages.append(_record(
                "publish", started, "failed", error_count=1, errors=[str(exc)]
            ))
        event_counts["created_files"] = []
        event_counts["total_duration_ms"] = round(
            (time.perf_counter() - pipeline_started) * 1000
        )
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
        if not keep_workdir:
            _cleanup_workdir(root, work_dir)


def re_safe_slug(value: str) -> str:
    result = "".join(
        character.lower() if character.isalnum() else "-"
        for character in value
    )
    return "-".join(part for part in result.split("-") if part) or "qa-artifact"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="从 Requirement/Risk/Testcase 单一模型链一次构建 QA 测试用例；默认不归档"
    )
    parser.add_argument("--requirement", required=True, type=Path)
    parser.add_argument("--diff", type=Path)
    parser.add_argument("--risk", required=True, type=Path)
    parser.add_argument("--testcase", required=True, type=Path)
    parser.add_argument("--coverage-plan", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--artifact-id",
        help="可选；默认使用输出目录名，普通用户无需提供",
    )
    parser.add_argument(
        "--source-id",
        action="append",
        help="可选；默认按当前 source-file 顺序自动生成",
    )
    parser.add_argument("--source-type", default="requirement")
    parser.add_argument("--source-file", action="append", required=True, type=Path)
    parser.add_argument("--relation", choices=("新增", "补充", "替代", "废弃"), default="新增")
    parser.add_argument("--supersedes")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--generated-at")
    parser.add_argument(
        "--profile",
        choices=(PROFILE_LOCAL, PROFILE_FORMAL),
        help="默认 local；只有明确归档请求才使用 formal",
    )
    parser.add_argument(
        "--request-text",
        help="可选原始请求文本；未显式 --profile 时仅按明确归档词路由",
    )
    parser.add_argument(
        "--archive",
        action="store_true",
        help="兼容参数，等价于 --profile formal",
    )
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    try:
        explicit_profile = args.profile or (PROFILE_FORMAL if args.archive else None)
        profile = resolve_profile(args.request_text, explicit_profile)
        result = build_artifacts(
            root,
            requirement_path=args.requirement,
            diff_path=args.diff,
            risk_path=args.risk,
            testcase_path=args.testcase,
            coverage_plan_path=args.coverage_plan,
            output_dir=args.output_dir,
            artifact_id=args.artifact_id or args.output_dir.name,
            source_id=args.source_id,
            source_type=args.source_type,
            source_files=args.source_file,
            relation=args.relation,
            supersedes=args.supersedes,
            index_path=args.index,
            audit_path=args.audit,
            generated_at=args.generated_at,
            profile=profile,
        )
    except BuildFailure as exc:
        payload = {
            "status": "failed",
            "message": str(exc),
            **summarize_issues(exc.issues),
            "audit_path": str(exc.audit_path) if exc.audit_path else None,
            "diagnostic_path": str(exc.diagnostic_path) if exc.diagnostic_path else None,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({
            "status": "failed",
            "message": str(exc),
            "errors": [],
        }, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
