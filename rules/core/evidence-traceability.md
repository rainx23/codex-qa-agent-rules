# Evidence 与追踪规则

- 每条最终 TC 至少引用一个可验证文本来源，并包含非空来源路径和原文摘录。
- 文本摘录只允许规范化换行和连续空白后做严格子串匹配，不做模糊或语义匹配。
- Evidence 中的 TC 集合和顺序必须与最终 Markdown/XMind 完全一致；不得使用全局 Evidence 代替逐 TC 引用。
- 图片、PDF、Office、XMind、ZIP 和未知扩展名作为二进制附加 Evidence 并记录哈希，但不能单独满足 TC 门禁。
- 来源记录稳定哈希，校验时复验文件存在、摘录和内容哈希。
- 需求原文、当前用户确认、Diff、代码上下文和用户明确附件可以作为来源；推断不得冒充已确认业务规则。
- Requirement Coverage Contract 复用相同 source path、excerpt、白名单与严格子串校验，建立 `Source → Requirement Fact → Planning/TC` 链；现有 Traceability 继续负责 `TC → Source → Hash`，两者不得互相替代或建立第二套哈希系统。
- Profile、Skill、Core Rule 和 AGENTS 是设计规则而非 Requirement Fact 的业务 Evidence。
- `generation-report.md`、`evidence-traceability.md`、最终用例、内部草稿、`.qa-work` 和回归结果不得作为业务来源。
- Formal 必须复制来源到归档 `evidence/`，Traceability 仅使用不可逃逸的归档相对路径，并以归档副本重新验证。
