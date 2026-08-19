# 待确认点门禁

- 只有缺失信息会改变测试范围、入口、动作、可观察预期、成败标准、权限、指标口径或模拟/正式范围时，才属于 blocking。
- 存在 blocking 时必须完整扫描后一次集中提问，并停止分析后的生成链；确认前不得生成测试用例、Markdown、XMind、Manifest 或 Index。
- 不影响明确主链路的局部风险和建议可以记录但不阻断，不得把内部字段、格式或措辞问题升级为用户 blocking。
- Agent 不得自行替用户确认，也不得把推断、默认值或用户未回答事项写成已确认事实。
- 用户回答通过 `qa.py confirm --record-file <utf8-json>` 保存 `confirmation_id`、原问题、用户原始回答、规范化结论、`captured_at` 和来源类型；`--record-file` 接受 UTF-8 与 UTF-8-SIG。
- 正式 Agent 流程必须把结构化确认写入隔离工作区的临时 JSON，成功后删除；Windows/PowerShell 含非 ASCII 内容禁止通过 `--record-stdin` 或默认编码管道传递。如使用 PowerShell 创建 JSON，必须显式 `Set-Content -Encoding utf8`。
- `qa.py confirm` 检测到连续替换问号或 Unicode 替换字符等明显编码损坏时必须拒绝写入，不得把损坏回答作为 Evidence；普通单个问号不阻断。
- 已确认内容必须进入后续需求分析、测试用例和 Evidence；仍适用于当前来源的问题不得重复询问或在生成阶段重新制造。
- 用户确认新增、排除或覆盖执行范围、入口、字段、行为、场景或测试排除项时，必须更新最终 Requirement Fact Inventory；被新确认替代的旧 Fact 删除 required 约束或标记为 `superseded`，不得与新结论同时强制覆盖。
- 已确认结论与新来源冲突时，应基于真实冲突重新阻断，不得静默覆盖用户回答。
