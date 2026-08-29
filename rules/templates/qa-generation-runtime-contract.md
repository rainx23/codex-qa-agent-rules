# QA 日常生成最小契约

## 输入

输入目录必须包含 `requirement-source.md`，可包含 `user-confirmation.md` 与用户明确附件。确认必须先应用；真实业务范围、入口、权限、数据口径或可观察结果无法确定时阻断。

新独立生成使用未占用且身份一致的 `<current_input>`、`<current_output>` 与 `<artifact-id>`；不枚举根目录或读取历史同名任务。只有用户明确指定 continuation 时才读取历史 input/output。

## 唯一内部交接

Agent 只在 `<rule_repo>/.qa-work/<artifact-id>/build-draft.json` 写一个用例生成草稿数据（BuildDocument），第一次直接写入，禁止写 workspace 根后 Copy/Move/Search。原始需求明确清单使用 `source_inventory`，需求事实项使用 `requirement_facts`，需求事实清单统计使用 `requirement_fact_inventory`；需要强制具体场景时，`scenario_requirements` 表达必测场景清单。Core 不扫描整份文档，也不自动补清单或事实项；所有内部 Contract 均不形成 XMind 层级，不得创建独立 Requirement Facts、Coverage Map、Scenario 或 Test Data 文件。

本文件是 BuildDocument 唯一运行时格式说明。正常生成不得读取 Fixture、测试代码或 Python 实现反推 Draft 格式；发现字段说明不足时停止并报告 Contract 缺口。

## 用例生成草稿数据（BuildDocument）最小标准骨架

以下是可直接改写的最小 JSON 骨架，不是业务 Fixture。占位文本必须替换为当前需求真实内容：

```json
{
  "requirement": {
    "title": "<需求标题>",
    "summary": "<需求目标>",
    "analysis_sections": [
      {"title": "范围", "content": "<已确认业务范围>"}
    ]
  },
  "blocking_questions": [],
  "source_inventory": {
    "entry": {
      "items": ["<需求明确列出的入口>"],
      "source_refs": [
        {"path": "requirement-source.md", "excerpt": "- <需求明确列出的入口>"}
      ]
    }
  },
  "requirement_facts": [
    {
      "fact_id": "RF-ENTRY-001",
      "type": "entry",
      "title": "<需求明确列出的入口>",
      "status": "required",
      "source_refs": [
        {"path": "requirement-source.md", "excerpt": "- <需求明确列出的入口>"}
      ]
    }
  ],
  "requirement_fact_inventory": {"entry": 1},
  "dimension_scope": [
    {"dimension": "功能测试", "status": "included", "reason": "<当前需求依据>"},
    {"dimension": "数据测试", "status": "not_applicable", "reason": "<当前需求未涉及>"},
    {"dimension": "异常测试", "status": "not_applicable", "reason": "<当前需求未涉及>"},
    {"dimension": "权限测试", "status": "not_applicable", "reason": "<当前需求未涉及>"},
    {"dimension": "非功能测试", "status": "not_applicable", "reason": "<当前需求未涉及>"},
    {"dimension": "回归测试", "status": "not_applicable", "reason": "<当前需求未涉及>"},
    {"dimension": "SQL验证", "status": "not_applicable", "reason": "<无明确数据库验证依据>"}
  ],
  "scenario_requirements": [],
  "testcases": [
    {
      "primary_dimension": "功能测试",
      "business_path": ["<业务模块或执行范围>"],
      "test_point": "<可识别的测试点>",
      "requirement_fact_refs": ["RF-ENTRY-001"],
      "scenario_refs": [],
      "steps": [
        {
          "action": "<可执行动作>",
          "expected_results": ["<可观察且可判断的预期>"]
        }
      ],
      "source_refs": [
        {"path": "requirement-source.md", "excerpt": "<支持本用例的原文摘录>"}
      ]
    }
  ]
}
```

### 已确认的嵌套字段结构

- `requirement.analysis_sections` 可选；存在时必须为 `array<object>`，允许空数组，每项必须包含字符串 `title` 和字符串 `content`：`[{"title":"范围","content":"已确认范围"}]`。
- `requirement.confirmed_scope` 可选；存在时必须为 `string[]`，允许空数组，不得写成逗号拼接字符串：`["模拟交易","正式交易"]`。
- `requirement.shared_entry_scope` 可选；存在时必须为 section 对象数组。section 为 `{"name":string,"groups":array<object>}`；group 为 `{"name":string,"entries":string[],"entry_fact_refs"?:object}`。
- `entry_fact_refs` 可选；存在时必须为“入口名称 → Requirement Fact ID”的字符串对象映射，不是数组：`{"列表-已卖股票弹窗":"RF-ENTRY-001","列表-已买股票弹窗":"RF-ENTRY-002"}`。

最小共享入口示例：

```json
"shared_entry_scope": [
  {
    "name": "列表弹窗",
    "groups": [
      {
        "name": "共享入口",
        "entries": ["列表-已卖股票弹窗", "列表-已买股票弹窗"],
        "entry_fact_refs": {
          "列表-已卖股票弹窗": "RF-ENTRY-001",
          "列表-已买股票弹窗": "RF-ENTRY-002"
        }
      }
    ]
  }
]
```

骨架使用规则：

- `artifact_id` 由 CLI/工作区身份提供，不是 Draft 根字段；`ordered_outline`、`evidence_sources` 和生成计数由运行时派生，不手写。
- `blocking_questions` 非空表示仍有必须先确认的问题，此时停止正常生成，不继续构造正式 Draft、用例或 XMind。
- `source_inventory` 仅在需求存在明确列表时提供；一旦提供，必须使用完整 `{items, source_refs}`。
- `requirement_facts` 为新 Draft 的需求事实项；`fact_id` 由 `requirement_fact_refs`、场景、入口或分类规划引用，Core 不自动补 Fact。
- 一个 execution scope item 和一个 execution scope Fact 只表达一个业务执行范围。用户语义已明确同一行包含多个有限范围时，Agent 必须在 Evidence Freeze 前先整理为独立 Evidence 项、Inventory items 和 Facts；Core 只拒绝含“、”的复合 execution scope Fact，不自动拆分或创建 Fact。
- `dimension_scope` 必须完整包含固定 7 个测试分类，每项只能使用 `included`、`excluded` 或 `not_applicable` 并给出当前需求依据。
- 有必测场景时，`scenario_requirements` 项包含 `scenario_id`、`title`、`example`、`source_refs` 和 `requirement_fact_refs`；对应 testcase 用 `scenario_refs` 引用。
- 无分支入口时 testcase 使用 `steps`。2～5 个入口时改用 `entry_branches`，每个分支含 `name`、`requirement_fact_refs` 和自己的 `steps`；同一 testcase 不同时使用直连 `steps` 与 `entry_branches`。
- 6 个以上且全部用例共用的入口放在 `requirement.shared_entry_scope`，group 使用 `entries` 与 `entry_fact_refs`；不得再为同一范围创建入口分支。
- 每个 testcase 只有一个 `primary_dimension`，但可通过 `requirement_fact_refs` 覆盖多个需求事实项。
- SQL验证只有在当前需求依据明确支持数据库校验且 SQL 所需事实完整时才可 `included`，不得凭“指标/统计/数据”等词推断。

Markdown、TXT、JSON、YAML、CSV、SQL、LOG 等文本来源参与严格摘录校验。图片、PDF、Office、XMind、ZIP 与未知扩展名只保留为附件和哈希来源，不解析正文，也不能单独满足逐 TC Evidence。

## 内部数据契约（Contract）映射

Authoritative：

- `source_inventory`：原始需求明确清单；只记录需求依据中明确列出的入口、字段、场景和执行范围。一旦存在，每种类型必须包含非空 `items` 和有效非空 `source_refs`；旧字符串数组仍是 `REQUIREMENT_FACT_INVALID`。
- `requirement_facts`：需求事实项；`requirement_fact_inventory`：需求事实清单统计。
- `blocking_questions`：必须先确认的问题；未解决时停止正式生成。
- `dimension_scope`：测试分类范围，固定记录 7 个分类的 included/excluded/not_applicable 状态。
- `scenario_requirements`：必测场景清单（Scenario Contract）的真实数据字段。
- `entry_branches` / `shared_entry_scope`：真实执行入口结构。
- Normalize 后的 `document.testcases`：唯一 Canonical TC Order；`testcase.source_refs`：TC Evidence 权威来源。

Reference：TC 的 `requirement_fact_refs`/`scenario_refs`、Dimension/Scenario/Entry 的 Fact refs 只建立 Coverage，不复制或修改 Contract。

Derived：`testcase_id`、`ordered_outline`、Evidence 哈希、Generation Report 和正式产物均由 Normalize/Build 运行时生成；Agent 不同时维护第二份权威状态。

Legacy compatibility 只位于 BuildDocument Normalize/Core Contract 边界：缺 `dimension_scope` 时仅从已有 primary dimensions 派生安全 Scope；缺 Scenario/Requirement Contract 时禁用对应强校验，不从 TC、Profile 或全文猜业务语义，也不引入版本迁移框架。

## 检查器（Validator）与错误码

- `qa_core.validation`：检查用例生成草稿数据、需求覆盖、需求依据和固定顺序。
- `qa_validation`：渲染后的 Markdown/XMind 层级和文本质量，包括 UI Literal、入口压缩、模糊断言及重复场景。
- repository validation：README、版本、规则引用、CI 和发布治理。

必须先确认的业务问题仅为 `UNRESOLVED_BLOCKING`；它表示信息不足，继续生成会产生猜测。其余均为 Agent 可修正的技术校验错误：

- Document/Contract：`NO_TESTCASE`、`INVALID_PRIMARY_DIMENSION`、`TC_SEQUENCE_INVALID`、`TC_CANONICAL_ORDER_MISMATCH`、`FORBIDDEN_FIXED_LABEL`。
- Evidence：`REQUIREMENT_SOURCE_MISSING`、`SOURCE_TEXT_DECODE_FAILED`、`TC_SOURCE_REF_MISSING`、`TC_SOURCE_INVALID`、`EVIDENCE_SOURCE_MISSING`、`TC_EXCERPT_MISSING`、`TC_EXCERPT_NOT_FOUND`。
- Dimension：`DIMENSION_SCOPE_INVALID`、`DIMENSION_SCOPE_INCOMPLETE`、`EXCLUDED_DIMENSION_HAS_TESTCASE`、`TESTCASE_OUTSIDE_DIMENSION_SCOPE`。
- Entry/Executable：`ENTRY_BRANCH_NOT_EXECUTABLE`、`NON_EXECUTABLE_STEP`、`UNOBSERVABLE_EXPECTED`。
- Scenario：`SCENARIO_CONTRACT_INVALID`、`REQUIRED_SCENARIO_NOT_COVERED`、`REQUIRED_SCENARIO_EXAMPLE_MISSING`、`REQUIRED_SCENARIO_TITLE_NOT_VISIBLE`。
- 需求覆盖：`REQUIREMENT_FACT_INVALID`、`REQUIREMENT_FACT_SOURCE_INVALID`、`SOURCE_INVENTORY_MISSING`、`REQUIREMENT_FACT_MISSING`、`REQUIREMENT_FACT_INVENTORY_MISMATCH`、`UNKNOWN_REQUIREMENT_FACT_REF`、`REQUIREMENT_FACT_NOT_PLANNED`、`REQUIREMENT_FACT_NOT_COVERED`。`SOURCE_INVENTORY_MISSING` 表示需求依据明列的项目未进入原始需求明确清单；`REQUIREMENT_FACT_MISSING` 表示明确清单项目未进入需求事实项；NOT_PLANNED 表示事实项未进入范围/入口/场景规划；NOT_COVERED 表示 required 事实项未进入最终用例。
- Markdown/Runtime：`MARKDOWN_VALIDATION_FAILED`、`LINT_REQUEST_FAILED`、`BUILD_FAILED`、`CLI_REQUEST_FAILED`。

稳定 Issue Code 不为统一前缀而重命名或合并；同一上游 Fact shape/source/inventory 根因先报告根因并抑制其派生 Coverage 噪音。

Evidence excerpt mismatch 的 Normal 修复路径只有“当前 Evidence + 当前 Draft `source_refs` → 修 Draft”；不得做字符编码调试、创建临时 Python 或读取实现。

## 架构不变量（Architecture Invariants）

1. Requirement Facts 不从 TC 反推，Profile 不生成 Facts 或单独决定 Dimension Scope。
2. Source Inventory 只核对 Agent 指定 excerpt 中的两种显式列表，不扫描其他列表、不承载业务解释、不自动补 Inventory/Fact，也不接受 RiskModel 扩展来源。
3. Scenario Contract 不等于 Requirement Fact；Entry Scope 不等于 Execution Scope。
4. TC 可以引用多个 Fact，但不得复制完整 Contract。
5. `document.testcases` 是 Canonical Order，`ordered_outline` 和所有产物 TC traversal 必须同序。
6. Lint 与 Build 共用输入准备、Normalize、Core Preflight 和内存 Markdown Validator；Build 可额外发生 XMind、I/O、发布、归档或 Index Runtime 错误。
7. 正式 Build 失败不自动修复重试；Legacy 缺 Contract 时不猜业务语义；最终始终一个 XMind和五个 Local 文件。

## 正常生成唯一命令模板

- Confirm（最多一次）：`python <rule_repo>/scripts/qa.py confirm --output <current_input>/user-confirmation.md --record-file <current_input>/_confirm-records.json`
- Lint（最多三次）：`python <rule_repo>/scripts/qa.py lint --input <current_input> --artifact-id <artifact-id>`
- Build（一次）：`python <rule_repo>/scripts/qa.py build --input <current_input> --output <current_output> --artifact-id <artifact-id>`
- Validate（一次）：`python <rule_repo>/scripts/qa.py validate --input <current_output>`
- Formal：仅显式归档时使用现有 Archive 命令。

Confirm 成功后 Agent 删除 record-file；CLI 不消费它且禁止覆盖已有 `user-confirmation.md`。正常生成禁止对 qa.py、confirm、lint、build 或 validate 执行任何 `--help`；参数疑问停止并报告 Contract 缺口，只有用户明确要求 CLI/规则 Debug 才读实现或 help。

Formal 将来源复制到归档 `evidence/` 并将 Traceability 改写为相对路径；归档副本通过完整校验后才与 Index 一起发布，任一步失败均回滚本次归档且不修改 Index。

## 模型无关Normal Generation协议

固定阶段：`Requirement Preflight → Blocking / Confirmation → Generation Planning → BuildDocument Draft → Lint → Build → Validate → END`。Blocking 为 0 时直接进入 Generation Planning；Blocking 大于 0 时停止并等待用户确认。模型只生成Draft，同一Core负责质量门禁；不得按模型名称改变阶段、Contract、Validator或正式产物。

| Action | Normal Budget |
| --- | --- |
| Confirm | 0～1次 |
| Lint | 1～3次；Issue不收敛时提前停止 |
| Build / Validate | 各1次 |
| CLI Help / History Read / Fixture Read / Source Code Read | 各0次 |
| Debug Script / Draft Copy或Move | 各0次 |
| Post-Build Debug / Post-Validate Review | 各0次 |
| Validate PASS | 立即END |

Lint与Build共用Core Preflight；进入正式生成后Evidence冻结，技术错误只修Draft。Build按事务清理Draft是正常生命周期，成功只以CLI exit status、Build结果和五文件判断；返回不足时最多读取一次`generation-report.md`。

## Cross-Model Baseline

| Identity | Reads | Actions | Quality | Observations |
| --- | --- | --- | --- | --- |
| Model / Platform | Preflight Reads / Generation Reads | Confirm / Lint / Build / Validate / CLI Help / History / Fixture / Source / Debug / Post-Build / Post-Validate | Requirement Coverage / Execution Scope / Validate Result | Time / Total Tokens / Input / Output / Reasoning / Cache Hit |

## Local 输出

严格为 `requirement-analysis-report.md`、`testcase.xmind.md`、唯一 `testcase.xmind`、`evidence-traceability.md`、`generation-report.md`。XMind 结构只服从 `../core/xmind-structure.md`。
