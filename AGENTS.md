# Codex QA 正式入口

## 框架定位

本仓库提供基于真实需求依据（Evidence）的需求预审、需求分析、测试用例/XMind 和代码 Diff 测试分析。模型只负责生成草稿，Core统一裁决质量；不得按模型名称改变流程、Schema或门禁。除非用户明确要求，不修改业务代码，不编造业务事实。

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

用户明确要求分析通用软件质量风险时，使用 `skills/qa-risk-analysis/SKILL.md` 输出风险分析结果（RiskModel）。该 Skill 只分析风险，不生成测试用例、不执行测试，也不修改生成产物（Artifact）。

`qa-testcase-design` 可以可选消费已提供的风险分析结果，但它只增强已有需求范围内的场景、数据和测试关注点；原始需求始终优先，风险分析结果不能新增需求事实项，也不进入正式产物或校验协议。

## 共享规则与核心禁止事项

正式 Skill 引用 `rules/core/**` 的唯一正文，不复制规则。XMind/Markdown 结构唯一来源是 `rules/core/xmind-structure.md`；固定 7 个测试分类、TC###、节点层级、单/多/共享入口和步骤—多预期映射均不得改变，也不得新增“前置条件”“操作步骤”“预期结果”“优先级”等固定标题节点。

生成 TC 前必须按 `testcase-quality-rules.md` 完成测试分类范围（Dimension Scope）规划；Profile 只扫描当前需求依据支持的候选风险，不得覆盖用户明确排除或把清单机械转换成测试分类。

关系、边界、算法分支或逐档状态有明确需求依据时，还必须完成具体场景规划；优先复用用户示例，只对显式必测场景清单（Scenario Contract）执行机器覆盖检查，禁止用数字正则猜测普通 TC。

新内部草稿在需求分析后先记录原始需求明确清单（`source_inventory`），并用 `source_refs` 精确指向对应清单片段，再建立需求事实项和需求事实清单统计（Requirement Fact Inventory）；Core 只解析已声明片段，不扫描整份文档、不自动补清单或事实项，也不从 TC 反推需求事实。

正常生成严格分阶段读取：Blocking 清零前只读当前需求/确认、`qa-requirement-analysis`、Confirmation Gate、Requirement Quality 与预审所需 Evidence 规则，不读 README、CODEBUDDY、`qa-testcase-design`、XMind/Artifact/Runtime Contract 或实现；Blocking 清零后才加载 testcase-design 明确引用的生成规则，SQL验证仅在 `included` 时加载。正常模式不得执行 `--help`、搜索 Python/Fixture、枚举 workspace 或 `qa-inputs`/`qa-output` 根目录，也不得因普通 Lint 问题切换 Debug；只有用户明确要求规则开发、仓库审查、CLI/Validator 排障或回归分析时允许 Debug 读取。

新独立生成只使用当前消息/附件和本轮独立任务上下文，不读取同名任务上一版 input/output；仅用户明确说“继续、修改、复用或对比”并指定历史任务时才作为 continuation。若新任务目标路径已存在，选择未占用的简单版本后缀并让 input、output、artifact-id 保持同一身份，不覆盖、删除或枚举历史目录。

必须先确认的问题（Blocking）按 `confirmation-gate.md`：只有信息缺失会影响业务测试范围、入口、动作、预期、成败标准、权限、指标或模拟/正式范围时才阻断；确认前不生成正式或半成品产物。需求依据与用例来源追踪统一使用 `evidence-traceability.md`。

## Local、Formal 与执行入口

默认交付 Local。进入正式生成后，唯一用例生成草稿数据（BuildDocument）之外的 `requirement-source.md`、`user-confirmation.md` 与当前用户附件副本冻结；技术 Lint 错误只修正同一个 `build-draft.json`，Evidence 与 Draft 不一致且无法由 Draft 修正时停止并确认。只有用户提供新需求、回答 Blocking 或明确纠正原需求时，才重新整理 Evidence、同步 Inventory/Facts 并重新开始。检查通过后只执行一次 `qa.py build`，成功目录严格为五文件；只有显式归档意图才使用 `qa.py archive`。不得使用 `--engine`、旧多模型 JSON、平行 Builder、临时 Python、JSON Patch、正式生成自动修复重试或第二个 XMind；首次正式校验失败立即停止并清理本次 `.qa-work`。

正常生成的固定阶段、Action Budget、命令和生命周期只以 `qa-generation-runtime-contract.md` 为准；Validate成功后立即结束，不检查`.qa-work`、不重读完整产物、不扫描仓库或执行维护门禁。

Draft 唯一规范路径是 `<rule_repo>/.qa-work/<artifact-id>/build-draft.json`，第一次直接写入，禁止写 workspace 根后 Copy/Move/Search。Lint 不生成产物、不修改 Evidence、也不删除 Draft；Build 按事务清理 Draft 是正常生命周期，成功只依据 CLI exit status、Build 返回结果和五文件结果，不检查 Draft 是否仍存在。`.md/.txt/.json/.yaml/.yml/.csv/.sql/.log` 等文本来源参与严格摘录校验；图片、PDF、Office、XMind、ZIP 与未知扩展名仅作为二进制附件和哈希来源，不能单独满足逐 TC Evidence。

正式归档（Formal Archive）将全部需求依据复制到归档内 `evidence/`，用例来源追踪只引用归档相对路径；临时归档完整验证后才与 Index 一起发布，任一步失败均不得留下新归档或 Index 变更。

只读命令：`qa.py review` 对应需求预审，`qa.py analyze` 对应正式需求分析，`qa.py diff` 对应代码影响分析，`qa.py lint` 对应生成前检查。Lint 退出码 0 表示通过、1 表示 Agent 可修复的技术错误、2 表示必须先确认的业务问题；它不证明业务范围绝对完整。

## 对话返回原则

- 先给处理状态，再给关键业务结论。
- 不直接粘贴完整 CLI JSON、哈希、阶段计数或内部 BuildDocument。
- 不向普通用户展示 `.qa-work`、内部草稿路径和内部字段。
- 成功时说明用例数量、覆盖维度、关键入口、模拟/正式范围、Warning 和产物位置。
- 存在必须先确认的问题时集中提出，并明确尚未生成 XMind。
- 失败时说明失败阶段、可定位原因、正式产物和清理结果，不展示 Python 堆栈。
- 完整分析和测试用例以正式文件为准，聊天不重复粘贴整份报告。

## 框架修改门禁

修改本仓库前读取 `rules/core/repository-documentation-rules.md`，完成前判断 README、CHANGELOG 和版本影响并运行 `python scripts/qa_repo.py release`。

单个需求的标点、空格、轻微措辞、展示节点名称、同义表达或 Warning 文案不允许触发核心框架修改。只有至少两个真实需求复现同一严重问题，或出现核心业务漏测、错误预期、不可执行步骤、XMind 损坏/正式结构错误、正式入口不可用、Codex/CodeBuddy 规则不一致时，才允许在明确范围内修改核心框架。
