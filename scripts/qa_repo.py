#!/usr/bin/env python3
"""Repository-only QA schema, documentation, CI and release gates."""

from __future__ import annotations

import argparse
import compileall
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Callable

from qa_contracts import (
    MODEL_VALIDATORS,
    PENDING_SEVERITIES,
    PENDING_STATUSES,
    RISK_DISPOSITIONS,
    VALIDATION_STATUSES,
    load_json,
    read_rule_version,
    schema_documents,
    validate_model_links,
)
from validate_repository_docs import validate_repository
from validate_manifest import validate_manifest_file
from validate_testcase_index import validate_index


ROOT = Path(__file__).resolve().parents[1]


def render_schema(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def validate_skill(skill_dir: Path) -> list[str]:
    errors: list[str] = []
    skill_file = skill_dir / "SKILL.md"
    if not skill_file.is_file():
        return ["缺少 SKILL.md"]
    try:
        text = skill_file.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return ["SKILL.md 必须使用 UTF-8 编码"]
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return ["缺少合法 YAML frontmatter"]
    values: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            errors.append(f"frontmatter 行非法：{line}")
            continue
        values[key.strip()] = value.strip().strip(chr(34) + "'")
    if set(values) != {"name", "description"}:
        errors.append("frontmatter 只能且必须包含 name、description")
    name = values.get("name", "")
    if name != skill_dir.name or not re.fullmatch(r"[a-z0-9-]{1,64}", name):
        errors.append("name 必须与目录一致并使用 hyphen-case")
    description = values.get("description", "")
    if not description:
        errors.append("description 不能为空")
    elif not re.search(r"[\u4e00-\u9fff]", description) or not re.search(r"[A-Za-z]", description):
        errors.append("description 必须包含中文场景说明和必要英文触发词")
    for reference in sorted(set(re.findall(r"(?:\.\./){2}(?:rules|scripts)/[A-Za-z0-9_./-]+", text))):
        target = (skill_dir / reference.rstrip(".,;，。；")).resolve()
        if not target.exists():
            errors.append(f"引用不存在：{reference}")
    agent_file = skill_dir / "agents" / "openai.yaml"
    if not agent_file.is_file():
        errors.append("缺少 agents/openai.yaml")
    else:
        agent = agent_file.read_text(encoding="utf-8-sig")
        for field in ("display_name:", "short_description:", "default_prompt:"):
            if not re.search(rf"(?m)^\s*{re.escape(field)}\s*\S", agent):
                errors.append(f"openai.yaml 的 {field[:-1]} 不能为空")
        if "interface:" not in agent:
            errors.append("openai.yaml 缺少 interface:")
        if "$" + name not in agent:
            errors.append("default_prompt 必须显式引用 Skill 名称")
    return errors


REQUIRED_CI_COMMANDS = (
    "python -m compileall -q scripts tests",
    "python scripts/qa_repo.py release",
    "python -m unittest discover -s tests -v",
    "python scripts/qa.py validate",
    "git diff --exit-code",
)


def validate_workflow(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        return [str(exc)]
    errors: list[str] = []
    if "\t" in text:
        errors.append("YAML 禁止 Tab 缩进")
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if (len(line) - len(line.lstrip(" "))) % 2:
            errors.append(f"第 {line_no} 行缩进不是 2 空格倍数")
    for trigger in ("push:", "pull_request:", "workflow_dispatch:"):
        if trigger not in text:
            errors.append(f"缺少触发器：{trigger}")
    if not re.search(r"python-version:\s*\[[^\]]*['\"]3\.10['\"]", text):
        errors.append("Python matrix 缺少 3.10")
    for command in REQUIRED_CI_COMMANDS:
        if command not in text:
            errors.append(f"CI 缺少命令：{command}")
    if "RUNNER_TEMP" not in text:
        errors.append("XMind 临时产物未写入 RUNNER_TEMP")
    if re.search(r"(?:>|>>|tee)\s+testcases/(?!manifest\.example\.json)", text):
        errors.append("CI 不得写入历史 testcases 产物")
    return errors


FIXTURE_EXTENSIONS = {".java", ".sql", ".json", ".xmind", ".png"}
ILLEGAL_FIXTURE_PATH = re.compile(r"(?:[A-Za-z]:\\|/Users/|/home/|\.\./)")


def validate_fixture_layout(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    for base in (root / "src", root / "scripts", root / "rules", root / "qa-knowledge/actual"):
        if base.exists():
            for path in base.rglob("*"):
                if path.is_file() and path.suffix.lower() in FIXTURE_EXTENSIONS and "fixture" in path.name.lower():
                    errors.append(f"test fixture is outside tests/fixtures: {path.relative_to(root).as_posix()}")
    source_fixture = root / "tests/fixtures/sources/customer-query.java"
    if not source_fixture.is_file():
        errors.append("customer-query.java fixture is missing")
    elif "TEST FIXTURE ONLY" not in source_fixture.read_text(encoding="utf-8"):
        errors.append("customer-query.java lacks TEST FIXTURE ONLY marker")
    for path in (root / "tests/fixtures").rglob("*"):
        if path.is_file() and "anti_hallucination" not in path.parts and path.suffix.lower() in {".json", ".md", ".sql", ".java"}:
            if ILLEGAL_FIXTURE_PATH.search(path.read_text(encoding="utf-8", errors="replace")):
                errors.append(f"fixture contains machine-specific or parent path: {path.relative_to(root).as_posix()}")
    if "--update-golden" in (root / ".github/workflows/qa-rules-validation.yml").read_text(encoding="utf-8"):
        errors.append("CI must never update Golden files")
    return errors


MIRRORED_ENTRIES = (
    "AGENTS.md", "README.md", "RULE_VERSION", ".github", "docs", "rules", "skills", "scripts", "tests",
    "tests/fixtures/artifacts/manifest-example.json", "qa-knowledge",
)


def _repository_files(root: Path, entry: str) -> list[Path]:
    path = root / entry
    if not path.exists():
        return []
    if path.is_file():
        return [path]
    return [item for item in path.rglob("*") if item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc"]


def validate_mode(config_path: Path) -> tuple[str, list[str]]:
    try:
        data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return "unknown", [f"仓库模式配置无法读取：{exc}"]
    mode = data.get("repository_mode")
    sql_defaults = data.get("sql_defaults")
    errors: list[str] = []
    if not isinstance(sql_defaults, dict) or not str(sql_defaults.get("author", "")).strip():
        errors.append("SQL 配置迁移失败：必须显式配置 rules-repository.json.sql_defaults.author；禁止静默回退")
    if mode not in {"standalone", "integrated"}:
        return str(mode), [*errors, "repository_mode 只允许 standalone 或 integrated"]
    if mode == "standalone":
        if data.get("template_path"):
            errors.append("standalone 模式不得配置 template_path")
        return mode, errors
    template_path = data.get("template_path")
    if not isinstance(template_path, str) or not template_path:
        return mode, [*errors, "integrated 模式必须配置 template_path"]
    root = config_path.resolve().parent
    template = (root / template_path).resolve()
    if root not in template.parents or not template.is_dir():
        return mode, [*errors, f"integrated 模式模板目录不存在或越界：{template_path}"]
    for entry in MIRRORED_ENTRIES:
        for source in _repository_files(root, entry):
            relative = source.relative_to(root)
            target = template / relative
            if not target.is_file():
                errors.append(f"模板缺少文件：{relative.as_posix()}")
            elif hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256(target.read_bytes()).digest():
                errors.append(f"双目录内容不一致：{relative.as_posix()}")
    return mode, errors


CANONICAL_PRIORITY = [
    "用户本轮明确确认", "第三部分产品实现方案", "明确验收标准", "正式变更记录",
    "正式接口/字段/数据口径", "第二部分补充", "第一部分背景", "截图", "当前代码",
]


def validate_repository_rules(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    try:
        contract = json.loads((root / "rules/core/canonical-rules.json").read_text(encoding="utf-8"))
    except Exception as error:
        return [f"canonical rules cannot be read: {error}"]
    if contract.get("schema_version") != "2.0.0":
        errors.append("canonical Schema Version must be 2.0.0")
    if contract.get("zentao_evidence_priority") != CANONICAL_PRIORITY:
        errors.append("canonical Zentao priority differs from the required order")
    for name, expected in {
        "confirmation_severity": list(PENDING_SEVERITIES),
        "confirmation_status": list(PENDING_STATUSES),
        "risk_disposition": list(RISK_DISPOSITIONS),
        "manifest_validation_status": list(VALIDATION_STATUSES),
    }.items():
        if contract.get(name) != expected:
            errors.append(f"canonical {name} differs from qa_contracts.py")
    canonical_line = " > ".join(CANONICAL_PRIORITY)
    occurrences: list[str] = []
    for path in [*(root / "rules").rglob("*.md"), *(root / "skills").rglob("*.md"), root / "AGENTS.md", root / "README.md"]:
        text = path.read_text(encoding="utf-8")
        if canonical_line in text:
            occurrences.append(path.relative_to(root).as_posix())
        if "|| true" in text and path.suffix in {".yml", ".yaml"}:
            errors.append(f"{path}: CI must not use || true")
    if occurrences != ["rules/profiles/zentao.md"]:
        errors.append(f"Zentao priority must have one authority; found {occurrences}")
    return errors


def discover_formal_manifests(testcase_root: Path) -> tuple[list[Path], list[Path], list[str]]:
    active: list[Path] = []
    historical: list[Path] = []
    errors: list[str] = []
    if not testcase_root.is_dir():
        return [], [], [f"正式产物目录不存在：{testcase_root}"]
    for path in sorted(testcase_root.glob("**/manifest.json")):
        relative_parts = path.relative_to(testcase_root).parts
        if relative_parts and relative_parts[0] == "drafts":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Manifest 无法读取：{path}: {exc}")
            continue
        if data.get("validation_status") == "passed":
            (historical if data.get("lifecycle_status") in {"superseded", "archived"} else active).append(path)
    return active, historical, errors


def discover_passed_manifests(testcase_root: Path) -> tuple[list[Path], list[str]]:
    active, historical, errors = discover_formal_manifests(testcase_root)
    return active + historical, errors


def validate_formal_artifacts(testcase_root: Path, index_path: Path) -> tuple[list[Path], list[str]]:
    active, historical, errors = discover_formal_manifests(testcase_root)
    for path in active + historical:
        _, manifest_errors = validate_manifest_file(path)
        errors.extend(f"{path}: {error}" for error in manifest_errors)
    errors.extend(f"{index_path}: {error}" for error in validate_index(index_path))
    return active + historical, list(dict.fromkeys(errors))


def schema_check(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    documents = schema_documents(root)
    for name, schema in documents.items():
        try:
            decoded = json.loads(render_schema(schema))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{name}: Schema 无法 JSON 序列化: {exc}")
            continue
        missing = sorted({"$schema", "title", "type", "properties"} - decoded.keys())
        if missing:
            errors.append(f"{name}: Schema 缺少必要结构: {missing}")

    fixture_dir = root / "tests" / "fixtures" / "models"
    fixture_names = {
        "requirement": "requirement-analysis.json",
        "diff": "diff-impact.json",
        "risk": "risk-coverage-matrix.json",
        "testcase": "testcase-model.json",
        "data_validation": "data-validation-valid.json",
        "api_automation": "api-automation-valid.json",
    }
    models: dict[str, dict] = {}
    for kind, name in fixture_names.items():
        path = fixture_dir / name
        if not path.is_file():
            errors.append(f"缺少模型 Fixture：{path}")
            continue
        try:
            models[kind] = load_json(path)
            errors.extend(f"{path}: {error}" for error in MODEL_VALIDATORS[kind](models[kind]))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{path}: {exc}")
    if {"requirement", "diff", "risk", "testcase"}.issubset(models):
        errors.extend(
            "模型交接：" + error
            for error in validate_model_links(
                models["requirement"], models["diff"], models["risk"], models["testcase"]
            )
        )
    return list(dict.fromkeys(errors))


def schema_export(output: Path, root: Path = ROOT) -> list[str]:
    """Explicitly export generated Schemas; normal checks never write them."""
    try:
        output.mkdir(parents=True, exist_ok=True)
        for name, schema in schema_documents(root).items():
            (output / name).write_text(render_schema(schema), encoding="utf-8", newline="\n")
    except (OSError, TypeError, ValueError) as exc:
        return [str(exc)]
    return []


def docs_check(root: Path = ROOT) -> list[str]:
    errors = validate_repository(root)
    try:
        version = read_rule_version(root)
    except (OSError, ValueError) as exc:
        return [*errors, str(exc)]
    example = root / "tests" / "fixtures" / "artifacts" / "manifest-example.json"
    try:
        data = json.loads(example.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{example}: {exc}")
    else:
        if data.get("rule_version") != version:
            errors.append(
                f"Manifest 示例 rule_version={data.get('rule_version')} 与 RULE_VERSION={version} 不一致"
            )
    errors.extend(validate_repository_rules(root))
    return list(dict.fromkeys(errors))


def ci_check(root: Path = ROOT) -> list[str]:
    errors = validate_workflow(root / ".github" / "workflows" / "qa-rules-validation.yml")
    errors.extend(validate_fixture_layout(root))
    mode, mode_errors = validate_mode(root / "rules-repository.json")
    errors.extend(mode_errors)
    if mode not in {"standalone", "integrated"}:
        errors.append(f"未知 repository_mode：{mode}")
    return list(dict.fromkeys(errors))


def formal_scan(root: Path = ROOT) -> list[str]:
    _, errors = validate_formal_artifacts(root / "testcases", root / "testcases" / "index.md")
    return errors


def release(root: Path = ROOT) -> list[str]:
    """Run repository gates in-process; never spawn Python validator subprocesses."""

    errors: list[str] = []
    if not compileall.compile_dir(str(root / "scripts"), quiet=1):
        errors.append("scripts compileall failed")
    if not compileall.compile_dir(str(root / "tests"), quiet=1):
        errors.append("tests compileall failed")
    for skill_dir in sorted(path for path in (root / "skills").iterdir() if path.is_dir()):
        errors.extend(f"{skill_dir}: {error}" for error in validate_skill(skill_dir))
    errors.extend(schema_check(root))
    errors.extend(docs_check(root))
    errors.extend(ci_check(root))
    errors.extend(formal_scan(root))
    errors.extend(validate_index(root / "testcases" / "index.md"))
    suite = unittest.defaultTestLoader.discover(str(root / "tests"))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful():
        errors.append(
            "full unittest failed: "
            f"failures={len(result.failures)} errors={len(result.errors)}"
        )
    return list(dict.fromkeys(errors))


def _run(name: str, action: Callable[[], list[str]]) -> int:
    errors = action()
    for error in errors:
        print(f"FAIL {name}: {error}", file=sys.stderr)
    if not errors:
        print(f"PASS {name}")
    print(f"SUMMARY passed={int(not errors)} warning=0 failed={len(errors)}")
    return int(bool(errors))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="QA 仓库维护统一入口")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("schema-check", help="在内存中生成并校验 Schema")
    schema_export_parser = commands.add_parser("schema-export", help="显式导出临时 JSON Schema")
    schema_export_parser.add_argument("--output", type=Path, required=True)
    commands.add_parser("release", help="运行完整仓库发布门禁")
    commands.add_parser("formal-scan", help="扫描 Formal 产物与 Index")
    commands.add_parser("docs-check", help="校验文档、版本和 Skill 目录")
    commands.add_parser("ci-check", help="校验 CI、Fixture 和仓库模式")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "schema-check":
        return _run("schema-check", lambda: schema_check(ROOT))
    if args.command == "schema-export":
        return _run("schema-export", lambda: schema_export(args.output, ROOT))
    actions: dict[str, Callable[[], list[str]]] = {
        "release": lambda: release(ROOT),
        "formal-scan": lambda: formal_scan(ROOT),
        "docs-check": lambda: docs_check(ROOT),
        "ci-check": lambda: ci_check(ROOT),
    }
    return _run(args.command, actions[args.command])


if __name__ == "__main__":
    raise SystemExit(main())
