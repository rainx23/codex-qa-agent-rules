"""Deterministic renderers for the single BuildDocument."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from analysis_contract import ANALYSIS_SECTION_TITLES, render_requirement_evidence
from .document import BuildDocument
from .validation import classify_source, normalize_evidence_text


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
    scope = [str(item).strip() for item in requirement.get("confirmed_scope") or [] if str(item).strip()]
    sections = {
        str(item.get("title", "")).strip(): str(item.get("content", "")).strip()
        for item in requirement.get("analysis_sections") or []
    }
    sources = [Path(path) for path in requirement.get("source_files") or []]
    source = next((path for path in sources if path.name == "requirement-source.md"), sources[0])
    confirmation = next((path for path in sources if path.name == "user-confirmation.md"), None)
    attachments = [path for path in sources if path not in {source, confirmation}]
    values: dict[str, str] = {
        "需求目标": str(requirement.get("summary", "")).strip() or "当前证据未涉及",
        "已确认事实": "\n".join(f"- {item}" for item in scope) or "当前证据未涉及",
        "业务范围": sections.get("业务范围") or sections.get("范围") or "\n".join(f"- {item}" for item in scope) or "当前证据未涉及",
        "Blocking 待确认点": "\n".join(
            f"- {item.get('question', item.get('message', ''))}" for item in document.blocking_questions
        ) or "无",
        "Evidence 来源": render_requirement_evidence(source, confirmation, attachments),
    }
    for title in ANALYSIS_SECTION_TITLES:
        values.setdefault(title, sections.get(title) or "当前证据未涉及")
    lines = [f"# {requirement['title']} - 需求分析报告", ""]
    for title in ANALYSIS_SECTION_TITLES:
        lines.extend([f"## {title}", "", values[title], ""])
    return "\n".join(lines).rstrip() + "\n"


def render_traceability(document: BuildDocument) -> str:
    hashes = {str(Path(item["path"]).resolve()): item["sha256"] for item in document.evidence_sources}
    lines = ["# Evidence Traceability", ""]
    for testcase in document.testcases:
        title = normalize_evidence_text(str(testcase.get("test_point", "")))
        lines.extend([f"## {testcase['testcase_id']} {title}", ""])
        for index, ref in enumerate(testcase.get("source_refs", []), 1):
            raw_path = str(ref.get("path", "")).replace("`", "'").replace("\r", "").replace("\n", " ")
            if index > 1:
                lines.extend([f"### Source {index}", ""])
            lines.extend([
                f"- Source: `{raw_path}`",
                f"- SHA-256: {hashes.get(str(Path(raw_path).resolve()), '')}",
                f"- Excerpt: {normalize_evidence_text(str(ref.get('excerpt', ''))) if classify_source(Path(raw_path)) == 'text' else '[binary attachment; excerpt not text-verified]'}",
                "",
            ])
    return "\n".join(lines) + "\n"


def render_generation_report(document: BuildDocument, counters: dict[str, int]) -> str:
    dimensions = []
    for testcase in document.testcases:
        dimension = testcase["primary_dimension"]
        if dimension not in dimensions:
            dimensions.append(dimension)
    payload = {
        "status": "passed",
        "testcase_count": len(document.testcases),
        "dimensions": dimensions,
        "warning_codes": [item.get("code", "CORE_WARNING") for item in document.warnings],
        "stage_counts": counters,
        "output_file_count": 5,
    }
    return "# Generation Report\n\n```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```\n"
