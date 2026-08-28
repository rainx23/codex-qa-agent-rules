# CodeBuddy QA 统一入口

@AGENTS.md

本文件只负责 CodeBuddy 适配。开始任务时完整读取仓库根目录 `AGENTS.md`，并按其中的四个工作流路由读取根目录 `skills/<skill-name>/SKILL.md`。组合请求不得同时激活多个正式 Skill：先只激活 `qa-requirement-analysis`，Blocking 清零后才激活 `qa-testcase-design`。

`.codebuddy/skills/` 仅提供七个同名发现包装；平台适配只能增强约束，不是正确性前提。忽略`.codebuddy/**`后，根目录`AGENTS.md`、`skills/`、`rules/`、Runtime Contract和Core仍构成完整协议；适配层不得复制或改写业务规则、Schema、门禁或产物标准。

CodeBuddy 保存用户确认时同样遵循正式 Skill：使用 UTF-8/UTF-8-SIG JSON 和 `qa.py confirm --record-file`，不得使用 PowerShell stdin 管道传递非 ASCII 内容。

修改框架后，维护者使用 `python scripts/qa_repo.py release` 执行统一发布校验。
