# Codex 文档

面向 Codex 使用和发布验证的兼容文档入口。

## 目录定位
保存 Codex 兼容说明，不替代 `rules/` 中的正式规则。

## 主要内容

- 需求分析、Diff、用例层级和质量要求直接读取正式 Skill、Profile 与 core 规则。

## 使用入口
- 测试用例正式 Build 前执行 `python scripts/qa.py lint --input <raw-input-dir> --artifact-id <artifact-id>`；技术错误可修正同一 Draft 后再次检查，业务 Blocking 必须停止确认。
- 发布前执行 `python scripts/qa_repo.py release`。

## 维护约束
- 正式规则变更时只更新必要引用，不复制完整规则正文；发布命令变更时同步更新 CI、脚本 README 和测试。

完整版本历史见 [CHANGELOG.md](../../CHANGELOG.md)。
