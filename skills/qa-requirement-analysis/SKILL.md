---
name: qa-requirement-analysis
description: 基于需求事实和用户确认分析业务范围、功能、数据、权限、接口、指标、风险与回归范围，默认只输出分析。Requirement analysis, test scope and risk assessment.
---

# QA 正式需求分析

这是四个正式用户工作流之一。默认只分析，不生成测试用例；用户同时要求用例或 XMind 时再交接 `qa-testcase-design`。

## 中文触发示例

- 分析这个需求的测试范围和风险。
- 输出需求分析报告。
- 分析这个功能会影响哪些模块。

## 输入

- 当前 MCP 需求、聊天文本、截图、附件或显式本地目录。
- 当前有效的用户确认和业务补充说明。
- 可选、明确提供的 Diff 结论。

## 分阶段读取

需求预审与 Blocking 阶段只读取当前需求/确认、本 Skill、`../../rules/core/confirmation-gate.md`、`../../rules/core/requirement-quality.md` 和预审所需的 `../../rules/core/evidence-traceability.md`。Blocking 清零前不读取 README、CODEBUDDY、`qa-testcase-design`、`testcase-quality-rules.md`、`xmind-structure.md`、`artifact-governance-rules.md`、Runtime Contract、SQL规则、历史产物、Fixture 或 Python实现；组合请求只有进入生成阶段后才由 testcase-design 加载这些材料，XMind 权威仍是 `../../rules/core/xmind-structure.md`。

正常模式只使用当前消息/附件或用户明确提供的当前任务路径，不枚举 workspace、`qa-inputs` 或 `qa-output` 根目录寻找需求。新独立生成不读取同名历史 input/output；只有用户明确要求继续、修改、复用或对比并指定历史任务时才读取该任务。

## 工作流

1. 只完整读取当前需求和当前确认一次；若当前来源是具有明确章节结构的禅道需求，先按章节标题语义标记 Evidence Role，再仅从 Authoritative Requirement Evidence 提取正式 Candidate Fact。其他来源保持现有整份 Evidence 分析方式。
2. 在内存中按来源提取 Candidate Fact；先用有限、业务可读的 `semantic_slot` 分组，再比较同槽位候选并记录 `consistent`、`compatible`、`conflict` 或 `unknown`，必须显式输出 `fact_candidate_groups`（允许 `[]`），禁止因自认为没有冲突而跳过 Candidate Detection，也禁止先合并为 Final Requirement Fact 后再寻找冲突。
3. `conflict` 或 `unknown` 且会改变测试结果时，未裁决冲突时只记录冲突并形成 Blocking，不得产生该槽位的 required Final Requirement Fact，也不得在 Evidence 整理或 Requirement Fact 建立时规范化为单一解释；若已有明确用户确认完成裁决，将确认作为`confirmation` Candidate，直接形成该槽位当前Final Facts，旧冲突值只保留历史追踪。用户回答不完整时只询问剩余项，不Confirm、不Generation；完整时先Resolve Candidates和Final Facts，再按Runtime机器Schema将全部records一次写入UTF-8文件并通过`--record-file`只执行一次 Confirm，成功后的输入文件由CLI清理，Agent不手工删除。
4. 分析需求目标、业务范围、明确事实、已确认结论、功能/数据/权限/接口/指标影响、风险、回归范围和测试策略建议；在现有业务范围、排除项、风险和测试策略中自然说明有证据支持的测试维度、明确排除维度，以及影响业务结果的关系场景/关键状态，不新增固定报告章节，也不把 Profile 候选风险或风险推导场景写成用户确认事实。
5. 风险可以作为分析结果和测试设计输入，但不要求用户维护独立 Risk JSON；内部结构由正式实现负责。
6. “只分析”请求输出或更新既有正式 `requirement-analysis-report.md` 结构，不生成 Testcase、Markdown 或 XMind。
7. “分析需求并生成用例”先完成本分析；Blocking 为 0 时直接交给`../qa-testcase-design/SKILL.md`执行一次普通生成。Blocking大于0时集中提问并结束；后续用户完整回答、全部Blocking清零且Confirm成功后，直接携带已解析Final Facts进入testcase-design Fast Path，不重写或重读`requirement-source.md`，不重新Preflight或分析已裁决槽位，也不得再要求回复“继续生成”。只有用户明确要求暂停、先不生成、只更新分析或稍后确认时不自动交接。
8. 只读分析使用单一 `analysis-draft.md` 调用 `python ../../scripts/qa.py analyze --input <需求> --output <目录> --draft-file <内部草稿>` 校验发布；不建立语义 JSON。

## 禅道 Requirement Section Authority

仅当 MCP 当前来源是具有明确章节结构的禅道需求时，按章节标题语义而非“一、”“三、”等编号识别角色：`需求背景`、`需求背景/场景`、`业务背景`、`使用场景`、`背景说明`等是 **Context Evidence**；`产品实现方案`、`产品实现方案、规则`、`产品方案`、`产品规则`、`业务规则`、`交互规则`、`明确产品实现要求`等是 **Authoritative Requirement Evidence**。标题编号变化不改变角色。

处理顺序固定为：读取原始正文 → 识别章节 → 标记 Section Role → 只从 Authoritative Requirement Evidence 提取正式 Candidate Facts → Same-slot Compare → Final Facts / Blocking → Generation。Context Evidence只用于理解业务目的、术语和解释正式规则，可保留在报告的“业务背景”和“Evidence 来源”，但不得独立产生 required entry/field/behavior/scenario/execution_scope Fact、Scenario Contract 或 Source Inventory item。

同一禅道需求内，Authoritative Requirement Evidence 高于 Context Evidence。背景与方案不同不构成同槽位正式 Candidate 冲突，不自动 Blocking；方案明确 B 时以 B 形成 Final Fact，方案未描述背景中的 A 时不得仅凭背景生成 A。只有正式方案/规则内部出现实质互斥候选时，才继续按现有 Candidate Detection 和 material-impact Blocking 处理。正式方案/规则为空、无法形成关键实现要求时，不得用背景补齐，缺失会改变测试结果时必须 Blocking。

该规则不适用于无明确禅道章节结构的 MCP 内容、用户直接文本、普通 Markdown、PDF、附件或代码 Diff；这些来源保持现有 Requirement Analysis 行为。

## Pre-Normalization Candidate Facts

Candidate Fact 只属于 Requirement Analysis 阶段，用于在 Final Requirement Fact 形成前保留 `source → value`。每个候选组包含 `semantic_slot`、`fact_type`、`candidates`、`resolution`、`material_impact`、`blocking_question` 和 `final_fact_refs`；Candidate 至少包含 `value`、单一 `source_ref` 和 `evidence_kind`（`explicit`、`example`、`confirmation`）。`semantic_slot` 只描述当前需求中的同一业务问题，例如 `execution_scope` 或 `filter_rule.trigger_concept.selectFlag`，不得扩展为通用自然语言 Ontology。

`fact_candidate_groups` 是正式 Requirement Analysis 的必备结果：字段缺失表示 Candidate Detection 未执行，禁止继续；空数组表示已经执行且未发现需要记录的候选关系。两个以上来源回答同一槽位、同一规则存在多个可能解释、示例不足以唯一决定业务规则，或候选可能为一致/兼容/冲突/未知时必须建立候选组，不得以空数组绕过。

执行顺序固定为：Evidence → Source-level Candidate Facts → Same-slot Comparison → Conflict/Unknown/Consistent/Compatible → Blocking 或 Final Requirement Facts。只有一致、可兼容，或经 confirmation 完成裁决的候选组才能通过 `final_fact_refs` 关联既有 Final Requirement Fact。示例 Candidate 只证明样例值，不得直接成为业务规则 Candidate。

## 需求事实清单（Requirement Fact Inventory）

分析阶段先从文本需求依据（Evidence）记录原始需求明确清单（Source Inventory），再建立需求事实项和需求事实清单统计；只抽取遗漏会改变测试范围、动作、预期或成败判断的事实。

1. Agent 判定某段是明确需求清单后，只对 `1. xxx` 和 `- xxx` 逐项写入可选 `source_inventory.items`，并在同类型 `source_refs` 中引用完整清单 excerpt；类型值必须是该对象结构，不得写成字符串数组。不支持 `1、xxx`，也不扫描文档中未声明的普通说明列表。
2. 保留明确 execution scopes、完整 entry 列表、完整 field 列表、核心 behavior/expected rules、明确 scenario/boundary 要求和 exclusion；每项使用稳定 ID、类型、可读 title 与真实 source_refs。用户上下文已明确同一行中的“模拟/正式/委托”或“模拟交易、正式交易、委托交易”等是有限且互相独立的 execution scopes 时，必须在 Evidence Freeze 前将 `requirement-source.md` 规范化为独立项目符号，再为每项建立独立 Source Inventory item 和 Requirement Fact；不得把复合文本保存为一个 scope。仅看到分隔符不足以推断多个范围，是否独立仍由本分析阶段根据用户语义判断。
3. 指定的需求依据列表必须完整进入原始需求明确清单，清单每项再与同类型 required 需求事实项精确匹配；不得只比较数量，也不得自动补项。
4. 对明确入口/字段清单逐项建 Fact，不得概括为“多个入口”“多个字段”“相关规则”；来源明确给出数量时，在 Inventory 中保留对应类型 count 辅助一致性检查，数量不能替代名称。
5. Confirmation 是 Inventory 的增量更新和覆盖来源；后续确认替代旧范围时，最终 required Facts 只保留新结论，必要时将旧 Fact 标记 `superseded`。
6. Diff/代码派生 Fact 必须引用真实 Diff/Code Evidence，并在分析正文中标记为风险派生，不冒充用户原文；Profile、Skill、RiskModel 和 Core Rule 不能生成 Fact 或 Source Inventory Item。
7. 报告继续在现有业务范围、关键规则、排除项、风险和测试策略中完整呈现可读内容，不显示内部 RF ID，也不新增固定章节。

## 边界

- 确认前不创建任何文件；分析结果不得编造字段、接口、SQL、权限、入口或指标口径。
- 不读取历史 `testcases/**` 或无关历史产物学习格式。
- 用户回答后的正式生成使用 `user-confirmation.md` 作为真实需求依据，不修改旧模型、不自动重试。
- `qa.py analyze` 只负责只读输入、草稿契约、白名单和发布；分析推理由本正式 Skill 完成。

## 输入与对话返回

原始需求可以来自 MCP、聊天文本、截图、附件或显式本地目录；Agent 在进入正式校验前负责整理内部文本 Evidence 快照，用户无需创建输入目录、`requirement-source.md`、`user-confirmation.md` 或内部草稿。JSON、YAML、CSV、SQL、LOG 可作为文本 Evidence，截图、PDF、Office、XMind、ZIP 只能作为附加二进制 Evidence。

- 正式主需求必须落为 Markdown/Text，不宣称 CLI 可直接解析图片正文。
- 二进制附件不能成为某个 TC 的唯一 Evidence。

分析完成后只摘要页面、数据、接口、权限、指标影响和主要风险，并给出 `requirement-analysis-report.md`；有必须先确认的问题时集中提问并说明尚未生成 XMind。
