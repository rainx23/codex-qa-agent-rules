#!/usr/bin/env python3
"""Formal archive routing for the single BuildDocument core."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from qa_core import build_from_raw_input
from qa_core.validation import validate_output_directory


class BuildFailure(ValueError):
    def __init__(self, message: str, issues: list[dict[str, str]] | None = None):
        super().__init__(message)
        self.issues = issues or []


CORE_NAMES = (
    "requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind",
    "evidence-traceability.md", "generation-report.md",
)


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def _append_index(index: Path, artifact_id: str, archive_dir: Path, manifest: Path) -> None:
    header = "# Testcase Index\n\n| Artifact | Archive | Manifest |\n|---|---|---|\n"
    current = index.read_text(encoding="utf-8-sig") if index.is_file() else header
    row = f"| {artifact_id} | {archive_dir.as_posix()} | {manifest.as_posix()} |\n"
    if row not in current:
        _atomic_text(index, current.rstrip() + "\n" + row)


def archive_artifacts(
    root: Path, *, input_dir: Path, draft_file: Path, output_dir: Path,
    artifact_id: str, index_path: Path, generated_at: str | None = None,
) -> dict[str, Any]:
    """Build once, preserve the five core files, then append governance files."""

    root = root.resolve()
    output_dir = output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise BuildFailure(f"archive output directory is not empty: {output_dir}")
    parent = output_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".qa-archive-", dir=parent))
    local = staging / "core"
    try:
        build_result = build_from_raw_input(
            root, input_dir=input_dir, draft_file=draft_file, output_dir=local,
            artifact_id=artifact_id, generated_at=generated_at,
        )
        validate_output_directory(local, repository_root=root)
        source_files = [path for path in sorted(input_dir.resolve().iterdir()) if path.is_file() and path.suffix.lower() != ".json"]
        evidence = staging / "archive" / "evidence"
        evidence.mkdir(parents=True)
        for source in source_files:
            shutil.copy2(source, evidence / source.name)
        archive_stage = staging / "archive"
        for name in CORE_NAMES:
            shutil.copy2(local / name, archive_stage / name)
        now = generated_at or datetime.now().astimezone().isoformat(timespec="seconds")
        manifest_data = {
            "artifact_id": artifact_id, "rule_version": (root / "RULE_VERSION").read_text(encoding="utf-8").strip(),
            "validation_status": "passed", "archived_at": now,
            "core_files": {name: _hash(archive_stage / name) for name in CORE_NAMES},
            "source_files": {f"evidence/{path.name}": _hash(path) for path in source_files},
            "preflight_count": 1, "xmind_count": 1,
        }
        manifest = archive_stage / "manifest.json"
        manifest.write_text(json.dumps(manifest_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary = archive_stage / "delivery-summary.md"
        summary.write_text(
            f"# Delivery Summary\n\n- 状态：通过\n- Artifact：{artifact_id}\n- 核心文件：5\n- XMind：1\n- 来源文件：{len(source_files)}\n",
            encoding="utf-8", newline="\n",
        )
        audit = archive_stage / "archive-audit.json"
        audit.write_text(json.dumps({"build": build_result, "formal_preflight_count": 0, "additional_xmind_count": 0}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if output_dir.exists():
            output_dir.rmdir()
        archive_stage.replace(output_dir)
        _append_index(index_path.resolve(), artifact_id, output_dir, output_dir / "manifest.json")
        return {"status": "passed", "output_dir": str(output_dir), "core_files": list(CORE_NAMES), "formal_files": ["manifest.json", "delivery-summary.md", "archive-audit.json"], "preflight_count": 1, "xmind_count": 1}
    finally:
        shutil.rmtree(staging, ignore_errors=True)
