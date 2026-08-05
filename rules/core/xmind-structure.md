# XMind 正式输出结构契约

本文冻结重构前已经投入使用的 `testcase.xmind.md` 与 `testcase.xmind` 结构。它只整理既有规则、可执行契约、渲染器、校验器和真实产物，不引入新层级、新维度或新展示字段。后续重构可以替换内部模型和编排，但不得改变本契约描述的最终交付树。

## 权威来源与优先级

结构证据按以下顺序共同约束，发生歧义时以可执行契约和正式校验结果为准：

1. `scripts/qa_contracts.py` 的 `DIMENSIONS`、`TC_PATTERN` 和步骤—预期映射契约。
2. `scripts/qa_artifact_builder.py` 的 `_render_testcase_markdown_source`、`render_testcase_outline` 与 `render_xmind_markdown`。
3. `scripts/qa_validation.py` 的 Markdown 树、入口结构、编号和标签节点校验。
4. `scripts/md_to_xmind.py` 的 Outline 到 Workbook 递归转换，以及 Markdown/Workbook 完整树比较。
5. `rules/core/testcase-quality-rules.md`、`rules/core/structured-model-contract.md` 与 `skills/qa-testcase-design/SKILL.md`。
6. 正式归档 `tests/fixtures/formal_archive/**`、结构 Fixture/Golden、当前成功的 `qa-output/local/**` 产物。

Requirement、Risk、Testcase Model 是语义来源；唯一 Ordered Outline 是 Markdown 与 Workbook 的共同表现层来源。不得手写第二棵展示树，Workbook 必须与 Markdown 在标题、父子关系、顺序和节点数量上完全一致。

## Markdown 语法与中心主题

- `testcase.xmind.md` 不是 Markdown 标题文档：禁止 `#` 标题、表格、代码块、JSON 和说明正文，只允许 `- ` 列表节点。
- 每深入一级固定增加 4 个空格；层级一次只能增加一级。
- 只允许一个零缩进根节点。根节点标题来自 Testcase Model 的 `root_title`，必须具有当前需求的业务语义；禁止使用“测试用例”“用例”“Test Cases”等通用占位标题。
- Markdown 列表的深度、同级顺序与父子关系逐节点映射为 XMind topic；不会在转换时新增、删除、改名或重新排序。

## 固定测试维度与顺序

唯一允许的正式主维度及固定渲染顺序是：

1. 功能测试
2. 数据测试
3. 异常测试
4. 权限测试
5. 导出测试
6. 兼容性测试
7. 回归测试
8. SQL验证

只有当前模型中实际包含 TC 的主维度进入 XMind，空维度不渲染。`Testcase Model.cases[].dimension` 决定 TC 唯一所属的 XMind 一级维度；`secondary_dimensions` 只用于风险追踪和覆盖统计，不创建节点，也不得让同一 TC 重复出现。

需求分析中的八维扫描、条件矩阵维度、入口/角色/状态/日期/数据形态、风险等级、执行优先级、Evidence、Requirement/Risk ID、回归范围和价值评估均不是新的 XMind 主维度。权限如果是 TC 的主风险可使用既有“权限测试”节点；场景、指标和测试范围没有独立固定列或固定一级节点，只能在既有业务节点、步骤或可观察预期中按真实语义表达。

## TC 编号、顺序与通用约束

- TC 编号严格匹配 `TC\d{3}`，从 `TC001` 开始，在全部维度中全局连续且不重复。
- TC ID 按最终 Ordered Outline 的深度优先顺序分配；Renderer 不得二次排序。按主维度展示后，树的遍历顺序不要求数字单调递增。
- TC topic 只显示编号，例如 `TC001`；不得把优先级、标题、Requirement/Risk ID 或其他元数据拼入 TC topic。
- 同一维度只能采用“公共入口分组后包含 TC”或“维度下直接包含 TC”中的一种，不得混用。
- 同一个 TC 只能有一个核心测试点/模块分支；入口、步骤和预期节点保持模型/Outline 中的原有顺序。

## 单入口结构

有公共入口或业务对象分组时，真实路径为：

`中心主题 → 测试维度 → 公共入口或业务对象 → TC### → 测试点 → 步骤业务文本 → 预期业务文本`

无公共入口时，真实路径为：

`中心主题 → 测试维度 → TC### → 一级业务模块 → 二级功能点 → 步骤业务文本 → 预期业务文本`

单入口不得人为增加“具体入口”层。`common_entry` 与 `module_level_1/module_level_2` 是两种互斥展示路径，不能在同一 TC 中形成双布局。

## 2 至 5 个入口结构

同一规则覆盖 2 至 5 个稳定真实入口且业务执行不需要拆成独立 TC 时，使用同一 TC 的平级入口分支。

有公共入口分组时：

`中心主题 → 测试维度 → 公共入口或业务对象 → TC### → 测试点 → 具体入口 → 步骤业务文本 → 预期业务文本`

无公共入口时：

`中心主题 → 测试维度 → TC### → 一级业务模块 → 二级功能点 → 具体入口 → 步骤业务文本 → 预期业务文本`

每个入口必须使用真实业务名称并独立包含步骤和预期；禁止把多个入口拼在一个步骤中，禁止将入口分支与 TC 公共直连步骤混用。入口顺序与 `entry_branches` 顺序一致。

## 6 个以上共享入口结构

同一组步骤、预期和条件适用于不少于 6 个完整入口时，根节点下使用唯一共享范围：

`中心主题 → 适用入口（以下全部TC均需逐项执行） → 一级分组 → 二级分组 → 完整入口叶子`

随后仍按固定维度渲染 TC：

`中心主题 → 测试维度 → 公共入口或业务对象 → TC### → 测试点 → 公共步骤业务文本 → 公共预期业务文本`

- 范围节点在所有测试维度之前，只能出现一次。
- 范围严格为标题、一级分组、二级分组、入口叶子四层；入口叶子总数至少为 6，且必须完整展开、保持顺序并为叶节点。
- 范围树不得包含 TC、步骤或预期；TC 通过 `shared_entry_scope_id` 和可选分组绑定引用范围。
- 禁止“上述”“同上”“等入口”“其余入口”、省略号或外部清单占位。
- “全局适用”是缺少更具体真实分组名时的安全分组展示值，不是新增测试维度。模拟/正式是环境值；若它们在真实范围中作为既有分组出现则原样保留，但不得复制稳定入口来虚增范围数量。

## 步骤与预期的真实映射

- XMind 不显示固定“操作步骤”或“预期结果”标题；步骤文本直接作为测试点或入口的子节点，预期文本直接作为步骤的子节点。
- 每个步骤至少对应一个预期。单步骤允许对应多个预期，多个预期按原顺序成为该步骤的平级子节点。
- 多步骤时，步骤—预期关系由正式 `build_step_expectation_groups` 映射保持；不得用简单 `zip` 截断，不得集合排序、拆分、合并或改写业务文本。
- 当前正式结构不显示固定“前置条件”或“优先级”节点。前置条件保留在模型，必要的执行条件以既有步骤/业务节点语义表达；优先级保留在 Risk/Testcase/追踪模型和报告中。
- 校验器明确禁止以 `模块：`、`测试点：`、`操作步骤：`、`预期结果：`（含半角冒号）开头的标签式节点。

## 不进入 XMind 的内部字段

以下内容保留在模型、分析报告、追踪或归档产物中，不得自动变成 XMind 层级或固定标签：

- Requirement Fact、Missing Fact、Confirmation、Risk、Evidence 的 ID、Hash、路径、摘录和反向关系。
- `secondary_dimensions`、八维扫描状态/理由、条件矩阵和 `condition_coverage` 定位字段。
- `test_priority`、风险等级、业务影响、回归范围、处置状态、来源类型。
- `branch_id`、scope/group ID、`execution_instances`、执行状态和缺陷引用。
- Testcase Value Assessment、Knowledge、API Automation、Execution Model、Schema、Manifest/Audit/Governance 字段。
- 大段 SQL、详细背景、字段说明、权限矩阵、评分与可重新生成的内部语义 JSON。

`SQLV###` 或 `REC###` 若是执行所需的真实引用，可在既有步骤或预期业务文本中出现，但不得形成新层级。

## 兼容性冻结

- 不得改变中心主题、维度、TC、入口、步骤和预期的既有父子层级、节点类型或同级顺序。
- 不得新增“前置条件”“操作步骤”“预期结果”“优先级”等固定标题节点。
- 不得更改八个维度集合、TC 格式、单入口/多入口/共享范围阈值和结构。
- 不得使内部模型字段、可选能力或治理字段进入 XMind。
- 后续实现必须继续以同一 Ordered Outline 同时生成 Markdown 与 Workbook，并通过完整递归树一致性校验。
- 历史正式产物按其对应规则版本保留；新核心替换不得反向改写历史产物。

