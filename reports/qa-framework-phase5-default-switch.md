# QA 框架重构第五阶段报告

日期：2026-08-05  
版本：6.0.0

## 结论

v6 `BuildDocument` 最小核心已切换为默认测试用例生成链。Local、Validate、Formal 均从原始需求目录开始，不再依赖 Requirement/Risk/Testcase/Outline 多模型 JSON；XMind Markdown 与 Workbook 继续使用冻结结构和既有转换、完整树校验。

## 正式 CLI

- `qa.py build --input <raw-input-dir> --output <empty-output-dir>`：唯一 Local 默认链；`--draft-file` 为隐藏的 Agent 内部交接参数。
- `qa.py validate --input <five-file-dir>`：严格校验五文件、唯一 XMind、完整树、Evidence 路径、八阶段计数与临时残留。
- `qa.py archive --input <raw-input-dir> --output <archive-dir> --index <index.md>`：调用一次核心构建，再追加 Manifest、Index、Summary、Evidence 与审计。
- `--engine` 已删除并由 argparse 作为未知参数拒绝。

## 核心链与 Formal 契约

一次成功构建的 `input_read`、`draft_load`、`normalization`、`preflight`、`markdown_render`、`xmind`、`final_validation`、`publish` 均为 1。Formal 审计记录 `formal_preflight_count=0`、`additional_xmind_count=0`，归档中只存在一个 Workbook。

Local 固定输出：

1. `requirement-analysis-report.md`
2. `testcase.xmind.md`
3. `testcase.xmind`
4. `evidence-traceability.md`
5. `generation-report.md`

## 回归覆盖

原始输入回归共 16 案：

- 12 个成功场景：简单字段、多入口、共享范围、权限确认、文案指标、单入口直达、模拟正式任务、数值边界、多步骤预期、显式 SQL、无 SQL 指标、Diff 转测试点。
- 4 个阻断场景：缺少 requirement source、未解决 blocking、Evidence 文件缺失、不可执行步骤。

结果：成功 12/12，正确阻断 4/4，意外失败 0，临时残留 0。

## 物理清理

| 指标 | 第四阶段基线 | 第五阶段结果 | 变化 |
|---|---:|---:|---:|
| scripts Python 文件 | 41 | 32 | -9 |
| scripts Python 行数 | 16,932 | 9,080 | -7,852 |
| 测试 Python 文件 | 52 | 15 | -37 |
| Fixture/Golden JSON | 164 | 133 | 净 -31 |
| 仓库文件（排除 .git/__pycache__） | 468 | 399 | -69 |

本阶段物理删除旧 JSON 54 个；新增最小 BuildDocument/expected 回归 JSON 后净减少 31 个。删除范围包括旧语义模型、Formal 多模型副本、运行时可重建的计算模型、完整文本 Golden 和对应兼容测试。

删除的主实现包括 `qa_model_normalizer.py`、`qa_artifact_builder.py`、`validate_models.py`、`validate_analysis_report.py`、旧 Manifest/Index/Delivery 渲染与验证器。保留 `qa_contracts.py`、`qa_validation.py` 以及 XMind 转换器，因为冻结结构校验和仍保留的可选能力仍有真实调用。

## 验证证据

- `python -m compileall -q scripts`：通过。
- `python -m unittest discover -s tests -v`：133 项通过。
- `python scripts/qa.py regression`：12 成功、4 正确阻断、0 残留。
- 三个默认 Local 实跑均生成严格五文件，并再次通过目录 Validate。
- 一个 Formal 实跑生成单一 XMind，Manifest 记录 preflight/xmind 各 1，审计确认 Formal 未重复执行。
- 根命令及 build/archive/validate help 已验证；带完整必需参数传入 `--engine v6` 返回未知参数。

实跑输出位于：

- `D:\qa-test-workspace\qa-output\phase5-simple`
- `D:\qa-test-workspace\qa-output\phase5-multi`
- `D:\qa-test-workspace\qa-output\phase5-permission`
- `D:\qa-test-workspace\qa-output\phase5-formal`

本阶段未提交、未推送、未创建 PR。
