# 需求质量规则

本文是需求预审与正式需求分析的共享质量规则。它不定义 XMind 展示结构；涉及最终用例树时只引用 `xmind-structure.md`。

## 事实与范围

- 只把需求原文、当前用户确认和可验证的需求依据（Evidence）记录为事实；推断必须明确标记，不能冒充已确认结论。
- 至少识别目标、业务对象、角色、稳定入口、主流程、规则、数据/指标口径、权限、异常、边界、回归范围和明确排除项。
- 分开记录需求内部冲突、跨来源冲突、歧义、范围缺失与非阻塞建议；冲突未经用户裁决前不得选择、合并或重写为已确认事实，不以措辞润色替代业务判断。
- 模拟/正式交易范围、页面/接口入口、角色权限、成功/失败标准及指标口径必须以当前证据为准。
- `1. xxx` 编号列表和 `- xxx` 项目符号中可直接枚举的入口、字段、场景和执行范围必须先逐项记录到原始需求明确清单（`source_inventory.items`），并用 `source_refs` 指向完整列表摘录，再生成同类型需求事实项；不支持 `1、xxx`、隐式换行或逗号枚举。
- Agent 负责判断指定片段属于哪种 Fact 类型；Core 只解析已声明 excerpt，不扫描整份文档中的其他列表，也不根据标题或关键词猜类型。
- 原始需求明确清单（Source Inventory）只用于防止已经明列的项目被漏掉，不保存预期、优先级、测试分类、风险、步骤或 SQL，也不是第二套需求模型。

## 禅道章节 Evidence Authority

- 仅对具有明确章节结构的禅道需求，先按章节标题语义标记角色，不按“一、”“三、”等章节编号判断。`需求背景`、`需求背景/场景`、`业务背景`、`使用场景`、`背景说明`等背景类章节属于 Context Evidence；`产品实现方案`、`产品实现方案、规则`、`产品方案`、`产品规则`、`业务规则`、`交互规则`、`明确产品实现要求`等正式方案/规则章节属于 Authoritative Requirement Evidence。
- Context Evidence用于理解目的、术语和场景，并可进入需求分析报告的业务背景；它不得独立产生 required entry、field、behavior、scenario、execution_scope Fact，不得产生 Scenario Contract，也不得扩充 Source Inventory。
- Requirement Facts、Candidate Facts、Scenario Contract 和 Source Inventory 只从 Authoritative Requirement Evidence 中的明确实现要求提取。方案章节明确 B 而背景描述 A 时以 B 为准，不把 A 与 B 自动判为冲突；方案未描述背景中的 A 时，不得仅凭背景生成 A 的 required Fact。
- Authoritative Requirement Evidence 内部的同槽位互斥规则仍按现有 Candidate Detection 判断 `conflict`，material impact 时必须 Blocking。正式方案/规则缺失、为空或无法形成会影响测试结果的关键实现要求时，不得以 Context Evidence 自动补齐，必须按现有规则 Blocking。
- 非禅道需求以及没有明确禅道章节结构的用户文本、普通 Markdown、PDF、附件和代码 Diff 保持现有分析方式，不把任何固定章节序号泛化为 Evidence Role。

回归语义：背景“希望支持批量操作”而方案“新增单笔操作按钮”时只形成单笔操作要求；背景“可能支持导出”而方案未提导出时不生成导出测试；背景“A场景”而方案明确 B 时使用 B 且不产生背景对方案的 Blocking；方案内部同时明确“支持A”和“不支持A”时仍按冲突 Blocking；只有背景而方案缺少关键实现规则时不从背景推导，必要时 Blocking。

## Final Fact 前的候选比较

- 在生成 Final Requirement Fact 前，必须在同一次 Evidence 阅读中按来源保留 Candidate Fact，并以 `semantic_slot` 对回答同一业务问题的候选分组；不得先综合多个来源再检查冲突。
- Candidate 必须保持 `source_ref → value` 映射，并区分 `explicit`、`example`、`confirmation`。同槽位关系只使用 `consistent`、`compatible`、`conflict`、`unknown`。
- `conflict` 表示候选无法同时成立；`unknown` 表示 Evidence 不足以形成唯一业务结论。两者在 `material_impact=true` 时必须 Blocking，且用户裁决前不得形成对应 required Final Fact。
- `consistent` 或 `compatible` 且不存在其他 Blocking 时直接形成 Final Fact 并继续生成，不要求额外确认。用户确认通过 `confirmation` Candidate 完成原冲突槽位的裁决。
- JSON或其他示例中的 `selectFlag=30` 只能形成 `sample.selectFlag` 示例候选；缺少明确过滤规则时，`filter_rule.trigger_concept.selectFlag` 保持 `unknown`，不得推导“只过滤30”或“不参与过滤”。
- Candidate Detection 是必经步骤而不是冲突存在时才执行的可选分支；`fact_candidate_groups=[]` 表示已检查且无候选组，字段缺失表示分析不完整。多个来源回答同一槽位、同一规则存在多个实质解释或示例不能唯一决定业务规则时不得使用空数组绕过。

## 必须先确认的问题（Blocking）判定

缺失信息会改变测试范围、页面或入口、操作步骤、可观察预期、成功/失败标准、权限角色、指标口径或模拟/正式交易范围时，属于必须先确认的问题。当前有效 Evidence 之间真实不兼容、无法同时成立，且选择不同解释会改变测试结果时同样必须 Blocking；格式、编号、标点、同义表达或不影响测试结果的差异不自动阻断。

明确要求验证数值边界时，当前 Evidence 必须足以确定有效范围、上下界是否包含以及超界后的处理结果；明确要求验证指标、统计值、汇总值、比率或金额计算时，当前 Evidence 必须提供公式、统计范围、示例值或其他可判断结果的口径。缺失这些成败标准时必须 blocking；仅出现“边界”“最大”“最小”“指标”“统计”或“口径”等词不自动阻断，已有明确规则时正常继续。

内部 ID、Evidence 保存格式、XMind 节点名、`group_name`、`entry_name`、时间格式、Outline 字段、普通文案润色、标点和同义表达不得成为用户 blocking。能安全沿用现状或已有正式规则的事项列为非阻塞风险或建议。

单个示例只证明该示例中的值；不得仅凭示例将 `selectFlag=30` 等值提升为过滤或其他业务规则。若不同解释会改变测试预期且其他 Evidence 无法确定，必须 Blocking。

所有 blocking 必须按 `confirmation-gate.md` 集中输出；已由当前用户确认且仍适用于当前来源的问题不得重复询问。

## 分析质量

正式分析至少包含需求目标、业务范围、事实与确认、功能/数据/权限/接口/指标影响、风险、回归范围和测试策略建议。没有证据的影响标记为待确认或风险，不编造字段、接口、SQL、角色或结果。

需求预审必须包含：需求目标、已确认事实、业务范围、Blocking 待确认点、Evidence 来源、冲突与歧义、非阻塞风险和建议、Readiness 结论。

正式需求分析必须依次包含：需求目标、已确认事实、业务范围、Blocking 待确认点、Evidence 来源、业务背景、已确认结论、不在范围内的内容、功能影响、页面影响、数据影响、接口影响、权限影响、指标影响、风险分析、回归范围、测试策略建议、SQL/接口/页面验证建议。空影响章节写“当前证据未涉及”或“无明确影响”，Blocking 为空时写“无”；Evidence 来源由代码根据当前真实输入替换，Agent 草稿不得决定最终来源。

风险分析是测试设计输入，不要求用户手工维护独立 Risk JSON；用户工作流只暴露可理解的分析结果。

