# 核心规则

跨业务场景复用的正式 QA 规则。Evidence、Confirmation、需求质量、用例质量、Diff、追踪和产物结构在这里维护唯一权威正文。

## 目录定位

为四个正式工作流和产物校验提供共享规则；XMind 层级只由 `xmind-structure.md` 定义。

## 主要内容

| 文件 | 作用 |
| --- | --- |
| `confirmation-gate.md` | blocking 与用户确认边界 |
| `evidence-traceability.md` | 逐 TC 来源、摘录、哈希和追踪 |
| `requirement-quality.md` | 需求事实、范围和可测试性 |
| `testcase-quality-rules.md` | 用例步骤、预期、覆盖和去重质量 |
| `sql-validation-rules.md` | SQL验证的真实性、Blocking、可执行性、格式、逻辑与方言 |
| `xmind-structure.md` | 唯一 Markdown/XMind 结构 |
| `diff-impact-rules.md` | 代码变化与测试影响分析 |
| `artifact-governance-rules.md` | Local、Formal 和临时产物治理 |
| `repository-documentation-rules.md` | 文档、版本和发布治理 |

## 使用入口

- 由 `AGENTS.md` 路由到正式 Skill，再按任务读取所需核心规则。

## 维护约束

- 不将完整规则复制到 AGENTS、Skill、CodeBuddy 包装或检查清单。
- 修改业务规则时同步测试，并评估 CHANGELOG 与 RULE_VERSION 影响。
- 本目录不保存自动生成文件或运行产物。

版本与完整变更历史见 [CHANGELOG.md](../../CHANGELOG.md)。
