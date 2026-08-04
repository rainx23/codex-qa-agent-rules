---
name: qa-requirement-analysis
description: 分析当前 QA 需求，建立基于证据的事实、集中确认、风险方向和回归范围，并在确认完成后交接一次正式测试用例生成。Requirement analysis, Markdown, QA evidence and testcase delivery.
---

# QA 需求分析

## 规则加载

1. 普通生成只完整读取 `../../rules/templates/qa-generation-runtime-contract.md`。
2. 禅道需求额外读取 `../../rules/profiles/zentao.md`；其他任务只读取明确命中的一个 Profile。
3. 不读取完整 core、展开后的内存 Schema、根 README、测试 README、历史 `testcases/**`、其他 `smoke-inputs/**`、无关 `qa-knowledge/**` 或历史产物。校验细节由正式 Python 入口负责。

## 执行流程

1. 读取当前需求来源，在内存中提取目标、范围、角色、真实入口、主流程、字段、规则、异常、边界和明确排除项。confirmed Fact 必须有当前需求或当前用户确认的直接证据，不得用推断冒充事实。
2. 区分真正阻断项与建议确认项。只有缺少后无法确定核心范围、核心动作或可观察预期的事项才是 blocking；可沿用现状或设计系统的信息不得阻塞。
3. 若有 blocking，继续扫描当前需求并在一次聊天回复中列出全部问题。此时只聊天，不创建文件，不生成模型，不调用 Builder，也不创建任务目录、标识、Checkpoint 或续跑状态。
4. 用户回答后，不要求重发需求。将原问题、用户原文与规范化结论作为结构化对象直接交给 Python，或使用 UTF-8 `--record-file` 调用 `python ../../scripts/qa.py confirm`；禁止 PowerShell 内联 JSON。一次原子生成 `user-confirmation.md`，作为 `user_confirmation` 真实 Evidence。
5. 若无 blocking 或回答已完整，建立一次语义 Requirement、Risk、Testcase 输入。多真实入口必须先拆成平级入口分支或独立 TC；环境和条件不得拼入稳定入口名。
6. 将原始需求和 `user-confirmation.md`（如有）交给 `../../scripts/qa_pipeline.py`。Local 自动把对话文字、可访问链接、仓库外文件或目录只读暂存为内部 Source Snapshot；无需创建 `business-inputs/`。输入准备完成后正式入口一次完成规范化、Preflight、报告、Markdown、唯一 XMind、最终校验、Traceability 和 Generation Report，并清理 `.qa-work` 快照。
7. 任一校验失败立即停止，不修改源模型、不自动重试、不创建临时 Python 或第二份诊断。用户再次发起生成时从当前真实来源开始一次新请求。

## 输出边界

- 确认前回复只包含分析范围、简要理解、全部阻断问题、建议确认项和暂停说明，不虚构文件路径。
- 默认 Local 仅交付五个文件：需求分析报告、XMind Markdown、唯一 XMind、Evidence Traceability、Generation Report。
- 只有显式归档意图才使用 Formal；Formal 在同一核心结果上追加归档产物。
- 最终回复不复制完整模型和校验日志。

涉及接口或查询条件时，只基于当前证据判断是否可能需要接口自动化；缺少契约或 Diff 时不得虚构参数。显式 `pre_review` 只返回问题和 ready 结论，不生成用例。
