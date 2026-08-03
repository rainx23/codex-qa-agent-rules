# QA 集中确认最小运行契约

普通“分析需求并编写测试用例”任务的前置阶段只加载本文件。Python 入口负责来源登记、Evidence、Hash、时间、行号、校验和状态计数；提示词不得复制这些实现细节。

## 唯一入口

先从当前原始需求提取最小语义输入，再且仅调用一次：

`python scripts/build_qa_artifacts.py confirmation-only --confirmation-input <json> --source-file <requirement> --output-dir <dir> --task-id <task> --run-id <run>`

语义输入只包含：

- `fact_summary[]`：`statement`、可唯一定位的原文 `excerpt`，多来源时可加 `source_index`；
- `scope[]`：当前需求范围；
- `confirmations[]`：`confirmation_id`、`question`、`severity`、`reason`、`affected_items`、`excerpt`，多来源时可加 `source_index`。

不得手工填写或修补 source_id、source_record_id、content_hash、captured_at、timezone、line_start、line_end 或最终 excerpt。

## 停止条件

入口一次生成最小 Checkpoint、一次校验、一次渲染集中问题。存在 blocking Confirmation 时立即停止等待用户回答，不生成 Risk、Testcase、coverage-plan、Markdown、XMind 或 Formal 产物。校验失败直接报告首个错误；不得修改 Checkpoint、创建修复脚本或用同一 run_id 重跑。

## 读取边界

- 普通前置阶段只加载一个本契约，不得读取完整 Schema、全部 core rules 或全部 Profile。
- 默认禁止扫描历史 testcases、其他 smoke-inputs、无关 qa-knowledge，也不得读取历史产物学习格式。
- 仅当当前需求明确命中某个业务 Profile 时加载对应一个 Profile。
- 用户真实回答且 Confirmation Gate 通过后，才加载正式生成所需的一个运行契约并进入现有 Builder 链。
- 最终聊天回复只给问题、停止状态和必要路径，不回显完整模型或完整校验日志。

## Python 文件门禁

业务运行不得在仓库根目录、`.qa-work/**`、`qa-tasks/**`、`testcases/**` 或 `temp-sources/**` 新增 `.py`。长期 Python 代码只允许位于 `scripts/**` 和 `tests/**`；命中即以 `TEMPORARY_SCRIPT_CREATED` 失败。
