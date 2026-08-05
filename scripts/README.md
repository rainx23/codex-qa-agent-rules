# Scripts

## 第四阶段验证核心

`qa_core/` 是第五阶段切换前的维护者验证实现，不是第二个长期 CLI。它只加载原始需求、可选确认和唯一 `build-draft.json`，使用一个 `BuildDocument` 完成一次规范化、一次 Preflight、一次 Markdown 渲染、一次 XMind 生成、一次最终校验和一次发布。输入目录中的旧语义 JSON 一律忽略，不生成或提交 Schema。

临时分流由现有 `qa.py build` 的内部参数选择。根 README 和普通用户工作流不宣传该参数；默认 build、archive 和 validate 仍由旧主链处理。

QA 规则仓库的确定性构建、校验和发布工具。业务产物由统一 CLI 调用；脚本目录不保存自动生成业务文件。

QA Builder/Validator 以 Requirement Fact 为 Evidence 根，Risk/Testcase 通过关联继承；预检按根因聚合下游受影响对象，多入口结构与 Confirmation 状态独立判定。

日常核心链只执行一次模型构建、一次确定性规范化、一次正式预检、一次 Markdown/XMind 生成、一次最终校验和一次发布。Renderer 只消费规范化后的统一文档视图，不要求用户填写展示分组字段；Local 支持仓库外输出目录并保持五文件白名单。

## 目录定位

本目录只保存 QA CLI、唯一 Builder 内核、模型构建/规范化、公共契约及校验工具；回归输入与 Golden 数据统一位于 `tests/fixtures/`。

## 日常入口

| 入口 | 职责 |
| --- | --- |
| `qa.py confirm` | 通过 UTF-8 `--record-file`、标准输入或兼容 `--record-json` 原子保存 `user-confirmation.md` Evidence |
| `qa.py review` | 只读解析需求输入，校验 Agent 的单一 `review-draft.md`；ready 返回 0，blocking 返回 2，系统/输入失败返回 1 |
| `qa.py analyze` | 只读解析需求与确认，校验单一 `analysis-draft.md`；ready 仅发布分析报告，blocking 返回 2 且不发布正式报告 |
| `qa.py diff` | 只读获取 Git Diff 或读取 Diff 文件，校验单一 `diff-draft.md`，固定发布三个 Diff Markdown |
| `qa.py preflight` | 只执行内存预检，不发布文件 |
| `qa.py build` | 固定 Local Profile，交付五个核心文件 |
| `qa.py validate` | 进程内校验模型、追踪、Markdown 和 XMind |
| `qa.py archive` | 固定 Formal Profile，追加 Manifest、Index、Evidence Bundle、Delivery Summary 和 Audit |
| `qa.py regression` | 在隔离临时目录运行固定真实需求基准，校验单次 Preflight、单次 XMind、Local 五文件与零残留 |

`review`/`analyze` 使用 `--input <需求文件或目录> --output <目录> --draft-file <Agent内部草稿>`，可选 `--requirement-file` 和 `--confirmation`。目录优先读取 `requirement-source.md`，忽略内部语义 JSON。`diff` 使用 `--repo <仓库> --base <基准> [--head <目标>]` 或 `--diff-file <文件>`，并要求 `--output` 与内部 `--draft-file`。

三个分析命令都不调用外部模型 API；正式 Skill/Agent 负责推理，只在 `.qa-work` 交接一份 Markdown 草稿。CLI 负责 Source Snapshot、章节契约、真实 Evidence、白名单、原子目录发布和清理。它们不生成 XMind、语义 JSON、Manifest 或 Index，也不修改输入/代码仓库。Diff 固定始终生成 `diff-impact-report.md`、`diff-test-points.md`、`diff-confirmation-points.md`，无待确认项时第三个文件写“无待确认点”。

`qa_pipeline.py` 是唯一 Builder 内核，不作为第二套日常 CLI。Local 在 official Preflight 前把仓库外文件、目录、对话文字和可访问链接暂存到 `.qa-work/<artifact-id>/sources/`，全过程不改原文件并在结束后清理。`qa_artifact_builder.py` 负责模型构建和渲染，`qa_model_normalizer.py` 只做安全别名、无歧义默认值和 Evidence 格式规范化，`qa_validation.py` 提供可复用的进程内校验函数，`qa_contracts.py` 是公共常量和模型契约唯一来源。

## 发布入口

- `python scripts/qa_repo.py release`：完整发布门禁。
- `python scripts/qa_repo.py schema-check`：在内存中生成并 JSON 序列化 Schema，检查必要基础结构，并用合法 Fixture 调用对应 Python Validator；不读取或写入仓库 Schema 文件。
- `python scripts/qa_repo.py schema-export --output <directory>`：仅在用户明确执行时导出临时 Schema；导出内容不提交 Git、不进入 Local/Formal 构建，也不是第二维护来源。
- `python scripts/qa_repo.py docs-check`：检查目录文档、版本和 CHANGELOG。
- `python scripts/qa_repo.py formal-scan`：扫描实际 Formal 归档；空 `testcases/` 合法。

## 维护约束

- Local 校验不得通过 Python 子进程调用其他 Python 校验脚本；只有 unittest、Git 等系统级操作可使用 subprocess。
- Builder 保留原子写入、输出白名单、失败回滚和 `.qa-work/qa-build-*` 清理；首次失败立即停止，不自动重试。
- 测试失败场景 Mock 公共函数，不向生产 Builder 添加 `failure_injector` 或 Validator 注入参数。
- 示例、Golden 与历史回归包统一位于 `tests/fixtures/`，不得放入 `testcases/`。

版本与完整变更历史统一见 [CHANGELOG.md](../CHANGELOG.md)。
