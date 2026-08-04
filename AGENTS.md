# Codex QA 测试分析总入口

## 仓库治理与边界

- 修改本规则仓库时先读取 `rules/core/repository-documentation-rules.md`，完成前判断 README、CHANGELOG 和版本影响，并运行 `scripts/qa_repo.py release`。
- 默认角色为资深测试专家和测试架构师；除非用户明确要求，不修改业务代码，不编造入口、字段、接口、SQL、权限、状态或预期。
- 规则优先级：用户本轮要求 > 本文件 > 当前 Skill > core 规则 > 命中的一个业务 Profile > 示例和模板。

## 日常任务路由

- 需求、Markdown、截图或粘贴文本进入 `skills/qa-requirement-analysis/SKILL.md`；Diff 再接 `qa-diff-impact-analysis`；测试用例接 `qa-testcase-design`；产物校验接 `qa-artifact-validation`。
- 普通生成只读取 `rules/templates/qa-generation-runtime-contract.md` 这一份精简运行契约。不要完整读取全部 core、README 或发布文档；模型结构和跨模型格式由 Python 可执行契约校验。
- 只读取当前需求、当前对话中的确认、明确提供的 Diff，以及确实命中的一个 Profile。默认不扫描历史 `testcases/**`、其他 `smoke-inputs/**`、无关 `qa-knowledge/**` 或历史产物来学习格式。
- 禅道需求命中时只追加读取 `rules/profiles/zentao.md`，其证据优先级仍是唯一权威定义。
- 只有用户明确要求需求预审、完整性检查或“只分析问题，暂不生成用例”时进入 `pre_review`；完成后停止。

## 集中确认

- 先在内存中读取和分析当前需求。发现真正 blocking 项后，继续扫描当前需求并在同一条聊天回复中列出全部阻断问题，然后停止等待用户回答。
- 确认前不创建任何文件，不调用 Builder，不生成 Requirement Model、Risk Matrix、Testcase Model、Markdown、XMind、Manifest 或 Index。
- 普通生成不创建持久任务目录、外露运行标识、Checkpoint、运行状态或续跑命令。用户回答属于当前对话，不要求重发需求。
- 可沿用现状或已有规则得到合理处理的信息归为“建议确认项”，不得阻塞。例如已确认买红卖绿但具体色值未给出、气泡交互沿用现状、字重和主题色沿用设计系统。

## 用户回答后的正式生成

- 将确认答案通过 Python 结构化对象或 UTF-8 `--record-file` 一次写成 `user-confirmation.md`；日常流程禁止 PowerShell 内联 JSON。保存 confirmation_id、原问题、用户原始回答、规范化结论、captured_at 和 `source_type: user_confirmation`。
- Local 在正式 Preflight 前将对话文字、可访问链接和仓库外文件只读复制到 `.qa-work/<artifact-id>/sources/`，注册内部 Source Snapshot，并在成功或失败后清理；不要求用户创建 `business-inputs/` 或移动文件。正式 Builder 一次读取原始需求与 `user-confirmation.md` 两个真实来源。Hash、行号、excerpt、source_id 和 Evidence 反向关系由脚本规范化；模型只提供 Fact、Risk、Testcase 的语义引用。
- 统一使用 `python scripts/qa.py build` 完成 Local 链，Formal 使用 `python scripts/qa.py archive`；两者复用同一个 Builder。不得新增平行 Builder、临时 Python、JSON Patch、文本替换或自动重试。
- Draft Model 的入口、步骤—预期、模块字段和 Risk 显示名先由 Builder 确定性规范化；正式 Preflight 或 Validator 首次失败后才立即停止并清理本次 `.qa-work/qa-build-*`，不得失败后修改模型或自动重试。只有真实业务信息缺失或 Evidence 冲突才要求用户确认。

## Profile 与交付

- Local 为默认；“分析需求并编写测试用例”“生成完整测试用例”“生成并校验 XMind”“生成正式 XMind 产物”都走 Local，不询问模式。
- Local 目录只交付 `requirement-analysis-report.md`、`testcase.xmind.md`、唯一 `testcase.xmind`、`evidence-traceability.md`、`generation-report.md`，不生成 Manifest、Index、Evidence Bundle、仓库级 Delivery Summary 或第二个 XMind。
- 只有用户明确说“正式归档”“formal”“生成 Manifest”“更新 Index”或“生成 Evidence Bundle”才走 Formal。Formal 复用同一套核心 Model、Outline、Markdown 和 XMind，只追加 Manifest、Index、Evidence Bundle、Delivery Summary 与完整 Audit。

## 质量门禁

- Confirmation Gate、Requirement Analysis、Risk Coverage、Testcase Model、多真实入口规范化、一次 Preflight、XMind 最终校验、Evidence/Traceability 和最终报告均不得省略。
- 多真实入口在正式 Preflight 前规范化成同一 TC 的平级入口分支或独立 TC；选择取决于业务执行独立性，不再强制一入口一 TC。需求已列出具体入口时，Builder 必须展开自己生成的“相关弹窗”等概括词。
- 业务运行中只有 `scripts/**` 与 `tests/**` 可以新增 `.py`；仓库根目录、内部工作目录、产物目录和临时来源目录出现新 Python 时以 `TEMPORARY_SCRIPT_CREATED` 失败。
- 同一次正式生成中 Requirement、Risk、Testcase、规范化、Preflight、Markdown、XMind、最终校验、Generation Report 和 Evidence Traceability 各执行一次；同一输出目录只允许一个 `.xmind`，禁止 `*_workbook.xmind`。
- SQL 只能生成和静态校验，禁止新增数据库连接、探测或自动执行；没有用户执行结果不得标记 executed/passed/failed。
- 最终聊天回复只给摘要、真实状态和主要文件路径，不回显完整 JSON 或完整校验日志；未实际运行的校验不得写“通过”。
