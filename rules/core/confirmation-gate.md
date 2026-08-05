# 待确认点门禁

每个待确认点必须明确分类为 `blocking`、`nonblocking` 或 `suggested`，未分类即校验失败。用户明确跳过时状态写为 `skipped`，不得把假设升级为 confirmed；仍影响核心预期的跳过项继续阻止生成。

显式 `pre_review` 可复用 Confirmation 表达待确认问题；预审结论返回后停止，不进入测试产物交付链。

## 集中确认

1. 先在内存中完整扫描当前需求，并把全部 pending 点分为 blocking 与 suggested。
2. 存在 blocking 时，在同一条聊天回复中集中提出全部阻断问题，然后停止；确认前不创建 Task、Run、Checkpoint、Requirement/Risk/Testcase、Markdown、XMind、Manifest 或 Index。
3. 用户回答后，使用 `python scripts/qa.py confirm` 一次写入 `user-confirmation.md`，保存原问题、原始回答、规范化结论、时间和 `source_type: user_confirmation`。
4. 新一次 `build` 或 `archive` 显式读取需求原文与确认 Evidence；不自动恢复旧阶段、不自动重试，也不要求用户重发需求。
5. 只有非阻塞类或建议确认类时继续生成已明确的核心用例；未确认部分不得写死预期。

## 状态与证据

| severity | status | 处理 |
| --- | --- | --- |
| blocking | pending | 阻止任何文件生成 |
| blocking | skipped 且影响核心 Fact | 继续阻止生成 |
| blocking | resolved 且证据完整、关联 Fact 已更新 | 可进入预检 |
| nonblocking / suggested | pending | 可继续，报告保留待确认项 |
| 任意 | resolved 但缺少 resolution、Evidence 或 resolved_at | 非法 |
| 任意 | skipped 但缺少 skip_reason 或 decision_evidence | 非法 |

核心 missing Fact 必须关联 blocking Confirmation。resolved Confirmation 的证据必须支撑确定结论，关联核心 Fact 必须同步更新；skipped 不得自动改变 Fact 类别。

P0/P1 的确认状态只由有效 `confirmation_id`、真实用户确认 Evidence 及确认原文是否支持该业务结论判断。Risk/Testcase 未重复保存 Evidence、Requirement Evidence 格式问题、XMind 层级或多入口结构错误可以独立阻断，但不得把已经 resolved 的真实 Confirmation 改回 pending，也不得衍生新的 `CONFIRMATION_MISSING`。

## 分级

- 阻塞类：核心目标、入口、主流程、核心数据口径或公式、核心预期无法确定；证据直接冲突；权限、安全或数据隔离会改变核心验收；缺失信息会产生相反预期。
- 非阻塞类：不影响已明确主链路，只影响局部规则、补充边界或部分预期。
- 建议确认类：主要影响文案、体验、低频边界或补充回归。
