# QA 框架重构第一阶段审计报告

审计日期：2026-08-05  
目标分支：`refactor/qa-framework-v6`  
阶段边界：只盘点、取证、冻结结构和建立基线；未改动生成逻辑、Pipeline、Builder、Validator、Local/Formal 行为或真实任务语义模型。

## 1. 仓库与 Git 基线

审计开始时已经位于目标分支 `refactor/qa-framework-v6`。最近五个提交为：

- `ce526eb fix: normalize testcase entry evidence and preflight flow`
- `7f9ae22 1`
- `4f71a43 refactor!: simplify QA contracts and remove legacy migration`
- `fc26dc2 1`
- `0b9fda8 fix: align local QA build validation profile`

开始审计前工作区已有未提交修改，范围包括入口/Evidence/Preflight、Local 构建、真实回归命令、文档、版本和 Fixture，共 19 个已跟踪文件及 `tests/fixtures/real_regression/`、`tests/test_real_regression.py`。这些修改明显属于本阶段之前的框架修复与真实回归阶段，不属于本次结构盘点。本阶段没有丢弃、覆盖、清理、提交或发布这些修改，也没有修改其中的生成器文件。

稳定分支/历史提交仍保留为回退基线；本阶段没有 reset、restore、clean、commit、push 或创建 PR。

## 2. 四类长期工作流的当前承担者

| 工作流 | 入口与规则 | 模型/脚本 | 当前结论 |
|---|---|---|---|
| 需求预审 | `AGENTS.md`、`skills/qa-requirement-analysis/SKILL.md`、`rules/core/confirmation-gate.md`、`rules/core/evidence-rules.md`、`rules/core/conversation-delivery-contract.md`，禅道追加 `rules/profiles/zentao.md` | `scripts/qa.py confirm`、Requirement 契约与校验 | 已具备事实、冲突/歧义/缺失、blocking 集中确认和非阻塞风险分离；确认前禁止下游产物。 |
| 需求分析 | `skills/qa-requirement-analysis/SKILL.md`、`rules/core/analysis-report-contract.md`、`rules/templates/qa-generation-runtime-contract.md`、命中的单一 Profile | `scripts/qa_contracts.py`、`qa_model_normalizer.py`、`qa_artifact_builder.py`、`qa_pipeline.py`、`qa_validation.py` | 已覆盖业务/功能影响、风险、测试/回归范围、权限、数据和指标建议；模型与报告由同一语义链生成。 |
| 用例设计与 XMind | `skills/qa-testcase-design/SKILL.md`、`skills/qa-artifact-validation/SKILL.md`、`rules/core/testcase-quality-rules.md`、`structured-model-contract.md`、`traceability-rules.md`、`artifact-governance-rules.md` | `scripts/qa.py build/archive/validate`、`qa_artifact_builder.py`、`qa_pipeline.py`、`qa_validation.py`、`md_to_xmind.py` | Local 固定五文件；Formal 复用同一核心后追加归档治理。唯一 Outline 驱动 Markdown 和 Workbook。 |
| 代码 Diff 测试分析 | 当前正式 `skills/qa-code-diff-analysis/SKILL.md`、`rules/core/analysis-report-contract.md`、API/Web UI/Permission/SQL/Finance/Nonfunctional Profiles | Diff Impact 契约和 `qa_pipeline.py` 联动模式；SQL 辅助脚本包括 `compare_ddl.py`、`parse_chat_ddl.py`、`sql_identifier_extractor.py` | 已覆盖 Git Diff、接口、后端、SQL、配置、权限、数据库和上下游影响；需要保留核心分析规则，后续收敛外围模型。 |

## 3. 正式 Markdown/XMind 结构结论

唯一正式说明已冻结到 `rules/core/xmind-structure.md`。核心结论如下：

- `testcase.xmind.md` 使用纯 `- ` 列表及每层 4 空格缩进，不使用 Markdown `#` 标题；一个列表节点一一映射一个 XMind topic。
- 根节点是业务语义中心主题。根下可先出现唯一 6+ 入口共享范围，随后只出现有 TC 的正式测试维度。
- 固定八维及顺序：功能测试、数据测试、异常测试、权限测试、导出测试、兼容性测试、回归测试、SQL验证。
- 主 `dimension` 进入 XMind 且每个 TC 只出现一次；`secondary_dimensions`、八维评估状态和条件矩阵不进入 XMind。
- TC 严格为 `TC###`，从 `TC001` 全局连续；TC topic 只含编号。
- 单入口分组路径：中心主题 → 维度 → 公共入口/业务对象 → TC → 测试点 → 步骤 → 预期。
- 单入口直连路径：中心主题 → 维度 → TC → 一级业务模块 → 二级功能点 → 步骤 → 预期。
- 2–5 入口在测试点或二级功能点下使用平级真实入口分支，各入口独立保留步骤和预期。
- 6+ 相同规则入口使用根下唯一“适用入口（以下全部TC均需逐项执行）→ 一级分组 → 二级分组 → 完整入口叶子”，TC 保持公共步骤/预期结构。
- XMind 不显示固定“前置条件”“操作步骤”“预期结果”“优先级”节点；校验器还明确拒绝标签式“操作步骤：”“预期结果：”等节点。
- 步骤与预期是直接业务文本。每个步骤至少一个预期；一个步骤可以有多个有序预期子节点；不得 `zip` 截断或重排。
- 指标、权限、场景和范围不是新的固定列。权限可作为既有主维度；指标/场景/范围只在真实业务节点、步骤或预期中表达。模型内部的 Evidence、ID、优先级、条件矩阵、价值评分和执行实例不渲染。

## 4. 真实产物与样例取证

本阶段只读检查了三个指定目录，未重新执行构建：

- `D:\qa-test-workspace\qa-inputs\tygb-rename-20260805`：源模型齐全，且当前 `qa-output/local/tygb-rename-20260805` 存在成功 Local 五文件，可用于单入口、字段改名和保持性 Oracle 结构核对。
- `D:\qa-test-workspace\qa-inputs\hover-permission-20260805`：存在需求/Risk/Testcase 语义输入，但当前没有对应成功 `qa-output`；仅用于模型结构取证，不生成新产物。
- `D:\qa-test-workspace\qa-inputs\555497`：存在 Requirement/Risk/Testcase Model 与确认记录，但当前没有对应成功 `qa-output`；仅用于复杂 T0/指标/多入口模型取证，不添加任务特例。

补充基准：

- 简单单入口：`tests/fixtures/valid_case_xmind.md` 与 `tests/golden/xmind_topics_expected.json`。
- 2–5 多入口与 T0：`tests/fixtures/multi_entry_valid_xmind.md`、`multi_entry_topics_expected.json`、`formal_archive/polling-row-sync-20260720`。
- 6+ 共享入口、模拟/正式交易：`tests/test_shared_entry_scope.py` 与 `tests/fixtures/models/testcase-model*.json`。
- 权限联动：`tests/fixtures/formal_archive/clearance-permission-20260718*`。
- 多步骤、多预期：轮询正式归档真实树与 `one_pass_real_style/testcase-tc003-multi-expected-semantic.json`。
- 指标/复杂 T0：指定 `555497` 模型及固定真实回归目录；因无成功输出未将其当作 Workbook 事实来源。

`qa-output/` 被 `.gitignore` 排除，只用于当前结构比对，没有加入版本控制。

## 5. Codex 与 CodeBuddy 适配基线

Codex 的正式入口是 `AGENTS.md`，再路由至 `skills/**` 和 `rules/**`。CodeBuddy 的 `CODEBUDDY.md` 使用 `@AGENTS.md` 导入同一入口；`.codebuddy/skills/**` 当前六个包装与根 `skills/**` 一一对应，名称、描述和目标路径一致，均使用 `${CODEBUDDY_SKILL_DIR}/../../../skills/.../SKILL.md`。

检查结果：

- 正确薄包装：六个现有 `.codebuddy/skills/*/SKILL.md` 全部是薄包装。
- 重复正文：未发现正式工作流正文副本；包装内重复的是统一适配门禁，不构成第二套业务流程。
- 旧路径：未发现。
- 规则漂移：未发现当前名称、描述或目标 Skill 漂移；已有 `test_codebuddy_adapter.py` 自动门禁。
- 缺失入口：正式六个 Skill 均有包装，无缺失。

后续应继续坚持 `skills/**` 和 `rules/**` 为唯一正式来源；CodeBuddy 只做发现、导入和根路径适配。

## 6. 能力分类与重构边界

### A. 新框架必须原样保留

- Confirmation Gate 的集中确认、确认前零下游产物与真实用户回答 Evidence。
- Evidence 真实来源、Source Snapshot、Hash/摘录/反向追踪和反幻觉门禁。
- 固定八维、XMind/Markdown 结构、TC 编号、入口阈值、步骤—多预期映射和完整树一致性。
- Testcase 质量、风险覆盖、可执行步骤、可观察 Oracle、去重和条件组合原则。
- 唯一 Local 五文件；Local 与 Formal 复用同一核心，Formal 只追加归档。
- Markdown 到 XMind 转换、Workbook 校验、输出白名单、唯一 Workbook、原子发布和临时目录清理。
- Git Diff 核心分析、SQL 静态安全、权限/数据/接口/配置/上下游影响分析。
- Codex/CodeBuddy 薄适配和发布校验。

### B. 后续重构后保留

- Requirement Analysis、Risk Coverage、Traceability 和 Generation Report 的业务能力。
- Local/Formal Profile、Regression 固定真实需求基准和阶段审计能力。
- 条件矩阵与入口覆盖定位，但应收敛到最小内部模型，不进入展示树。
- 可执行契约和一次 Preflight/一次 render/一次 validate 的确定性链。

### C. 从新核心链移除、按需保留

- Testcase Value Assessment。
- Knowledge 候选提取与持久化。
- API Automation Excel/参数化链。
- Execution Model/Execution Instances。
- 临时 Schema Export。
- Formal Governance 的全量历史扫描、仓库级 Delivery Summary、Evidence Bundle 和 Audit。
- DDL/SQL 对账专项工具；保留为被 Profile 显式调用的能力，不进入默认用例链。

### D. 第二阶段以后应删除或合并（本阶段未删除）

- Requirement/Risk/Testcase 中仅为多代模型兼容而存在的重复展示字段和多层 ID 映射。
- 独立 Outline 展示契约之外的第二表现层，以及由缺失展示字段引发的晚期阻断。
- 无调用的 Migration/兼容脚本、重复 Builder/Validator/Schema/CLI 包装。
- Normalizer 中非确定性的文案润色或任务专用推断。
- 任务专用 Fixture/规则和针对单个需求 ID 的特例；真实回归只保留最小结构不变量。
- 默认核心链中的 Assessment、Knowledge、Automation、Execution、Schema Export 和 Formal 全量扫描耦合。

删除前必须在第二阶段完成调用图和测试覆盖确认；本报告的分类不是删除授权。

## 7. 建议的目标文件结构（本阶段不创建）

```text
skills/                         # Codex/CodeBuddy 共用正式工作流
rules/
  core/                         # 业务原则与唯一输出契约
  profiles/                     # 按证据命中的专项规则
  templates/                    # 最小生成输入契约
scripts/
  qa.py                         # 唯一用户入口
  qa_core/
    contracts.py                # 最小 canonical models
    preflight.py                # 一次正式预检
    outline.py                  # 唯一 Ordered Outline
    renderers.py                # 报告/追踪/Markdown
    xmind.py                    # Outline 到 Workbook
    validation.py               # 当前产物校验
    profiles.py                 # Local/Formal 路由
  optional/                     # assessment/knowledge/api/execution/formal governance
tests/
  structure/                    # 本次冻结的结构摘要与不变量
  contracts/
  pipeline/
  regression/                   # 少量真实需求结构基准
.codebuddy/skills/              # 仅薄包装
```

## 8. 第二阶段可直接实施的范围

1. 先以本次结构基线为不可变验收门，补齐单入口、直连/分组多入口、6+ 范围、多步骤多预期和 Workbook 同树测试。
2. 画出 `qa.py → pipeline → builder/normalizer/contracts/validation → md_to_xmind` 的真实调用图，标记 Local 必经和 Formal/可选分支。
3. 定义一个最小 canonical Requirement/Risk/Testcase/Outline 边界；删除计划先做字段读写者矩阵，不改输出。
4. 将纯确定性默认值与业务语义分开，保证业务缺失在模型/Preflight 阶段阻断，展示字段不在晚期阻断。
5. 把 Assessment、Knowledge、API Automation、Execution、Schema Export、Formal 全量治理从默认核心编排解耦为显式适配器。
6. 逐步替换内部模块，每一步都运行结构基线、现有单元测试、真实回归和 release 校验；不得同时重写 Pipeline、Builder、Validator。
7. 最后才根据调用图删除确认无调用的旧兼容实现；历史正式产物与稳定分支保持可回退。

明确不在第二阶段首批范围：改变 XMind/Markdown、维度、TC 编号、Local 五文件、Formal 归档语义，或为 `555497` 增加特殊逻辑。

## 9. 本阶段实际修改与验证

本阶段新增：

- `rules/core/xmind-structure.md`：唯一正式结构契约草案。
- `tests/fixtures/xmind_structure_baseline.json`：不含完整自然语言正文的结构摘要。
- `tests/test_xmind_structure_baseline.py`：结构常量、层级、标签和单步骤多预期基线。
- `reports/qa-framework-phase1-audit.md`：本报告。

未修改任何生成逻辑、现有规则含义、真实语义 JSON 或产物。验证结果：

- `python -m compileall -q scripts tests`：通过。
- `python -m unittest discover -s tests -v`：671 项通过，0 失败（136.432 秒）。
- `python scripts/qa_repo.py release`：通过；其内再次运行 671 项测试，0 失败，并报告 `PASS release`。
- `git diff --check`：通过；仅输出既有工作区文件的 LF/CRLF 转换提示，无空白错误。
- 残留检查：没有 `.qa-work`；没有在 `scripts/**`、`tests/**` 之外新增 Python；没有新增语义 JSON 或额外 XMind。

最终仍位于 `refactor/qa-framework-v6`。工作区继续包含审计开始前的 19 个已跟踪修改和真实回归新增文件，以及本阶段新增的上述四项成果；未提交、未 Push、未创建 PR。
