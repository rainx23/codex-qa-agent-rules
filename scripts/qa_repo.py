#!/usr/bin/env python3
"""Repository gates for the raw-input QA core."""
from __future__ import annotations
import argparse
import compileall
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Callable
from console_utils import configure_utf8_console
from validate_repository_docs import validate_repository
from qa_pipeline import validate_testcase_index

ROOT = Path(__file__).resolve().parents[1]

SKILL_METADATA_REQUIRED = {"name", "description", "capability", "priority", "domain"}
SKILL_METADATA_OPTIONAL = {"purpose", "input", "output", "usage", "dependencies", "related_skills"}
SKILL_METADATA_LIST_FIELDS = {"input", "output", "usage", "dependencies", "related_skills"}
SKILL_METADATA_CAPABILITIES = {
    "requirement_analysis", "impact_analysis", "testcase_generation",
    "testcase_validation", "artifact_management", "quality_analysis",
    "workflow_planning", "risk_analysis",
}
SKILL_METADATA_PRIORITIES = {"high", "medium", "low"}


def _read_skill_metadata(path: Path) -> tuple[dict[str, object], list[str]]:
    """Read the repository's deliberately small skill-meta.yaml subset."""
    if not path.is_file():
        return {}, ["缺少 skill-meta.yaml"]
    values: dict[str, object] = {}
    current_list: str | None = None
    errors: list[str] = []
    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        if raw_line.startswith("  - "):
            if current_list is None:
                errors.append(f"skill-meta.yaml 第 {line_no} 行列表项没有所属字段")
                continue
            item = raw_line[4:].strip()
            if not item:
                errors.append(f"skill-meta.yaml 第 {line_no} 行列表项为空")
            else:
                assert isinstance(values[current_list], list)
                values[current_list].append(item)
            continue
        if raw_line[0].isspace() or ":" not in raw_line:
            errors.append(f"skill-meta.yaml 第 {line_no} 行格式错误")
            current_list = None
            continue
        key, raw_value = raw_line.split(":", 1)
        key, value = key.strip(), raw_value.strip()
        if key in values:
            errors.append(f"skill-meta.yaml 字段重复: {key}")
            current_list = None
            continue
        if key in SKILL_METADATA_LIST_FIELDS:
            if value == "[]":
                values[key] = []
                current_list = None
            elif value:
                errors.append(f"skill-meta.yaml 字段 {key} 必须是列表")
                values[key] = value
                current_list = None
            else:
                values[key] = []
                current_list = key
        else:
            values[key] = value.strip("'\"")
            current_list = None
    return values, errors


def validate_skill_metadata(skill_dir: Path) -> list[str]:
    values, errors = _read_skill_metadata(skill_dir / "skill-meta.yaml")
    allowed = SKILL_METADATA_REQUIRED | SKILL_METADATA_OPTIONAL
    missing = sorted(SKILL_METADATA_REQUIRED - set(values))
    unknown = sorted(set(values) - allowed)
    if missing:
        errors.append(f"skill-meta.yaml 缺少必填字段: {', '.join(missing)}")
    if unknown:
        errors.append(f"skill-meta.yaml 包含未知字段: {', '.join(unknown)}")
    for key in SKILL_METADATA_REQUIRED | {"purpose"}:
        if key in values and (not isinstance(values[key], str) or not values[key]):
            errors.append(f"skill-meta.yaml 字段 {key} 必须是非空字符串")
    for key in SKILL_METADATA_LIST_FIELDS:
        if key in values and (
            not isinstance(values[key], list)
            or any(not isinstance(item, str) or not item for item in values[key])
        ):
            errors.append(f"skill-meta.yaml 字段 {key} 必须是字符串列表")
    if values.get("name") != skill_dir.name:
        errors.append("skill-meta.yaml name 必须与目录一致")
    if values.get("capability") not in SKILL_METADATA_CAPABILITIES:
        errors.append("skill-meta.yaml capability 不在允许枚举中")
    if values.get("priority") not in SKILL_METADATA_PRIORITIES:
        errors.append("skill-meta.yaml priority 不在允许枚举中")
    if values.get("domain") != "all":
        errors.append("skill-meta.yaml domain 当前必须为 all")
    return errors


def validate_skill(skill_dir: Path) -> list[str]:
    errors: list[str] = []
    path = skill_dir / "SKILL.md"
    if not path.is_file():
        return ["缺少 SKILL.md"]
    text = path.read_text(encoding="utf-8-sig")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return ["缺少合法 YAML frontmatter"]
    values = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            values[key.strip()] = value.strip().strip("'\"")
    if set(values) != {"name", "description"}:
        errors.append("frontmatter 只能包含 name、description")
    if values.get("name") != skill_dir.name:
        errors.append("name 必须与目录一致")
    agent = skill_dir / "agents" / "openai.yaml"
    if not agent.is_file():
        errors.append("缺少 agents/openai.yaml")
    errors.extend(validate_skill_metadata(skill_dir))
    return errors

def validate_workflow(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        return [str(exc)]
    required = ("python scripts/qa_repo.py release", "git diff --exit-code")
    errors = [f"CI 缺少命令: {item}" for item in required if item not in text]
    if "|| true" in text:
        errors.append("CI must not use || true")
    return errors

def validate_fixture_layout(root: Path = ROOT) -> list[str]:
    errors = []
    if (root / "src/customer-query.java").exists():
        errors.append("customer-query.java 只能存在于 Fixture")
    if not (root / "tests/fixtures/sources/customer-query.java").is_file():
        errors.append("缺少 customer-query Fixture")
    return errors

def discover_formal_manifests(testcase_root: Path) -> tuple[list[Path], list[Path], list[str]]:
    if not testcase_root.is_dir():
        return [], [], []
    paths = sorted(testcase_root.glob("**/manifest.json"))
    return paths, [], []

def validate_formal_artifacts(testcase_root: Path, index_path: Path) -> tuple[list[Path], list[str]]:
    manifests, _, errors = discover_formal_manifests(testcase_root)
    required = {"requirement-analysis-report.md", "testcase.xmind.md", "testcase.xmind", "evidence-traceability.md", "generation-report.md"}
    for manifest in manifests:
        directory = manifest.parent
        try:
            data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{manifest}: {exc}")
            continue
        missing = required - {path.name for path in directory.iterdir() if path.is_file()}
        if missing:
            errors.append(f"{manifest}: missing {sorted(missing)}")
        if data.get("preflight_count") != 1 or data.get("xmind_count") != 1:
            errors.append(f"{manifest}: core build counts must equal one")
    if testcase_root.is_dir():
        errors.extend(validate_testcase_index(index_path))
    return manifests, errors

def docs_check(root: Path = ROOT) -> list[str]:
    return validate_repository(root)

def ci_check(root: Path = ROOT) -> list[str]:
    return list(dict.fromkeys([*validate_workflow(root / ".github/workflows/qa-rules-validation.yml"), *validate_fixture_layout(root)]))

def formal_scan(root: Path = ROOT) -> list[str]:
    return validate_formal_artifacts(root / "testcases", root / "testcases/index.md")[1]

def pruned_reference_check(root: Path = ROOT) -> list[str]:
    encoded = ("6170692d6175746f6d6174696f6e", "6170695f6175746f6d6174696f6e",
               "657865637574696f6e2d696e7374616e6365", "76616c75652d6173736573736d656e74",
               "74657374636173652d76616c7565", "636f6d706172655f64646c",
               "70617273655f636861745f64646c", "73716c2d6172746966616374",
               "73716c2d7374796c65", "7a656e74616f", "736368656d612d6578706f7274",
               "736368656d615f6578706f7274")
    terms = tuple(bytes.fromhex(value).decode("ascii") for value in encoded)
    errors = []
    roots = ("scripts", "skills", ".codebuddy", "rules", "tests", "docs")
    for name in roots:
        for path in (root / name).rglob("*"):
            if path.is_file() and path.suffix.lower() in {".py", ".md", ".json", ".yml", ".yaml"}:
                text = path.read_text(encoding="utf-8-sig", errors="ignore").lower()
                if any(term in text for term in terms):
                    errors.append(f"deleted capability reference remains: {path}")
    return errors

def compile_check(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    if not compileall.compile_dir(str(root / "scripts"), quiet=1): errors.append("scripts compileall failed")
    if not compileall.compile_dir(str(root / "tests"), quiet=1): errors.append("tests compileall failed")
    return errors

def repository_check(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    for skill in sorted(path for path in (root / "skills").iterdir() if path.is_dir()):
        errors.extend(f"{skill}: {error}" for error in validate_skill(skill))
    errors.extend(docs_check(root)); errors.extend(ci_check(root)); errors.extend(pruned_reference_check(root))
    if (root / ".qa-work").exists():
        errors.append("temporary .qa-work remains")
    return errors

def regression_check(root: Path = ROOT) -> list[str]:
    from qa import run_real_regression
    _, regression_passed = run_real_regression(root)
    return [] if regression_passed else ["raw-input regression failed"]

def unittest_check(root: Path = ROOT) -> list[str]:
    result = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(str(root / "tests")))
    return [] if result.wasSuccessful() else ["unit tests failed"]

def release(root: Path = ROOT) -> list[str]:
    stages = (
        ("compile", lambda: compile_check(root)),
        ("regression", lambda: regression_check(root)),
        ("unittest", lambda: unittest_check(root)),
        ("repository", lambda: repository_check(root)),
        ("formal-scan", lambda: formal_scan(root)),
    )
    for name, action in stages:
        errors = action()
        print(f"[{name}] {'failed' if errors else 'passed'}")
        if errors:
            return [f"{name}: {error}" for error in errors]
    return []

def _run(name: str, action: Callable[[], list[str]]) -> int:
    errors = action()
    print(json.dumps({"command":name,"status":"failed" if errors else "passed","errors":errors}, ensure_ascii=False, indent=2))
    return 1 if errors else 0

def build_parser() -> argparse.ArgumentParser:
    parser=argparse.ArgumentParser(); commands=parser.add_subparsers(dest="command", required=True)
    for name in ("release","formal-scan","docs-check","ci-check"): commands.add_parser(name)
    return parser

def main(argv=None) -> int:
    configure_utf8_console()
    args=build_parser().parse_args(argv)
    return _run(args.command, globals()[args.command.replace("-","_")])

if __name__ == "__main__": raise SystemExit(main())
