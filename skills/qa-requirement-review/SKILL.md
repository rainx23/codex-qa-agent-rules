---
name: qa-requirement-review
description: 预审当前 QA 需求，识别事实、冲突、歧义、范围缺失、集中 blocking 待确认点与非阻塞风险，不生成测试用例。Requirement review, clarification and readiness assessment.
---

# QA 需求预审

这是四个正式用户工作流之一，只判断需求能否进入正式分析或测试设计。

## 中文触发示例

- 预审这个需求，列出待确认点。
- 检查这个需求是否能直接测试。
- 先分析需求中的冲突和遗漏。

## 输入

- 当前需求文件、目录、截图、粘贴文本或可访问链接。
- 可选的当前用户确认和业务补充说明。

## 共享规则

完整读取 `../../rules/core/confirmation-gate.md`、`../../rules/core/evidence-rules.md`、`../../rules/core/requirement-quality.md`。结构保护统一引用 `../../rules/core/xmind-structure.md`，本 Skill 不维护 XMind 模板。禅道需求只额外读取 `../../rules/profiles/zentao.md`。

## 工作流

1. 只读取当前需求与当前用户补充，在内存中识别事实、冲突、歧义、范围缺失和明确排除项。
2. 仅按 `requirement-quality.md` 判断 blocking；内部 ID、Evidence 格式、展示字段和普通文案不得阻塞用户。
3. 继续扫描完整需求后一次列出全部 blocking，并分开列出非阻塞风险和建议。
4. 已有当前有效确认时直接纳入结论，不重复询问。
5. 输出需求事实摘要、blocking 待确认点、非阻塞风险/建议和测试范围初步判断，并给出 `ready` 或 `blocked`。
6. 将单一 `review-draft.md` 放入隔离工作区并调用 `python ../../scripts/qa.py review --input <需求> --output <目录> --draft-file <内部草稿>` 校验发布；草稿由 Agent 生成，不要求用户填写。

确认前不创建任何文件。预审阶段不生成 Risk/Testcase 模型、`testcase.xmind.md`、XMind、半成品正式产物或持久任务状态。
