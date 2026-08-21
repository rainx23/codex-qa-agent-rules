# Skills

## 目录定位

目录只保留四个正式工作流、一个内部产物校验支撑、一个只读规划入口与一个通用质量风险分析能力：

- `qa-requirement-review`
- `qa-requirement-analysis`
- `qa-testcase-design`
- `qa-code-diff-analysis`
- `qa-artifact-validation`
- `qa-orchestrator`
- `qa-risk-analysis`

正式规则只维护在各 Skill 正文；CodeBuddy 同名包装不得复制或改写规则。所有生成链共享 `rules/core/xmind-structure.md`。

## Skill Metadata

每个正式 Skill 目录使用同目录 `skill-meta.yaml` 提供机器可读的能力描述。Metadata 只用于能力发现和候选选择，不定义工作流、测试逻辑、产物格式或领域规则；`SKILL.md` 仍是 Skill 行为的唯一正文，CodeBuddy 薄包装不复制 Metadata。

必填字段：

- `name`
- `description`
- `capability`
- `priority`
- `domain`

可选字段：

- `purpose`
- `input`
- `output`
- `usage`
- `dependencies`
- `related_skills`

`capability` 允许 `requirement_analysis`、`impact_analysis`、`testcase_generation`、`testcase_validation`、`artifact_management`、`quality_analysis`、`workflow_planning`、`risk_analysis`。其中 `workflow_planning` 是内部规划能力，不参与用户任务候选匹配。`priority` 允许 `high`、`medium`、`low`；当前 `domain` 固定为 `all`。

`dependencies` 只记录无条件执行所需的硬依赖；可选交接、上下游候选和内部支撑关系写入 `related_skills`。Metadata 不得使任何相关 Skill 变成强制执行步骤。

`qa-testcase-design` 的 `RiskModel` 输入是可选增强能力；可选性由 Skill 正文定义，不形成硬依赖。缺少 RiskModel 时必须保持现有生成行为。

## 维护约束

只能保留四个正式工作流、一个内部支撑、一个只读规划入口和一个通用质量风险分析能力；新增或删除必须同步根 README、CodeBuddy 包装、测试和版本。新增或修改 Skill 时必须同步维护同目录 `skill-meta.yaml`，并通过 `qa_repo.py` 的结构校验。
