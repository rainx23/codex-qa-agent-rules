# QA 框架重构第六阶段报告

日期：2026-08-05  
版本：7.0.0  
分支：`refactor/qa-framework-v6`

## 1. 七类能力删除结论

接口自动化、知识管理、执行实例、测试价值评分、独立 DDL/SQL 工具链、禅道专项 Profile、Schema 导出均已物理删除；未移动到 optional，未保留 alias、deprecated 包装或兼容 CLI。当前活动代码、Skill、规则、测试、文档和 CI 的相关关键词审计为 0；仅 CHANGELOG、历史报告和本报告保留删除记录。

## 2. Skill 与 CodeBuddy

删除 `qa-api-automation`、`qa-knowledge-management` 及两个同名 CodeBuddy 包装。最终只保留四个正式 Skill：

- `qa-requirement-review`
- `qa-requirement-analysis`
- `qa-testcase-design`
- `qa-code-diff-analysis`

内部支撑只保留 `qa-artifact-validation`。正式 Skill 与五个 CodeBuddy 包装名称、description 和唯一权威引用通过一致性测试。

## 3. 删除的 Python

本阶段删除 19 个 Python 文件：知识草稿/索引/搜索/校验，API Excel 生成与 Artifact 校验，Execution 校验，DDL 解析/比较，SQL 标识符/Style/Artifact 校验，价值评分 CLI，禅道章节解析，旧模式与编码修复工具，以及 `qa_contracts.py`。

`qa_contracts.py` 已完全删除。长期真实调用的八维、TC 正则和少量 XMind 质量常量迁入现有 `qa_validation.py`；没有新增文件或第二个 Validator。

`qa_validation.py` 从约 1,450 行收缩为约 1,069 行，只保留 Markdown/XMind 解析、质量、入口结构、TC 连续编号、完整树和 Workbook 一致性。BuildDocument Preflight、Confirmation、五文件、Evidence 哈希、临时残留和 Formal 最小校验仍由现有 `qa_core.validation` 承担。

## 4. Rules、Profile 与 Template

删除 API 自动化、Execution、独立 SQL、旧结构模型、旧对话交付、旧规则权威、旧 canonical JSON 等规则；删除自动化/SQL/禅道 Profile 和旧多模型 Template。Evidence、Artifact、Testcase Quality、Traceability 已收缩到当前五文件主链。

`rules/core/xmind-structure.md` 保持唯一结构权威；八个维度和顺序、`TC###`、纯列表、四空格、单/多/共享入口、步骤到多预期以及禁止固定字段节点均未改变。

## 5. 测试与 Fixture/Golden

删除 API、知识、Execution、价值评分、DDL/SQL、禅道及无调用的旧反幻觉/模型/Formal/报告 Fixture 与对应测试。保留 raw input、BuildDocument、Evidence 哈希、只读 Diff、Skill 路由、Local、Formal、XMind 转换与冻结结构测试。

- 测试 Python：15 → 13。
- 全量测试：133 → 104。
- Fixture JSON：131 → 33。
- Golden JSON：2 → 2。

## 6. CLI、CI 与 release

删除全部专属脚本 CLI 和 `qa_repo.py schema-export`。调用 schema-export 现在由 argparse 返回未知命令。CI 不再运行 API、知识、Execution、评分、独立 SQL、禅道或 Schema 检查。

release 最终检查编译、核心测试、12+4 回归、五个 Skill/包装、XMind、Local、Formal、review/analyze/diff、文档版本、旧引用和 `.qa-work`。

## 7. Formal 精简

Formal 保留五个核心文件、最小 Manifest、Index、delivery summary、真实 Evidence 和 archive audit。回归结果：核心 Preflight=1、XMind=1、Formal 额外 Preflight=0、额外 XMind=0；归档中只有一个 Workbook。不存在被删除能力的字段或 Bundle。

## 8. SQL 验证保留方式

“SQL验证”仍是第八个正式维度。普通需求分析根据用户提供的表、字段、计算口径识别数据库影响；Diff 分析根据 SQL 文件或片段变更产生测试影响；Testcase Design 可生成 SQL 验证测试点。实现不依赖独立 Parser、Comparator、Style、Artifact、Identifier 或知识库。

## 9. 四个正式工作流

review、analyze、diff 的只读原子发布测试通过；testcase-design 的默认 build、目录 validate 和显式 archive 通过。所有帮助入口可用，删除命令不可用。

## 10. 12+4 回归

成功 12/12，正确阻断 4/4，非预期失败 0，错误阻断 0，临时残留 0。每个成功样例 Preflight=1、XMind=1、严格五文件。

## 11. 三个真实任务

- tygb：2 条用例；`ENTRY_NAME_DERIVED` Warning 不阻断；严格五文件。
- hover-permission：7 条用例、13 个共享入口；权限、指标、零/负/大数边界保留；严格五文件。
- 555497：12 条用例；当前确认已加载，时间边界不阻断，旧 ID 未进入 XMind，SQL 仅作为普通建议/测试依据；严格五文件。

三个输出均通过 `qa.py validate`，Evidence 路径存在且 SHA-256 一致。

## 12. 规模对比

| 指标 | 第五阶段 | 第六阶段 | 变化 |
|---|---:|---:|---:|
| 仓库文件 | 399 | 189 | -210 |
| scripts Python | 32 | 13 | -19 |
| scripts Python 行数 | 9,080 | 2,561 | -6,519 |
| 核心 Python | 约 20 | 11 | -9 |
| 测试 Python | 15 | 13 | -2 |
| Fixture JSON | 131 | 33 | -98 |
| Golden JSON | 2 | 2 | 0 |
| rules 文件 | 约 33 | 20 | -13 |
| Skill | 7 | 5 | -2 |
| CodeBuddy 包装 | 7 | 5 | -2 |
| 全量测试 | 133 | 104 | -29 |

最终 release 执行时长为 18.09 秒，状态 passed。

## 13. 当前 Python 文件与职责

| 文件 | 职责 |
|---|---|
| `file_hash_utils.py` | 文本换行归一化与二进制/多文件稳定哈希 |
| `md_to_xmind.py` | 冻结 Markdown 树转换 XMind Workbook |
| `qa.py` | review/analyze/diff/build/validate/archive/regression CLI |
| `qa_pipeline.py` | Formal 最小归档、原子发布和 Index |
| `qa_readonly_workflows.py` | 三个只读工作流 |
| `qa_repo.py` | 核心 release、CI、文档和旧引用门禁 |
| `qa_validation.py` | Markdown/XMind 核心质量和完整树校验 |
| `validate_repository_docs.py` | README、版本、Skill/包装一致性 |
| `qa_core/document.py` | 单一 BuildDocument 内存根 |
| `qa_core/build.py` | 原始输入到 Local 五文件的一次事务 |
| `qa_core/rendering.py` | 分析、Outline、Evidence、阶段报告渲染 |
| `qa_core/validation.py` | 规范化、Preflight、五文件、Evidence 哈希校验 |
| `qa_core/__init__.py` | 核心公开导出 |

## 14. Git 状态

当前工作树包含第一至第六阶段累计未提交改动：40 个 modified、312 个 deleted、25 个 untracked 状态项。未 commit、未 push、未创建 PR；`.qa-work` 不存在。
