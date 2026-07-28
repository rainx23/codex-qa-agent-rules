#!/usr/bin/env python3
"""Normalize semantic QA drafts and bind repository-backed Evidence deterministically."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Iterable

from file_hash_utils import stable_file_content_hash
from qa_contracts import compute_core_deduplication_key, confirmation_question_hash
from qa_validation import SHARED_ENTRY_SCOPE_TITLE


FIELD_ALIASES: dict[tuple[str, str], dict[str, str]] = {
    ("requirement", "facts"): {"fact_category": "category"},
    ("requirement", "acceptance_criteria"): {
        "description": "statement",
        "related_fact_ids": "fact_ids",
    },
}
UNSUPPORTED_RISK_FIELDS = ("risk_description", "risk_implication", "risk_category")
DATA_VALIDATION_ALIASES = {"yes": "required", "no": "not_required"}
FUZZY_EXPECTATIONS = ("正常", "正确", "无异常", "符合预期")


class NormalizationError(ValueError):
    def __init__(self, issues: list[dict[str, str]]):
        super().__init__("QA semantic model normalization failed")
        self.issues = issues


def _issue(pointer: str, code: str, message: str) -> dict[str, str]:
    return {
        "artifact": "models",
        "json_pointer": pointer,
        "error_code": code,
        "message": message,
    }


_UNSET = object()


def _value_hash(value: Any) -> str | None:
    if value is _UNSET:
        return None
    payload = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _record(
    log: list[dict[str, Any]],
    pointer: str,
    action: str,
    *,
    before: Any = _UNSET,
    after: Any = _UNSET,
) -> None:
    artifact = pointer.strip("/").split("/", 1)[0] or "models"
    log.append({
        "action_type": "deterministic_normalization",
        "stage": "normalize_source_models",
        "artifact": artifact,
        "json_pointer": pointer,
        "reason": action,
        "action": action,
        "before_hash": _value_hash(before),
        "after_hash": _value_hash(after),
    })


def _apply_alias(
    item: dict[str, Any],
    old: str,
    new: str,
    pointer: str,
    log: list[dict[str, str]],
    issues: list[dict[str, str]],
) -> None:
    if old not in item:
        return
    if new in item and item[new] != item[old]:
        issues.append(_issue(
            pointer,
            "NORMALIZATION_FIELD_CONFLICT",
            f"{old} 与 {new} 同时存在且值不一致",
        ))
        return
    before = copy.deepcopy(item)
    item[new] = item.pop(old)
    _record(log, pointer, f"{old} -> {new}", before=before, after=item)


def _safe_relative_path(root: Path, value: str) -> Path | None:
    if Path(value).is_absolute() or PurePosixPath(value).is_absolute():
        return None
    windows = PureWindowsPath(value)
    if windows.is_absolute() or windows.drive or ".." in Path(value).parts:
        return None
    resolved = (root / value).resolve()
    if resolved != root and root not in resolved.parents:
        return None
    return resolved


def _captured_at(value: Any, fallback: str | None) -> str | None:
    for candidate in (value, fallback):
        if not isinstance(candidate, str) or not candidate.strip():
            continue
        text = candidate.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", text):
            return text
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        except ValueError:
            continue
    return None


def _find_excerpt(lines: list[str], excerpt: str) -> tuple[int, int] | None:
    expected = excerpt.replace("\r\n", "\n").replace("\r", "\n").removeprefix("\ufeff")
    wanted = expected.splitlines()
    if not wanted:
        return None
    matches = [
        (index + 1, index + len(wanted))
        for index in range(0, len(lines) - len(wanted) + 1)
        if lines[index:index + len(wanted)] == wanted
    ]
    return matches[0] if len(matches) == 1 else None


def _build_source_registry(
    requirement: dict[str, Any],
    *,
    root: Path,
    source_files: list[str],
    source_ids: list[str] | None,
    generated_at: str | None,
    output_dir: Path | None,
    profile: str,
    issues: list[dict[str, str]],
) -> list[dict[str, Any]]:
    ids = list(source_ids or requirement.get("source_ids") or [])
    if not ids and len(source_files) == 1:
        ids = ["SOURCE-001"]
    if len(ids) != len(source_files) or len(set(ids)) != len(ids):
        issues.append(_issue(
            "/requirement/source_registry",
            "SOURCE_REGISTRY_MISMATCH",
            "source_id 必须与本次调用的 source_file 一一对应且不重复",
        ))
        return []
    registry: list[dict[str, Any]] = []
    output_dir = output_dir.resolve() if output_dir is not None else None
    captured_at = _captured_at(
        generated_at, datetime.now().astimezone().isoformat(timespec="seconds")
    )
    for index, (source_id, source_file) in enumerate(zip(ids, source_files)):
        resolved = _safe_relative_path(root, source_file)
        inside_output = (
            resolved is not None
            and output_dir is not None
            and (resolved == output_dir or output_dir in resolved.parents)
        )
        if inside_output:
            issues.append(_issue(
                f"/requirement/source_registry/{index}",
                "SOURCE_MODEL_INSIDE_OUTPUT_DIR",
                f"输出目录中的文件不得登记为原始输入：{source_file}",
            ))
            continue
        if (
            resolved is None
            or not resolved.is_file()
            or PurePosixPath(source_file).parts[:1] == ("testcases",)
        ):
            issues.append(_issue(
                f"/requirement/source_registry/{index}",
                "SOURCE_NOT_IN_CURRENT_INVOCATION",
                f"source_file 不是本次调用允许的真实输入：{source_file}",
            ))
            continue
        relative = resolved.relative_to(root).as_posix()
        entry: dict[str, Any] = {
            "source_id": str(source_id),
            "source_path": relative,
            "content_hash": stable_file_content_hash(resolved),
            "source_record_id": relative,
        }
        if captured_at is not None:
            entry["captured_at"] = captured_at
            entry["captured_timezone"] = "Asia/Shanghai"
        registry.append(entry)
    requirement["source_ids"] = ids
    requirement["source_registry"] = registry
    return registry


def _bind_evidence(
    reference: dict[str, Any],
    *,
    root: Path,
    source_registry: list[dict[str, Any]],
    generated_at: str | None,
    pointer: str,
    log: list[dict[str, str]],
    issues: list[dict[str, str]],
) -> dict[str, Any]:
    result = copy.deepcopy(reference)
    storage = result.get("storage_type")
    source_type = result.get("source_type")
    if storage not in {"file", "snapshot"}:
        before_storage = storage
        storage = "snapshot" if source_type in {
            "user_confirmation", "pasted_text", "chat_snapshot"
        } else "file"
        result["storage_type"] = storage
        _record(
            log, pointer, f"storage_type={storage}",
            before=before_storage, after=storage,
        )
    field = "source_path" if storage == "file" else "snapshot_path"
    other = "snapshot_path" if storage == "file" else "source_path"
    path_value = result.get(field)
    source_id = result.get("source_id")
    registry_by_id = {item["source_id"]: item for item in source_registry}
    if source_id is not None and source_id not in registry_by_id:
        issues.append(_issue(
            pointer,
            "SOURCE_NOT_IN_CURRENT_INVOCATION",
            f"Evidence source_id 未在本轮登记：{source_id}",
        ))
        return result
    registry_candidates = (
        [registry_by_id[source_id]]
        if source_id in registry_by_id
        else [
            item for item in source_registry
            if path_value in {item.get("source_path"), item.get("snapshot_path")}
        ]
    )
    if not registry_candidates and len(source_registry) == 1:
        registry_candidates = source_registry
    if len(registry_candidates) != 1:
        issues.append(_issue(
            pointer,
            "EVIDENCE_SOURCE_UNRESOLVED",
            "Evidence 必须通过 source_id 或唯一源路径绑定 Source Registry",
        ))
        return result
    registry_entry = registry_candidates[0]
    candidates = [
        str(registry_entry.get("snapshot_path") or registry_entry["source_path"])
    ]
    resolved: Path | None = None
    relative: str | None = None
    for candidate in dict.fromkeys(candidates):
        path = _safe_relative_path(root, candidate)
        if path is not None and path.is_file():
            resolved = path
            relative = path.relative_to(root).as_posix()
            break
    if resolved is None or relative is None:
        issues.append(_issue(pointer, "EVIDENCE_SOURCE_UNRESOLVED", "无法绑定仓库内真实 Evidence 文件"))
        return result
    actual_hash = stable_file_content_hash(resolved)
    supplied_hash = result.get("content_hash")
    if supplied_hash not in {None, "", actual_hash}:
        issues.append(_issue(
            pointer,
            "SOURCE_CONTENT_MISMATCH",
            f"Evidence content_hash 与当前源不一致：{relative}",
        ))
        return result
    result["source_id"] = registry_entry["source_id"]
    result[field] = relative
    result[other] = None
    try:
        text = resolved.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        issues.append(_issue(pointer, "EVIDENCE_SOURCE_NOT_UTF8", f"{relative} 不是 UTF-8 文本"))
        return result
    lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    start, end = result.get("line_start"), result.get("line_end")
    if not (
        isinstance(start, int) and not isinstance(start, bool)
        and isinstance(end, int) and not isinstance(end, bool)
        and 1 <= start <= end <= len(lines)
    ):
        found = _find_excerpt(lines, str(result.get("excerpt", "")))
        if found is None:
            issues.append(_issue(
                pointer,
                "EVIDENCE_LINE_RANGE_UNRESOLVED",
                f"无法从 {relative} 唯一定位 Evidence 物理行",
            ))
            return result
        start, end = found
    result["line_start"] = start
    result["line_end"] = end
    result["excerpt"] = "\n".join(lines[start - 1:end])
    result["content_hash"] = actual_hash
    result["captured_at"] = _captured_at(
        result.get("captured_at"), registry_entry.get("captured_at") or generated_at
    )
    if result["captured_at"] is None:
        issues.append(_issue(pointer, "EVIDENCE_CAPTURE_TIME_MISSING", "captured_at 无法规范化"))
    result["captured_timezone"] = result.get("captured_timezone") or "Asia/Shanghai"
    result["evidence_status"] = result.get("evidence_status") or "current"
    result["commit_sha"] = result.get("commit_sha")
    record_id = result.get("source_record_id")
    if source_type == "user_confirmation" and not re.match(
        r"^(?:chat|snapshot):", str(record_id or "")
    ):
        result["source_record_id"] = f"snapshot:{record_id or relative}"
    elif not isinstance(record_id, str) or not record_id.strip():
        result["source_record_id"] = relative
    _record(
        log,
        pointer,
        f"bound Evidence -> {relative}:{start}-{end}",
        before=reference,
        after=result,
    )
    return result


def _normalize_evidence_tree(
    value: Any,
    *,
    root: Path,
    source_registry: list[dict[str, Any]],
    generated_at: str | None,
    pointer: str,
    log: list[dict[str, str]],
    issues: list[dict[str, str]],
) -> None:
    if isinstance(value, dict):
        for key, child in list(value.items()):
            child_pointer = f"{pointer}/{key}"
            if key in {
                "evidence_references", "resolution_evidence_references",
                "merge_evidence_references", "decision_evidence_references",
                "decision_evidence",
                "scope_evidence_references",
            } and isinstance(child, list):
                value[key] = [
                    _bind_evidence(
                        item,
                        root=root,
                        source_registry=source_registry,
                        generated_at=generated_at,
                        pointer=f"{child_pointer}/{index}",
                        log=log,
                        issues=issues,
                    ) if isinstance(item, dict) else item
                    for index, item in enumerate(child)
                ]
            else:
                _normalize_evidence_tree(
                    child,
                    root=root,
                    source_registry=source_registry,
                    generated_at=generated_at,
                    pointer=child_pointer,
                    log=log,
                    issues=issues,
                )
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _normalize_evidence_tree(
                child,
                root=root,
                source_registry=source_registry,
                generated_at=generated_at,
                pointer=f"{pointer}/{index}",
                log=log,
                issues=issues,
            )


def _normalize_evidence_aliases(
    value: Any,
    *,
    pointer: str,
    log: list[dict[str, Any]],
    issues: list[dict[str, str]],
) -> None:
    if isinstance(value, dict):
        old = "decision_evidence_references"
        new = "decision_evidence"
        if old in value:
            if new in value and value[new] != value[old]:
                issues.append(_issue(
                    pointer, "NORMALIZATION_FIELD_CONFLICT",
                    f"{old} 与 {new} 同时存在且值不一致",
                ))
            elif new not in value:
                before = copy.deepcopy(value)
                value[new] = value.pop(old)
                _record(log, pointer, f"{old} -> {new}", before=before, after=value)
        for key, child in value.items():
            _normalize_evidence_aliases(
                child, pointer=f"{pointer}/{key}", log=log, issues=issues
            )
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _normalize_evidence_aliases(
                child, pointer=f"{pointer}/{index}", log=log, issues=issues
            )


def _bind_confirmation_questions(
    requirement: dict[str, Any],
    registry: list[dict[str, Any]],
) -> None:
    namespace = ",".join(item["source_id"] for item in registry)
    source_hash = registry[0]["content_hash"] if registry else ""
    for point in requirement.get("confirmation_points", []):
        if not isinstance(point, dict):
            continue
        point["source_namespace"] = namespace
        point["requirement_source_hash"] = source_hash
        point["question_hash"] = confirmation_question_hash(
            namespace,
            str(point.get("confirmation_id", "")),
            source_hash,
            str(point.get("question", "")),
        )
        for field in ("decision_evidence", "resolution_evidence_references"):
            for reference in point.get(field, []):
                if isinstance(reference, dict):
                    reference["confirmation_id"] = point.get("confirmation_id")
                    reference["question_hash"] = point["question_hash"]


def _unique_evidence(values: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    identities: set[tuple[Any, ...]] = set()
    for value in values:
        identity = (
            value.get("source_path"), value.get("snapshot_path"),
            value.get("line_start"), value.get("line_end"),
            value.get("content_hash"), value.get("excerpt"),
        )
        if identity not in identities:
            identities.add(identity)
            result.append(copy.deepcopy(value))
    return result


def _derive_shared_entry_scope(
    testcase: dict[str, Any],
    cases: list[dict[str, Any]],
    log: list[dict[str, Any]],
) -> None:
    """Collapse one unambiguous, identical six-plus entry set into the shared scope."""

    if isinstance(testcase.get("shared_entry_scope"), dict):
        return
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for case in cases:
        branches = case.get("entry_branches")
        if not isinstance(branches, list) or len(branches) < 6:
            continue
        names = tuple(
            str(branch.get("entry_name", "")).strip()
            for branch in branches if isinstance(branch, dict)
        )
        if len(names) != len(branches) or any(not name for name in names):
            continue
        if len(names) != len(set(names)):
            continue
        first_steps = branches[0].get("steps", [])
        first_expected = branches[0].get("expected_results", [])
        if any(
            branch.get("steps", []) != first_steps
            or branch.get("expected_results", []) != first_expected
            for branch in branches[1:]
        ):
            continue
        groups.setdefault(names, []).append(case)
    eligible = [
        (names, linked_cases)
        for names, linked_cases in groups.items()
        if linked_cases
    ]
    if len(eligible) != 1:
        return
    names, linked_cases = eligible[0]
    scope_id = "SCOPE-001"
    before = copy.deepcopy({
        "cases": linked_cases,
        "shared_entry_scope": testcase.get("shared_entry_scope"),
    })
    testcase["shared_entry_scope"] = {
        "scope_id": scope_id,
        "scope_title": SHARED_ENTRY_SCOPE_TITLE,
        "applies_to_tc_ids": [str(case.get("tc_id")) for case in linked_cases],
        "groups": [{
            "group_id": f"{scope_id}-G001",
            "group_name": "全部业务入口",
            "applies_to_tc_ids": [str(case.get("tc_id")) for case in linked_cases],
            "subgroups": [{
                "subgroup_name": "共享入口",
                "entries": [{"entry_name": name} for name in names],
            }],
        }],
    }
    for case in linked_cases:
        branches = case.pop("entry_branches")
        case["shared_entry_scope_id"] = scope_id
        case["shared_scope_group_id"] = f"{scope_id}-G001"
        case["steps"] = copy.deepcopy(branches[0].get("steps", []))
        case["expected_results"] = copy.deepcopy(
            branches[0].get("expected_results", [])
        )
    _record(
        log,
        "/testcase/shared_entry_scope",
        "derived shared scope from identical real entry sets used by multiple TCs",
        before=before,
        after={
            "cases": linked_cases,
            "shared_entry_scope": testcase["shared_entry_scope"],
        },
    )


def _normalize_shared_scope_bindings(
    testcase: dict[str, Any],
    cases: list[dict[str, Any]],
    log: list[dict[str, Any]],
) -> None:
    scope = testcase.get("shared_entry_scope")
    if not isinstance(scope, dict):
        return
    scope_id = str(scope.get("scope_id", "SCOPE-001"))
    linked = [
        case for case in cases if str(case.get("shared_entry_scope_id", "")) == scope_id
    ]
    groups = [group for group in scope.get("groups", []) if isinstance(group, dict)]
    for index, group in enumerate(groups, 1):
        group.setdefault("group_id", f"{scope_id}-G{index:03d}")
    if len(groups) == 1:
        group = groups[0]
        tc_ids = [str(case.get("tc_id")) for case in linked]
        group.setdefault("applies_to_tc_ids", tc_ids)
        for case in linked:
            case.setdefault("shared_scope_group_id", group["group_id"])
    _record(
        log,
        "/testcase/shared_entry_scope",
        "bound shared scope groups to testcase ids",
        after=scope,
    )


def normalize_source_models(
    requirement_source: dict[str, Any],
    risk_source: dict[str, Any],
    testcase_source: dict[str, Any],
    *,
    root: Path | None = None,
    source_files: list[str] | None = None,
    source_ids: list[str] | None = None,
    generated_at: str | None = None,
    output_dir: Path | None = None,
    profile: str = "local",
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Return normalized drafts, or fail before Schema validation on unsafe mappings."""

    requirement = copy.deepcopy(requirement_source)
    risk = copy.deepcopy(risk_source)
    testcase = copy.deepcopy(testcase_source)
    log: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []
    for collection, aliases in (
        ("facts", FIELD_ALIASES[("requirement", "facts")]),
        ("acceptance_criteria", FIELD_ALIASES[("requirement", "acceptance_criteria")]),
    ):
        for index, item in enumerate(requirement.get(collection, [])):
            if not isinstance(item, dict):
                continue
            pointer = f"/requirement/{collection}/{index}"
            for old, new in aliases.items():
                _apply_alias(item, old, new, pointer, log, issues)
    for index, item in enumerate(requirement.get("acceptance_criteria", [])):
        if isinstance(item, dict) and "test_priority" in item:
            before = copy.deepcopy(item)
            item.pop("test_priority")
            _record(
                log,
                f"/requirement/acceptance_criteria/{index}",
                "removed legacy test_priority",
                before=before,
                after=item,
            )
    value = requirement.get("data_validation_required")
    if value in DATA_VALIDATION_ALIASES:
        requirement["data_validation_required"] = DATA_VALIDATION_ALIASES[str(value)]
        _record(
            log,
            "/requirement/data_validation_required",
            f"{value} -> {requirement['data_validation_required']}",
            before=value,
            after=requirement["data_validation_required"],
        )

    for index, item in enumerate(risk.get("risk_items", [])):
        if not isinstance(item, dict):
            continue
        unsupported = [field for field in UNSUPPORTED_RISK_FIELDS if field in item]
        if unsupported:
            issues.append(_issue(
                f"/risk/risk_items/{index}",
                "UNSUPPORTED_RISK_SEMANTIC_FIELDS",
                "旧 Risk 字段没有无歧义映射，必须按当前模板重新生成业务语义："
                + ", ".join(unsupported),
            ))

    if root is not None:
        root = root.resolve()
        invocation_sources = list(source_files or [])
        registry = (
            _build_source_registry(
                requirement,
                root=root,
                source_files=invocation_sources,
                source_ids=source_ids,
                generated_at=generated_at,
                output_dir=output_dir,
                profile=profile,
                issues=issues,
            )
            if invocation_sources
            else []
        )
        for model, name in (
            (requirement, "requirement"), (risk, "risk"), (testcase, "testcase")
        ):
            _normalize_evidence_aliases(
                model, pointer=f"/{name}", log=log, issues=issues
            )
            if registry:
                _normalize_evidence_tree(
                    model,
                    root=root,
                    source_registry=registry,
                    generated_at=generated_at,
                    pointer=f"/{name}",
                    log=log,
                    issues=issues,
                )
        if registry:
            _bind_confirmation_questions(requirement, registry)

    criteria = {
        item.get("criterion_id"): item for item in requirement.get("acceptance_criteria", [])
        if isinstance(item, dict)
    }
    facts = {
        item.get("fact_id"): item for item in requirement.get("facts", [])
        if isinstance(item, dict)
    }
    risk_items = [
        item for item in risk.get("risk_items", []) if isinstance(item, dict)
    ]
    for fact_id, item in facts.items():
        references = item.get("evidence_references", [])
        if "source_reference" not in item and references:
            reference = references[0]
            path = reference.get("source_path") or reference.get("snapshot_path")
            item["source_reference"] = (
                f"{path}:{reference.get('line_start')}-{reference.get('line_end')}"
            )
            _record(
                log, f"/requirement/facts/{fact_id}", "derived source_reference",
                before=None, after=item["source_reference"],
            )
        if "confidence" not in item and item.get("category") == "confirmed" and references and all(
            reference.get("evidence_status") == "current" for reference in references
        ):
            item["confidence"] = "high"
            _record(
                log,
                f"/requirement/facts/{fact_id}",
                "derived confidence=high from current direct Evidence",
                before=None,
                after="high",
            )
        if "affects_core_expectation" not in item:
            item["affects_core_expectation"] = any(
                fact_id in criterion.get("fact_ids", []) for criterion in criteria.values()
            ) or any(fact_id in risk_item.get("fact_ids", []) for risk_item in risk_items)
            _record(
                log,
                f"/requirement/facts/{fact_id}",
                "derived affects_core_expectation",
                before=None,
                after=item["affects_core_expectation"],
            )

    for criterion_id, criterion in criteria.items():
        before = copy.deepcopy(criterion)
        fact_ids = criterion.get("fact_ids", [])
        criterion["risk_ids"] = [
            str(item.get("risk_id")) for item in risk_items
            if criterion_id in item.get("requirement_ids", [])
        ]
        criterion["evidence_references"] = _unique_evidence(
            reference
            for fact_id in fact_ids
            for reference in facts.get(fact_id, {}).get("evidence_references", [])
            if isinstance(reference, dict)
        )
        _record(
            log,
            f"/requirement/acceptance_criteria/{criterion_id}",
            "derived risk_ids and Evidence from Facts",
            before=before,
            after=criterion,
        )

    for index, item in enumerate(risk_items):
        if item.get("evidence_state") == "已确认":
            unconfirmed = [
                fact_id for fact_id in item.get("fact_ids", [])
                if facts.get(fact_id, {}).get("category") != "confirmed"
            ]
            if unconfirmed:
                issues.append(_issue(
                    f"/risk/risk_items/{index}/fact_ids",
                    "CONFIRMED_RISK_USES_UNCONFIRMED_FACT",
                    f"已确认 Risk 引用未确认 Fact：{unconfirmed}",
                ))
        item.setdefault("change_ids", [])
        item["evidence_references"] = _unique_evidence(
            reference
            for fact_id in item.get("fact_ids", [])
            for reference in facts.get(fact_id, {}).get("evidence_references", [])
            if isinstance(reference, dict)
        )
    requirement["risks"] = [{
        "risk_id": item.get("risk_id"),
        "statement": item.get("risk_title") or item.get("core_assertion"),
        "test_priority": item.get("test_priority"),
        "evidence_state": item.get("evidence_state"),
        "evidence_references": copy.deepcopy(item.get("evidence_references", [])),
    } for item in risk_items]

    risk_by_id = {item.get("risk_id"): item for item in risk_items}
    cases = [
        item for item in testcase.get("cases", []) if isinstance(item, dict)
    ]
    _derive_shared_entry_scope(testcase, cases, log)
    for index, case in enumerate(cases):
        pointer = f"/testcase/cases/{index}"
        case.setdefault("secondary_dimensions", [])
        case.setdefault("change_ids", [])
        case.setdefault("historical_defect_ids", [])
        branches = case.get("entry_branches")
        if branches == []:
            before = copy.deepcopy(case)
            case.pop("entry_branches")
            _record(
                log, pointer, "removed empty entry_branches",
                before=before, after=case,
            )
            branches = None
        elif isinstance(branches, list) and len(branches) == 1:
            before = copy.deepcopy(case)
            branch = branches[0]
            case["common_entry"] = case.get("common_entry") or branch.get("entry_name")
            case["steps"] = copy.deepcopy(branch.get("steps", []))
            case["expected_results"] = copy.deepcopy(branch.get("expected_results", []))
            case.pop("entry_branches")
            _record(
                log, pointer, "collapsed one real branch to single-entry mode",
                before=before, after=case,
            )
            branches = None
        linked_risks = [
            risk_by_id[risk_id] for risk_id in case.get("risk_ids", [])
            if risk_id in risk_by_id
        ]
        if "common_entry" not in case:
            entries = list(dict.fromkeys(
                entry
                for item in linked_risks
                for entry in item.get("business_entries", [])
                if isinstance(entry, str) and entry
            ))
            case["common_entry"] = entries[0] if len(entries) == 1 else None
        case.setdefault("module_level_1", None)
        case.setdefault("module_level_2", None)
        if not case.get("common_entry") and not case.get("shared_entry_scope_id") and not (
            case.get("module_level_1") and case.get("module_level_2")
        ):
            issues.append(_issue(
                pointer,
                "TESTCASE_NAVIGATION_SEMANTICS_MISSING",
                "无法可靠派生 common_entry 或两级模块，请按模板提供真实入口语义",
            ))
        if "deduplication_key" not in case:
            merge_keys = [
                str(item.get("merge_key")) for item in linked_risks if item.get("merge_key")
            ]
            if merge_keys:
                case["deduplication_key"] = "|".join(dict.fromkeys(merge_keys))
                _record(
                    log,
                    pointer,
                    "derived deduplication_key from Risk merge_key",
                    before=None,
                    after=case["deduplication_key"],
                )
        if isinstance(case.get("core_deduplication_factors"), dict):
            case["core_deduplication_key"] = compute_core_deduplication_key(
                case["core_deduplication_factors"]
            )
        for expected_index, expected in enumerate(case.get("expected_results", [])):
            if str(expected).strip() in FUZZY_EXPECTATIONS:
                issues.append(_issue(
                    f"{pointer}/expected_results/{expected_index}",
                    "FUZZY_EXPECTED_RESULT",
                    f"预期必须改为可观察断言，禁止使用：{expected}",
                ))
        for branch_index, branch in enumerate(case.get("entry_branches", [])):
            for expected_index, expected in enumerate(branch.get("expected_results", [])):
                if str(expected).strip() in FUZZY_EXPECTATIONS:
                    issues.append(_issue(
                        f"{pointer}/entry_branches/{branch_index}/expected_results/{expected_index}",
                        "FUZZY_EXPECTED_RESULT",
                        f"预期必须改为可观察断言，禁止使用：{expected}",
                    ))
    _normalize_shared_scope_bindings(testcase, cases, log)
    shared_scope = testcase.get("shared_entry_scope")
    if isinstance(shared_scope, dict):
        before_title = shared_scope.get("scope_title")
        shared_scope["scope_title"] = SHARED_ENTRY_SCOPE_TITLE
        _record(
            log,
            "/testcase/shared_entry_scope/scope_title",
            "injected fixed scope title",
            before=before_title,
            after=SHARED_ENTRY_SCOPE_TITLE,
        )

    risk_ids_by_dimension: dict[str, list[str]] = {}
    testcase_ids_by_dimension: dict[str, list[str]] = {}
    for case in cases:
        dimension = str(case.get("dimension"))
        testcase_ids_by_dimension.setdefault(dimension, []).append(str(case.get("tc_id")))
        risk_ids_by_dimension.setdefault(dimension, []).extend(
            str(value) for value in case.get("risk_ids", [])
        )
    for assessment in requirement.get("test_dimension_assessment", []):
        if not isinstance(assessment, dict):
            continue
        dimension = str(assessment.get("dimension"))
        assessment["risk_ids"] = list(dict.fromkeys(risk_ids_by_dimension.get(dimension, assessment.get("risk_ids", []))))
        assessment["testcase_ids"] = list(dict.fromkeys(testcase_ids_by_dimension.get(dimension, [])))
        assessment.setdefault("confirmation_ids", [])
        assessment.setdefault("fact_ids", list(dict.fromkeys(
            fact_id
            for risk_id in assessment["risk_ids"]
            for fact_id in risk_by_id.get(risk_id, {}).get("fact_ids", [])
        )))
        assessment["evidence_references"] = _unique_evidence(
            reference
            for fact_id in assessment.get("fact_ids", [])
            for reference in facts.get(fact_id, {}).get("evidence_references", [])
            if isinstance(reference, dict)
        )
    applicability = requirement.get("condition_matrix_applicability")
    if isinstance(applicability, dict):
        applicability.setdefault("dimension_ids", [])
        applicability.setdefault("evidence_references", _unique_evidence(
            reference
            for fact in facts.values()
            for reference in fact.get("evidence_references", [])
            if isinstance(reference, dict)
        ))

    if issues:
        raise NormalizationError(issues)
    return requirement, risk, testcase, log
