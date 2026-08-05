# QA 框架重构第二阶段：Skill 与双工具路由

日期：2026-08-05  
分支：`refactor/qa-framework-v6`  
前提：第一阶段 `rules/core/xmind-structure.md` 与机器结构基线保持不变。

## 四个正式工作流边界

| 正式 Skill | 输入 | 默认输出 | Blocking/停止条件 |
|---|---|---|---|
| `qa-requirement-review` | 当前需求、已有确认、业务补充 | 事实摘要、集中 blocking、非阻塞风险/建议、初步测试范围、ready/blocked | 仅缺失会改变范围、入口、步骤、预期、成败标准、权限、指标或模拟/正式范围时 blocking；预审不生成文件或用例。 |
| `qa-requirement-analysis` | 当前需求、确认、可选明确 Diff 结论 | 需求目标、业务范围、事实/确认、功能/数据/权限/接口/指标影响、风险、回归范围、策略建议 | 业务 blocking 未解决则转预审并停止；“只分析”不生成 Testcase/XMind。 |
| `qa-testcase-design` | 需求、确认、可选分析/Diff、一个命中 Profile | Local 五文件及真实校验状态 | blocking 未解决、Evidence 不真实、步骤不可执行、预期不可观察或正式校验首次失败时停止；不修补重试。 |
| `qa-code-diff-analysis` | Git 工作区/暂存区、Commit/范围、PR 或环境代码对比，可选需求 | 变更摘要、文件/模块、逻辑变化、风险、测试点、回归范围、待确认逻辑、不受影响依据 | 比较范围或证据不足时如实标记；默认不生成 XMind，只有明确要求才交接 testcase-design。 |

每个正式 Skill 都提供中文自然语言触发示例，用户不需要知道 Requirement/Risk/Testcase Model、Outline 字段或 CLI 参数。

## 共享规则引用图

```text
AGENTS.md
├─ qa-requirement-review
│  ├─ confirmation-gate
│  ├─ evidence-rules
│  └─ requirement-quality
├─ qa-requirement-analysis
│  ├─ confirmation-gate / evidence-rules / requirement-quality
│  └─ analysis-report-contract
├─ qa-testcase-design
│  ├─ confirmation-gate / evidence-rules / requirement-quality
│  ├─ testcase-quality-rules / traceability-rules
│  ├─ xmind-structure (唯一展示结构)
│  └─ artifact-governance-rules
└─ qa-code-diff-analysis
   ├─ diff-impact-rules / evidence-rules / confirmation-gate
   ├─ requirement-quality / traceability-rules
   └─ analysis-report-contract
```

所有四个正式 Skill 都引用 `xmind-structure.md` 作为保护边界；只有 testcase-design 负责调用生成链，其他 Skill 不定义结构模板。`rules/templates/qa-generation-runtime-contract.md` 保留为当前实现的精简运行契约，不替代上述共享业务规则。

## 当前 Skill 分类与迁移

| Skill | 第二阶段分类 | 处理方式 | 后续 |
|---|---|---|---|
| `qa-requirement-review` | 正式用户入口 | 新增 | 长期保留 |
| `qa-requirement-analysis` | 正式用户入口 | 收窄为默认只分析，组合请求再交接用例 | 长期保留 |
| `qa-testcase-design` | 正式用户入口 | 明确唯一 XMind 生成入口，引用冻结契约 | 长期保留 |
| `qa-code-diff-analysis` | 正式用户入口 | 新增并引用共享 Diff 规则 | 长期保留 |
| `qa-artifact-validation` | 内部支撑 | 由 testcase-design 调用，继续保留验证能力 | 不作为主要用户工作流 |
| `qa-knowledge-management` | 可选能力 | 仅明确知识/DDL/数据验证任务触发 | 从默认核心链解耦 |
| `qa-api-automation` | 可选能力 | 仅明确接口自动化产物触发 | 从默认核心链解耦 |

原六个 Skill 中：Requirement 和 Testcase 升级为正式入口；Artifact 为内部支撑；Knowledge/API 为可选；旧 Diff 为兼容迁移入口。没有为了数量删除有价值能力。

## Codex 与 CodeBuddy 路由

Codex 通过 `AGENTS.md` 路由四个正式根 Skill。CodeBuddy 通过 `CODEBUDDY.md` 的 `@AGENTS.md` 导入同一入口，并由 `.codebuddy/skills/<name>/SKILL.md` 指向根 Skill。

每个根 Skill（包括内部、可选和兼容 Skill）都有同名包装，frontmatter 名称/描述一致。包装不复制流程、共享规则、XMind 结构或输出定义；正式业务规则只在根 `skills/**` 与 `rules/**` 维护。

CodeBuddy 包装分类与根 Skill 完全相同：四个正式用户入口、一个内部支撑、两个可选能力、一个旧兼容入口。

## XMind 结构保护

- `qa-testcase-design` 强制引用第一阶段唯一 `rules/core/xmind-structure.md`，不保存独立层级模板。
- 四个正式 Skill 均引用该契约作为不可变边界；AGENTS 和 CodeBuddy 包装不包含第二棵树。
- 静态测试检查正式四入口、唯一结构引用、包装薄度、旧入口转发、八维顺序和固定标签节点缺失。
- 第一阶段机器基线继续校验 Markdown 纯列表/四空格、固定八维、TC###、单/多入口和单步骤多预期。
- 本阶段没有改动 `qa_pipeline.py`、`qa_artifact_builder.py`、`qa_model_normalizer.py`、`qa_validation.py`、`qa_contracts.py` 或 `md_to_xmind.py`。

因此八维仍为功能、数据、异常、权限、导出、兼容性、回归、SQL验证；仍未新增“前置条件”“操作步骤”“预期结果”“优先级”固定节点。

## 当前 CLI 与目标 CLI

当前真实可用命令：

- `qa.py confirm`
- `qa.py preflight`
- `qa.py build`
- `qa.py validate`
- `qa.py archive`
- `qa.py regression`

目标但尚未实现：

- `qa.py review`
- `qa.py analyze`
- `qa.py diff`

本阶段只在 `scripts/README.md` 标记差异，没有修改 `qa.py`，也没有声称目标命令已经可用。

## 第三阶段建议改造范围

1. 在不改变 `build/archive/validate` 的前提下，为 `review/analyze/diff` 设计只读输入输出契约和 CLI 路由测试。
2. 先复用现有 Evidence、Confirmation 与 Analysis Report 能力实现 `review`/`analyze`，不得引入持久状态机或新业务模型要求。
3. 将旧 Diff 入口的外部调用方迁移至 `qa-code-diff-analysis`，确认零调用后再删除兼容目录。
4. 为 Diff 输出建立最小 canonical 视图，避免重复 Requirement/Risk/Evidence 字段；只有用户明确要求才交给 build。
5. 保持 `qa.py build`、唯一 Ordered Outline、Local 五文件和 Formal 行为完全不变；每个小步运行第一阶段结构基线和双适配静态测试。
6. 将 Artifact、Knowledge、API Automation 的用户发现文案与内部调用边界进一步分离，但不删除能力。

## 本阶段文件范围与验证

本阶段仅新增/调整规则文档、Skill、CodeBuddy 包装、入口/README、静态测试和本报告。没有执行真实需求构建，没有写入 `qa-output` 或真实语义 JSON。

验证结果：

- `python -m compileall -q scripts tests`：通过。
- `python -m unittest discover -s tests -v`：677 项通过，0 失败；第一阶段结构基线继续通过。
- `python scripts/qa_repo.py release`：通过，并再次运行 677 项测试。
- `git diff --check`：通过；只有工作区既有文件的 LF/CRLF 提示。
- 无 `.qa-work`；`qa-output` 最近时间仍为 2026-08-05 11:27:55，没有本阶段新产物。

最终仍位于 `refactor/qa-framework-v6`，未提交、未 Push、未创建 PR。受保护实现文件在当前 Git diff 中的修改均已存在于第二阶段开始前；本阶段未编辑这些文件。
