# QA Framework Phase 4 Core Build

## 1. 结论

第四阶段新增了验证态最小核心，但没有切换正式默认行为。默认 `python scripts/qa.py build`、`archive`、`validate` 仍走旧多模型链；维护者可通过现有 `qa.py build` 的临时 v6 分流验证原始输入核心。XMind 八维、TC 编号、单入口、多入口、6+ 共享范围、步骤到多预期以及 Local 五文件完全复用既有结构契约。

## 2. BuildDocument

`BuildDocument` 是新核心唯一根对象，也是唯一 `build-draft.json` 的内存表示：

- `requirement`：标题、摘要、真实来源、已确认范围、分析章节和可选共享入口范围；风险只作为分析章节、测试设计依据或内部 tag。
- `confirmations`：生成前已经应用的用户确认；时间只作审计文本，不参与阻断。
- `blocking_questions`：仅保存会改变范围、入口、步骤、预期、成败、权限、指标或模拟/正式范围的未决问题。
- `testcases`：最小用例对象，只包含框架生成的 `testcase_id`、主维度、业务路径、测试点、入口分支、步骤、按步骤保存的多个预期、真实来源引用和内部 tag。
- `ordered_outline`：一次确定性规范化后生成的唯一展示树；Markdown 和 Workbook 共同消费它。
- `evidence_sources`、`warnings`、`generation_metadata`：来源真实性、非阻断提示和阶段计数，不进入 XMind。

没有 Requirement -> Risk -> Testcase -> Outline -> Render 多对象串联，不生成 JSON Schema，也没有第二种 Markdown 草稿格式。

## 3. 单一草稿交接

Agent 只在隔离 `.qa-work` 写一个 `build-draft.json`。该文件不进入输入目录、正式输出或 Git；成功、Preflight 失败、渲染失败和发布失败都会清理。新核心默认忽略输入目录中的 `requirement-semantic.json`、`risk-semantic.json`、`testcase-semantic.json`、`requirement-analysis.json`、`risk-coverage-matrix.json`、`testcase-model.json`、`outline.json` 及其他 JSON。

## 4. 固定执行顺序

1. 一次发现并读取 `requirement-source.md`、可选 `user-confirmation.md`、Diff 文件和用户附件；
2. 一次加载唯一 BuildDocument 草稿；
3. 在草稿之前已经应用用户确认，Python 只附加真实来源文本和哈希；
4. 一次确定性生成 `TC###` 与唯一 Ordered Outline；
5. 一次核心 Preflight；
6. 一次渲染三份 Markdown；
7. 复用已有解析结果和转换器生成一次 XMind；
8. 一次完成 Markdown、Workbook 完整树和五文件白名单终检；
9. 一次同卷临时目录原子发布；
10. 清理 `.qa-work` 和发布临时目录。

任何正式 Preflight 或后续阶段失败都立即退出，不修复草稿、不重跑 Preflight、不生成第二个 XMind。

## 5. 复用与隔离边界

复用：

- `qa_contracts.DIMENSIONS` 的固定八维顺序；
- `qa_validation.validate_markdown_file` 和 `validate_xmind_pair`；
- `md_to_xmind.convert_outline`，不复制 Markdown 到 XMind 转换器；
- `file_hash_utils.stable_file_content_hash`；
- 现有纯列表 Markdown、四空格缩进、Workbook topic 层级和完整树校验。

未复用：

- `qa_pipeline.py` 的旧多模型编排；
- `qa_model_normalizer.py` 的 Requirement/Risk/Testcase 规范化；
- `qa_artifact_builder.py` 的多模型构建与渲染；
- `validate_models.py`、Manifest、Index、Formal、Execution、价值评估和 Optional 能力。

这些旧模块本阶段全部保留，因为默认 build、archive 和 validate 尚未切换。

## 6. 原始输入回归

新增 `tests/fixtures/raw_input_regression/`：5 个成功样例、3 个阻断样例。每个目录只允许 `requirement-source.md`、可选 `user-confirmation.md` 和记录最小不变量的 `expected.json`。覆盖字段改名、文案、单入口、2 至 5 多入口、6+ 共享入口、全局适用、权限联动、指标计算、模拟/正式、正负零和万亿单位、多步骤多预期及用户确认。

新增 `tests/fixtures/build_document/`：5 个小型草稿，只覆盖结构差异，不为每个真实需求保存完整 BuildDocument，不保存三套语义 JSON 或完整自然语言 Golden。

## 7. 临时迁移方式

第四阶段选择现有 `qa.py build` 内部参数分流，没有新增 `qa_v6.py`、`qa_simple.py` 或第二个 CLI。默认引擎是 `legacy`；只有维护者验证显式选择 v6 时才要求原始输入目录和唯一草稿。根 README 不向普通用户宣传该参数，正式 Skill 也不要求普通任务使用它。

## 8. 真实任务验证

| 任务 | 结果 | TC | 入口 | Warning | 阶段计数 | 输出 |
|---|---:|---:|---:|---|---|---|
| `tygb-rename-20260805` | 通过 | 2 | 3 | `ENTRY_NAME_DERIVED` | Preflight 1、XMind 1、发布 1 | 五文件 |
| `hover-permission-20260805` | 通过 | 7 | 13 | 无 | Preflight 1、XMind 1、发布 1 | 五文件 |
| `555497` | 通过 | 8 | 2 个显式分支 | 无 | Preflight 1、XMind 1、发布 1 | 五文件 |

三个任务只读取原始需求、可选用户确认和 Agent 草稿。CLI 结果分别列出了被忽略的旧 JSON；它们均未被解析或修改。确认时间格式没有阻断，555497 不要求旧跨模型 ID 对齐，SQL 建议和回归 tag 没有生成固定 XMind 节点。

## 9. XMind 保护结果

- 固定八维与顺序来自现有 `DIMENSIONS`；空维度仍不渲染。
- TC 由框架从 `TC001` 全局连续生成。
- 单入口 grouped/direct、2 至 5 平行入口、6+ 共享入口和全局适用结构通过现有 Markdown/Workbook Validator。
- 多预期按原顺序成为同一步骤的平行子节点，不使用 `zip`。
- `secondary_dimensions`、Evidence、内部 ID、优先级、风险、Warning、Confirmation 和执行元数据不进入 XMind。
- 未新增“前置条件”“操作步骤”“预期结果”“优先级”等固定或标签式节点。

## 10. 文件与代码规模

- 新增核心文件：5 个、436 行。
- 新增核心测试：1 个、166 行。
- 新增 JSON Fixture：13 个；删除无调用 Golden：1 个。
- 第四阶段新增文件合计 28 个（含 16 个 raw-input 文件和本报告）、新增文本 783 行；删除 1 个 15 行 Golden，文件净增 27 个。既有文件内的 CLI、文档和版本修改不计入该“新增文本”口径。
- `scripts/**/*.py`：由 36 个变为 41 个，当前共 16,932 行。
- Fixture JSON：156 个；Golden JSON：8 个；两者当前合计 164 个。

## 11. 第五阶段切换与删除计划

第五阶段先让默认 build 接收原始输入和唯一草稿，再把当前 v6 分流变成默认并删除 `--engine`。完成全部真实回归、Formal 兼容边界和迁移说明后，依次处理：

1. 旧正常回归中的 22 个可重新生成语义 JSON；
2. `qa_model_normalizer.py` 及其只服务旧源模型的测试；
3. `qa_artifact_builder.py` 中被新 renderer 覆盖的 build 分支；
4. `validate_models.py` 与 `validate_analysis_report.py` 的旧日常入口；
5. `qa_pipeline.py` 中旧 Local 多模型路径，保留或迁出 Formal/Manifest/Index 能力；
6. 完整语义 Golden 和旧 Formal 兼容 Fixture；
7. 确认仓外无调用后再评估 `build_knowledge_draft.py`。

本阶段不删除上述文件，也不改变 archive/validate。
