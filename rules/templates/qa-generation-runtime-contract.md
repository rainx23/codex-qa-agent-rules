# QA v6 日常生成最小契约

## 输入

输入目录必须包含 `requirement-source.md`，可包含 `user-confirmation.md` 与用户明确附件。确认必须先应用；真实业务范围、入口、权限、数据口径或可观察结果无法确定时阻断。

## 唯一内部交接

Agent 只在 `.qa-work` 写一个 `build-draft.json`，表达内存根对象 `BuildDocument`。不得生成 Requirement、Risk、Testcase、Outline 等语义 JSON，不得使用 JSON Schema 作为运行时前置。

## CLI

- Local：`python scripts/qa.py build --input <raw-input-dir> --output <empty-output-dir>`
- Validate：`python scripts/qa.py validate --input <five-file-dir>`
- Formal：仅显式归档时使用 `python scripts/qa.py archive --input <raw-input-dir> --output <archive-dir> --index <index.md>`

默认链不接受 `--engine`。一次任务只执行一次输入读取、草稿加载、规范化、Preflight、Markdown 渲染、XMind 生成、最终校验和发布。失败不得自动修复重试，成功或失败均清理 `.qa-work`。

## Local 输出

严格为 `requirement-analysis-report.md`、`testcase.xmind.md`、唯一 `testcase.xmind`、`evidence-traceability.md`、`generation-report.md`。XMind 结构只服从 `../core/xmind-structure.md`。
