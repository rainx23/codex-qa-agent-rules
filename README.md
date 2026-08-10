# Codex QA Agent Rules

这是面向软件测试工作的 QA 分析和测试用例生成框架，同时支持 Codex 和 CodeBuddy。普通用户通过自然语言提供需求目录或代码比较范围，即可完成需求预审、需求分析、测试用例与 XMind 生成、代码 Diff 分析；不需要手工维护 JSON、`BuildDocument` 或内部草稿。

## 核心能力

| 能力 | 用途 | 主要结果 |
| --- | --- | --- |
| 需求预审 | 找出冲突、遗漏和真正待确认问题 | 预审结果、确认模板 |
| 需求分析 | 分析业务范围、影响、风险和回归 | 需求分析报告 |
| 测试用例与 XMind | 设计并校验正式测试用例 | Local 五文件 |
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

自然语言是普通用户的正式入口。最常用的一句话是：

> 根据 `qa-inputs/<需求名称>` 分析需求并生成测试用例，存在待确认点先确认，确认后生成并校验 XMind。

Codex 和 CodeBuddy 都可以直接使用这句话，默认交付 Local；用户不需要指定 Skill 或运行 Python CLI。更多场景直接套用下一节的模板。

## Codex / CodeBuddy 提示词用法

Codex 和 CodeBuddy 使用同一套自然语言提示词、正式 Skill 和核心规则。普通用户只需说明要分析或生成什么、需求在哪里，以及是否需要正式归档；不需要手动调用 Skill，不需要手动运行 CLI，也不需要创建 `BuildDocument`、JSON 模型或内部草稿。

### 使用前提

使用 Codex 时，打开或进入 `codex-qa-agent-rules` 工作区。Codex 按 `AGENTS.md → 正式 Skill → rules/core → 命中的 Profile` 自动路由，用户直接描述任务即可，不必写 `python scripts/qa.py ...` 或“使用 qa-testcase-design Skill”。

使用 CodeBuddy 时，打开包含本仓库的工作区。CodeBuddy 按 `CODEBUDDY.md → .codebuddy/skills 薄包装 → 根 skills → rules/core` 加载同一套规则；薄包装只负责发现和路径适配，不维护第二套业务规则。业务提示词与 Codex 相同，普通用户同样不需要手动运行 CLI。

| 项目 | Codex | CodeBuddy |
| --- | --- | --- |
| 用户提示词 | 相同 | 相同 |
| 规则入口 | `AGENTS.md` | `CODEBUDDY.md` → `AGENTS.md` |
| 正式 Skill | `skills/**` | 根 `skills/**` |
| CodeBuddy 包装 | 不使用 | `.codebuddy/skills/**` |
| 用户是否手工调用 Skill | 否 | 否 |
| 用户是否运行 Python CLI | 否 | 否 |
| 默认交付 | Local | Local |
| Formal | 用户明确要求才执行 | 用户明确要求才执行 |

### 最常用提示词

日常分析需求并生成测试用例，推荐写：

```text
根据 `qa-inputs/<需求名称>`，
分析需求并编写测试用例。
如果存在真正影响测试结果的待确认点，先集中向我确认；
确认完成后生成并校验正式 XMind。
```

更短的写法：

```text
根据 `qa-inputs/<需求名称>` 分析需求并生成测试用例，存在待确认点先确认，确认后生成并校验 XMind。
```

两种写法都默认生成 Local，专项 Profile 会按需求自动加载，用户不需要指定 Skill。

### 需求预审与需求分析

需求刚拿到、想先检查能否进入测试且不希望立即生成用例时：

```text
预审 `qa-inputs/<需求名称>`，
检查需求事实、冲突、遗漏和真正需要确认的问题。
先不要生成测试用例或 XMind。
```

只需要业务范围与风险分析时：

```text
分析 `qa-inputs/<需求名称>`，
输出业务范围、功能、页面、数据、接口、权限、指标、风险和回归范围，
只输出需求分析结果，不生成测试用例。
```

### 测试用例与 XMind

需求已经明确时可以写：

```text
根据 `qa-inputs/<需求名称>` 编写测试用例并生成 XMind。
按当前需求真实入口、业务规则和 Evidence 设计，
生成后执行正式校验。
```

即使提示词写“直接生成”，如果存在真正业务 Blocking，Agent 仍会先停止并集中确认，不能跳过 Confirmation Gate。

权限需求可以写：

```text
根据 `qa-inputs/<需求名称>`，
分析字段权限和行权限相关需求并编写测试用例。
字段权限、行权限及权限条件只按照需求实际涉及范围设计，
不要因为 Profile 中存在示例而补充需求未声明的入口或条件组合。
存在真正待确认点时先集中确认，确认后生成并校验正式 XMind。
```

这会按需加载权限 Profile，但不会把 Profile 示例当作需求事实。

### 用户确认后继续

回答完业务待确认问题后，只需写：

```text
以上待确认内容已经确认完成，请继续生成测试用例并校验 XMind。
```

也可以简写为“确认内容已补充完成，继续生成”。如果确认已保存到需求目录：

```text
请读取 `qa-inputs/<需求名称>/user-confirmation.md`，
继续生成并校验正式测试用例 XMind。
```

无需要求 Agent 重新构建 `BuildDocument`、重跑 Preflight、调整 `entry_branches`、重排固定维度或修复 Evidence；这些是框架内部概念。

### Diff 分析

只分析当前分支相对 `main` 的影响：

```text
分析当前代码仓库相对于 `main` 的 Diff，
说明实际业务影响、风险、测试点、待确认代码逻辑和回归范围。
暂时不要生成 XMind。
```

同时需要测试用例：

```text
分析当前需求及代码仓库相对于 `main` 的 Diff，
结合需求和真实代码变化编写测试用例，
生成并校验正式 XMind。
```

比较两个 Commit：

```text
分析 `<base commit>` 到 `<head commit>` 的代码变化，
输出影响分析、测试点和回归范围。
```

普通用户不需要手工调用 `qa.py diff`。

### Local 与 Formal

默认就是 Local，无需额外说明：

```text
根据 `qa-inputs/<需求名称>` 分析需求并生成测试用例和 XMind。
```

成功后只生成 Local 五文件。只有明确表达“正式归档”“Formal”“归档到正式测试用例库”或“更新正式 Index”时，才属于 Formal 意图，例如：

```text
根据 `qa-inputs/<需求名称>` 分析需求并生成测试用例，
校验通过后执行 Formal 正式归档。
```

也可以写“将该需求生成并校验测试用例后正式归档”。仅说“生成正式 XMind”不能自动理解为 Formal Archive；这里的“正式 XMind”只是经过正式校验的 Local XMind，不等于 Formal 归档。

### 输入路径与聊天附件

仓库内需求优先使用相对路径。例如需求位于 `qa-inputs/pc-field-row-permissions-20260807/` 时：

```text
根据 `qa-inputs/pc-field-row-permissions-20260807` 分析需求并生成测试用例。
```

仓库外需求可以提供明确路径，但 README 示例不写死开发者电脑路径。用户也可以直接粘贴需求文本，或上传 Markdown、TXT、截图、PDF 和其他附件，Agent 可以先理解这些内容。

进入正式生成链前，需求事实应形成正式文本 Evidence，用户确认保存为 `user-confirmation.md`；图片、PDF、Office 等作为附加二进制 Evidence，不能单独满足最终测试用例的文本 Evidence 门禁。普通用户不需要自己创建 `BuildDocument`。

### 失败时如何处理

只有 Agent 明确列出“业务待确认点”时，用户才需要补充业务信息。确认后使用上面的继续提示词即可。

如果提示“生成未通过正式校验”且原因属于 XMind 结构、Evidence 顺序、TC 编号、固定维度顺序、`BuildDocument`、`entry_branches`、`.qa-work`、内部编码或文件生成，这些都是框架内部问题。普通用户不需要决定如何调整入口分支、重排维度或修复内部产物。

### 无需这样写

普通用户无需写“使用 qa-testcase-design skill”“调用 qa.py build”“生成 BuildDocument”“执行 Preflight”“创建 testcase-model.json”“调整 entry_branches”或“按固定维度重新排序”。请直接描述要分析什么、要生成什么、需求在哪里，以及是否需要正式归档。

## 需求输入

标准需求目录只要求原始需求，可选保存当前用户确认：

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
    A["需求原文"] --> B["识别需求事实与范围"]
    B --> C{"是否存在真正待确认点"}
    C -- "有" --> D["停止并集中确认"]
    D --> E["读取用户确认"]
    C -- "无" --> F["需求与风险分析"]
    E --> F
    F --> G["测试场景设计"]
    G --> H["一次正式 Preflight"]
    H --> I["生成 Markdown"]
    I --> J["生成一次 XMind"]
    J --> K["校验完整树和五文件"]
    K --> L["返回正式产物"]
```

流程保证：

- 有真正 blocking 时不生成半成品 XMind。
- 已确认问题不重复询问。
- Preflight 失败后停止，不自动修改并重试。
- 每次成功构建只生成一个 XMind。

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

Agent 会完整扫描当前需求后集中提出真正的 blocking 问题。用户确认写入当前需求目录后，后续分析和生成直接复用，不再重复提问。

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

## 5 个 QA Skills

| Skill | 类型 | 职责 |
| --- | --- | --- |
| [qa-requirement-review](skills/qa-requirement-review/SKILL.md) | 正式入口 | 需求预审与待确认 |
| [qa-requirement-analysis](skills/qa-requirement-analysis/SKILL.md) | 正式入口 | 需求影响、风险和回归分析 |
| [qa-testcase-design](skills/qa-testcase-design/SKILL.md) | 正式入口 | 用例设计和正式 XMind |
| [qa-code-diff-analysis](skills/qa-code-diff-analysis/SKILL.md) | 正式入口 | 代码 Diff 测试分析 |
| [qa-artifact-validation](skills/qa-artifact-validation/SKILL.md) | 内部支撑 | Markdown、XMind 和产物校验 |

## 仓库结构

```text
codex-qa-agent-rules/
├── AGENTS.md
├── CODEBUDDY.md
├── skills/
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
- `skills/`：四个正式工作流和一个内部校验支撑的唯一正文。
- `.codebuddy/skills/`：与根 Skill 同名的 CodeBuddy 薄包装。
- `rules/core/`：确认、证据、质量、结构、追踪和治理规则。
- `scripts/`：维护者 CLI、核心构建和校验实现。
- `tests/`：核心行为、回归、结构和文档门禁。

## 质量与稳定性

发布质量以可执行门禁为准：全量 unittest 必须通过，原始输入 regression 不得出现非预期失败，`qa_repo.py release` 必须通过。Local 保持严格五文件和唯一 XMind；Formal 保持单次 Preflight、单个 XMind、自包含 Evidence 与归档/Index 协同发布。

## 维护者与调试

普通用户无需手工运行 CLI。以下入口用于 Skill 内部调用、自动化测试、回归、CI 和排障：

```text
python scripts/qa.py confirm --output <user-confirmation.md> --record-file <utf8-confirmation.json>
python scripts/qa.py review
python scripts/qa.py analyze
python scripts/qa.py diff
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

## 版本与历史

- 当前版本：[RULE_VERSION](RULE_VERSION)
- 完整变更历史：[CHANGELOG.md](CHANGELOG.md)

历史阶段验收与审计已由 Git 历史保留，不属于当前运行规则。当前行为以 `AGENTS.md`、正式 Skills、`rules/core/**` 和实际代码为准。
