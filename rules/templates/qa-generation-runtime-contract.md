# QA 日常生成精简运行契约

本文件是普通需求到测试用例的唯一必读运行契约。Schema、字段默认值、Hash、行号、excerpt、source_id、计数和跨模型一致性由 Python 实现，模型无需展开读取全部 core 或 Schema。

## 确认前

1. 只读取当前需求；仅在明确命中时加载一个业务 Profile。禁止扫描历史 testcases、其他 smoke-inputs、无关 qa-knowledge、Manifest、Index、Audit、旧 Markdown 或 XMind。
2. 在内存中完成最小事实和阻断项扫描。存在 blocking 时一次性在聊天中提问并停止；不得创建任何文件或调用 Builder。
3. nonblocking/suggested 只进入建议确认项，不阻塞后续生成。

## 确认后

4. 用户回答一次保存为 `user-confirmation.md`，包含 confirmation_id、原问题、用户原文、规范化结论、captured_at 和 `source_type: user_confirmation`。
5. 原始需求与用户确认是两个真实来源。模型只输出 Fact、Risk、Testcase 语义引用；脚本自动绑定来源 Hash、物理行号和 excerpt。
6. 首次 Preflight 前完成多真实入口规范化：不同模块、弹窗或业务入口使用平级分支或独立 TC，同一入口的数据条件才可作为条件分支。
7. `scripts/build_qa_artifacts.py` 是唯一正式入口；Requirement、Risk、Testcase、规范化、Preflight、Markdown、XMind、最终校验、Traceability 和 Generation Report 各执行一次。
8. 第一次失败立即停止并清理本次内部工作目录；不得修改源模型、创建修复脚本、自动重试或生成第二份诊断。

## 输出与 Profile

9. 默认 Local 只发布 `requirement-analysis-report.md`、`testcase.xmind.md`、`testcase.xmind`、`evidence-traceability.md`、`generation-report.md`。
10. “正式 XMind”仍是 Local。只有明确“正式归档”“formal”“生成 Manifest”“更新 Index”或“生成 Evidence Bundle”才使用 Formal，并在同一核心结果上追加归档产物。
11. Local 不生成 Manifest、Index、Evidence Bundle、仓库级 Delivery Summary、Pipeline Audit、第二个 XMind 或 `*_workbook.xmind`。
12. 内部工作目录只允许 `.qa-work/qa-build-*`，成功和失败都自动清理。业务运行中只有 `scripts/**` 和 `tests/**` 可新增 Python。
