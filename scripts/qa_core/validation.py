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


def normalize_once(document: BuildDocument) -> None:
    """Establish canonical testcase order, assign IDs and build one outline."""

    dimension_order = {name: index for index, name in enumerate(DIMENSIONS)}
    document.testcases.sort(
        key=lambda testcase: dimension_order.get(
            testcase.get("primary_dimension"), len(DIMENSIONS)
        )
    )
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
        _validate_testcase_evidence(testcase, source_paths, issues, source_texts)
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
