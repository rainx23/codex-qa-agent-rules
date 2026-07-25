# QA 正式生成最小运行契约

本清单只用于一次正式 Requirement → Risk → Testcase → Bundle 生成。已由任务路由加载的核心业务规则不重复读取；日常生成不读取根 README、tests README、发布检查清单、完整生成 Schema 或历史 testcase。

1. 语义字段只按 `qa-source-models.md` 生成，三个源模型各一次结构化序列化；不得使用文本替换补写源模型。
2. Requirement/Risk/Testcase 是唯一语义来源；禁止读取历史 testcase、创建临时 Python 或生成后 JSON Patch。
3. Risk `business_entries` 只保存稳定真实入口，不得拼接环境、设备、状态或条件。交易环境写入 TC `environment_refs`，条件写入 Risk `conditions` 和 TC 正式条件字段；每个入口必须逐项被关联 TC 的真实 `entry_branches` 或真实 `shared_entry_scope` 覆盖。
4. 不少于六个真实入口且公共步骤、预期和条件一致时，首次 Testcase Model 必须使用现有唯一 `shared_entry_scope`，无论该范围适用于一个还是多个 TC；固定标题为“适用入口（以下全部TC均需逐项执行）”。环境不得复制入口，`disposition_reason` 的去重入口数与结构化集合一致，环境数单独声明。
5. 构建器在内存中完成确定性规范化并执行一次 preflight；入口、模型、Markdown 或 Evidence 任一不一致立即停止，正式写入和 `validate_task` 均为 0。同一 `artifact_id` 已有 blocked build audit 时默认直接返回原诊断，不执行第二次 preflight；不得修改模型后自动连续重跑。
6. preflight 通过后，将输入 Evidence 以 UTF-8 快照到当前输出目录的 `evidence/`，模型引用该快照；只有显式归档任务的 Manifest 同样引用该快照。普通测试用例任务不得因未生成 Manifest 而失败。
7. Testcase Model 的 `expected_results` 是唯一权威来源；构建器先生成唯一 Outline，再由该 Outline 输出 Markdown、Workbook 并执行追踪比较。单步骤可保留多条有序预期；不得使用 `zip` 截断、集合排序、拆分、合并或改写断言。
8. 模型各写一次、Markdown 写入一次且只解析一次，最终 `validate_task` 只执行一次；成功 build audit 与 pipeline audit 的 `run_count=1`。
9. `builder_internal_patch_count=0`、兼容统计 `source_model_patch_count=0`、`formal_artifact_patch_count=0`；内存确定性处理只计入 `deterministic_normalization_count`。audit 必须记录三个源模型 Hash、路径和 invocation；人工受控重试仅允许显式使用 `--allow-retry --retry-reason "<原因>"`，且源模型 Hash 必须发生变化。
10. Schema 形状和跨模型契约由程序加载并校验；模型不需要反复全文读取 `rules/schemas/*.json`。
11. 发布/规则修改才读取发布说明并运行 `validate_release.py`；日常业务生成不加载全量测试和历史扫描说明。
