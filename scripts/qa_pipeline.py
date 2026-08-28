#!/usr/bin/env python3
"""Self-contained and atomic Formal archive routing."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from file_hash_utils import stable_file_content_hash
from qa_core import build_from_raw_input
from qa_core.build import _discover_sources
from qa_core.validation import TRACE_SOURCE_RE, validate_evidence_traceability, validate_output_directory


class BuildFailure(ValueError):
    def __init__(self, message: str, issues: list[dict[str, str]] | None = None):
        super().__init__(message)
        self.issues = issues or []


CORE_NAMES = (
    "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
    "evidence-traceability.md", "generation-report.md",
)
FORMAL_NAMES = ("manifest.json", "delivery-summary.md", "archive-audit.json")
TESTCASE_INDEX_HEADER = ("Artifact", "Archive", "Manifest")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _failure(code: str, message: str) -> BuildFailure:
    return BuildFailure(message, [{"code": code, "message": message}])


def _copy_evidence(sources: list[Path], archive: Path) -> dict[Path, str]:
    evidence = archive / "evidence"
    evidence.mkdir(parents=True)
    mapping: dict[Path, str] = {}
    used: set[str] = set()
    for source in sorted({path.resolve() for path in sources}, key=lambda path: path.as_posix()):
        if not source.is_file():
            raise _failure("ARCHIVE_EVIDENCE_MISSING", f"Archive Evidence source does not exist: {source}")
        candidate = source.name
        index = 2
        while candidate.lower() in used:
            candidate = f"{source.stem}-{index}{source.suffix}"
            index += 1
        used.add(candidate.lower())
        relative = f"evidence/{candidate}"
        shutil.copy2(source, archive / relative)
        mapping[source] = relative
    return mapping


def _rewrite_traceability(trace_path: Path, mapping: dict[Path, str], repository_root: Path) -> None:
    text = trace_path.read_text(encoding="utf-8-sig")

    def replace(match: re.Match[str]) -> str:
        raw, _, excerpt = match.groups()
        source = Path(raw)
        if not source.is_absolute():
            source = repository_root / source
        relative = mapping.get(source.resolve())
        if relative is None:
            raise _failure("ARCHIVE_EVIDENCE_MISSING", f"Trace source was not copied into archive: {raw}")
        archived = trace_path.parent / relative
        return f"- Source: `{relative}`\n- SHA-256: {stable_file_content_hash(archived)}\n- Excerpt: {excerpt}"

    rewritten, count = TRACE_SOURCE_RE.subn(replace, text)
    if count == 0:
        raise _failure("ARCHIVE_VALIDATION_FAILED", "Evidence trace contains no source records")
    trace_path.write_text(rewritten, encoding="utf-8", newline="\n")


def validate_formal_archive(archive: Path) -> dict[str, Any]:
    """Validate Formal solely against files inside its archive root."""

    archive = archive.resolve()
    required = {*CORE_NAMES, *FORMAL_NAMES}
    missing = sorted(name for name in required if not (archive / name).is_file())
    if missing or not (archive / "evidence").is_dir():
        raise _failure("ARCHIVE_VALIDATION_FAILED", f"Formal archive missing files: {missing}")
    try:
        validate_evidence_traceability(archive, repository_root=archive, require_relative=True)
    except ValueError as exc:
        message = str(exc)
        code = message.partition(":")[0] if message.startswith("ARCHIVE_EVIDENCE_") else "ARCHIVE_VALIDATION_FAILED"
        raise _failure(code, message) from exc
    manifest = json.loads((archive / "manifest.json").read_text(encoding="utf-8-sig"))
    if manifest.get("validation_status") != "passed" or manifest.get("preflight_count") != 1 or manifest.get("xmind_count") != 1:
        raise _failure("ARCHIVE_VALIDATION_FAILED", "Formal manifest status or counters are invalid")
    for group in ("core_files", "source_files"):
        for raw, expected_hash in (manifest.get(group) or {}).items():
            relative = Path(raw)
            if relative.is_absolute() or ".." in relative.parts:
                raise _failure("ARCHIVE_EVIDENCE_ABSOLUTE_PATH", f"Unsafe archive path: {raw}")
            if group == "source_files" and (not relative.parts or relative.parts[0] != "evidence"):
                raise _failure("ARCHIVE_EVIDENCE_PATH_ESCAPE", f"Evidence path is outside evidence/: {raw}")
            path = (archive / relative).resolve()
            if not path.is_relative_to(archive) or not path.is_file():
                raise _failure("ARCHIVE_EVIDENCE_MISSING", f"Archive file does not exist: {raw}")
            if _hash(path) != expected_hash:
                raise _failure("ARCHIVE_EVIDENCE_HASH_MISMATCH", f"Archive file hash mismatch: {raw}")
    audit = json.loads((archive / "archive-audit.json").read_text(encoding="utf-8-sig"))
    if audit.get("formal_preflight_count") != 0 or audit.get("additional_xmind_count") != 0:
        raise _failure("ARCHIVE_VALIDATION_FAILED", "Formal audit counters are invalid")
    for name in (audit.get("build") or {}).get("files", []):
        if not (archive / str(name)).is_file():
            raise _failure("ARCHIVE_VALIDATION_FAILED", f"Formal audit references missing file: {name}")
    return manifest


def validate_testcase_index(index: Path) -> list[str]:
    if not index.is_file():
        return [f"{index}: index missing"]
    rows: list[tuple[int, list[str]]] = []
    started = False
    for line_no, line in enumerate(index.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            rows.append((line_no, [cell.strip() for cell in stripped[1:-1].split("|")]))
            started = True
        elif started:
            break
    expected = "、".join(TESTCASE_INDEX_HEADER)
    if len(rows) < 2 or tuple(rows[0][1]) != TESTCASE_INDEX_HEADER:
        return [f"{index}: testcases/index.md 表头不符合当前正式归档索引结构，期望 3 列：{expected}。"]
    if len(rows[1][1]) != 3 or any(not re.fullmatch(r":?-{3,}:?", cell) for cell in rows[1][1]):
        return [f"{index}: testcases/index.md 分隔行必须与 3 列 Schema 一致。"]
    for line_no, cells in rows[2:]:
        if len(cells) != 3:
            return [f"{index}: testcases/index.md 第 {line_no} 行与当前 Schema 不一致，必须为 3 列。"]
    return []


def _prepare_index(index: Path, artifact_id: str, archive: Path) -> tuple[Path, str]:
    header = "# Testcase Index\n\n| " + " | ".join(TESTCASE_INDEX_HEADER) + " |\n| " + " | ".join("---" for _ in TESTCASE_INDEX_HEADER) + " |\n"
    if index.is_file():
        errors = validate_testcase_index(index)
        if errors:
            raise _failure("ARCHIVE_INDEX_UPDATE_FAILED", errors[0])
        current = index.read_text(encoding="utf-8-sig")
    else:
        current = header
    if re.search(rf"^\|\s*{re.escape(artifact_id)}\s*\|", current, re.MULTILINE):
        raise _failure("ARCHIVE_INDEX_UPDATE_FAILED", f"Artifact already exists in Index: {artifact_id}")
    row = f"| {artifact_id} | {archive.as_posix()} | {(archive / 'manifest.json').as_posix()} |\n"
    text = current.rstrip() + "\n" + row
    index.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", delete=False, dir=index.parent, prefix=f".{index.name}.", suffix=".tmp")
    with handle:
        handle.write(text)
    return Path(handle.name), text


def _replace_index(temporary: Path, index: Path) -> None:
    temporary.replace(index)


def archive_artifacts(
    root: Path, *, input_dir: Path, draft_file: Path, output_dir: Path,
    artifact_id: str, index_path: Path, generated_at: str | None = None,
) -> dict[str, Any]:
    """Build, self-validate and publish Formal plus Index as one transaction."""

    root, input_dir = root.resolve(), input_dir.resolve()
    output_dir, index_path = output_dir.resolve(), index_path.resolve()
    if output_dir.exists():
        raise _failure("ARCHIVE_ALREADY_EXISTS", f"Archive already exists: {output_dir}")
    if index_path.is_relative_to(output_dir):
        raise _failure("ARCHIVE_INDEX_UPDATE_FAILED", "Index path cannot be inside the archive directory")
    requirement, confirmation, attachments = _discover_sources(input_dir)
    sources = [requirement, *([confirmation] if confirmation else []), *attachments]
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output_dir.name}.staging-", dir=output_dir.parent))
    local, archive = staging / "core", staging / "archive"
    index_temporary: Path | None = None
    published = False
    try:
        build_result = build_from_raw_input(
            root, input_dir=input_dir, draft_file=draft_file, output_dir=local,
            artifact_id=artifact_id, generated_at=generated_at,
        )
        validate_output_directory(local, repository_root=root)
        archive.mkdir()
        for name in CORE_NAMES:
            shutil.copy2(local / name, archive / name)
        mapping = _copy_evidence(sources, archive)
        _rewrite_traceability(archive / "evidence-traceability.md", mapping, root)
        now = generated_at or datetime.now().astimezone().isoformat(timespec="seconds")
        manifest_data = {
            "artifact_id": artifact_id,
            "rule_version": (root / "RULE_VERSION").read_text(encoding="utf-8").strip(),
            "validation_status": "passed", "archived_at": now,
            "core_files": {name: _hash(archive / name) for name in CORE_NAMES},
            "source_files": {relative: _hash(archive / relative) for relative in mapping.values()},
            "preflight_count": 1, "xmind_count": 1,
        }
        (archive / "manifest.json").write_text(json.dumps(manifest_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (archive / "delivery-summary.md").write_text(
            f"# Delivery Summary\n\n- 状态：通过\n- Artifact：{artifact_id}\n- 核心文件：5\n- XMind：1\n- 来源文件：{len(mapping)}\n",
            encoding="utf-8", newline="\n",
        )
        archived_build = {**build_result, "output_dir": "."}
        (archive / "archive-audit.json").write_text(json.dumps({"build": archived_build, "formal_preflight_count": 0, "additional_xmind_count": 0}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        validate_formal_archive(archive)
        index_temporary, _ = _prepare_index(index_path, artifact_id, output_dir)
        archive.replace(output_dir)
        published = True
        try:
            _replace_index(index_temporary, index_path)
            index_temporary = None
        except OSError as exc:
            shutil.rmtree(output_dir, ignore_errors=False)
            published = False
            raise _failure("ARCHIVE_INDEX_UPDATE_FAILED", f"Index update failed: {index_path}") from exc
        return {"status": "passed", "output_dir": str(output_dir), "core_files": list(CORE_NAMES), "formal_files": list(FORMAL_NAMES), "preflight_count": 1, "xmind_count": 1}
    except BuildFailure:
        raise
    except OSError as exc:
        if published and output_dir.exists():
            shutil.rmtree(output_dir, ignore_errors=False)
        raise _failure("ARCHIVE_VALIDATION_FAILED", f"Formal archive was not published: {exc}") from exc
    finally:
        if index_temporary is not None:
            index_temporary.unlink(missing_ok=True)
        shutil.rmtree(staging, ignore_errors=True)
