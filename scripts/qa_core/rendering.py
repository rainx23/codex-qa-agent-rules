"""Deterministic renderers for the single BuildDocument."""

from __future__ import annotations

import json
from typing import Any

from .document import BuildDocument


def render_outline(nodes: list[dict[str, Any]]) -> str:
    lines: list[str] = []

    def visit(node: dict[str, Any], depth: int) -> None:
        lines.append(f"{' ' * (depth * 4)}- {node['title']}")
        for child in node.get("children", []):
            visit(child, depth + 1)

    for node in nodes:
        visit(node, 0)
    return "\n".join(lines) + "\n"


def render_analysis(document: BuildDocument) -> str:
    requirement = document.requirement
    lines = [
        f"# {requirement['title']} - 需求分析报告", "",
        "## 需求摘要", "", str(requirement.get("summary", "")).strip(), "",
        "## 已确认范围", "",
    ]
    scope = requirement.get("confirmed_scope") or []
    lines.extend(f"- {item}" for item in scope)
    for section in requirement.get("analysis_sections") or []:
        lines.extend(["", f"## {section.get('title', '分析')}", "", str(section.get("content", "")).strip()])
    if document.blocking_questions:
        lines.extend(["", "## 未解决阻断项", ""])
        lines.extend(f"- {item.get('question', item.get('message', ''))}" for item in document.blocking_questions)
    if document.warnings:
        lines.extend(["", "## Warning", ""])
        lines.extend(f"- [{item.get('code', 'CORE_WARNING')}] {item.get('message', '')}" for item in document.warnings)
    return "\n".join(lines).rstrip() + "\n"


def render_traceability(document: BuildDocument) -> str:
    lines = ["# Evidence Traceability", "", "| Testcase | Source | Section | Excerpt |", "|---|---|---|---|"]
    for testcase in document.testcases:
        for ref in testcase.get("source_refs", []):
            lines.append(
                "| {tc} | {path} | {section} | {excerpt} |".format(
                    tc=testcase["testcase_id"], path=ref.get("path", ""),
                    section=ref.get("section", ""),
                    excerpt=str(ref.get("excerpt", "")).replace("|", "\\|"),
                )
            )
    return "\n".join(lines) + "\n"


def render_generation_report(document: BuildDocument, counters: dict[str, int]) -> str:
    dimensions = []
    for testcase in document.testcases:
        dimension = testcase["primary_dimension"]
        if dimension not in dimensions:
            dimensions.append(dimension)
    payload = {
        "status": "passed",
        "engine": "v6",
        "testcase_count": len(document.testcases),
        "dimensions": dimensions,
        "warning_codes": [item.get("code", "CORE_WARNING") for item in document.warnings],
        "execution_counts": counters,
        "formal_outputs": 5,
    }
    return "# Generation Report\n\n```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```\n"
