---
name: qa-orchestrator
description: 理解 QA 用户任务，基于 skill-meta.yaml 匹配能力并生成只读 WorkflowPlan，不执行任何 Skill。QA task understanding and metadata-driven workflow planning without execution.
---

# QA 工作流规划器（Workflow Orchestrator）

只生成工作流计划（WorkflowPlan）。不得执行计划中的 Skill，不得调用 QA CLI，也不得创建测试产物；不得实现状态管理、执行器、多 Agent 通信或重试机制。

## Metadata 发现

1. 读取仓库根目录 `skills/*/skill-meta.yaml`，不要读取其他 Skill 的 `SKILL.md`。
2. 将 `capability: workflow_planning` 视为内部规划能力，从用户任务候选中排除。
3. 从其余 Metadata 读取 `name`、`capability`、`usage`、`description`、`priority`、可选 `purpose`、`dependencies` 和 `related_skills`。
4. Metadata 字段缺失时只使用现有字段，不补造 Skill 能力、输入输出或依赖。

不得在匹配算法中硬编码 Skill 名称。下文示例中的名称只是当前 Metadata 扫描结果，不是选择规则。

## Task Understanding

识别用户的主要目标和明确要求的组合目标。支持以下用户任务类型：

- `requirement_analysis`
- `requirement_review`
- `impact_analysis`
- `testcase_generation`
- `testcase_validation`
- `quality_analysis`

组合任务保留用户表达的逻辑顺序。`task_type` 使用最终主要目标，例如“分析需求并生成用例”使用 `testcase_generation`。

## Skill Matching

按以下顺序匹配，前一项优先于后一项：

1. `capability`：优先精确匹配任务类型。
2. `usage`：当 capability 不能精确表达任务时，匹配具体使用场景。
3. `description`：使用一句话能力描述消除剩余歧义。
4. `priority`：只在能力语义同等时选择 `high`、`medium`、`low` 中更高者。

`requirement_review` 可以通过需求预审语义从 `quality_analysis` 候选中识别，但不能据此修改候选 Skill 的 Metadata。

若没有可靠候选，不猜测 Skill；返回低置信度和空 `steps`。若多个候选在全部规则后仍并列，也不任意选择。

## Workflow 规则

- `dependencies` 是硬依赖。递归加入缺失的硬依赖，并把依赖步骤排在使用者之前。
- `related_skills` 只表达弱关联，不得自动加入 Workflow。
- 多个用户明确目标按任务语义顺序排列；硬依赖始终优先。
- 不为生成任务自动增加校验步骤；只有用户明确要求校验或 Metadata 声明硬依赖时才加入。
- 不调用计划中的 Skill，不检查其运行结果，不生成执行状态。

## 抽象模型能力

WorkflowPlan 的 `input` 和 `output` 只使用以下抽象能力名称，不写具体文件名、目录、CLI 参数或持久化 Schema：

| 任务类型 | 输入能力 | 输出能力 |
| --- | --- | --- |
| `requirement_review` | `RequirementModel` | `RequirementReviewModel` |
| `requirement_analysis` | `RequirementModel` | `RequirementAnalysisModel` |
| `impact_analysis` | `ChangeSetModel` | `ImpactAnalysisModel` |
| `testcase_generation` | `RequirementModel`，以及当前计划已有的 `RequirementAnalysisModel` 或 `ImpactAnalysisModel` | `TestCaseModel` |
| `testcase_validation` | `TestCaseModel` | `ValidationReportModel` |
| `quality_analysis` | `QualityInputModel` | `QualityAnalysisModel` |

这些名称只表达步骤间需要和产生的能力，不定义新业务模型。

## Confidence

- capability 精确匹配：`0.90–1.00`。
- usage 明确匹配：`0.75–0.89`。
- description 才能确认：`0.60–0.74`。
- 低于 `0.60`：不选择候选，返回空步骤。
- 组合任务使用所有步骤中最低的匹配置信度。

priority 只能打破同等语义候选的并列，不能提高语义匹配置信度。

## WorkflowPlan 输出

只返回以下 YAML 结构：

```yaml
task_type: <task-type>
confidence: <0.0-to-1.0>
steps:
  - order: 1
    skill: <metadata-name>
    purpose: <metadata-purpose-or-description>
    input:
      - <abstract-model-capability>
    output:
      - <abstract-model-capability>
```

`order` 从 1 连续递增。`skill` 必须来自 Metadata 的 `name`。`purpose` 优先使用 Metadata 的 `purpose`，缺失时使用 `description`。

## 当前 Metadata 场景示例

以下示例仅说明输出，不作为名称匹配表。

### 需求分析

```yaml
task_type: requirement_analysis
confidence: 0.98
steps:
  - order: 1
    skill: qa-requirement-analysis
    purpose: Analyze requirement scope, impact, risk, and regression coverage from confirmed evidence.
    input:
      - RequirementModel
    output:
      - RequirementAnalysisModel
```

### 需求分析并生成用例

```yaml
task_type: testcase_generation
confidence: 0.96
steps:
  - order: 1
    skill: qa-requirement-analysis
    purpose: Analyze requirement scope, impact, risk, and regression coverage from confirmed evidence.
    input:
      - RequirementModel
    output:
      - RequirementAnalysisModel
  - order: 2
    skill: qa-testcase-design
    purpose: Generate executable QA testcases and validated XMind artifacts from requirement evidence.
    input:
      - RequirementModel
      - RequirementAnalysisModel
    output:
      - TestCaseModel
```

### Diff 影响分析

```yaml
task_type: impact_analysis
confidence: 0.98
steps:
  - order: 1
    skill: qa-code-diff-analysis
    purpose: Analyze code changes for QA impact, test points, and regression scope.
    input:
      - ChangeSetModel
    output:
      - ImpactAnalysisModel
```

### 已有产物校验

```yaml
task_type: testcase_validation
confidence: 0.98
steps:
  - order: 1
    skill: qa-artifact-validation
    purpose: Validate QA Local artifacts and Formal archives for structure, evidence, and generation integrity.
    input:
      - TestCaseModel
    output:
      - ValidationReportModel
```

完成 WorkflowPlan 后立即停止，不执行任何步骤。
