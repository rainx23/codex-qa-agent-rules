---
name: qa-testcase-design
description: 用于基于证据设计 QA 测试点和最小有效 XMind Markdown 用例集，应用风险覆盖、等价类、边界、决策表、状态流转、去重和固定层级。适用于测试点、测试用例、P0 用例、XMind Markdown 或完整 QA 产物生成。Testcase design, test points, P0 cases, XMind Markdown, risk coverage and deduplication.
---

# QA 测试用例设计（QA Testcase Design）

每个 P0 风险必须分别映射 TC；P1/P2 若没有独立 TC，必须记录合法处置状态和原因。结构化步骤必须对应可观察预期。2 至 5 个入口使用稳定 `branch_id`，不少于 6 个同规则入口使用全局 `shared_entry_scope`，两种表达都不改变 TC 计数。

将本 Skill 的根目录解析为当前 `SKILL.md` 向上两级的仓库根目录。

## 规则加载

1. 完整读取 `../../rules/core/testcase-quality-rules.md`。
2. 完整读取 `../../rules/core/traceability-rules.md`。
3. 完整读取 `../../rules/core/confirmation-gate.md`。
4. 完整读取 `../../rules/core/structured-model-contract.md`。
5. 完整读取 `../../rules/core/conversation-delivery-contract.md`。
6. 复用本任务已加载的 `../../rules/templates/qa-generation-runtime-contract.md` 和 `../../rules/templates/qa-source-models.md`；未加载时各读取一次，不重复读取 README、发布文档或生成 Schema。
7. 仅读取与需求匹配的 `../../rules/profiles` 文件。
8. 设计用例前读取 Requirement Analysis Model、可选的 Diff Impact Model 和可选的历史缺陷。

## 执行流程

1. `workflow_stage=pre_review|confirmation_only` 或存在未解决 blocking 时不得启动本 Skill，不得生成 Risk Coverage Matrix、Testcase Model、草稿用例或 XMind。pre_review 完成后不自动续跑；confirmation_only 阻塞归零并切换到 `formal_generation` 后，接收已回写确认结果的 Requirement Analysis Model，并在同一次原始授权下自动恢复用例任务。
2. 先建立并校验 `../../rules/schemas/risk-coverage-matrix.schema.json` 约束的 Risk Coverage Matrix，不得从原始需求文本直接跳到用例。
   - Risk Evidence 只能从关联 Fact/Acceptance Criteria 派生；confirmed TC 的 Risk 与 Fact 链必须全部 confirmed/current。字段结构证据不得扩写为业务行为预期。
   - 每个 Risk 必须显式提供业务对象、核心动作、失败模式、业务影响和可观察 Oracle 等模板规定的语义字段。共享构建器不会从旧字段名、标题或上下文猜测这些业务语义；缺少时在预检阶段阻断。
   - `business_entries` 是正式覆盖声明，只能保存去重后的稳定页面、弹窗、接口或业务操作入口；模拟/正式环境写入 TC `environment_refs`，黑灰/非黑灰等条件写入 `conditions`、`preconditions` 或 `condition_coverage`。每项入口必须由关联 TC 的真实入口分支或真实共享范围覆盖；`disposition_reason` 的入口数量等于结构化唯一入口数，环境数量单独声明。
3. 根据证据选择等价类、边界、决策表、状态流转、用户路径、Pairwise 或风险驱动等技术。
   - Requirement Model 存在条件矩阵时，先复验 grouped cross product 生成集合，再逐项消费 required combination；每项必须生成行为型 `condition_coverage`，明确命中/不命中数据、可观察结果以及真实 `branch_id`、`step_index`、`expected_index`。配置选项存在性只作为独立结构/容量覆盖；blocking 未解决时不得进入本步骤或生成草稿定位，更不得伪造行为 Oracle。
4. 每个可独立诊断的风险原则上设计一个用例。仅当核心规则、触发条件、操作、数据来源/口径、断言、风险和保护上下文等价时合并；环境、权限、数据类型、异常路径或不同 P0 风险会改变行为或定位时必须拆分。同一规则覆盖多个真实入口时，只有上述维度完全一致才能保留一个 TC：完整入口为 2 至 5 个时，每个稳定入口渲染为独立平级分支；完整入口不少于 6 个时，在根节点下建立唯一全局适用入口范围，各 TC 只保留公共步骤和预期。入口差异导致数据源、权限、预期、异常路径、风险或失败定位不同则拆分 TC。
   - 模拟/正式是环境值而非入口值；两者行为一致时在同一 TC 的 `environment_refs` 中同时声明，并对该 TC 的每个真实入口完整生效。不得生成带环境后缀的重复入口，也不得把黑灰对比、非黑灰对比、状态或场景写成 `entry_name`。使用不含纯入口名称的 `core_deduplication_key` 做确定性合并判断；允许拆分时必须让真实语义差异进入核心去重因子，并记录拆分依据。
5. 每个保留的 TC 都必须映射需求、Diff 或历史缺陷，并具有独立失败诊断。
6. 建立并校验 `../../rules/schemas/testcase-model.schema.json` 约束的 Testcase Model，然后按入口数量选择受支持的固定 XMind 层级，并从 `TC001` 开始全局连续编号。
   - 语义生成只填写 TC 的真实风险、入口、步骤和确定预期。空数组默认值、稳定 ID、去重键、模块空值、单入口模式、共享范围固定标题和反向引用由共享规范化器派生；不要为了满足结构虚构入口分支或模块层级。
   - `dimension` 根据核心风险和主要 Oracle 选择并决定唯一 XMind 一级节点；`secondary_dimensions` 只做追踪与统计，不能复制 TC、不能与主维度相同或重复。TC ID 按最终 Ordered Outline 的深度优先遍历顺序统一分配，所有 Renderer 禁止二次排序。
   - 单入口：保留既有 `TC → 测试点 → 步骤 → 预期` 或直接模块层级，不人为增加入口层。
   - 2 至 5 个入口：分组结构使用 `TC → 测试点 → 具体入口 → 步骤 → 预期`；直连结构使用 `TC → 一级模块 → 二级功能点 → 具体入口 → 步骤 → 预期`。至少包含两个有名称的平级入口、各入口独立的步骤和预期；禁止混入公共直连步骤，也禁止“分别打开/依次进入多个入口”等拼接文本。
   - 不少于 6 个入口且公共步骤、预期和条件完全一致：首次模型直接建立 `shared_entry_scope`，在根节点下使用 `适用入口（以下全部TC均需逐项执行） → 一级范围 → 二级范围 → 具体入口`，TC 继续使用公共步骤层级。所有叶子必须是稳定真实入口并在 XMind 完整列出；模拟交易和正式交易只写入引用 TC 的 `environment_refs`，不得在范围内复制入口。禁止“上述”“同上”“等入口”、省略号或外部清单引用。
7. 使用 `../../scripts/validate_xmind_md.py` 和 `../../scripts/validate_testcase_quality.py` 校验报告、风险矩阵和用例模型。显式重复视为错误，警告必须人工复核，不得静默删除用例。
8. 语义模型完成后交给 `../qa-artifact-validation/SKILL.md`，由 `scripts/build_qa_artifacts.py` 在同一进程中确定性补齐字段、预检、渲染和转换；首次 blocked 后立即停止，不得自行写临时拼接脚本、修改源模型后自动重跑，或先落盘再根据 `validate_task` 报错反复修补。
9. 消费 Knowledge Search 结果和 Data Validation Model 后再选风险。区分 UI 行为、业务数据断言、SQL 校验、对账和展示检查；XMind 引用 `SQLV###` 或 `REC###`，不嵌入大段 SQL。
10. 阻塞解除后首次生成 Risk Coverage Matrix，并从该矩阵生成、校验 Testcase Model；确认前不存在可沿用的草稿 Risk/Testcase。若正式阶段后续确认影响已有模型，重新计算 Risk Coverage Matrix 中受影响的 Risk，并只重算受影响 Fact、条件组合和 TC，随后执行完整一致性门禁；不得仅更新 `.xmind.md`。
11. XMind Markdown 必须由正式构建器从 Testcase Model 的唯一 Outline 渲染；同一 Outline 继续生成 Workbook 并执行追踪比较。`expected_results` 按原顺序逐项保留，单步骤多断言全部成为该步骤的有序子节点，禁止 `zip` 截断、集合排序、文本拆分/合并、手写第二份 Markdown、硬字数门禁、自动截断或删除执行所需语义。
    - 拒绝“按已确认规则处理”“按系统现有逻辑处理”“按现有统计口径一致”“其他功能不受影响”等模糊预期；统计口径必须写明对象、来源和 Oracle，回归断言必须写明变更前基线、同条件比较对象和可观察字段。混合 `AND/OR` 使用括号明确优先级。
12. 原始任务包含最终用例时，模型与 Markdown 校验通过后自动交接 `qa-artifact-validation`，继续 Workbook 转换和完整树一致性校验。只有用户明确要求归档、登记或更新 Index 时，才继续 Manifest 和索引链。
13. 最终回复只简要展示处理状态、主要用例文件、TC/P0 数量和当前质量校验结果。普通测试用例任务不依赖 Manifest 摘要渲染器；只有显式归档任务才使用 Manifest 对话摘要；pending 时不得宣称正式测试用例或 XMind 已完成。

## 可选测试用例价值评估

- Risk Coverage Matrix 和 Testcase Model 均校验通过后，可按用户要求生成独立 Testcase Value Assessment Model；Assessment 只能从正式模型派生，不能直接从原始自然语言评分。
- 用户未要求测试用例价值评估时不强制生成，也不默认输出大段评分报告。评分只用于人工审核和用例优化建议，不计入 TC 数量，XMind 不展示评分节点。
- 评分不得改写 P0/P1/P2、TC 编号、XMind 层级、`risk_ids` 或 `regression_scope`。P0 和历史缺陷用例低分时只能提出改善建议，疑似重复不得自动删除或合并。

需要表达多入口执行状态时，只在结构化模型中生成可选 `execution_instances`；实例关联真实 `tc_id` 和 `branch_id`，分别维护 `branch_count`、`execution_instance_count`，不得改变 `case_count` 或现有 XMind TC 数量。未获得用户实际执行证据时所有实例必须为 `not_run`，本仓库不承担完整测试执行平台职责。

对于既有逻辑变更，聚焦变更条件、反向路径、组合和边界；不要用未变更的入口可用、按钮可点或展示冒烟场景填充用例集。
