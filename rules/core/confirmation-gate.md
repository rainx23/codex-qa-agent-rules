# 必须先确认的问题（Blocking）门禁

- 只有缺失信息会改变测试范围、入口、动作、可观察预期、成败标准、权限、指标口径或模拟/正式范围时，才属于必须先确认的问题；它不是程序报错。
- 两个或多个当前有效 Evidence 对执行范围、页面/入口、行为、预期结果、权限、指标/计算口径、成败标准或其他会改变测试设计的业务事实给出互不兼容且无法同时成立的结论时，必须 Blocking；不得因某个来源更具体、更宽、更晚、顺序靠后、看起来更合理或更像最终说明而自行选择。
- 需求要求验证边界但未说明有效范围、边界是否包含或超界结果时，集中询问：“请补充字段的最小值、最大值、边界是否包含，以及超出范围后的处理方式。”不得用“按边界规则接受或提示”代替确认。
- 需求要求验证指标但未说明计算公式、统计范围或其他可判断结果的规则时，集中询问：“请补充指标的计算公式、统计范围或其他可用于判断结果正确性的明确规则。”该确认不等于要求提供 SQL。
- 存在阻断问题时必须完整扫描后一次集中提问，并停止分析后的生成链；确认前不得生成测试用例、Markdown、XMind、Manifest 或 Index。
- 不影响明确主链路的局部风险和建议可以记录但不阻断，不得把内部字段、格式或措辞问题升级为用户 blocking。
- Agent 不得自行替用户确认，也不得把推断、默认值或用户未回答事项写成已确认事实；用户裁决前只能记录冲突，不得通过选择、合并、扩大、缩小或重写 Evidence 将冲突规范化为单一 Requirement Fact。
- 用户回答通过`qa.py confirm --record-file <utf8-json-file>`一次保存全部记录。文件内容是一个record对象或对象数组；机器字段唯一映射为：确认编号 → `confirmation_id`、原Blocking问题 → `question`、用户原始回答（本轮真实回答）→ `user_answer`、规范化业务结论 → `normalized_conclusion`；四项均为required非空字符串，`confirmation_id`在当前批次唯一。`captured_at`和`source_type`由CLI生成，不进入record。
- Normal Generation只写一次UTF-8/UTF-8-SIG临时record文件并调用一次Confirm；CLI成功后自行删除该消费型输入，Agent不得直接写`user-confirmation.md`、手工Delete或Remove-Item，也不得使用其他参数或管道传递Confirmation records。
- `qa.py confirm` 检测到连续替换问号或 Unicode 替换字符等明显编码损坏时必须拒绝写入，不得把损坏回答作为 Evidence；普通单个问号不阻断。
- 已确认内容必须进入后续需求分析、测试用例和 Evidence；仍适用于当前来源的问题不得重复询问或在生成阶段重新制造。
- 用户确认新增、排除或覆盖执行范围、入口、字段、行为、场景或测试排除项时，必须更新最终 Requirement Fact Inventory；被新确认替代的旧 Fact 删除 required 约束或标记为 `superseded`，不得与新结论同时强制覆盖。
- 已确认结论与新来源冲突时，应基于真实冲突重新阻断，不得静默覆盖用户回答。
- Final Requirement Fact 形成前必须完成同槽位 Candidate 比较；`conflict` 或 `unknown` 且 `material_impact=true` 时，候选组必须提供对应 Blocking 问题，顶层 Blocking 必须保留该问题，并且不得同时产生该槽位的 required Final Fact。
- 用户确认可作为 `confirmation` Candidate 完成裁决；全部候选组为 `consistent`/`compatible` 且没有其他 Blocking 时直接进入 Generation，不得要求无意义确认。
- 用户回复后先逐项判断当前Blocking覆盖情况。只回答部分问题时，保留已回答结论、仅询问剩余Blocking，不调用正式Confirm且不进入Generation；全部问题明确解决后，先完成Candidate和Final Fact裁决，再把全部Question→User Answer→Normalized Conclusion组成一个record数组，执行一次Confirm。
- 若原任务包含生成测试用例、当前Blocking全部清零、Confirmation一次写入成功且用户未明确要求暂停，则完整回答本身即表示恢复原任务，必须同轮自动进入Generation，不得再次询问“是否继续生成”。用户明确说暂停、先不生成、只更新分析或稍后确认时才停止自动Handoff。
- 对已由用户确认裁决的`semantic_slot`，`user_confirmation`高于旧conflicting Evidence：确认结论直接形成当前Final Requirement Facts，旧Candidate/Evidence只保留历史冲突与Traceability，不得再次参与Final Fact归一化、范围重算或testcase-design推导。确认后不得重写或全文重读`requirement-source.md`，也不得重新执行Preflight或Candidate Detection来解释已裁决槽位。
