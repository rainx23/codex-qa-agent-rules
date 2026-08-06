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

## 正式工作流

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

## Profile 路由

- 页面、列表、卡片、弹窗、下钻、导出、字段配置 → `../../rules/profiles/web-ui.md`
- 资金、持仓、交易、策略、行情、指标、金额精度 → `../../rules/profiles/finance-trading.md`
- API、请求响应、状态码、字段兼容、幂等 → `../../rules/profiles/api.md`
- 角色、越权、数据隔离、脱敏、安全边界 → `../../rules/profiles/permission-security.md`
- 性能、稳定性、并发、浏览器兼容 → `../../rules/profiles/nonfunctional.md`

只加载明确命中的 Profile，多 Profile 去重；它们只补充风险扫描，不能覆盖用户确认或核心规则，也不得机械转换成 TC。

## 输入与返回

聊天内容、截图、文件和可访问链接先由 Agent 整理：可验证事实写入 `requirement-source.md`，确认写入 `user-confirmation.md`；文本附件可参与摘录，二进制附件不能作为唯一 Evidence。用户无需创建内部草稿。

成功时只说明用例数量、覆盖维度、真实入口、模拟/正式范围、Warning、一个 XMind 和正式产物目录；失败时说明阶段、原因、影响对象、正式文件与清理结果。不得返回完整 CLI JSON、哈希、内部字段或堆栈。
