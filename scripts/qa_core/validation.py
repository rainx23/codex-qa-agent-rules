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
FORBIDDEN_LABELS = ("前置条件", "操作步骤", "预期结果", "优先级")


def normalize_once(document: BuildDocument) -> None:
    """Assign IDs and create the one ordered outline without rewriting prose."""

    for index, testcase in enumerate(document.testcases, 1):
        testcase["testcase_id"] = f"TC{index:03d}"
        testcase.setdefault("internal_tags", [])
    document.ordered_outline = _build_outline(document)
    document.generation_metadata["normalization_count"] = 1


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
                group = str((testcase.get("business_path") or [testcase["test_point"]])[0]).strip()
                existing = next((item for item in dimension_node["children"] if item["title"] == group), None)
                if existing is None:
                    existing = {"title": group, "children": []}
                    dimension_node["children"].append(existing)
                existing["children"].append(node)
            else:
                dimension_node["children"].append(node)
        root["children"].append(dimension_node)
    return [root]


def preflight_once(document: BuildDocument, source_paths: set[Path]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    if document.blocking_questions:
        issues.append({"code": "UNRESOLVED_BLOCKING", "message": "存在未解决的真实业务阻断项"})
    if not document.testcases:
        issues.append({"code": "NO_TESTCASE", "message": "BuildDocument 没有 Testcase"})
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
        for ref in testcase.get("source_refs", []):
            path = Path(str(ref.get("path", ""))).resolve()
            if path not in source_paths or not path.is_file():
                issues.append({"code": "EVIDENCE_SOURCE_MISSING", "message": str(ref.get("path", ""))})
    _validate_outline_shape(document.ordered_outline, issues)
    document.generation_metadata["preflight_count"] = 1
    return issues


def _validate_outline_shape(nodes: list[dict[str, Any]], issues: list[dict[str, str]]) -> None:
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


def final_validate_once(output_dir: Path) -> None:
    markdown = output_dir / "testcase.xmind.md"
    xmind = output_dir / "testcase.xmind"
    validate_markdown_file(markdown)
    validate_xmind_pair(xmind, markdown)
    names = {path.name for path in output_dir.iterdir() if path.is_file()}
    expected = {
        "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
        "evidence-traceability.md", "generation-report.md",
    }
    if names != expected:
        raise ValueError(f"Local v6 output must contain exactly five files: {sorted(names)}")
    if len(list(output_dir.glob("*.xmind"))) != 1:
        raise ValueError("Local v6 output must contain exactly one XMind")


def validate_output_directory(output_dir: Path, *, repository_root: Path | None = None) -> dict[str, Any]:
    """Validate the five published artifacts without loading Formal/model code."""

    output_dir = output_dir.resolve()
    final_validate_once(output_dir)
    report = (output_dir / "generation-report.md").read_text(encoding="utf-8-sig")
    match = re.search(r"```json\s*(\{.*?\})\s*```", report, re.DOTALL)
    if not match:
        raise ValueError("generation-report.md must contain one JSON result block")
    payload = json.loads(match.group(1))
    counts = payload.get("stage_counts") or {}
    required_once = ("input_read", "draft_load", "normalization", "preflight", "markdown_render", "xmind", "final_validation", "publish")
    if any(counts.get(name) != 1 for name in required_once):
        raise ValueError("generation-report.md stage counts must all equal one")
    trace = (output_dir / "evidence-traceability.md").read_text(encoding="utf-8-sig")
    records = re.findall(r"^\|\s*TC\d{3}\s*\|\s*([^|]+?)\s*\|\s*(sha256:[0-9a-f]{64})\s*\|", trace, re.MULTILINE)
    if not records:
        raise ValueError("evidence-traceability.md must contain source hashes")
    for raw, expected_hash in records:
        path = Path(raw.strip())
        if not path.is_absolute() and repository_root is not None:
            path = repository_root / path
        if not path.is_file():
            raise ValueError(f"Evidence source does not exist: {raw.strip()}")
        if stable_file_content_hash(path) != expected_hash:
            raise ValueError(f"Evidence source hash mismatch: {raw.strip()}")
    work_root = (repository_root or output_dir.parent) / ".qa-work"
    if work_root.exists():
        raise ValueError(f"temporary work directory remains: {work_root}")
    if any(path.name.startswith(".qa-publish-") for path in output_dir.parent.iterdir()):
        raise ValueError("temporary publish directory remains")
    return payload
