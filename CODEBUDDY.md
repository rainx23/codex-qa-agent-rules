# CodeBuddy QA 测试分析总入口

@AGENTS.md

## 唯一权威规则入口

开始任何任务前，必须完整读取仓库根目录的 `AGENTS.md`。

`AGENTS.md` 是本仓库角色边界、任务路由、规则优先级、输出模式和全局门禁的唯一权威入口。本文件仅用于 CodeBuddy 适配，不复制、不改写、不弱化正式 QA 规则。

## 任务执行

1. 根据 `AGENTS.md` 判断当前任务类型和执行边界。
2. 按 `AGENTS.md` 的任务路由读取仓库根目录 `skills/` 下对应的 `SKILL.md`。
3. 普通生成只读取精简运行契约；仅按 Skill 要求读取当前命中的一个 Profile。
4. 所有规则、脚本、Python 契约、测试和产物路径均以仓库根目录为基准。
5. 执行脚本时继续使用仓库根目录的 `scripts/`，不得在 `.codebuddy/` 下复制脚本、Python 契约或正式规则。
6. CodeBuddy 包装 Skill 与原始 Skill 冲突时，始终以根目录 `AGENTS.md`、`skills/` 和 `rules/` 为准。

普通生成只加载 `rules/templates/qa-generation-runtime-contract.md`。首次源模型必须将稳定业务入口、环境和条件分开；不要读取历史产物、根 README、测试 README 或完整 core。首次 Preflight 失败后立即停止，不得修改源模型、创建临时 Python、自动重试或生成第二份诊断。

## CodeBuddy Skill

CodeBuddy 原生 Skill 入口位于：

`.codebuddy/skills/`

这些文件只负责把任务路由到根目录 `skills/` 中的正式 Skill，不保存第二份正式工作流正文。

四个正式用户入口与 Codex 完全一致：`qa-requirement-review`、`qa-requirement-analysis`、`qa-testcase-design`、`qa-code-diff-analysis`。其他包装分别属于内部支撑或可选能力，分类以根 `skills/README.md` 为准。

## 修改与校验

修改规则、Skill、脚本、测试、目录、README、版本或发布内容时，必须先读取：

`rules/core/repository-documentation-rules.md`

日常测试用例生成只校验本次 Requirement/Risk/Testcase Model、XMind Markdown 和 Workbook，不生成 Manifest，不读取或更新 `testcases/index.md`，也不扫描历史 testcase。

只有用户明确要求归档、登记历史产物或更新 Index 时，才使用：

`python scripts/qa.py archive --requirement <requirement.json> --risk <risk.json> --testcase <testcase.json> --source-file <requirement-source>`

修改规则、Skill、Python 契约、脚本、测试、版本、CHANGELOG、目录或 CI 时使用：

`python scripts/qa_repo.py release`
