---
name: qa-artifact-validation
description: 用于校验 QA 分析报告、XMind Markdown、XMind Workbook、Manifest、索引、镜像规则树和发布就绪状态。适用于校验、转换、发布、索引及 QA 规则或测试用例产物的最终验收。Artifact validation, XMind validation, manifest, index, workbook conversion and release readiness.
---

# QA 测试产物校验（QA Artifact Validation）

模型校验职责分离：`validate_schemas.py` 只用于规则发布和 CI；普通测试用例生成只校验本次 Requirement/Diff Model、Risk Coverage Matrix、Testcase Model、XMind Markdown 和 Workbook。默认 Profile 为 Local，用户无需声明 local；“正式 XMind”仍是 Local 可交付 Workbook。只有用户明确要求“正式归档”“formal 模式”“生成 Manifest”“更新 testcases/index.md”“生成 Evidence Bundle”或“执行完整归档 Audit”时才进入 Formal，不得询问用户选择模式。两个 Profile 共用同一套核心构建逻辑。

将本 Skill 的根目录解析为当前 `SKILL.md` 向上两级的仓库根目录。

开始校验前完整读取 `../../rules/core/conversation-delivery-contract.md`，并将聊天回复视为正式交付的一部分。
正式生成阶段复用已加载的 `../../rules/templates/qa-generation-runtime-contract.md` 与 `../../rules/templates/qa-source-models.md`，不重复读取 README、发布文档或生成 Schema。

## 执行流程

1. 读取 `../../rules/core/analysis-report-contract.md`，识别报告模式并校验本次分析报告。
2. 正式模型生成完成后，在同一 Python 进程中一次加载 Requirement/Diff Model、Risk Coverage Matrix 和 Testcase Model，复用同一批内存对象执行结构、Evidence、条件矩阵、跨模型 ID、入口覆盖、测试维度和步骤预期校验。
3. XMind Markdown 只解析一次，并复用同一个 Outline 完成结构、质量、追踪和 Workbook 转换。
4. 使用同一批模型和 Outline 校验报告、风险矩阵、Testcase Model 与 Markdown 的一致性。每个 TC 必须有明确需求或风险映射、真实业务入口、具体步骤和可观察预期。
5. 当前模型和 Markdown 校验通过后生成 Workbook，并递归比较 Markdown 与 Workbook 的完整树：根节点、所有节点标题、子节点数量、顺序和父子层级。
6. Requirement Model、Risk Matrix、Testcase Model、Markdown 和唯一 Workbook 全部通过后，本次 Local 测试用例任务即完成；使用现有 `validate_task.py --profile local` 校验核心模型、报告、Markdown、Workbook、顺序、导航和一致性，不得临时生成 Manifest。
   - 原始任务同时要求需求分析和测试用例时，Requirement Analysis Model、Risk Coverage Matrix、Testcase Model、XMind Markdown 和 Workbook 缺少任一项不得声明完成；Manifest 和 Index 仅在显式归档任务中属于完成条件。
7. 普通测试用例任务不得生成 Manifest，不得更新或校验 `testcases/index.md`，不得读取历史 testcase，不得生成 Pipeline Audit，也不得执行 `git diff --check`。
8. 只有用户明确要求归档，且具体表达为正式归档、`formal` 模式、生成 Manifest、更新 Index、生成 Evidence Bundle 或执行完整归档 Audit 时，才在当前用例链全部通过后继续 Formal：
   - 生成并校验 Manifest；
   - 原子更新当前 Index 记录；
   - 运行一次 `validate_task.py`；
   - 使用 `../../scripts/render_delivery_summary.py --manifest <manifest.json> --check` 生成确定性归档摘要，并使用 `validate_delivery_summary.py` 复验；该摘要作为显式归档任务的最终聊天回复主体。
   - 按需生成 Pipeline Audit 和归档摘要。
   - 普通测试用例任务不调用 Manifest 摘要渲染器。
9. 修改规则、Skill、Schema、脚本、测试、版本或 CI 时，仍运行 `python ../../scripts/validate_release.py`，该命令属于规则仓库发布校验，不属于业务用例生成。
10. 任一当前质量校验首次失败后立即停止。禁止空模型初始化、JSON Patch、`replace_in_file`、源模型 patch、正式产物 patch、自动修复后重跑或重复执行相同校验。
   - Validator 返回错误时必须立即非零退出；不得继续发布、更新 Index 或生成成功 Summary。Summary、Manifest 与 Audit 状态必须来自真实校验结果。
   - 临时内容只写入 `.qa-work/<task-id>/<run-id>/` 并默认清理；输出目录执行 Profile 白名单、临时 Python、重复 XMind 与 `*_workbook.xmind` 门禁。
11. 没有对应知识、SQL、接口自动化或归档产物时，不得搜索默认文件或增加无关调用。
12. 日常任务只读取用户明确提供的本次输入；历史 testcase、Manifest、Index、Audit、Markdown 和 XMind 只有用户明确要求复用或对比时才允许读取。

## 可选 Testcase Value Assessment 校验

- Risk Coverage Matrix 和 Testcase Model 均校验通过后，可按用户要求校验独立 Testcase Value Assessment Model。
- 用户未提供 Assessment 时不搜索默认文件、不报缺失错误、不增加 warning，也不影响现有产物验收。
- Assessment 的结构、引用、Hash 或持久化重算错误返回非零退出码；普通 warning/suggestion 不得自动修改用例。

保留历史产物。除非操作已版本化或得到明确授权，不修复或覆盖已有产物。日常任务不得默认读取历史 testcase；全量历史复验只属于发布门禁。
