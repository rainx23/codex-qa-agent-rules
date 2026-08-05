# QA 框架重构第三阶段：只读工作流 CLI 与 Diff 迁移

日期：2026-08-05  
分支：`refactor/qa-framework-v6`

## 实现结果

`scripts/qa.py` 新增三个正式只读命令：

| 命令 | 输入 | 成功输出 | 退出码 |
|---|---|---|---|
| `review` | `--input` 需求文件/目录；可选需求文件和确认；Agent 内部 `--draft-file` | ready：`requirement-review.md`；blocked：再加 `user-confirmation-template.md` | 0 ready；2 blocking；1 输入/系统/发布失败 |
| `analyze` | 同上，使用单一 `analysis-draft.md` | ready：仅 `requirement-analysis-report.md`；blocked：仅确认模板，不发布正式报告 | 0 ready；2 blocking；1 失败 |
| `diff` | `--repo --base [--head]` 或 `--diff-file`；单一 `diff-draft.md` | 固定三个文件：影响报告、测试点、待确认逻辑 | 0 成功；1 失败 |

目录输入优先选择 `requirement-source.md`，然后选择显式 `--requirement-file`，最后只接受唯一 Markdown/Text 文件。Requirement/Risk/Testcase 语义 JSON、Outline 和 Schema 不作为输入，存在时默认忽略。

三个命令均不生成 XMind、Testcase、语义 JSON、Manifest 或 Index；不修改输入目录或被分析代码仓库。`diff` 只运行 `git diff`/`git diff --name-only`，不 checkout、reset、restore、clean、commit、push 或创建 PR。

## 最小交接契约

新增 `scripts/qa_readonly_workflows.py`，只定义三个轻量 dataclass：`RequirementInput`、`DiffInput`、`WorkflowResult`。没有新增 Schema、Risk/Testcase 模型、跨模型 ID、Execution Model 或独立 Pipeline。

具体推理由正式 Skill/Agent 完成。每次工作流只交接一个 Markdown 草稿：`review-draft.md`、`analysis-draft.md` 或 `diff-draft.md`。CLI 把草稿与真实来源复制到隔离 `.qa-work`，校验最小章节/readiness，确定性拆分或生成确认模板，再通过白名单和同父目录 staging 原子发布；成功或失败都清理临时目录。

所有命令共用 `ReadonlyWorkflowError`，由既有 `qa.py` 统一转成 `CLI_REQUEST_FAILED` 错误形状。业务 blocking 使用退出码 2，不输出异常堆栈。

## 旧 Diff Skill 迁移

全仓有效引用已从 `qa-diff-impact-analysis` 迁移到 `qa-code-diff-analysis`，包括 API Automation 交接、AGENTS、README、skills README、CodeBuddy 文档和测试。

已经删除：

- `skills/qa-diff-impact-analysis/`
- `.codebuddy/skills/qa-diff-impact-analysis/`

迁移后旧名称只允许出现在 CHANGELOG 历史说明和本报告。`qa-code-diff-analysis` 及其 CodeBuddy 包装继续作为唯一正式 Diff 工作流。

## 保留能力与双工具路由

- `qa-artifact-validation` 继续作为 `qa-testcase-design` 的内部支撑，并保留 CodeBuddy 包装。
- `qa-api-automation`、`qa-knowledge-management` 继续作为可选能力，不进入默认 build/review/analyze/diff。
- Codex：`AGENTS.md → 正式 Skill → rules/core`。
- CodeBuddy：同名薄包装 → 根正式 Skill → 同一 rules/core。

根 Skill 与包装清单、名称、描述和路径继续由现有双适配测试校验。

## 运行行为与结构保护

本阶段只在 `qa.py` 增加新命令分支，没有改动既有 confirm/preflight/build/validate/archive/regression 参数或分支。没有修改 `qa_pipeline.py`、Builder、Normalizer、Contracts、Testcase Validator 或 `md_to_xmind.py`。

第一阶段 `xmind-structure.md` 和结构基线继续作为门禁：八维与顺序、TC###、纯列表/四空格、单/多/共享入口、步骤—多预期以及固定标签节点缺失均保持不变。三个新命令完全不进入 XMind 生成链。

## 第四阶段建议范围

1. 将三个 Markdown 草稿的章节契约沉淀为更精简的 Agent 提示与可复用渲染辅助，不引入 JSON Schema。
2. 增加跨平台原子目录发布和并发输出冲突测试。
3. 根据真实使用反馈评估 `--draft-file` 的内部 stdin 交接，保持单一 Markdown 契约。
4. 评估只读报告与后续 testcase-design 的显式交接方式，但不得让报告成为原始 Evidence。
5. 继续拆除默认核心链中的可选能力耦合，保持 build/archive/validate 和 XMind 结构不变。

## 验证记录

验证结果：

- `python -m compileall -q scripts tests`：通过。
- `python -m unittest discover -s tests -v`：688 项通过，0 失败。
- `python scripts/qa_repo.py release`：通过，并再次运行 688 项测试。
- `python scripts/qa.py review --help`、`analyze --help`、`diff --help`：均通过。
- `git diff --check`：通过；仅有工作区既有文件的 LF/CRLF 提示。
- 第一阶段结构基线、第二阶段 Skill/CodeBuddy 路由和既有 build/archive/validate 回归均通过。
- 无 `.qa-work`；`qa-output` 最近文件时间仍为 2026-08-05 11:27:55，没有本阶段新产物；没有新增 XMind 或语义 JSON。
- 被测试的临时 Git 仓库在 diff 前后 HEAD、工作区状态和文件 Hash 完全一致。
- 旧 Diff 名称除 CHANGELOG 与本报告外零有效引用。

最终仍位于 `refactor/qa-framework-v6`。工作区包含第一、二阶段及更早未提交修改；本阶段未提交、未 Push、未创建 PR。
