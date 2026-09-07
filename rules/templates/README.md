# QA 运行契约模板

## 目录定位

本目录只保存 CodeBuddy 与 Codex 正式生成时使用的精简运行契约，不保存源模型副本或生成后的 JSON Schema。

## 主要内容

- [qa-generation-runtime-contract.md](qa-generation-runtime-contract.md)：正式生成、Pre-Normalization Candidate Fact Guard、校验和归档共享的低冗余运行 Contract。

## 使用入口

正式 Skill 按需引用上述运行契约；普通用户无需直接维护。

## 维护约束

- README 只列出当前真实存在的 active Contract。
- Contract 更新后必须执行 `python scripts/qa_repo.py release`。
