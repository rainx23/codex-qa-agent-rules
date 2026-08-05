# Codex QA Agent Rules

这是一个同时支持 Codex 和 CodeBuddy 的 QA 分析与测试用例框架。普通用户只需用自然语言提供当前需求目录或代码比较范围，即可完成需求预审、需求分析、正式测试用例/XMind 生成，以及代码 Diff 测试影响分析；不需要手工运行命令或维护内部数据结构。

## 用自然语言开始

### 完整测试用例与 XMind

> 根据 `D:\qa-test-workspace\qa-inputs\tygb-rename-20260805` 分析需求并编写测试用例。存在真正待确认点时先集中确认；确认完成后生成并校验正式 XMind。

### 需求预审

> 预审 `D:\qa-test-workspace\qa-inputs\555497`，分析需求事实、冲突、遗漏和真正需要确认的问题，暂时不要生成测试用例。

### 正式需求分析

> 分析 `D:\qa-test-workspace\qa-inputs\555497` 的业务范围、功能、数据、权限、接口、指标、风险和回归范围，只输出需求分析报告。

### 代码 Diff 分析

> 分析当前仓库相对于 `main` 的代码 Diff，输出代码影响、风险、测试点和回归范围。

### 确认后继续生成

> 该需求的确认内容已经补充完成。请读取需求目录中的用户确认，继续生成并校验正式测试用例 XMind。

Codex 与 CodeBuddy 会把这些请求路由到同一套正式 Skills 和 `rules/core` 规则。Agent 负责内部生成与校验；用户不需要创建草稿、填写内部对象、维护语义 JSON、选择引擎或理解内部渲染流程。

## 正式输出

默认 Local 交付严格包含五个文件：

1. `requirement-analysis-report.md`
2. `testcase.xmind.md`
3. 唯一的 `testcase.xmind`
4. `evidence-traceability.md`
5. `generation-report.md`

只有明确要求归档时才生成 Formal 扩展。正式 XMind 的唯一结构来源是 [xmind-structure.md](rules/core/xmind-structure.md)，固定维度为功能、数据、异常、权限、导出、兼容性、回归、SQL验证。

## 5 个 QA Skills

- [需求预审](skills/qa-requirement-review/SKILL.md)
- [需求分析](skills/qa-requirement-analysis/SKILL.md)
- [测试用例与 XMind](skills/qa-testcase-design/SKILL.md)
- [代码 Diff 测试分析](skills/qa-code-diff-analysis/SKILL.md)

[产物校验](skills/qa-artifact-validation/SKILL.md)是测试用例工作流的内部支撑。`.codebuddy/skills` 只提供同名薄包装，正式 Skill 始终是唯一权威正文。

## 维护者与调试

以下命令仅供框架维护、自动化验证和故障定位，普通用户无需手工执行：

```text
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/qa.py regression
python scripts/qa_repo.py release
git diff --check
```

CLI 详情见 [scripts/README.md](scripts/README.md)，版本见 [RULE_VERSION](RULE_VERSION)，历史见 [CHANGELOG.md](CHANGELOG.md)。
