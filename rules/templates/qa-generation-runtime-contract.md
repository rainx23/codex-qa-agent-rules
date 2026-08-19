# QA 日常生成最小契约

## 输入

输入目录必须包含 `requirement-source.md`，可包含 `user-confirmation.md` 与用户明确附件。确认必须先应用；真实业务范围、入口、权限、数据口径或可观察结果无法确定时阻断。

## 唯一内部交接

Agent 只在 `.qa-work/<artifact-id>/build-draft.json` 写一个内部草稿，表达内存根对象 `BuildDocument`。新 Draft 的 `requirement_facts` 保存最终 Fact Inventory，TC/Dimension/Scenario/Entry 通过内部 refs 建立 Coverage；Core 不自动抽取、补全或从 TC 反推 Facts。`dimension_scope` 记录固定八维状态和 Evidence 原因；需要强制具体场景时，`scenario_requirements` 记录稳定 ID、title、example 和 source_refs。所有 Contract 均不形成 XMind 层级；不得创建独立 Requirement Facts、Coverage Map、Scenario 或 Test Data 文件。旧 Draft 缺少对应 Contract 时继续兼容且不执行猜测式强约束。Build/Archive 自动定位，普通用户不传草稿路径。不得生成 Requirement、Risk、Testcase、Outline 等平行语义 JSON，不得使用 JSON Schema 作为运行时前置。

Markdown、TXT、JSON、YAML、CSV、SQL、LOG 等文本来源参与严格摘录校验。图片、PDF、Office、XMind、ZIP 与未知扩展名只保留为附件和哈希来源，不解析正文，也不能单独满足逐 TC Evidence。

## 内部 Contract Map

Authoritative：

- `requirement_facts`：Requirement/Confirmation/Diff 已识别的需求事实；`requirement_fact_inventory` 只是枚举数量完整性辅助 Contract。
- `dimension_scope`：固定八维 included/excluded/not_applicable 的唯一边界。
- `scenario_requirements`：必须具体化的关系、边界、example 与场景来源。
- `entry_branches` / `shared_entry_scope`：真实执行入口结构。
- Normalize 后的 `document.testcases`：唯一 Canonical TC Order；`testcase.source_refs`：TC Evidence 权威来源。

Reference：TC 的 `requirement_fact_refs`/`scenario_refs`、Dimension/Scenario/Entry 的 Fact refs 只建立 Coverage，不复制或修改 Contract。

Derived：`testcase_id`、`ordered_outline`、Evidence 哈希、Generation Report 和正式产物均由 Normalize/Build 运行时生成；Agent 不同时维护第二份权威状态。

Legacy compatibility 只位于 BuildDocument Normalize/Core Contract 边界：缺 `dimension_scope` 时仅从已有 primary dimensions 派生安全 Scope；缺 Scenario/Requirement Contract 时禁用对应强校验，不从 TC、Profile 或全文猜业务语义，也不引入版本迁移框架。

## Validator 与 Issue Taxonomy

- `qa_core.validation`：BuildDocument shape、Requirement/Dimension/Entry/Scenario Coverage、Evidence、Canonical Order。
- `qa_validation`：渲染后的 Markdown/XMind 层级和文本质量，包括 UI Literal、入口压缩、模糊断言及重复场景。
- repository validation：README、版本、规则引用、CI 和发布治理。

Business Blocking 仅为 `UNRESOLVED_BLOCKING`。其余均为 Technical：

- Document/Contract：`NO_TESTCASE`、`INVALID_PRIMARY_DIMENSION`、`TC_SEQUENCE_INVALID`、`TC_CANONICAL_ORDER_MISMATCH`、`FORBIDDEN_FIXED_LABEL`。
- Evidence：`REQUIREMENT_SOURCE_MISSING`、`SOURCE_TEXT_DECODE_FAILED`、`TC_SOURCE_REF_MISSING`、`TC_SOURCE_INVALID`、`EVIDENCE_SOURCE_MISSING`、`TC_EXCERPT_MISSING`、`TC_EXCERPT_NOT_FOUND`。
- Dimension：`DIMENSION_SCOPE_INVALID`、`DIMENSION_SCOPE_INCOMPLETE`、`EXCLUDED_DIMENSION_HAS_TESTCASE`、`TESTCASE_OUTSIDE_DIMENSION_SCOPE`。
- Entry/Executable：`ENTRY_BRANCH_NOT_EXECUTABLE`、`NON_EXECUTABLE_STEP`、`UNOBSERVABLE_EXPECTED`。
- Scenario：`SCENARIO_CONTRACT_INVALID`、`REQUIRED_SCENARIO_NOT_COVERED`、`REQUIRED_SCENARIO_EXAMPLE_MISSING`、`REQUIRED_SCENARIO_TITLE_NOT_VISIBLE`。
- Requirement Coverage：`REQUIREMENT_FACT_INVALID`、`REQUIREMENT_FACT_SOURCE_INVALID`、`REQUIREMENT_FACT_INVENTORY_MISMATCH`、`UNKNOWN_REQUIREMENT_FACT_REF`、`REQUIREMENT_FACT_NOT_PLANNED`、`REQUIREMENT_FACT_NOT_COVERED`。NOT_PLANNED 表示 Fact 未进入 Scope/Entry/Scenario Planning；NOT_COVERED 表示 required direct-coverage Fact 未进入最终 TC。
- Markdown/Runtime：`MARKDOWN_VALIDATION_FAILED`、`LINT_REQUEST_FAILED`、`BUILD_FAILED`、`CLI_REQUEST_FAILED`。

稳定 Issue Code 不为统一前缀而重命名或合并；同一上游 Fact shape/source/inventory 根因先报告根因并抑制其派生 Coverage 噪音。

## Architecture Invariants

1. Requirement Facts 不从 TC 反推，Profile 不生成 Facts 或单独决定 Dimension Scope。
2. Scenario Contract 不等于 Requirement Fact；Entry Scope 不等于 Execution Scope。
3. TC 可以引用多个 Fact，但不得复制完整 Contract。
4. `document.testcases` 是 Canonical Order，`ordered_outline` 和所有产物 TC traversal 必须同序。
5. Lint 与 Build 共用输入准备、Normalize、Core Preflight 和内存 Markdown Validator；Build 可额外发生 XMind、I/O、发布、归档或 Index Runtime 错误。
6. 正式 Build 失败不自动修复重试；Legacy 缺 Contract 时不猜业务语义；最终始终一个 XMind和五个 Local 文件。

## CLI

- Draft Lint：`python scripts/qa.py lint --input <raw-input-dir> --artifact-id <artifact-id>`
- Local：`python scripts/qa.py build --input <raw-input-dir> --output <empty-output-dir>`
- Validate：`python scripts/qa.py validate --input <five-file-dir>`
- Formal：仅显式归档时使用 `python scripts/qa.py archive --input <raw-input-dir> --output <archive-dir> --index <index.md>`

Formal 将来源复制到归档 `evidence/` 并将 Traceability 改写为相对路径；归档副本通过完整校验后才与 Index 一起发布，任一步失败均回滚本次归档且不修改 Index。

默认链不接受 `--engine`。Lint 与 Build 共用 Core Preflight，验证显式 Requirement Facts 的来源、Inventory、Planning/TC refs、Dimension Scope 和 Scenario Contract；它不解析自然语言、不从 TC 反推 Fact、不生成 XMind 或五文件、不修改 Draft。技术错误由 Agent 原地修正唯一 Draft，业务 Blocking 必须确认。Lint PASS 后的正式 Build 事务只执行一次输入读取、草稿加载、规范化、Preflight、Markdown 渲染、XMind 生成、最终校验和发布；正式失败不得自动修复重试，成功或失败均按现有规则清理 `.qa-work`。

## Local 输出

严格为 `requirement-analysis-report.md`、`testcase.xmind.md`、唯一 `testcase.xmind`、`evidence-traceability.md`、`generation-report.md`。XMind 结构只服从 `../core/xmind-structure.md`。
