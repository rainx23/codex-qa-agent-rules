---
name: qa-code-diff-analysis
description: 分析 Git Diff、Commit、PR 或环境代码差异，识别前后端、接口、SQL、权限、配置和上下游影响，输出测试点与回归范围。Code diff analysis, test impact and regression scope.
---

# QA 代码 Diff 测试分析

这是四个正式用户工作流之一。默认只输出影响分析和测试点，不强制生成 XMind。

## 中文触发示例

- 根据 Git Diff 输出测试点。
- 分析这次代码变更的影响。
- 对比代码并给出回归范围。

## 输入

- Git 工作区、暂存区、Commit、Commit 范围、PR 补丁或两套代码的明确比较范围。
- 可选的 MCP 需求、聊天文本、截图、附件、显式本地目录、当前用户确认和业务补充说明；Agent 在交接正式 Builder 前负责整理内部文本 Evidence 快照。

## 共享规则

完整读取 `../../rules/core/diff-impact-rules.md`、`../../rules/core/evidence-traceability.md`、`../../rules/core/confirmation-gate.md` 和 `../../rules/core/requirement-quality.md`。结构保护统一引用 `../../rules/core/xmind-structure.md`，本 Skill 不定义 XMind 层级；按变更证据只加载相关 Profile。

## 工作流与输出

1. 确认真实比较表达式，读取 name-status、stat、补丁及必要调用方。
2. 分析前端、后端、接口、SQL/数据库、权限、配置、缓存、定时任务、异步逻辑、兼容性和上下游影响。
3. 区分已证实业务变化、代码侧风险、待确认逻辑和有依据的不受影响范围。
4. 输出变更摘要、文件/模块、业务逻辑变化、风险、测试点、回归范围、待确认逻辑和不受影响依据。
5. 用户明确要求生成用例或 XMind 时，将当前 Diff 证据和分析结论交给 `../qa-testcase-design/SKILL.md`；未要求时停止。
6. 将单一 `diff-draft.md` 交给 `python ../../scripts/qa.py diff` 校验并固定发布三个 Markdown；CLI 只读 Git/Diff，不执行模型推理。

不得因 Diff 分析自动运行 `qa.py build`，不得把低置信度代码推断写成确定业务预期。接口或 SQL 变更只形成普通影响分析和测试点，不生成独立自动化或 SQL 工具产物。

## Profile 路由

- 页面、列表、卡片、弹窗、下钻、导出、字段配置 → `../../rules/profiles/web-ui.md`
- 资金、持仓、交易、策略、行情、指标、金额精度 → `../../rules/profiles/finance-trading.md`
- API、请求响应、状态码、字段兼容、幂等 → `../../rules/profiles/api.md`
- 角色、越权、数据隔离、脱敏、安全边界 → `../../rules/profiles/permission-security.md`
- 性能、稳定性、并发、浏览器兼容 → `../../rules/profiles/nonfunctional.md`

只读取明确命中的 Profile 并去重；Profile 只扫描遗漏风险，不覆盖真实 Diff、用户确认或核心规则，不得机械逐条生成测试点。

## 对话返回

只摘要改动影响、高优先测试点、回归范围、待确认代码逻辑和正式结果目录；不粘贴完整报告、CLI JSON、哈希、内部草稿或阶段计数。
