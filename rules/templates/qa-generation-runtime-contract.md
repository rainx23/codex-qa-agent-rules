# QA 正式生成最小运行契约

本清单只用于一次正式 Requirement → Risk → Testcase → Bundle 生成。已由任务路由加载的核心业务规则不重复读取；日常生成不读取根 README、tests README、发布检查清单、完整生成 Schema 或历史 testcase。

## Profile 路由

- 默认 `local`，普通生成以及“生成正式 XMind 产物”均不得触发归档或模式询问。
- 只有明确要求“正式归档”“formal 模式”“生成 Manifest”“更新 testcases/index.md”“生成 Evidence Bundle”或“执行完整归档 Audit”才使用 `formal`。
- Formal 只在 Local 核心产物上追加归档产物，不重新生成 Model、Markdown 或第二个 XMind。

1. 语义字段只按 `qa-source-models.md` 生成，三个源模型各一次结构化序列化；不得使用文本替换补写源模型。
2. Requirement/Risk/Testcase 是唯一语义来源；禁止读取历史 testcase、创建临时 Python 或生成后 JSON Patch。
3. Risk `business_entries` 只保存稳定真实入口，不得拼接环境、设备、状态或条件。交易环境写入 TC `environment_refs`，条件写入 Risk `conditions` 和 TC 正式条件字段；每个入口必须逐项被关联 TC 的真实 `entry_branches` 或真实 `shared_entry_scope` 覆盖。
4. 不少于六个真实入口且公共步骤、预期和条件一致时，首次 Testcase Model 必须使用现有唯一 `shared_entry_scope`，无论该范围适用于一个还是多个 TC；固定标题为“适用入口（以下全部TC均需逐项执行）”。环境不得复制入口，`disposition_reason` 的去重入口数与结构化集合一致，环境数单独声明。
5. 构建器在内存中完成确定性规范化并执行一次 preflight；入口、模型、Markdown 或 Evidence 任一不一致立即停止，正式写入和 `validate_task` 均为 0。同一 `artifact_id` 已有 blocked build audit 时默认直接返回原诊断，不执行第二次 preflight；不得修改模型后自动连续重跑。
6. Local 保留本次输入 Evidence 引用但不在输出目录生成 Evidence Bundle；Formal 才将输入 Evidence 以 UTF-8 快照到当前输出目录的 `evidence/` 并让模型与 Manifest 引用快照。普通测试用例任务不得因未生成 Manifest 而失败。
7. Testcase Model 的 `expected_results` 是唯一权威来源；构建器先生成唯一 Outline，再由该 Outline 输出 Markdown、Workbook 并执行追踪比较。单步骤可保留多条有序预期；不得使用 `zip` 截断、集合排序、拆分、合并或改写断言。
8. 模型各写一次、Markdown 写入一次且只解析一次，最终 `validate_task` 只执行一次；成功 build audit 与 pipeline audit 的 `run_count=1`。
9. `builder_internal_patch_count=0`、兼容统计 `source_model_patch_count=0`、`formal_artifact_patch_count=0`；内存确定性处理只计入 `deterministic_normalization_count`。audit 必须记录三个源模型 Hash、路径和 invocation；人工受控重试仅允许显式使用 `--allow-retry --retry-reason "<原因>"`，且源模型 Hash 必须发生变化。
10. Schema 形状和跨模型契约由程序加载并校验；模型不需要反复全文读取 `rules/schemas/*.json`。
11. 发布/规则修改才读取发布说明并运行 `validate_release.py`；日常业务生成不加载全量测试和历史扫描说明。
12. 所有中间文件只能位于 `.qa-work/<task-id>/<run-id>/`，成功和失败默认清理，仅 `--keep-workdir` 保留；输出目录按 Profile 白名单复验，并拒绝临时 Python、重复 `.xmind` 与 `*_workbook.xmind`。
