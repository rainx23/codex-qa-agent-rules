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

1. 只完整读取当前需求和当前确认，在内存中建立事实、目标、范围、角色、入口、规则、边界与排除项；当前有效 Evidence 存在会改变测试结果的未裁决冲突时只记录冲突，不得在 Evidence 整理或 Requirement Fact 建立时规范化为单一解释。
2. 若仍存在业务 blocking，按 `qa-requirement-review` 与 Confirmation Gate 集中提问；用户回答后只执行一次 Confirm 生成当前任务的 `user-confirmation.md`，成功后删除临时 record-file，不删除确认结果、不重复执行。
3. 分析需求目标、业务范围、明确事实、已确认结论、功能/数据/权限/接口/指标影响、风险、回归范围和测试策略建议；在现有业务范围、排除项、风险和测试策略中自然说明有证据支持的测试维度、明确排除维度，以及影响业务结果的关系场景/关键状态，不新增固定报告章节，也不把 Profile 候选风险或风险推导场景写成用户确认事实。
4. 风险可以作为分析结果和测试设计输入，但不要求用户维护独立 Risk JSON；内部结构由正式实现负责。
5. “只分析”请求输出或更新既有正式 `requirement-analysis-report.md` 结构，不生成 Testcase、Markdown 或 XMind。
6. “分析需求并生成用例”先完成本分析；Blocking 为 0 时直接交给 `../qa-testcase-design/SKILL.md` 执行一次普通生成，Blocking 大于 0 时集中提问并结束，用户确认后再进入生成。
7. 只读分析使用单一 `analysis-draft.md` 调用 `python ../../scripts/qa.py analyze --input <需求> --output <目录> --draft-file <内部草稿>` 校验发布；不建立语义 JSON。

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
