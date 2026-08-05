# Codex QA Agent Rules

> 维护者说明：仓库正在验证只依赖原始需求与单一 BuildDocument 草稿的下一代最小核心。该能力尚未切换为正式默认入口；普通用户仍使用现有 `python scripts/qa.py build` 工作流，XMind 结构与 Local 五文件契约均未改变。

## 目录导航

- [Skills](skills/README.md)：按任务类型执行的 QA 工作流。
- [Rules](rules/README.md)：核心规则、业务 Profile 与源模型模板入口。
- [核心规则](rules/core/README.md)：跨场景的正式规则与仓库治理约束。
- [业务 Profiles](rules/profiles/README.md)：按业务场景补充的专项规则。
- [Python 可执行契约](scripts/qa_contracts.py)：唯一正式模型契约来源；JSON Schema 仅在显式导出时临时生成，不提交到仓库。
- [Scripts](scripts/README.md)：离线生成、转换、索引和静态校验工具。
- [Tests](tests/README.md)：规则、脚本和契约的自动化测试。
- [Testcases](testcases/README.md)：可追踪的测试产物与 Manifest。
- [Codex 文档](docs/codex/README.md)：使用说明和发布检查清单。
- [CodeBuddy 适配](.codebuddy/README.md)：CodeBuddy 总入口与原生 Skill 包装层。
- [QA Knowledge](qa-knowledge/README.md)：脱敏、可复用的业务知识示例。
 
## 版本与变更历史

当前版本只读取根目录 [RULE_VERSION](RULE_VERSION)。完整历史统一维护在 [CHANGELOG.md](CHANGELOG.md)；README 不单独维护版本号或复制完整版本历史。

接口自动化当前保留 `content.code=0`、`content.msg=OK` 参数健康检查；健康性断言 ≠ 业务数据断言。本阶段只支持 `assertion_scope=parameter_health`，不自动生成业务响应字段、指标、排序、数据库或跨系统一致性断言。

[![QA Rules Validation](https://github.com/rainx23/codex-qa-agent-rules/actions/workflows/qa-rules-validation.yml/badge.svg)](https://github.com/rainx23/codex-qa-agent-rules/actions/workflows/qa-rules-validation.yml)

`codex-qa-agent-rules` 是一套面向软件测试工作的 Codex QA 规则与 Skills 框架，并通过轻量适配层支持 CodeBuddy。它把需求分析、Diff 影响分析、风险识别、测试用例设计、XMind 产物生成、自动质量校验和测试产物治理串成一条可复用工作流。

当前规则版本以根目录 [RULE_VERSION](RULE_VERSION) 为唯一来源；Python 契约、Manifest、CI 和产物索引都校验该版本，禁止在多个脚本中分别维护版本号。

它支持禅道、Markdown、截图、用户补充规则、Git Diff、Commit、分支和代码上下文，重点解决测试工作中常见的规则遗漏、无证据推断、重复用例、模糊预期、Diff 影响范围不完整和交付格式不统一。

> 这不是业务自动化测试框架，不是单纯的 XMind 转换工具，也不是默认修改业务代码的 Agent。它的本质是：测试分析规则 + QA Skills + 用例设计规范 + XMind 产物生成 + 自动质量校验 + 测试产物治理。

## 你可以得到什么

| 输入 | 能力 | 输出 |
| --- | --- | --- |
| 禅道、Markdown、截图、用户补充 | 需求理解、规则拆解、待确认点和验收基准 | 需求分析报告、风险和回归范围 |
| Commit、Diff、分支、工作区变更 | 变更范围、调用链、需求覆盖和影响分析 | Diff 分析报告、疑似风险和测试点 |
| 已确认需求和风险 | 风险矩阵、去重和最小有效用例集 | 固定格式 XMind Markdown |
| Testcase、Risk、Requirement 和 Evidence | 可复算、可解释的测试用例价值评估 | 可选 Testcase Value Assessment Model、人工审核建议 |
| 报告、Markdown、Workbook、Manifest | 自动校验、转换、复验和版本治理 | `.xmind`、Manifest、`testcases/index.md` |

测试用例价值评估可识别高价值核心用例、回归保留用例、低价值冒烟、诊断不足、疑似重复和高维护成本。该阶段一能力可选且非阻塞，不自动删除、合并或降级用例，也不改变 XMind 结构、Manifest 计数或 Execution Model。

第一次使用建议先阅读本 README，再看 [AGENTS.md](AGENTS.md) 和当前任务对应的 `SKILL.md`。

## 四个正式用户工作流

用户不需要记忆内部模型或复杂 CLI 参数：预审需求使用 [`qa-requirement-review`](skills/qa-requirement-review/SKILL.md)，正式分析使用 [`qa-requirement-analysis`](skills/qa-requirement-analysis/SKILL.md)，生成用例/XMind 使用 [`qa-testcase-design`](skills/qa-testcase-design/SKILL.md)，代码变更测试分析使用 [`qa-code-diff-analysis`](skills/qa-code-diff-analysis/SKILL.md)。

- 提供需求文件、目录、截图或粘贴文本即可开始。存在真正 blocking 时会一次列出全部问题；直接回答后继续，不必维护内部 ID。
- “只分析”不生成 XMind；“分析需求并编写测试用例”按分析后生成顺序执行。
- “分析 Diff”默认输出风险、测试点和回归范围；只有明确要求用例/XMind 时才进入生成工作流。
- Local 成功仍只交付五个文件，XMind 严格使用 [唯一结构契约](rules/core/xmind-structure.md)。
- Codex 与 CodeBuddy 都路由到根目录同一批正式 Skill 和共享规则；`.codebuddy/skills/**` 只是薄包装。

当前三个只读分析命令已经可用；`--draft-file` 由正式 Skill/Agent 在内部准备，普通用户只需提供输入和目标目录：

```bash
python scripts/qa.py review --input path/to/requirement --output path/to/review --draft-file path/to/internal-review-draft.md
python scripts/qa.py analyze --input path/to/requirement --output path/to/analysis --draft-file path/to/internal-analysis-draft.md
python scripts/qa.py diff --repo path/to/repo --base main --head HEAD --output path/to/diff-report --draft-file path/to/internal-diff-draft.md
python scripts/qa.py diff --diff-file path/to/change.patch --output path/to/diff-report --draft-file path/to/internal-diff-draft.md
```

前三个命令只发布 Markdown，不生成 XMind；生成用例仍使用既有 `qa.py build`。

## CodeBuddy 使用

CodeBuddy 使用仓库根目录的 [CODEBUDDY.md](CODEBUDDY.md) 作为显式适配入口，并通过 `@AGENTS.md` 导入 [AGENTS.md](AGENTS.md)。`AGENTS.md` 仍是角色边界、任务路由、规则优先级和全局门禁的唯一权威来源。

CodeBuddy 原生 Skill 包装入口位于 [.codebuddy/skills](.codebuddy/skills/)。包装文件仅负责引用根目录 `skills/*/SKILL.md`，不复制正式工作流、核心规则、业务 Profile、Python 契约或校验脚本。

日常优化仍只维护根目录的 `AGENTS.md`、`skills/`、`rules/`、`scripts/` 和 `tests/`。只有新增、删除、重命名 Skill，或者明显调整 Skill 触发场景时，才需要同步维护 `.codebuddy/skills/` 中对应的包装入口。

## 适用场景

- 禅道、Markdown、文本需求和截图辅助分析。
- 单 Commit、Commit 范围、分支、工作区及暂存区 Diff 分析。
- 需求与代码 Diff 联动验收、公共逻辑和调用链影响分析。
- 测试点、最小有效用例集和 XMind 测试用例设计。
- P0/P1/P2 风险、证据状态和分层回归范围分析。
- Web、API、SQL 数据、金融交易、权限安全、导出和非功能需求。
- 分析报告、XMind Markdown、Workbook、Manifest 和历史索引验收。

## 不适用场景

- 默认不修改 SQL、Java、Groovy、前端、接口或其他业务实现。
- 不代替产品、业务和开发进行最终需求确认。
- 不在证据不足时虚构接口、字段、页面、权限、SQL 或业务预期。
- Evidence 必须精确落到支撑结论的行号；Acceptance/Risk/TC 沿关联 Fact 派生，字段存在不能替代业务行为证据。
- 不自动执行页面、接口、性能或压测任务。
- 不等同于 Playwright、Selenium、JMeter 等自动化执行框架。
- 不保证仅凭截图即可还原完整业务规则。

## 整体架构

```mermaid
flowchart TD
    I["用户输入<br/>禅道 / Markdown / 截图<br/>Git Diff / Commit / 分支<br/>用户补充规则"] --> A["AGENTS.md<br/>任务识别、边界和 Skill 路由"]
    A --> S["QA Skills<br/>需求分析 / Diff 影响 / 用例设计 / 产物校验"]
    S --> R["规则层<br/>rules/core 通用规则<br/>rules/profiles 业务专项"]
    R --> O["测试产物<br/>分析报告 / XMind Markdown / .xmind<br/>Manifest / testcases/index.md"]
    O --> V["Scripts + Tests<br/>校验、转换、索引和规则回归"]
    V --> G{"全部必需校验通过？"}
    G -- "是" --> D["完整交付"]
    G -- "否" --> F["阻止完成声明并返回失败原因"]
```

规则优先级为：用户本轮明确要求 > [AGENTS.md](AGENTS.md) 全局边界 > 当前任务 Skill > [核心规则](rules/core/) > [业务 Profile](rules/profiles/) > 示例和模板。示例不能覆盖正式规则。

## 核心框架组成

### 1. 总入口：AGENTS.md

- **是什么**：Codex 进入项目后读取的总规则入口。
- **负责**：角色边界、任务路由、输出模式、全局门禁和规则优先级。
- **不负责**：保存每种任务的详细执行正文。
- **何时使用**：每次在本项目执行需求、Diff、用例或产物任务时。
- **主要文件**：[AGENTS.md](AGENTS.md)。

### 2. 工作流能力：Skills

- **是什么**：7 个可独立发现、可组合执行的 QA Skills，其中 4 个是正式用户工作流，1 个内部支撑，2 个可选能力。
- **负责**：规定每类任务需要读取哪些规则、执行哪些步骤、输出什么结果。
- **不负责**：复制核心规则全文或绕过证据和待确认门禁。
- **何时使用**：用户意图命中需求分析、Diff、用例设计或产物验收时。
- **主要目录**：[skills](skills/)。

### 3. 通用规则：rules/core

- **是什么**：所有通用 QA 规则的唯一正文来源。
- **负责**：证据、报告契约、待确认、追踪、用例质量和产物治理。
- **不负责**：保存某一业务领域的全部检查项。
- **何时使用**：由 Skills 按固定顺序读取。
- **主要目录**：[rules/core](rules/core/)。

### 4. 业务专项规则：rules/profiles

- **是什么**：按需求、Diff 或历史缺陷证据启用的专项风险清单。
- **负责**：补充 Web、API、SQL、金融、权限、非功能和禅道需求特有规则。
- **不负责**：把清单机械展开为大量测试用例。
- **何时使用**：输入证据命中对应业务类型时。
- **主要目录**：[rules/profiles](rules/profiles/)。

### 5. 自动工具：scripts

- **是什么**：基于 Python 标准库的确定性校验、转换和索引工具。
- **负责**：报告、Markdown、Workbook、Manifest、索引、编码和 Skill 契约校验。
- **不负责**：执行真实业务页面、接口或性能测试。
- **何时使用**：生成产物、发布规则或检查历史产物时。
- **主要目录**：[scripts](scripts/)。

### 6. 自动测试：tests

- **是什么**：规则、校验器、转换器和治理脚本的行为回归集。
- **负责**：验证有效样例通过、无效样例失败以及 Golden 输出保持稳定。
- **不负责**：替代业务项目自身的单元测试和自动化测试。
- **何时使用**：修改规则、Skill、脚本或发布新版本前。
- **主要目录**：[tests](tests/)。

### 7. 测试产物：testcases

- **是什么**：分析报告、XMind 用例、Workbook、Manifest 和历史索引的治理入口。
- **负责**：保存可追踪、可版本化的测试分析交付物。
- **不负责**：保存业务实现代码。
- **何时使用**：完整输出或需要管理历史版本时。
- **主要目录**：[testcases](testcases/)。

### 8. 兼容入口：docs/codex

- **是什么**：旧规则路径的兼容入口和发布验收清单。
- **负责**：把旧引用引导到 Skills 与 `rules` 的唯一正文。
- **不负责**：重新复制核心规则全文。
- **何时使用**：旧项目仍引用 `docs/codex`，或执行发布前验收时。
- **主要目录**：[docs/codex](docs/codex/)。

## 7 个 QA Skills：4 个正式工作流与 3 个支撑/可选入口

正式用户入口只有 Requirement Review、Requirement Analysis、Testcase Design 和 Code Diff Analysis。Artifact Validation 是内部支撑；Knowledge 与 API Automation 是可选能力。

| Skill | 触发场景 | 主要职责 | 主要输出 |
| --- | --- | --- | --- |
| [`qa-requirement-review`](skills/qa-requirement-review/SKILL.md) | 预审、冲突、遗漏、待确认点 | 需求事实、集中 blocking、非阻塞风险与 ready 判断 | 预审结论，不生成用例 |
| [`qa-requirement-analysis`](skills/qa-requirement-analysis/SKILL.md) | 正式分析、范围、风险 | 业务及功能/数据/权限/接口/指标影响与回归范围 | 需求分析结果 |
| [`qa-testcase-design`](skills/qa-testcase-design/SKILL.md) | 测试点、测试用例、XMind、P0/P1/P2 | 风险矩阵、去重、最小有效用例集和固定格式输出 | XMind Markdown |
| [`qa-code-diff-analysis`](skills/qa-code-diff-analysis/SKILL.md) | Commit、Diff、PR、环境对比 | 前后端、接口、SQL、配置、上下游风险和回归范围 | Diff 影响分析与测试点 |
| [`qa-artifact-validation`](skills/qa-artifact-validation/SKILL.md) | 校验、转换、发布、索引 | 报告、Markdown、Workbook、Manifest 和索引校验 | 校验结果和最终产物 |
| [`qa-knowledge-management`](skills/qa-knowledge-management/SKILL.md) | 历史知识、DDL、指标、数据验证、SQL/REC | 检索、比较、草稿、确认后持久化和离线校验 | 知识快照、数据验证模型、SQL/REC 计划 |
| [`qa-api-automation`](skills/qa-api-automation/SKILL.md) | 接口自动化分析、新建和维护 | 提取 Groovy/SQL 参数与分支，生成 Excel 和参数文本 | API Automation Model、`.xlsx`、参数文本 |

### Skill 语言约定

Skill 的工作流说明、章节标题、边界和用户可见提示词统一使用中文；`description` 采用“中文场景说明 + 精简英文触发关键词”，以兼顾中文使用体验和英文路由兼容性。Skill 名称、目录名、YAML/JSON 字段、Schema、枚举、固定 ID、命令参数和文件路径属于机器标识，继续保持英文且不得翻译。

职责边界：预审只判断 readiness；需求分析默认不渲染 XMind；Diff Skill 不凭代码行为定义业务预期；用例 Skill 不绕过待确认门禁；产物 Skill 不修改业务规则来让校验通过。

## 核心规则

`rules/core` 中的通用规则只能维护一份，Skills 和兼容文档只引用，不复制完整正文。

| 文件 | 作用 |
| --- | --- |
| [evidence-rules.md](rules/core/evidence-rules.md) | 证据来源、事实分类和禁止编造 |
| [confirmation-gate.md](rules/core/confirmation-gate.md) | 阻塞、非阻塞、建议确认的判断机制 |
| [analysis-report-contract.md](rules/core/analysis-report-contract.md) | 纯需求、纯 Diff、联动分析报告契约 |
| [testcase-quality-rules.md](rules/core/testcase-quality-rules.md) | 用例质量、去重、模糊断言和固定 XMind 格式 |
| [traceability-rules.md](rules/core/traceability-rules.md) | 需求、Diff、风险和测试点追踪 |
| [artifact-governance-rules.md](rules/core/artifact-governance-rules.md) | 报告、XMind、Manifest 和索引治理 |
| [sql-coding-standards.md](rules/core/sql-coding-standards.md) | 验证 SQL 唯一编写规范和安全边界 |
| [structured-model-contract.md](rules/core/structured-model-contract.md) | 4 个核心交付链 Skills 的结构化交接模型、生命周期和可执行契约边界 |
| [conversation-delivery-contract.md](rules/core/conversation-delivery-contract.md) | 聊天框最终交付、Confirmation 摘要、文件用途和 passed/pending/failed 模板 |
| [api-automation-rules.md](rules/core/api-automation-rules.md) | 接口自动化影响、参数化、固定 Excel 和健康校验规则 |

4 个核心交付链 Skills 通过 Requirement Analysis、Diff Impact、Risk Coverage Matrix、Testcase Model 依次交接。Python 契约定义在 [qa_contracts.py](scripts/qa_contracts.py)，是唯一正式来源；JSON Schema 仅通过 `qa_repo.py schema-export` 显式导出到临时目录，不提交到仓库。

自 4.0.0 起不再提供旧 V1 模型到当前模型的自动迁移命令；输入模型必须直接符合当前 Python 契约。

## 业务 Profiles

Profile 是业务类型专项检查清单。只有需求、Diff、代码或历史缺陷命中时才启用，其中的检查项不能机械转换成测试用例。

| Profile | 适用内容 |
| --- | --- |
| [web-ui.md](rules/profiles/web-ui.md) | 查询、列表、字段、个性化配置、弹窗、下钻和导出 |
| [api.md](rules/profiles/api.md) | 接口契约、请求响应、幂等、重试和调用链 |
| [sql-data.md](rules/profiles/sql-data.md) | SQL、关联、聚合、精度、迁移和回填 |
| [finance-trading.md](rules/profiles/finance-trading.md) | 金额、持仓、交易、策略、行情和审计 |
| [permission-security.md](rules/profiles/permission-security.md) | 权限、数据隔离、越权和敏感数据 |
| [nonfunctional.md](rules/profiles/nonfunctional.md) | 并发、一致性、韧性、可观测性和性能 |
| [zentao.md](rules/profiles/zentao.md) | 禅道章节识别、第三部分优先和需求证据层级 |
| [api-automation-groovy-sql.md](rules/profiles/api-automation-groovy-sql.md) | Groovy/SQL 参数和有效分支提取 |

## 从需求到 XMind 的完整工作流

日常使用者只需提供需求、可选用户确认和输出目录，由 Agent 在内存中完成需求、风险和用例语义组织后调用 `python scripts/qa.py build`；无需理解或手工维护展示分组、内部 ID、Evidence 继承字段或 Outline 元数据。Local 成功时始终只交付五个文件，核心文件为 `testcase.xmind`。只有真实业务范围、入口、步骤、预期、权限或口径无法确定时才阻断；可派生展示名称、标点、空格和轻微措辞只记录 Warning。

显式“需求预审/评审、完整性检查、缺失冲突歧义检查”且未要求测试用例/XMind，或明确“只分析问题暂不生成用例”时使用 `pre_review`。它复用 Requirement Analysis、Evidence、Fact 和 Confirmation，只输出预审范围、需求理解、已明确内容、问题清单、待确认、风险影响及 `ready / conditionally_ready / not_ready` 结论；不生成 Risk Matrix、Testcase Model、测试用例、XMind、Manifest、Index、SQL 或 API 自动化产物，结束后也不自动进入正式流程。同时要求“需求评审并生成测试用例/XMind”和普通“分析需求并编写测试用例”均不进入该模式，继续执行下述两阶段链。

用户只需提出普通生成请求。系统按“聊天集中确认、回答后一次正式生成”处理：

1. 读取当前需求，在内存中分析目标、范围、入口、规则、异常与边界。
2. 有真正 blocking 时，在一次聊天回复中集中列出全部问题并停止；确认前不创建文件、不调用 Builder。
3. 用户一次回答多个问题；系统将原问题、用户原文和规范化结论一次保存为 `user-confirmation.md`，无需任务标识、运行标识或续跑命令。
4. 正式 Builder 一次读取原始需求和用户确认两个真实来源，生成 Requirement、Risk、Testcase、Ordered Outline、Markdown 和唯一 XMind。
5. 同一次运行完成一次 Preflight、XMind 最终校验、Evidence Traceability 与 Generation Report；首次失败立即停止，不修改模型或自动重试。
6. 默认 Local 只交付需求分析报告、XMind Markdown、唯一 XMind、Evidence Traceability 和 Generation Report；显式 Formal 才追加 Manifest、Index 和归档产物。

追踪关系必须来自正式 Markdown 表格行，TC 仅出现在普通正文、使用 `TC001-TC010` 范围或缺少风险/证据的文本，都不视为已建立追踪。

```mermaid
flowchart TD
    A["读取并分析当前需求"] --> B{"存在 blocking Confirmation？"}
    B -- "是" --> C["聊天中集中提问并停止"]
    C --> D["用户回答"]
    D --> E["保存 user-confirmation.md Evidence"]
    B -- "否" --> F["一次正式 Builder"]
    E --> F
    F --> G["Requirement、Risk、Testcase 与一次 Preflight"]
    G --> H["Markdown、唯一 XMind 与最终校验"]
    H --> I["Traceability 与 Generation Report"]
```

只有阻塞类问题暂停最终用例；非阻塞类和建议确认类可以继续已明确部分。用户跳过的问题仍需保留，假设不能升级为事实。用户回答后从当前真实来源执行一次新的普通正式生成，不依赖历史状态机。

## 快速校验与发布校验

- 日常完整生成：只加载 [精简运行契约](rules/templates/qa-generation-runtime-contract.md)，再运行 `python scripts/qa.py build --requirement <requirement.json> --risk <risk.json> --testcase <testcase.json> --source-file <requirement-source> [--source-file <user-confirmation.md>]`。`build` 固定为 Local 并只交付五项文件；明确要求仓库 Formal 归档时改用 `python scripts/qa.py archive ...`，不再使用 profile 参数或自然语言模式推断。
- 框架稳定性验证：运行 `python scripts/qa.py regression`，在隔离临时目录连续执行固定真实需求基准，不修改 `qa-output`、Index 或业务输入。
- 规则或版本发布：修改 rules、skills、scripts、tests、RULE_VERSION、CHANGELOG 或 CI 时运行 `python scripts/qa_repo.py release`。该入口保留全量单元测试、全部正式历史产物、内存契约、Skill、版本、仓库文档、知识库、CI 和跨平台相关门禁。

## 分析报告模式

正式章节契约见 [analysis-report-contract.md](rules/core/analysis-report-contract.md)。报告可写明 `报告模式`，也可由校验器兼容自动识别。

| 模式 | 典型输入 | 必需章节 | 不强制内容 |
| --- | --- | --- | --- |
| 纯需求 `requirement` | 禅道、Markdown、截图、粘贴需求 | 本次分析范围、需求理解、规则拆解、证据来源、待确认点、风险点、测试点摘要、回归范围 | 疑似缺陷、追踪矩阵 |
| 纯 Diff `diff` | Commit、范围、分支、工作区或暂存区 | 本次分析范围、Commit/Diff 对比范围、Diff 涉及文件、核心改动点、证据来源、待确认点、疑似风险点、疑似缺陷、测试点摘要、回归范围 | 无需求基准时不要求追踪矩阵 |
| 联动 `combined` | 需求和 Diff 同时存在 | 本次分析范围、需求理解、Diff 理解、证据来源、待确认点、风险点、疑似缺陷、测试点摘要、回归范围、追踪矩阵 | 无 |

联动报告先提取需求验收基准，再检查实现是否覆盖、遗漏或偏离需求。只有需求证据和 Diff 证据充分，且记录证据状态和影响时，才称为疑似缺陷。

模式识别顺序：命令行 `--mode` > 报告中的 `报告模式` 字段 > 标准化章节和证据自动识别。标题支持中文数字、阿拉伯数字、括号、顿号、中英文句号和空格编号。

## 禅道需求如何分析

第一部分“需求背景”主要用于理解业务目标、用户痛点和为什么需要改动；第三部分“产品实现方案、规则”通常是页面、字段、条件、数据、排序、状态和验收口径的主要确定性依据。

禅道证据优先级不在 README 重复维护；唯一权威顺序及正式来源冲突处理见 [zentao.md](rules/profiles/zentao.md)。

- 第一部分和第三部分只有普通描述差异时，默认以第三部分验收，不机械阻塞。
- 第三部分可能无法达到第一部分核心目标时，记录“业务目标偏差风险”。
- 第三部分内部出现相反规则、与用户确认冲突或缺失会产生相反预期时，进入冲突事实和阻塞类待确认。
- 没有第三部分时，先查找验收标准或其他明确产品规则；不得假装已读取第三部分。
- 用户明确指定分析第一部分、截图或补充说明时，优先遵守本轮范围，并在报告标明主要依据和未分析范围。

详细规则见 [zentao.md](rules/profiles/zentao.md)。

## 固定 XMind Markdown 格式

有公共入口或公共业务对象：

```text
- 业务根节点
    - 功能测试
        - 公共入口或业务对象
            - TC001
                - 业务测试点
                    - 操作步骤
                        - 预期结果
```

没有公共入口：

```text
- 业务根节点
    - 功能测试
        - TC001
            - 一级业务模块
                - 二级功能点
                    - 操作步骤
                        - 预期结果
```

同一核心规则覆盖多个真实测试入口时仍只保留一个 TC。完整入口为 2 至 5 个时，入口拆成独立平级分支：公共入口结构为 `TC → 测试点 → 具体入口 → 步骤 → 预期`，无公共入口结构为 `TC → 一级业务模块 → 二级功能点 → 具体入口 → 步骤 → 预期`，每个入口都写自己的步骤和预期。完整入口不少于 6 个且步骤、预期完全一致时，根节点下增加唯一的全局适用入口范围，TC 使用公共步骤：

```text
- 业务根节点
    - 适用入口（以下全部TC均需逐项执行）
        - 一级范围
            - 二级范围
                - 具体入口
    - 功能测试
        - 公共入口或业务对象
            - TC001
                - 业务测试点
                    - 公共操作步骤
                        - 公共预期结果
```

全局范围的每个叶子入口都必须独立执行，模拟交易、正式交易等范围必须分别完整展开，禁止使用“上述”“同上”“等入口”、省略号或外部入口清单代替。单入口继续使用原有四层/五层结构，不增加无意义的入口层。入口必须是真实业务名称，不得使用“入口A”“页面1”等占位符；仅当数据来源、权限、条件、预期、异常处理、风险或失败定位不同才拆分为多个 TC。

关键约束：TC 必须严格匹配 `TC` 加三位数字并从 `TC001` 全局连续；缩进固定为 4 个空格；本地文件不使用代码块；相同规则的页面、字段或弹窗优先合并；模糊断言会被拒绝；不得虚构字段、SQL 和页面入口。明确的状态值或状态转换可以包含“正常”，泛化的“页面正常/功能正常”仍会失败。排序属于“功能测试”，不单独建立“排序测试”一级维度。

完整规则见 [testcase-quality-rules.md](rules/core/testcase-quality-rules.md)。当前格式不增加独立“前置条件”或“优先级”层级，前置条件融入入口、测试点或步骤，优先级保留在分析报告和追踪矩阵中；`entry_branches` 只表达 2 至 5 个入口的同一 TC 分支，`shared_entry_scope` 表达不少于 6 个入口的全局执行范围，二者都不增加 TC 计数。

明确列出两个及以上业务条件维度时，Requirement Analysis Model 必须先建立条件矩阵；每个 required combination 由行为型 `condition_coverage` 覆盖。业务条件维度与固定八类测试分类维度分开建模；当前 `RULE_VERSION` 的 passed requirement/combined 正式用例产物必须完整填写 `test_dimension_assessment`，历史旧版本、pending/failed 与无 Requirement 的纯 diff 产物不强制回写。TC 的 `dimension` 决定唯一 XMind 一级节点，`secondary_dimensions` 只用于追踪和统计。配置项存在性不计入行为覆盖。同规则多入口使用不含纯入口名称的 `core_deduplication_key` 合并为一个 TC，并按入口数量选择独立分支或全局适用入口范围。

XMind 节点采用无损语义精简：可删除父节点已表达的背景和说明性套话，并在无歧义时使用 `=`、`≠`、`∈`、`AND`、`OR`、`→`、集合和括号。规则不设置固定字符上限，不因文本较长报错或告警，也不允许截断、省略业务对象、条件、操作或可观察预期；混合 `AND/OR` 时必须用括号明确优先级。

Manifest 的 `validation_status` 与 `sql_status` 独立：测试设计全链完成而 SQL 因 DDL/环境不足被阻塞时使用 `passed + blocked`。来源组合 Hash 对文本统一换行/BOM、对二进制保持原始字节并包含规范化相对路径。passed Manifest 更新索引后使用 `qa_repo.py formal-scan` 扫描全部正式目录，并完整复验 Manifest、模型、Markdown、Workbook 和唯一索引登记。

## 历史业务知识与数据验证

`qa-knowledge-management` 是按需支撑能力，默认正式任务完成后不自动搜索或提取知识。正式测试产物校验通过、Requirement Model 无 blocking/skipped core/unresolved core Fact，且存在明显可复用的 confirmed Fact 或 resolved Confirmation 时，最终回复只提示一次候选数量、必要的简短规则摘要和“是否提取为知识候选？”，此时不执行 search、compare、extract 或 persist。提示仍 pending 时可直接回复“提取/提取这些”；其他上下文中的孤立“提取”不触发知识候选。

只有用户明确要求“提取知识候选”（包括初始任务明确要求完成后提取）才执行 `extract_candidate`。候选只可来自 confirmed Fact、resolved Confirmation、其支撑的验收标准及 current Evidence；不得来自 inferred/missing/conflicting Fact、unresolved/skipped Confirmation、代码推导、临时数据、环境或 pre_review。提取复用现有 search/compare，结果只返回 `status=candidate` 的精简清单，不修改 Requirement/Risk/Testcase/XMind/Manifest；用户明确指定保存候选后才进入现有 persist 流程。

用户可以直接在 Chat/Codex 粘贴一张或多张完整 `create table` DDL，也可以只提供少量字段。`parse_chat_ddl.py` 只做离线识别、拆分、哈希和结构化草稿：完整 DDL 进入 `current.sql`/`metadata.json`，局部字段标记 `schema_scope=partial`，不补齐字段、不覆盖 complete DDL。相同规范化哈希只增加引用；结构变化由 `compare_ddl.py` 输出差异，旧版本移入 history，正式持久化必须经过用户确认。

数据影响结论使用 `required`、`optional`、`not_required`、`blocked`，方式使用 `sql`、`cross_source_reconciliation`、`mixed`、`not_applicable`、`blocked`。新增字段、指标/口径、数据源、过滤、关联、聚合、时间、权限或历史兼容变化默认需要数据验证；纯样式和文案可标记 `not_required`。指标准确性默认必须生成 SQL，因为两个页面可能共享同一错误数据源。只有用户或明确验收文档提供基准入口、对比字段、过滤、时间和容忍度时，才允许 `cross_source_reconciliation`；系统不会根据入口名称或代码自行猜测 B/C 可以对数。

验证 SQL 独立保存并使用 `SQLV001` 等 ID，直接对数方案使用 `REC001` 等 ID，XMind 只引用 ID，不嵌入大段 SQL。SQL 最多到 `generated/reviewed`，没有用户执行结果不得标记 `executed/passed/failed`。唯一 SQL 规范见 [`sql-coding-standards.md`](rules/core/sql-coding-standards.md)，静态检查禁止数据库连接、SQL 执行、DML、危险 DDL 和凭据。

常用命令：

```bash
python scripts/parse_chat_ddl.py pasted.txt -o draft.json
python scripts/compare_ddl.py old.sql new.sql
python scripts/validate_knowledge.py qa-knowledge/examples
python scripts/build_knowledge_index.py qa-knowledge/examples --check
python scripts/search_knowledge.py qa-knowledge/examples --table demo.orders
python scripts/qa_repo.py schema-check
python scripts/validate_sql_style.py path/to/validation_sql.sql --strict
python scripts/validate_sql_artifact.py --artifact path/to/validation-sql-manifest.json --requirement path/to/requirement-analysis.json --risk path/to/risk-coverage-matrix.json --testcase path/to/testcase-model.json --knowledge path/to/qa-knowledge
```

## 测试产物

| 产物 | 用途 |
| --- | --- |
| 分析报告 | 记录需求、Diff、证据、待确认、风险、测试点和回归范围 |
| XMind Markdown | 可审阅、可 Diff、可版本管理的主要用例源文件 |
| `.xmind` Workbook | Markdown 校验通过后生成、可由 XMind 打开的交付文件 |
| 数据验证模型 / SQL / REC 计划 | 独立记录数据验证决策、只读 SQL 和直接对数关系，不嵌入 XMind |
| Manifest | 记录来源哈希、规则版本、时区、待确认/P0 计数、安全路径、状态和版本关系 |
| `testcases/index.md` | 分离管理校验状态、产物关系和旧业务状态；旧行显式标记“未按当前规则校验/未迁移” |

Markdown 是主要用例源文件，`.xmind` 是转换后的交付文件。转换或 Workbook 复验失败时，不能宣称完整产物已经生成。

## 快速开始

### 1. 环境要求

- Python 3.10 或更高版本。
- Codex。
- Git。
- XMind：可选，仅用于人工打开 Workbook。

运行时脚本只使用 Python 标准库，不要求安装额外第三方依赖。

### 2. 克隆并进入仓库

```bash
git clone https://github.com/rainx23/codex-qa-agent-rules.git
cd codex-qa-agent-rules
```

### 3. 执行规则检查

```bash
python scripts/qa_repo.py docs-check
python scripts/qa_repo.py schema-check
python scripts/qa_repo.py ci-check
python -m unittest discover -s tests -v
```

输入是当前 Skills、规则、脚本和 Fixtures；成功时输出 `PASS` 或测试 `OK`；失败表示 Skill 契约、规则行为或 Golden 输出发生回退。

### 4. 校验分析报告

```bash
python scripts/validate_analysis_report.py path/to/requirement_report.md --mode requirement
python scripts/validate_analysis_report.py path/to/diff_report.md --mode diff
python scripts/validate_analysis_report.py path/to/combined_report.md --mode combined
python scripts/validate_analysis_report.py path/to/report.md --mode auto
```

输入是 Markdown 分析报告；成功时输出报告路径和识别模式；失败会列出缺少章节、证据、追踪、疑似缺陷或 P0 映射问题。`auto` 优先读取报告中的显式模式，再按章节结构识别。

如需同时核对报告引用的 TC：

```bash
python scripts/validate_analysis_report.py path/to/report.md --mode combined --xmind-md path/to/case_xmind.md
python scripts/qa.py validate --requirement path/to/requirement-analysis.json \
  --risk path/to/risk-coverage-matrix.json --testcase path/to/testcase-model.json \
  --report path/to/report.md --xmind-markdown path/to/case_xmind.md --xmind path/to/case.xmind
```

### 5. 校验 XMind Markdown

```bash
python scripts/qa.py validate --requirement path/to/requirement-analysis.json \
  --risk path/to/risk-coverage-matrix.json --testcase path/to/testcase-model.json \
  --report path/to/report.md --xmind-markdown path/to/case_xmind.md --xmind path/to/case.xmind
```

输入是用例 Markdown；成功时输出 TC 数；失败表示根节点、维度、层级、编号、断言或去重规则不满足要求。

如需主动校验独立的 Testcase Value Assessment Model，可使用单行命令：

```bash
python scripts/validate_testcase_quality.py tests/fixtures/valid_case_xmind.md --risk-matrix tests/fixtures/models/risk-coverage-matrix.json --testcase-model tests/fixtures/models/testcase-model.json --value-assessment tests/fixtures/value-assessment/testcase-value-assessment-valid.json
```

未传 `--value-assessment` 时不会搜索默认 Assessment；合法 Assessment 的 warning 和 suggestion 不改变退出码，结构、引用、Hash 或持久化重算错误返回非零退出码。评分前会完整校验引用模型和跨模型链接；`insufficient_inputs` 不产生依赖分数的低价值或简化建议。

### 6. 转换为 XMind

```bash
python scripts/md_to_xmind.py path/to/case_xmind.md --strict
```

输入是校验通过且文件名包含 `_xmind` 的 Markdown；成功后生成 `_workbook` `.xmind` 并复验压缩包；失败时不会把不完整 Workbook 宣称为成功。已有目标文件默认不会覆盖。

### 7. 校验 Manifest

```bash
python scripts/validate_manifest.py path/to/manifest.json
```

输入是 Manifest；成功表示字段、计数、路径、状态、版本关系和已完成产物一致；失败时不能更新索引或声明完整交付。

### 8. 更新索引

```bash
python scripts/build_testcase_index.py testcases/index.md path/to/manifest.json
python scripts/validate_testcase_index.py testcases/index.md
python scripts/qa_repo.py formal-scan
```

输入是目标索引和已通过校验的 Manifest；成功后原子写入一条唯一 `artifact_id` 记录；无效 Manifest 会阻止更新。

### 9. 发布前检查

```bash
python -m compileall -q scripts tests
python scripts/qa_repo.py docs-check
python scripts/qa_repo.py schema-check
python scripts/qa_repo.py ci-check
python -m unittest discover -s tests -v
python scripts/validate_manifest.py tests/fixtures/artifacts/manifest-example.json
python scripts/repair_text_encoding.py testcases/index.md --check
```

完整清单见 [rule-validation-checklist.md](docs/codex/rule-validation-checklist.md)。

## Codex 使用示例

Codex 在当前项目中已能读取 `AGENTS.md` 时，直接描述任务即可，不需要重复 Skill 路径、测试维度或校验命令。任务路由、待确认门禁和产物流程由 `AGENTS.md` 与对应 Skill 自动处理。

需求预审：

```text
预审这个禅道需求，优先分析第三部分产品实现方案和规则，只输出问题、风险、待确认点和 ready/conditionally_ready/not_ready 结论，不生成测试用例。
```

分析需求并编写完整测试用例：

```text
分析这个禅道需求并编写完整测试用例，默认以第三部分产品实现方案和规则作为主要验收依据，生成并校验正式 XMind 产物。
```

该请求视为一次完整授权。存在阻塞类待确认点时先集中提问；用户直接回答后自动恢复原任务，不需要再次发送规则路径或“继续生成”。

只分析需求：

```text
分析以下需求，输出需求理解、已确认规则、风险、待确认点和回归范围，本轮不生成测试用例。
```

单 Commit Diff 分析：

```text
分析当前 Commit 与父提交的差异，重点检查接口、SQL、公共逻辑、调用链和已有自动化测试影响。
```

指定 Commit：

```text
分析提交 <commit-sha>，默认与其父提交比较，输出核心变更、测试点、疑似风险和回归范围。
```

Commit 范围分析：

```text
分析 <old-sha>..<new-sha> 的代码差异，输出核心变更、调用链影响、测试点、疑似风险和回归范围。
```

需求与 Diff 联动分析：

```text
结合以下需求和代码 Diff 做联动分析，建立需求-Diff-测试点追踪，输出实现覆盖、遗漏、风险、疑似缺陷和回归范围，本轮不生成最终用例。
```

需求与 Diff 联动并生成完整用例：

```text
结合需求和代码 Diff 完成联动分析，并生成、校验完整测试用例和正式 XMind 产物。
```

只列 P0：

```text
分析以下需求并只生成 P0 核心链路和关键数据风险测试用例。
```

检查已有测试用例：

```text
检查以下测试用例的需求覆盖、风险覆盖、重复项、遗漏场景、模糊预期和回归价值，并给出优化建议。
```

完整交付：

```text
完成需求分析、Diff 影响分析、测试用例设计和产物校验，生成正式分析报告、结构化模型、XMind Markdown、.xmind、Manifest，并更新测试产物索引。
```

# CodeBuddy QA 快捷提示词

## 使用说明

工作区根目录：

`D:\qa-test-workspace`

QA 规则入口：

`rule/codex-qa-agent-rules/AGENTS.md`

以下提示词只保留任务目标和必要参数。测试维度、Skill 路由、待确认门禁、产物格式和校验流程均由 `AGENTS.md` 及对应 Skill 决定，不需要在提示词中重复枚举。

---

## 1. 需求预审

仅检查需求问题，不生成测试用例：

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：预审以下需求，只输出需求理解、缺失冲突、风险、待确认点和就绪结论，暂不生成测试用例。

【粘贴需求或选择需求文件】
```

---

## 2. 分析需求并编写测试用例

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析以下需求并编写完整测试用例，生成并校验正式 XMind 产物。

【粘贴需求或选择需求文件】
```

存在阻塞类待确认点时，CodeBuddy 应先集中提问。直接回答问题即可，不需要再次粘贴规则路径或重复发送“继续生成”。

---

## 3. 只生成 P0 用例

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析以下需求并只生成 P0 核心链路和关键数据风险测试用例。

【粘贴需求或选择需求文件】
```

---

## 4. 分析单个 Commit

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析 <代码目录> 提交 <commit-sha>，默认与其父提交比较，输出变更影响、测试点、疑似风险和回归范围。
```

示例：

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析 backend 提交 abc123，默认与其父提交比较，同时检查 frontend 调用影响。
```

---

## 5. 分析 Commit 范围

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析 <代码目录> 的 <old-sha>..<new-sha>，输出核心变更、调用链影响、测试点、疑似风险和回归范围。
```

---

## 6. 同时分析前后端 Diff

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析前后端代码变更，检查接口、字段、SQL、公共逻辑、调用链和回归影响。

frontend：<old-sha>..<new-sha>
backend：<old-sha>..<new-sha>
```

---

## 7. 需求与 Diff 联动并生成用例

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：完成需求与前后端 Diff 联动分析，建立需求-Diff-测试点追踪，并生成、校验完整测试用例。

需求：
【粘贴需求或选择需求文件】

frontend：<old-sha>..<new-sha>
backend：<old-sha>..<new-sha>
```

存在阻塞类待确认点时先集中提问；问题解除后自动继续原任务。

---

## 8. 只输出测试点

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析以下需求或代码变更，只输出测试点、优先级、变更依据、风险和回归范围，不生成 XMind。

【粘贴需求、Diff 或 Commit】
```

---

## 9. 检查已有测试用例

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：检查以下测试用例的需求覆盖、风险覆盖、重复项、遗漏场景、模糊预期和回归价值，并给出优化建议。

@测试用例文件
```

---

## 10. 校验已有 QA 产物

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：校验以下 QA 产物，发现问题后说明失败原因和修复建议。

@Manifest 或产物目录
```

---

## 最常用的四句话

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：预审以下需求，只分析问题，暂不生成测试用例。【需求】
```

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析以下需求并编写完整测试用例，生成并校验正式 XMind 产物。【需求】
```

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：分析 backend 提交 <sha>，默认与父提交比较，同时检查 frontend 调用影响。
```

```text
按 rule/codex-qa-agent-rules/AGENTS.md 执行：完成需求与前后端 Diff 联动分析，并生成、校验完整测试用例。
```

## 目录结构

```text
codex-qa-agent-rules/
├── AGENTS.md
├── README.md
├── RULE_VERSION
├── CHANGELOG.md
├── rules-repository.json
├── .github/workflows/
├── skills/README.md
├── rules/
│   ├── README.md
│   ├── core/README.md
│   ├── profiles/README.md
│   └── templates/README.md
├── scripts/README.md
├── tests/README.md
├── testcases/README.md
├── docs/codex/README.md
└── qa-knowledge/README.md
```

## 推荐阅读顺序

1. `README.md`：理解用途、架构和使用入口。
2. `AGENTS.md`：了解全局边界和任务路由。
3. 当前任务对应的 `SKILL.md`：了解具体工作流。
4. `rules/core`：查阅通用正式规则。
5. 命中的 `rules/profiles`：查阅专项风险。
6. `scripts`：了解可执行质量门禁。
7. `tests`：了解规则的通过和失败行为。
8. `testcases`：了解产物和版本治理。

不同角色的最短路径：

- 普通使用者：README → AGENTS → 对应 Skill。
- 规则维护者：README → `rules/core` → `rules/profiles` → `tests`。
- 脚本维护者：`scripts` → `tests` → `artifact-governance-rules.md`。

## 如何接入其他项目

### 独立规则仓库模式

本仓库可独立维护，用于规则开发、测试和版本发布，不要求存在嵌套的 `codex-qa-agent-rules` 目录。`rules-repository.json` 必须显式配置 `"mode": "standalone"`，执行命令时以仓库根目录为工作目录。

### 业务项目集成模式

将 `AGENTS.md`、`skills/`、`rules/`、`scripts/`、`docs/codex/` 和对应测试同步到业务项目，或由项目现有机制引用这些目录。本仓库不提供未实现的自动安装器。外层项目的 `rules-repository.json` 必须显式配置 `"mode": "integrated"` 和 `template_path`；校验器会检查镜像资产，不再根据目录是否存在进行模糊跳过。

- 规则默认不得修改业务代码目录。
- 各业务项目可以独立维护历史 `testcases` 和索引行。
- `AGENTS.md`、规则、Skills、脚本和测试应保持版本一致。
- 使用 Manifest 的 `rule_version` 追踪生成产物所使用的规则版本。

当前外层业务项目和模板仓库并存时，同名规则文件必须同步；历史索引内容可以按项目实际产物保留差异。

## 如何扩展框架

新增一级功能目录时必须新增该目录 README；新增复杂二级模块时评估是否需要 README。修改目录职责或主要入口时，必须同步更新受影响目录 README，并按 [仓库目录与版本历史治理规则](rules/core/repository-documentation-rules.md) 判断是否更新根 README、CHANGELOG 和 RULE_VERSION。

### 新增 Profile

1. 在 `rules/profiles` 新增领域文件。
2. 只写领域特有风险，不复制 `rules/core`。
3. 在相关 Skill 中增加按证据命中的路由。
4. 增加有效和无效行为测试。
5. 更新本 README 的 Profile 表格。

### 新增 Skill

1. 创建 `skills/<skill-name>/SKILL.md`。
2. 添加只包含 `name` 和 `description` 的合法 frontmatter。
3. 创建并校验 `agents/openai.yaml`。
4. 引用核心规则，明确输入、执行步骤、输出和禁止事项。
5. 增加 Skill 契约测试并更新 `AGENTS.md` 路由。

### 修改核心规则

- 一条通用规则只维护一份。
- 修改规则时同步修改校验器和行为测试。
- 执行完整发布验收清单。
- 不允许只改文档但保留不一致的脚本行为，也不允许新增脚本却不接入规则和测试。

## 质量门禁

| 校验对象 | 主要校验内容 |
| --- | --- |
| Skill | frontmatter、目录名、引用路径和 Agent 配置 |
| 分析报告 | 报告模式、编号章节、证据、追踪矩阵、疑似缺陷和 P0 映射 |
| XMind Markdown | 单根、固定维度、层级、编号、模糊断言和重复用例 |
| Workbook | 必需 JSON 文件、根节点、TC 数和节点数 |
| Manifest | 必填字段、计数、路径、状态和版本关系 |
| 索引 | UTF-8 编码、`artifact_id` 唯一性和原子更新 |
| 规则仓库 | Python 语法、单元测试、Golden Case、引用和双目录同步 |
| CI | Python 3.10/3.12、内存契约、仓库模式、完整测试和临时 Workbook 转换 |

任何必需校验失败时，都不能宣称产物已经完整生成。

## 聊天框交付说明

- 用户优先使用 `.xmind`、`.xmind.md` 和 `requirement-analysis.md`；聊天摘要会列出完整仓库相对路径、用途和状态。
- Requirement、Risk 和 Testcase JSON 用于结构化追踪和自动校验；Manifest 用于定位全部产物；Index 用于查询历史正式产物及版本关系。
- blocking Confirmation 会直接在聊天框提问；nonblocking 和 suggested 也会在最终摘要中分组展示。没有待确认点时仍明确输出“无”。
- `validation_status` 与 `sql_status` 分开显示，避免把 SQL 未执行误解为测试设计失败。
- 最终摘要由 `scripts/render_delivery_summary.py` 从 Manifest 和模型确定性生成，并由 `scripts/validate_delivery_summary.py` 复验，不依赖自然语言猜测路径、数量或文件用途。

## FAQ

### 1. 这个项目会自动修改业务代码吗？

默认不会。它主要负责需求、Diff、风险、测试点和测试产物分析。只有用户明确要求修改或修复业务代码时，才允许在授权范围内修改。

### 2. 它会自动执行页面、接口、SQL 或性能测试吗？

不会。项目负责分析、用例设计、静态校验和产物治理，不等同于 UI、接口或性能自动化执行框架。SQL 只能生成和静态校验，没有用户提供的执行证据时不得标记为已执行、通过或失败。

### 3. 为什么“分析需求并编写测试用例”没有立即生成 XMind？

该请求会按两阶段执行：先完成需求分析和待确认扫描，再进入正式用例生成。存在阻塞类待确认点时，先集中返回全部问题，确认前不生成 Risk、Testcase、XMind、Manifest 或 Index。

### 4. 回答待确认点后，还需要再次发送“继续生成”吗？

不需要。原始请求已经包含测试用例授权时，阻塞问题解除后应自动恢复原任务，继续生成并校验正式产物。只需直接回答待确认问题。

### 5. “需求预审”和“分析需求并编写测试用例”有什么区别？

“需求预审、只分析问题、暂不生成测试用例”进入 `pre_review`，只输出问题、风险和就绪结论，结束后不会自动生成用例。

“分析需求并编写测试用例”进入正式两阶段交付流程，无阻塞时自动生成用例；有阻塞时确认后自动续跑。

### 6. 为什么不是每个测试维度都会生成测试用例？

规则会扫描适用维度和风险，但只有证据明确命中的内容才生成测试用例。未命中的检查项只记录为不适用、明确排除、待确认或阻塞，不能为了目录完整机械补用例。

### 7. 为什么多个页面、弹窗或正式/模拟入口可能只保留一条 TC？

项目采用最小有效用例集。核心规则、触发条件、数据来源、步骤、预期、权限、异常处理和风险相同时，应合并为一条 TC，并通过独立入口分支或全局适用入口范围表达执行位置。只有影响失败定位的真实差异才拆分。

### 8. 禅道需求是否只分析第三部分？

不是。第一部分用于理解业务背景和目标，第三部分产品实现方案和规则默认作为主要验收依据。用户明确指定其他范围时按用户要求执行；不同部分存在影响核心预期的冲突时列为待确认点。

### 9. 禅道需求没有第三部分怎么办？

继续查找明确的验收标准、产品方案、字段规则、数据口径或用户补充证据。核心目标或预期仍无法确定时，列为阻塞类待确认，不根据名称或当前代码猜测业务规则。

### 10. 单个 Commit 默认怎么比较？

默认与该 Commit 的第一个父提交比较。两个 Commit 或明确提供 `old..new`、`old...new` 时，按用户给出的比较表达式执行。合并提交、浅克隆、空 Diff 或 Commit 不存在时必须明确说明。

### 11. 只有文档、注释、日志文案或格式变化时会生成业务测试用例吗？

不会。只有存在真实业务语义变化和可验证风险时才生成业务测试点或测试用例。纯格式、锁文件、无语义重命名等变更只记录变更结论。

### 12. 为什么有些问题只能标记为风险，不能直接判定为疑似缺陷？

疑似缺陷需要需求事实和代码变更两侧证据同时充分，并建立可追踪关系。只有代码行为、字段名称或低置信度推断时，只能记录风险或待确认点。

### 13. 日常产物校验和规则发布校验有什么区别？

日常业务产物使用：

`python scripts/qa.py validate --manifest <current-manifest> --index testcases/index.md`

修改规则、Skill、Python 契约、脚本、测试、版本、CHANGELOG、目录或 CI 时使用：

`python scripts/qa_repo.py release`

前者只校验当前任务相关产物，后者执行完整仓库发布门禁。

### 14. 为什么 Markdown 和 `.xmind` 都要保留？

Markdown 便于审阅、Diff、版本管理和确定性校验；`.xmind` 用于可视化查看和正式交付。两者还需要通过 Manifest 保持路径、计数和内容一致。

### 15. CodeBuddy 打开的工作区根目录不是规则仓库时怎么使用？

在提示词中显式指定规则入口，例如：

`按 rule/codex-qa-agent-rules/AGENTS.md 执行`

CodeBuddy 应先读取该入口，再根据任务路由加载对应 Skill。需要自动加载时，应在当前工作区根目录维护 CodeBuddy 入口文件或项目级 Skill 包装。
