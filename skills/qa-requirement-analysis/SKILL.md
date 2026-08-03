---
name: qa-requirement-analysis
description: 用于分析禅道、Markdown、截图或粘贴文本中的 QA 需求，建立基于证据的事实、待确认门禁、风险、验收标准和回归范围。适用于需求分析、新需求评审以及 Diff 分析前的需求基线建立。Requirement analysis, Zentao, Markdown, acceptance baseline, QA risk and regression scope.
---

# QA 需求分析（QA Requirement Analysis）

confirmed Fact 必须有非 inference 的可验证来源，不能使用 low confidence 或“推测/猜测/根据名称判断”作为来源；截图、当前代码和历史知识只能按其证据边界记录，不能自动升级为业务确定事实。

将本 Skill 的根目录解析为当前 `SKILL.md` 向上两级的仓库根目录。

## 规则加载

1. 普通需求任务的前置阶段只完整读取 `../../rules/templates/qa-confirmation-runtime-contract.md`，不展开全部 core rules、Schema 或正式生成契约。
2. 仅当当前需求明确命中某个业务 Profile 时加载对应一个 `../../rules/profiles` 文件；不得枚举或加载无关 Profile。
3. 用户真实回答且 Confirmation Gate 通过后，才读取 `../../rules/templates/qa-generation-runtime-contract.md` 和 `../../rules/templates/qa-source-models.md`，并交给现有正式生成链。
4. 显式 `pre_review` 或其他非普通交付模式，只按该模式直接需要的单一契约加载；不读取历史产物学习格式。

## 执行流程

0. 先判断显式意图。只有用户明确要求需求预审/评审、完整性检查、缺失冲突歧义检查且未要求测试用例/XMind，或明确“只分析问题、暂不生成测试用例”时进入 `workflow_stage=pre_review`；同时要求预审/评审和生成/编写测试用例或 XMind 时必须进入 delivery，和普通“分析需求并编写测试用例”一样记录完整原始任务范围并执行 confirmation_only 两阶段链。若本轮消息是在回答已有 Confirmation，则读取此前 Checkpoint，将消息作为确认回复处理，不把它误判为独立新需求，也不要求用户重复“继续生成”。
1. 确认每个需求来源均可读取，并说明本次分析范围。
2. 只读取用户本轮明确提供的当前需求来源；不扫描历史 testcases、其他 smoke-inputs、无关 qa-knowledge 或历史产物。
3. 只提取可由原文支持的最小事实摘要和 scope，不提前建立完整 Requirement Model、Acceptance Criteria 或测试维度矩阵。
4. 扫描当前来源中的缺失、冲突和歧义并集中形成 Confirmation；每项只提供问题、级别、原因、影响项和可唯一定位的原文 excerpt。
5. 进入 `workflow_stage=confirmation_only`，只提取最小事实摘要、scope 和全部 Confirmation；不得提前完成十类需求要素、八类测试维度、条件矩阵或 Acceptance Criteria。
6. 将最小语义输入交给 `scripts/build_qa_artifacts.py confirmation-only`。来源登记、Evidence、稳定 ID、Hash、时间、行号和 excerpt 由脚本绑定；同一 run_id 只允许一次 Checkpoint 写入、一次校验和一次渲染。
7. 前置阶段聊天只输出入口生成的集中确认问题、停止状态和必要路径，不回显完整模型或校验日志。
8. 存在 Diff 证据时，将 Requirement Analysis Model 交给 Diff Skill，并在设计用例前切换到联合分析契约。
9. 只有用户明确要求知识检索或任务确需历史知识/DDL/指标复用时，才按需调用 `qa-knowledge-management` 的 `search` 模式；默认正式任务完成后不自动搜索或提取知识。
10. 只有 Confirmation Gate 通过并进入正式生成后，才填充数据影响、验证决策和 SQL 状态。
11. 只有用户显式要求 DDL/知识复用且 Confirmation Gate 已通过时，才进入相应后续分析。
12. 只消费正式入口生成的 `confirmation-summary.md` 集中展示全部 Confirmation；不得直接调用渲染器绕过入口，也不得回显完整 Checkpoint 或完整校验日志。
13. 处理确认回复时，只更新答案覆盖的 Confirmation，保存用户原文快照为 `user_confirmation` Evidence，填写 resolution 或 skip 决策，并同步更新关联 Fact 和验收标准。未回答项保持 pending；新答案产生冲突时允许新增 Confirmation。
14. 重新计算统一 Confirmation Summary。若仍有 blocking，保留 `confirmation_only` Checkpoint 并再次集中展示剩余问题；若 `blocking_pending_count=0` 且原始任务要求测试用例，切换到 `formal_generation` 并立即自动交接给 `qa-testcase-design`，无需用户再次发送继续指令、规则路径或需求内容。
15. 没有 blocking Confirmation 时不暂停，自动进入第二阶段。requirement-only 任务结束时，使用对话交付契约展示分析状态、blocking/nonblocking/suggested 全部分组、报告和 Requirement Model 路径；没有待确认点也必须明确写“无”。
16. 正式生成阶段只输出语义模型输入；`schema_version`、`rule_version`、时间、Hash、稳定 ID、计数和反向覆盖列表由 `scripts/build_qa_artifacts.py` 注入或派生。首次模型必须按 `qa-source-models.md` 正确提供 Confirmation 的 `statement/fact_ids`、固定八维 `test_dimension_assessment`、对象型 `condition_matrix_applicability`、正式 `scope_dispositions`、字符串型 `risk_directions` 和可唯一定位的 Evidence 行范围。条件矩阵中的 `required_combinations` 只定义组合，不保存 Testcase 的 `condition_coverage`；不得通过临时 Python 脚本或生成后 JSON Patch 补写这些字段。

## 接口自动化影响评估

涉及接口或查询条件时，追加 `是否涉及接口`、`是否需要接口自动化`（均为 `yes/no/unknown`）、`自动化动作`（`create/update/none/blocked`）、判断依据、可能受影响的接口/参数、证据状态和待补充材料。新增查询条件但没有 Groovy、接口契约或 Diff 证据时只能提示“可能需要更新接口自动化”，不得虚构参数名、类型或传值格式；需要生成或维护自动化时交接给 `../qa-api-automation/SKILL.md`。

本 Skill 不渲染 XMind；不得把模板、代码行为或推断升级为需求事实。

## pre_review 边界

pre_review 复用现有 Evidence、Fact、Confirmation 和验收依据，检查目标/范围/排除项、入口、角色权限、主分支流程与状态、字段枚举默认值计算时间口径、异常边界依赖以及验收标准的可观察性。每个问题至少填写 `issue_id`、`issue_type`、`severity`、`statement`、`current_evidence`、`impact`、`confirmation_question`，最终给出 `ready`、`conditionally_ready` 或 `not_ready`。该模式禁止生成 Risk Matrix、Testcase Model、测试用例、XMind、Manifest、Index、SQL 或 API 自动化产物，完成后不得自动进入正式用例流程；pre_review 结果也不得用于知识候选提取。
