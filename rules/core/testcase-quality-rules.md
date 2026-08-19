# 测试用例质量规则

每个 TC 必须覆盖有证据的业务目标，并包含可执行动作和一个或多个有序、可观察预期。

- 核心需求、边界、异常、权限和数据一致性按需求相关性覆盖。
- 2～5 个入口保持平级独立执行；6+ 入口使用冻结的共享范围结构。
- 用户明确列出的独立执行范围必须在最终用例树中独立可识别、可执行、可诊断，不得因业务规则相同或去重而隐藏在一个长步骤中；用户明确允许合并时优先服从，并在业务路径或测试点中保留全部适用范围。
- 数据源、入口、状态、权限、业务动作、可观察预期或失败诊断真实不同时必须拆分；用户未要求独立验收且上述行为完全一致时才可合并。
- 禁止“正常、正确、符合预期、按现有逻辑”等模糊断言。
- 禁止使用 `...` 或 `……` 代替测试步骤、预期、入口或其他业务语义。省略号属于被测 UI 的真实可观察文本时，必须使用完整、非嵌套的中文直角引号表示 UI 字面量，例如 `页面展示为「1333,1300万9...」`；仅该字面量内部的省略号不视为测试语义截断，字面量外的省略号仍禁止使用。
- 同规则用例去重，但不得合并会损失独立执行或诊断价值的场景。
- 独立执行范围与 UI 入口分别规划；多范围和多入口组合只保留有执行或诊断价值的 TC，6+ 公共入口继续共享范围，不生成机械笛卡尔积。
- 命中“SQL验证”维度时必须加载 `sql-validation-rules.md`；SQL 必须基于真实 Evidence 生成可执行语句，关键库表、字段、关联、过滤条件、计算口径或数据库方言不明确时先 Blocking 确认。
- XMind 不显示固定前置条件、步骤、预期、优先级节点。

## 测试设计顺序

1. 提取已确认的业务目标、规则、环境、角色、平台、入口、状态、数据口径和排除项；先确定哪些范围需要独立可见、独立执行或可安全合并。
2. 在内存中检查每项核心需求至少进入一个 TC，或明确判定不适用；排除项不得生成 TC。
3. 再按边界、异常、权限、数据一致性、兼容性和回归风险补充。
4. 用户明确独立验收，或业务行为、数据源、权限、状态、异常路径、预期或诊断结论真实不同时拆分 TC；只有用户允许或未要求独立验收且行为完全一致时才合并。
5. 独立执行范围规划完成后，再将同规则多入口按 2～5 平级入口或 6+ 共享入口结构处理。
6. 多维组合只选择有风险和业务价值的组合，不生成笛卡尔积。
7. Profile 只扫描遗漏风险，不得逐条机械生成 TC。
8. 每个 TC 必须对应需求事实或风险来源；无法覆盖的核心条款必须在生成前 blocking 或在分析报告中说明原因。

## Dimension Scope Planning

生成任何 TC 前，必须对固定八维逐一建立内部 `dimension_scope`，每项包含固定维度、状态和当前 Evidence 对应的原因；该规划不形成 XMind 节点。

- `included`：Requirement、用户确认、Diff/代码、历史缺陷或与当前变化直接相关的边界风险支持该维度，可以生成 TC。
- `excluded`：用户或有效确认明确排除，优先级高于 Core 和任何 Profile，禁止生成该维度 TC。
- `not_applicable`：当前 Evidence 不支持该维度；不是业务 Blocking，也不得生成 TC。
- Profile 只提出候选风险，不是业务 Evidence 或维度生成模板；候选风险只有与当前 Requirement、Confirmation、Diff、代码或历史缺陷直接关联后，才能调整 Dimension Scope。
- 数据测试面向数据来源、格式、精度、单位、枚举、空值、转换、聚合、一致性、持久化或数据边界本身的业务规则；仅使用具体值验证 UI 展示边界仍可属于功能测试。
- 异常测试要求明确错误路径、非法输入、请求失败、超时、非法状态、依赖失败或用户要求；有弹窗、按钮或接口本身不构成依据。
- 兼容性测试要求浏览器、设备、响应式、viewport、DPI/缩放、版本、平台差异、用户要求或对应 Diff；普通列宽收缩不自动构成兼容性测试。
- 回归测试要求既有能力受影响、多入口复用、历史缺陷、未改部分保护或用户明确要求；不要求每个需求机械生成回归 TC。
- `included` 表示该风险需要覆盖，但当前每个 TC 只有一个 `primary_dimension`，不强制一维复制一条 TC；多维风险可由有诊断价值的主维度 TC 与内部 rationale/tags 表达。
- Dimension Scope Planning 是 Agent 内部过程，不得变成八维用户问卷；只有 Confirmation Gate 定义的真实业务 Blocking 才询问用户。

## Concrete Scenario Planning

测试目标依赖大小、长短、相等、前后、左右、阈值、边界、精度、格式、状态变化、排序或优先级关系时，应优先使用能直接体现该关系的具体数据或状态，不得只重复抽象规则。

- Requirement 或 Confirmation 已提供示例时优先原样复用；真实附件、Diff 或代码中的可验证数据次之；仅用于表达已确认关系、不会引入业务口径的最小安全示例可由 Agent 设计。
- 手续费率、涨跌停阈值、交易数量限制、金额精度、最小交易单位、状态枚举、权限 ID、数据库值或其他决定成败标准的数据，没有 Evidence 时不得自行写死，必要时按 Confirmation Gate Blocking。
- 明确的对称关系或算法分支按业务结果变化建立最小 Scenario Matrix，例如左短右长、左长右短、左右等长；不得用“其他情况同理”代替，也不生成无结果差异的笛卡尔积。
- Requirement 给出逐档状态及展示结果时，必须保留关键顺序；优先使用一个步骤下的多个有序 `expected_results`，不要求为每一档复制步骤或 TC。
- 测试点名称应在现有层级直接说明场景关系；具体数据自然写入测试点、步骤或预期，禁止新增“测试数据”“输入数据”等固定节点。
- 具体数值仅用于验证 UI 展示算法时，Primary Dimension 仍可为功能测试，不因出现数字自动改为数据测试。
- 只有 Draft 显式提供 `scenario_requirements` 时 Lint 才强制 Scenario coverage；不得通过“是否包含数字”或全文关系词扫描推断旧 Draft。

## Requirement Coverage Contract

Requirement Analysis 必须先把遗漏会改变测试范围、动作、预期或成败判断的原子事实保存为内部 `requirement_facts`；不得把整个需求做成 DSL，也不得从最终 TC 反推 Facts。

- 支持 `execution_scope`、`entry`、`field`、`behavior`、`scenario`、`exclusion` 六类 Fact；每项包含稳定 `fact_id`、人类可读 title、`required|superseded` 状态和复用现有严格 Evidence 的 source_refs。
- 明确编号、项目符号、字段清单、入口清单或“包括以下”的有限枚举必须逐项保留，不能压缩成“多个入口”“多个字段”或只记录数量；可选 `requirement_fact_inventory` 仅用于校验各类型声明数量与 required Facts 数量一致。
- 用户确认会更新最终 Inventory：新确认覆盖旧要求时删除旧 required Fact 或标记 `superseded`，不得让新旧事实同时强制覆盖；Diff/代码派生 Fact 必须引用真实代码 Evidence，Profile 不能生成 Requirement Fact。
- `execution_scope`、`field`、`behavior` 必须由至少一个 TC 的 `requirement_fact_refs` 覆盖；执行范围 title 还必须在覆盖 TC 的业务路径或测试点可见。
- `entry` 必须由 `entry_branches` 的 requirement_fact_refs 或 shared scope group 的内部 `entry_fact_refs` 映射进入真实入口结构。
- `scenario` 必须由现有 `scenario_requirements.requirement_fact_refs` 承接，再由 Scenario Contract 检查最终 TC Coverage；不得建立第二套 Scenario 系统。
- `exclusion` 只要求进入状态为 excluded 的 Dimension Scope，不要求生成 TC；not_applicable 不需要伪造 Requirement Fact。
- Fact 与 TC 是多对多关系：一个 TC 可覆盖多个字段和规则，一个规则也可由多个场景 TC 覆盖；Fact 原子化不意味着一 Fact 一 TC。
- 没有 `requirement_facts` 的旧 Draft 保持兼容；只有显式 Contract 才启用 Coverage 强校验，不通过全文关键词扫描或 TC 反向补全。
