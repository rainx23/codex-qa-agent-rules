#!/usr/bin/env python3
"""Deterministic, single-source builders for formal QA artifacts."""

from __future__ import annotations

import copy
import json
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from qa_contracts import (
    DIMENSIONS,
    PROFILE_FORMAL,
    PROFILE_LOCAL,
    SHARED_ENTRY_SCOPE_MIN_ENTRIES,
    SCHEMA_VERSION,
    manifest_schema,
    read_rule_version,
    stable_source_hash,
    summarize_confirmations,
    validate_schema_shape,
    build_step_expectation_groups,
)
from qa_model_normalizer import normalize_source_models
from qa_validation import (
    SHARED_ENTRY_SCOPE_TITLE,
    Outline,
    canonicalize_expected_result,
    deduplicate_issues,
    make_issue,
    model_issues_from_messages,
    shared_entry_scope_details,
    shared_entry_scope_render_projection,
    testcase_details,
    validate_expected_results_consistency,
    validate_markdown_text,
    validate_traceability_mapping,
)
from validate_models import validate_loaded_models


SOURCE_LABELS = {
    "requirement": "需求原文",
    "pasted_text": "需求原文",
    "markdown": "Markdown 文件",
    "user_confirmation": "用户补充",
    "zentao_section_3": "禅道第三部分",
    "acceptance_criteria": "验收标准",
    "formal_change_record": "正式变更记录",
    "diff": "Diff",
    "code_context": "代码上下文",
    "screenshot": "截图",
    "api_document": "接口说明",
    "sql_definition": "SQL 口径",
    "historical_defect": "历史缺陷",
}


@dataclass(frozen=True)
class BuiltModels:
    requirement: dict[str, Any]
    diff: dict[str, Any] | None
    risk: dict[str, Any]
    testcase: dict[str, Any]
    normalization_log: tuple[dict[str, Any], ...] = ()


_GENERIC_ENTRY_MARKERS = ("相关弹窗", "对应弹窗", "多个弹窗", "相关页面", "对应页面")
_BRANCH_ENTRY_ALIASES = (
    "branch_title", "entry_title", "title", "page_name", "list_name",
    "dialog_name", "popup_name", "metric_name",
)


def _normalize_existing_entry_branch(
    branch: dict[str, Any], *, pointer: str, log: list[dict[str, Any]],
) -> None:
    """Normalize existing real branch metadata without rewriting business prose."""

    explicit = str(branch.get("entry_name", "")).strip()
    alias = next(
        (
            (field, str(branch.get(field, "")).strip())
            for field in _BRANCH_ENTRY_ALIASES
            if str(branch.get(field, "")).strip()
        ),
        None,
    )
    entry_name = explicit or (alias[1] if alias else "")
    if entry_name:
        branch["entry_name"] = entry_name
    if alias:
        for field in _BRANCH_ENTRY_ALIASES:
            branch.pop(field, None)
    if entry_name and (entry_name != explicit or alias):
        log.append({
            "action_type": "deterministic_normalization",
            "stage": "normalize_testcase_structure", "artifact": "testcase",
            "json_pointer": pointer + "/entry_name",
            "reason": "normalized existing real entry metadata",
            "action": f"resolved entry_name={entry_name}",
            "before_hash": None, "after_hash": None,
        })


def normalize_testcase_structure(
    requirement: dict[str, Any],
    risk: dict[str, Any],
    testcase: dict[str, Any],
    log: list[dict[str, Any]],
) -> None:
    """Resolve deterministic Draft-only layout details before official preflight."""

    evidence_entries = list(dict.fromkeys(
        str(entry).strip()
        for item in risk.get("risk_items", []) if isinstance(item, dict)
        for entry in item.get("business_entries", [])
        if str(entry).strip() and not any(
            marker in str(entry) for marker in _GENERIC_ENTRY_MARKERS
        )
    ))
    branch_counter = 1
    for case_index, case in enumerate(testcase.get("cases", [])):
        if not isinstance(case, dict):
            continue
        branches = case.get("entry_branches")
        if isinstance(branches, list) and branches:
            for branch_index, branch in enumerate(branches):
                if not isinstance(branch, dict):
                    continue
                _normalize_existing_entry_branch(
                    branch,
                    pointer=f"/testcase/cases/{case_index}/entry_branches/{branch_index}",
                    log=log,
                )
            branch_counter += len(branches)
            continue
        texts = [
            str(value) for value in (
                case.get("common_entry"), *case.get("steps", []),
                *case.get("expected_results", []),
            ) if value is not None
        ]
        markers = [marker for marker in _GENERIC_ENTRY_MARKERS if any(marker in text for text in texts)]
        common_entry = str(case.get("common_entry") or "").strip()
        concrete = [entry for entry in evidence_entries if entry != common_entry]
        if not markers or not concrete:
            continue
        derived = []
        for entry in concrete:
            steps = [
                text.replace(marker, entry)
                for text in case.get("steps", [])
                for marker in markers[:1]
            ]
            expected = [
                text.replace(marker, entry)
                for text in case.get("expected_results", [])
                for marker in markers[:1]
            ]
            derived.append({
                "branch_id": f"BRANCH{branch_counter:03d}",
                "entry_name": entry,
                "steps": steps,
                "expected_results": expected,
            })
            branch_counter += 1
        before = {"steps": case.get("steps", []), "expected_results": case.get("expected_results", [])}
        case["entry_branches"] = derived
        case["steps"] = []
        case["expected_results"] = []
        log.append({
            "action_type": "deterministic_normalization",
            "stage": "normalize_testcase_structure",
            "artifact": "testcase",
            "json_pointer": f"/testcase/cases/{case_index}/entry_branches",
            "reason": "expanded generator-created generic entry from Requirement/Risk evidence entries",
            "action": f"expanded {markers[0]} into {len(derived)} explicit branches",
            "before_hash": None,
            "after_hash": None,
        })


def _build_shared_entry_scope(
    testcase: dict[str, Any], log: list[dict[str, Any]],
) -> None:
    """Build shared navigation semantics; this is design logic, not normalization."""

    cases = [item for item in testcase.get("cases", []) if isinstance(item, dict)]
    if not isinstance(testcase.get("shared_entry_scope"), dict):
        groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
        for case in cases:
            branches = case.get("entry_branches")
            if not isinstance(branches, list) or len(branches) < SHARED_ENTRY_SCOPE_MIN_ENTRIES:
                continue
            names = tuple(str(item.get("entry_name", "")).strip() for item in branches)
            if len(names) != len(set(names)) or any(not name for name in names):
                continue
            if any(
                item.get("steps", []) != branches[0].get("steps", [])
                or item.get("expected_results", []) != branches[0].get("expected_results", [])
                for item in branches[1:]
            ):
                continue
            groups.setdefault(names, []).append(case)
        if len(groups) == 1:
            names, linked = next(iter(groups.items()))
            scope_id = "SCOPE-001"
            testcase["shared_entry_scope"] = {
                "scope_id": scope_id,
                "scope_title": SHARED_ENTRY_SCOPE_TITLE,
                "applies_to_tc_ids": [str(case.get("tc_id")) for case in linked],
                "groups": [{
                    "group_id": f"{scope_id}-G001", "group_name": "全部业务入口",
                    "applies_to_tc_ids": [str(case.get("tc_id")) for case in linked],
                    "subgroups": [{
                        "subgroup_name": "共享入口",
                        "entries": [{"entry_name": name} for name in names],
                    }],
                }],
            }
            for case in linked:
                branches = case.pop("entry_branches")
                case.update(
                    shared_entry_scope_id=scope_id,
                    shared_scope_group_id=f"{scope_id}-G001",
                    steps=copy.deepcopy(branches[0].get("steps", [])),
                    expected_results=copy.deepcopy(branches[0].get("expected_results", [])),
                )
            log.append({
                "action_type": "model_build", "stage": "build_shared_entry_scope",
                "artifact": "testcase", "json_pointer": "/testcase/shared_entry_scope",
                "reason": "built shared scope from identical real entry sets",
                "action": "derive shared scope", "before_hash": None, "after_hash": None,
            })
    scope = testcase.get("shared_entry_scope")
    if not isinstance(scope, dict):
        return
    before_scope = copy.deepcopy(scope)
    scope_id = str(scope.get("scope_id") or "SCOPE-001")
    scope["scope_id"] = scope_id
    scope["scope_title"] = SHARED_ENTRY_SCOPE_TITLE
    scope_is_global = bool(
        scope.get("scope_type") == "global"
        or scope.get("global_scope") is True
        or scope.get("applies_to_all_entries") is True
        or before_scope.get("scope_title") == SHARED_ENTRY_SCOPE_TITLE
    )
    scope["scope_type"] = "global" if scope_is_global else "scoped"
    declared_tc_ids = {
        str(value) for value in scope.get("applies_to_tc_ids", []) if str(value)
    }
    if not declared_tc_ids:
        declared_tc_ids = {
            str(case.get("tc_id")) for case in cases
            if case.get("shared_entry_scope_id") == scope_id
            or any(marker in str(case.get("common_entry", "")) for marker in ("适用入口范围", "全局适用"))
        }
    if not declared_tc_ids and scope.get("applies_to_all_entries") is True:
        declared_tc_ids = {str(case.get("tc_id")) for case in cases if case.get("tc_id")}
    scope["applies_to_tc_ids"] = sorted(declared_tc_ids)
    for case in cases:
        if str(case.get("tc_id")) in declared_tc_ids:
            case.setdefault("shared_entry_scope_id", scope_id)
    linked = [case for case in cases if case.get("shared_entry_scope_id") == scope_id]
    groups = [item for item in scope.get("groups", []) if isinstance(item, dict)]
    for index, group in enumerate(groups, 1):
        group.setdefault("group_id", f"{scope_id}-G{index:03d}")
        explicit_name = next((str(group.get(field, "")).strip() for field in (
            "group_name", "scope_name", "title", "entry_name", "branch_title"
        ) if str(group.get(field, "")).strip()), "")
        if explicit_name:
            group["group_name"] = explicit_name
        elif scope_is_global:
            group["group_name"] = "全局适用"
        else:
            structural_name = next((str(group.get(field, "")).strip() for field in (
                "level_1", "page_name", "list_name", "card_name", "dialog_name"
            ) if str(group.get(field, "")).strip()), "")
            if structural_name:
                group["group_name"] = structural_name
            else:
                group["group_name"] = "适用范围"
        raw_subgroups = group.get("subgroups")
        if not isinstance(raw_subgroups, list):
            subgroup_name = next((str(group.get(field, "")).strip() for field in (
                "level_2", "subgroup_name", "page_name", "list_name", "card_name", "dialog_name"
            ) if str(group.get(field, "")).strip()), "适用入口" if scope_is_global else "入口")
            raw_subgroups = [{"subgroup_name": subgroup_name, "entries": group.get("entries", [])}]
            group["subgroups"] = raw_subgroups
        for subgroup_index, subgroup in enumerate(raw_subgroups):
            if not isinstance(subgroup, dict):
                continue
            subgroup_name = next((str(subgroup.get(field, "")).strip() for field in (
                "subgroup_name", "scope_name", "title", "entry_name", "branch_title", "level_2"
            ) if str(subgroup.get(field, "")).strip()), "适用入口" if scope_is_global else "入口")
            subgroup["subgroup_name"] = subgroup_name
            subgroup["entries"] = [
                {"entry_name": str(entry).strip()} if isinstance(entry, str) else entry
                for entry in subgroup.get("entries", [])
            ]
        for alias in ("scope_name", "title", "entry_name", "branch_title", "level_1", "level_2", "entries"):
            group.pop(alias, None)
        group["scope_type"] = scope["scope_type"]
    if len(groups) == 1:
        group = groups[0]
        group.setdefault("applies_to_tc_ids", [str(case.get("tc_id")) for case in linked])
        for case in linked:
            case.setdefault("shared_scope_group_id", group["group_id"])
    if scope != before_scope:
        log.append({
            "action_type": "deterministic_normalization", "stage": "normalize_testcase_structure",
            "artifact": "testcase", "json_pointer": "/testcase/shared_entry_scope",
            "reason": "normalized shared entry scope into canonical outline groups before model contract",
            "action": "derive stable scope, group, subgroup, entry, and testcase bindings",
            "before_hash": None, "after_hash": None,
        })


def _id_map(items: list[dict[str, Any]], field: str, prefix: str) -> dict[str, str]:
    return {
        str(item.get(field)): f"{prefix}{index:03d}"
        for index, item in enumerate(items, 1)
        if isinstance(item, dict) and isinstance(item.get(field), str)
    }


def _replace_ids(value: Any, maps: dict[str, dict[str, str]], field: str | None = None) -> Any:
    scalar_fields = {
        "fact_id": "fact", "confirmation_id": "confirmation",
        "criterion_id": "requirement", "risk_id": "risk",
        "tc_id": "testcase", "change_id": "change", "defect_id": "defect",
    }
    list_fields = {
        "fact_ids": "fact", "requirement_fact_ids": "fact",
        "confirmation_ids": "confirmation", "blocked_by_confirmation_ids": "confirmation",
        "requirement_ids": "requirement", "risk_ids": "risk",
        "testcase_ids": "testcase", "applies_to_tc_ids": "testcase",
        "covered_by_tc_ids": "testcase", "change_ids": "change",
        "historical_defect_ids": "defect", "defect_ids": "defect",
    }
    if isinstance(value, dict):
        return {key: _replace_ids(item, maps, key) for key, item in value.items()}
    if isinstance(value, list):
        mapped = list_fields.get(field or "")
        if mapped:
            return [maps[mapped].get(str(item), item) for item in value]
        return [_replace_ids(item, maps) for item in value]
    mapped = scalar_fields.get(field or "")
    if mapped and isinstance(value, str):
        return maps[mapped].get(value, value)
    return value


def _stable_unique(values: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for value in values:
        key = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if key not in seen:
            seen.add(key)
            result.append(copy.deepcopy(value))
    return result


def _derive_risk_evidence(
    requirement: dict[str, Any],
    risk: dict[str, Any],
) -> None:
    facts = {
        item.get("fact_id"): item for item in requirement.get("facts", [])
        if isinstance(item, dict)
    }
    criteria = {
        item.get("criterion_id"): item for item in requirement.get("acceptance_criteria", [])
        if isinstance(item, dict)
    }
    requirement_risks = {
        item.get("risk_id"): item for item in requirement.get("risks", [])
        if isinstance(item, dict)
    }
    for item in risk.get("risk_items", []):
        evidence = [
            reference
            for fact_id in item.get("fact_ids", [])
            for reference in facts.get(fact_id, {}).get("evidence_references", [])
            if isinstance(reference, dict)
        ]
        evidence.extend(
            reference
            for criterion_id in item.get("requirement_ids", [])
            for reference in criteria.get(criterion_id, {}).get("evidence_references", [])
            if isinstance(reference, dict)
        )
        inherited = _stable_unique(evidence)
        item["evidence_references"] = [] if inherited else _stable_unique(
            item.get("evidence_references", [])
        )
        requirement_risk = requirement_risks.get(item.get("risk_id"))
        if requirement_risk is not None:
            requirement_risk["evidence_references"] = [] if inherited else copy.deepcopy(
                item["evidence_references"]
            )


def _renumber_models(
    requirement: dict[str, Any],
    diff: dict[str, Any] | None,
    risk: dict[str, Any],
    testcase: dict[str, Any],
) -> tuple[dict[str, dict[str, str]], dict[str, Any], dict[str, Any] | None, dict[str, Any], dict[str, Any]]:
    maps = {
        "fact": _id_map(requirement.get("facts", []), "fact_id", "FACT-"),
        "confirmation": _id_map(requirement.get("confirmation_points", []), "confirmation_id", "CONF-"),
        "requirement": _id_map(requirement.get("acceptance_criteria", []), "criterion_id", "REQ-POINT-"),
        "risk": _id_map(risk.get("risk_items", []), "risk_id", "RISK-"),
        "testcase": _id_map(testcase.get("cases", []), "tc_id", "TC"),
        "change": _id_map((diff or {}).get("change_items", []), "change_id", "CHG-"),
        "defect": _id_map((diff or {}).get("suspected_defects", []), "defect_id", "DEF-"),
    }
    requirement = _replace_ids(requirement, maps)
    diff = _replace_ids(diff, maps) if diff is not None else None
    risk = _replace_ids(risk, maps)
    testcase = _replace_ids(testcase, maps)
    for case_index, case in enumerate(testcase.get("cases", []), 1):
        tc_id = f"TC{case_index:03d}"
        case["tc_id"] = tc_id
        for branch_index, branch in enumerate(case.get("entry_branches", []), 1):
            branch["branch_id"] = f"{tc_id}-B{branch_index:02d}"
    return maps, requirement, diff, risk, testcase


def _order_cases_for_outline(testcase: dict[str, Any]) -> None:
    """Make model order authoritative for every renderer and TC allocation."""

    cases = testcase.get("cases", [])
    dimension_rank = {value: index for index, value in enumerate(DIMENSIONS)}
    entry_rank: dict[tuple[str, str], int] = {}
    for case in cases:
        dimension = str(case.get("dimension", ""))
        navigation = str(
            case.get("common_entry")
            or f"{case.get('module_level_1', '')}/{case.get('module_level_2', '')}"
        )
        entry_rank.setdefault(
            (dimension, navigation),
            sum(1 for key in entry_rank if key[0] == dimension),
        )
    indexed = list(enumerate(cases))
    indexed.sort(key=lambda item: (
        dimension_rank.get(str(item[1].get("dimension", "")), len(DIMENSIONS)),
        entry_rank.get((
            str(item[1].get("dimension", "")),
            str(
                item[1].get("common_entry")
                or f"{item[1].get('module_level_1', '')}/{item[1].get('module_level_2', '')}"
            ),
        ), 0),
        item[0],
    ))
    testcase["cases"] = [case for _, case in indexed]


def _coverage_location(
    case: dict[str, Any],
    assignment: dict[str, Any],
) -> dict[str, Any]:
    expected_text = assignment.get("expected_result")
    step_text = assignment.get("step")
    branches = case.get("entry_branches", [])
    if branches:
        entry_name = assignment.get("business_entry")
        branch = next(
            (item for item in branches if item.get("entry_name") == entry_name),
            None,
        )
        if branch is None:
            raise ValueError(
                f"{case.get('tc_id')} condition coverage 引用不存在 business_entry：{entry_name!r}"
            )
        steps = branch.get("steps", [])
        expected = branch.get("expected_results", [])
        location = {"branch_id": branch["branch_id"]}
    elif case.get("shared_entry_scope_id"):
        scope_path = assignment.get("scope_path")
        if not isinstance(scope_path, list) or not scope_path or any(
            not isinstance(item, str) or not item for item in scope_path
        ):
            raise ValueError(f"{case.get('tc_id')} shared scope coverage 必须提供非空 scope_path")
        steps = case.get("steps", [])
        expected = case.get("expected_results", [])
        location = {"scope_path": scope_path}
    else:
        steps = case.get("steps", [])
        expected = case.get("expected_results", [])
        location = {}
    if not steps or not expected:
        raise ValueError(f"{case.get('tc_id')} 缺少可引用的步骤或预期")
    if step_text is None:
        if len(steps) != 1:
            raise ValueError(f"{case.get('tc_id')} 多步骤 coverage 必须按文本指定 step")
        step_index = 1
    else:
        matches = [index for index, value in enumerate(steps, 1) if value == step_text]
        if len(matches) != 1:
            raise ValueError(f"{case.get('tc_id')} step 必须唯一匹配真实步骤：{step_text!r}")
        step_index = matches[0]
    if expected_text is None:
        if len(expected) != 1:
            raise ValueError(f"{case.get('tc_id')} 多预期 coverage 必须按文本指定 expected_result")
        expected_index = 1
        expected_text = expected[0]
    else:
        matches = [index for index, value in enumerate(expected, 1) if value == expected_text]
        if len(matches) != 1:
            raise ValueError(
                f"{case.get('tc_id')} expected_result 必须唯一匹配真实预期：{expected_text!r}"
            )
        expected_index = matches[0]
    return {
        **location,
        "step_index": step_index,
        "expected_index": expected_index,
        "observable_result": expected_text,
    }


def build_condition_coverage(
    requirement: dict[str, Any],
    testcase: dict[str, Any],
    assignments: list[dict[str, Any]],
    testcase_id_map: dict[str, str] | None = None,
) -> None:
    """Build coverage from combination/TC names and derive all array indices."""

    matrix = requirement.get("condition_matrix")
    if not isinstance(matrix, dict):
        if assignments:
            raise ValueError("Requirement 没有 condition_matrix，禁止生成 condition_coverage")
        return
    combinations = {
        item.get("combination_id"): item
        for item in matrix.get("required_combinations", [])
        if isinstance(item, dict)
    }
    cases = {
        case.get("tc_id"): case for case in testcase.get("cases", [])
        if isinstance(case, dict)
    }
    for case in cases.values():
        case["condition_coverage"] = []
    for assignment in assignments:
        combination_id = assignment.get("combination_id")
        if combination_id not in combinations:
            raise ValueError(f"condition coverage 引用不存在 combination_id：{combination_id}")
        raw_tc_id = str(assignment.get("tc_id"))
        tc_id = (testcase_id_map or {}).get(raw_tc_id, raw_tc_id)
        case = cases.get(tc_id)
        if case is None:
            raise ValueError(f"condition coverage 引用不存在 TC：{raw_tc_id}")
        coverage = {
            "combination_id": combination_id,
            "coverage_type": assignment.get("coverage_type", "behavior"),
            "dimension_values": copy.deepcopy(combinations[combination_id].get("dimension_values", {})),
            "expected_match_state": assignment.get("expected_match_state")
            or assignment.get("expected_result"),
            **_coverage_location(case, assignment),
        }
        if not coverage["expected_match_state"]:
            raise ValueError(f"{combination_id} 必须提供 expected_match_state 或 expected_result")
        case["condition_coverage"].append(coverage)
    behavior_by_id: dict[str, list[str]] = {combination_id: [] for combination_id in combinations}
    for tc_id, case in cases.items():
        seen: set[str] = set()
        for coverage in case.get("condition_coverage", []):
            combination_id = coverage["combination_id"]
            if combination_id in seen:
                raise ValueError(f"{tc_id} 重复覆盖 {combination_id}")
            seen.add(combination_id)
            if coverage.get("coverage_type") == "behavior":
                behavior_by_id[combination_id].append(tc_id)
    uncovered = [key for key, values in behavior_by_id.items() if not values]
    if uncovered:
        raise ValueError(f"required combination 缺少行为型覆盖：{uncovered}")
    for combination_id, combination in combinations.items():
        combination["covered_by_tc_ids"] = behavior_by_id[combination_id]
    matrix["coverage_summary"] = {
        "required_combination_count": len(combinations),
        "covered_combination_count": sum(bool(values) for values in behavior_by_id.values()),
        "excluded_combination_count": len(matrix.get("excluded_combinations", [])),
    }


def build_models(
    requirement_source: dict[str, Any],
    risk_source: dict[str, Any],
    testcase_source: dict[str, Any],
    *,
    diff_source: dict[str, Any] | None = None,
    coverage_assignments: list[dict[str, Any]] | None = None,
    evidence_root: Path | None = None,
    source_files: list[str] | None = None,
    source_ids: list[str] | None = None,
    generated_at: str | None = None,
    output_dir: Path | None = None,
    profile: str = "local",
) -> BuiltModels:
    requirement, risk, testcase, normalization_log = normalize_source_models(
        requirement_source,
        risk_source,
        testcase_source,
        root=evidence_root,
        source_files=source_files,
        source_ids=source_ids,
        generated_at=generated_at,
        output_dir=output_dir,
        profile=profile,
    )
    normalize_testcase_structure(requirement, risk, testcase, normalization_log)
    _build_shared_entry_scope(testcase, normalization_log)
    diff = copy.deepcopy(diff_source)
    for model in (requirement, risk, testcase, diff):
        if model is not None:
            model["schema_version"] = SCHEMA_VERSION
    _order_cases_for_outline(testcase)
    maps, requirement, diff, risk, testcase = _renumber_models(
        requirement, diff, risk, testcase
    )
    source_id = str(next(iter(requirement.get("source_ids", [])), "SOURCE"))
    requirement["analysis_id"] = f"AN-{source_id}"
    risk["matrix_id"] = f"MATRIX-{source_id}"
    risk["analysis_ids"] = [
        requirement["analysis_id"],
        *([diff["analysis_id"]] if diff is not None else []),
    ]
    testcase["model_id"] = f"TCMODEL-{source_id}"

    for item in risk.get("risk_items", []):
        entries = list(dict.fromkeys(item.get("business_entries", [])))
        if not entries and item.get("business_entry"):
            entries = [item["business_entry"]]
        if not entries:
            raise ValueError(f"{item.get('risk_id')} 缺少 business_entries")
        item["business_entries"] = entries
        item["business_entry"] = (
            item.get("business_entry") if item.get("business_entry") in entries else entries[0]
        )
    _derive_risk_evidence(requirement, risk)
    risk_items = risk.get("risk_items", [])
    risk["coverage_summary"] = {
        "risk_count": len(risk_items),
        "p0_risk_count": sum(item.get("test_priority") == "P0" for item in risk_items),
        "covered_risk_count": sum(
            item.get("disposition_status") == "covered" and bool(item.get("testcase_ids"))
            for item in risk_items
        ),
    }
    testcase["branch_count"] = sum(
        len(case.get("entry_branches", [])) for case in testcase.get("cases", [])
    )
    testcase["execution_instance_count"] = len(testcase.get("execution_instances", []))
    if isinstance(requirement.get("condition_matrix"), dict):
        build_condition_coverage(
            requirement,
            testcase,
            coverage_assignments or [],
            maps["testcase"],
        )
    elif coverage_assignments:
        raise ValueError("coverage assignments 只能用于存在 condition_matrix 的 Requirement")
    return BuiltModels(
        requirement, diff, risk, testcase, tuple(normalization_log)
    )


def _evidence_labels(requirement: dict[str, Any], diff: dict[str, Any] | None) -> list[str]:
    labels = [
        SOURCE_LABELS.get(str(reference.get("source_type")), "需求原文")
        for fact in requirement.get("facts", [])
        for reference in fact.get("evidence_references", [])
        if isinstance(reference, dict)
    ]
    if diff is not None:
        labels.append("Diff")
    return list(dict.fromkeys(labels)) or ["需求原文"]


def render_analysis_report(models: BuiltModels, rule_version: str) -> str:
    requirement, diff, risk, testcase = (
        models.requirement, models.diff, models.risk, models.testcase
    )
    mode = "combined" if diff is not None else "requirement"
    mode_label = "需求与Diff联动" if diff is not None else "纯需求"
    lines = [
        f"报告模式：{mode_label}",
        f"Schema Version: {SCHEMA_VERSION}",
        f"Rule Version: {rule_version}",
        "",
        "# 本次分析范围", "",
        requirement.get("analysis_scope") or "按结构化 Requirement Model 范围生成正式测试产物。",
        "",
        "## 需求理解", "",
        requirement.get("business_goal") or "以 Requirement Model 中的 confirmed Fact 和验收标准为准。",
    ]
    if diff is not None:
        lines.extend([
            "", "## Diff 理解", "",
            f"基于 {len(diff.get('change_items', []))} 个结构化 Change 分析实现影响。",
        ])
    lines.extend(["", "## 规则拆解", ""])
    lines.extend(
        f"- [{fact['fact_id']}] {fact.get('statement', '')}"
        for fact in requirement.get("facts", [])
    )
    lines.extend(["", "## 证据来源", ""])
    lines.extend(f"- 来源：{label}" for label in _evidence_labels(requirement, diff))
    lines.extend(["", "## 待确认点", ""])
    confirmations = requirement.get("confirmation_points", [])
    if confirmations:
        for item in confirmations:
            fact_ids = ",".join(item.get("related_fact_ids", []) or item.get("fact_ids", []))
            lines.append(
                f"- [{item['confirmation_id']}][{fact_ids}] "
                f"severity={item.get('severity')} status={item.get('status')} "
                f"{item.get('question') or item.get('uncertainty') or ''}"
            )
    else:
        lines.append("- 无。")
    lines.extend(["", "## 风险点", ""])
    for item in risk.get("risk_items", []):
        sources = [*item.get("fact_ids", []), *item.get("change_ids", [])]
        source_text = "".join(f"[{value}]" for value in sources)
        lines.append(
            f"- [{item['risk_id']}]{source_text} 风险等级：{item.get('test_priority')}，"
            f"{item.get('risk_title') or item.get('core_assertion')}"
        )
    if diff is not None:
        lines.extend(["", "## 疑似缺陷", ""])
        defects = diff.get("suspected_defects", [])
        if defects:
            for item in defects:
                lines.append(
                    f"- [{item.get('defect_id')}] 需求证据、Diff 证据、证据状态与影响详见结构化模型。"
                )
        else:
            lines.append("- 未发现明确疑似缺陷。")
    lines.extend(["", "## 测试维度扫描", ""])
    assessment = {
        item.get("dimension"): item
        for item in requirement.get("test_dimension_assessment", [])
        if isinstance(item, dict)
    }
    for dimension in DIMENSIONS:
        item = assessment.get(dimension, {})
        tcs = ",".join(item.get("testcase_ids", []))
        lines.append(
            f"- {dimension}：{item.get('status', '未评估')}；"
            f"TC={tcs or '无'}；{item.get('reason') or '未提供原因'}"
        )
    lines.extend(["", "## 测试点摘要", ""])
    for case in testcase.get("cases", []):
        risks = "".join(f"[{value}]" for value in case.get("risk_ids", []))
        lines.append(f"- {risks}[{case['tc_id']}] {case.get('test_point')}")
    lines.extend(["", "## 回归范围", ""])
    scopes = requirement.get("regression_scope", [])
    lines.extend(f"- {value}" for value in scopes) if scopes else lines.append("- 无。")
    heading = "需求-Diff-测试点追踪矩阵" if mode == "combined" else "需求-测试点追踪矩阵"
    lines.extend(["", f"## {heading}", ""])
    if mode == "combined":
        lines.extend([
            "| 需求点ID | 需求证据 | Diff变更ID | 覆盖状态 | 风险ID | 测试点或TC |",
            "| --- | --- | --- | --- | --- | --- |",
        ])
    else:
        lines.extend([
            "| 需求点ID | 需求证据 | 风险ID | 测试点或TC |",
            "| --- | --- | --- | --- |",
        ])
    risk_by_id = {item["risk_id"]: item for item in risk.get("risk_items", [])}
    for case in testcase.get("cases", []):
        for risk_id in case.get("risk_ids", []):
            item = risk_by_id.get(risk_id, {})
            requirement_ids = item.get("requirement_ids") or case.get("requirement_ids") or [""]
            change_ids = item.get("change_ids") or case.get("change_ids") or [""]
            for requirement_id in requirement_ids:
                if mode == "combined":
                    for change_id in change_ids:
                        lines.append(
                            f"| {requirement_id} | 需求原文 | {change_id} | 已覆盖 | "
                            f"{risk_id} | {case['tc_id']} |"
                        )
                else:
                    lines.append(
                        f"| {requirement_id} | 需求原文 | {risk_id} | {case['tc_id']} |"
                    )
    lines.extend(["", "## 确认结论", ""])
    resolved = [
        item for item in requirement.get("confirmation_points", [])
        if item.get("status") in {"resolved", "skipped"}
    ]
    if resolved:
        for item in resolved:
            conclusion = item.get("resolution") or item.get("skip_reason") or "已处理"
            lines.append(f"- [{item.get('confirmation_id')}] {conclusion}")
    else:
        lines.append("- 无需用户确认或当前无已关闭确认项。")
    lines.extend(["", "## 业务规则", ""])
    lines.extend(
        f"- [{fact['fact_id']}] {fact.get('statement', '')}"
        for fact in requirement.get("facts", [])
    )
    lines.extend(["", "## 边界", ""])
    dispositions = requirement.get("scope_dispositions", [])
    if dispositions:
        for item in dispositions:
            lines.append(
                f"- {item.get('scope_item') or item.get('scope_id')}: "
                f"{item.get('disposition')}；{item.get('reason', '')}"
            )
    else:
        lines.append("- 以范围、回归范围和结构化入口边界为准。")
    lines.extend(["", "## 不适用项", ""])
    not_applicable = [
        item for item in requirement.get("test_dimension_assessment", [])
        if item.get("status") in {"not_applicable", "explicitly_excluded"}
    ]
    if not_applicable:
        lines.extend(
            f"- {item.get('dimension')}：{item.get('reason')}"
            for item in not_applicable
        )
    else:
        lines.append("- 无。")
    return "\n".join(lines).rstrip() + "\n"


def render_evidence_traceability(models: BuiltModels) -> str:
    """Render deterministic Fact -> source -> Risk -> TC coverage links."""

    requirement, risk, testcase = models.requirement, models.risk, models.testcase
    risks = [item for item in risk.get("risk_items", []) if isinstance(item, dict)]
    cases = [item for item in testcase.get("cases", []) if isinstance(item, dict)]
    lines = [
        "# Evidence Traceability", "",
        "| Fact ID | 需求或用户确认来源 | Risk ID | Testcase ID | 覆盖状态 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for fact in requirement.get("facts", []):
        if not isinstance(fact, dict):
            continue
        fact_id = str(fact.get("fact_id", ""))
        references = [
            item for item in fact.get("evidence_references", [])
            if isinstance(item, dict)
        ]
        source_labels = []
        for reference in references:
            path = reference.get("snapshot_path") or reference.get("source_path") or ""
            line_range = (
                f":{reference.get('line_start')}-{reference.get('line_end')}"
                if reference.get("line_start") and reference.get("line_end") else ""
            )
            source_labels.append(
                f"{reference.get('source_type')}:{reference.get('source_id') or reference.get('source_record_id')}"
                f"@{path}{line_range}"
            )
        linked_risks = [
            item for item in risks if fact_id in item.get("fact_ids", [])
        ]
        if not linked_risks:
            lines.append(
                f"| {fact_id} | {'<br>'.join(source_labels) or '未绑定'} | - | - | 未覆盖 |"
            )
            continue
        for risk_item in linked_risks:
            risk_id = str(risk_item.get("risk_id", ""))
            tc_ids = sorted({
                str(case.get("tc_id")) for case in cases
                if risk_id in case.get("risk_ids", []) and case.get("tc_id")
            })
            status = "已覆盖" if tc_ids and risk_item.get("disposition_status") == "covered" else "未覆盖"
            lines.append(
                f"| {fact_id} | {'<br>'.join(source_labels) or '未绑定'} | "
                f"{risk_id} | {', '.join(tc_ids) or '-'} | {status} |"
            )
    return "\n".join(lines).rstrip() + "\n"


def _append_step_expectations(
    lines: list[str],
    *,
    indent_level: int,
    steps: list[Any],
    expected_results: list[Any],
) -> None:
    """Render every expected result without zip truncation."""

    groups = build_step_expectation_groups(steps, expected_results)
    for group in groups:
        lines.append(f"{'    ' * indent_level}- {group['step']}")
        for expected in group["expected_results"]:
            canonicalize_expected_result(expected)
            lines.append(f"{'    ' * (indent_level + 1)}- {expected}")


def _render_testcase_markdown_source(testcase: dict[str, Any]) -> str:
    lines = [f"- {testcase['root_title']}"]
    scope = testcase.get("shared_entry_scope")
    if isinstance(scope, dict):
        lines.append("    - 适用入口（以下全部TC均需逐项执行）")
        for group in scope.get("groups", []):
            group_id = str(group.get("group_id", ""))
            applies = ",".join(str(value) for value in group.get("applies_to_tc_ids", []))
            marker = f"[GROUP:{group_id};TC:{applies}] " if group_id else ""
            lines.append(f"        - {marker}{str(group.get('group_name') or '全局适用')}")
            for subgroup in group.get("subgroups", []):
                lines.append(f"            - {subgroup['subgroup_name']}")
                for entry in subgroup.get("entries", []):
                    lines.append(f"                - {entry['entry_name']}")
    grouped: dict[str, list[dict[str, Any]]] = {}
    for case in testcase.get("cases", []):
        grouped.setdefault(case["dimension"], []).append(case)
    for dimension in DIMENSIONS:
        cases = grouped.get(dimension, [])
        if not cases:
            continue
        lines.append(f"    - {dimension}")
        by_entry: dict[str | None, list[dict[str, Any]]] = {}
        for case in cases:
            by_entry.setdefault(case.get("common_entry"), []).append(case)
        for common_entry, entry_cases in by_entry.items():
            base_indent = 2
            if common_entry:
                lines.append(f"        - {common_entry}")
                base_indent = 3
            for case in entry_cases:
                indent = "    " * base_indent
                lines.append(f"{indent}- {case['tc_id']}")
                if common_entry:
                    lines.append(f"{indent}    - {case['test_point']}")
                    content_indent = base_indent + 2
                else:
                    lines.append(f"{indent}    - {case['module_level_1']}")
                    lines.append(f"{indent}        - {case['module_level_2']}")
                    content_indent = base_indent + 3
                branches = case.get("entry_branches", [])
                if branches:
                    for branch in branches:
                        lines.append(f"{'    ' * content_indent}- {branch['entry_name']}")
                        _append_step_expectations(
                            lines,
                            indent_level=content_indent + 1,
                            steps=branch.get("steps", []),
                            expected_results=branch.get("expected_results", []),
                        )
                else:
                    _append_step_expectations(
                        lines,
                        indent_level=content_indent,
                        steps=case.get("steps", []),
                        expected_results=case.get("expected_results", []),
                    )
    return "\n".join(lines).rstrip() + "\n"


def render_testcase_outline(testcase: dict[str, Any]) -> Outline:
    """Build and validate the one authoritative outline from the Testcase Model."""

    return validate_markdown_text(
        _render_testcase_markdown_source(testcase),
        "<generated-testcase-outline>",
    )


def render_xmind_markdown(testcase_or_outline: dict[str, Any] | Outline) -> str:
    """Serialize the authoritative outline without rewriting node titles."""

    outline = (
        testcase_or_outline
        if isinstance(testcase_or_outline, Outline)
        else render_testcase_outline(testcase_or_outline)
    )
    lines: list[str] = []

    def append(node, level: int) -> None:
        lines.append(f"{'    ' * level}- {node.title}")
        for child in node.children:
            append(child, level + 1)

    append(outline.root, 0)
    return "\n".join(lines).rstrip() + "\n"


_ENTRY_ENVIRONMENT_RE = re.compile(
    r"\s*[（(](模拟交易|正式交易)[）)]\s*$"
)
_DECLARED_ENTRY_COUNT_RE = re.compile(r"(\d+)\s*个入口")
_DECLARED_ENVIRONMENT_COUNT_RE = re.compile(r"[×xX*]\s*(\d+)\s*个?交易环境")
_CONDITION_ENTRY_SUFFIXES = ("场景", "条件", "状态", "环境")


def _entry_identity(value: Any) -> tuple[str, str | None]:
    text = str(value or "").strip()
    match = _ENTRY_ENVIRONMENT_RE.search(text)
    if match is None:
        return text, None
    return text[:match.start()].strip(), match.group(1)


def _case_environments(case: dict[str, Any]) -> set[str]:
    return {
        str(value).strip()
        for value in case.get("environment_refs", [])
        if str(value).strip()
    }


def _looks_like_condition_entry(value: Any, conditions: set[str]) -> bool:
    base, _ = _entry_identity(value)
    compact = re.sub(r"\s+", "", base)
    if compact.endswith(_CONDITION_ENTRY_SUFFIXES):
        return True
    return any(
        compact == re.sub(r"\s+", "", condition)
        for condition in conditions
        if condition
    )


def build_effective_entry_coverage(
    testcase: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Resolve each TC's entries from the same explicit structure renderers consume."""

    scope = testcase.get("shared_entry_scope")
    scope = scope if isinstance(scope, dict) else None
    scope_id = str(scope.get("scope_id", "")) if scope else ""
    global_tc_ids = {
        str(value) for value in (scope or {}).get("applies_to_tc_ids", [])
        if str(value)
    }
    groups = [
        group for group in (scope or {}).get("groups", [])
        if isinstance(group, dict)
    ]
    result: dict[str, dict[str, Any]] = {}
    for case in testcase.get("cases", []):
        if not isinstance(case, dict):
            continue
        tc_id = str(case.get("tc_id", ""))
        entries: list[str] = []
        sources: list[dict[str, Any]] = []
        scope_ids: list[str] = []

        case_scope_id = str(case.get("shared_entry_scope_id", ""))
        uses_scope = bool(
            scope
            and scope_id
            and (case_scope_id == scope_id or tc_id in global_tc_ids)
        )
        if uses_scope:
            scope_ids.append(scope_id)
            group_id = str(case.get("shared_scope_group_id", ""))
            selected_groups = [
                group for group in groups
                if (
                    group_id and str(group.get("group_id", "")) == group_id
                ) or (
                    not group_id
                    and (
                        not group.get("applies_to_tc_ids")
                        or tc_id in {
                            str(value) for value in group.get("applies_to_tc_ids", [])
                        }
                    )
                )
            ]
            for group in selected_groups:
                for subgroup in group.get("subgroups", []):
                    if not isinstance(subgroup, dict):
                        continue
                    for entry in subgroup.get("entries", []):
                        name = (
                            str(entry.get("entry_name", "")).strip()
                            if isinstance(entry, dict) else ""
                        )
                        if name:
                            entries.append(name)
                            sources.append({
                                "type": "shared_entry_scope",
                                "scope_id": scope_id,
                                "group_id": str(group.get("group_id", "")) or None,
                                "entry": name,
                            })
        elif isinstance(case.get("entry_branches"), list):
            common = str(case.get("common_entry") or "").strip()
            if common:
                entries.append(common)
                sources.append({"type": "common_entry", "entry": common})
            for branch in case["entry_branches"]:
                name = (
                    str(branch.get("entry_name", "")).strip()
                    if isinstance(branch, dict) else ""
                )
                if name:
                    entries.append(name)
                    sources.append({
                        "type": "entry_branch",
                        "branch_id": str(branch.get("branch_id", "")) or None,
                        "entry": name,
                    })
        elif str(case.get("common_entry") or "").strip():
            name = str(case["common_entry"]).strip()
            entries.append(name)
            sources.append({"type": "common_entry", "entry": name})
        else:
            module_1 = str(case.get("module_level_1") or "").strip()
            module_2 = str(case.get("module_level_2") or "").strip()
            if module_1 and module_2:
                # The renderer emits this exact two-level path.  Both the leaf and
                # its fully-qualified path are deterministic identities; no fuzzy
                # matching, suffix stripping, or business-specific alias is used.
                for variant, name in (
                    ("leaf", module_2),
                    ("qualified_path", f"{module_1}{module_2}"),
                ):
                    if name not in entries:
                        entries.append(name)
                        sources.append({
                            "type": "module_path",
                            "variant": variant,
                            "module_level_1": module_1,
                            "module_level_2": module_2,
                            "entry": name,
                        })

        result[tc_id] = {
            "dimension": str(case.get("dimension", "")),
            "scope_ids": scope_ids,
            "entries": list(dict.fromkeys(entries)),
            "sources": sources,
        }
    return result


def validate_entry_coverage_consistency(
    risk: dict[str, Any],
    testcase: dict[str, Any],
    outline: Outline | None,
    *,
    profile: str = PROFILE_FORMAL,
) -> list[dict[str, str]]:
    """Validate declared Risk entries against structural TC and XMind coverage."""

    issues: list[dict[str, str]] = []
    cases = {
        str(case.get("tc_id")): case
        for case in testcase.get("cases", [])
        if isinstance(case, dict)
    }
    scope = testcase.get("shared_entry_scope")
    effective_coverage = build_effective_entry_coverage(testcase)

    def add(
        code: str,
        pointer: str,
        message: str,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        issues.append(make_issue(
            "entry_coverage", code, pointer, message, details=details,
        ))

    ambiguous_patterns = (
        re.compile(r"分别(?:进入|打开)"),
        re.compile(r"进入[^，。；\n]*[/／][^，。；\n]*"),
        re.compile(r"多个弹窗"),
        re.compile(r"查看[^，。；\n]*、[^，。；\n]*入口"),
    )
    for case_index, case in enumerate(testcase.get("cases", [])):
        if not isinstance(case, dict):
            continue
        action_fields: list[tuple[str, Any]] = [
            (f"/testcase/cases/{case_index}/common_entry", case.get("common_entry")),
            (f"/testcase/cases/{case_index}/steps", case.get("steps", [])),
        ]
        # Explicit entry branches are already the normalized authority. Their
        # steps may navigate from a common setup page into the named branch;
        # reinterpreting that text here recreates the Draft ambiguity we resolved.
        for pointer, value in action_fields:
            texts = value if isinstance(value, list) else [value]
            for text in texts:
                if isinstance(text, str) and any(
                    pattern.search(text) for pattern in ambiguous_patterns
                ):
                    add(
                        "AMBIGUOUS_MULTI_ENTRY_STEP",
                        pointer,
                        "多个真实入口必须在首次 Preflight 前拆成平级入口分支或独立 TC："
                        + text,
                    )

    if profile == PROFILE_LOCAL:
        for index, item in enumerate(risk.get("risk_items", [])):
            if not isinstance(item, dict):
                continue
            risk_id = str(item.get("risk_id"))
            linked = [cases[tc_id] for tc_id in item.get("testcase_ids", []) if tc_id in cases]
            has_expected = any(
                case.get("expected_results")
                or any(branch.get("expected_results") for branch in case.get("entry_branches", []))
                for case in linked
            )
            if not linked or not has_expected:
                add(
                    "RISK_ENTRY_NOT_COVERED",
                    f"/risk/risk_items/{index}/testcase_ids",
                    f"Risk {risk_id} Local 覆盖缺少关联 TC 或可观察预期",
                )
        return issues

    for index, item in enumerate(risk.get("risk_items", [])):
        if not isinstance(item, dict):
            continue
        risk_id = str(item.get("risk_id"))
        pointer = f"/risk/risk_items/{index}"
        raw_declared = [
            str(value).strip() for value in item.get("business_entries", [])
            if str(value).strip()
        ]
        declared = {_entry_identity(value)[0] for value in raw_declared}
        suffixed_declared = [
            value for value in raw_declared if _entry_identity(value)[1] is not None
        ]
        declared_conditions = {
            str(value).strip()
            for value in item.get("conditions", [])
            if str(value).strip()
        }
        if item.get("business_entry") not in raw_declared:
            add(
                "BUSINESS_ENTRY_COUNT_MISMATCH",
                f"{pointer}/business_entry",
                f"Risk {risk_id} 主入口不在 business_entries：{item.get('business_entry')}",
            )
        if len(raw_declared) != len(declared) or suffixed_declared:
            add(
                "BUSINESS_ENTRY_COUNT_MISMATCH",
                f"{pointer}/business_entries",
                f"Risk {risk_id} business_entries 必须只声明稳定业务入口，"
                f"不得包含环境后缀或环境后缀重复；声明={raw_declared}",
            )
        condition_entries = [
            value for value in raw_declared
            if _looks_like_condition_entry(value, declared_conditions)
        ]
        if condition_entries:
            add(
                "CONDITION_USED_AS_BUSINESS_ENTRY",
                f"{pointer}/business_entries",
                f"Risk {risk_id} 将条件或场景误写为业务入口：{condition_entries}",
            )
        reason = str(item.get("disposition_reason", ""))
        stated_counts = {
            int(match) for match in _DECLARED_ENTRY_COUNT_RE.findall(reason)
        }
        if stated_counts and stated_counts != {len(declared)}:
            add(
                "BUSINESS_ENTRY_COUNT_MISMATCH",
                f"{pointer}/disposition_reason",
                f"Risk {risk_id} 文本声明入口数={sorted(stated_counts)}，"
                f"结构化 business_entries={len(declared)}",
            )
        linked_cases = [
            cases[tc_id] for tc_id in item.get("testcase_ids", [])
            if tc_id in cases
        ]
        actual_by_base: dict[str, set[str]] = {}
        uses_scope = False
        actual_raw: list[str] = []
        for case in linked_cases:
            environments = _case_environments(case)
            coverage = effective_coverage.get(str(case.get("tc_id")), {})
            names = [str(value) for value in coverage.get("entries", [])]
            uses_scope = uses_scope or bool(coverage.get("scope_ids"))
            for name in names:
                if not name:
                    continue
                actual_raw.append(name)
                base, environment = _entry_identity(name)
                covered_environments = actual_by_base.setdefault(base, set())
                if environments:
                    covered_environments.update(environments)
                else:
                    covered_environments.add(environment or "unspecified")
        if "shared_entry_scope" in reason and not uses_scope:
            add(
                "SHARED_ENTRY_SCOPE_DECLARED_BUT_MISSING",
                f"{pointer}/disposition_reason",
                f"Risk {risk_id} 文本声明 shared_entry_scope，但关联 TC 未引用真实共享范围",
            )
        # A linked shared scope is the entry authority for that Risk→TC mapping.
        # Without one, keep enforcing the ordinary Risk.business_entries contract.
        def covered_by_evidence_alias(entry: str) -> bool:
            compact = re.sub(r"[\s/／－—_()（）“”'\"·]+", "", entry)
            return any(
                min(len(compact), len(re.sub(r"[\s/／－—_()（）“”'\"·]+", "", actual))) >= 4
                and (
                    compact in re.sub(r"[\s/／－—_()（）“”'\"·]+", "", actual)
                    or re.sub(r"[\s/／－—_()（）“”'\"·]+", "", actual) in compact
                )
                for actual in actual_by_base
            )

        missing = [] if uses_scope else sorted(
            entry for entry in declared
            if entry not in actual_by_base and not covered_by_evidence_alias(entry)
        )
        expected_environments = {
            int(match) for match in _DECLARED_ENVIRONMENT_COUNT_RE.findall(reason)
        }
        environment_missing: list[str] = []
        if expected_environments:
            expected = max(expected_environments)
            environment_missing = sorted(
                entry for entry in declared
                if len(actual_by_base.get(entry, set()) - {"unspecified"}) < expected
            )
        if missing or environment_missing:
            linked_tc_ids = [str(case.get("tc_id")) for case in linked_cases]
            effective_entries = {
                tc_id: effective_coverage.get(tc_id, {}).get("entries", [])
                for tc_id in linked_tc_ids
            }
            scope_ids = sorted({
                scope_value
                for tc_id in linked_tc_ids
                for scope_value in effective_coverage.get(tc_id, {}).get("scope_ids", [])
            })
            coverage_sources = {
                tc_id: effective_coverage.get(tc_id, {}).get("sources", [])
                for tc_id in linked_tc_ids
            }
            add(
                "RISK_ENTRY_NOT_COVERED",
                f"{pointer}/business_entries",
                f"Risk {risk_id} 缺失入口={missing}；"
                f"环境覆盖不足={environment_missing}；"
                f"实际覆盖={effective_entries}",
                details={
                    "risk_id": risk_id,
                    "required_entries": sorted(declared),
                    "linked_tc_ids": linked_tc_ids,
                    "effective_entries": effective_entries,
                    "missing_entries": missing,
                    "environment_missing_entries": environment_missing,
                    "scope_ids": scope_ids,
                    "coverage_sources": coverage_sources,
                },
            )

    declared_by_risk = {
        str(item.get("risk_id")): {
            _entry_identity(value)[0]
            for value in item.get("business_entries", [])
        }
        for item in risk.get("risk_items", [])
        if isinstance(item, dict)
    }
    conditions_by_risk = {
        str(item.get("risk_id")): {
            str(value).strip()
            for value in item.get("conditions", [])
            if str(value).strip()
        }
        for item in risk.get("risk_items", [])
        if isinstance(item, dict)
    }
    for index, case in enumerate(testcase.get("cases", [])):
        if not isinstance(case, dict):
            continue
        allowed = set().union(*(
            declared_by_risk.get(str(risk_id), set())
            for risk_id in case.get("risk_ids", [])
        ))
        linked_conditions = set().union(*(
            conditions_by_risk.get(str(risk_id), set())
            for risk_id in case.get("risk_ids", [])
        ))
        for branch_index, branch in enumerate(case.get("entry_branches", [])):
            if not isinstance(branch, dict):
                continue
            name = str(branch.get("entry_name", "")).strip()
            if _entry_identity(name)[1] is not None:
                add(
                    "ENTRY_NAME_CONTAINS_ENVIRONMENT",
                    f"/testcase/cases/{index}/entry_branches/{branch_index}/entry_name",
                    f"{case.get('tc_id')} entry_name 必须是稳定业务入口，"
                    f"环境应写入 environment_refs：{name}",
                )
            if _looks_like_condition_entry(name, linked_conditions):
                add(
                    "CONDITION_USED_AS_ENTRY_NAME",
                    f"/testcase/cases/{index}/entry_branches/{branch_index}/entry_name",
                    f"{case.get('tc_id')} 将条件或场景误写为 entry_name：{name}",
                )
            if _entry_identity(name)[0] not in allowed:
                add(
                    "TESTCASE_ENTRY_NOT_DECLARED",
                    f"/testcase/cases/{index}/entry_branches/{branch_index}/entry_name",
                    f"{case.get('tc_id')} 入口未在关联 Risk.business_entries 声明：{name}",
                )

    if outline is not None:
        rendered_scope = shared_entry_scope_details(outline)
        if isinstance(scope, dict):
            expected_scope = shared_entry_scope_render_projection(scope)
            if rendered_scope != expected_scope:
                add(
                    "SHARED_ENTRY_SCOPE_NOT_RENDERED",
                    "/testcase/shared_entry_scope",
                    "Testcase shared_entry_scope 未在 XMind Markdown 完整渲染",
                )
        elif rendered_scope is not None:
            add(
                "XMIND_ENTRY_SCOPE_MISMATCH",
                "/xmind/shared_entry_scope",
                "XMind 展示了模型中不存在的 shared_entry_scope",
            )
        rendered_cases = testcase_details(outline, testcase)
        for index, case in enumerate(testcase.get("cases", [])):
            if not isinstance(case, dict):
                continue
            expected_names = [
                str(branch.get("entry_name"))
                for branch in case.get("entry_branches", [])
                if isinstance(branch, dict)
            ]
            actual_names = [
                str(branch.get("entry_name"))
                for branch in rendered_cases.get(str(case.get("tc_id")), {}).get(
                    "entry_branches", []
                )
            ]
            if expected_names != actual_names:
                add(
                    "XMIND_ENTRY_SCOPE_MISMATCH",
                    f"/testcase/cases/{index}/entry_branches",
                    f"{case.get('tc_id')} 模型入口={expected_names}，XMind入口={actual_names}",
                )
    return issues


def preflight_models_and_rendering(
    root: Path,
    models: BuiltModels,
    report_text: str,
    markdown_text: str,
    outline: Outline | None = None,
    *,
    profile: str = "local",
) -> tuple[list[dict[str, str]], Outline | None]:
    issues: list[dict[str, str]] = []
    model_errors = validate_loaded_models(
        models.requirement,
        models.diff,
        models.risk,
        models.testcase,
        evidence_root=root,
        profile=profile,
    )
    model_issues = model_issues_from_messages(model_errors)
    facts = models.requirement.get("facts", [])
    risks = models.risk.get("risk_items", [])
    cases = models.testcase.get("cases", [])
    criteria = models.requirement.get("acceptance_criteria", [])
    for issue in model_issues:
        if issue.get("artifact") != "requirement_model" or not str(issue.get("error_code", "")).startswith("EVIDENCE_"):
            continue
        match = re.match(r"/facts/(\d+)", str(issue.get("json_pointer", "")))
        if not match or int(match.group(1)) >= len(facts):
            continue
        fact = facts[int(match.group(1))]
        fact_id = str(fact.get("fact_id"))
        affected_risks = [str(risk.get("risk_id")) for risk in risks if fact_id in risk.get("fact_ids", [])]
        criterion_ids = {str(item.get("criterion_id")) for item in criteria if fact_id in item.get("fact_ids", [])}
        affected_cases = [
            str(case.get("tc_id")) for case in cases
            if set(case.get("risk_ids", [])) & set(affected_risks)
            or set(case.get("requirement_ids", [])) & criterion_ids
        ]
        issue["details"].update({
            "root_cause_id": f"{fact_id}:evidence", "root_cause_object": fact_id,
            "source_field": "evidence_references", "current_value": fact.get("evidence_references", []),
            "expected_value": "at least one authentic and locatable Requirement Evidence",
            "affected_objects": [*affected_risks, *affected_cases],
            "suggested_fix_location": f"Requirement Fact {fact_id}",
        })
    issues.extend(model_issues)
    if outline is None:
        try:
            outline = validate_markdown_text(
                markdown_text, "<generated-testcase-markdown>"
            )
        except ValueError as exc:
            issues.append({
                "artifact": "xmind_markdown",
                "json_pointer": "/",
                "error_code": "XMIND_MARKDOWN_PREFLIGHT_FAILED",
                "message": str(exc),
            })
    issues.extend(validate_entry_coverage_consistency(
        models.risk, models.testcase, outline, profile=profile
    ))
    if outline is not None:
        model_order = [
            str(case.get("tc_id"))
            for case in models.testcase.get("cases", [])
            if isinstance(case, dict)
        ]
        outline_order = [node.title for node in outline.tc_nodes]
        if outline_order != model_order:
            issues.append({
                "artifact": "xmind_markdown",
                "json_pointer": "/testcase/cases",
                "error_code": "TESTCASE_ORDER_MISMATCH",
                "message": f"Model TC 顺序={model_order}，Ordered Outline={outline_order}",
            })
        issues.extend(validate_expected_results_consistency(
            models.testcase, outline
        ))
    required_sections = [
        "报告模式：", "Schema Version:", "Rule Version:", "# 本次分析范围",
        "## 规则拆解", "## 证据来源", "## 待确认点", "## 风险点",
        "## 测试维度扫描", "## 测试点摘要", "追踪矩阵",
    ]
    for marker in required_sections:
        if marker not in report_text:
            issues.append({
                "artifact": "analysis_report",
                "json_pointer": "/",
                "error_code": "REPORT_SECTION_MISSING",
                "message": f"缺少固定内容：{marker}",
            })
    if outline is not None:
        trace_errors, warnings, _ = validate_traceability_mapping(
            report_text,
            "combined" if models.diff is not None else "requirement",
            outline,
            models.risk,
            models.testcase,
        )
        issues.extend(make_issue(
            "traceability", "TRACEABILITY_MAPPING_MISMATCH", "/", error
        ) for error in trace_errors)
        issues.extend({
            "artifact": "traceability",
            "json_pointer": "/",
            "error_code": "TRACEABILITY_PREFLIGHT_WARNING",
            "message": warning,
        } for warning in warnings)
    return deduplicate_issues(issues), outline


def build_manifest_data(
    root: Path,
    *,
    models: BuiltModels,
    artifact_id: str,
    source_id: str,
    source_type: str,
    source_files: list[str],
    report_path: str,
    requirement_path: str,
    diff_path: str | None,
    risk_path: str,
    testcase_path: str,
    xmind_md_path: str,
    xmind_path: str,
    relation: str,
    supersedes: str | None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    version = read_rule_version(root)
    summary = summarize_confirmations(models.requirement)
    cases = models.testcase.get("cases", [])
    risks = models.risk.get("risk_items", [])
    data = {
        "schema_version": SCHEMA_VERSION,
        "artifact_id": artifact_id,
        "source_type": source_type,
        "source_id": source_id,
        "source_files": source_files,
        "source_snapshot_path": None,
        "source_hash_algorithm": "sha256",
        "source_hash": stable_source_hash(root, source_files),
        "requirement_id": source_id,
        "commit_range": None,
        "rule_version": version,
        "generated_at": generated_at or datetime.now(
            ZoneInfo("Asia/Shanghai")
        ).strftime("%Y-%m-%d %H:%M:%S"),
        "generated_timezone": "Asia/Shanghai",
        "report_mode": "combined" if models.diff is not None else "requirement",
        "report_path": report_path,
        "analysis_model_paths": [
            requirement_path,
            *([diff_path] if diff_path else []),
        ],
        "risk_matrix_path": risk_path,
        "testcase_model_path": testcase_path,
        "xmind_md_path": xmind_md_path,
        "xmind_path": xmind_path,
        "draft_report_path": None,
        "draft_risk_matrix_path": None,
        "draft_testcase_model_path": None,
        "draft_xmind_md_path": None,
        "case_count": len(cases),
        "branch_count": models.testcase.get("branch_count", 0),
        "execution_instance_count": models.testcase.get("execution_instance_count", 0),
        "p0_count": sum(case.get("test_priority") == "P0" for case in cases),
        "p0_risk_count": sum(item.get("test_priority") == "P0" for item in risks),
        "p0_case_count": sum(case.get("test_priority") == "P0" for case in cases),
        "pending_count": summary["pending_count"],
        "blocking_pending_count": summary["blocking_pending_count"],
        "nonblocking_pending_count": summary["nonblocking_pending_count"],
        "suggested_pending_count": summary["suggested_pending_count"],
        "validation_status": "passed",
        "lifecycle_status": "active",
        "relation": relation,
        "supersedes": supersedes,
        "failure_reason": None,
        "pending_reason": None,
    }
    errors = validate_schema_shape(data, manifest_schema(version))
    if errors:
        raise ValueError("Manifest 预检失败：" + "；".join(errors))
    return data


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", delete=False, dir=path.parent, suffix=".qa.tmp",
            newline="\n",
        ) as handle:
            handle.write(text)
            temporary = Path(handle.name)
        temporary.replace(path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
