# 产物治理规则

Local 只允许分析报告、XMind Markdown、唯一 Workbook、Evidence traceability、generation report 五文件。

Formal 只在用户明确要求时生成，复用一次 Local 核心构建，并追加最小 Manifest、Index、归档摘要、Evidence 副本与审计计数。Manifest 只记录版本、状态、核心文件哈希、来源哈希、Preflight 与 XMind 次数。Evidence 必须复制到归档内并使用不可逃逸的相对路径；临时归档自包含校验通过后才与 Index 原子发布，失败必须回滚本次归档并保持 Index 不变。

所有发布使用同父目录暂存后原子替换。输出目录必须为空；失败不得留下半成品、临时脚本、`.qa-work` 或第二个 XMind。
