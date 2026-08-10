---
name: qa-testcase-design
description: 基于原始需求、用户确认和可选 Diff 设计可执行测试用例并生成正式 Local 或 Formal 交付。Testcase design, XMind and validated QA delivery.
---

# QA 测试用例设计与 XMind

这是四个正式用户工作流之一，也是唯一负责测试用例树和 XMind 生成的入口。

## 输入与规则

原始需求可以来自 MCP、聊天文本、截图、附件或显式本地目录；Agent 在进入正式 Builder 前负责整理内部文本 Evidence 快照，用户无需预先创建输入目录。正式构建输入包含整理后的 `requirement-source.md`、可选 `user-confirmation.md` 和用户明确提供的附件。必须读取：

- `../../rules/core/confirmation-gate.md`
- `../../rules/core/evidence-traceability.md`
- `../../rules/core/requirement-quality.md`
- `../../rules/core/testcase-quality-rules.md`
- `../../rules/core/xmind-structure.md`
- `../../rules/core/artifact-governance-rules.md`
- `../../rules/templates/qa-generation-runtime-contract.md`

`xmind-structure.md` 是唯一展示结构来源，不得新增固定字段节点。

当需求、Diff 或用户明确要求命中“SQL验证”维度时，再读取 `../../rules/core/sql-validation-rules.md`；非 SQL 任务不加载该规则，也不生成 SQL 用例。SQL验证属于核心范围但可执行 SQL 所需的表、字段、Join 关系、过滤字段、枚举值、计算口径、数据范围或数据库方言无法由 Evidence 唯一确定时，按 Confirmation Gate 集中 Blocking；确认前不生成 SQL 用例或正式 XMind。

## 正式工作流

1. 先处理真实业务阻断；用户确认必须在草稿与 Preflight 前应用。
2. 生成任何 TC 前先完成“入口结构规划”，再生成测试点、步骤和预期。
3. 在 `.qa-work/<artifact-id>/build-draft.json` 只写一个内部草稿，内容只表达 `BuildDocument`；Build/Archive 自动定位该文件，普通用户不传草稿路径。不得生成 Requirement/Risk/Testcase/Outline 多模型 JSON。
4. 每个 TC 必须有可执行步骤、可观察预期与真实来源；仅按真实业务、数据源、权限、异常或诊断差异拆分。
   文本来源（含 Markdown、TXT、JSON、YAML、CSV、SQL、LOG）必须通过原文摘录校验；二进制附件只记录路径和哈希，不能单独满足 TC Evidence。
5. 调用 `python ../../scripts/qa.py build --input <raw-input-dir> --output <empty-output-dir>`。不得传 `--engine`，不得调用平行 Builder。
6. 调用 `python ../../scripts/qa.py validate --input <five-file-dir>`；首次失败立即停止，不自动修复重试。
7. 无论成功或失败，都清理本次草稿和 `.qa-work`。

## 入口结构规划

生成任何 TC 前，先从当前 requirement-source、user-confirmation、Diff、代码证据或用户明确附件中提取真实入口；Profile 不能作为业务 Evidence。

1. 没有明确入口：不得从 Profile 或经验补入口。
2. 1 个真实入口：使用单入口结构。
3. 2～5 个真实入口且规则相同：必须建立平级 `entry_branches`。
4. 6+ 个真实入口且全部 TC 共用：优先建立 `shared_entry_scope`。
5. 不同入口业务行为明显不同：拆为独立 TC。
6. 完成入口结构后才能生成步骤文本。
7. 步骤文本不得再次拼接两个以上真实入口名称。

Agent 不负责手工分配最终 TC 编号或按固定维度重排 Testcase；正式 Normalize 会按 `DIMENSIONS` 固定维度顺序进行稳定排序后统一分配 TC 编号。同一维度内的业务顺序，以及入口、`shared_entry_scope`、步骤、预期和 `business_path` 的顺序保持不变。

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

MCP、聊天内容、截图、文件和可访问链接先由 Agent 整理：可验证事实写入 `requirement-source.md`；结构化确认先写入隔离工作区的 UTF-8/UTF-8-SIG JSON，再调用 `qa.py confirm --record-file <file>` 生成 `user-confirmation.md`，成功后删除临时 JSON。Windows/PowerShell 含非 ASCII 内容时禁止使用 `--record-stdin`、默认编码或未指定编码的 `Set-Content`；如由 PowerShell 写 JSON，必须显式使用 `Set-Content -Encoding utf8`。文本附件可参与摘录，二进制附件不能作为唯一 Evidence。用户无需创建输入目录或内部草稿。

成功时只说明用例数量、覆盖维度、真实入口、模拟/正式范围、Warning、一个 XMind 和正式产物目录。非业务 blocking 的生成结构错误只说明未通过正式校验、未产生 XMind、临时文件已清理，且不需要补充业务确认；入口结构错误可概括为“测试用例入口结构不符合正式规则”，顺序错误可概括为“测试用例与 Evidence 顺序不一致”。不得要求普通用户选择 `entry_branches`、编码修复、固定维度排序、TC 编号或“重新生成”。首次正式 Build 仍立即停止，不自动修复重试。不得返回完整 CLI JSON、哈希、内部字段或堆栈。
