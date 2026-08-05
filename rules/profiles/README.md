# 业务 Profiles

面向特定业务或测试场景的补充规则。

## 目录定位

在核心规则之下按实际任务加载专项约束。

## 主要内容

| 路径 | 作用 | 是否手工维护 |
| --- | --- | --- |
| `api.md` | API 与接口变化 |
| `finance-trading.md` | 金融交易与数值场景 |
| `nonfunctional.md` | 性能、兼容性与稳定性 |
| `permission-security.md` | 权限与安全边界 |
| `web-ui.md` | 页面、列表、弹窗、下钻、导出和状态变化 |

## 使用入口

- 由对应 Skill 根据当前需求或 Diff 命中的场景加载，未命中时不读取。

## 维护约束

- 新增或调整 Profile 时说明与核心规则的关系，并补充受影响测试、根 README 和 CHANGELOG。
- 本目录不含自动生成文件。

版本与完整变更历史统一见 [CHANGELOG.md](../../CHANGELOG.md)。
