# 需求依据与用例来源追踪（Evidence Traceability）规则

- 每条最终 TC 至少引用一个可验证的需求依据（Evidence），并包含非空来源路径和原文摘录。
- 文本摘录只允许规范化换行和连续空白后做严格子串匹配，不做模糊或语义匹配。
- Evidence 中的 TC 集合和顺序必须与最终 Markdown/XMind 完全一致；不得使用全局 Evidence 代替逐 TC 引用。
- 图片、PDF、Office、XMind、ZIP 和未知扩展名作为二进制附加 Evidence 并记录哈希，但不能单独满足 TC 门禁。
- 来源记录稳定哈希，校验时复验文件存在、摘录和内容哈希。
- 需求原文、当前用户确认、Diff、代码上下文和用户明确附件可以作为来源；推断不得冒充已确认业务规则。
- 需求覆盖检查复用现有 `source_refs` 路径规范化、文本白名单和严格摘录校验；只在原始需求明确清单（Source Inventory）声明的片段中解析明确列表，再核对需求事实项和最终用例。用例来源追踪继续负责 `TC → Source → Hash`，不得建立第二套哈希系统。
- Profile、Skill、Core Rule 和 AGENTS 是设计规则而非 Requirement Fact 的业务 Evidence。
- `generation-report.md`、`evidence-traceability.md`、最终用例、内部草稿、`.qa-work` 和回归结果不得作为业务来源。
- Formal 必须复制来源到归档 `evidence/`，Traceability 仅使用不可逃逸的归档相对路径，并以归档副本重新验证。
- 进入正式生成后，当前 `requirement-source.md`、`user-confirmation.md` 和用户附件副本冻结；技术 Lint 失败只能修正 `build-draft.json`，不得改写 Evidence、摘录或业务事实来通过校验。只有用户新增信息、回答 Blocking 或明确纠正原需求时，才重新整理 Evidence 并同步 Source Inventory 与 Requirement Facts 后重新开始。
- Requirement Analysis Candidate 必须使用单一 `source_ref` 保留该来源对应的原始 `value`；多个来源不得先压缩为一个共同 `source_refs` 后再判断冲突。Candidate 仅用于形成 Final Fact 前的比较，不替代最终 TC 的 Evidence 追踪。
- Evidence保留历史，Confirmation裁决当前真相。已裁决semantic slot的旧conflicting Evidence继续用于Traceability和分析报告，但不得覆盖`normalized_conclusion`、重新生成required Final Fact或改变Generation范围；裁决写入`user-confirmation.md`并由resolved Final Requirement Facts承接，不反写`requirement-source.md`。
- 具有明确章节结构的禅道需求必须在同一原文来源内区分 Evidence Role：正式产品实现/规则章节标记为 Authoritative Requirement Evidence，背景/场景章节标记为 Context Evidence。两者均保留原文与 `source_ref` Traceability；Context Evidence进入既有“业务背景”或来源说明，但不能成为 required Requirement Fact、Scenario Contract、Source Inventory item 或正式 TC 的唯一业务依据。该角色区分不新增 Evidence 文件、哈希体系或 BuildDocument Schema。
