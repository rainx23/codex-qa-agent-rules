"""One normalization pass, one preflight and one final validation."""

from __future__ import annotations

import re
import json
from pathlib import Path
from typing import Any

from qa_validation import DIMENSIONS, validate_markdown_file, validate_xmind_pair
from file_hash_utils import stable_file_content_hash

from .document import BuildDocument


TC_RE = re.compile(r"^TC\d{3}$")
TRACE_TC_RE = re.compile(r"^## (TC\d{3})(?:\s+.*)?$", re.MULTILINE)
TRACE_SOURCE_RE = re.compile(
    r"^- Source: `([^`]+)`\n- SHA-256: (sha256:[0-9a-f]{64})\n- Excerpt: (.+)$",
    re.MULTILINE,
)
FORBIDDEN_EVIDENCE_NAMES = {
    "generation-report.md", "evidence-traceability.md", "testcase.xmind.md",
    "testcase.xmind", "build-draft.json", "regression-result.json",
}
TEXT_SOURCE_SUFFIXES = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".sql", ".log",
    ".diff", ".patch", ".java", ".py",
}
BINARY_SOURCE_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf", ".docx", ".xlsx",
    ".xls", ".xmind", ".zip",
}
FORBIDDEN_LABELS = ("前置条件", "操作步骤", "预期结果", "优先级")
DIMENSION_SCOPE_STATUSES = frozenset({"included", "excluded", "not_applicable"})
REQUIREMENT_FACT_TYPES = frozenset({
    "execution_scope", "entry", "field", "behavior", "scenario", "exclusion",
})
REQUIREMENT_FACT_STATUSES = frozenset({"required", "superseded"})
SOURCE_INVENTORY_TYPES = frozenset({"entry", "field", "scenario", "execution_scope"})
CANDIDATE_RESOLUTIONS = frozenset({"consistent", "compatible", "conflict", "unknown"})
CANDIDATE_EVIDENCE_KINDS = frozenset({"explicit", "example", "confirmation"})
EXPLICIT_SOURCE_LIST_RE = re.compile(r"^\s*(?:\d+\.\s+|-\s+)(?P<item>.+?)\s*$")


def normalize_once(document: BuildDocument) -> None:
    """Establish canonical testcase order, assign IDs and build one outline."""

    _normalize_dimension_scope(document)
    document.testcases[:] = _canonical_testcase_order(document.testcases)
    for index, testcase in enumerate(document.testcases, 1):
        testcase["testcase_id"] = f"TC{index:03d}"
        testcase.setdefault("internal_tags", [])
    document.ordered_outline = [] if _requirement_shape_issues(document) else _build_outline(document)
    document.generation_metadata["normalization_count"] = 1


def _normalize_dimension_scope(document: BuildDocument) -> None:
    if not document.dimension_scope:
        used = {
            testcase.get("primary_dimension")
            for testcase in document.testcases
            if testcase.get("primary_dimension") in DIMENSIONS
        }
        document.dimension_scope = [
            {
                "dimension": dimension,
                "status": "included" if dimension in used else "not_applicable",
                "reason": (
                    "兼容旧 Draft：已有 Testcase 使用该主维度"
                    if dimension in used
                    else "兼容旧 Draft：当前 Testcase 未使用该主维度"
                ),
            }
            for dimension in DIMENSIONS
        ]
        document.generation_metadata["dimension_scope_mode"] = "legacy_derived"
        return
    order = {dimension: index for index, dimension in enumerate(DIMENSIONS)}
    document.dimension_scope.sort(
        key=lambda item: order.get(item.get("dimension"), len(DIMENSIONS))
    )
    document.generation_metadata["dimension_scope_mode"] = "explicit"


def _outline_group_title(testcase: dict[str, Any]) -> str:
    path = testcase.get("business_path") or [testcase["test_point"]]
    return str(path[0]).strip()


def _canonical_testcase_order(testcases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Match the Outline's dimension and first-seen top-level node traversal."""

    dimension_order = {name: index for index, name in enumerate(DIMENSIONS)}
    dimension_sorted = sorted(
        testcases,
        key=lambda testcase: dimension_order.get(
            testcase.get("primary_dimension"), len(DIMENSIONS)
        ),
    )
    canonical: list[dict[str, Any]] = []
    for dimension in dict.fromkeys(
        testcase.get("primary_dimension") for testcase in dimension_sorted
    ):
        buckets: list[list[dict[str, Any]]] = []
        grouped_buckets: dict[str, list[dict[str, Any]]] = {}
        for testcase in (
            item for item in dimension_sorted
            if item.get("primary_dimension") == dimension
        ):
            if testcase.get("layout", "grouped") == "grouped":
                group = _outline_group_title(testcase)
                bucket = grouped_buckets.get(group)
                if bucket is None:
                    bucket = []
                    grouped_buckets[group] = bucket
                    buckets.append(bucket)
                bucket.append(testcase)
            else:
                buckets.append([testcase])
        canonical.extend(testcase for bucket in buckets for testcase in bucket)
    return canonical


def _step_nodes(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for step in steps:
        result.append({
            "title": str(step.get("action", "")).strip(),
            "children": [
                {"title": str(expected).strip(), "children": []}
                for expected in step.get("expected_results", [])
            ],
        })
    return result


def _case_node(testcase: dict[str, Any]) -> dict[str, Any]:
    layout = testcase.get("layout", "grouped")
    path = [str(value).strip() for value in testcase.get("business_path", []) if str(value).strip()]
    branches = testcase.get("entry_branches") or []
    step_children = (
        [{"title": branch["name"], "children": _step_nodes(branch.get("steps", []))} for branch in branches]
        if branches else _step_nodes(testcase.get("steps", []))
    )
    point = {"title": testcase["test_point"], "children": step_children}
    tc = {"title": testcase["testcase_id"], "children": [point]}
    if layout == "direct":
        children = step_children
        for title in reversed(path or [testcase["test_point"], "通用场景"]):
            children = [{"title": title, "children": children}]
        tc["children"] = children
        return tc
    return tc


def _build_outline(document: BuildDocument) -> list[dict[str, Any]]:
    root: dict[str, Any] = {"title": document.requirement["title"], "children": []}
    shared = document.requirement.get("shared_entry_scope")
    if shared:
        root["children"].append({
            "title": "适用入口（以下全部TC均需逐项执行）",
            "children": [
                {"title": section["name"], "children": [
                    {"title": group["name"], "children": [
                        {"title": entry, "children": []} for entry in group.get("entries", [])
                    ]} for group in section.get("groups", [])
                ]} for section in shared
            ],
        })
    for dimension in DIMENSIONS:
        cases = [item for item in document.testcases if item.get("primary_dimension") == dimension]
        if not cases:
            continue
        dimension_node = {"title": dimension, "children": []}
        for testcase in cases:
            node = _case_node(testcase)
            if testcase.get("layout", "grouped") == "grouped":
                group = _outline_group_title(testcase)
                existing = next((item for item in dimension_node["children"] if item["title"] == group), None)
                if existing is None:
                    existing = {"title": group, "children": []}
                    dimension_node["children"].append(existing)
                existing["children"].append(node)
            else:
                dimension_node["children"].append(node)
        root["children"].append(dimension_node)
    return [root]


def normalize_evidence_text(value: str) -> str:
    """Normalize layout-only differences without changing source wording."""

    return re.sub(r"\s+", " ", value.replace("\r\n", "\n").replace("\r", "\n").strip())


def classify_source(path: Path) -> str:
    """Classify known text sources; binary and unknown files stay unread."""

    suffix = path.suffix.lower()
    if suffix in TEXT_SOURCE_SUFFIXES:
        return "text"
    if suffix in BINARY_SOURCE_SUFFIXES:
        return "binary"
    return "binary"


def read_text_source(path: Path) -> str | None:
    if classify_source(path) != "text":
        return None
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Text source is not valid UTF-8: {path}") from exc


def _validate_testcase_evidence(
    testcase: dict[str, Any], source_paths: set[Path], issues: list[dict[str, str]],
    source_texts: dict[Path, str | None] | None = None,
) -> None:
    tc_id = str(testcase.get("testcase_id", "unknown testcase"))
    refs = testcase.get("source_refs")
    if not isinstance(refs, list) or not refs:
        issues.append({"code": "TC_SOURCE_REF_MISSING", "message": f"{tc_id}: source_refs is required"})
        return
    has_verified_text = False
    binary_names: list[str] = []
    for ref in refs:
        raw_path = str(ref.get("path", "")).strip() if isinstance(ref, dict) else ""
        excerpt = str(ref.get("excerpt", "")).strip() if isinstance(ref, dict) else ""
        if not raw_path:
            issues.append({"code": "TC_SOURCE_INVALID", "message": f"{tc_id}: source path is required"})
            continue
        path = Path(raw_path).resolve()
        forbidden = path.name.lower() in FORBIDDEN_EVIDENCE_NAMES or ".qa-work" in path.parts
        if forbidden or path not in source_paths or not path.is_file():
            issues.append({"code": "EVIDENCE_SOURCE_MISSING", "message": f"{tc_id}: invalid source {raw_path}"})
            continue
        source_text = source_texts.get(path) if source_texts is not None else read_text_source(path)
        if source_text is None:
            binary_names.append(path.name)
            continue
        if not excerpt:
            issues.append({"code": "TC_EXCERPT_MISSING", "message": f"{tc_id}: excerpt is empty for {path.name}"})
            continue
        if normalize_evidence_text(excerpt) not in normalize_evidence_text(source_text):
            issues.append({
                "code": "TC_EXCERPT_NOT_FOUND",
                "message": f"{tc_id}: excerpt not found in source {path.name}",
            })
            continue
        has_verified_text = True
    if not has_verified_text:
        detail = (
            f"; binary attachment cannot satisfy excerpt validation: {', '.join(binary_names)}"
            if binary_names else ""
        )
        issues.append({
            "code": "TC_SOURCE_INVALID",
            "message": f"{tc_id}: no verifiable text source found{detail}",
        })


def preflight_once(
    document: BuildDocument, source_paths: set[Path],
    source_texts: dict[Path, str | None] | None = None,
) -> list[dict[str, str]]:
    issues = _requirement_shape_issues(document)
    if issues:
        document.generation_metadata["preflight_count"] = 1
        return issues
    _validate_fact_candidate_groups(document, issues)
    if document.blocking_questions:
        issues.append({"code": "UNRESOLVED_BLOCKING", "message": "存在未解决的真实业务阻断项"})
    if not document.testcases:
        issues.append({"code": "NO_TESTCASE", "message": "BuildDocument 没有 Testcase"})
    _validate_dimension_scope(document, issues)
    _validate_requirement_coverage(document, source_paths, issues, source_texts)
    _validate_scenario_contract(document, issues)
    for testcase in document.testcases:
        dimension = testcase.get("primary_dimension")
        if dimension not in DIMENSIONS:
            issues.append({"code": "INVALID_PRIMARY_DIMENSION", "message": str(dimension)})
        steps = testcase.get("steps", [])
        branches = testcase.get("entry_branches") or []
        if branches:
            steps = [step for branch in branches for step in branch.get("steps", [])]
            if len(branches) > 1 and any(not branch.get("name") for branch in branches):
                issues.append({"code": "ENTRY_BRANCH_NOT_EXECUTABLE", "message": testcase.get("test_point", "")})
        if not steps or any(not str(step.get("action", "")).strip() for step in steps):
            issues.append({"code": "NON_EXECUTABLE_STEP", "message": testcase.get("test_point", "")})
        if any(not step.get("expected_results") or any(not str(value).strip() for value in step.get("expected_results", [])) for step in steps):
            issues.append({"code": "UNOBSERVABLE_EXPECTED", "message": testcase.get("test_point", "")})
        _validate_testcase_evidence(testcase, source_paths, issues, source_texts)
    _validate_outline_shape(
        document.ordered_outline,
        issues,
        [str(testcase.get("testcase_id", "")) for testcase in document.testcases],
    )
    document.generation_metadata["preflight_count"] = 1
    return issues


def _validate_fact_candidate_groups(document: BuildDocument, issues: list[dict[str, str]]) -> None:
    required = {str(item.get("fact_id", "")) for item in document.requirement_facts if item.get("status", "required") == "required"}
    questions = {str(item.get("question", "")).strip() for item in document.blocking_questions}
    for group in document.fact_candidate_groups:
        slot, fact_type = str(group.get("semantic_slot", "")).strip(), str(group.get("fact_type", "")).strip()
        resolution, impact = group.get("resolution"), group.get("material_impact")
        candidates, refs = group.get("candidates"), group.get("final_fact_refs", [])
        valid_candidates = isinstance(candidates, list) and bool(candidates) and all(
            isinstance(item, dict) and "value" in item and isinstance(item.get("source_ref"), dict)
            and item.get("evidence_kind") in CANDIDATE_EVIDENCE_KINDS for item in candidates
        )
        if not slot or fact_type not in REQUIREMENT_FACT_TYPES or resolution not in CANDIDATE_RESOLUTIONS or not isinstance(impact, bool) or not valid_candidates or not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs):
            issues.append({"code": "REQUIREMENT_FACT_INVALID", "message": f"candidate group {slot or '<empty>'}: invalid structure"}); continue
        unknown_refs = set(refs) - {str(item.get("fact_id", "")) for item in document.requirement_facts}
        if unknown_refs:
            issues.append({"code": "REQUIREMENT_FACT_INVALID", "message": f"candidate group {slot}: unknown final_fact_refs"}); continue
        if resolution in {"conflict", "unknown"} and impact:
            question = str(group.get("blocking_question", "")).strip()
            if not question or question not in questions:
                issues.append({"code": "REQUIREMENT_FACT_INVALID", "message": f"candidate group {slot}: unresolved material result requires matching blocking_question"})
            if required.intersection(refs):
                issues.append({"code": "REQUIREMENT_FACT_INVALID", "message": f"candidate group {slot}: unresolved material result cannot produce required Final Fact"})


def _requirement_shape_issues(document: BuildDocument) -> list[dict[str, str]]:
    requirement, issues = document.requirement, []
    def invalid(message: str) -> None:
        issues.append({"code": "REQUIREMENT_FACT_INVALID", "message": message})

    if "analysis_sections" in requirement:
        sections = requirement["analysis_sections"]
        if not isinstance(sections, list) or any(not isinstance(item, dict) for item in sections):
            invalid("analysis_sections 必须是由对象组成的数组，每项包含字符串 title 和 content。")
        elif any(not isinstance(item.get("title"), str) or not isinstance(item.get("content"), str) for item in sections):
            invalid("analysis_sections 每项都必须包含字符串 title 和 content。")
    if "confirmed_scope" in requirement:
        scope = requirement["confirmed_scope"]
        if not isinstance(scope, list) or any(not isinstance(item, str) for item in scope):
            invalid("confirmed_scope 必须是字符串数组。")
    if "shared_entry_scope" in requirement:
        shared = requirement["shared_entry_scope"]
        if not isinstance(shared, list) or any(not isinstance(section, dict) for section in shared):
            invalid("shared_entry_scope 必须是 section 对象数组，每个 section 包含字符串 name 和 groups 数组。")
        else:
            for section in shared:
                groups = section.get("groups")
                if not isinstance(section.get("name"), str) or not isinstance(groups, list) or any(not isinstance(group, dict) for group in groups):
                    invalid("shared_entry_scope section 必须包含字符串 name 和 group 对象数组 groups。")
                    continue
                for group in groups:
                    entries, mapping = group.get("entries"), group.get("entry_fact_refs", {})
                    if not isinstance(group.get("name"), str) or not isinstance(entries, list) or any(not isinstance(entry, str) for entry in entries):
                        invalid("shared_entry_scope group 必须包含字符串 name 和字符串数组 entries。")
                    if not isinstance(mapping, dict) or any(not isinstance(key, str) or not isinstance(value, str) for key, value in mapping.items()):
                        invalid("entry_fact_refs 必须是「入口名称 → Requirement Fact ID」字符串对象映射。")
    return issues


def _validate_dimension_scope(
    document: BuildDocument, issues: list[dict[str, str]],
) -> None:
    scope: dict[str, str] = {}
    for item in document.dimension_scope:
        dimension = str(item.get("dimension", "")).strip()
        status = str(item.get("status", "")).strip()
        reason = str(item.get("reason", "")).strip()
        if dimension not in DIMENSIONS:
            issues.append({
                "code": "DIMENSION_SCOPE_INVALID",
                "message": f"invalid dimension: {dimension or '<empty>'}",
            })
            continue
        if dimension in scope:
            issues.append({
                "code": "DIMENSION_SCOPE_INVALID",
                "message": f"duplicate dimension: {dimension}",
            })
            continue
        if status not in DIMENSION_SCOPE_STATUSES:
            issues.append({
                "code": "DIMENSION_SCOPE_INVALID",
                "message": f"{dimension}: invalid status {status or '<empty>'}",
            })
            continue
        if not reason:
            issues.append({
                "code": "DIMENSION_SCOPE_INVALID",
                "message": f"{dimension}: reason is required",
            })
        scope[dimension] = status
    missing = [dimension for dimension in DIMENSIONS if dimension not in scope]
    if missing:
        issues.append({
            "code": "DIMENSION_SCOPE_INCOMPLETE",
            "message": f"missing dimensions: {', '.join(missing)}",
        })
    for testcase in document.testcases:
        dimension = testcase.get("primary_dimension")
        status = scope.get(str(dimension))
        if status == "excluded":
            issues.append({
                "code": "EXCLUDED_DIMENSION_HAS_TESTCASE",
                "message": f"{dimension}: {testcase.get('test_point', '')}",
            })
        elif status == "not_applicable":
            issues.append({
                "code": "TESTCASE_OUTSIDE_DIMENSION_SCOPE",
                "message": f"{dimension}: {testcase.get('test_point', '')}",
            })


def _source_ref_key(ref: dict[str, Any]) -> tuple[Path, str] | None:
    path = str(ref.get("path", "")).strip()
    excerpt = normalize_evidence_text(str(ref.get("excerpt", "")))
    return (Path(path).resolve(), excerpt) if path and excerpt else None


def _string_refs(
    value: Any, owner: str, facts: dict[str, dict[str, Any]], issues: list[dict[str, str]],
) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        issues.append({
            "code": "REQUIREMENT_FACT_INVALID",
            "message": f"{owner}: requirement_fact_refs must be string IDs",
        })
        return []
    result: list[str] = []
    for fact_id in value:
        if fact_id not in facts:
            issues.append({
                "code": "UNKNOWN_REQUIREMENT_FACT_REF",
                "message": f"{owner}: {fact_id}",
            })
        else:
            result.append(fact_id)
    return result


def _explicit_item_key(value: Any) -> str:
    return re.sub(r"\s+", "", normalize_evidence_text(str(value))).rstrip("：:").casefold()


def _validate_source_inventory(
    document: BuildDocument, required: dict[str, dict[str, Any]],
    source_paths: set[Path], source_texts: dict[Path, str | None] | None,
    issues: list[dict[str, str]],
) -> None:
    if not document.source_inventory:
        return
    labels = {"entry": "入口", "field": "字段", "scenario": "场景", "execution_scope": "执行范围"}
    for fact_type, spec in document.source_inventory.items():
        if fact_type not in SOURCE_INVENTORY_TYPES:
            issues.append({
                "code": "REQUIREMENT_FACT_INVALID",
                "message": f"source_inventory {fact_type}: unsupported type",
            })
            continue
        if not isinstance(spec, dict):
            issues.append({
                "code": "REQUIREMENT_FACT_INVALID",
                "message": "当前明确需求清单缺少 items/source_refs 对象结构，无法验证其是否完整，请重新生成需求分析结果。",
            })
            continue
        items, refs = spec.get("items"), spec.get("source_refs")
        if not isinstance(items, list) or not items:
            issues.append({
                "code": "REQUIREMENT_FACT_INVALID",
                "message": f"source_inventory {fact_type}: items must be a non-empty string list",
            })
            continue
        evidence_issues: list[dict[str, str]] = []
        _validate_testcase_evidence(
            {"testcase_id": f"source_inventory:{fact_type}", "source_refs": refs},
            source_paths, evidence_issues, source_texts,
        )
        if evidence_issues:
            issues.append({
                "code": "REQUIREMENT_FACT_SOURCE_INVALID",
                "message": f"source_inventory {fact_type}: " + "; ".join(item["message"] for item in evidence_issues),
            })
            continue
        declared_items = [
            match.group("item")
            for ref in refs
            for line in str(ref.get("excerpt", "")).splitlines()
            if (match := EXPLICIT_SOURCE_LIST_RE.fullmatch(line))
        ]
        declared_list_keys = {_explicit_item_key(item) for item in declared_items}
        if not declared_list_keys:
            issues.append({
                "code": "REQUIREMENT_FACT_SOURCE_INVALID",
                "message": f"source_inventory {fact_type}: 指定 Evidence 片段没有支持的显式清单。",
            })
            continue
        fact_titles = {
            _explicit_item_key(item.get("title", ""))
            for item in required.values() if item.get("type") == fact_type
        }
        seen: set[str] = set()
        for item in items:
            key = _explicit_item_key(item) if isinstance(item, str) else ""
            if not key or key in seen:
                issues.append({
                    "code": "REQUIREMENT_FACT_INVALID",
                    "message": f"source_inventory {fact_type}: item must be a unique non-empty string",
                })
                continue
            seen.add(key)
            if key not in declared_list_keys:
                issues.append({
                    "code": "REQUIREMENT_FACT_SOURCE_INVALID",
                    "message": f"当前明确需求清单中的{labels[fact_type]}「{item}」未在指定 Evidence 清单中找到。",
                })
            elif key not in fact_titles:
                issues.append({
                    "code": "REQUIREMENT_FACT_MISSING",
                    "message": f"原始需求明确包含{labels[fact_type]}「{item}」，但当前需求事实清单未包含该项，存在漏测风险，请补充后再继续生成用例。",
                })
        reported: set[str] = set()
        for title in declared_items:
            missing = _explicit_item_key(title)
            if missing in seen or missing in reported:
                continue
            reported.add(missing)
            issues.append({
                "code": "SOURCE_INVENTORY_MISSING",
                "message": f"原始需求指定的{labels[fact_type]}清单明确列出了「{title}」，但当前明确需求清单未包含该项，请重新补齐需求分析结果。",
            })


def _validate_requirement_coverage(
    document: BuildDocument, source_paths: set[Path], issues: list[dict[str, str]],
    source_texts: dict[Path, str | None] | None,
) -> None:
    if not document.requirement_facts:
        has_refs = any(testcase.get("requirement_fact_refs") for testcase in document.testcases)
        has_refs = has_refs or any(item.get("requirement_fact_refs") for item in document.dimension_scope)
        has_refs = has_refs or any(item.get("requirement_fact_refs") for item in document.scenario_requirements)
        if document.source_inventory or document.requirement_fact_inventory or has_refs:
            issues.append({
                "code": "REQUIREMENT_FACT_INVALID",
                "message": "Requirement Fact references or inventory require requirement_facts",
            })
        return

    facts: dict[str, dict[str, Any]] = {}
    root_issue_count = len(issues)
    for item in document.requirement_facts:
        fact_id = str(item.get("fact_id", "")).strip()
        fact_type = str(item.get("type", "")).strip()
        title = str(item.get("title", "")).strip()
        status = str(item.get("status", "required")).strip()
        refs = item.get("source_refs")
        if not fact_id or not title or fact_type not in REQUIREMENT_FACT_TYPES or status not in REQUIREMENT_FACT_STATUSES:
            issues.append({
                "code": "REQUIREMENT_FACT_INVALID",
                "message": f"{fact_id or '<empty>'}: invalid type, title or status",
            })
            continue
        if fact_type == "execution_scope" and "、" in title:
            issues.append({
                "code": "REQUIREMENT_FACT_INVALID",
                "message": f"执行范围「{title}」包含多个并列范围，请在需求事实中拆分为独立 execution_scope。",
            })
            continue
        if fact_id in facts:
            issues.append({
                "code": "REQUIREMENT_FACT_INVALID",
                "message": f"duplicate fact_id: {fact_id}",
            })
            continue
        evidence_issues: list[dict[str, str]] = []
        _validate_testcase_evidence(
            {"testcase_id": fact_id, "source_refs": refs},
            source_paths,
            evidence_issues,
            source_texts,
        )
        if evidence_issues:
            issues.append({
                "code": "REQUIREMENT_FACT_SOURCE_INVALID",
                "message": f"{fact_id}: " + "; ".join(error["message"] for error in evidence_issues),
            })
        facts[fact_id] = item

    if len(issues) > root_issue_count:
        return

    required = {
        fact_id: item for fact_id, item in facts.items()
        if str(item.get("status", "required")) == "required"
    }
    source_inventory_issue_count = len(issues)
    _validate_source_inventory(document, required, source_paths, source_texts, issues)
    if len(issues) > source_inventory_issue_count:
        return
    inventory_issue_count = len(issues)
    if document.requirement_fact_inventory:
        actual = {
            fact_type: sum(1 for item in required.values() if item.get("type") == fact_type)
            for fact_type in REQUIREMENT_FACT_TYPES
        }
        for fact_type, declared in document.requirement_fact_inventory.items():
            if fact_type not in REQUIREMENT_FACT_TYPES or not isinstance(declared, int) or declared < 0:
                issues.append({
                    "code": "REQUIREMENT_FACT_INVENTORY_MISMATCH",
                    "message": f"invalid inventory: {fact_type}={declared}",
                })
            elif actual[fact_type] != declared:
                issues.append({
                    "code": "REQUIREMENT_FACT_INVENTORY_MISMATCH",
                    "message": f"{fact_type}: declared={declared}, actual={actual[fact_type]}",
                })
    if len(issues) > inventory_issue_count:
        return

    testcase_coverage: set[str] = set()
    scope_structure_coverage: dict[str, list[bool]] = {}
    confirmed_scope = [str(item) for item in document.requirement.get("confirmed_scope", [])]
    scope_merge_denied = any(
        marker in item for item in confirmed_scope
        for marker in ("不允许合并", "不可合并", "不能合并", "禁止合并")
    )
    scope_merge_allowed = not scope_merge_denied and any(
        marker in item
        for item in confirmed_scope
        for marker in ("允许合并", "可以合并", "可合并")
    )
    for testcase in document.testcases:
        owner = str(testcase.get("test_point", "testcase"))
        refs = _string_refs(testcase.get("requirement_fact_refs", []), owner, facts, issues)
        testcase_coverage.update(refs)
        scope_refs = [fact_id for fact_id in refs if facts[fact_id].get("type") == "execution_scope"]
        grouped_scope = _outline_group_title(testcase)
        shallow = "\n".join([
            *(str(value) for value in testcase.get("business_path", [])), owner,
        ])
        for fact_id in scope_refs:
            fact = facts[fact_id]
            title = str(fact.get("title", ""))
            if title not in shallow:
                issues.append({
                    "code": "REQUIREMENT_FACT_NOT_COVERED",
                    "message": f"{fact_id}: execution scope is not visible in {owner}",
                })
            scope_structure_coverage.setdefault(fact_id, []).append(
                title in grouped_scope and (len(scope_refs) == 1 or scope_merge_allowed),
            )

    scenario_planning: set[str] = set()
    for scenario in document.scenario_requirements:
        scenario_planning.update(_string_refs(
            scenario.get("requirement_fact_refs", []),
            f"scenario:{scenario.get('scenario_id', '')}", facts, issues,
        ))

    exclusion_planning: set[str] = set()
    for item in document.dimension_scope:
        refs = _string_refs(
            item.get("requirement_fact_refs", []),
            f"dimension:{item.get('dimension', '')}", facts, issues,
        )
        if item.get("status") == "excluded":
            exclusion_planning.update(refs)

    entry_planning: set[str] = set()
    required_entry_ids = {
        fact_id for fact_id, fact in required.items() if fact.get("type") == "entry"
    }
    for testcase in document.testcases:
        branches = testcase.get("entry_branches") or []
        for branch in branches:
            entry_planning.update(_string_refs(
                branch.get("requirement_fact_refs", []),
                f"entry:{branch.get('name', '')}", facts, issues,
            ))
        referenced_entry_ids = [
            fact_id
            for fact_id in testcase.get("requirement_fact_refs", [])
            if fact_id in required_entry_ids
        ]
        if not branches and len(referenced_entry_ids) == 1:
            fact_id = referenced_entry_ids[0]
            visible = "\n".join([*(str(value) for value in testcase.get("business_path", [])), str(testcase.get("test_point", ""))])
            if str(required[fact_id].get("title", "")) in visible:
                entry_planning.add(fact_id)
    for section in document.requirement.get("shared_entry_scope") or []:
        for group in section.get("groups", []):
            entry_names = {str(entry) for entry in group.get("entries", [])}
            mapping = group.get("entry_fact_refs", {})
            if not isinstance(mapping, dict):
                issues.append({
                    "code": "REQUIREMENT_FACT_INVALID",
                    "message": f"shared entry group {group.get('name', '')}: entry_fact_refs must be an object",
                })
                continue
            for entry_name, fact_id in mapping.items():
                refs = _string_refs([fact_id], f"shared-entry:{entry_name}", facts, issues)
                if entry_name not in entry_names:
                    issues.append({
                        "code": "REQUIREMENT_FACT_NOT_PLANNED",
                        "message": f"shared entry missing from structure: {entry_name}",
                    })
                entry_planning.update(refs)

    missing_scope_ids = [
        fact_id for fact_id, fact in required.items()
        if fact.get("type") == "execution_scope"
        and fact_id in testcase_coverage
        and not any(scope_structure_coverage.get(fact_id, []))
    ]
    for fact_id, fact in required.items():
        fact_type = str(fact.get("type"))
        if fact_type == "execution_scope" and fact_id not in testcase_coverage:
            issues.append({"code": "REQUIREMENT_FACT_NOT_COVERED", "message": fact_id})
        elif fact_type == "execution_scope" and fact_id in missing_scope_ids and fact_id == missing_scope_ids[0]:
            titles = "」、「".join(
                str(required[item_id]["title"]) for item_id in missing_scope_ids
            )
            issues.append({
                "code": "REQUIREMENT_FACT_NOT_COVERED",
                "message": f"需求要求分别覆盖执行范围「{titles}」，但当前用例没有让这些范围在最终结构中独立可识别，请拆分用例或提供明确的合并依据。",
            })
        elif fact_type in {"field", "behavior"} and fact_id not in testcase_coverage:
            issues.append({"code": "REQUIREMENT_FACT_NOT_COVERED", "message": fact_id})
        elif fact_type == "entry" and fact_id not in entry_planning:
            issues.append({"code": "REQUIREMENT_FACT_NOT_PLANNED", "message": fact_id})
        elif fact_type == "scenario" and fact_id not in scenario_planning:
            issues.append({"code": "REQUIREMENT_FACT_NOT_PLANNED", "message": fact_id})
        elif fact_type == "exclusion" and fact_id not in exclusion_planning:
            issues.append({"code": "REQUIREMENT_FACT_NOT_PLANNED", "message": fact_id})


def _testcase_scenario_text(testcase: dict[str, Any]) -> str:
    values = [
        *(str(value) for value in testcase.get("business_path", [])),
        str(testcase.get("test_point", "")),
    ]
    branches = testcase.get("entry_branches") or []
    steps = (
        [step for branch in branches for step in branch.get("steps", [])]
        if branches else testcase.get("steps", [])
    )
    values.extend(str(step.get("action", "")) for step in steps)
    values.extend(
        str(expected)
        for step in steps
        for expected in step.get("expected_results", [])
    )
    return "\n".join(values)


def _validate_scenario_contract(
    document: BuildDocument, issues: list[dict[str, str]],
) -> None:
    if not document.scenario_requirements:
        if any(testcase.get("scenario_refs") for testcase in document.testcases):
            issues.append({
                "code": "SCENARIO_CONTRACT_INVALID",
                "message": "testcase scenario_refs require scenario_requirements",
            })
        return
    testcase_evidence = {
        key
        for testcase in document.testcases
        for ref in testcase.get("source_refs", [])
        if isinstance(ref, dict) and (key := _source_ref_key(ref)) is not None
    }
    scenarios: dict[str, dict[str, Any]] = {}
    for item in document.scenario_requirements:
        scenario_id = str(item.get("scenario_id", "")).strip()
        title = str(item.get("title", "")).strip()
        example = str(item.get("example", "")).strip()
        refs = item.get("source_refs")
        if not scenario_id or not title or not example or not isinstance(refs, list) or not refs:
            issues.append({
                "code": "SCENARIO_CONTRACT_INVALID",
                "message": f"{scenario_id or '<empty>'}: title, example and source_refs are required",
            })
            continue
        if scenario_id in scenarios:
            issues.append({
                "code": "SCENARIO_CONTRACT_INVALID",
                "message": f"duplicate scenario_id: {scenario_id}",
            })
            continue
        ref_keys = {
            key for ref in refs
            if isinstance(ref, dict) and (key := _source_ref_key(ref)) is not None
        }
        if len(ref_keys) != len(refs) or not ref_keys.issubset(testcase_evidence):
            issues.append({
                "code": "SCENARIO_CONTRACT_INVALID",
                "message": f"{scenario_id}: source_refs must be backed by testcase Evidence",
            })
        scenarios[scenario_id] = item
    covered: set[str] = set()
    for testcase in document.testcases:
        refs = testcase.get("scenario_refs", [])
        if not isinstance(refs, list) or any(not isinstance(value, str) for value in refs):
            issues.append({
                "code": "SCENARIO_CONTRACT_INVALID",
                "message": f"{testcase.get('test_point', '')}: scenario_refs must be string IDs",
            })
            continue
        testcase_text = _testcase_scenario_text(testcase)
        for scenario_id in refs:
            scenario = scenarios.get(scenario_id)
            if scenario is None:
                issues.append({
                    "code": "SCENARIO_CONTRACT_INVALID",
                    "message": f"unknown scenario_ref: {scenario_id}",
                })
                continue
            covered.add(scenario_id)
            title = str(scenario["title"]).strip()
            shallow_text = "\n".join([
                *(str(value) for value in testcase.get("business_path", [])),
                str(testcase.get("test_point", "")),
            ])
            if title not in shallow_text:
                issues.append({
                    "code": "REQUIRED_SCENARIO_TITLE_NOT_VISIBLE",
                    "message": f"{scenario_id}: {testcase.get('test_point', '')}",
                })
            example = str(scenario["example"]).strip()
            if example not in testcase_text:
                issues.append({
                    "code": "REQUIRED_SCENARIO_EXAMPLE_MISSING",
                    "message": f"{scenario_id}: {testcase.get('test_point', '')}",
                })
    for scenario_id in scenarios:
        if scenario_id not in covered:
            issues.append({
                "code": "REQUIRED_SCENARIO_NOT_COVERED",
                "message": scenario_id,
            })


def _validate_outline_shape(
    nodes: list[dict[str, Any]], issues: list[dict[str, str]],
    testcase_ids: list[str] | None = None,
) -> None:
    titles: list[str] = []
    tc_titles: list[str] = []
    def visit(node: dict[str, Any]) -> None:
        title = str(node.get("title", ""))
        titles.append(title)
        if TC_RE.fullmatch(title):
            tc_titles.append(title)
        for child in node.get("children", []):
            visit(child)
    for node in nodes:
        visit(node)
    if any(title.rstrip("：:") in FORBIDDEN_LABELS for title in titles):
        issues.append({"code": "FORBIDDEN_FIXED_LABEL", "message": "Outline 包含固定标签节点"})
    expected = [f"TC{index:03d}" for index in range(1, len(tc_titles) + 1)]
    if sorted(tc_titles) != expected:
        issues.append({"code": "TC_SEQUENCE_INVALID", "message": str(tc_titles)})
    if testcase_ids is not None and tc_titles != testcase_ids:
        issues.append({
            "code": "TC_CANONICAL_ORDER_MISMATCH",
            "message": f"document={testcase_ids}, outline={tc_titles}",
        })


def _validate_traceability(
    output_dir: Path, testcase_ids: list[str], repository_root: Path, *, require_relative: bool = False,
) -> None:
    trace = (output_dir / "evidence-traceability.md").read_text(encoding="utf-8-sig")
    traced_ids = TRACE_TC_RE.findall(trace)
    missing = [tc_id for tc_id in testcase_ids if tc_id not in traced_ids]
    unknown = [tc_id for tc_id in traced_ids if tc_id not in testcase_ids]
    set_errors = []
    if missing:
        set_errors.append(f"Evidence trace missing testcase: {', '.join(missing)}")
    if unknown:
        set_errors.append(f"Evidence trace contains unknown testcase: {', '.join(unknown)}")
    if set_errors:
        raise ValueError("; ".join(set_errors))
    if traced_ids != testcase_ids:
        raise ValueError(f"Evidence testcase order mismatch: expected {testcase_ids}, got {traced_ids}")
    blocks = re.split(r"(?=^## TC\d{3}(?:\s+.*)?$)", trace, flags=re.MULTILINE)[1:]
    records: list[tuple[str, str, str]] = []
    for tc_id, block in zip(traced_ids, blocks):
        block_records = TRACE_SOURCE_RE.findall(block)
        if not block_records:
            raise ValueError(f"Evidence trace missing valid source for testcase: {tc_id}")
        if not any(classify_source(Path(raw)) == "text" for raw, _, _ in block_records):
            raise ValueError(f"{tc_id}: no verifiable text source found in Evidence trace")
        records.extend(block_records)
    for raw, expected_hash, excerpt in records:
        path = Path(raw)
        if require_relative and path.is_absolute():
            raise ValueError(f"ARCHIVE_EVIDENCE_ABSOLUTE_PATH: {raw}")
        if require_relative and ".." in path.parts:
            raise ValueError(f"ARCHIVE_EVIDENCE_PATH_ESCAPE: {raw}")
        if require_relative and (not path.parts or path.parts[0] != "evidence"):
            raise ValueError(f"ARCHIVE_EVIDENCE_PATH_ESCAPE: {raw}")
        if not path.is_absolute():
            path = repository_root / path
        path = path.resolve()
        if require_relative and not path.is_relative_to(repository_root.resolve()):
            raise ValueError(f"ARCHIVE_EVIDENCE_PATH_ESCAPE: {raw}")
        if not path.is_file():
            prefix = "ARCHIVE_EVIDENCE_MISSING: " if require_relative else ""
            raise ValueError(f"{prefix}Evidence source does not exist: {raw}")
        if stable_file_content_hash(path) != expected_hash:
            prefix = "ARCHIVE_EVIDENCE_HASH_MISMATCH: " if require_relative else ""
            raise ValueError(f"{prefix}Evidence source hash mismatch: {raw}")
        normalized_excerpt = normalize_evidence_text(excerpt)
        if not normalized_excerpt:
            raise ValueError(f"Evidence excerpt is empty: {raw}")
        if classify_source(path) == "text":
            source_text = normalize_evidence_text(read_text_source(path) or "")
            if normalized_excerpt not in source_text:
                raise ValueError(f"Evidence excerpt not found in source: {raw}")


def validate_evidence_traceability(
    output_dir: Path, *, repository_root: Path, require_relative: bool = False,
) -> None:
    markdown = output_dir / "testcase.xmind.md"
    xmind = output_dir / "testcase.xmind"
    outline = validate_markdown_file(markdown)
    validate_xmind_pair(xmind, markdown)
    _validate_traceability(
        output_dir, [node.title for node in outline.tc_nodes], repository_root.resolve(),
        require_relative=require_relative,
    )


def final_validate_once(output_dir: Path, *, repository_root: Path | None = None) -> None:
    validate_evidence_traceability(
        output_dir, repository_root=(repository_root or Path.cwd()).resolve(),
    )
    names = {path.name for path in output_dir.iterdir() if path.is_file()}
    expected = {
        "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
        "evidence-traceability.md", "generation-report.md",
    }
    if names != expected:
        raise ValueError(f"Local output must contain exactly five files: {sorted(names)}")
    if len(list(output_dir.glob("*.xmind"))) != 1:
        raise ValueError("Local output must contain exactly one XMind")


def validate_output_directory(output_dir: Path, *, repository_root: Path | None = None) -> dict[str, Any]:
    """Validate the five published artifacts without loading Formal/model code."""

    output_dir = output_dir.resolve()
    final_validate_once(output_dir, repository_root=repository_root)
    report = (output_dir / "generation-report.md").read_text(encoding="utf-8-sig")
    match = re.search(r"```json\s*(\{.*?\})\s*```", report, re.DOTALL)
    if not match:
        raise ValueError("generation-report.md must contain one JSON result block")
    payload = json.loads(match.group(1))
    if payload.get("output_file_count") != len([path for path in output_dir.iterdir() if path.is_file()]):
        raise ValueError("generation-report.md output_file_count must match Local files")
    counts = payload.get("stage_counts") or {}
    required_once = ("input_read", "draft_load", "normalization", "preflight", "markdown_render", "xmind", "final_validation", "publish")
    if any(counts.get(name) != 1 for name in required_once):
        raise ValueError("generation-report.md stage counts must all equal one")
    work_root = (repository_root or output_dir.parent) / ".qa-work"
    if work_root.exists():
        raise ValueError(f"temporary work directory remains: {work_root}")
    if any(path.name.startswith(".qa-publish-") for path in output_dir.parent.iterdir()):
        raise ValueError("temporary publish directory remains")
    return payload
