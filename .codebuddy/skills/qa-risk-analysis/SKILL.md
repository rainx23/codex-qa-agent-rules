---
name: qa-risk-analysis
description: 根据 RequirementModel 识别通用软件质量风险并输出六字段 RiskModel，不生成或执行测试。Analyze general software quality risks and testing focus without domain-specific rules.
---

# CodeBuddy Skill 适配入口

完整读取并执行仓库根目录的正式 Skill：

@${CODEBUDDY_SKILL_DIR}/../../../skills/qa-risk-analysis/SKILL.md

上述文件是本 Skill 的唯一权威工作流正文。本包装只负责发现和路径适配，不复制 RiskModel、风险分类或分析流程。
