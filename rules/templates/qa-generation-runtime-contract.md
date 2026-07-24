# QA 正式生成最小运行契约

本清单只用于一次正式 Requirement → Risk → Testcase → Bundle 生成。已由任务路由加载的核心业务规则不重复读取；日常生成不读取根 README、tests README、发布检查清单、完整生成 Schema 或历史 testcase。

1. 语义字段只按 `qa-source-models.md` 生成，三个源模型各一次结构化序列化；不得使用文本替换补写源模型。
2. Requirement/Risk/Testcase 是唯一语义来源；禁止读取历史 testcase、创建临时 Python 或生成后 JSON Patch。
3. Risk `business_entries` 必须逐项被关联 TC 的真实 `entry_branches` 或真实 `shared_entry_scope` 覆盖；文本声明不能替代结构化范围。
4. `shared_entry_scope` 只在至少两个 TC 共享同一组不少于六个真实入口，且各 TC 的公共步骤/预期可确定时由构建器生成；固定标题为“适用入口（以下全部TC均需逐项执行）”。
5. 构建器在内存中完成确定性规范化并执行一次 preflight；入口、模型、Markdown 或 Evidence 任一不一致立即停止，正式写入和 `validate_task` 均为 0。
6. preflight 通过后，将输入 Evidence 以 UTF-8 快照到当前 Bundle 的 `evidence/`，模型与 Manifest 只引用快照；外部输入目录不再是运行时依赖。
7. 模型各写一次、Markdown 写入/解析一次，最终 `validate_task` 只执行一次；成功 audit 的 `run_count=1`。
8. `source_model_patch_count=0`、`formal_artifact_patch_count=0`；内存确定性处理只计入 `deterministic_normalization_count`，并记录路径、原因及前后 Hash。
9. Schema 形状和跨模型契约由程序加载并校验；模型不需要反复全文读取 `rules/schemas/*.json`。
10. 发布/规则修改才读取发布说明并运行 `validate_release.py`；日常业务生成不加载全量测试和历史扫描说明。
