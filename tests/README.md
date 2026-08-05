# Tests

## 目录定位

保留测试只覆盖长期正式范围：

- 四个正式 Skill 与五个 CodeBuddy 包装一致性。
- review/analyze/diff 只读工作流。
- 12 个成功、4 个阻断的原始输入回归。
- Local 五文件与最小 Formal。
- Evidence 哈希。
- XMind 冻结结构、转换与完整树一致性。
- 仓库文档、CI、版本与临时目录治理。

Fixture 只保留 raw input、最小 BuildDocument、XMind 基线、必要 Evidence/Diff 输入与一个历史 Workbook 完整树样本。Golden 只保留结构树，不保存完整自然语言输出。

## 维护约束

核心行为删除前必须由等价长期测试覆盖；Fixture 必须有测试或回归入口调用。
