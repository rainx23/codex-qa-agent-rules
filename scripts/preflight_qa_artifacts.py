#!/usr/bin/env python3
"""Run in-memory QA generation preflight before formal artifacts are published."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from qa_artifact_builder import (
    build_models,
    preflight_models_and_rendering,
    render_analysis_report,
    render_testcase_outline,
    render_xmind_markdown,
)
from qa_contracts import load_json, load_json_value, read_rule_version
from qa_model_normalizer import NormalizationError
from qa_preflight_diagnostics import summarize_issues


def run_preflight(
    root: Path,
    requirement_path: Path,
    risk_path: Path,
    testcase_path: Path,
    *,
    diff_path: Path | None = None,
    coverage_plan_path: Path | None = None,
    source_files: list[Path] | None = None,
    generated_at: str | None = None,
) -> list[dict[str, str]]:
    requirement = load_json(requirement_path)
    risk = load_json(risk_path)
    testcase = load_json(testcase_path)
    diff = load_json(diff_path) if diff_path else None
    coverage = load_json_value(coverage_plan_path) if coverage_plan_path else []
    if not isinstance(coverage, list):
        raise ValueError("coverage plan 根节点必须是数组")
    try:
        models = build_models(
            requirement,
            risk,
            testcase,
            diff_source=diff,
            coverage_assignments=coverage,
            evidence_root=root,
            source_files=[
                path.resolve().relative_to(root.resolve()).as_posix()
                for path in (source_files or [])
            ],
            generated_at=generated_at,
        )
    except NormalizationError as exc:
        return exc.issues
    report = render_analysis_report(models, read_rule_version(root))
    outline = render_testcase_outline(models.testcase)
    markdown = render_xmind_markdown(outline)
    issues, _ = preflight_models_and_rendering(
        root, models, report, markdown, outline
    )
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="在正式写入前以内存对象预检 QA 模型、报告、追踪和 XMind Markdown")
    parser.add_argument("--requirement", required=True, type=Path)
    parser.add_argument("--diff", type=Path)
    parser.add_argument("--risk", required=True, type=Path)
    parser.add_argument("--testcase", required=True, type=Path)
    parser.add_argument("--coverage-plan", type=Path)
    parser.add_argument("--source-file", action="append", default=[], type=Path)
    parser.add_argument("--generated-at")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    try:
        issues = run_preflight(
            root,
            args.requirement,
            args.risk,
            args.testcase,
            diff_path=args.diff,
            coverage_plan_path=args.coverage_plan,
            source_files=args.source_file,
            generated_at=args.generated_at,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        issues = [{
            "artifact": "preflight",
            "json_pointer": "/",
            "error_code": "PREFLIGHT_INPUT_INVALID",
            "message": str(exc),
        }]
    if issues:
        print(json.dumps(
            {"status": "failed", **summarize_issues(issues)},
            ensure_ascii=False,
            indent=2,
        ))
        print(f"SUMMARY passed=0 warning=0 failed={len(issues)}")
        return 1
    print(json.dumps(
        {"status": "passed", **summarize_issues([])},
        ensure_ascii=False,
        indent=2,
    ))
    print("SUMMARY passed=1 warning=0 failed=0")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
