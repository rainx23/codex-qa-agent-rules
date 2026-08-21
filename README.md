# Codex QA Agent Rules

这是面向软件测试工作的 QA 分析、需求覆盖和 XMind 测试用例生成框架，同时支持 Codex 和 CodeBuddy。普通用户直接通过自然语言提供禅道需求、当前聊天、截图、附件、Diff 或补充确认，即可完成正式 QA 工作流；不需要理解或手工维护 JSON、`BuildDocument`、CLI 和内部草稿。

## 当前状态

核心框架已通过真实业务需求 Final Acceptance，当前进入稳定维护状态。默认不再主动增加新的 Scope、Requirement Fact、Scenario、Validator、Builder 或 XMind 层级；后续主要处理真实 Bug、兼容修复和明确的新需求。

- 当前版本以 [RULE_VERSION](RULE_VERSION) 为唯一来源。
- 完整版本历史以 [CHANGELOG.md](CHANGELOG.md) 为准。
- 内部 Contract、Validator 和运行边界以 [QA 日常生成最小契约](rules/templates/qa-generation-runtime-contract.md) 为准，README 不复制内部 Schema。

## 核心能力

| 能力 | 用途 | 主要结果 |
| --- | --- | --- |
| 需求预审 | 找出冲突、遗漏和真正待确认问题 | 预审结果、确认模板 |
| 需求分析 | 保留明确需求事实，分析业务范围、影响、风险和回归 | 需求分析报告 |
| Workflow 规划 | 基于 Skill Metadata 理解 QA 任务并规划后续能力，不执行 Skill | WorkflowPlan |
| 质量风险分析 | 从 RequirementModel 识别通用软件质量风险，不生成或执行测试 | RiskModel |
| 测试设计与需求覆盖 | 规划执行范围、测试维度、真实入口和具体场景，并检查已识别事实是否落入测试 | 内部测试 Draft |
| 测试用例与 XMind | Draft Lint 通过后只执行一次正式 Build，再 Validate | Local 五文件与一个 XMind |
| 代码 Diff 分析 | 根据代码变化输出影响和测试点 | Diff 分析报告 |

## 适用场景

框架适合以下软件测试工作：

- 页面、列表、卡片、弹窗等交互需求。
- 字段、文案、状态和权限需求。
- 指标定义、计算公式和统计口径需求。
- 模拟交易、正式交易和跨入口数据一致性验证。
- 前端、后端、接口、SQL 和配置 Diff 分析。
- 变更风险、测试点和回归范围分析。

当前范围是四个正式 QA 工作流，不包含独立的接口自动化、知识管理、执行实例、用例价值评分、DDL/SQL 工具链、特定需求平台 Profile 或 Schema 导出能力。

## 快速开始

自然语言是普通用户的正式入口。以下提示词 Codex 和 CodeBuddy 通用，日常推荐直接复制：

> 请根据仓库规则 `xxxx\codex-qa-agent-rules`，分析当前需求并编写测试用例，有真正待确认点先集中确认，确认后生成并校验XMind。

“当前需求”可以来自禅道 MCP、当前聊天文字、截图、附件、用户补充、明确提供的本地需求内容或这些来源的组合。Agent 负责整理正式 Evidence，普通用户无需提前创建 `qa-inputs`、`requirement-source.md` 或 `user-confirmation.md`。

## Codex / CodeBuddy 提示词用法

以下提示词 Codex 和 CodeBuddy 通用。两者最终使用同一套正式 Skill 和核心规则；用户不需要指定 Skill、运行 Python CLI 或提前建立需求目录。

### 使用前提

使用 Codex 时，加载链路为 `AGENTS.md → 根正式 Skill → rules`；使用 CodeBuddy 时，加载链路为 `CODEBUDDY.md → .codebuddy/skills 薄包装 → 根正式 Skill → rules`。CodeBuddy 薄包装只负责发现和路径适配，不维护第二套业务规则。

### 推荐提示词清单

| 场景 | 推荐提示词 |
| --- | --- |
| 需求预审 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，预审当前需求，分析需求事实、范围、冲突、遗漏和真正需要确认的问题，暂时不要生成测试用例。 |
| 需求分析 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，分析当前需求的业务范围、功能、页面、数据、接口、权限、指标、风险和回归范围，只输出需求分析结果。 |
| 分析并生成（日常推荐） | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，分析当前需求并编写测试用例，有真正待确认点先集中确认，确认后生成并校验XMind。 |
| 需求明确直接生成 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，根据当前需求编写测试用例并生成XMind，生成后执行正式校验。 |
| MCP 当前禅道需求 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，通过MCP读取当前禅道需求，分析需求并编写测试用例，有真正待确认点先集中确认，确认后生成并校验XMind。 |
| 指定禅道需求 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，通过MCP读取禅道需求&lt;需求ID或名称&gt;，分析需求并编写测试用例，有待确认点先集中确认，确认后生成并校验XMind。 |
| 聊天文字/截图/附件 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，结合我当前对话提供的需求文字、截图和附件分析需求并编写测试用例，有真正待确认点先集中确认，确认后生成并校验XMind。 |
| 禅道+聊天补充 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，通过MCP读取当前禅道需求并结合我在当前对话中的补充内容分析需求并编写测试用例，有冲突或待确认点先集中确认，确认后生成并校验XMind。 |
| 确认后继续 | 以上待确认内容已经确认完成，请根据仓库规则 `xxxx\codex-qa-agent-rules`，结合我的确认继续生成测试用例并校验XMind。 |
| 当前代码 Diff | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，分析当前代码相对于main的Diff，输出变更影响、风险、测试点、待确认逻辑和回归范围，暂时不要生成XMind。 |
| 指定版本 Diff | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，分析&lt;base commit&gt;到&lt;head commit&gt;的代码Diff，输出变更影响、风险、测试点和回归范围。 |
| 需求+Diff 分析 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，结合当前需求和当前代码相对于main的Diff，分析实际业务影响、风险、测试点和回归范围，暂时不要生成XMind。 |
| 需求+Diff 生成 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，结合当前需求和当前代码相对于main的Diff分析并编写测试用例，有真正待确认点先集中确认，确认后生成并校验XMind。 |
| Formal 正式归档 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，分析当前需求并编写测试用例，校验通过后执行Formal正式归档。 |
| 校验已有用例 | 请根据仓库规则 `xxxx\codex-qa-agent-rules`，校验当前已生成的测试用例和XMind，检查结构、Evidence、覆盖范围和正式产物是否符合规则，不重新设计测试用例。 |

“直接生成”不会跳过真正业务 Blocking；存在影响测试结论的问题时，Agent 仍会先集中确认。用户直接在聊天中回答即可，Agent 负责保存确认 Evidence，不要求用户创建 `user-confirmation.md`。

### Local 与 Formal

普通“生成XMind”默认交付 Local。只有用户明确要求 `Formal`、正式归档、归档到正式测试用例库或更新正式 Index，才执行 Archive。

## 需求输入

禅道 MCP、当前聊天文字、截图、附件及用户补充是推荐输入方式，Agent 负责整理进入正式流程所需的文本 Evidence。`qa-inputs` 只是可选的本地文件输入方式，例如：

```text
qa-inputs/<需求名称>/
├── requirement-source.md
└── user-confirmation.md   # 可选
```

`requirement-source.md`：

- 保存原始需求，是正式需求来源。
- 可以包含页面说明、字段、规则、指标、权限和验收内容。
- 应保留足以定位测试目标与预期的原始业务语义。

`user-confirmation.md`：

- 只有存在真正 blocking 问题时才需要。
- 保存用户对待确认问题的回答，作为当前需求的真实 Evidence。
- 已确认问题不得重复询问。

需求目录还可以包含用户明确提供的附件、Diff 报告和必要业务说明。Markdown、TXT、JSON、YAML、CSV、SQL、LOG 等文本来源支持严格原文摘录校验；图片、PDF、Office、XMind、ZIP 等二进制附件只保留路径和哈希，不能单独满足测试用例 Evidence。普通用户不需要提供或维护以下内部内容：

- `requirement-semantic.json`
- `risk-semantic.json`
- `testcase-semantic.json`
- `testcase-model.json`
- `BuildDocument`
- `build-draft.json`
- Schema

## 完整工作流程

```mermaid
flowchart TD
    A["需求原文 / 用户确认 / Diff"] --> B["识别需求事实与测试范围"]
    B --> C{"是否存在真正 Business Blocking"}
    C -- "有" --> D["停止并集中确认"]
    D --> E["保存用户确认 Evidence"]
    E --> B
    C -- "无" --> F["规划执行范围与测试维度"]
    F --> G["规划真实业务入口"]
    G --> H["规划场景与测试数据"]
    H --> I["设计测试点并检查需求覆盖"]
    I --> J["生成唯一测试 Draft"]
    J --> K["Draft Lint"]
    K --> L{"Lint 结果"}
    L -- "Technical Error" --> M["修正同一个 Draft"]
    M --> K
    L -- "Business Blocking" --> D
    L -- "PASS" --> N["Build ONCE"]
    N --> O["生成 Markdown / XMind / Evidence"]
    O --> P["Validate"]
    P --> Q["返回 Local 五文件"]
    Q --> R{"是否明确要求 Formal"}
    R -- "否" --> S["完成"]
    R -- "是" --> T["Formal Archive"]
```

流程保证：

- Business Blocking 会在生成前集中确认，已确认问题不重复询问。
- Technical Error 由 Agent 修正同一个 Draft 后重新执行 Draft Lint，不要求用户处理内部结构问题。
- 只有 Draft Lint PASS 后才执行正式 Build；Build 只允许一次，失败立即停止，不自动修改后重试。
- Validate 通过后才交付严格五文件和一个 XMind；Formal 只在用户明确要求时执行，并复用同一次核心 Build。

## 需求理解与覆盖原则

框架在生成 TC 前会完成需求事实识别、执行范围、测试维度、真实入口、场景/数据和需求覆盖规划。这些是 Agent 内部工作，普通用户仍只需提供自然语言需求和必要确认。

- **Requirement Coverage**：对已经识别并进入需求事实清单的明确内容，框架会检查它们是否进入后续 Scope、Entry、Scenario 或 Testcase。自然语言理解本身仍依赖 Agent 分析质量，因此编号列表、字段清单和明确枚举会优先逐项保留；框架不宣称绝对不会漏解自然语言需求。
- **Execution Scope**：正式/模拟、不同角色、平台或其他独立验收范围在需要独立执行和诊断时保持清晰可见；同时避免 Execution × Dimension × Entry × Scenario 的机械笛卡尔积。
- **Dimension Scope**：固定八维不变，但只生成当前 Requirement、Confirmation、Diff、代码或历史缺陷真正支持的维度；用户明确排除的维度不得被 Profile 重新加入。
- **Entry Scope**：2～5 个真实入口使用平级入口分支，6+ 公共入口使用共享范围；最终 XMind 保留真实入口名称，不用“相关入口”“上述页面”等占位表达。
- **Concrete Scenario**：大小、长短、阈值、边界、精度、排序、状态转换或 UI 截断等关系优先复用 Requirement 示例；没有业务口径风险时可设计最小安全数据，使测试人员拿到 XMind 即可执行。
- **Profile Risk Scan**：Profile 只扫描候选风险，不是 Testcase 模板。Web UI 不自动生成兼容性测试，Finance 不自动生成数据测试，API 也不自动填充全部异常场景；只有真实 Evidence 支持的风险才进入正式测试范围。

## 待确认机制

待确认机制用于避免凭空补充会改变测试结论的业务信息。只有缺少以下内容且确实影响用例设计时才允许阻断：

- 测试范围。
- 页面或入口。
- 操作步骤。
- 预期结果。
- 成功或失败标准。
- 权限角色。
- 指标口径。
- 模拟交易和正式交易范围。

以下内容不得作为业务阻断理由：

- 内部 ID。
- 展示字段。
- `group_name`。
- `entry_name`。
- 时间格式。
- Evidence 展示格式。
- 标点和轻微措辞。
- SQL 是否一定需要。
- 回归标签形式。
- Dimension Scope、Scenario Planning、入口组织、Coverage 引用、内部 ID 和 Evidence 展示格式等 Agent 能确定的技术问题。

Agent 会先完整扫描当前需求，再一次集中提出真正影响业务测试结论的问题。用户直接在聊天中回答即可，由 Agent 保存确认 Evidence；后续分析和生成直接复用，不再重复提问。

## 正式输出

默认使用 Local，成功目录严格包含五个文件：

1. `requirement-analysis-report.md`：记录需求事实、范围、影响、风险和回归建议。
2. `testcase.xmind.md`：保存可审查的测试用例 Ordered Outline。
3. `testcase.xmind`：供 XMind 打开的唯一正式 Workbook。
4. `evidence-traceability.md`：建立测试用例与真实需求来源之间的追踪关系。
5. `generation-report.md`：记录生成状态、用例数量、维度和关键阶段计数。

只有用户明确要求归档时才执行 Formal。Formal 在 Local 五文件基础上追加最小 Manifest、Index、摘要、Evidence 和审计信息；全部来源复制到归档内 `evidence/`，Traceability 使用归档相对路径，删除原始输入后仍可独立校验。它复用同一次核心构建，不重新生成测试用例，也不生成第二个 XMind；临时归档验证或 Index 更新失败时不会发布归档。

## XMind 结构保证

XMind 和对应 Markdown 的唯一权威结构文件是 [rules/core/xmind-structure.md](rules/core/xmind-structure.md)。README 只说明关键保证，不复制完整规则。

固定八个正式维度为：

1. 功能测试
2. 数据测试
3. 异常测试
4. 权限测试
5. 导出测试
6. 兼容性测试
7. 回归测试
8. SQL验证

结构还保证：

- 只渲染实际有测试用例的维度。
- TC 使用 `TC001`、`TC002`……全局连续编号。
- 单入口、2～5 个平级入口和 6+ 共享入口使用固定结构。
- 一个步骤可以对应多个有序预期。
- Markdown 和 XMind 共用同一棵 Ordered Outline。
- 步骤和预期直接使用业务文本表达。

XMind 不显示以下固定标签节点：

- “前置条件”
- “操作步骤”
- “预期结果”
- “优先级”

删除独立 SQL 工具链不影响“SQL验证”维度。当需求或 Diff 涉及数据库逻辑且证据充分时，仍可以设计 SQL 验证测试点。

## Codex 与 CodeBuddy

Codex 和 CodeBuddy 使用相同的 `AGENTS.md`、根 `skills/**`、`rules/core/**`、XMind 结构、Confirmation Gate、Evidence 规则，以及相同的阻断与 Warning 分级。

```text
Codex：AGENTS.md → 正式 Skill → rules/core
CodeBuddy：.codebuddy/skills 薄包装 → 根正式 Skill → rules/core
```

- 不维护两套业务规则。
- CodeBuddy 包装只负责 Skill 发现和路径适配。
- 两者的自然语言表述可以不同，但核心测试范围、结构和质量门禁必须一致。

## 7 个 QA Skills

| Skill | 类型 | 职责 |
| --- | --- | --- |
| [qa-requirement-review](skills/qa-requirement-review/SKILL.md) | 正式入口 | 需求预审与待确认 |
| [qa-requirement-analysis](skills/qa-requirement-analysis/SKILL.md) | 正式入口 | 需求影响、风险和回归分析 |
| [qa-testcase-design](skills/qa-testcase-design/SKILL.md) | 正式入口 | 用例设计和正式 XMind |
| [qa-code-diff-analysis](skills/qa-code-diff-analysis/SKILL.md) | 正式入口 | 代码 Diff 测试分析 |
| [qa-artifact-validation](skills/qa-artifact-validation/SKILL.md) | 内部支撑 | Markdown、XMind 和产物校验 |
| [qa-orchestrator](skills/qa-orchestrator/SKILL.md) | 内部规划 | 基于 Metadata 生成 WorkflowPlan，不执行 Skill |
| [qa-risk-analysis](skills/qa-risk-analysis/SKILL.md) | 质量分析 | 从 RequirementModel 输出通用六字段 RiskModel |

每个根 Skill 目录同时包含一个 `skill-meta.yaml`，统一描述能力分类、输入输出、硬依赖和弱关联。Metadata 只服务能力发现，不改变上述工作流或 Skill 正文。

`qa-testcase-design` 可选消费已有 RiskModel 进行内存 Risk Focus Pass。RiskModel 只增强 Requirement 已支持范围内的 Scenario Planning、Data Planning 和 Test Focus，不进入 BuildDocument、XMind、Local Five Files、Formal Archive 或 Validation。

## 仓库结构

```text
codex-qa-agent-rules/
├── AGENTS.md
├── CODEBUDDY.md
├── skills/                        # SKILL.md + skill-meta.yaml
├── .codebuddy/skills/
├── rules/core/
├── scripts/
│   ├── qa.py
│   ├── qa_core/
│   ├── qa_validation.py
│   └── md_to_xmind.py
└── tests/
```

- `AGENTS.md`：Codex 的工作流路由和核心门禁。
- `CODEBUDDY.md`：CodeBuddy 的统一导入入口。
- `skills/`：四个正式工作流、一个内部校验支撑、一个只读规划入口和一个通用质量风险分析能力的唯一正文，以及同目录机器可读 Metadata。
- `.codebuddy/skills/`：与根 Skill 同名的 CodeBuddy 薄包装。
- `rules/core/`：确认、证据、质量、结构、追踪和治理规则。
- `scripts/`：维护者 CLI、核心构建和校验实现。
- `tests/`：核心行为、回归、结构和文档门禁。

## 质量与稳定性

发布质量以可执行门禁为准：全量 unittest 必须通过，原始输入 regression 不得出现非预期失败，`qa_repo.py release` 必须通过。Local 保持严格五文件和唯一 XMind；Formal 复用同一次核心 Build，并保持自包含 Evidence 与归档/Index 协同发布。

## 稳定维护模式

当前核心框架已冻结进入普通维护。默认不再扩展 Requirement Fact Type、Scope 类型、Scenario 类型、XMind 层级、Validator、Builder 或新的正式生成链路。

- 真实 Bug、规则描述错误或兼容修复：按 Patch 治理。
- 明确的兼容增强：按仓库版本规则评估是否为 Minor。
- 新业务能力：单独评估，不继续使用本轮 Phase 编号推进。
- 核心规则或代码修改完成后，维护者必须运行 `python scripts/qa_repo.py release`。

## 维护者与调试

普通用户无需手工运行 CLI。以下入口用于 Skill 内部调用、自动化测试、回归、CI 和排障：

```text
python scripts/qa.py confirm --output <user-confirmation.md> --record-file <utf8-confirmation.json>
python scripts/qa.py review
python scripts/qa.py analyze
python scripts/qa.py diff
python scripts/qa.py lint --input <raw-input-dir> --artifact-id <artifact-id>
python scripts/qa.py build
python scripts/qa.py validate
python scripts/qa.py archive
python scripts/qa.py regression
python scripts/qa_repo.py release
```

参数和维护约束见 [scripts/README.md](scripts/README.md)。

## 常见问题

### 为什么没有直接生成 XMind？

存在真正 blocking 待确认问题时，框架会先停止并集中提问。确认完成前不生成半成品 XMind。

### 用户需要创建 JSON 吗？

不需要。普通用户只需维护原始需求和必要的用户确认，内部草稿由 Agent 负责。

### 为什么只有部分维度出现在 XMind？

八个维度定义固定，但只展示当前需求实际有测试用例的维度。

### SQL 工具已删除，还能写 SQL 验证用例吗？

可以。“SQL验证”仍是正式维度；需求或 Diff 有充分数据库证据时仍可设计对应测试点。

### Codex 和 CodeBuddy 是否生成完全相同的文字？

不要求逐字一致，但两者使用相同规则，测试范围、结构和质量门禁必须一致。

### 单个需求生成结果不理想时是否修改框架？

先判断是否属于需求信息、用户确认或本次用例设计问题。只有多个真实需求复现同一核心问题时，才考虑修改框架。

## 进一步文档

| 文档 | 职责 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Codex 正式工作流路由和框架治理 |
| [Core Rules](rules/core/README.md) | Confirmation、Evidence、质量、XMind 与产物规则 |
| [Profiles](rules/profiles/README.md) | 各领域候选风险扫描入口 |
| [Runtime Contract](rules/templates/qa-generation-runtime-contract.md) | 内部 Contract、Validator、Lint/Build 和生命周期边界 |
| [Scripts](scripts/README.md) | 正式 CLI 与维护约束 |
| [Tests](tests/README.md) | 回归、Fixture 和发布门禁 |
| [CHANGELOG.md](CHANGELOG.md) | 完整版本历史 |
| [RULE_VERSION](RULE_VERSION) | 唯一机器版本来源 |

当前行为以 `AGENTS.md`、正式 Skills、Core Rules、Runtime Contract 和实际代码为准。
