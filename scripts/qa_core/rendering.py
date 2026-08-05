"""Deterministic renderers for the single BuildDocument."""

from __future__ import annotations

import json
from pathlib import Path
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
    hashes = {str(Path(item["path"]).resolve()): item["sha256"] for item in document.evidence_sources}
    lines = ["# Evidence Traceability", "", "| Testcase | Source | SHA-256 | Section | Excerpt |", "|---|---|---|---|---|"]
    for testcase in document.testcases:
        for ref in testcase.get("source_refs", []):
            lines.append(
                "| {tc} | {path} | {sha256} | {section} | {excerpt} |".format(
                    tc=testcase["testcase_id"], path=ref.get("path", ""),
                    sha256=hashes.get(str(Path(str(ref.get("path", ""))).resolve()), ""),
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
        "stage_counts": counters,
        "formal_outputs": 5,
    }
    return "# Generation Report\n\n```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```\n"
