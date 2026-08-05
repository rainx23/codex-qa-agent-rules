# QA v6 日常生成最小契约

## 输入

输入目录必须包含 `requirement-source.md`，可包含 `user-confirmation.md` 与用户明确附件。确认必须先应用；真实业务范围、入口、权限、数据口径或可观察结果无法确定时阻断。

## 唯一内部交接

Agent 只在 `.qa-work/<artifact-id>/build-draft.json` 写一个内部草稿，表达内存根对象 `BuildDocument`；Build/Archive 自动定位，普通用户不传草稿路径。不得生成 Requirement、Risk、Testcase、Outline 等语义 JSON，不得使用 JSON Schema 作为运行时前置。

Markdown、TXT、JSON、YAML、CSV、SQL、LOG 等文本来源参与严格摘录校验。图片、PDF、Office、XMind、ZIP 与未知扩展名只保留为附件和哈希来源，不解析正文，也不能单独满足逐 TC Evidence。

## CLI

- Local：`python scripts/qa.py build --input <raw-input-dir> --output <empty-output-dir>`
- Validate：`python scripts/qa.py validate --input <five-file-dir>`
- Formal：仅显式归档时使用 `python scripts/qa.py archive --input <raw-input-dir> --output <archive-dir> --index <index.md>`

Formal 将来源复制到归档 `evidence/` 并将 Traceability 改写为相对路径；归档副本通过完整校验后才与 Index 一起发布，任一步失败均回滚本次归档且不修改 Index。

默认链不接受 `--engine`。一次任务只执行一次输入读取、草稿加载、规范化、Preflight、Markdown 渲染、XMind 生成、最终校验和发布。失败不得自动修复重试，成功或失败均清理 `.qa-work`。

## Local 输出

严格为 `requirement-analysis-report.md`、`testcase.xmind.md`、唯一 `testcase.xmind`、`evidence-traceability.md`、`generation-report.md`。XMind 结构只服从 `../core/xmind-structure.md`。
