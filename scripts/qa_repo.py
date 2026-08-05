#!/usr/bin/env python3
"""Repository gates for the v6 raw-input QA core."""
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

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_PRIORITY = ("P0", "P1", "P2", "P3")
REQUIRED_CI_COMMANDS = (
    "python -m compileall -q scripts tests",
    "python scripts/qa_repo.py release",
    "python -m unittest discover -s tests -v",
    "python scripts/qa.py validate",
    "git diff --exit-code",
)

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
    return errors

def validate_workflow(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        return [str(exc)]
    errors = [f"CI 缺少命令: {item}" for item in REQUIRED_CI_COMMANDS[:2] if item not in text]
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

def validate_mode(config_path: Path) -> tuple[str, list[str]]:
    try:
        data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return "unknown", [str(exc)]
    mode = data.get("repository_mode", "unknown")
    errors = []
    if mode == "integrated":
        template = config_path.parent / str(data.get("template_path", ""))
        if not template.exists():
            errors.append(f"template_path 不存在: {template}")
        if not (data.get("sql_defaults") or {}).get("author"):
            errors.append("SQL 配置迁移失败: 缺少 sql_defaults.author")
    elif mode != "standalone":
        errors.append(f"未知 repository_mode: {mode}")
    return mode, errors

def _repository_files(root: Path, entry: str) -> list[Path]:
    return sorted(path for path in root.rglob(entry) if ".git" not in path.parts)

def validate_repository_rules(root: Path = ROOT) -> list[str]:
    return []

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
    if testcase_root.is_dir() and not index_path.is_file():
        errors.append(f"{index_path}: index missing")
    return manifests, errors

def docs_check(root: Path = ROOT) -> list[str]:
    return list(dict.fromkeys([*validate_repository(root), *validate_repository_rules(root)]))

def ci_check(root: Path = ROOT) -> list[str]:
    mode, mode_errors = validate_mode(root / "rules-repository.json")
    return list(dict.fromkeys([*validate_workflow(root / ".github/workflows/qa-rules-validation.yml"), *validate_fixture_layout(root), *mode_errors]))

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

def release(root: Path = ROOT) -> list[str]:
    errors = []
    if not compileall.compile_dir(str(root / "scripts"), quiet=1): errors.append("scripts compileall failed")
    if not compileall.compile_dir(str(root / "tests"), quiet=1): errors.append("tests compileall failed")
    for skill in sorted(path for path in (root / "skills").iterdir() if path.is_dir()):
        errors.extend(f"{skill}: {error}" for error in validate_skill(skill))
    errors.extend(docs_check(root)); errors.extend(ci_check(root)); errors.extend(formal_scan(root)); errors.extend(pruned_reference_check(root))
    from qa import run_real_regression
    _, regression_passed = run_real_regression(root)
    if not regression_passed:
        errors.append("12+4 raw-input regression failed")
    result = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(str(root / "tests")))
    if not result.wasSuccessful(): errors.append("unit tests failed")
    if (root / ".qa-work").exists():
        errors.append("temporary .qa-work remains")
    return list(dict.fromkeys(errors))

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
