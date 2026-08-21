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

## Skill Metadata

`skills/*/skill-meta.yaml` 是统一的机器可读能力描述入口，仅用于识别 Skill 名称、能力分类、输入输出、使用场景、硬依赖和弱关联。Metadata 不替代本文件的现有路由，不改变 Skill 执行顺序，也不定义测试流程或业务规则；实际行为仍以对应 `SKILL.md` 和 `rules/core/**` 为准。

用户只要求理解 QA 任务或规划后续步骤时，使用 `skills/qa-orchestrator/SKILL.md` 基于 Metadata 生成 WorkflowPlan。该 Skill 是内部规划入口，不是第五个正式执行工作流；它不得执行计划、调用其他 Skill 或生成测试资产。

用户明确要求从 RequirementModel 分析通用软件质量风险时，使用 `skills/qa-risk-analysis/SKILL.md` 输出 RiskModel。该 Skill 只分析风险，不生成测试用例、不执行测试，也不修改 Artifact。

`qa-testcase-design` 可以可选消费已提供的 RiskModel，但它只执行内存 Risk Focus Pass 并增强已有需求范围内的 Scenario Planning、Data Planning 和 Test Focus；Requirement 始终高于 RiskModel，且 RiskModel 不进入正式产物或校验协议。

## 共享规则与核心禁止事项

正式 Skill 引用 `rules/core/**` 的唯一正文，不复制规则。XMind/Markdown 结构唯一来源是 `rules/core/xmind-structure.md`；固定八维、TC###、节点层级、单/多/共享入口和步骤—多预期映射均不得改变，也不得新增“前置条件”“操作步骤”“预期结果”“优先级”等固定标题节点。

生成 TC 前必须按 `testcase-quality-rules.md` 完成内部 Dimension Scope Planning；Profile 只扫描当前 Evidence 支持的候选风险，不得覆盖用户明确排除或把清单机械转换成测试维度。

关系、边界、算法分支或逐档状态有明确 Evidence 时，还必须完成 Concrete Scenario Planning；优先复用用户示例，只对显式 Scenario Contract 执行机器 Coverage，禁止用数字正则猜测普通 TC。

新 Draft 在 Requirement Analysis 后先建立显式 Requirement Fact Inventory，再让 Execution/Dimension/Entry/Scenario Planning 和 TC 引用 Facts；Core 只验证 Contract，不从自然语言或 TC 反推需求事实，Fact ID 不得进入 XMind。

Confirmation 按 `confirmation-gate.md`：只有影响业务测试范围、入口、动作、预期、成败标准、权限、指标或模拟/正式范围的问题才 blocking；确认前不创建任何文件、不调用 Builder、不生成正式或半成品产物。Evidence 与追踪统一使用 `evidence-traceability.md`，其他质量、Diff 与产物治理使用对应 core 规则。

## Local、Formal 与执行入口

默认 Local。正式 Build 前使用 `python scripts/qa.py lint --input <dir> --artifact-id <artifact-id>` 只读检查唯一 Draft；技术错误由 Agent 原地修正同一个 `build-draft.json` 后可再次 Lint，业务 Blocking 必须停止并确认。Lint 通过后，正式生成只使用一次 `python scripts/qa.py build --input <dir> --output <dir>`，成功目录严格为五文件；校验使用 `qa.py validate --input <dir>`；只有显式归档意图才使用 `qa.py archive`。不得使用 `--engine`、旧多模型 JSON、平行 Builder、临时 Python、JSON Patch、正式 Build 自动修复重试或第二个 XMind；首次正式校验失败立即停止并清理本次 `.qa-work`。

Lint/Build/Archive 按 artifact 自动读取 `.qa-work/<artifact-id>/build-draft.json`，普通用户不得传递内部草稿路径。Lint 不生成 Markdown/XMind/五文件、不发布或修改 Evidence，也不删除 Draft；Build/Archive 继续按正式事务清理。`.md/.txt/.json/.yaml/.yml/.csv/.sql/.log` 等文本来源参与严格摘录校验；图片、PDF、Office、XMind、ZIP 与未知扩展名仅作为二进制附件和哈希来源，不能单独满足逐 TC Evidence。

Formal 将全部来源复制到归档内 `evidence/`，Traceability 只引用归档相对路径；临时归档完整验证后才与 Index 一起发布，任一步失败均不得留下新归档或 Index 变更。

只读命令：`qa.py review` 对应需求预审，`qa.py analyze` 对应正式需求分析，`qa.py diff` 对应代码影响分析，`qa.py lint` 对应 BuildDocument 正式构建前检查。Lint 的退出码 0 表示通过、1 表示 Agent 可修复的技术错误、2 表示必须确认的业务 Blocking；它不证明业务范围完整或符合用户全部真实意图。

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
