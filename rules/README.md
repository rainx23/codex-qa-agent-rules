# Rules

日常生成以业务正确性、可执行性、可观察性、Evidence 真实性和固定 Markdown/XMind 结构为阻断边界。可从上下文派生的展示标题、内部 ID、入口前缀、标点和轻微措辞不得阻断生成。

仓库的正式规则来源目录。

## 目录定位

按通用核心规则、业务 Profile 和源模型模板组织规则契约。

## 主要内容

| 路径 | 作用 | 是否手工维护 |
| --- | --- | --- |
| `core/` | 跨场景的正式规则 | 是 |
| `profiles/` | 业务场景专项规则 | 是 |
| `templates/` | Requirement、Risk、Testcase 当前语义源模型模板 | 是 |

## 使用入口

- 从 `AGENTS.md` 路由到 `core/`、`profiles/` 和源模型 `templates/`；`scripts/qa_repo.py schema-check` 在内存中生成并校验 Schema，不在仓库保存副本。

## 维护约束

- 改变规则职责或调用关系时更新受影响子目录 README、根 README 和测试。
- Python Validator 与 `scripts/qa_contracts.py` 是模型契约唯一正式来源；临时导出的 JSON Schema 不进入本目录或 Git。

版本与完整变更历史统一见 [CHANGELOG.md](../CHANGELOG.md)。
