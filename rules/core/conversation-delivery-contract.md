# 对话交付契约

本文件是需求分析、测试点、测试用例、XMind 和完整 QA 产物任务在聊天框中完成交付说明的唯一正式规则来源。聊天回复是正式交付的一部分；文件写入仓库不等于已经向用户完成交付说明。

## 通用门禁

- 最终回复不得只写“已完成”“已生成”“校验通过”“产物见目录”或其他无法定位文件的模糊结论。
- 普通测试用例任务的状态、数量和 Confirmation 从 Requirement Analysis Model、Risk Coverage Matrix 和 Testcase Model 确定性读取；Markdown 和 Workbook 路径使用本次真实生成路径，不得猜测或补写。
- 只有显式归档任务的版本关系、Manifest、Index 和归档路径从 Manifest 读取。普通测试用例任务不要求 Manifest。
- `validation_status` 描述测试设计产物，`sql_status` 描述 SQL 生命周期，必须分开显示。`passed + sql_status=blocked` 是合法组合，不能改写为测试设计 pending 或失败。
- pending 的草稿不得描述成正式用例；failed 不得描述成完整交付；passed 必须标明主要可用文件。
- 只有实际运行过的校验才能写“通过”。未运行时明确写“未执行”“本轮未运行”或“不适用”。
- 不在聊天框复制大段 Requirement/Testcase JSON；JSON 只列路径、类型、用途和状态。

## confirmation_only 集中确认回复

发现首个 blocking Confirmation 时立即停止下游产物生成，但继续扫描当前需求中的剩余歧义；扫描完成后在一次聊天回复中逐项输出全部问题，不得逐个追问。只使用 `scripts/build_qa_artifacts.py confirmation-only` 生成并校验一次 Checkpoint 和集中确认摘要，不得直接调用底层渲染器绕过正式入口。输出固定内容：

```markdown
## 分析范围
## 需求理解
## 已确认规则
## 缺失和冲突
## 风险方向
## 回归范围
## 全部确认问题
### CONF-001
- confirmation_id：CONF-001
- 问题：具体需要确认的内容
- 当前证据：已有证据能够确认什么
- 不确定点：不能确认什么
- 影响范围：受影响的 Fact、验收标准、条件组合或未来 TC
- 可选答案：仅在确有明确选项时列出
- 当前处理状态：pending；下游正式产物未生成
## 当前暂停状态
```

第一轮不得展示或虚构正式产物路径，也不得宣称测试用例或 XMind 已完成。用户可用 `CONF-001=A；CONF-002=具体口径；CONF-003=跳过并保留风险。` 一次回答多项；未回答项保持 pending。回答后按 `confirmation-gate.md` 保存用户快照 Evidence、回写模型，并自动续跑原始任务。

## pre_review 需求预审回复

只有明确预审意图才使用，固定输出预审范围、需求理解、已明确内容、缺失/冲突/歧义、边界/异常/可测试性问题、待确认问题、风险影响和 `ready / conditionally_ready / not_ready` 结论。每个问题显示 `issue_id`、类型、严重性、陈述、当前证据、影响和确认问题。不得展示 Risk Matrix、Testcase、XMind、Manifest、Index、SQL 或 API 自动化路径，不得宣称正式交付完成，也不得自动进入正式流程。

## 最终摘要固定结构

普通需求分析或测试用例任务结束时，使用简短固定结构：

1. `处理结果`：说明 Requirement、Risk、Testcase、Markdown 和 XMind 是否完成。
2. `待确认点`：显示仍未解决的 blocking、nonblocking 和 suggested；无记录时明确写“无”。
3. `主要交付文件`：优先显示 `.xmind`、`.xmind.md` 和必要的需求分析报告或结构化模型路径。
4. `用例摘要`：显示 TC 数量、P0 TC 数量、P0 Risk 数量、入口覆盖和关键风险。
5. `校验结果`：显示本次模型、Markdown 和 Workbook 的真实校验状态。
6. `未执行事项`：明确页面、接口、SQL 和自动化未被真实执行。

普通测试用例任务不得因为未生成 Manifest 或未登记 Index 而显示失败。只有显式归档任务才使用 `scripts/render_delivery_summary.py --manifest <manifest.json> --check` 输出完整归档摘要。

## 三种状态

### passed

普通测试用例任务必须列出 XMind、XMind Markdown、必要的报告与结构化模型、Confirmation Summary、用例摘要、当前质量校验结果和未执行事项。只有显式归档任务才列出 Manifest 和 Index。不得引用 draft 路径。

### pending

必须列出 blocking Confirmation、`pending_reason`、Requirement Model、草稿报告、草稿 Risk Matrix、草稿 Testcase Model、可选草稿 XMind Markdown、正式 XMind 未生成、正式 Index 未登记、已完成/未完成内容及用户下一步需要回答的问题。不得宣称“正式交付完成”“完整交付”或 XMind 校验通过。

此模板只用于历史或显式采用旧 pending Manifest 的产物；新 `confirmation_only` 阶段不得为了复用该模板生成 Manifest 或任何草稿测试产物。

### failed

必须列出 `failure_reason`、失败校验、仍可用文件和不可置信文件；不得写“校验通过”或建议直接使用失败的 Workbook。

## 固定文件类型与用途

Manifest 和 `testcases/index.md` 仅适用于显式归档任务，不属于普通测试用例生成的必需文件。

| Manifest 字段或文件 | 类型 | 用途 |
| --- | --- | --- |
| `report_path` / `requirement-analysis.md` | 需求分析报告 | 人工阅读需求理解、证据、Confirmation、风险、验收标准和回归范围 |
| `analysis_model_paths` / `requirement-analysis.json` | 需求分析模型 | 保存 Fact、Confirmation、Acceptance Criteria 和 Condition Matrix |
| `risk_matrix_path` / `risk-coverage-matrix.json` | 风险覆盖矩阵 | 保存 Risk 与 Requirement、TC 的双向追踪 |
| `testcase_model_path` / `testcase-model.json` | 测试用例模型 | 保存 TC、入口分支、步骤、预期、优先级和条件覆盖 |
| `xmind_md_path` / `*.xmind.md` | 测试用例 Markdown | 审查、版本管理及重新生成 Workbook 的源文件 |
| `xmind_path` / `*.xmind` | 测试用例 | 可直接使用 XMind 打开的正式 Workbook |
| `manifest.json` | 产物清单 | 保存路径、版本、来源 Hash、数量和交付状态 |
| `testcases/index.md` | 全局测试产物索引 | 查询正式历史产物和版本关系 |

类型和用途使用上述固定映射，不根据文件名相似性临时猜测。

## 确定性渲染与校验

- `scripts/render_delivery_summary.py` 默认输出中文 Markdown 到 stdout，可选 `--output <path>`；不得调用 LLM、输出 ANSI 控制字符或维护另一份业务计数。
- `scripts/validate_delivery_summary.py --manifest <manifest> --summary <summary.md>` 校验章节、顺序、状态禁语、路径、计数和 Confirmation Summary；渲染器的 `--check` 使用同一校验入口。
模型校验职责分离：`validate_schemas.py` 只用于规则发布和 CI；普通测试用例生成只校验本次 Requirement/Diff Model、Risk Coverage Matrix、Testcase Model、XMind Markdown 和 Workbook。只有用户明确要求归档、登记历史产物或更新 Index 时，才运行一次 `validate_task.py`，由 Manifest 复验归档链。
- 当前路径不存在时必须失败或明确标“未生成/不适用/被阻塞”，不得补写一个看似合理的路径。
- 默认正式任务结束后不执行知识检索或候选提取。只有正式模型校验通过且存在明显可复用 confirmed/resolved 规则时，才可在最终回复末尾提示一次“本次发现 N 条可能可复用的已确认规则”，列出最多必要的简短规则摘要并询问“是否提取为知识候选？”。提示不得展示 JSON/Evidence，也不得执行 search、compare、extract 或 persist；只有该提示仍 pending 时，用户回复“提取/提取这些”才触发候选提取。
