# Scripts

## 目录定位

当前正式命令：

- `python scripts/qa.py review|analyze|diff`
- `python scripts/qa.py confirm --output <user-confirmation.md> --record-file <utf8-confirmation.json>`
- `python scripts/qa.py build|validate|archive|regression`
- `python scripts/qa_repo.py docs-check|ci-check|formal-scan|release`
- `python scripts/md_to_xmind.py`

`qa_core` 实现 BuildDocument、单次构建、渲染与最终校验；`qa_validation.py` 只保留 Markdown/XMind 核心质量与完整树校验；`file_hash_utils.py` 提供 Evidence 和 Formal 使用的稳定哈希。不得新增平行 Builder、独立模型 CLI 或生成式 Schema。

## 维护约束

脚本必须有当前 CLI、核心模块或发布门禁的真实调用方；不保留兼容入口和未调用工具。正式确认使用 UTF-8/UTF-8-SIG 文件输入；不提供 stdin 确认入口。
