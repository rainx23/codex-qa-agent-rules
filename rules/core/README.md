# 核心规则

跨业务场景复用的正式 QA 规则。

Evidence 追踪采用 Requirement Fact 单点保存与 Risk/Testcase 关联继承；Confirmation Gate 独立于多入口和 XMind 结构错误。

## 目录定位

定义证据、确认门禁、产物治理、结构化模型和仓库治理等通用约束。

## 主要内容

| 路径 | 作用 | 是否手工维护 |
| --- | --- | --- |
| `repository-documentation-rules.md` | README 与版本历史治理 | 是 |
| `confirmation-gate.md`、`evidence-rules.md`、`requirement-quality.md` | 确认、来源真实性与需求质量 | 是 |
| `testcase-quality-rules.md`、`xmind-structure.md`、`traceability-rules.md` | 用例质量、唯一展示结构与追踪 | 是 |
| `diff-impact-rules.md` | Git/SQL/前后端/接口/配置与上下游影响 | 是 |
| `artifact-governance-rules.md` | Local 五文件、Formal、白名单和发布治理 | 是 |
| `conversation-delivery-contract.md` | 聊天框 Confirmation、文件用途、状态模板和确定性摘要契约 | 是 |
| `structured-model-contract.md` | Requirement/Risk/Testcase 交接、测试分类维度与业务条件维度边界、主辅维度契约 | 是 |
| `*-contract.md`、`*-rules.md` | 通用规则和契约 | 是 |

## 使用入口

- 由 `AGENTS.md`、各 Skill 和发布检查清单按任务路由加载。

## 维护约束

- 改动规则行为必须更新测试、CHANGELOG 和 RULE_VERSION，并评估根 README。
- 不将完整规则复制到 AGENTS、Skill 或检查清单；它们只引用正式规则文件。XMind 层级只能由 `xmind-structure.md` 定义。
- 本目录不含自动生成文件。
- blocking Confirmation 解除后必须恢复原始任务并自动完成未结束的正式产物链；XMind 采用无固定字数门禁的语义精简规则。
- 新任务在内存中集中扫描 blocking；确认前不创建文件，回答保存为 Evidence 后由显式 `python scripts/qa.py build` 或 `python scripts/qa.py archive` 继续。
- 明确枚举需求必须先建立条件矩阵；配置存在性不计为行为覆盖，多入口同规则使用不含入口名的核心去重键合并；2 至 5 个入口逐入口写步骤和预期，不少于 6 个同规则入口使用完整全局适用入口范围。

版本与完整变更历史统一见 [CHANGELOG.md](../../CHANGELOG.md)。
