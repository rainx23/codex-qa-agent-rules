---
name: qa-testcase-design
description: 基于需求、确认和可选 Diff 设计可执行可观察的测试用例，并按冻结结构生成 Local XMind 五文件。Testcase design, XMind Markdown and validated QA delivery.
---

# QA 测试用例设计与 XMind

## 第四阶段维护者验证约束

普通任务继续使用默认正式 build，不要求用户选择引擎。仅执行框架第四阶段验证时，先从 `requirement-source.md`、可选 `user-confirmation.md` 和用户明确附件完成分析与用例设计，再在 `.qa-work` 只写一个 `build-draft.json`。草稿只表达 `BuildDocument`，不得同时生成 Requirement/Risk/Testcase/Outline 等语义 JSON；确认必须在草稿和 Preflight 之前应用。验证态新核心结束后，无论成功或失败都清理该草稿。

这是四个正式用户工作流之一，也是唯一负责正式用例树和 XMind 生成的用户入口。

## 中文触发示例

- 根据这个需求生成测试用例 XMind。
- 根据目录中的需求和确认生成正式用例。
- 分析需求并编写测试用例。

## 输入

- 当前需求原文、目录或 Source Snapshot。
- 当前有效的用户确认；可选需求分析与 Diff 分析结论。
- 仅与本任务相关的一个业务 Profile。

## 强制共享规则

完整读取并遵守：

- `../../rules/core/confirmation-gate.md`
- `../../rules/core/evidence-rules.md`
- `../../rules/core/requirement-quality.md`
- `../../rules/core/testcase-quality-rules.md`
- `../../rules/core/xmind-structure.md`
- `../../rules/core/traceability-rules.md`
- `../../rules/core/artifact-governance-rules.md`
- `../../rules/templates/qa-generation-runtime-contract.md`

`xmind-structure.md` 是唯一 XMind/Markdown 展示结构来源。本 Skill 不保存第二份层级模板、八维顺序或字段标签规则。

## 工作流

1. 若当前需求尚未完成必要分析，先执行 `qa-requirement-analysis`；存在 blocking 时停止，不生成草稿 Risk/Testcase/XMind。
2. 用户回答后从需求原文和 `user-confirmation.md` 开始一次普通生成，不要求重复发送需求，不修改旧模型或半成品。
3. 按证据建立风险覆盖和最小有效用例集；检查正常、边界、异常、权限、多入口、模拟/正式、数据一致性、页面/接口一致性、必要 SQL、正负零空、大数/单位、历史/实时和回归影响，只选择与当前需求相关的类别。
4. 每个 TC 必须有可执行步骤、可观察预期和需求/Risk/Diff 追踪；同规则用例去重，业务行为、数据源、权限、异常路径或诊断差异真实存在时才拆分。
5. 调用现有唯一 `python ../../scripts/qa.py build` 链完成规范化、一次 Preflight、唯一 Ordered Outline、Markdown、Workbook、Evidence、Generation Report 和最终校验。不得自行调用 Builder 拼装第二条生成链。
6. 内部交给 `../qa-artifact-validation/SKILL.md` 完成 Markdown/Workbook 完整树与输出白名单校验。首次失败立即停止，不修改源模型、不创建临时 Python、不自动重试。

## 结构和输出边界

所有节点、维度、TC 编号、单/多/共享入口及步骤—多预期映射只按 `xmind-structure.md`；不得截断、`zip`、集合排序或新增标签节点。`secondary_dimensions`、Evidence、内部 ID、优先级和评分只留在模型/报告，不进入 XMind。

成功 Local 只交付：

- `requirement-analysis-report.md`
- `testcase.xmind.md`
- 唯一 `testcase.xmind`
- `evidence-traceability.md`
- `generation-report.md`

只有用户明确要求正式归档、Formal、Manifest、Index 或 Evidence Bundle 时才使用 `qa.py archive`；Local 与 Formal 的当前行为不得由本 Skill 改写。
