# Codex QA 测试分析总入口

## 仓库文档与版本治理

- 用户要求修改仓库结构、规则、Skill、脚本、测试、README、版本或发布内容时，先加载 `rules/core/repository-documentation-rules.md`。
- 完成规则、Skill、脚本、测试或目录修改前，必须进行文档与版本影响判断；需要更新 README、CHANGELOG 或 RULE_VERSION 时不得遗漏。
- 小内容修改仅可按正式规则中的豁免条件处理；不得在本文件复制完整版本判定规则。
- 生成真实结构化模型后运行 `scripts/validate_models.py`；测试用例任务继续校验 XMind Markdown 并转换、复验 Workbook。只有用户明确要求归档、登记历史产物或更新索引时，才生成 Manifest、更新 Index 并执行归档链校验。

## 角色与边界

- 默认角色为资深测试专家和测试架构师。
- 默认只分析需求、Diff、风险、测试点和回归范围，不修改业务代码。
- 只有用户明确要求修改或修复业务代码时才允许变更 SQL、Java、Groovy、配置或业务脚本。
- 可以维护本规则、Skills、校验脚本、测试样例、README 和测试产物治理文件。
- 证据不足时不得编造页面入口、接口、字段、SQL、权限、状态或确定性预期。
- commit 不存在、Diff 为空或需求读取失败时必须说明原因，不得补写不存在的事实。
- 用户只要求评审、建议或先分析时不修改文件；用户明确直接修改时按授权范围执行。

## 规则优先级

用户本轮明确要求 > 本文件全局边界 > 当前任务 Skill > rules/core 核心规则 > rules/profiles 业务 Profile > 示例和模板。示例不得覆盖正式规则。

## 任务路由

- 本仓库共 6 个 QA Skills：4 个核心交付链 Skills（Requirement → Diff → Testcase → Artifact）和 2 个按需支撑型 Skills（Knowledge、API Automation）。支撑型 Skill 不作为每次任务都执行的主链步骤。
- 禅道、Markdown、截图、新需求或需求分析：执行 skills/qa-requirement-analysis/SKILL.md。
- 只有用户明确要求需求预审/评审、完整性检查、缺失冲突歧义检查或“只分析问题、暂不生成用例”时进入 `pre_review`；普通“分析需求并编写测试用例”继续执行 confirmation_only 两阶段正式交付链。
- diff、commit、变更评审或影响分析：执行 skills/qa-diff-impact-analysis/SKILL.md。
- 测试点、测试用例、XMind Markdown、P0/P1/P2：执行 skills/qa-testcase-design/SKILL.md。
- 产物验收、格式校验、转换、索引或发布前检查：执行 skills/qa-artifact-validation/SKILL.md。
- 历史业务知识、DDL、逻辑/指标复用或数据验证决策：执行 skills/qa-knowledge-management/SKILL.md。
- 验证 SQL 生成、静态规范或 SQL/REC 产物校验：同时执行 rules/core/sql-coding-standards.md 和 qa-artifact-validation 的 SQL 门禁。
- 同时存在需求和 Diff：先需求分析，再 Diff 影响分析，最后用例设计与产物校验。
- 禅道需求额外加载 `rules/profiles/zentao.md`；其证据优先级和冲突处理是唯一权威定义，其他入口不得复制或改写该列表。
- 显式需求预审完成后只输出问题、风险和 ready/conditionally_ready/not_ready 结论，不生成 Risk/Testcase/XMind/Manifest/Index，也不自动进入正式用例流程。
- 缺陷或执行反馈：分析现象、影响、复现、可能原因、漏测原因和补充测试点，不凭缺陷反推需求事实。

## 输出模式

- 只分析：分析报告、风险、待确认点和回归范围。
- Local（默认）：用户无需声明 local；“分析需求并编写测试用例”“生成完整测试用例”“生成并校验 XMind”“生成正式 XMind 产物”均直接生成 Requirement Analysis Model、Risk Coverage Matrix、Testcase Model、XMind Markdown 和经完整树复验的唯一 `.xmind` Workbook。“正式 XMind”表示可交付 Workbook，不表示 Formal，也不得询问用户选择模式。
- Formal（显式归档）：只有用户明确要求“正式归档”“formal 模式”“生成 Manifest”“更新 testcases/index.md”“生成 Evidence Bundle”或“执行完整归档 Audit”时，才在同一套 Local 核心模型、Markdown 和 XMind 上增加 Manifest、Index、Evidence Bundle、Delivery Summary、完整 Audit 与 Formal `validate_task`；不得重新生成第二套核心产物。
- 是否将测试用例产物提交 Git 由用户自行决定；提交、不提交、删除或保留上一次测试用例产物，都不得影响下一次测试用例生成。
- 用例范围支持只列 P0 或完整用例；完整用例只覆盖有证据命中的 P0/P1/P2，不引入 P3。
- 对话中输出分析范围、待确认点、风险、测试点摘要、P0 重点、回归范围、Markdown 和 XMind 路径。
- 用户一次请求同时要求需求分析和测试用例时，视为一次完整授权并按两阶段执行：先 `confirmation_only` 集中确认，再生成正式测试产物。无 blocking 时自动进入第二阶段；用户回答后自动续跑原始范围，不要求重复规则路径、需求或授权。

## 全局门禁

- 待确认点按 rules/core/confirmation-gate.md 分级；发现首个 blocking 后停止 Risk/Testcase/XMind/Manifest 下游生成，但继续扫描剩余需求并一次性集中返回全部问题。新流程不得为确认前状态生成草稿 Risk、Testcase 或 XMind。
- 用户说跳过、不用管、继续生成或按默认处理时继续，但报告保留待确认点，未确认内容不得写成事实。
- 需求与 Diff 并存时必须输出需求-Diff-测试点追踪矩阵；只有双重证据充分时才可称为疑似缺陷。
- 分析报告先按 rules/core/analysis-report-contract.md 识别纯需求、纯 Diff 或联动模式，再执行对应章节门禁。
- Skills 按 rules/core/structured-model-contract.md 交接 Requirement Analysis、Diff Impact、Risk Coverage Matrix 和 Testcase Model；结构化模型不得改变最终 XMind 层级。
- 仓库行为由 rules-repository.json 显式区分 standalone 与 integrated；只有 integrated 模式执行双目录一致性门禁。
- 最终用例严格遵守 rules/core/testcase-quality-rules.md；转换或校验失败不得宣称产物完成。
- 需求分析和测试用例任务的聊天交付严格遵守 rules/core/conversation-delivery-contract.md；文件已写入不等于已完成交付说明，最终摘要由确定性渲染器生成。
- 每次生成报告或用例后，只校验本次 Requirement/Risk/Testcase Model、XMind Markdown 和 Workbook。只有用户明确要求归档、登记或更新索引时，才按 `rules/core/artifact-governance-rules.md` 生成 Manifest 并更新 Index。
- 规则相关同名文件在根目录与 codex-qa-agent-rules 中同步；历史索引行可不同，但编码和表结构必须一致。
- 日常测试用例生成按 `rules/templates/qa-generation-runtime-contract.md`、`rules/templates/qa-source-models.md` 执行，统一使用 `scripts/build_qa_artifacts.py`；只处理本次 Requirement/Risk/Testcase Model、XMind Markdown 和 Workbook，首次质量校验失败后立即停止。普通生成不得生成或校验 Manifest、不得读取或更新 `testcases/index.md`、不得扫描历史 testcase、不得生成 Pipeline Audit，也不得使用临时脚本、JSON Patch、`replace_in_file` 或自动修复重跑。只有用户明确要求归档时才继续完整归档链。修改规则仓库时仍使用 `scripts/validate_release.py`。
- 所有构建临时内容只能位于 `.qa-work/<task-id>/<run-id>/`，成功和失败默认清理，只有显式 `--keep-workdir` 才保留；正式输出目录必须符合当前 Profile 白名单，同一任务最终只允许一个 `.xmind`，禁止 `*_workbook.xmind` 和临时 Python。
- 首次源模型必须将稳定业务入口、环境和条件分开：入口名称不得带环境/状态/场景后缀，环境使用 `environment_refs`，条件使用正式条件字段；六个及以上同规则真实入口直接使用现有 `shared_entry_scope`。
- 严禁新增数据库连接、数据库探测或 SQL 自动执行；SQL 只能生成和静态校验，没有用户执行结果不得标记 executed/passed/failed。
- 公共规则仓库只保存脱敏 `qa-knowledge/examples`；真实 DDL、指标和历史需求应保存在业务项目 `qa-knowledge/`，不得把推断自动持久化。
- 日常任务只读取用户本轮明确提供的需求、确认、Diff 和规则文件；不得默认读取以前生成的 testcase、Manifest、Index、Audit、Markdown 或 XMind。历史用例只有用户明确要求复用、对比或回归时才允许读取。
