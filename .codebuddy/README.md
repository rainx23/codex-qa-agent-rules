# CodeBuddy Skills

## 目录定位

`.codebuddy/skills` 与根目录正式 `skills/` 保持一一对应，只保留同名薄包装。包装通过 `@${CODEBUDDY_SKILL_DIR}` 引用正式 Skill，不复制规则；正式 Skill 是唯一权威正文。

## 维护约束

包装名称与 description 必须和正式 Skill 完全一致，不得增加独立逻辑。
