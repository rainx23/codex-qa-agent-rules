---
name: qa-testcase-design
description: 基于原始需求、用户确认和可选 Diff 设计可执行测试用例并生成正式 Local 或 Formal 交付。Testcase design, XMind and validated QA delivery.
---

# QA 测试用例设计与 XMind

这是四个正式用户工作流之一，也是唯一负责测试用例树和 XMind 生成的入口。

## 输入与规则

输入目录包含 `requirement-source.md`、可选 `user-confirmation.md` 和用户明确提供的附件。必须读取：

- `../../rules/core/confirmation-gate.md`
- `../../rules/core/evidence-traceability.md`
- `../../rules/core/requirement-quality.md`
- `../../rules/core/testcase-quality-rules.md`
- `../../rules/core/xmind-structure.md`
- `../../rules/core/artifact-governance-rules.md`
- `../../rules/templates/qa-generation-runtime-contract.md`

`xmind-structure.md` 是唯一展示结构来源，不得新增固定字段节点。

## v6 工作流

1. 先处理真实业务阻断；用户确认必须在草稿与 Preflight 前应用。
2. 在 `.qa-work/<artifact-id>/build-draft.json` 只写一个内部草稿，内容只表达 `BuildDocument`；Build/Archive 自动定位该文件，普通用户不传草稿路径。不得生成 Requirement/Risk/Testcase/Outline 多模型 JSON。
3. 每个 TC 必须有可执行步骤、可观察预期与真实来源；仅按真实业务、数据源、权限、异常或诊断差异拆分。
   文本来源（含 Markdown、TXT、JSON、YAML、CSV、SQL、LOG）必须通过原文摘录校验；二进制附件只记录路径和哈希，不能单独满足 TC Evidence。
4. 调用 `python ../../scripts/qa.py build --input <raw-input-dir> --output <empty-output-dir>`。不得传 `--engine`，不得调用平行 Builder。
5. 调用 `python ../../scripts/qa.py validate --input <five-file-dir>`；首次失败立即停止，不自动修复重试。
6. 无论成功或失败，都清理本次草稿和 `.qa-work`。

Local 成功目录严格包含：

- `requirement-analysis-report.md`
- `testcase.xmind.md`
- 唯一 `testcase.xmind`
- `evidence-traceability.md`
- `generation-report.md`

只有用户明确要求 Formal、Manifest、Index 或 Evidence Bundle 时，才调用 `qa.py archive --input <dir> --output <dir> --index <index.md>`。Formal 必须复用同一次核心构建，不得二次 Preflight 或生成第二个 XMind。
