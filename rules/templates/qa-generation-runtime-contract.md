# QA 日常生成精简运行契约

本文件是普通需求到测试用例的唯一必读运行契约。模型结构、字段默认值、Hash、行号、excerpt、source_id、计数和跨模型一致性由 Python 实现，模型无需展开读取全部 core 或完整 Python 契约。

## 确认前

1. 只读取当前需求；仅在明确命中时加载一个业务 Profile。禁止扫描历史 testcases、其他 smoke-inputs、无关 qa-knowledge、Manifest、Index、Audit、旧 Markdown 或 XMind。
2. 在内存中完成最小事实和阻断项扫描。存在 blocking 时一次性在聊天中提问并停止；不得创建任何文件或调用 Builder。
3. nonblocking/suggested 只进入建议确认项，不阻塞后续生成。

## 确认后

4. 用户回答通过结构化对象或 UTF-8 `--record-file` 一次原子保存为 `user-confirmation.md`；禁止日常 PowerShell 内联 JSON。Local 对话文字、可访问链接、仓库外文件或目录在正式 Preflight 前自动转成 `.qa-work/<artifact-id>/sources/` 内部快照，结束后清理，不要求 `business-inputs/`。
5. 原始需求与用户确认是两个真实来源。模型只输出 Fact、Risk、Testcase 语义引用；脚本自动绑定来源 Hash、物理行号和 excerpt。
6. 固定阶段为 `draft_model → normalize_testcase_structure → official_preflight → build`。正式 Preflight 前由 Builder 完成多真实入口规范化，并确定性规范化模块字段、步骤—预期和 Risk 显示别名；需求已列出具体入口时自动展开概括入口。同一业务场景可在一个 TC 下使用平级入口分支，不强制一入口一 TC。
7. `scripts/qa_pipeline.py` 是唯一正式入口；Requirement、Risk、Testcase、规范化、Preflight、Markdown、XMind、最终校验、Traceability 和 Generation Report 各执行一次。
8. `official_preflight` 是唯一首次 Preflight；第一次失败立即停止并清理本次内部工作目录。不得修改源模型、创建修复脚本、自动重试或生成第二份诊断。Draft 内部格式问题必须在此阶段前规范化，不冒充用户阻断。

## 输出与 Profile

9. 默认 Local 只发布 `requirement-analysis-report.md`、`testcase.xmind.md`、`testcase.xmind`、`evidence-traceability.md`、`generation-report.md`。
10. “正式 XMind”仍是 Local。只有明确“正式归档”“formal”“生成 Manifest”“更新 Index”或“生成 Evidence Bundle”才使用 Formal，并在同一核心结果上追加归档产物。
11. Local 不生成 Manifest、Index、Evidence Bundle、仓库级 Delivery Summary、Pipeline Audit、第二个 XMind 或 `*_workbook.xmind`。
12. 内部工作目录只允许 `.qa-work/<artifact-id>/sources/` 和 `.qa-work/qa-build-*`，成功和失败都自动清理。输入准备不计入 official Preflight；首次失败立即停止从 official Preflight 开始。业务运行中只有 `scripts/**` 和 `tests/**` 可新增 Python。
13. official Preflight 前将单入口 TC 规范化为两级模块与顶层步骤/预期，将多入口 TC 规范化为稳定 `entry_branches` 并清空冲突顶层字段。Local Risk 只要求关联 TC 具有明确步骤和可观察预期；独立 Oracle 与精确入口覆盖属于 Formal 增强门禁。
