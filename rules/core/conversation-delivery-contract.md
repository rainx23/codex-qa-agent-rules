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

## 聊天集中确认回复

发现首个 blocking Confirmation 时立即停止下游产物生成，但继续扫描当前需求；扫描完成后直接在一次聊天回复中逐项输出全部问题，不得逐个追问，也不得创建 Checkpoint、任务目录或调用 Builder：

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
- 当前处理状态：等待用户回答；下游正式产物未生成
## 当前暂停状态
```

第一轮不得写入任何文件、展示或虚构正式产物路径，也不得宣称测试用例或 XMind 已完成。用户可一次回答多项；回答后将当前对话原文一次保存为 `user-confirmation.md` Evidence，再从原始需求和该确认文件启动一次普通正式生成。不得要求 task_id、run_id、重发需求或执行 resume。

## pre_review 需求预审回复

只有明确预审意图才使用，固定输出预审范围、需求理解、已明确内容、缺失/冲突/歧义、边界/异常/可测试性问题、待确认问题、风险影响和 `ready / conditionally_ready / not_ready` 结论。每个问题显示 `issue_id`、类型、严重性、陈述、当前证据、影响和确认问题。不得展示 Risk Matrix、Testcase、XMind、Manifest、Index、SQL 或 API 自动化路径，不得宣称正式交付完成，也不得自动进入正式流程。

## 最终摘要固定结构

普通需求分析或测试用例任务结束时，使用简短固定结构：

1. `处理结果`：说明 Requirement、Risk、Testcase、Markdown、唯一 XMind、Evidence Traceability 和 Generation Report 是否完成。
2. `待确认点`：显示仍未解决的 blocking、nonblocking 和 suggested；无记录时明确写“无”。
3. `主要交付文件`：默认 Local 显示 `requirement-analysis-report.md`、`testcase.xmind.md`、`testcase.xmind`、`evidence-traceability.md` 和 `generation-report.md`。
4. `用例摘要`：显示 TC 数量、P0 TC 数量、P0 Risk 数量、入口覆盖和关键风险。
5. `校验结果`：显示本次模型、Markdown 和 Workbook 的真实校验状态。
6. `未执行事项`：明确页面、接口、SQL 和自动化未被真实执行。

普通测试用例任务不得因为未生成 Manifest 或未登记 Index 而显示失败。只有显式归档任务才使用 `scripts/render_delivery_summary.py --manifest <manifest.json> --check` 输出完整归档摘要。

## 三种状态

### passed

普通测试用例任务必须列出五项 Local 文件、用例摘要、当前质量校验结果和未执行事项。只有显式归档任务才列出 Manifest 和 Index。不得引用内部模型或临时路径。

### pending

必须列出 blocking Confirmation、`pending_reason`、Requirement Model、草稿报告、草稿 Risk Matrix、草稿 Testcase Model、可选草稿 XMind Markdown、正式 XMind 未生成、正式 Index 未登记、已完成/未完成内容及用户下一步需要回答的问题。不得宣称“正式交付完成”“完整交付”或 XMind 校验通过。

此模板只用于历史或显式采用旧 pending Manifest 的产物；默认聊天确认不得为了复用该模板生成任何文件或草稿测试产物。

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
模型校验职责分离：`qa_repo.py schema-check` 只用于规则发布和 CI；普通测试用例生成由正式 Builder 在内部只校验一次本次 Requirement/Diff Model、Risk Coverage Matrix、Testcase Model、XMind Markdown 和 Workbook。Formal 再由 Manifest 复验归档链。
- 当前路径不存在时必须失败或明确标“未生成/不适用/被阻塞”，不得补写一个看似合理的路径。
- 默认正式任务结束后不执行知识检索或候选提取。只有正式模型校验通过且存在明显可复用 confirmed/resolved 规则时，才可在最终回复末尾提示一次“本次发现 N 条可能可复用的已确认规则”，列出最多必要的简短规则摘要并询问“是否提取为知识候选？”。提示不得展示 JSON/Evidence，也不得执行 search、compare、extract 或 persist；只有该提示仍 pending 时，用户回复“提取/提取这些”才触发候选提取。
