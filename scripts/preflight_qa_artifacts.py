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
    render_xmind_markdown,
)
from qa_contracts import load_json, read_rule_version


def run_preflight(
    root: Path,
    requirement_path: Path,
    risk_path: Path,
    testcase_path: Path,
    *,
    diff_path: Path | None = None,
    coverage_plan_path: Path | None = None,
) -> list[dict[str, str]]:
    requirement = load_json(requirement_path)
    risk = load_json(risk_path)
    testcase = load_json(testcase_path)
    diff = load_json(diff_path) if diff_path else None
    coverage = load_json(coverage_plan_path) if coverage_plan_path else []
    if not isinstance(coverage, list):
        raise ValueError("coverage plan 根节点必须是数组")
    models = build_models(
        requirement,
        risk,
        testcase,
        diff_source=diff,
        coverage_assignments=coverage,
    )
    report = render_analysis_report(models, read_rule_version(root))
    markdown = render_xmind_markdown(models.testcase)
    issues, _ = preflight_models_and_rendering(root, models, report, markdown)
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="在正式写入前以内存对象预检 QA 模型、报告、追踪和 XMind Markdown")
    parser.add_argument("--requirement", required=True, type=Path)
    parser.add_argument("--diff", type=Path)
    parser.add_argument("--risk", required=True, type=Path)
    parser.add_argument("--testcase", required=True, type=Path)
    parser.add_argument("--coverage-plan", type=Path)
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
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        issues = [{
            "artifact": "preflight",
            "json_pointer": "/",
            "error_code": "PREFLIGHT_INPUT_INVALID",
            "message": str(exc),
        }]
    if issues:
        print(json.dumps({"status": "failed", "errors": issues}, ensure_ascii=False, indent=2))
        print(f"SUMMARY passed=0 warning=0 failed={len(issues)}")
        return 1
    print(json.dumps({"status": "passed", "errors": []}, ensure_ascii=False, indent=2))
    print("SUMMARY passed=1 warning=0 failed=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
