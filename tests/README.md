# Tests

## 目录定位

保留测试只覆盖长期正式范围：

- 四个正式 Skill、一个内部校验支撑、一个只读规划入口、一个通用质量风险分析能力与七个 CodeBuddy 包装一致性。
- qa-orchestrator 的 Metadata 发现、匹配优先级和 WorkflowPlan 输出契约。
- qa-risk-analysis 的六字段 RiskModel、七类通用风险和只读分析边界。
- qa-testcase-design 对可选 RiskModel 的 Risk Focus Pass、Requirement 权威、去重、非机械生成和产物不变契约。
- review/analyze/diff 只读工作流。
- 21 个成功、5 个阻断的原始输入回归。
- Local 五文件与最小 Formal。
- 正式 Build 前只读 Draft Lint、技术错误/业务 Blocking 分类、Draft 保留及 Lint→Build 单次交付。
- Golden E2E `requirement-coverage-contract` 组合锁定显式 Evidence List → Source Inventory → Requirement Facts、Scope、9 入口、5 字段、2 行为、3 Scenario、Canonical Order、Evidence、一次 Build、五文件和一个 XMind；局部单测覆盖普通列表不误判、无 Inventory 兼容及旧数组拒绝。
- Evidence 哈希。
- XMind 冻结结构、转换与完整树一致性。
- 仓库文档、CI、版本与临时目录治理。
- Formal Index 固定三列 Schema、非法旧表头拒绝、缺失文件创建及真实 `testcases/index.md` 回归。
- CI push/PR 治理路径一致性、CodeBuddy wrapper/README 同步和 templates README active Contract 治理。
- README/AGENTS 的测试人员版流程与核心术语速查，同时保留 Runtime Contract 字段和错误码。
- 模型无关Normal Protocol、分阶段读取、Action Budget、PASS即END与CodeBuddy薄适配隔离；同时锁定嵌套Shape、Execution Scope、Evidence Freeze和Draft正常清理。

Fixture 只保留 raw input、最小 BuildDocument、XMind 基线、必要 Evidence/Diff 输入与一个历史 Workbook 完整树样本。Golden 只保留结构树，不保存完整自然语言输出。

## 维护约束

核心行为删除前必须由等价长期测试覆盖；Fixture 必须有测试或回归入口调用。
