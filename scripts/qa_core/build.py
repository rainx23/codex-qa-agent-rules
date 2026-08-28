"""Single-pass raw-input build transaction for the phase-4 core."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from file_hash_utils import stable_file_content_hash
from md_to_xmind import convert_outline
from qa_validation import ValidationError, validate_markdown_file, validate_markdown_text

from .document import BuildDocument
from .rendering import render_analysis, render_generation_report, render_outline, render_traceability
from .validation import final_validate_once, normalize_once, preflight_once, read_text_source


class CoreBuildError(ValueError):
    def __init__(self, message: str, issues: list[dict[str, str]] | None = None):
        super().__init__(message)
        self.issues = issues or []


BUSINESS_BLOCKING_CODES = frozenset({"UNRESOLVED_BLOCKING"})


def _discover_sources(input_dir: Path) -> tuple[Path, Path | None, list[Path]]:
    requirement = input_dir / "requirement-source.md"
    confirmation = input_dir / "user-confirmation.md"
    if not requirement.is_file():
        raise CoreBuildError("requirement-source.md does not exist or is unreadable", [{"code": "REQUIREMENT_SOURCE_MISSING", "message": str(requirement)}])
    internal_names = {"build-draft.json", "expected.json", "regression-result.json", "manifest.json", "archive-audit.json"}
    extras = [
        path for path in sorted(input_dir.rglob("*"))
        if path.is_file() and path.name not in internal_names and ".qa-work" not in path.relative_to(input_dir).parts
        and path.name not in {requirement.name, confirmation.name}
    ]
    return requirement, confirmation if confirmation.is_file() else None, extras


def _load_document_once(draft_file: Path) -> BuildDocument:
    if draft_file.name != "build-draft.json":
        raise CoreBuildError("the only agent handoff file must be named build-draft.json")
    return BuildDocument.from_dict(json.loads(draft_file.read_text(encoding="utf-8-sig")))


def _evidence_path_failure(code: str, message: str) -> CoreBuildError:
    return CoreBuildError(message, [{"code": code, "message": message}])


def _resolve_evidence_source(
    raw_path: str, *, input_dir: Path, repository_root: Path, source_paths: set[Path],
) -> Path:
    """Resolve one source ref only against exact paths discovered for this build."""

    raw = Path(raw_path)
    if raw.is_absolute():
        resolved = raw.resolve()
        if resolved in source_paths and resolved.is_file():
            return resolved
        raise _evidence_path_failure(
            "EVIDENCE_SOURCE_MISSING", f"Evidence source not found: {raw_path}"
        )

    candidates: set[Path] = set()

    def add_exact(candidate: Path) -> None:
        resolved = candidate.resolve()
        if resolved in source_paths and resolved.is_file():
            candidates.add(resolved)

    # Compare exact candidates only; never use string suffix matching.
    add_exact(input_dir / raw)
    add_exact(repository_root / raw)
    for source in source_paths:
        for base in (input_dir, *input_dir.parents):
            try:
                alias = source.relative_to(base)
            except ValueError:
                continue
            if alias == raw:
                candidates.add(source)

    if len(candidates) == 1:
        return next(iter(candidates))
    if len(candidates) > 1:
        raise _evidence_path_failure(
            "EVIDENCE_SOURCE_AMBIGUOUS", f"Evidence source is ambiguous: {raw_path}"
        )
    raise _evidence_path_failure(
        "EVIDENCE_SOURCE_MISSING", f"Evidence source not found: {raw_path}"
    )


def _normalize_document_evidence_paths(
    document: BuildDocument, *, input_dir: Path, repository_root: Path,
    source_paths: set[Path],
) -> None:
    """Canonicalize existing source_refs in memory without changing the schema."""

    inventory_specs = [
        spec for spec in document.source_inventory.values() if isinstance(spec, dict)
    ]
    for collection in (
        document.testcases, document.requirement_facts, document.scenario_requirements,
        inventory_specs,
    ):
        for item in collection:
            refs = item.get("source_refs")
            if not isinstance(refs, list):
                continue
            for ref in refs:
                if not isinstance(ref, dict):
                    continue
                raw_path = str(ref.get("path", "")).strip()
                if not raw_path:
                    continue
                ref["path"] = str(_resolve_evidence_source(
                    raw_path,
                    input_dir=input_dir,
                    repository_root=repository_root,
                    source_paths=source_paths,
                ))


def _prepare_document(
    *, repository_root: Path, input_dir: Path, draft_file: Path, artifact_id: str,
    generated_at: str | None = None,
) -> tuple[BuildDocument, set[Path], dict[Path, str | None]]:
    repository_root = repository_root.resolve()
    input_dir = input_dir.resolve()
    requirement, confirmation, attachments = _discover_sources(input_dir)
    sources = [requirement, *([confirmation] if confirmation else []), *attachments]
    source_paths = {path.resolve() for path in sources}
    try:
        source_texts = {path.resolve(): read_text_source(path) for path in sources}
    except ValueError as exc:
        raise CoreBuildError(
            str(exc), [{"code": "SOURCE_TEXT_DECODE_FAILED", "message": str(exc)}]
        ) from exc
    document = _load_document_once(draft_file)
    _normalize_document_evidence_paths(
        document,
        input_dir=input_dir,
        repository_root=repository_root,
        source_paths=source_paths,
    )
    document.requirement["source_files"] = [str(path) for path in sources]
    document.requirement["source_text"] = source_texts[requirement.resolve()]
    if confirmation:
        document.requirement["confirmation_text"] = source_texts[confirmation.resolve()]
    document.evidence_sources = [
        {"path": str(path), "sha256": stable_file_content_hash(path)} for path in sources
    ]
    document.generation_metadata.update({"artifact_id": artifact_id, "generated_at": generated_at})
    normalize_once(document)
    return document, source_paths, source_texts


def _categorize_lint_issues(issues: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        {
            **issue,
            "category": (
                "business_blocking"
                if issue.get("code") in BUSINESS_BLOCKING_CODES
                else "technical"
            ),
        }
        for issue in issues
    ]


def _validate_rendered_outline(document: BuildDocument) -> tuple[str, list[dict[str, str]], list[str]]:
    markdown = render_outline(document.ordered_outline)
    try:
        outline = validate_markdown_text(markdown)
        return markdown, [], outline.warnings
    except ValidationError as exc:
        return markdown, [{"code": "MARKDOWN_VALIDATION_FAILED", "message": str(exc)}], []


def lint_draft(
    root: Path, *, input_dir: Path, draft_file: Path, artifact_id: str,
) -> dict[str, Any]:
    """Run the deterministic pre-build checks without writing artifacts or deleting the draft."""

    document, source_paths, source_texts = _prepare_document(
        repository_root=root,
        input_dir=input_dir.resolve(),
        draft_file=draft_file.resolve(),
        artifact_id=artifact_id,
    )
    issues = preflight_once(document, source_paths, source_texts)
    warnings: list[str] = []
    if not issues:
        _, markdown_issues, warnings = _validate_rendered_outline(document)
        issues.extend(markdown_issues)
    categorized = _categorize_lint_issues(issues)
    status = (
        "blocked"
        if any(issue["category"] == "business_blocking" for issue in categorized)
        else "failed" if categorized else "passed"
    )
    return {
        "status": status,
        "issues": categorized,
        "warnings": warnings,
        "testcase_count": len(document.testcases),
    }


def build_from_raw_input(
    root: Path, *, input_dir: Path, draft_file: Path, output_dir: Path,
    artifact_id: str, generated_at: str | None = None,
) -> dict[str, Any]:
    root = root.resolve()
    input_dir = input_dir.resolve()
    draft_file = draft_file.resolve()
    output_dir = output_dir.resolve()
    work_root = root / ".qa-work"
    work_root.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="qa-build-", dir=work_root))
    counters = {"input_read": 0, "draft_load": 0, "normalization": 0, "preflight": 0, "markdown_render": 0, "xmind": 0, "final_validation": 0, "publish": 0}
    try:
        document, source_paths, source_texts = _prepare_document(
            repository_root=root,
            input_dir=input_dir,
            draft_file=draft_file,
            artifact_id=artifact_id,
            generated_at=generated_at,
        )
        counters["input_read"] = 1
        counters["draft_load"] = 1
        counters["normalization"] = 1
        issues = preflight_once(document, source_paths, source_texts)
        counters["preflight"] = 1
        markdown_text = ""
        if not issues:
            markdown_text, markdown_issues, _ = _validate_rendered_outline(document)
            issues.extend(markdown_issues)
        if issues:
            raise CoreBuildError("core preflight failed", issues)

        stage = work_dir / "output"
        stage.mkdir()
        (stage / "requirement-analysis-report.md").write_text(render_analysis(document), encoding="utf-8", newline="\n")
        markdown_path = stage / "testcase.xmind.md"
        markdown_path.write_text(markdown_text, encoding="utf-8", newline="\n")
        (stage / "evidence-traceability.md").write_text(render_traceability(document), encoding="utf-8", newline="\n")
        counters["markdown_render"] = 1
        outline = validate_markdown_file(markdown_path)
        convert_outline(markdown_path, outline, stage / "testcase.xmind")
        counters["xmind"] = 1
        counters_for_report = {**counters, "final_validation": 1, "publish": 1}
        (stage / "generation-report.md").write_text(render_generation_report(document, counters_for_report), encoding="utf-8", newline="\n")
        final_validate_once(stage, repository_root=root)
        counters["final_validation"] = 1
        if output_dir.exists() and any(output_dir.iterdir()):
            raise CoreBuildError(f"output directory is not empty: {output_dir}")
        output_dir.parent.mkdir(parents=True, exist_ok=True)
        if output_dir.exists():
            output_dir.rmdir()
        publish_stage = Path(tempfile.mkdtemp(prefix=".qa-publish-", dir=output_dir.parent))
        try:
            shutil.copytree(stage, publish_stage / "payload")
            (publish_stage / "payload").replace(output_dir)
        finally:
            shutil.rmtree(publish_stage, ignore_errors=True)
        counters["publish"] = 1
        return {
            "status": "passed", "output_dir": str(output_dir),
            "files": sorted(path.name for path in output_dir.iterdir()),
            "testcase_count": len(document.testcases),
            "entry_count": _entry_count(document),
            "warning_codes": [item.get("code", "CORE_WARNING") for item in document.warnings],
            "stages": [{"stage": name, "count": count} for name, count in counters.items()],
            "ignored_legacy_json": sorted(path.name for path in input_dir.glob("*.json") if path.name in {"build-draft.json", "expected.json", "regression-result.json", "manifest.json", "archive-audit.json"}),
        }
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if draft_file.is_relative_to(work_root):
            draft_file.unlink(missing_ok=True)
            parent = draft_file.parent
            while parent != work_root and parent.exists():
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent
        try:
            work_root.rmdir()
        except OSError:
            pass


def _entry_count(document: BuildDocument) -> int:
    branch_names = {
        str(branch.get("name", "")).strip()
        for testcase in document.testcases
        for branch in testcase.get("entry_branches") or []
        if str(branch.get("name", "")).strip()
    }
    shared_names = {
        str(entry).strip()
        for section in document.requirement.get("shared_entry_scope") or []
        for group in section.get("groups", [])
        for entry in group.get("entries", [])
        if str(entry).strip()
    }
    return len(shared_names) if shared_names else len(branch_names)
