# Skills

用户只需提供当前需求和必要确认；Skill 负责在内存中组织内部语义并调用统一 `qa.py build`/`archive` 入口，不要求用户维护 Requirement、Risk、Testcase、Outline 或展示字段。

可执行 QA 工作流的目录入口。

## 目录定位

存放按任务类型路由的 Skill；每个具体 Skill 以自身 `SKILL.md` 为正式入口。

## 主要内容

| 路径 | 作用 | 是否手工维护 |
| --- | --- | --- |
| `*/SKILL.md` | 任务工作流、输入输出和门禁 | 是 |

## 使用入口

- 从根目录 `AGENTS.md` 的任务路由选择对应 `SKILL.md`。
- 四个正式用户入口是 `qa-requirement-review`、`qa-requirement-analysis`、`qa-testcase-design`、`qa-code-diff-analysis`。
- `qa-artifact-validation` 是用例工作流的内部支撑；`qa-knowledge-management` 与 `qa-api-automation` 是可选能力，不进入默认 build/review/analyze/diff。

## 维护约束

- 新增或改变 Skill 路由、输入输出或门禁时同步更新本 README、根 README 和受影响测试。
- 不为每个 Skill 重复创建 README。
- 本目录不含自动生成文件。
- 确认回复处理必须保留原始任务范围；blocking 归零后由当前正式工作流继续，不要求重复问题或指令。
- 需求 Skill 建立条件矩阵，用例 Skill 消费行为覆盖并执行多入口核心去重：2 至 5 个入口逐分支设计，不少于 6 个同规则入口使用完整全局适用入口范围。
- 产物 Skill 的普通测试用例链使用 `python scripts/qa.py validate` 校验本次模型、XMind Markdown 和 Workbook；只有用户明确要求归档时，才使用 `python scripts/qa.py archive` 追加 Manifest、Index 和 Evidence Bundle。内存 Schema 检查与发布扫描只属于发布/CI 门禁。
- 正式链不得采用空模型初始化、JSON Patch 自动修复循环或重复调用同一校验脚本；确定性错误由代码处理，业务语义错误才返回模型。

版本与完整变更历史统一见 [CHANGELOG.md](../CHANGELOG.md)。
