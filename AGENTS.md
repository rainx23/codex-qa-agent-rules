# Codex QA 正式入口

## 框架定位

本仓库提供基于真实 Evidence 的需求预审、需求分析、测试用例/XMind 和代码 Diff 测试分析。除非用户明确要求，不修改业务代码，不编造入口、字段、接口、SQL、权限、状态、指标口径或预期。

规则优先级：用户本轮要求 > 本文件 > 当前正式 Skill > `rules/core/**` > 明确命中的通用 Profile > 示例和模板。所有来源都由通用 Markdown/Text/Evidence 规则处理。

## 四个正式工作流路由

- 预审需求、冲突/遗漏、待确认点 → `skills/qa-requirement-review/SKILL.md`。
- 正式需求分析、测试范围和风险 → `skills/qa-requirement-analysis/SKILL.md`。
- 编写用例、生成 Markdown/XMind → `skills/qa-testcase-design/SKILL.md`。
- Git Diff、PR、Commit、SQL 和代码影响 → `skills/qa-code-diff-analysis/SKILL.md`。

组合请求按顺序执行：分析需求并生成用例 = requirement-analysis → testcase-design；分析 Diff 并生成 XMind = code-diff-analysis → testcase-design；只看待确认点 = requirement-review。`qa-artifact-validation` 是 testcase-design 的唯一内部支撑。

## 共享规则与核心禁止事项

正式 Skill 引用 `rules/core/**` 的唯一正文，不复制规则。XMind/Markdown 结构唯一来源是 `rules/core/xmind-structure.md`；固定八维、TC###、节点层级、单/多/共享入口和步骤—多预期映射均不得改变，也不得新增“前置条件”“操作步骤”“预期结果”“优先级”等固定标题节点。

Confirmation 按 `confirmation-gate.md`：只有影响业务测试范围、入口、动作、预期、成败标准、权限、指标或模拟/正式范围的问题才 blocking；确认前不创建任何文件、不调用 Builder、不生成正式或半成品产物。Evidence 与追踪统一使用 `evidence-traceability.md`，其他质量、Diff 与产物治理使用对应 core 规则。

## Local、Formal 与执行入口

默认 Local。正式生成只使用 `python scripts/qa.py build --input <dir> --output <dir>`，成功目录严格为五文件；校验使用 `qa.py validate --input <dir>`；只有显式归档意图才使用 `qa.py archive`。不得使用 `--engine`、旧多模型 JSON、平行 Builder、临时 Python、JSON Patch、自动修复重试或第二个 XMind；首次正式校验失败立即停止并清理本次 `.qa-work`。

Build/Archive 按 artifact 自动读取 `.qa-work/<artifact-id>/build-draft.json`，普通用户不得传递内部草稿路径。`.md/.txt/.json/.yaml/.yml/.csv/.sql/.log` 等文本来源参与严格摘录校验；图片、PDF、Office、XMind、ZIP 与未知扩展名仅作为二进制附件和哈希来源，不能单独满足逐 TC Evidence。

Formal 将全部来源复制到归档内 `evidence/`，Traceability 只引用归档相对路径；临时归档完整验证后才与 Index 一起发布，任一步失败均不得留下新归档或 Index 变更。

只读命令：`qa.py review` 对应需求预审，`qa.py analyze` 对应正式需求分析，`qa.py diff` 对应代码影响分析。它们只校验并发布 Agent 的单一 Markdown 草稿，不生成 XMind、模型、Manifest 或 Index；退出码 2 表示正常业务 blocking。

## 对话返回原则

- 先给处理状态，再给关键业务结论。
- 不直接粘贴完整 CLI JSON、哈希、阶段计数或内部 BuildDocument。
- 不向普通用户展示 `.qa-work`、内部草稿路径和内部字段。
- 成功时说明用例数量、覆盖维度、关键入口、模拟/正式范围、Warning 和产物位置。
- Blocking 时集中提出全部业务问题，并明确尚未生成 XMind。
- 失败时说明失败阶段、可定位原因、正式产物和清理结果，不展示 Python 堆栈。
- 完整分析和测试用例以正式文件为准，聊天不重复粘贴整份报告。

## 框架修改门禁

修改本仓库前读取 `rules/core/repository-documentation-rules.md`，完成前判断 README、CHANGELOG 和版本影响并运行 `python scripts/qa_repo.py release`。

单个需求的标点、空格、轻微措辞、展示节点名称、同义表达或 Warning 文案不允许触发核心框架修改。只有至少两个真实需求复现同一严重问题，或出现核心业务漏测、错误预期、不可执行步骤、XMind 损坏/正式结构错误、正式入口不可用、Codex/CodeBuddy 规则不一致时，才允许在明确范围内修改核心框架。
