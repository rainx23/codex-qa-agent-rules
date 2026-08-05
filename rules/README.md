# Rules

这里是当前 QA 框架的规则入口。日常生成以业务正确性、可执行性、可观察性、Evidence 真实性和固定 Markdown/XMind 结构为质量边界；展示标题、内部 ID、标点和轻微措辞不得阻断业务流程。

## 目录定位

当前用户工作流统一引用 `core/` 中的正式规则。规则首页只描述当前核心权威文件，不保存生成式模型或临时导出内容。

## 当前核心规则

| 文件 | 职责 |
| --- | --- |
| [confirmation-gate.md](core/confirmation-gate.md) | 判断真正 blocking 问题及确认后的继续条件 |
| [evidence-rules.md](core/evidence-rules.md) | 约束真实来源、用户确认和 Evidence 使用 |
| [requirement-quality.md](core/requirement-quality.md) | 判断需求事实、范围、遗漏和可测试性 |
| [testcase-quality-rules.md](core/testcase-quality-rules.md) | 约束测试用例的可执行步骤、预期和去重质量 |
| [xmind-structure.md](core/xmind-structure.md) | 定义唯一 Markdown/XMind 展示结构 |
| [traceability-rules.md](core/traceability-rules.md) | 约束需求、确认、风险和测试用例追踪 |
| [diff-impact-rules.md](core/diff-impact-rules.md) | 约束代码变化、影响、风险和回归范围分析 |
| [artifact-governance-rules.md](core/artifact-governance-rules.md) | 约束 Local 五文件、Formal 和临时产物治理 |
| [analysis-report-contract.md](core/analysis-report-contract.md) | 规定需求与 Diff 分析报告的必要章节 |
| [repository-documentation-rules.md](core/repository-documentation-rules.md) | 管理仓库文档、版本和发布检查 |

## 使用入口

- `AGENTS.md` 负责选择正式工作流。
- `skills/*/SKILL.md` 负责具体流程并引用所需核心规则。
- XMind 层级只以 `core/xmind-structure.md` 为准。

## 维护约束

- 不在 README、AGENTS 或 CodeBuddy 包装中复制完整规则正文。
- 修改规则职责或调用关系时同步受影响文档、测试和发布门禁。
- 本目录不保存运行产物、临时文件或自动生成契约。
- 版本与完整变更历史统一见 [CHANGELOG.md](../CHANGELOG.md)。
