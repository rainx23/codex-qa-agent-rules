---
name: qa-testcase-design
description: 基于原始需求、用户确认和可选 Diff 设计可执行测试用例并生成正式 Local 或 Formal 交付。Testcase design, XMind and validated QA delivery.
---

# QA 测试用例设计与 XMind

这是四个正式用户工作流之一，也是唯一负责测试用例树和 XMind 生成的入口。

## 输入与规则

原始需求可以来自 MCP、聊天文本、截图、附件或显式本地目录；Agent 在进入正式 Builder 前负责整理内部文本 Evidence 快照，用户无需预先创建输入目录。正式构建输入包含整理后的 `requirement-source.md`、可选 `user-confirmation.md` 和用户明确提供的附件。必须读取：

- `../../rules/core/confirmation-gate.md`
- `../../rules/core/evidence-traceability.md`
- `../../rules/core/requirement-quality.md`
- `../../rules/core/testcase-quality-rules.md`
- `../../rules/core/xmind-structure.md`
- `../../rules/core/artifact-governance-rules.md`
- `../../rules/templates/qa-generation-runtime-contract.md`

`xmind-structure.md` 是唯一展示结构来源，不得新增固定字段节点。

先完成 Dimension Scope Planning；只有 `SQL验证 = included` 后才读取 `../../rules/core/sql-validation-rules.md`。`not_applicable` 或 `excluded` 时不读取该规则；本条只规定加载时点，不改变 SQL验证的纳入标准。SQL验证已 included 但可执行 SQL 所需事实无法由 Evidence 唯一确定时，按 Confirmation Gate 集中 Blocking。

## 正常生成模式：最小读取边界

“根据需求生成用例/XMind”“继续生成用例”等任务默认属于正常生成，不是规则开发。只允许读取：

1. 当前需求、当前确认记录和用户明确附件。
2. 本正式 Skill 及上方明确引用的必要 Core Rules；SQL规则仍只在明确命中时读取。
3. `qa-generation-runtime-contract.md`，它是 BuildDocument 正式结构的唯一运行时说明来源。
4. 当前任务自己的 `build-draft.json`、Lint 结果、Build 结果和 Validate 结果。

本阶段只在上游 Blocking 已清零后进入。新独立生成使用本轮独立 input/output/artifact-id，不枚举 `qa-inputs`、`qa-output` 或 workspace，不读取同名任务上一版 input/output；只有用户明确要求继续、修改、复用或对比并指定历史任务时才读取。正常模式禁止执行任何 `--help`，禁止因普通 Lint 问题搜索源码/Fixture或切换 Debug。

同一会话且规则版本未变化时，已读取的AGENTS、Runtime Contract、requirement-analysis Skill和Confirmation Gate不得在Generation阶段重复读取；只新增加载本Skill及其尚未读取的必要Core规则。Profile仅按当前任务命中读取，SQL规则仍仅在`SQL验证=included`时读取，否则为0次。

正常生成不得为了学习 BuildDocument、Source Inventory、Requirement Fact、Dimension Scope、入口或测试用例 JSON 格式而搜索或读取：

- `tests/**`、`tests/fixtures/**`、任何 BuildDocument/Regression Fixture。
- `scripts/**/*.py`、`scripts/qa_core/**`、Validator/Build/Rendering 实现。
- 历史 `testcases/**`、历史 output、其他任务的 `.qa-work/**` 或无关生成产物。

只有用户明确要求规则开发、仓库审查、Regression/Fixture 分析、Validator/Builder 排障或实现修改时，才进入开发/排障模式并允许读取上述目录。正常生成遇到 Contract 缺口时停止并指出缺少的正式字段说明，不得回退到 Fixture 或源码学习格式。

正常生成不得自动执行仓库级命令：`qa.py regression`、`qa_repo.py release`、`docs-check`、`ci-check`、`formal-scan`。这些命令仅用于用户明确要求的规则仓库维护或发布检查。

## 执行预算与停止

- Normal Generation的阶段、Action Budget、canonical命令、Draft生命周期和PASS→END只服从Runtime Contract（`qa-generation-runtime-contract.md`），本Skill不维护第二份计数。
- Lint错误只修同一Draft；Issue不收敛、同一问题重复或Contract不足时按Runtime协议停止，不进入Debug。

## 可选风险关注补充（Optional Risk Focus Pass）

上游或用户明确提供 RiskModel 时，在 Requirement Fact Inventory 完成后、Execution Scope Planning 前执行一次内存中的 Risk Focus Pass。未提供 RiskModel 时完全跳过，本 Skill 的规划、生成、构建、校验和输出行为保持不变；不得因缺少 RiskModel 提问、Blocking 或自动调用风险分析 Skill。

### 原始需求优先于风险分析结果（Requirement > RiskModel）

原始需求、当前有效用户确认和明确 Diff/代码事实始终高于风险分析结果（RiskModel）。风险分析结果不是需求事实项或需求依据，不能独立扩大测试范围。

- RiskModel 与 Requirement 冲突时，以 Requirement 和用户确认为准，忽略冲突风险项。
- RiskModel 指向当前 Requirement 未出现的区域、角色、入口、状态或数据关系时，不扩展测试范围。
- RiskModel 命中用户明确排除的维度时，保持 `excluded`，不得重新加入。
- RiskModel 中的具体数值、成功标准或业务口径没有 Requirement 支持时不得使用，也不得因此生成 TC。

### Risk Focus Pass

1. 只在内存中读取风险项的 `risk_level`、`risk_type`、`affected_area`、`risk_description`、`test_focus` 和 `priority`。
2. 将与当前 Requirement Facts 相容的风险转换为候选 Test Focus。
3. 候选只用于增强已有范围内的 Scenario Planning、Data Planning 和 Test Focus，不修改 Requirement Fact Inventory。
4. `data_consistency`、`state_transition`、`permission`、`boundary` 和 `exception_recovery` 只提示重新检查 Requirement 已支持的一致性、状态、权限、边界和恢复路径。
5. `performance` 只有在 Requirement 已提供性能范围、基线或验收标准时才能形成测试关注；不得自动生成性能测试全集。
6. `high` 或 `P0` 只提高规划检查优先级，不改变固定维度顺序、TC 编号或 XMind 顺序。

### 风险去重与非机械生成

- 不执行“一项风险生成一个 TC”，也不执行 Risk × Dimension × Execution Scope × Entry × Scenario 笛卡尔积。
- 多个风险可由同一可执行 TC 覆盖；已有测试点已覆盖相同风险原因、影响区域和诊断目标时不得复制。
- `test_focus` 只作为候选验证方向，必须结合 Requirement Facts、真实入口和可观察预期后才能进入 TC。
- 风险类型不能直接把对应维度标记为 `included`；Dimension Scope 仍只由现有 Requirement、确认、Diff/代码、历史缺陷或当前变化的直接边界风险支持。

风险分析结果不写入用例生成草稿数据（BuildDocument）、需求依据、生成产物（Artifact）、XMind、Local 五文件或正式归档（Formal Archive）。

## 正式工作流

1. 先处理必须先确认的问题；用户确认必须在草稿与生成前检查之前应用。
2. 从需求分析接收原始需求明确清单`source_inventory`和最终需求事实项`requirement_facts`，先完成需求依据 → 明确清单 → 事实项核对；对已由Confirmation裁决的semantic slot，Final Requirement Facts是Generation唯一业务Authority，旧conflicting Candidate/Evidence仅用于追踪，不得重新计算范围、过滤规则、入口或字段行为。若提供风险分析结果，再补充已有范围内的测试关注点。
3. 第一次就直接在 `<rule_repo>/.qa-work/<artifact-id>/build-draft.json` 写唯一内部 `BuildDocument`；禁止写 workspace 根 `.qa-work` 后 Copy/Move/Search。新 Draft 必须提供 Requirement Coverage Contract 和覆盖固定 7 个测试分类的 `dimension_scope`。Build/Archive 自动定位，普通用户不传草稿路径；不得生成平行语义 JSON。
4. 每个 TC 必须有可执行步骤、可观察预期与真实来源；仅按真实业务、数据源、权限、异常或诊断差异拆分。
   文本来源（含 Markdown、TXT、JSON、YAML、CSV、SQL、LOG）必须通过原文摘录校验；二进制附件只记录路径和哈希，不能单独满足 TC Evidence。
   Evidence 中的 `...` 或 `……` 属于被测 UI 真实文本时，按 `testcase-quality-rules.md` 直接生成 `「」` UI 字面量并保留原值，不得改写成“三个英文句点”等描述性文字。
5. 进入正式生成后冻结当前Evidence，按Runtime canonical Lint检查同一Draft；技术错误只修Draft，excerpt mismatch只对照当前Evidence与`source_refs`，不做编码调试或临时Python。
6. Lint PASS后按Runtime依次执行唯一Build与Validate；任一步失败立即停止，不自动重试或修改正式产物。
7. Validate PASS后立即交付并END，不检查`.qa-work`、不读源码、不重建output；返回不足时最多读取一次`generation-report.md`。

## 执行范围规划（Execution Scope Planning）

在入口规划之前，从当前 Evidence 和用户确认中提取正式/模拟、角色、平台、环境、新旧流程及其他明确执行范围；Profile 不能补充 Evidence 未出现的范围。

1. 用户明确列出多个验收范围时，默认分别建立独立 TC，并用 `business_path` 或 `test_point` 让每个范围无需展开步骤即可识别、独立执行和诊断；当独立Scope TC的业务动作与预期相同时，第一次Draft就必须在`test_point`显式加入范围（如`【模拟】高频命中展示`），使Lint使用的测试点/步骤/预期诊断签名可区分。单一Scope或已合法合并的TC不追加该文本，也不得在每个步骤和预期机械重复范围；不得仅在步骤中写“分别执行”或“结果一致”。
2. 数据源、页面行为、状态、权限、动作、预期或失败诊断任一不同，必须拆分。
3. 用户明确允许合并时优先服从；将该确认记录到既有 `requirement.confirmed_scope`，使用“允许合并”“可以合并”或“可合并”之一。用户未要求独立验收且行为完全一致、合并不损失诊断价值时也可合并，但 grouped `business_path` 必须完整显示全部适用范围，不能只在测试点或步骤中拼接。
4. 执行范围不是 UI 入口，不因正式/模拟拆分而创建 `entry_branches`；完成范围决策后再独立规划真实入口。
5. 多执行范围与多入口组合按风险和诊断价值选择 TC；6+ 公共入口使用一次 `shared_entry_scope`，不得复制成范围乘入口的笛卡尔树。
6. 已明确“正式和模拟都覆盖”时直接覆盖，不重复 Blocking；Evidence 无法判断是否存在或适用哪些环境且会改变 TC 范围时，才按 Confirmation Gate 集中确认。

## 测试分类范围规划（Dimension Scope Planning）

Execution Scope Planning 完成后、入口规划和 TC 生成之前，按 `testcase-quality-rules.md` 对固定 7 个测试分类逐一标记 `included`、`excluded` 或 `not_applicable`。

1. Requirement、用户确认、Diff/代码、历史缺陷或当前变化的直接边界风险才能支持 `included`；Profile 只提供候选风险，不能作为 Evidence 或直接修改规划。
2. 用户明确排除使用 `excluded`，任何 Profile 都不得重新加入；无相关 Evidence 使用 `not_applicable`，不因此向用户逐维提问。
3. 具体测试值用于验证 UI 展示边界时仍可归入功能测试；只有数据来源、格式、精度、单位、转换、聚合、一致性或数据边界本身是规则时，才纳入数据测试。
4. 异常、兼容性和回归维度必须分别有明确错误路径、兼容差异或既有能力影响依据，不因 Web UI、Finance、API Profile 命中而自动生成。
5. 只有 `included` 维度可以接收 `primary_dimension`；不得为满足规划机械复制相同动作和诊断结论的 TC，也不得生成 Dimension × Execution Scope × Entry 笛卡尔积。

## 入口结构规划

Dimension Scope Planning 完成后，从当前 requirement-source、user-confirmation、Diff、代码证据或用户明确附件中提取真实入口；Profile 不能作为业务 Evidence。

1. 没有明确入口：不得从 Profile 或经验补入口。
2. 1 个真实入口：使用单入口结构。
3. 2～5 个真实入口且规则相同：必须建立平级 `entry_branches`。
4. 6+ 个真实入口且全部 TC 共用：优先建立 `shared_entry_scope`。
5. 不同入口业务行为明显不同：拆为独立 TC。
6. 完成入口结构后才能生成步骤文本。
7. 步骤文本不得再次拼接两个以上真实入口名称。

## 场景与数据规划（Scenario/Data Planning）

入口规划完成后、生成测试点文本之前，按 `testcase-quality-rules.md` 将有 Evidence 的关系、边界、算法分支和状态序列转换为最小 Concrete Scenario Matrix。

1. 优先复用 Requirement/Confirmation 的具体示例；没有示例时，可为长短、大小、相等等已确认关系设计不改变业务口径的最小安全数据，不逐项询问用户。
2. 决定费率、阈值、精度、枚举、权限、数据库值或成败标准的数据没有 Evidence 时不得编造，按 Confirmation Gate 判断是否 Blocking。
3. 用户明确要求具体值或逐档结果时，在内部 `scenario_requirements` 中为每个必需场景记录稳定 `scenario_id`、业务 `title`、具体 `example` 和由 Testcase Evidence 支撑的 `source_refs`；对应 TC 使用 `scenario_refs` 建立 Coverage。
4. 场景 title 进入现有 `test_point`/业务路径，example 进入步骤或预期；不得新增 XMind 固定节点或额外 scenario/test-data 文件。
5. 逐档变化使用一个步骤下的多个有序预期；只组合具有独立执行或诊断价值的 Execution Scope、Dimension、Entry 和 Scenario，不生成机械笛卡尔积。

## 需求事实覆盖检查（Requirement Fact Coverage Check）

内部草稿写入、Lint 调用之前，对最终 required 需求事实项做多对多覆盖检查：

1. execution scope、field 和 behavior Fact 由 TC 的 `requirement_fact_refs` 覆盖；一个 TC 可以同时覆盖多个字段/规则，一个 Fact 也可由多个 TC 覆盖。
2. 单入口 TC 通过自身 `requirement_fact_refs` 引用唯一 entry Fact，且入口名称必须在 `business_path` 或 `test_point` 中可见；多个独立单入口 TC 可以分别承接不同 entry Fact。一个 TC 引用多个入口时，仍由对应 `entry_branches` 的 requirement_fact_refs 或 shared scope group 的内部 `entry_fact_refs` 映射承接，不靠名称全文搜索。
3. scenario Fact 由现有 `scenario_requirements.requirement_fact_refs` 承接；exclusion Fact 由状态为 excluded 的 Dimension Scope requirement_fact_refs 承接。
4. 明确枚举数量可写入 `requirement_fact_inventory` 供 Lint 比对，但必须同时保留每个具体 Fact；不得只记录 count。
5. `source_inventory` 可以不存在；一旦存在，每个类型必须使用 `{items, source_refs}`，且 `source_refs` 包含完整 `1. xxx` 或 `- xxx` 列表 excerpt，`items` 不得漏项。旧数组必须由 Agent 重建 Draft，Core 不自动迁移、补 Inventory 或补 Fact。
6. 不从 Testcase 反推 Facts，不用关键词扫描 Requirement，不为每个 Fact 复制 TC；Coverage Contract 先保证原始明确清单没有在 Fact 提取阶段丢失，再保证 Facts 不在后续规划和 TC 中丢失。

Agent 不负责手工分配最终 TC 编号或按固定维度重排 Testcase；正式 Normalize 会按 `DIMENSIONS` 固定维度顺序进行稳定排序后统一分配 TC 编号。Lint 会验证显式 Requirement Coverage、Dimension Scope 和 Scenario Contract；旧 Draft 没有 Requirement Facts 时不从 TC 或全文反推，缺少 Scenario Contract 时不猜测场景。同一维度内的业务顺序，以及入口、`shared_entry_scope`、步骤、预期和 `business_path` 的顺序保持不变。

Local 成功目录严格包含：

- `requirement-analysis-report.md`
- `testcase.xmind.md`
- 唯一 `testcase.xmind`
- `evidence-traceability.md`
- `generation-report.md`

只有用户明确要求 Formal、Manifest、Index 或 Evidence Bundle 时，才调用 `qa.py archive --input <dir> --output <dir> --index <index.md>`。Formal 必须复用同一次核心构建，不得二次 Preflight 或生成第二个 XMind。

## Profile 路由

Profile 只在 Blocking 清零且本 Generation Skill 已激活后按需加载；Preflight 阶段不得读取任何 Profile。

- 页面、列表、卡片、弹窗、下钻、导出、字段配置 → `../../rules/profiles/web-ui.md`
- 资金、持仓、交易、策略、行情、指标、金额精度 → `../../rules/profiles/finance-trading.md`
- API、请求响应、状态码、字段兼容、幂等 → `../../rules/profiles/api.md`
- 角色、越权、数据隔离、脱敏、安全边界 → `../../rules/profiles/permission-security.md`
- 性能、稳定性、并发、浏览器兼容 → `../../rules/profiles/nonfunctional.md`

Simple Requirement指单主题、有限入口/Facts、预计不超过20条TC且无Diff、复杂跨系统、复杂SQL或Runtime Debug；此类任务只加载0～1个真正必要Profile。其他任务的多Profile命中去重；Profile只补充风险扫描，不能覆盖用户确认或核心规则，也不得机械转换成TC。

## 输入与返回

MCP、聊天内容、截图、文件和可访问链接先由Agent整理为当前任务Evidence；Confirmation使用Runtime canonical `--record-file`命令，临时records文件成功后由CLI自行清理，Agent不得直接写`user-confirmation.md`或手工删除输入。输出已存在时不得覆盖后重跑，应停止或选择新任务身份。文本附件可参与摘录，二进制附件不能作为唯一Evidence。

成功时只说明用例数量、覆盖维度、真实入口、模拟/正式范围、Warning、一个 XMind 和正式产物目录。非业务 blocking 的生成结构错误只说明未通过正式校验、未产生 XMind、临时文件已清理，且不需要补充业务确认；入口结构错误可概括为“测试用例入口结构不符合正式规则”，顺序错误可概括为“测试用例与 Evidence 顺序不一致”。不得要求普通用户选择 `entry_branches`、编码修复、固定维度排序、TC 编号或“重新生成”。首次正式 Build 仍立即停止，不自动修复重试。不得返回完整 CLI JSON、哈希、内部字段或堆栈。
