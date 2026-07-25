# QA 单次生成源模型契约

CodeBuddy 与 Codex 在生成源模型前必须读取本文件，不得凭历史产物或模型记忆猜测字段。三个 JSON 只写一次，然后交给 `scripts/build_qa_artifacts.py`。

## 语义字段与确定性字段

模型必须首次正确提供的语义字段包括：Fact 陈述与分类、验收陈述、Risk 的业务对象/条件/数据形态/核心动作/核心断言/业务影响、TC 的真实入口、测试点、步骤和可观察预期。

构建器负责：`schema_version`、分析/风险/TC 稳定编号、Evidence Hash/时间/真实路径/物理行/excerpt、空 Diff/历史缺陷引用、去重键、分支编号、固定共享范围标题、覆盖索引和汇总。只有用户明确要求归档时，构建器才额外负责 Manifest 和归档 Delivery Summary。

## Requirement 源模型

Fact 使用 `fact_id`、`category`、`statement`、`source_type`、`source_reference`、`confidence`、`affects_core_expectation`、`evidence_references`。

Acceptance Criterion 使用 `criterion_id`、`statement`、`fact_ids`、`risk_ids`、`evidence_references`。

首次生成还必须遵守：

- `confirmation_points[]` 每项必须同时提供 `statement`、非空 `fact_ids` 和合法 `status`。
- `test_dimension_assessment` 必须是固定八维数组；每项使用合法 `covered/not_applicable/explicitly_excluded/pending/blocked` 状态，并提供 `fact_ids`、`risk_ids`、`confirmation_ids`、`testcase_ids`、`evidence_references`。排除维度必须有真实 Fact 或 Evidence。
- `condition_matrix_applicability` 必须是包含 `status`、`dimension_ids`、`reason`、`evidence_references` 的对象。
- `scope_dispositions[]` 使用 `scope_item/status/reason/evidence_references`，不得使用旧字段 `disposition` 或单数 `evidence_reference`。
- `risk_directions` 只能是字符串数组。
- 同一 Evidence excerpt 必须能够唯一定位真实物理行；无法唯一定位时提供准确行范围，不复制模糊摘录凑证据。

```json
{
  "workflow_stage": "formal_generation",
  "report_mode": "requirement",
  "source_type": "requirement",
  "source_ids": ["REQ-SAMPLE"],
  "analysis_scope": "明确的业务范围",
  "business_goal": "明确的业务目标",
  "acceptance_basis": "可观察验收依据",
  "facts": [{
    "fact_id": "FACT-DRAFT-1",
    "category": "confirmed",
    "statement": "来源中明确陈述的事实",
    "source_type": "requirement",
    "source_reference": "由构建器按真实文件和物理行规范化",
    "confidence": "high",
    "affects_core_expectation": true,
    "evidence_references": [{
      "source_type": "requirement",
      "storage_type": "file",
      "source_path": "path/to/source.md",
      "snapshot_path": null,
      "source_record_id": "REQ-SAMPLE",
      "line_start": 1,
      "line_end": 1,
      "commit_sha": null,
      "content_hash": null,
      "excerpt": "由构建器从真实物理行重建",
      "captured_at": "2026-07-24 00:00:00",
      "captured_timezone": "Asia/Shanghai",
      "evidence_status": "current"
    }]
  }],
  "confirmation_points": [],
  "risks": [],
  "acceptance_criteria": [{
    "criterion_id": "REQ-POINT-DRAFT-1",
    "statement": "可观察验收结果",
    "fact_ids": ["FACT-DRAFT-1"],
    "risk_ids": ["RISK-DRAFT-1"],
    "evidence_references": []
  }],
  "regression_scope": ["核心回归"],
  "matched_profiles": [],
  "test_dimension_assessment": [
    {"dimension": "功能测试", "status": "covered", "reason": "存在可观察功能断言", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": ["RISK-DRAFT-1"], "confirmation_ids": [], "testcase_ids": ["TC-DRAFT-1"], "evidence_references": []},
    {"dimension": "数据测试", "status": "not_applicable", "reason": "Fact 明确不涉及数据计算", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": [], "confirmation_ids": [], "testcase_ids": [], "evidence_references": []},
    {"dimension": "异常测试", "status": "not_applicable", "reason": "Fact 未定义独立异常规则", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": [], "confirmation_ids": [], "testcase_ids": [], "evidence_references": []},
    {"dimension": "权限测试", "status": "not_applicable", "reason": "Fact 未定义权限差异", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": [], "confirmation_ids": [], "testcase_ids": [], "evidence_references": []},
    {"dimension": "导出测试", "status": "not_applicable", "reason": "Fact 未定义导出对象", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": [], "confirmation_ids": [], "testcase_ids": [], "evidence_references": []},
    {"dimension": "兼容性测试", "status": "not_applicable", "reason": "Fact 未定义兼容范围", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": [], "confirmation_ids": [], "testcase_ids": [], "evidence_references": []},
    {"dimension": "回归测试", "status": "covered", "reason": "验证既有可观察基线", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": ["RISK-DRAFT-1"], "confirmation_ids": [], "testcase_ids": ["TC-DRAFT-1"], "evidence_references": []},
    {"dimension": "SQL验证", "status": "not_applicable", "reason": "Fact 明确不涉及数据层", "fact_ids": ["FACT-DRAFT-1"], "risk_ids": [], "confirmation_ids": [], "testcase_ids": [], "evidence_references": []}
  ],
  "condition_matrix_applicability": {
    "status": "not_required",
    "dimension_ids": [],
    "reason": "不存在两个独立业务条件维度",
    "evidence_references": []
  },
  "scope_dispositions": [],
  "risk_directions": ["校验已确认业务行为未被遗漏"],
  "data_validation_required": "not_required",
  "data_validation_reason": "有证据的原因",
  "recommended_validation_method": "not_applicable",
  "sql_generation_status": "not_required",
  "validation_missing_information": []
}
```

## Risk 源模型

以下业务语义不得由构建器猜测：`risk_level`、`business_object`、`conditions`、`data_shapes`、`core_action`、`core_assertion`、`business_impact`、`disposition_reason`。

`business_entry` 必须属于 `business_entries`。`business_entries` 是 Risk 声明的完整、去重且稳定的真实入口集合，只能填写页面、弹窗、接口或业务操作入口。设备、交易环境、状态和条件不得通过括号或其他后缀拼进入口名称；模拟交易/正式交易写入 TC 的 `environment_refs`，黑灰/非黑灰等业务条件写入 Risk `conditions` 以及 TC `preconditions`/`condition_coverage`。

每个真实入口必须由关联 TC 的 `entry_branches` 或关联 TC 实际引用的 `shared_entry_scope` 覆盖。`disposition_reason` 中的入口数量必须等于去重后的 `business_entries` 数量；环境数量单独写成“`N个入口×M个交易环境`”，不得把组合执行次数称为入口数。范围确认若使用“全部历程入口”等汇总名称，必须同时落成逐项可追踪的 `business_entries`/`shared_entry_scope` 映射，不能用一段无结构文本代替。

```json
{
  "risk_items": [{
    "risk_id": "RISK-DRAFT-1",
    "risk_title": "可诊断风险标题",
    "risk_level": "high",
    "requirement_ids": ["REQ-POINT-DRAFT-1"],
    "fact_ids": ["FACT-DRAFT-1"],
    "change_ids": [],
    "business_entry": "订单列表弹窗",
    "business_entries": ["订单列表弹窗", "订单汇总弹窗"],
    "business_object": "业务对象",
    "conditions": ["黑灰对比", "非黑灰对比"],
    "data_shapes": ["输入或状态形态"],
    "core_action": "核心动作",
    "core_assertion": "可观察断言",
    "business_impact": "high",
    "test_priority": "P1",
    "evidence_state": "已确认",
    "regression_scope": "核心回归",
    "merge_key": "稳定业务语义键",
    "testcase_ids": ["TC-DRAFT-1"],
    "disposition_status": "covered",
    "disposition_reason": "由独立 TC 覆盖全部2个入口×2个交易环境",
    "evidence_references": []
  }]
}
```

## Testcase 源模型

每个 TC 必须提供真实入口或完整两级模块之一。预期必须描述字段、状态、数量、样式值或其他可直接观察结果，禁止只写“正常”“正确”“无异常”“符合预期”。

`expected_results` 是 Markdown 和 Workbook 的唯一数据源，保持数组数量和顺序。单个步骤允许对应多条独立可观察断言；多个步骤时必须与预期一一对应，不得依赖渲染器猜测映射。`common_entry`、`entry_branches[].entry_name`、`shared_entry_scope` 叶子入口及关联 Risk `business_entries` 必须使用完全相同的稳定入口名称。环境统一写入 `environment_refs`，条件写入 `preconditions` 或正式 `condition_coverage`；不得生成“入口（模拟交易）”“黑灰对比场景”一类伪入口。

```json
{
  "root_title": "业务测试主题",
  "cases": [{
    "tc_id": "TC-DRAFT-1",
    "dimension": "功能测试",
    "secondary_dimensions": [],
    "common_entry": "真实业务入口",
    "module_level_1": null,
    "module_level_2": null,
    "test_point": "可独立诊断的测试点",
    "steps": ["在真实入口执行明确动作"],
    "expected_results": ["可观察字段值等于明确期望"],
    "preconditions": ["分别覆盖黑灰对比与非黑灰对比条件"],
    "environment_refs": ["模拟交易", "正式交易"],
    "risk_ids": ["RISK-DRAFT-1"],
    "requirement_ids": ["REQ-POINT-DRAFT-1"],
    "change_ids": [],
    "historical_defect_ids": [],
    "test_priority": "P1",
    "evidence_state": "已确认",
    "regression_scope": "核心回归",
    "deduplication_key": "由构建器按 Risk merge_key 规范化"
  }]
}
```

2 至 5 个真实入口才使用 `entry_branches`；其中每个 `entry_name` 必须回溯到关联 Risk 的 `business_entries`，并由同一 Testcase Model 渲染到 XMind Markdown。`environment_refs` 对该 TC 的每个真实入口同时生效；要求模拟和正式两个环境时两个值都必须存在，不得让一个入口只覆盖模拟、另一个入口只覆盖正式。单入口不得用重复分支凑数量。

至少 6 个真实入口且公共步骤、公共预期和公共条件相同时，首次源模型必须直接使用现有唯一 `shared_entry_scope`；该范围可以服务一个或多个 TC。公共执行语义保留在引用范围的 TC 中，范围叶子只保存稳定入口身份及真实分组；环境仍由各 TC 的 `environment_refs` 表达，不得把模拟/正式复制成 12 或更多入口。只有真实入口差异才允许拆出独立结构。构建器可对单一、无歧义且完全相同的六入口以上源分支做确定性折叠，但不得猜测不同步骤或预期的共享语义。

正式构建在预检通过后将源 Evidence 以 UTF-8 快照到 `testcases/<artifact-id>/evidence/`，并在首次序列化前把 Requirement、Risk、Manifest 和审计引用统一改写为 Bundle 内路径。源模型仍需引用真实输入，不能预先伪造快照、Hash、excerpt 或行号。
