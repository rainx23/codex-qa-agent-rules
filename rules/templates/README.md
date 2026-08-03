# QA 源模型模板

本目录提供 CodeBuddy 与 Codex 生成正式源模型前必须读取的当前 Schema 精简契约。模板只描述语义字段职责；版本、Hash、Evidence 行号、计数、稳定编号和表现层产物由正式构建器生成。

- `qa-source-models.md`：Requirement、Risk、Testcase 三类源模型的当前字段清单和最小示例。
- `qa-generation-runtime-contract.md`：CodeBuddy/Codex 正式生成时唯一需要追加加载的低冗余运行清单。
- `qa-confirmation-runtime-contract.md`：普通需求任务在集中确认前唯一加载的最小运行契约。
- 模板不得复制生成后的 JSON Schema，也不得包含已废弃字段示例。
- 模板更新后必须执行 Skill 契约扫描、Schema 检查和完整单元测试。
