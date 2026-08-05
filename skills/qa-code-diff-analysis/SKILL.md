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
- 可选需求、当前用户确认和业务补充说明。

## 共享规则

完整读取 `../../rules/core/diff-impact-rules.md`、`../../rules/core/evidence-rules.md`、`../../rules/core/confirmation-gate.md`、`../../rules/core/requirement-quality.md`、`../../rules/core/traceability-rules.md` 与 `../../rules/core/analysis-report-contract.md`。结构保护统一引用 `../../rules/core/xmind-structure.md`，本 Skill 不定义 XMind 层级。按变更证据只加载相关 Profile。

## 工作流与输出

1. 确认真实比较表达式，读取 name-status、stat、补丁及必要调用方。
2. 分析前端、后端、接口、SQL/数据库、权限、配置、缓存、定时任务、异步逻辑、兼容性和上下游影响。
3. 区分已证实业务变化、代码侧风险、待确认逻辑和有依据的不受影响范围。
4. 输出变更摘要、文件/模块、业务逻辑变化、风险、测试点、回归范围、待确认逻辑和不受影响依据。
5. 用户明确要求生成用例或 XMind 时，将当前 Diff 证据和分析结论交给 `../qa-testcase-design/SKILL.md`；未要求时停止。
6. 将单一 `diff-draft.md` 交给 `python ../../scripts/qa.py diff` 校验并固定发布三个 Markdown；CLI 只读 Git/Diff，不执行模型推理。

不得因 Diff 分析自动运行 `qa.py build`，不得把低置信度代码推断写成确定业务预期。接口或 SQL 变更只形成普通影响分析和测试点，不生成独立自动化或 SQL 工具产物。
