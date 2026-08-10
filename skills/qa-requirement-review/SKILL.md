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

- 当前 MCP 需求、聊天文本、截图、附件、可访问链接或显式本地目录。
- 可选的当前用户确认和业务补充说明。

## 共享规则

完整读取 `../../rules/core/confirmation-gate.md`、`../../rules/core/evidence-traceability.md` 和 `../../rules/core/requirement-quality.md`。结构保护统一引用 `../../rules/core/xmind-structure.md`，本 Skill 不维护 XMind 模板。

## 工作流

1. 只读取当前需求与当前用户补充，在内存中识别事实、冲突、歧义、范围缺失和明确排除项。
2. 仅按 `requirement-quality.md` 判断 blocking；内部 ID、Evidence 格式、展示字段和普通文案不得阻塞用户。
3. 继续扫描完整需求后一次列出全部 blocking，并分开列出非阻塞风险和建议。
4. 已有当前有效确认时直接纳入结论，不重复询问。
5. 输出需求事实摘要、blocking 待确认点、非阻塞风险/建议和测试范围初步判断，并给出 `ready` 或 `blocked`。
6. 将单一 `review-draft.md` 放入隔离工作区并调用 `python ../../scripts/qa.py review --input <需求> --output <目录> --draft-file <内部草稿>` 校验发布；草稿由 Agent 生成，不要求用户填写。

确认前不创建任何文件。预审阶段不生成 Risk/Testcase 模型、`testcase.xmind.md`、XMind、半成品正式产物或持久任务状态。

## 输入与对话返回

原始需求可以来自 MCP、聊天文本、截图、附件或显式本地目录；Agent 在进入正式校验前负责整理内部文本 Evidence 快照。结构化用户确认先写入隔离工作区的 UTF-8/UTF-8-SIG JSON，再调用 `qa.py confirm --record-file <file>` 生成 `user-confirmation.md`，成功后删除临时 JSON；Windows/PowerShell 含非 ASCII 内容禁止走 `--record-stdin` 或默认编码，PowerShell 写 JSON 必须显式使用 `Set-Content -Encoding utf8`。文本附件可参与摘录，二进制附件只能追加，用户无需创建输入目录或内部草稿。

- 正式主需求必须落为 Markdown/Text，不宣称 CLI 可直接解析图片正文。
- 二进制附件不能成为某个 TC 的唯一 Evidence。

Blocking 时先说明尚未生成测试用例或 XMind，再一次列出全部业务问题和非阻塞风险，请用户按序号回复；不显示内部确认 ID。Ready 时摘要关键范围、入口、环境和非阻塞风险。两种结果均不粘贴完整 CLI JSON、哈希或内部字段。
