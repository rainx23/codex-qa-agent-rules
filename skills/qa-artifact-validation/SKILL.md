---
name: qa-artifact-validation
description: 校验正式 Local 五文件或 Formal 扩展归档的结构、来源与生成次数。Artifact validation for QA XMind, Markdown, Evidence and formal archives.
---

# QA 产物校验

这是内部支持能力，不是第五个正式用户工作流。读取 `../../rules/core/xmind-structure.md`、`../../rules/core/artifact-governance-rules.md` 与 `../../rules/templates/qa-generation-runtime-contract.md`。

Local 运行 `python ../../scripts/qa.py validate --input <five-file-dir>`，只接受分析报告、XMind Markdown、唯一 Workbook、Evidence traceability、generation report 五文件。校验完整树、Evidence 真实来源及八个阶段各执行一次；拒绝临时文件与旧语义模型。

仅在用户显式要求 Formal 时运行 `qa.py archive`。Formal 复用一次核心构建，再追加 Manifest、Index、Summary、Evidence 与审计；来源副本位于 `evidence/`，Traceability 只使用归档相对路径。临时归档必须通过自包含校验后才与 Index 原子发布，失败不留下归档或 Index 变更；不得二次 Preflight 或生成第二个 XMind。

对话只返回校验状态、失败阶段、可定位原因、产物位置和清理结果；不得粘贴完整 CLI JSON、哈希、阶段计数、内部草稿或 Python 堆栈。
