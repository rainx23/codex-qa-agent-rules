---
name: qa-risk-analysis
description: 根据 RequirementModel 识别通用软件质量风险并输出六字段 RiskModel，不生成或执行测试。Analyze general software quality risks and testing focus without domain-specific rules.
---

# QA Risk Analysis

只执行 `RequirementModel → RiskModel` 的只读质量风险分析。不得生成测试用例，不得执行测试，不得修改 Artifact，也不得调用其他 Skill 或 QA CLI。

## 输入边界

只读取 RequirementModel 中已经表达的需求事实、范围、角色、数据关系、状态、边界、失败路径和非功能要求。

- 不补充行业规则或领域知识。
- 不把经验清单写成确定业务事实。
- 不因某个风险类型存在就机械生成对应风险。
- 信息不足时只描述由缺失或歧义本身造成的质量风险，不猜测具体业务口径。

## 风险类型

只使用以下通用 `risk_type` 值：

- `functional`：功能行为、规则分支或预期结果可能错误。
- `data_consistency`：组件、接口、数据库、缓存或异步结果可能不一致。
- `state_transition`：状态顺序、重复操作、非法跳转或中断恢复可能错误。
- `permission`：角色权限、越权访问、数据隔离或敏感操作边界可能错误。
- `boundary`：数值、长度、数量、时间、空值或集合边界可能错误。
- `exception_recovery`：失败、超时、重试、回滚或恢复过程可能留下异常状态。
- `performance`：响应时间、吞吐、并发或资源使用可能无法满足需求。

一个风险可以包含多个类型，但必须描述同一个风险原因和后果。风险原因、影响区域或测试关注点明显不同则拆分为不同风险项。

## 分析流程

1. 识别 RequirementModel 中明确的功能目标、变更范围和成功标准。
2. 识别跨组件数据关系、状态流转、角色权限、输入边界、失败路径和性能要求。
3. 对每个实际风险说明触发条件、受影响区域和可能后果。
4. 使用 `high`、`medium`、`low` 评估风险等级。
5. 将后续测试顺序标记为 `P0`、`P1`、`P2` 或 `P3`。
6. 为风险列出测试关注方向，不展开为操作步骤、预期结果或测试用例。
7. 按 priority、risk_level 和需求中的业务顺序稳定排列 RiskModel。

## RiskModel

RiskModel 是风险项列表。每个风险项只能包含以下六个字段：

- `risk_level`
- `risk_type`
- `affected_area`
- `risk_description`
- `test_focus`
- `priority`

字段规则：

| 字段 | 类型 | 规则 |
| --- | --- | --- |
| `risk_level` | string | 只能是 `high`、`medium`、`low` |
| `risk_type` | string list | 只能使用本 Skill 定义的七类通用风险 |
| `affected_area` | string list | 使用 RequirementModel 中可识别的软件区域或组件名称 |
| `risk_description` | string | 清楚说明风险条件和可能的软件质量后果 |
| `test_focus` | string list | 只描述应验证的方向，不写完整测试用例 |
| `priority` | string | 只能是 `P0`、`P1`、`P2`、`P3` |

`risk_level` 表达风险严重程度，`priority` 表达后续测试关注顺序。两者不能互相替代。

## 输出格式

只返回 RiskModel，不创建文件：

```yaml
- risk_level: high
  risk_type:
    - data_consistency
    - state_transition
  affected_area:
    - service
    - interface
    - database
  risk_description: 异常流程结束后，不同组件保存的状态可能不一致。
  test_focus:
    - 验证失败后的状态一致性
    - 验证重试不会重复推进状态
    - 验证回滚后的数据恢复
  priority: P0
```

没有可支持的风险时返回空列表 `[]`，不得为了完整覆盖七类风险而编造内容。输出 RiskModel 后立即停止。
