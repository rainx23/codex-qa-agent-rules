# Scripts

## 目录定位

当前正式命令：

- `python scripts/qa.py review|analyze|diff`
- `python scripts/qa.py confirm --output <user-confirmation.md> --record-file <utf8-confirmation-records.json>`（对象或对象数组，成功后CLI清理输入）
- `python scripts/qa.py lint --input <raw-input-dir> --artifact-id <artifact-id>`（只读检查并保留唯一 Draft）
- `python scripts/qa.py build|validate|archive|regression`
- `python scripts/qa_repo.py docs-check|ci-check|formal-scan|release`
- `python scripts/md_to_xmind.py`

`qa_core` 实现 BuildDocument、Requirement Coverage/Dimension Scope/Scenario Contract Preflight、同源只读 Draft Lint、单次正式构建、渲染与最终校验；`qa_validation.py` 只保留 Markdown/XMind 核心质量与完整树校验；`file_hash_utils.py` 提供 Evidence 和 Formal 使用的稳定哈希。Core 不解析自然语言或从 TC 反推 Facts；Lint 不调用 XMind 转换、不写正式文件、不删除 Draft；不得新增平行 Builder、独立模型 CLI 或生成式 Schema。

BuildDocument 的 testcase、requirement fact 和 scenario `source_refs` 在 Build 准备阶段统一解析为本次输入已发现来源的绝对路径。相对路径依次按 input directory、仓库根和已发现来源的精确相对别名解析；不存在或多候选时在 Artifact 生成前失败，不使用宽泛后缀匹配。

Lint、Build 和 Archive 在 CLI 层只解析一次 Artifact Identity。显式 `--artifact-id` 始终严格匹配；省略时先兼容 input directory 名称，找不到时仅可恢复 `.qa-work` 中唯一 Draft 的目录名和路径。多个 Draft 并存时拒绝猜测并要求显式指定 ID。

内部 Contract 的 Authoritative/Reference/Derived 边界、Legacy 策略、Validator 职责、Issue Code Inventory 和 Architecture Invariants 统一维护在 `rules/templates/qa-generation-runtime-contract.md`，本 README 不复制 Schema。

## 维护约束

脚本必须有当前 CLI、核心模块或发布门禁的真实调用方；不保留兼容入口和未调用工具。正式确认使用 UTF-8/UTF-8-SIG 文件输入；不提供 stdin 确认入口。
