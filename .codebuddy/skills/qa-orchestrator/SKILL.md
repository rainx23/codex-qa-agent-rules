---
name: qa-orchestrator
description: 理解 QA 用户任务，基于 skill-meta.yaml 匹配能力并生成只读 WorkflowPlan，不执行任何 Skill。QA task understanding and metadata-driven workflow planning without execution.
---

# CodeBuddy Skill 适配入口

完整读取并执行仓库根目录的正式 Skill：

@${CODEBUDDY_SKILL_DIR}/../../../skills/qa-orchestrator/SKILL.md

上述文件是本 Skill 的唯一权威工作流正文。本包装只负责发现和路径适配，不复制 Metadata 匹配规则、WorkflowPlan 定义或执行流程。
