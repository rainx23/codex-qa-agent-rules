# Scripts

仓库的离线生成、转换、索引与静态校验工具。

## 目录定位

脚本负责规则契约生成与校验，不连接数据库或执行用户业务 SQL。

## 主要内容

| 路径 | 作用 | 是否手工维护 |
| --- | --- | --- |
| `qa_contracts.py` | Schema 与 Manifest 的可执行契约源 | 是 |
| `qa_artifact_builder.py` | 单一模型源的确定性字段派生、入口覆盖集合校验、报告/XMind Markdown 渲染、Manifest 构建与内存预检内核 | 是 |
| `qa_model_normalizer.py` | 当前语义源模型的安全字段迁移、Evidence 绑定、确定性默认值派生和不可猜测语义阻断 | 是 |
| `qa_preflight_diagnostics.py` | UTF-8 完整预检错误及按产物、错误码、重复路径模式汇总 | 是 |
| `preflight_qa_artifacts.py` | 正式写入前的只读预检入口；输出结构化错误且不调用 `validate_task.py` | 是 |
| `build_qa_artifacts.py` | 唯一一次生成编排器；默认 Local，仅显式 Formal 时追加 Manifest、Index、Evidence、摘要和完整 Audit | 是 |
| `generate_schemas.py` | 生成或检查 Schema | 是 |
| `validate_*.py` | 静态校验门禁 | 是 |
| `validate_models.py` | 一次加载并校验本次实际生成模型、跨模型引用、测试维度评估及可访问证据文件的哈希新鲜度；`--strict` 可提升维度 review warning | 是 |
| `validate_testcase_quality.py` | 校验 XMind Markdown，并按需编排和展示 Testcase Value Assessment 结果 | 是 |
| `validate_testcase_index.py` | 发布/CI 全量校验 passed Manifest，并逐字段核对正式索引的唯一登记 | 是 |
| `validate_formal_artifacts.py` | 扫描全部 passed 正式 Manifest，并统一复验模型、Markdown、Workbook 与索引 | 是 |
| `render_delivery_summary.py` | 从 Manifest 和结构化模型确定性渲染中文聊天交付摘要 | 是 |
| `validate_delivery_summary.py` | 校验摘要固定章节、状态、路径、数量和 Confirmation 一致性，不再次调用摘要渲染器 | 是 |
| `qa_workflow.py` | 管理一次授权、confirmation_only、集中回复回写和自动续跑状态 | 是 |
| `qa_modes.py` | 显式路由 pre_review、知识候选提示和只读 extract_candidate | 是 |
| `render_confirmation_summary.py` | 从最小 Requirement Checkpoint 渲染第一阶段集中确认回复 | 是 |
| `validate_task.py` | 当前任务唯一快速复验入口；Local 不依赖 Manifest，Formal 才校验 Manifest、Index 与归档链 | 是 |
| `validate_release.py` | 统一执行规则修改和版本发布的全量门禁 | 是 |
| `verify_xmind.py` | 对照 Markdown 递归复验 Workbook 完整树，同时保留根节点、TC 数和节点总数摘要 | 是 |

## 使用入口

- 发布前命令见 `docs/codex/rule-validation-checklist.md`。
- `validate_schemas.py` 只校验仓库契约和固定 Fixture，属于发布/CI 门禁；日常业务交付不得执行。`validate_models.py` 仅用于本次真实模型的定向调试，正式链最终由 `validate_task.py` 统一复验。
- `validate_evidence.py` 按物理行闭区间精确比对文本 `excerpt`，只归一换行并移除开头 BOM；`validate_analysis_report.py` 校验主摘要 ID 唯一性，并禁止 passed 正式报告残留草稿用例措辞。
- 可选用法：`python scripts/validate_testcase_quality.py path/to/case_xmind.md --value-assessment path/to/testcase-value-assessment.json`。该 CLI 只负责编排和稳定展示；评分内核、路径/Hash 校验和持久化重算均位于 `qa_contracts.py`。
- Testcase Value Assessment 的 warning 和 suggestion 在阶段一非阻塞；只有 Assessment error 使该命令返回非零退出码。未传参数时不搜索默认 Assessment。
- XMind 校验拒绝 `...`/`……` 截断标记，并对未加括号的混合 `AND/OR` 输出 warning；不设置任何节点长度 error 或 warning。
- 正式产物在发布/CI 中运行 `python scripts/validate_formal_artifacts.py`；单个 Workbook 可使用 `python scripts/verify_xmind.py path/to/case.xmind --markdown path/to/case.xmind.md` 复验。
- 最终聊天交付使用 `python scripts/render_delivery_summary.py --manifest path/to/manifest.json --check`；可选 `--output` 保存副本，独立文件使用 `validate_delivery_summary.py --manifest ... --summary ...` 校验。`--check` 不会再次完整渲染摘要。
- 第一阶段集中确认唯一使用 `python scripts/build_qa_artifacts.py confirmation-only --confirmation-input path/to/minimal-input.json --source-file path/to/requirement.txt --output-dir path/to/output --task-id TASK --run-id RUN`。入口自动保存来源快照并绑定 Evidence，只写一次最小 Checkpoint、校验一次、渲染一次；不得直接调用渲染器拼装前置流程。
- `qa_modes.py` 的 pre_review 与知识候选函数只处理模式边界和结构化结果；候选提示不触发检索或持久化，extract_candidate 也不写入知识库。
- 日常完整生成使用 `python scripts/build_qa_artifacts.py --requirement ... --risk ... --testcase ... --output-dir ... --artifact-id ... --source-id ... --source-file ...`，默认 `--profile local`；多个输入源按相同顺序重复传入 `--source-id` 与 `--source-file`，统一登记到 Source Registry。只有明确归档任务才使用 `--profile formal`（兼容 `--archive`）。Local 不生成 Manifest、Index、Delivery Summary、Evidence Bundle 或 Pipeline Audit。临时内容统一位于 `.qa-work/<task-id>/<run-id>/` 并默认清理，只有 `--keep-workdir` 保留。coverage plan 使用 JSON 数组根节点。

## 正式调用图

`用户提示词 → AGENTS/正式 Skill → build_qa_artifacts.py → qa_model_normalizer.py → qa_artifact_builder.py Ordered Outline → Markdown → md_to_xmind.py → 内存 preflight → validate_task.py → Local 核心发布或 Formal 归档发布`

- `preflight_qa_artifacts.py` 是只读预检入口，复用同一 Normalizer、Builder 和 Outline，不生成第二套产物。
- `qa_artifact_builder.py`、`md_to_xmind.py`、Manifest/Summary Renderer 是正式编排器调用的公共组件，不是可独立拼装正式交付的入口。
- `migrate_*.py` 与历史 Fixture 仅用于显式迁移或兼容测试，不被默认 Skill 或正式 Builder 调用。
- Build Audit 的 `event_counts` 由读取、写入、解析、生成、校验、索引及审计事件在发生位置累加；禁止结束时按预期值回填。
- 来源组合 Hash 统一由 `file_hash_utils.py` 处理：文本换行和 UTF-8 BOM 归一，二进制保持原始字节，规范化相对路径参与组合 Hash。
- 外部工作区的 Manifest 仍从规则仓库读取 `RULE_VERSION`，但来源、证据和正式产物相对路径从 Manifest 所在工作区解析；绝对路径、`..` 和 resolve 后越界仍被拒绝。
- integrated 业务仓库缺少 `rules-repository.json.sql_defaults.author` 时，`validate_repository_mode.py` 输出显式迁移错误；脚本不会自动修改业务配置。

## 维护约束

- 新增、删除或改变脚本命令、输入输出时，更新本 README、检查清单、CI 静态契约和测试。
- 生成脚本不得在校验模式中修改正式业务产物；可选 audit 只能写入用户显式指定的仓库内路径。
- 日常入口不得默认扫描历史 testcase、全部 Manifest、全部 Schema Fixture 或全量单元测试。
- 正式生成不得依赖 `_fix_indices.py`、`tmp_build_models.py`、`fix_hash.py`、`patch_models.py` 或其他一次性 Python 拼接/修补脚本。

版本与完整变更历史统一见 [CHANGELOG.md](../CHANGELOG.md)。
