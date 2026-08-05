#!/usr/bin/env python3
"""Shared deterministic validators for QA Markdown and XMind artifacts."""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import time
import unicodedata
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from qa_contracts import (
    DIMENSIONS, FUZZY_EXPECTATIONS, SHARED_ENTRY_SCOPE_MIN_ENTRIES, TC_PATTERN,
    StepExpectationMappingError, build_step_expectation_groups,
    expectation_quality_error,
)


ISSUE_FIELDS = (
    "artifact", "error_code", "json_pointer", "message",
    "tc_id", "dimension", "details",
)

NON_BLOCKING_ISSUE_CODES = frozenset({
    "ENTRY_BRANCH_DIAGNOSTIC_NOT_INDEPENDENT",
    "TRACEABILITY_PREFLIGHT_WARNING",
})


def partition_issues(
    issues: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate core quality failures from non-semantic presentation warnings."""

    blocking: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    for issue in issues:
        (warnings if issue.get("error_code") in NON_BLOCKING_ISSUE_CODES else blocking).append(issue)
    return blocking, warnings


def make_issue(
    artifact: str,
    error_code: str,
    json_pointer: str,
    message: str,
    *,
    tc_id: str | None = None,
    dimension: str | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the stable issue shape shared by every pipeline stage."""

    return {
        "artifact": artifact,
        "error_code": error_code,
        "json_pointer": json_pointer,
        "message": message,
        "tc_id": tc_id,
        "dimension": dimension,
        "details": details or {},
    }


def repeated_path_pattern(path: str) -> str:
    return re.sub(
        r"(?:/\d+|\[\d+\])",
        lambda match: "/*" if match.group(0).startswith("/") else "[*]",
        path,
    )


def summarize_issues(issues: list[dict[str, Any]]) -> dict[str, Any]:
    normalized = [
        {field: issue.get(field, {} if field == "details" else None) for field in ISSUE_FIELDS}
        for issue in issues
    ]
    by_artifact = Counter(str(item.get("artifact") or "unknown") for item in normalized)
    by_code = Counter(str(item.get("error_code") or "UNKNOWN") for item in normalized)
    paths = Counter(repeated_path_pattern(str(item.get("json_pointer") or "/")) for item in normalized)
    return {
        "total_error_count": len(normalized),
        "error_count_by_artifact": dict(sorted(by_artifact.items())),
        "error_count_by_code": dict(sorted(by_code.items())),
        "repeated_path_pattern": [
            {"pattern": pattern, "count": count}
            for pattern, count in sorted(paths.items(), key=lambda item: (-item[1], item[0]))
            if count > 1
        ],
        "errors": normalized,
    }


def issues_from_messages(
    artifact: str,
    messages: list[str],
    *,
    default_code: str = "VALIDATION_FAILED",
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for message in messages:
        match = re.match(r"^([A-Z][A-Z0-9_]+):\s*(.*)$", str(message), re.DOTALL)
        code = match.group(1) if match else default_code
        text = match.group(2) if match else str(message)
        issues.append(make_issue(artifact, code, "/", text))
    return issues


def model_issues_from_messages(messages: list[str]) -> list[dict[str, Any]]:
    """Preserve model-validator diagnostics with stable codes and JSON pointers."""

    issues: list[dict[str, Any]] = []
    for raw in messages:
        message = str(raw)
        artifact = "models"
        body = message
        prefix = re.match(r"^(requirement|diff|risk|testcase):\s*(.*)$", message, re.DOTALL)
        if prefix:
            artifact = prefix.group(1) + "_model"
            body = prefix.group(2)
        explicit = re.match(r"^([A-Z][A-Z0-9_]+):\s*(.*)$", body, re.DOTALL)
        if explicit:
            code, body = explicit.groups()
        elif "evidence_references 数量不足" in body:
            code = "EVIDENCE_REFERENCE_REQUIRED"
        elif "主 source_type" in body:
            code = "EVIDENCE_SOURCE_TYPE_MISMATCH"
        elif "resolved 必须提供" in body:
            code = "CONFIRMATION_RESOLUTION_INCOMPLETE"
        elif "resolved_at 格式非法" in body:
            code = "CONFIRMATION_RESOLVED_AT_INVALID"
        else:
            code = "MODEL_CONTRACT_INVALID"
        pointer = "/"
        path_match = re.search(r"\$((?:\.[A-Za-z0-9_]+|\[\d+\])+)", body)
        if path_match:
            pointer = re.sub(r"\[(\d+)\]", r"/\1", path_match.group(1).replace(".", "/"))
        tc_match = re.search(r"\b(TC\d{3})\b", body)
        issues.append(make_issue(
            artifact, code, pointer, body,
            tc_id=tc_match.group(1) if tc_match else None,
        ))
    return issues


def deduplicate_issues(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return one issue for one artifact/code/location/root cause."""

    result: list[dict[str, Any]] = []
    seen: dict[tuple[Any, ...], dict[str, Any]] = {}
    for issue in issues:
        details = issue.get("details", {})
        root_cause_id = details.get("root_cause_id") if isinstance(details, dict) else None
        key = (("root_cause", root_cause_id) if root_cause_id else (
            issue.get("artifact"), issue.get("error_code"),
            issue.get("json_pointer"), issue.get("tc_id"), issue.get("dimension"),
        ))
        if key not in seen:
            seen[key] = issue
            result.append(issue)
            continue
        current = seen[key]
        current_details = current.setdefault("details", {})
        issue_details = issue.get("details", {})
        affected = [
            *current_details.get("affected_objects", []),
            *(issue_details.get("affected_objects", []) if isinstance(issue_details, dict) else []),
        ]
        for value in (current.get("tc_id"), issue.get("tc_id")):
            if value:
                affected.append(str(value))
        current_details["affected_objects"] = list(dict.fromkeys(affected))
    return result


_FUZZY_EXPECTED_PHRASES = (
    "正常", "正确", "无异常", "符合预期", "展示正常", "功能正常", "成功打开", "处理成功",
)
_OBSERVABLE_NORMAL = re.compile(
    r"(?:字段|设备状态|状态字段).*(?:显示|变为|由).*(?:正常)|"
    r"(?:目标)?弹窗出现|页面展示.+|列表不展示.+"
)
_AMBIGUOUS_ENTRY = (
    re.compile(r"分别(?:进入|打开)"),
    re.compile(r"进入[^，。；\n]*[/／][^，。；\n]*"),
    re.compile(r"多个弹窗"),
    re.compile(r"查看[^，。；\n]*、[^，。；\n]*入口"),
)


def _fuzzy_expected_phrase(text: str) -> str | None:
    compact = text.strip()
    if _OBSERVABLE_NORMAL.search(compact):
        return None
    if compact in _FUZZY_EXPECTED_PHRASES:
        return compact
    if re.search(r"(?:弹窗|页面|功能|展示|处理).*(?:正常|正确|无异常|成功)", compact):
        return next((token for token in _FUZZY_EXPECTED_PHRASES if token in compact), "正常")
    return None


def validate_testcase_model_contract(testcase: dict[str, Any]) -> list[dict[str, Any]]:
    """Reject structural testcase defects before any outline is rendered."""

    issues: list[dict[str, Any]] = []
    cases = [case for case in testcase.get("cases", []) if isinstance(case, dict)]
    by_dimension: dict[str, list[tuple[int, dict[str, Any], str]]] = {}
    for index, case in enumerate(cases):
        dimension = str(case.get("dimension") or "")
        if case.get("shared_entry_scope_id"):
            layout = "shared"
        elif case.get("entry_branches"):
            layout = "branches"
        elif case.get("common_entry"):
            layout = "common"
        else:
            layout = "direct"
        by_dimension.setdefault(dimension, []).append((index, case, layout))

    for dimension, entries in by_dimension.items():
        layouts = {layout for _, _, layout in entries}
        if "common" in layouts and "direct" in layouts:
            conflict_ids = [str(case.get("tc_id")) for _, case, _ in entries]
            for index, case, _ in entries:
                issues.append(make_issue(
                    "testcase_model", "MIXED_ENTRY_LAYOUT_IN_DIMENSION",
                    f"/cases/{index}",
                    f"dimension={dimension} 混用了 common_entry 与直接 TC",
                    tc_id=str(case.get("tc_id") or "") or None,
                    dimension=dimension,
                    details={"conflicting_tc_ids": conflict_ids},
                ))

    shared_names: set[str] = set()
    scope = testcase.get("shared_entry_scope")
    if isinstance(scope, dict):
        for group in scope.get("groups", []):
            if not isinstance(group, dict):
                continue
            for subgroup in group.get("subgroups", []):
                if not isinstance(subgroup, dict):
                    continue
                for entry in subgroup.get("entries", []):
                    if isinstance(entry, dict) and str(entry.get("entry_name", "")).strip():
                        shared_names.add(str(entry["entry_name"]).strip())

    def validate_pair(
        case_index: int,
        case: dict[str, Any],
        steps: Any,
        expected: Any,
        pointer: str,
    ) -> None:
        tc_id = str(case.get("tc_id") or "") or None
        dimension = str(case.get("dimension") or "") or None
        step_values = steps if isinstance(steps, list) else []
        expected_values = expected if isinstance(expected, list) else []
        try:
            build_step_expectation_groups(step_values, expected_values)
        except StepExpectationMappingError as exc:
            issues.append(make_issue(
                "testcase_model", exc.error_code, pointer,
                f"{tc_id or '<unknown>'}：{exc}",
                tc_id=tc_id, dimension=dimension,
                details={
                    "tc_id": tc_id,
                    "step_count": len(step_values),
                    "expected_result_count": len(expected_values),
                    "steps_pointer": pointer + "/steps",
                    "expected_results_pointer": pointer + "/expected_results",
                },
            ))
        for expected_index, value in enumerate(expected_values):
            text = str(value)
            phrase = _fuzzy_expected_phrase(text)
            if phrase:
                issues.append(make_issue(
                    "testcase_model", "FUZZY_EXPECTED_RESULT",
                    f"{pointer}/expected_results/{expected_index}",
                    f"{tc_id or '<unknown>'} 预期必须改为可观察断言：{text}",
                    tc_id=tc_id, dimension=dimension,
                    details={"fuzzy_phrase": phrase, "expected_result": text},
                ))
        for step_index, value in enumerate(step_values):
            text = str(value)
            if (
                "/entry_branches/" not in pointer
                and not case.get("shared_entry_scope_id")
                and any(
                pattern.search(text) for pattern in _AMBIGUOUS_ENTRY
                )
            ):
                issues.append(make_issue(
                    "testcase_model", "AMBIGUOUS_MULTI_ENTRY_STEP",
                    f"{pointer}/steps/{step_index}",
                    f"多个真实入口不得压缩进同一步骤：{text}",
                    tc_id=tc_id, dimension=dimension,
                    details={"conflicting_tc_ids": [tc_id] if tc_id else []},
                ))

    for case_index, case in enumerate(cases):
        tc_id = str(case.get("tc_id") or "") or None
        dimension = str(case.get("dimension") or "") or None
        pointer = f"/cases/{case_index}"
        common = case.get("common_entry")
        if common is not None and (not isinstance(common, str) or not common.strip()):
            issues.append(make_issue(
                "testcase_model", "INVALID_COMMON_ENTRY_CHILD", pointer + "/common_entry",
                "common_entry 必须是非空字符串，且其下只能直接描述 TC",
                tc_id=tc_id, dimension=dimension,
                details={"conflicting_tc_ids": [tc_id] if tc_id else []},
            ))
        if isinstance(common, str) and common.strip() in shared_names:
            issues.append(make_issue(
                "testcase_model", "DUPLICATE_SHARED_AND_COMMON_ENTRY", pointer + "/common_entry",
                f"common_entry 已由 shared_entry_scope 声明：{common}",
                tc_id=tc_id, dimension=dimension,
                details={"common_entry": common, "conflicting_tc_ids": [tc_id] if tc_id else []},
            ))
        if isinstance(common, str) and any(pattern.search(common) for pattern in _AMBIGUOUS_ENTRY):
            issues.append(make_issue(
                "testcase_model", "AMBIGUOUS_MULTI_ENTRY_STEP", pointer + "/common_entry",
                f"多个真实入口不得压缩进 common_entry：{common}",
                tc_id=tc_id, dimension=dimension,
                details={"conflicting_tc_ids": [tc_id] if tc_id else []},
            ))
        branches = case.get("entry_branches") if isinstance(case.get("entry_branches"), list) else []
        if not branches:
            validate_pair(case_index, case, case.get("steps"), case.get("expected_results"), pointer)
        for branch_index, branch in enumerate(branches):
            if isinstance(branch, dict):
                if not str(branch.get("entry_name", "")).strip():
                    issues.append(make_issue(
                        "testcase_model", "TESTCASE_MULTIPLE_ENTRY_ERROR",
                        f"{pointer}/entry_branches/{branch_index}/entry_name",
                        f"{tc_id or '<unknown>'} 多入口分支缺少可定位的真实入口名称",
                        tc_id=tc_id, dimension=dimension,
                    ))
                validate_pair(
                    case_index, case, branch.get("steps"), branch.get("expected_results"),
                    f"{pointer}/entry_branches/{branch_index}",
                )
    return issues

VALID_DIMENSIONS = set(DIMENSIONS)
FUZZY_ASSERTIONS = FUZZY_EXPECTATIONS
LABEL_PREFIXES = (
    "模块：", "模块:", "测试点：", "测试点:",
    "操作步骤：", "操作步骤:", "预期结果：", "预期结果:",
)
UNKNOWN_MARKERS = ("待确认", "未知", "未明确", "口径为准", "尚未确认")
FORBIDDEN_UNKNOWN_RESULTS = ("不展示", "展示为空", "默认过滤", "默认值", "必然", "一定")
PLACEHOLDER_RE = re.compile(r"(?:xxx|某|假设)(?:表|字段|接口|页面|参数)", re.IGNORECASE)
TC_RE = re.compile(TC_PATTERN.replace("\\d{3}", "(?P<number>\\d{3})"))
TC_LIKE_RE = re.compile(r"^TC", re.IGNORECASE)
LIST_RE = re.compile(r"^(?P<indent> *)-\s+(?P<title>.*?)\s*$")
ENTRY_MARKERS = ("页面", "弹窗", "页签", "下钻", "入口")
ENTRY_PLACEHOLDER_RE = re.compile(r"^(?:入口|页面|弹窗)[A-Z一二三四五六七八九十0-9]+$")
TRUNCATION_MARKERS = ("...", "……")
AMBIGUOUS_BOOLEAN_RE = re.compile(r"(?<![A-Za-z0-9_])AND(?![A-Za-z0-9_]).*(?<![A-Za-z0-9_])OR(?![A-Za-z0-9_])|(?<![A-Za-z0-9_])OR(?![A-Za-z0-9_]).*(?<![A-Za-z0-9_])AND(?![A-Za-z0-9_])", re.IGNORECASE)
SHARED_ENTRY_SCOPE_TITLE = "适用入口（以下全部TC均需逐项执行）"
SHARED_SCOPE_GROUP_RE = re.compile(
    r"^\[GROUP:(?P<group_id>[^;\]]+);TC:(?P<tc_ids>[^\]]*)\]\s*(?P<name>.+)$"
)
SHARED_ENTRY_ABBREVIATIONS = ("上述", "同上", "前述", "等入口", "其余入口", "其他入口", "同前")


class ValidationError(ValueError):
    pass


@dataclass
class Node:
    title: str
    line: int
    level: int
    children: list["Node"] = field(default_factory=list)


@dataclass
class Outline:
    root: Node
    nodes: list[Node]
    tc_nodes: list[Node]
    expected_nodes: list[Node]
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class TraceRecord:
    line: int
    requirement_id: str
    requirement_evidence: str
    change_id: str
    code_evidence: str
    coverage_status: str
    risk_ids: tuple[str, ...]
    testcase_ids: tuple[str, ...]


_EXPECTED_NUMBER_PREFIX_RE = re.compile(
    r"^\s*(?:(?:[-*+]\s+)|(?:\d+|[一二三四五六七八九十]+)[.)、．]\s*|"
    r"[（(]\s*(?:\d+|[一二三四五六七八九十]+)\s*[）)]\s*)"
)
_EXPECTED_DISPLAY_PREFIX_RE = re.compile(
    r"^\s*(?:预期结果|expected\s+result)\s*[:：\-]\s*",
    re.IGNORECASE,
)
_EXPECTED_PUNCTUATION_TRANSLATION = str.maketrans({
    "，": ",", "。": ".", "；": ";", "：": ":", "（": "(", "）": ")",
    "【": "[", "】": "]", "“": '"', "”": '"', "‘": "'", "’": "'",
})


def canonicalize_expected_result(value: Any) -> str:
    """Normalize display-only differences without erasing business semantics."""

    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _EXPECTED_NUMBER_PREFIX_RE.sub("", text)
    text = _EXPECTED_DISPLAY_PREFIX_RE.sub("", text)
    text = text.translate(_EXPECTED_PUNCTUATION_TRANSLATION)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s*([,:;=()\[\]])\s*", r"\1", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    return text.rstrip(".;")


def _first_difference(expected: str, actual: str) -> dict[str, Any] | None:
    if expected == actual:
        return None
    limit = min(len(expected), len(actual))
    index = next((i for i in range(limit) if expected[i] != actual[i]), limit)
    return {
        "offset": index,
        "model_fragment": expected[index:index + 24],
        "xmind_fragment": actual[index:index + 24],
    }


def _ordered_unique_nodes(values: list[Node]) -> list[Node]:
    seen: set[int] = set()
    result: list[Node] = []
    for value in values:
        if id(value) in seen:
            continue
        seen.add(id(value))
        result.append(value)
    return result


def descendant_paths(node: Node) -> list[list[Node]]:
    if not node.children:
        return [[node]]
    return [[node, *tail] for child in node.children for tail in descendant_paths(child)]


def walk_nodes(node: Node) -> list[Node]:
    return [node, *(item for child in node.children for item in walk_nodes(child))]


def _canonical_text(text: str) -> str:
    value = unicodedata.normalize("NFKC", text).lower()
    value = re.sub(r"[\s，。；、:：()（）【】\[\]'“”]+", "", value)
    value = re.sub(
        r"[\u4e00-\u9fffA-Za-z0-9_]+(?=(?:字段|必填|留空|为空|未填写|格式|长度|范围|校验|弹窗|页面))",
        "<对象>",
        value,
    )
    return value


def _case_signature(tc: Node) -> str:
    return "|".join(_canonical_text(node.title) for node in walk_nodes(tc)[1:])


def _exact_case_signature(tc: Node) -> str:
    return "|".join(
        re.sub(r"\s+", "", unicodedata.normalize("NFKC", node.title).casefold())
        for node in walk_nodes(tc)[1:]
    )


def _case_context(tc: Node) -> tuple[str, ...]:
    text = "|".join(node.title for node in walk_nodes(tc)[1:])
    context: list[str] = []
    for token in ("正式", "模拟", "权限", "越权", "无权限", "金额", "价格", "数量", "日期", "时间"):
        if token in text:
            context.append(token)
    context.extend(sorted(set(re.findall(r"数据源[\w\u4e00-\u9fff-]+", text))))
    return tuple(context)


def _normal_is_observable(title: str) -> bool:
    return bool(
        re.search(r"(?:状态|状态码|字段值|设备状态|任务状态).*(?:由.+变更为|变更为|显示|值为|等于|为)[“\"]?正常[”\"]?", title)
        or re.search(r"由\S+变更为正常", title)
    )


def _fuzzy_tokens(title: str) -> list[str]:
    matched: list[str] = []
    for token in FUZZY_ASSERTIONS:
        if token not in title:
            continue
        if token == "正常" and _normal_is_observable(title):
            continue
        matched.append(token)
    return matched


def _compressed_entry_error(tc: Node) -> Node | None:
    """Return the step that packs multiple UI entrances into one action text."""

    steps = {id(path[-2]): path[-2] for path in descendant_paths(tc) if len(path) >= 2}
    for node in steps.values():
        marker_count = sum(node.title.count(marker) for marker in ENTRY_MARKERS)
        has_split_language = bool(re.search(r"[/、，,]|分别|以及|多个|三个|各个", node.title))
        explicit_multi = bool(re.search(r"分别(?:打开|进入)|依次(?:打开|进入)|在多个|所有相关", node.title))
        separator_count = sum(node.title.count(token) for token in ("、", "/", ",", "，"))
        if marker_count >= 2 and has_split_language or (marker_count >= 1 and explicit_multi and separator_count >= 1) or (marker_count >= 1 and separator_count >= 2):
            return node
    return None


def _parse_markdown(markdown: str, source: Path) -> tuple[list[Node], list[Node]]:
    roots: list[Node] = []
    nodes: list[Node] = []
    stack: list[Node] = []
    errors: list[str] = []

    for line_no, raw in enumerate(markdown.splitlines(), 1):
        if not raw.strip():
            continue
        if "\t" in raw:
            errors.append(f"{source}:{line_no}: 禁止 Tab")
            continue
        stripped = raw.strip()
        if (
            stripped.startswith("~~~")
            or stripped.startswith(chr(96))
            or stripped.startswith("|")
            or stripped.startswith("{")
            or stripped.startswith("[")
            or re.match(r"^#{1,6}\s", stripped)
        ):
            errors.append(f"{source}:{line_no}: 本地用例禁止代码块、表格、JSON、标题或说明")
            continue
        match = LIST_RE.fullmatch(raw)
        if not match:
            errors.append(f"{source}:{line_no}: 只允许 '- ' 列表节点")
            continue
        indent = len(match.group("indent"))
        title = match.group("title").strip()
        if indent % 4:
            errors.append(f"{source}:{line_no}: 缩进必须为 4 空格的整数倍")
            continue
        if not title:
            errors.append(f"{source}:{line_no}: 禁止空节点")
            continue
        level = indent // 4
        if nodes and level > nodes[-1].level + 1:
            errors.append(f"{source}:{line_no}: 层级一次最多增加一级")
            continue
        node = Node(title, line_no, level)
        while stack and stack[-1].level >= level:
            stack.pop()
        if level == 0:
            roots.append(node)
        elif not stack:
            errors.append(f"{source}:{line_no}: 子节点缺少父节点")
            continue
        else:
            stack[-1].children.append(node)
        stack.append(node)
        nodes.append(node)

        if TC_LIKE_RE.match(title) and not TC_RE.fullmatch(title):
            errors.append(f"{source}:{line_no}: TC 编号必须严格为 TC 加三位数字，例如 TC001")

        if title.startswith(LABEL_PREFIXES):
            errors.append(f"{source}:{line_no}: 禁止标签式节点 '{title}'")
        if PLACEHOLDER_RE.search(title):
            errors.append(f"{source}:{line_no}: 禁止虚构 SQL、字段、接口或页面占位名称")
        if any(marker in title for marker in TRUNCATION_MARKERS):
            errors.append(f"{source}:{line_no}: 节点包含截断或省略标记，必须保留完整测试语义")

    if len(roots) != 1:
        errors.append(f"{source}: 根节点必须唯一，实际 {len(roots)} 个")
    if errors:
        raise ValidationError("\n".join(errors))
    return roots, nodes


def validate_markdown_text(markdown: str, source: Path | str = "<memory>") -> Outline:
    source = Path(source)
    roots, nodes = _parse_markdown(markdown, source)
    root = roots[0]
    errors: list[str] = []
    expected_nodes: list[Node] = []
    case_signatures: dict[str, Node] = {}
    exact_signatures: dict[str, Node] = {}
    semantic_cases: list[tuple[Node, str, tuple[str, ...]]] = []
    warnings: list[str] = []

    if root.title in {"测试用例", "用例", "Test Cases"}:
        errors.append(f"{source}:{root.line}: 根节点必须具有业务语义")
    if not root.children:
        errors.append(f"{source}:{root.line}: 根节点缺少测试维度")

    scope_nodes = [child for child in root.children if child.title == SHARED_ENTRY_SCOPE_TITLE]
    if len(scope_nodes) > 1:
        errors.append(f"{source}:{root.line}: 全局适用入口范围只能出现一次")
    shared_scope = scope_nodes[0] if scope_nodes else None
    if shared_scope:
        scope_paths: set[tuple[str, str, str]] = set()
        if not shared_scope.children:
            errors.append(f"{source}:{shared_scope.line}: 全局适用入口范围不能为空")
        if len({group.title for group in shared_scope.children}) != len(shared_scope.children):
            errors.append(f"{source}:{shared_scope.line}: 全局适用入口一级分组名称必须唯一")
        for group in shared_scope.children:
            if not group.children:
                errors.append(f"{source}:{group.line}: 入口一级分组不能为空")
                continue
            if len({subgroup.title for subgroup in group.children}) != len(group.children):
                errors.append(f"{source}:{group.line}: 入口二级分组名称必须唯一")
            for subgroup in group.children:
                if not subgroup.children:
                    errors.append(f"{source}:{subgroup.line}: 入口二级分组不能为空")
                    continue
                if len({entry.title for entry in subgroup.children}) != len(subgroup.children):
                    errors.append(f"{source}:{subgroup.line}: 同一分组内入口名称必须唯一")
                for entry in subgroup.children:
                    path = (group.title, subgroup.title, entry.title)
                    if entry.children:
                        errors.append(f"{source}:{entry.line}: 全局适用入口必须是叶子节点")
                    if TC_RE.fullmatch(entry.title):
                        errors.append(f"{source}:{entry.line}: 全局适用入口不得包含 TC 节点")
                    if any(marker in entry.title for marker in SHARED_ENTRY_ABBREVIATIONS):
                        errors.append(f"{source}:{entry.line}: 入口必须完整展开，禁止使用上述/同上/等入口等省略写法")
                    if ENTRY_PLACEHOLDER_RE.fullmatch(entry.title):
                        errors.append(f"{source}:{entry.line}: 入口名称必须使用真实业务名称")
                    if path in scope_paths:
                        errors.append(f"{source}:{entry.line}: 全局适用入口路径重复 {'/'.join(path)}")
                    scope_paths.add(path)
        if len(scope_paths) < SHARED_ENTRY_SCOPE_MIN_ENTRIES:
            errors.append(
                f"{source}:{shared_scope.line}: 全局适用入口结构至少需要 {SHARED_ENTRY_SCOPE_MIN_ENTRIES} 个完整入口，实际 {len(scope_paths)}；5个及以下必须使用独立入口步骤和预期"
            )
        for node in nodes:
            if node is shared_scope:
                continue
            if any(marker in node.title for marker in SHARED_ENTRY_ABBREVIATIONS):
                errors.append(f"{source}:{node.line}: 全局适用入口已启用，TC步骤和预期禁止使用上述/同上/等入口等省略写法")

    dimension_nodes = [child for child in root.children if child.title != SHARED_ENTRY_SCOPE_TITLE]
    if not dimension_nodes:
        errors.append(f"{source}:{root.line}: 根节点缺少测试维度")

    tc_nodes = [node for node in nodes if TC_RE.fullmatch(node.title)]
    for node in nodes:
        if AMBIGUOUS_BOOLEAN_RE.search(node.title) and not any(token in node.title for token in ("(", ")", "（", "）")):
            warnings.append(
                f"{source}:{node.line}: AND/OR 同时出现但缺少括号；请明确逻辑优先级"
            )
    for dimension in dimension_nodes:
        if dimension.title not in VALID_DIMENSIONS:
            errors.append(f"{source}:{dimension.line}: 非法测试维度 '{dimension.title}'")
            continue
        if not dimension.children:
            errors.append(f"{source}:{dimension.line}: 测试维度不能为空")
            continue

        direct_flags = [bool(TC_RE.fullmatch(child.title)) for child in dimension.children]
        if any(direct_flags) and not all(direct_flags):
            errors.append(f"{source}:{dimension.line}: 同一维度不得混用公共入口和直接 TC")

        grouped = not all(direct_flags)
        candidates: list[Node] = []
        if grouped:
            for entry in dimension.children:
                if not entry.children or any(not TC_RE.fullmatch(child.title) for child in entry.children):
                    errors.append(f"{source}:{entry.line}: 公共入口下只能包含 TC 节点")
                    continue
                candidates.extend(entry.children)
        else:
            candidates.extend(dimension.children)

        for tc in candidates:
            paths = descendant_paths(tc)
            if grouped:
                multi_entry = bool(paths and len(paths[0]) == 5 and len(tc.children) == 1)
            else:
                multi_entry = bool(paths and len(paths[0]) == 6)
            if multi_entry:
                branch_parent = tc.children[0] if grouped else tc.children[0].children[0]
                branches = branch_parent.children if branch_parent else []
                if len(branches) < 2:
                    errors.append(f"{source}:{tc.line}: {tc.title} 多入口结构至少需要两个入口分支")
                if len({child.title for child in branches}) != len(branches):
                    errors.append(f"{source}:{tc.line}: {tc.title} 的入口分支名称必须唯一")
                if any(ENTRY_PLACEHOLDER_RE.fullmatch(branch.title) for branch in branches):
                    errors.append(f"{source}:{tc.line}: {tc.title} 的入口名称必须使用真实业务名称，不能使用入口A/页面1等占位符")
                if any(
                    not branch.children or any(len(step.children) < 1 for step in branch.children)
                    for branch in branches
                ):
                    errors.append(f"{source}:{tc.line}: {tc.title} 的每个入口必须包含独立步骤，且每个步骤至少有一个对应预期")
                expected_length = 5 if grouped else 6
                if not paths or any(len(path) != expected_length for path in paths):
                    schema = "TC-测试点-入口-步骤-预期" if grouped else "TC-一级模块-二级功能点-入口-步骤-预期"
                    errors.append(f"{source}:{tc.line}: {tc.title} 层级必须严格为 {schema}")
            else:
                required_path_length = 4 if grouped else 5
                if len(tc.children) != 1:
                    errors.append(f"{source}:{tc.line}: {tc.title} 必须只有一个核心测试点分支；多入口请拆为测试点下独立平级入口分支")
                if not paths or any(len(path) != required_path_length for path in paths):
                    schema = "TC-测试点-步骤-预期" if grouped else "TC-一级业务模块-二级功能点-步骤-预期"
                    errors.append(f"{source}:{tc.line}: {tc.title} 层级必须严格为 {schema}")
            expected_nodes.extend(path[-1] for path in paths)
            if not multi_entry and grouped and shared_scope is None:
                compressed = _compressed_entry_error(tc)
                if compressed is not None:
                    message = (
                        f"{source}:{compressed.line}: {tc.title} 将多个测试入口拼接在同一步骤；"
                        "必须拆为 TC 下独立平级入口分支"
                    )
                    if "legacy" in {part.casefold() for part in source.parts}:
                        warnings.append(message + "；历史迁移样例仅提示，不阻断原样兼容校验")
                    else:
                        errors.append(message)

            subtree_titles = [item.title for item in walk_nodes(tc)]
            if any(marker in title for marker in UNKNOWN_MARKERS for title in subtree_titles):
                for expected in (path[-1] for path in paths):
                    if any(token in expected.title for token in FORBIDDEN_UNKNOWN_RESULTS):
                        errors.append(f"{source}:{expected.line}: 未确认口径不得写成确定业务结果")

            exact_signature = _exact_case_signature(tc)
            signature = _case_signature(tc)
            context = _case_context(tc)
            if exact_signature in exact_signatures:
                previous = exact_signatures[exact_signature]
                errors.append(f"{source}:{tc.line}: {tc.title} 与 {previous.title} 完全重复；重复依据=测试点、步骤和预期一致")
            elif signature in case_signatures:
                previous = case_signatures[signature]
                if _case_context(previous) == context:
                    errors.append(f"{source}:{tc.line}: {tc.title} 与 {previous.title} 属于同规则重复用例；差异字段仅为业务对象名称")
            else:
                for previous, previous_signature, previous_context in semantic_cases:
                    ratio = SequenceMatcher(None, signature, previous_signature).ratio()
                    if ratio >= 0.84 and previous_context == context:
                        warnings.append(
                            f"{source}:{tc.line}: {tc.title} 与 {previous.title} 疑似重复；"
                            f"重复依据=语义相似度 {ratio:.2f}；差异字段=保留业务上下文；建议人工确认是否合并"
                        )
                        break
            exact_signatures[exact_signature] = tc
            case_signatures[signature] = tc
            semantic_cases.append((tc, signature, context))

    numbers = [int(TC_RE.fullmatch(node.title).group("number")) for node in tc_nodes]
    if sorted(numbers) != list(range(1, len(numbers) + 1)):
        errors.append(f"{source}: TC 编号必须从 TC001 全局连续，实际 {numbers}")
    if len(numbers) != len(set(numbers)):
        errors.append(f"{source}: TC 编号重复")
    if not tc_nodes:
        errors.append(f"{source}: 未找到 TC 节点")

    for expected in expected_nodes:
        matched = _fuzzy_tokens(expected.title)
        if matched:
            errors.append(f"{source}:{expected.line}: 预期包含模糊断言 {matched}，必须改为可观察结果")
        context_path = next((path for path in descendant_paths(root) if expected in path), [])
        quality_error = expectation_quality_error(expected.title, " ".join(node.title for node in context_path[:-1]))
        if quality_error:
            errors.append(f"{source}:{expected.line}: {quality_error}: 预期缺少明确可观察对象或结果")

    if errors:
        raise ValidationError("\n".join(dict.fromkeys(errors)))
    return Outline(root, nodes, tc_nodes, expected_nodes, list(dict.fromkeys(warnings)))


def testcase_details(
    outline: Outline,
    testcase_model: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Extract rendered testcase semantics without changing the fixed hierarchy."""

    result: dict[str, dict[str, Any]] = {}
    model_cases = {
        str(case.get("tc_id")): case
        for case in (testcase_model or {}).get("cases", [])
        if isinstance(case, dict)
    }
    for tc in outline.tc_nodes:
        model_case = model_cases.get(tc.title)
        ancestors_dimension = next((node for node in outline.root.children if node.title in VALID_DIMENSIONS and tc in walk_nodes(node)), None)
        paths = descendant_paths(tc)
        grouped = (
            bool(model_case.get("common_entry"))
            if model_case is not None
            else bool(
                ancestors_dimension
                and any(child is not tc and tc in walk_nodes(child) for child in ancestors_dimension.children)
            )
        )
        multi_entry = (
            bool(model_case.get("entry_branches"))
            if model_case is not None
            else bool(paths and len(paths[0]) in {5, 6})
        )
        common_entry = None
        module_level_1 = None
        module_level_2 = None
        if grouped:
            common_entry = next(
                (child.title for child in (ancestors_dimension.children if ancestors_dimension else []) if tc in walk_nodes(child)),
                None,
            )
        elif paths:
            module_level_1 = paths[0][1].title if len(paths[0]) > 2 else None
            module_level_2 = paths[0][2].title if len(paths[0]) > 3 else None
        content_parent = None
        if grouped:
            content_parent = tc.children[0] if tc.children else None
        elif tc.children and tc.children[0].children:
            content_parent = tc.children[0].children[0]
        content_paths = descendant_paths(content_parent) if content_parent is not None else []
        if multi_entry:
            test_point = (
                str(model_case.get("test_point", ""))
                if model_case is not None and not grouped
                else content_parent.title if content_parent is not None else ""
            )
            steps: list[str] = []
        elif grouped:
            test_point = content_parent.title if content_parent is not None else ""
            steps = [
                node.title for node in _ordered_unique_nodes(
                    [path[-2] for path in content_paths]
                )
            ]
        else:
            test_point = (
                str(model_case.get("test_point", ""))
                if model_case is not None
                else content_parent.title if content_parent is not None else ""
            )
            steps = [
                node.title for node in _ordered_unique_nodes(
                    [path[-2] for path in content_paths]
                )
            ]
        details = {
            "dimension": ancestors_dimension.title if ancestors_dimension else "",
            "common_entry": common_entry,
            "module_level_1": module_level_1,
            "module_level_2": module_level_2,
            "test_point": test_point,
            "steps": [] if multi_entry else steps,
            "expected_results": [] if multi_entry else [path[-1].title for path in content_paths],
        }
        if multi_entry:
            details["entry_branches"] = [
                {
                    "entry_name": branch.title,
                    "steps": [
                        node.title for node in _ordered_unique_nodes(
                            [path[-2] for path in descendant_paths(branch)]
                        )
                    ],
                    "expected_results": [path[-1].title for path in descendant_paths(branch)],
                }
                for branch in (content_parent.children if content_parent is not None else [])
            ]
        result[tc.title] = details
    return result


def validate_expected_results_consistency(
    testcase_model: dict[str, Any],
    outline: Outline,
) -> list[dict[str, Any]]:
    """Compare ordered expected-result arrays with rich, item-level diagnostics."""

    rendered = testcase_details(outline, testcase_model)
    tc_nodes = {node.title: node for node in outline.tc_nodes}
    issues: list[dict[str, Any]] = []

    def validate_step_link(
        tc_id: str,
        steps: list[Any],
        expected_results: list[Any],
        pointer: str,
    ) -> None:
        try:
            build_step_expectation_groups(steps, expected_results)
            return
        except StepExpectationMappingError:
            pass
        issues.append({
            "artifact": "traceability",
            "error_code": "EXPECTED_RESULT_STEP_LINK_MISMATCH",
            "tc_id": tc_id,
            "json_pointer": pointer,
            "expected_index": None,
            "model_raw_value": expected_results,
            "model_canonical_value": [
                canonicalize_expected_result(value) for value in expected_results
            ],
            "xmind_raw_value": None,
            "xmind_canonical_value": None,
            "mismatch_type": "step_link",
            "first_difference": None,
            "markdown_line": None,
            "xmind_node_path": None,
            "message": (
                f"{tc_id} steps={len(steps)} 与 expected_results="
                f"{len(expected_results)} 缺少明确的一对一或单步骤多断言映射"
            ),
        })

    def compare(
        tc_id: str,
        model_values: list[Any],
        actual_values: list[Any],
        pointer: str,
        nodes: list[Node],
    ) -> None:
        model_raw = [str(value) for value in model_values]
        actual_raw = [str(value) for value in actual_values]
        model_canonical = [canonicalize_expected_result(value) for value in model_raw]
        actual_canonical = [canonicalize_expected_result(value) for value in actual_raw]
        if model_canonical == actual_canonical:
            return
        mismatch_type = "content"
        error_code = "EXPECTED_RESULT_CONTENT_MISMATCH"
        if len(model_canonical) != len(actual_canonical):
            mismatch_type = "count"
            error_code = "EXPECTED_RESULT_COUNT_MISMATCH"
        elif Counter(model_canonical) == Counter(actual_canonical):
            mismatch_type = "order"
            error_code = "EXPECTED_RESULT_ORDER_MISMATCH"
        count = max(len(model_raw), len(actual_raw))
        for index in range(count):
            model_value = model_raw[index] if index < len(model_raw) else None
            actual_value = actual_raw[index] if index < len(actual_raw) else None
            model_value_canonical = (
                model_canonical[index] if index < len(model_canonical) else None
            )
            actual_value_canonical = (
                actual_canonical[index] if index < len(actual_canonical) else None
            )
            if model_value_canonical == actual_value_canonical:
                continue
            node = nodes[index] if index < len(nodes) else None
            issues.append({
                "artifact": "traceability",
                "error_code": error_code,
                "tc_id": tc_id,
                "json_pointer": f"{pointer}/{index}",
                "expected_index": index + 1,
                "model_raw_value": model_value,
                "model_canonical_value": model_value_canonical,
                "xmind_raw_value": actual_value,
                "xmind_canonical_value": actual_value_canonical,
                "mismatch_type": mismatch_type,
                "first_difference": (
                    _first_difference(
                        model_value_canonical or "",
                        actual_value_canonical or "",
                    )
                    if model_value is not None and actual_value is not None
                    else None
                ),
                "markdown_line": node.line if node is not None else None,
                "xmind_node_path": (
                    f"{tc_id}/expected_results/{index + 1}"
                    if node is not None else None
                ),
                "message": (
                    f"{tc_id} expected_results[{index + 1}] {mismatch_type} mismatch; "
                    f"model={model_value!r}; xmind={actual_value!r}"
                ),
            })

    for case_index, case in enumerate(testcase_model.get("cases", [])):
        if not isinstance(case, dict):
            continue
        tc_id = str(case.get("tc_id"))
        actual = rendered.get(tc_id, {})
        tc_node = tc_nodes.get(tc_id)
        if tc_node is None:
            continue
        if case.get("entry_branches"):
            actual_branches = actual.get("entry_branches", [])
            branch_nodes = []
            paths = descendant_paths(tc_node)
            if paths:
                parent = (
                    tc_node.children[0]
                    if case.get("common_entry")
                    else tc_node.children[0].children[0]
                )
                branch_nodes = parent.children
            for branch_index, branch in enumerate(case.get("entry_branches", [])):
                actual_branch = (
                    actual_branches[branch_index]
                    if branch_index < len(actual_branches) else {}
                )
                node = (
                    branch_nodes[branch_index]
                    if branch_index < len(branch_nodes) else None
                )
                expected_nodes = (
                    [path[-1] for path in descendant_paths(node)]
                    if node is not None else []
                )
                validate_step_link(
                    tc_id,
                    branch.get("steps", []),
                    branch.get("expected_results", []),
                    f"/testcase/cases/{case_index}/entry_branches/{branch_index}",
                )
                compare(
                    tc_id,
                    branch.get("expected_results", []),
                    actual_branch.get("expected_results", []),
                    f"/testcase/cases/{case_index}/entry_branches/{branch_index}/expected_results",
                    expected_nodes,
                )
        else:
            expected_nodes = [path[-1] for path in descendant_paths(tc_node)]
            validate_step_link(
                tc_id,
                case.get("steps", []),
                case.get("expected_results", []),
                f"/testcase/cases/{case_index}",
            )
            compare(
                tc_id,
                case.get("expected_results", []),
                actual.get("expected_results", []),
                f"/testcase/cases/{case_index}/expected_results",
                expected_nodes,
            )
    return issues


def shared_entry_scope_details(outline: Outline) -> dict[str, Any] | None:
    """Extract the optional fully expanded global entry scope from a validated outline."""

    scope = next((child for child in outline.root.children if child.title == SHARED_ENTRY_SCOPE_TITLE), None)
    if scope is None:
        return None
    def group_details(group: Node) -> dict[str, Any]:
        match = SHARED_SCOPE_GROUP_RE.fullmatch(group.title)
        details: dict[str, Any] = {
            "group_name": match.group("name") if match else group.title,
            "subgroups": [
                {
                    "subgroup_name": subgroup.title,
                    "entries": [{"entry_name": entry.title} for entry in subgroup.children],
                }
                for subgroup in group.children
            ],
        }
        if match:
            details["group_id"] = match.group("group_id")
            tc_ids = [value for value in match.group("tc_ids").split(",") if value]
            if tc_ids:
                details["applies_to_tc_ids"] = tc_ids
        return details
    return {
        "scope_title": scope.title,
        "groups": [group_details(group) for group in scope.children],
    }


def shared_entry_scope_render_projection(scope: dict[str, Any]) -> dict[str, Any]:
    """Project canonical scope metadata to the stable Markdown/XMind tree fields."""

    return {
        "scope_title": scope.get("scope_title"),
        "groups": [
            {
                "group_name": group.get("group_name"),
                "subgroups": copy.deepcopy(group.get("subgroups", [])),
                **({"group_id": group.get("group_id")} if group.get("group_id") else {}),
                **({"applies_to_tc_ids": list(group.get("applies_to_tc_ids", []))} if group.get("applies_to_tc_ids") else {}),
            }
            for group in scope.get("groups", []) if isinstance(group, dict)
        ],
    }

_TRACE_ALIASES = {
    "需求点ID": ("需求点id", "需求点"),
    "需求证据": ("需求证据",),
    "Diff变更ID": ("diff变更id", "diff实现", "diff变更"),
    "代码证据": ("代码证据",),
    "覆盖状态": ("覆盖状态", "覆盖情况", "覆盖"),
    "风险ID": ("风险id", "风险"),
    "测试点或TC": ("测试点或tc", "测试点", "tc"),
}


def _trace_header(value: str) -> str:
    key = re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()
    for canonical, aliases in _TRACE_ALIASES.items():
        if key in aliases:
            return canonical
    return value.strip()


def parse_traceability_records(text: str, mode: str) -> tuple[list[TraceRecord], list[str]]:
    """Parse traceability only from explicit Markdown table rows, never free text."""

    required_by_mode = {
        "requirement": {"需求点ID", "需求证据", "风险ID", "测试点或TC"},
        "diff": {"Diff变更ID", "代码证据", "风险ID", "测试点或TC"},
        "combined": {"需求点ID", "需求证据", "Diff变更ID", "覆盖状态", "风险ID", "测试点或TC"},
    }
    lines = text.splitlines()
    records: list[TraceRecord] = []
    errors: list[str] = []
    index = 0
    while index < len(lines):
        if not lines[index].strip().startswith("|"):
            index += 1
            continue
        block_start = index
        block: list[tuple[int, str]] = []
        while index < len(lines) and lines[index].strip().startswith("|"):
            block.append((index + 1, lines[index].strip()))
            index += 1
        if len(block) < 3:
            continue
        raw_header = [cell.strip() for cell in block[0][1].strip("|").split("|")]
        header = [_trace_header(cell) for cell in raw_header]
        required_headers = required_by_mode[mode]
        if not required_headers.issubset(set(header)):
            recognized = set(header) & set(_TRACE_ALIASES)
            if recognized:
                missing = sorted(required_headers - set(header))
                errors.append(f"追踪矩阵缺少字段：{missing}")
            continue
        for line_no, row in block[2:]:
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            if len(cells) != len(header):
                errors.append(f"第 {line_no} 行追踪矩阵列数与表头不一致")
                continue
            data = dict(zip(header, cells))
            tc_cell = data.get("测试点或TC", "")
            if re.search(r"TC\d+\s*(?:-|~|至)\s*TC\d+", tc_cell, re.IGNORECASE):
                errors.append(f"第 {line_no} 行禁止使用模糊 TC 范围：{tc_cell}")
            testcase_ids = tuple(re.findall(r"TC\d+", tc_cell, re.IGNORECASE))
            if not testcase_ids:
                errors.append(f"第 {line_no} 行未逐条列出 TC")
            for tc_id in testcase_ids:
                if not TC_RE.fullmatch(tc_id):
                    errors.append(f"第 {line_no} 行 TC 编号非法：{tc_id}")
            risk_cell = data.get("风险ID", "")
            risk_ids = tuple(token for token in re.split(r"[,，、;/\s]+", risk_cell) if token and token not in {"无", "-"})
            if not risk_ids:
                errors.append(f"第 {line_no} 行缺少风险 ID")
            if mode == "combined":
                if not data.get("需求证据"):
                    errors.append(f"第 {line_no} 行缺少需求证据")
                if not data.get("Diff变更ID"):
                    errors.append(f"第 {line_no} 行缺少 Diff 变更 ID")
                if data.get("覆盖状态") not in {"已覆盖", "疑似遗漏", "实现不一致", "需求外变更", "无法判断"}:
                    errors.append(f"第 {line_no} 行覆盖状态非法：{data.get('覆盖状态')}")
            if data.get("覆盖状态") in {"疑似遗漏", "实现不一致"} and not risk_ids:
                errors.append(f"第 {line_no} 行 {data.get('覆盖状态')} 必须关联风险")
            records.append(
                TraceRecord(
                    line_no,
                    data.get("需求点ID", ""),
                    data.get("需求证据", ""),
                    data.get("Diff变更ID", ""),
                    data.get("代码证据", ""),
                    data.get("覆盖状态", ""),
                    risk_ids,
                    testcase_ids,
                )
            )
        if block_start == index:
            index += 1
    if not records:
        errors.append("未找到符合当前报告模式的结构化追踪矩阵行")
    return records, list(dict.fromkeys(errors))


def validate_traceability_mapping(
    report_text: str,
    mode: str,
    outline: Outline | None = None,
    risk_matrix: dict[str, Any] | None = None,
    testcase_model: dict[str, Any] | None = None,
) -> tuple[list[str], list[str], list[TraceRecord]]:
    records, errors = parse_traceability_records(report_text, mode)
    warnings: list[str] = []
    tracked_tcs = {tc_id for record in records for tc_id in record.testcase_ids}
    report_tcs = set(re.findall(r"TC\d+", report_text))
    invalid_report_tcs = sorted(tc for tc in report_tcs if not TC_RE.fullmatch(tc))
    if invalid_report_tcs:
        errors.append(f"报告引用非法 TC：{invalid_report_tcs}")
    untracked_report_tcs = sorted(tc for tc in report_tcs if TC_RE.fullmatch(tc) and tc not in tracked_tcs)
    if untracked_report_tcs:
        errors.append(f"TC 只出现在普通正文、未进入追踪矩阵：{untracked_report_tcs}")
    if outline is not None:
        xmind_tcs = {node.title for node in outline.tc_nodes}
        missing = sorted(tracked_tcs - xmind_tcs)
        untracked = sorted(xmind_tcs - tracked_tcs)
        if missing:
            errors.append(f"追踪矩阵引用不存在的 TC：{missing}")
        if untracked:
            errors.append(f"XMind TC 未被追踪矩阵覆盖：{untracked}")
    if risk_matrix is not None:
        matrix_risks = {risk.get("risk_id"): risk for risk in risk_matrix.get("risk_items", [])}
        traced_risks = {risk_id for record in records for risk_id in record.risk_ids}
        unknown_risks = sorted(traced_risks - matrix_risks.keys())
        if unknown_risks:
            errors.append(f"追踪矩阵引用不存在的风险：{unknown_risks}")
        for risk in risk_matrix.get("risk_items", []):
            if risk.get("test_priority") == "P0":
                ids = set(risk.get("testcase_ids", []))
                if not ids:
                    errors.append(f"P0 风险 {risk.get('risk_id')} 未映射 TC")
                if not ids.issubset(tracked_tcs):
                    errors.append(f"P0 风险 {risk.get('risk_id')} 的 TC 未全部进入追踪矩阵")
        for record in records:
            for risk_id in set(record.risk_ids) & matrix_risks.keys():
                risk = matrix_risks[risk_id]
                mapped = set(risk.get("testcase_ids", []))
                if not set(record.testcase_ids).issubset(mapped):
                    errors.append(f"第 {record.line} 行 TC 与风险 {risk_id} 的风险矩阵映射不一致")
                if record.requirement_id and record.requirement_id not in risk.get("requirement_ids", []):
                    errors.append(f"第 {record.line} 行需求点与风险 {risk_id} 的风险矩阵映射不一致")
                if record.change_id and record.change_id not in risk.get("change_ids", []):
                    errors.append(f"第 {record.line} 行 Diff 变更与风险 {risk_id} 的风险矩阵映射不一致")
    if testcase_model is not None and outline is not None:
        actual_scope = shared_entry_scope_details(outline)
        model_scope = testcase_model.get("shared_entry_scope")
        if isinstance(model_scope, dict):
            expected_scope = shared_entry_scope_render_projection(model_scope)
            if actual_scope != expected_scope:
                errors.append("Testcase Model shared_entry_scope 与 XMind 全局适用入口不一致")
        elif actual_scope is not None:
            errors.append("XMind 存在全局适用入口，但 Testcase Model 未定义 shared_entry_scope")
        model_tcs = {case.get("tc_id") for case in testcase_model.get("cases", [])}
        xmind_tcs = {node.title for node in outline.tc_nodes}
        if model_tcs != xmind_tcs:
            errors.append(f"Testcase Model 与 XMind TC 集合不一致：model={sorted(model_tcs)} xmind={sorted(xmind_tcs)}")
        rendered = testcase_details(outline, testcase_model)
        for case in testcase_model.get("cases", []):
            tc_id = case.get("tc_id")
            if tc_id not in rendered:
                continue
            actual = rendered[tc_id]
            for field in (
                "dimension", "common_entry", "module_level_1",
                "module_level_2", "test_point", "steps",
            ):
                if case.get(field) != actual[field]:
                    errors.append(f"{tc_id} {field} 与 XMind 不一致")
            if case.get("entry_branches"):
                actual_branches = actual.get("entry_branches", [])
                expected_branches = [
                    {
                        "entry_name": branch.get("entry_name"),
                        "steps": branch.get("steps", []),
                    }
                    for branch in case.get("entry_branches", [])
                ]
                actual_branches = [{
                    "entry_name": branch.get("entry_name"),
                    "steps": branch.get("steps", []),
                } for branch in actual_branches]
                if expected_branches != actual_branches:
                    errors.append(f"{tc_id} 入口平级分支与 XMind 不一致")
        cases = {case.get("tc_id"): case for case in testcase_model.get("cases", [])}
        for record in records:
            for tc_id in record.testcase_ids:
                case = cases.get(tc_id)
                if not case:
                    continue
                if record.requirement_id and record.requirement_id not in case.get("requirement_ids", []):
                    errors.append(f"第 {record.line} 行需求点与 {tc_id} Testcase Model 不一致")
                if record.change_id and record.change_id not in case.get("change_ids", []):
                    errors.append(f"第 {record.line} 行 Diff 变更与 {tc_id} Testcase Model 不一致")
                if not set(record.risk_ids).issubset(set(case.get("risk_ids", []))):
                    errors.append(f"第 {record.line} 行风险与 {tc_id} Testcase Model 不一致")
    return list(dict.fromkeys(errors)), list(dict.fromkeys(warnings)), records


def validate_markdown_file(path: Path) -> Outline:
    return validate_markdown_text(path.read_text(encoding="utf-8-sig"), path)


def validate_markdown_cli(argv: list[str] | None = None) -> int:
    """Library CLI adapter used by qa.py and regression tests."""

    parser = argparse.ArgumentParser(description="校验统一 XMind Markdown")
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)
    passed = warnings = failed = 0
    for path in args.files:
        try:
            outline = validate_markdown_file(path)
            for warning in outline.warnings:
                warnings += 1
                print(f"WARNING {warning}")
            if outline.warnings and args.strict:
                failed += 1
                print(f"FAIL {path}: strict 模式拒绝 {len(outline.warnings)} 个 warning", file=sys.stderr)
            else:
                passed += 1
                print(f"PASS {path}: structure valid; tc={len(outline.tc_nodes)}")
        except (OSError, ValidationError) as exc:
            failed += 1
            print(f"FAIL {path}: {exc}", file=sys.stderr)
    print(f"SUMMARY passed={passed} warning={warnings} failed={failed}")
    return int(bool(failed))


def validate_traceability_files(
    report: Path,
    xmind_md: Path,
    mode: str = "auto",
    risk_matrix_path: Path | None = None,
    testcase_model_path: Path | None = None,
    *,
    profile: str,
) -> tuple[list[str], list[str]]:
    from qa_contracts import load_json, validate_risk_matrix, validate_testcase_model
    from validate_analysis_report import detect_mode

    report_text = report.read_text(encoding="utf-8-sig")
    resolved_mode = detect_mode(report_text, mode)
    outline = validate_markdown_file(xmind_md)
    risk_matrix = load_json(risk_matrix_path) if risk_matrix_path else None
    testcase_model = load_json(testcase_model_path) if testcase_model_path else None
    errors: list[str] = []
    if risk_matrix is not None:
        errors.extend(validate_risk_matrix(risk_matrix, profile=profile))
    if testcase_model is not None:
        errors.extend(validate_testcase_model(testcase_model))
    mapping_errors, warnings, _ = validate_traceability_mapping(
        report_text, resolved_mode, outline, risk_matrix, testcase_model
    )
    errors.extend(mapping_errors)
    return list(dict.fromkeys(errors)), warnings


def count_tree_nodes(node: Node) -> int:
    return 1 + sum(count_tree_nodes(child) for child in node.children)


def markdown_tree(node: Node) -> dict[str, Any]:
    return {"title": node.title, "children": [markdown_tree(child) for child in node.children]}


def _xmind_topic_tree(topic: dict[str, Any], path: Path) -> dict[str, Any]:
    title = topic.get("title")
    if not isinstance(title, str) or not title:
        raise ValidationError(f"{path}: XMind 存在空标题节点")
    children = topic.get("children", {}).get("attached", [])
    if not isinstance(children, list):
        raise ValidationError(f"{path}: XMind 子节点结构非法")
    return {"title": title, "children": [_xmind_topic_tree(child, path) for child in children]}


def compare_topic_trees(expected: dict[str, Any], actual: dict[str, Any], *, path: tuple[str, ...] = ()) -> None:
    expected_title = str(expected.get("title", ""))
    actual_title = str(actual.get("title", ""))
    current = (*path, expected_title or actual_title or "<empty>")
    display_path = "/".join(("root", *current[1:]))
    if expected_title != actual_title:
        raise ValidationError(
            f"TREE_TITLE_MISMATCH path={display_path}: Markdown={expected_title!r} Workbook={actual_title!r}"
        )
    expected_children = expected.get("children", [])
    actual_children = actual.get("children", [])
    if len(expected_children) != len(actual_children):
        raise ValidationError(
            f"TREE_CHILD_COUNT_MISMATCH path={display_path}: "
            f"Markdown={len(expected_children)} Workbook={len(actual_children)}"
        )
    for expected_child, actual_child in zip(expected_children, actual_children):
        compare_topic_trees(expected_child, actual_child, path=current)


def validate_xmind_archive(
    path: Path,
    expected_root: str | None = None,
    expected_tc_count: int | None = None,
    expected_node_count: int | None = None,
    expected_tree: dict[str, Any] | None = None,
) -> dict:
    required = {"content.json", "metadata.json", "manifest.json"}
    try:
        archive_context = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValidationError(f"{path}: XMind 工作簿无法读取: {exc}") from exc
    with archive_context as archive:
        missing = required - set(archive.namelist())
        if missing:
            raise ValidationError(f"{path}: XMind 缺少 {sorted(missing)}")
        try:
            content = json.loads(archive.read("content.json").decode("utf-8"))
            json.loads(archive.read("metadata.json").decode("utf-8"))
            json.loads(archive.read("manifest.json").decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError(f"{path}: XMind JSON 无法读取: {exc}") from exc

    if not isinstance(content, list) or len(content) != 1 or "rootTopic" not in content[0]:
        raise ValidationError(f"{path}: XMind 必须包含唯一根主题")
    root = content[0]["rootTopic"]
    actual_tree = _xmind_topic_tree(root, path)
    titles: list[str] = []

    def collect(tree: dict[str, Any]) -> None:
        titles.append(tree["title"])
        for child in tree["children"]:
            collect(child)

    collect(actual_tree)
    if expected_root is not None and root.get("title") != expected_root:
        raise ValidationError(f"{path}: 根主题名称不一致")
    actual_tc = sum(bool(TC_RE.fullmatch(title)) for title in titles)
    if expected_tc_count is not None and actual_tc != expected_tc_count:
        raise ValidationError(f"{path}: TC 数量 {actual_tc} 与 Markdown {expected_tc_count} 不一致")
    if expected_node_count is not None and len(titles) != expected_node_count:
        raise ValidationError(f"{path}: 节点数量 {len(titles)} 与 Markdown {expected_node_count} 不一致")
    if expected_tree is not None:
        compare_topic_trees(expected_tree, actual_tree)
    return {"root": root.get("title"), "tc_count": actual_tc, "node_count": len(titles), "tree": actual_tree}


def navigation_details_from_xmind(path: Path) -> dict[str, Any]:
    """Reverse the workbook topic tree into the same navigation model as Markdown."""

    tree = validate_xmind_archive(path)["tree"]
    nodes: list[Node] = []

    def build(value: dict[str, Any], level: int) -> Node:
        node = Node(str(value["title"]), len(nodes) + 1, level)
        nodes.append(node)
        node.children = [build(child, level + 1) for child in value["children"]]
        return node

    root = build(tree, 0)
    outline = Outline(
        root=root,
        nodes=nodes,
        tc_nodes=[node for node in nodes if TC_RE.fullmatch(node.title)],
        expected_nodes=[],
    )
    return {
        "testcases": testcase_details(outline),
        "shared_entry_scope": shared_entry_scope_details(outline),
        "tc_order": [node.title for node in outline.tc_nodes],
    }


def validate_xmind_pair(xmind: Path, markdown: Path) -> Outline:
    """Validate one Markdown/workbook pair in-process."""

    outline = validate_markdown_file(markdown)
    try:
        validate_xmind_archive(
            xmind,
            expected_root=outline.root.title,
            expected_tc_count=len(outline.tc_nodes),
            expected_node_count=count_tree_nodes(outline.root),
            expected_tree=markdown_tree(outline.root),
        )
    except ValidationError as exc:
        raise ValidationError(f"MARKDOWN_XMIND_NAVIGATION_MISMATCH: {exc}") from exc
    return outline


def _validation_stage(records: list[dict[str, Any]], name: str, action: Any) -> list[str]:
    started = time.perf_counter()
    try:
        errors = list(action())
    except Exception as exc:
        errors = [str(exc)]
    records.append({
        "stage": name,
        "duration_ms": round((time.perf_counter() - started) * 1000),
        "status": "failed" if errors else "passed",
        "error_count": len(errors),
        "error_summary": errors[:10],
    })
    return errors


def _repository_root(path: Path) -> Path:
    resolved = path.resolve()
    for candidate in (resolved.parent, *resolved.parents):
        if (candidate / "RULE_VERSION").is_file() and (candidate / "AGENTS.md").is_file():
            return candidate
    return resolved.parent


def validate_current_index_entry(index: Path, manifest: Path, data: dict[str, Any]) -> list[str]:
    """Validate only the supplied passed Manifest row in an append-only index."""

    if data.get("validation_status") != "passed":
        return []
    from build_testcase_index import build_row
    from validate_testcase_index import EXPECTED_HEADER, _cells, _normalize_path

    if not index.is_file():
        return [f"当前 Index 不存在：{index}"]
    root = _repository_root(index)
    try:
        relative = manifest.resolve().relative_to(root).as_posix()
    except ValueError:
        return [f"当前 Manifest 必须位于 Index 仓库内：{manifest}"]
    rows: list[list[str]] = []
    for line in index.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = _cells(line)
        if len(cells) != len(EXPECTED_HEADER) or cells[0] in {EXPECTED_HEADER[0], "---"}:
            continue
        try:
            candidate = _normalize_path(cells[9])
        except ValueError:
            continue
        if candidate == relative:
            rows.append(cells)
    if len(rows) != 1:
        return [f"当前 Manifest 必须在 Index 唯一登记，实际 {len(rows)} 行：{relative}"]
    expected = _cells(build_row(data, Path(relative)))
    return [
        f"当前 Index 记录与 Manifest 不一致：{field}={actual!r}，expected={wanted!r}"
        for field, actual, wanted in zip(EXPECTED_HEADER, rows[0], expected)
        if actual != wanted
    ]


def run_task_validation(
    manifest: Path | None,
    index: Path | None,
    audit_records: list[dict[str, Any]] | None = None,
    xmind_outline: Outline | None = None,
    *,
    profile: str = "formal",
    requirement: Path | None = None,
    diff: Path | None = None,
    risk: Path | None = None,
    testcase: Path | None = None,
    report: Path | None = None,
    xmind_markdown: Path | None = None,
    xmind: Path | None = None,
) -> list[str]:
    """Validate a current bundle fail-fast; Local never starts another Python."""

    from qa_contracts import PROFILE_FORMAL, PROFILE_LOCAL
    from validate_models import validate_files as validate_model_files

    records = audit_records if audit_records is not None else []
    if profile == PROFILE_LOCAL:
        required = (requirement, risk, testcase, report, xmind_markdown, xmind)
        if any(value is None for value in required):
            return ["Local validate 缺少 Requirement/Risk/Testcase/Report/Markdown/XMind"]
        stages = (
            ("models", lambda: validate_model_files(requirement, diff, risk, testcase, profile=profile)),
            ("traceability", lambda: validate_traceability_files(
                report, xmind_markdown, risk_matrix_path=risk,
                testcase_model_path=testcase, profile=profile,
            )[0]),
            ("xmind_markdown", lambda: (validate_markdown_file(xmind_markdown), [])[1]),
            ("xmind", lambda: (validate_xmind_pair(xmind, xmind_markdown), [])[1]),
        )
        for name, action in stages:
            errors = _validation_stage(records, name, action)
            if errors:
                return errors
        return []

    if profile != PROFILE_FORMAL or manifest is None or index is None:
        return [f"未知或不完整的 profile：{profile}"]
    from validate_manifest import validate_manifest_file
    from validate_testcase_index import validate_index

    for name, action in (
        ("manifest", lambda: validate_manifest_file(manifest, xmind_outline=xmind_outline)[1]),
        ("index", lambda: validate_index(index)),
    ):
        errors = _validation_stage(records, name, action)
        if errors:
            return errors
    return []
