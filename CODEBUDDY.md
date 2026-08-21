# CodeBuddy QA 统一入口

@AGENTS.md

本文件只负责 CodeBuddy 适配。开始任务时完整读取仓库根目录 `AGENTS.md`，并按其中的四个工作流路由读取根目录 `skills/<skill-name>/SKILL.md`。

`.codebuddy/skills/` 仅提供七个同名发现包装：四个正式用户工作流、一个内部产物校验支撑、一个只读 WorkflowPlan 规划入口和一个通用质量风险分析能力。包装与正式 Skill 冲突时，始终以根目录 `AGENTS.md`、`skills/` 和 `rules/` 为准；不得在 CodeBuddy 适配层复制或改写规则、脚本、输出定义或 XMind 结构。

CodeBuddy 保存用户确认时同样遵循正式 Skill：使用 UTF-8/UTF-8-SIG JSON 和 `qa.py confirm --record-file`，不得使用 PowerShell stdin 管道传递非 ASCII 内容。

修改框架后，维护者使用 `python scripts/qa_repo.py release` 执行统一发布校验。
