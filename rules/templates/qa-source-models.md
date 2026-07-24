# QA 单次生成源模型契约

CodeBuddy 与 Codex 在生成源模型前必须读取本文件，不得凭历史产物或模型记忆猜测字段。三个 JSON 只写一次，然后交给 `scripts/build_qa_artifacts.py`。

## 语义字段与确定性字段

模型必须首次正确提供的语义字段包括：Fact 陈述与分类、验收陈述、Risk 的业务对象/条件/数据形态/核心动作/核心断言/业务影响、TC 的真实入口、测试点、步骤和可观察预期。

构建器负责：`schema_version`、分析/风险/TC 稳定编号、Evidence Hash/时间/真实路径/物理行/excerpt、空 Diff/历史缺陷引用、去重键、分支编号、固定共享范围标题、覆盖索引、汇总、Manifest 和 Delivery Summary。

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

`business_entry` 必须属于 `business_entries`。`business_entries` 是 Risk 声明的完整真实入口集合，每个入口必须由关联 TC 的 `entry_branches` 或关联 TC 实际引用的 `shared_entry_scope` 覆盖；`disposition_reason` 中的数量或共享范围文字不能代替结构化覆盖关系。

```json
{
  "risk_items": [{
    "risk_id": "RISK-DRAFT-1",
    "risk_title": "可诊断风险标题",
    "risk_level": "high",
    "requirement_ids": ["REQ-POINT-DRAFT-1"],
    "fact_ids": ["FACT-DRAFT-1"],
    "change_ids": [],
    "business_entry": "真实业务入口",
    "business_entries": ["真实业务入口"],
    "business_object": "业务对象",
    "conditions": ["触发条件"],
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
    "disposition_reason": "由独立 TC 覆盖",
    "evidence_references": []
  }]
}
```

## Testcase 源模型

每个 TC 必须提供真实入口或完整两级模块之一。预期必须描述字段、状态、数量、样式值或其他可直接观察结果，禁止只写“正常”“正确”“无异常”“符合预期”。

`expected_results` 是 Markdown 和 Workbook 的唯一数据源，保持数组数量和顺序。单个步骤允许对应多条独立可观察断言；多个步骤时必须与预期一一对应，不得依赖渲染器猜测映射。入口名称必须与关联 Risk 的 `business_entries` 完全统一。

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

2 至 5 个真实入口才使用 `entry_branches`；其中每个 `entry_name` 必须回溯到关联 Risk 的 `business_entries`，并由同一 Testcase Model 渲染到 XMind Markdown。单入口不得用重复分支凑数量。

至少 6 个真实入口、多个 TC 确实共享完全相同的入口集合与执行规则时，构建器才可从这些源分支派生唯一 `shared_entry_scope`。固定标题由构建器注入；不得因 `disposition_reason` 声称共享范围而虚构入口或范围。

正式构建在预检通过后将源 Evidence 以 UTF-8 快照到 `testcases/<artifact-id>/evidence/`，并在首次序列化前把 Requirement、Risk、Manifest 和审计引用统一改写为 Bundle 内路径。源模型仍需引用真实输入，不能预先伪造快照、Hash、excerpt 或行号。
