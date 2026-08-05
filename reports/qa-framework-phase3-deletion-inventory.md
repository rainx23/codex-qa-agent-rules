# QA Framework Phase 3 Deletion Inventory

## 1. 审计结论

本报告冻结第三阶段的删除边界：除本阶段已经迁移并删除的旧 `qa-diff-impact-analysis` Skill 外，不删除当前 `build` 生成主链文件。本次只建立第四、第五阶段可执行的删除依据。

截至本次审计：

- Python 文件：`scripts/**/*.py` 共 **36** 个，合计 **16,461** 行。
- JSON 文件：`tests/fixtures/**/*.json` 共 **143** 个，`tests/golden/**/*.json` 共 **9** 个，Fixture/Golden JSON 合计 **152** 个。
- 当前核心链：`qa.py -> qa_pipeline.py -> qa_model_normalizer.py / qa_artifact_builder.py / qa_validation.py -> md_to_xmind.py`，Formal 归档再调用 Manifest、Index 和 Delivery Summary 模块。
- Review/Analyze/Diff：统一由 `qa.py` 调用 `qa_readonly_workflows.py`；不依赖 build 语义 JSON。
- 明确无测试或运行调用的 JSON：`tests/golden/xmind_topics_expected.json`。它仅被仓库级“遍历全部 JSON”治理测试扫到，不参与任何断言。
- 无 import、Skill、规则、文档或测试调用的 Python：`build_knowledge_draft.py`。因其自身仍提供可执行 CLI，需先确认外部人工使用情况，不能仅凭仓内无调用直接删除。
- 新核心切换后保守可减少 **46 个文件、约 20,410 行**：45 个旧/可再生成 JSON（20,378 行）和 1 个待外部使用确认的 Python（32 行）。该数字不包含可进一步合并的 Validator，也不代表本阶段立即删除。

## 2. 取证方法与判定口径

审计同时检查了：

1. Python AST 的本地模块 import 与反向 import；
2. `qa.py`、`qa_repo.py` 子命令以及独立脚本 CLI；
3. `skills/**/SKILL.md`、`.codebuddy/skills/**/SKILL.md`、`rules/**`、README 与发布检查清单中的入口引用；
4. 测试中的直接 import、subprocess 调用、固定路径、`glob/rglob/iterdir` 动态加载；
5. `tests/fixtures/real_regression/cases.json` 中的运行时路径间接引用；
6. Manifest、Fixture 内部路径引用，以及全仓 JSON 治理扫描。

“明确无调用”不等于字符串搜索无命中：若文件由目录 glob、回归清单或 Manifest 间接加载，仍按有调用处理。仅被 `test_openspec_removal.py` 的全仓 JSON 扫描命中，不视为业务或行为调用。

## 3. Python 文件级调用矩阵

表中 `是/否` 分别表示该入口链是否直接或间接依赖；“测试”列列出主要调用方，`多项` 表示至少两个专项测试模块。旧 JSON 指 Requirement/Risk/Testcase/Diff/Manifest 等历史结构化语义模型；Optional 指知识库、DDL、SQL、API 自动化、执行实例、价值评估或禅道能力。

| 文件 | 职责 | 当前入口/调用方 | build | archive | validate | review/analyze/diff | 测试调用方 | 只服务旧 JSON | 只服务 Optional | 重复/后续建议 |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| `build_knowledge_draft.py` | DDL 生成知识草稿 | 独立 CLI；仓内无调用 | 否 | 否 | 否 | 否 | 无 | 否 | 是 | 与 DDL 工具链薄封装；确认外部使用后**当前即可删除** |
| `build_knowledge_index.py` | 知识库索引构建 | `validate_knowledge.py`、独立 CLI | 否 | 否 | 否 | 否 | `test_knowledge_and_sql.py` | 否 | 是 | **移至 optional** |
| `build_testcase_index.py` | Formal Index 生成 | `qa_pipeline.py`、`qa_validation.py`、`validate_testcase_index.py` | 否 | 是 | 是 | 否 | artifact/index tests | 否 | 否 | 与归档校验耦合；**保留** |
| `compare_ddl.py` | DDL 差异比较 | 独立 CLI、`build_knowledge_draft.py` | 否 | 否 | 否 | 否 | `test_knowledge_and_sql.py` | 否 | 是 | **移至 optional** |
| `file_hash_utils.py` | 稳定文件哈希 | contracts/normalizer/evidence | 是 | 是 | 是 | 否 | hash/evidence tests | 否 | 否 | 公共底座；**保留** |
| `generate_api_automation_excel.py` | API Excel/参数生成 | API Skill、API validator | 否 | 否 | 否 | 否 | `test_api_automation.py` | 否 | 是 | **移至 optional** |
| `heading_utils.py` | Markdown 标题解析 | report/manifest/zentao validators | 否 | 是 | 是 | 否 | analysis/zentao tests | 否 | 否 | 三处公共依赖；**保留** |
| `md_to_xmind.py` | Markdown 转 XMind | `qa_pipeline.py`、独立 CLI | 是 | 是 | 是 | 否 | 多项 XMind/build tests | 否 | 否 | 正式结构生成器；**保留** |
| `parse_chat_ddl.py` | DDL 解析 | compare/knowledge validator、独立 CLI | 否 | 否 | 否 | 否 | anti-hallucination/SQL tests | 否 | 是 | 体积较大；**移至 optional** 后简化 |
| `qa.py` | 统一业务 CLI | build/archive/validate/regression/review/analyze/diff | 是 | 是 | 是 | 是 | 多项 CLI/流水线测试 | 否 | 否 | 唯一入口；**保留** |
| `qa_artifact_builder.py` | 模型派生与产物渲染 | `qa.py`、`qa_pipeline.py` | 是 | 是 | 间接 | 否 | 多项 builder tests | 否 | 否 | 1,664 行且含多职责；**简化**，不可先删 |
| `qa_contracts.py` | 唯一可执行模型契约 | 21 个脚本模块 | 是 | 是 | 是 | 间接 | 广泛调用 | 否 | 否 | 权威核心；**保留** |
| `qa_model_normalizer.py` | 三源模型规范化 | qa/build pipeline | 是 | 是 | 间接 | 否 | normalization tests | 是 | 否 | 正常回归切换原始输入后**新核心切换后删除** |
| `qa_modes.py` | 预审/知识候选模式逻辑 | 当前仅测试直接 import | 否 | 否 | 否 | 否 | `test_pre_review_and_knowledge_candidates.py` | 否 | 是 | 与正式 CLI 未接线；**合并**到 optional 或删除 |
| `qa_pipeline.py` | 唯一 build/archive 编排 | `qa.py` | 是 | 是 | 间接 | 否 | 多项 pipeline tests | 否 | 否 | 核心编排；**保留** |
| `qa_readonly_workflows.py` | Review/Analyze/Diff 契约与发布 | `qa.py` | 否 | 否 | 否 | 是 | `test_readonly_workflows.py` | 否 | 否 | 三工作流共享实现；**保留** |
| `qa_repo.py` | 发布/CI/仓库治理入口 | release/docs/schema/formal scan | 否 | 间接扫描 | 否 | 否 | repository/CI tests | 否 | 否 | 仓库治理核心；**保留** |
| `qa_validation.py` | 核心模型、Markdown、XMind、链路校验 | qa/pipeline/builder/多 validator | 是 | 是 | 是 | 间接 | 广泛调用 | 否 | 否 | 1,608 行且含多职责；**简化/拆分**，不可先删 |
| `render_delivery_summary.py` | Formal 摘要渲染 | `qa_pipeline.py` | 否 | 是 | 否 | 否 | delivery/build tests | 否 | 否 | 仅 Formal；**保留**，后续与 validator 合并评估 |
| `repair_text_encoding.py` | 索引文本编码修复 | 独立 CLI | 否 | 否 | 否 | 否 | artifact tests | 否 | 是 | 维护工具；**移至 optional** |
| `search_knowledge.py` | 知识库搜索 | 独立 CLI | 否 | 否 | 否 | 否 | `test_knowledge_and_sql.py` | 否 | 是 | **移至 optional** |
| `sql_identifier_extractor.py` | SQL 标识符提取 | SQL artifact validator | 否 | 否 | 否 | 否 | SQL tests | 否 | 是 | **移至 optional** |
| `validate_analysis_report.py` | 历史分析报告一致性校验 | manifest/validation、独立 CLI | 否 | 是 | 是 | 否 | analysis tests | 是 | 否 | 新只读 Markdown 契约稳定后**新核心切换后删除** |
| `validate_api_automation_artifacts.py` | API 产物校验 | API Skill、独立 CLI | 否 | 否 | 否 | 否 | API tests | 否 | 是 | **移至 optional** |
| `validate_delivery_summary.py` | Formal 摘要复验 | pipeline/renderer | 否 | 是 | 否 | 否 | delivery tests | 否 | 否 | 与 renderer 成对；**合并**候选 |
| `validate_evidence.py` | Evidence 精度和路径校验 | contracts/models validator | 是 | 是 | 是 | 否 | evidence/anti-hallucination tests | 否 | 否 | 核心证据底座；**保留** |
| `validate_execution_instances.py` | 执行实例与缺陷校验 | 独立 CLI | 否 | 否 | 否 | 否 | execution/value tests | 否 | 是 | **移至 optional** |
| `validate_knowledge.py` | 知识条目校验 | 独立 CLI/release checklist | 否 | 否 | 否 | 否 | knowledge tests | 否 | 是 | **移至 optional** |
| `validate_manifest.py` | Formal Manifest/产物树校验 | pipeline/repo/index/summary | 否 | 是 | 是 | 否 | 多项 archive tests | 是 | 否 | 旧 Formal 兼容期**保留**；新归档契约后简化 |
| `validate_models.py` | 四模型文件聚合校验 | builder/validation、独立 CLI | 是 | 是 | 是 | 否 | model/build tests | 是 | 否 | 与 contracts/validation 重叠；**合并**后删除薄入口 |
| `validate_repository_docs.py` | 文档/版本/Skill 适配校验 | `qa_repo.py` | 否 | 否 | 否 | 否 | repository/adapter tests | 否 | 否 | 发布门禁；**保留** |
| `validate_sql_artifact.py` | SQL 产物交叉校验 | 独立 CLI/release checklist | 否 | 否 | 否 | 否 | SQL tests | 否 | 是 | **移至 optional** |
| `validate_sql_style.py` | SQL 风格校验 | SQL artifact validator/CLI | 否 | 否 | 否 | 否 | SQL tests | 否 | 是 | **移至 optional** |
| `validate_testcase_index.py` | Formal Index 校验 | qa_repo/qa_validation | 否 | 是 | 是 | 否 | index tests | 否 | 否 | 与 index builder 成对；**保留** |
| `validate_testcase_quality.py` | 用例价值评估 CLI | 独立 CLI | 否 | 否 | 否 | 否 | value CLI/golden tests | 否 | 是 | **移至 optional** |
| `zentao_requirement_sections.py` | 禅道验收章节选择 | 独立模块 | 否 | 否 | 否 | 否 | `test_zentao_profile.py` | 否 | 是 | **移至 optional** |

### 3.1 Python 分组

- 当前核心链文件（13）：`qa.py`、`qa_pipeline.py`、`qa_artifact_builder.py`、`qa_contracts.py`、`qa_model_normalizer.py`、`qa_validation.py`、`file_hash_utils.py`、`validate_evidence.py`、`validate_models.py`、`md_to_xmind.py`、`build_testcase_index.py`、`validate_manifest.py`、`validate_testcase_index.py`。
- Formal 摘要/报告兼容（4）：`render_delivery_summary.py`、`validate_delivery_summary.py`、`validate_analysis_report.py`、`heading_utils.py`。
- 新只读工作流（1）：`qa_readonly_workflows.py`。
- 仓库治理（2）：`qa_repo.py`、`validate_repository_docs.py`。
- 可选能力（16）：其余知识库、DDL、SQL、API、执行实例、价值评估、禅道及 `qa_modes.py`。

## 4. Fixture/Golden JSON 分类

每个 JSON 只归入一个主分类，下表合计严格等于 152。

| 分类 | 数量 | 文件/范围 | 当前调用证据 | 后续建议 |
|---|---:|---|---|---|
| 1. 正式结构基线 | 3 | `xmind_structure_baseline.json`、`golden/valid_case_topics.json`、`golden/multi_entry_topics_expected.json` | XMind baseline、转换器测试直接加载 | **保留**最小结构不变量 |
| 2. 核心行为 Fixture | 90 | `analysis_scenarios.json`；`anti_hallucination/*.json` 80 个；`artifacts/*.json` 2 个；`execution/*.json` 2 个；`failed_real_runs/**/*.json` 4 个；`real_regression/cases.json` | 固定路径、目录 glob、inventory 间接加载 | 保留行为价值；随着 Optional 拆分重新归属 |
| 3. 真实需求原始输入 | 0 | JSON 范围内无；真实原始输入均为 `requirement-source.md`，可选 `user-confirmation.md` | 正常回归应只从 Markdown 起步 | 将其确立为唯一正常回归输入 |
| 4. 可重新生成语义模型 | 22 | `one_pass_real_style/*.json` 10 个；`real_regression/inputs/**/*.json` 9 个；`value-assessment/computed/*.json` 3 个 | pipeline tests 与 `cases.json` 当前真实引用 | 新核心支持从原始需求确定性/Agent 契约生成后删除 |
| 5. 旧模型兼容 Fixture | 17 | `formal_archive/**/*.json` 12 个；`models/{requirement-analysis,diff-impact,risk-coverage-matrix,testcase-model,testcase-model-multi-entry}.json` 5 个 | 旧 Formal、模型契约、Manifest、真实回归兼容测试 | 用新契约覆盖后按批删除 |
| 6. 完整文本 Golden | 6 | requirement/diff/risk/testcase/manifest expected 与 `scenario_results.json` | structured-model/report golden tests 直接加载 | 改为字段级/结构级断言后删除或缩小 |
| 7. 可选能力 Fixture | 13 | `api/*.json` 2 个；`api_automation/scenarios.json`；6 个 API/Data/Reconciliation model；4 个 value-assessment 文件 | Optional 专项测试直接加载 | 随对应模块**移至 optional** |
| 8. 已无调用文件 | 1 | `tests/golden/xmind_topics_expected.json` | 无固定路径、glob 断言或 Fixture 间接引用；仅被全仓 JSON 治理遍历 | **当前即可删除**，但本阶段不执行 |

### 4.1 重点生成式语义文件

- `requirement-semantic.json`：3 个；均由 normalization/build/real regression 读取，切换原始输入回归后删除。
- `risk-semantic.json`：3 个；同上。
- `testcase-semantic.json`：3 个；同上。
- `risk-coverage-matrix.json`：7 个；分布于 models、formal archive、real regression、value assessment，当前均有兼容或回归调用。
- `testcase-model.json`：7 个；同上。
- `outline.json`：**0 个**，当前 Fixture/Golden 不存在此文件，无需迁移。
- 同族变体（如 `risk-multi-entry-semantic.json`、`testcase-tc003-multi-expected-semantic.json`）共 7 个，也属于可重新生成语义模型，不应因换名漏删。

## 5. 删除候选与规模估算

### 5.1 当前即可删除（但第三阶段冻结不执行）

1. `tests/golden/xmind_topics_expected.json`：15 行；无行为调用。
2. `scripts/build_knowledge_draft.py`：32 行；仓内无调用，但必须先检查仓外脚本、个人命令和 CI 历史。只有确认无外部使用后才进入删除提交。

### 5.2 新核心切换后可删除

- 22 个可重新生成语义模型：正常真实回归改为只读取 `requirement-source.md`、可选 `user-confirmation.md` 和最小结构不变量后删除。
- 17 个旧模型兼容 Fixture：替换依赖它们的 contract、Formal、Manifest、value 和 real regression 用例后删除。
- 5 个旧模型内容 Golden：Requirement、Diff、Risk、Testcase、Manifest 的完整内容快照改为最小结构/行为断言后删除。
- 旧 `xmind_topics_expected.json`：与现有两个真实 topic baseline 重复且未调用。
- Python 的 `qa_model_normalizer.py`、`validate_analysis_report.py`、`validate_models.py` 只可在调用方切换完成后处理；它们当前仍在 build/archive/validate 主链，**不计入 46 文件保守估算，也不得提前删除**。

保守估算由上述 45 个 JSON（**20,378 行**）加 `build_knowledge_draft.py`（**32 行**）组成，共 **46 文件、20,410 行**。其中绝大多数减少量来自三套历史 Formal 语义快照；若仍需保留一个迁移样本，实际减少量应相应下调。

## 6. 删除依赖顺序

1. **先建立原始输入回归入口**：让每个真实回归只声明 `requirement-source.md`、可选 `user-confirmation.md`、期望的最小结构不变量；禁止读取预生成 Requirement/Risk/Testcase JSON。
2. **迁移 `cases.json`**：去掉对 `one_pass_real_style`、`formal_archive`、`real_regression/inputs` 和 `value-assessment/computed` 语义 JSON 的路径引用；保留业务覆盖标签和最小计数/结构断言。
3. **迁移 build 测试**：将 normalization、one-pass、expected-results、entry-coverage 等测试拆成“原始输入契约”与少量 validator 单元 Fixture，避免正常回归把旧模型当输入。
4. **迁移旧模型兼容测试**：用小型字段级 Fixture 替代 12 个完整 Formal JSON；先替换 Manifest、Index、XMind、condition-matrix 调用，再删除对应目录。
5. **缩减 Golden**：保留 XMind 深度、顺序、根节点、TC 节点等最小结构不变量；删除完整语义内容 Golden 和未调用 Golden。
6. **切换核心实现**：在 `qa_pipeline.py` 不再依赖旧源模型规范化后，才评估删除 `qa_model_normalizer.py`；在 Manifest/旧报告契约退出后，再合并或删除 `validate_models.py`、`validate_analysis_report.py`。
7. **迁移 Optional**：将 DDL、知识库、SQL、API、执行实例、价值评估、禅道模块及其 13 个 JSON Fixture 移入独立 optional 边界；不要与核心删除混在同一提交。
8. **最后做无调用复核**：重复 AST import、CLI/Skill/rule/docs、测试路径、glob 和运行回归审计；运行完整 release 门禁后再提交删除。

## 7. 第三阶段冻结边界

- 本报告不授权删除 `qa.py`、`qa_pipeline.py`、`qa_artifact_builder.py`、`qa_contracts.py`、`qa_model_normalizer.py`、`qa_validation.py`、XMind、Manifest、Index 或 Summary 相关模块。
- 当前所有生成式语义 JSON 都仍有真实测试或回归调用；“后续删除候选”不是“当前无调用”。
- 第四阶段应先完成原始输入回归与最小结构断言；第五阶段才能按依赖顺序删除旧实现和大型兼容 Fixture。
