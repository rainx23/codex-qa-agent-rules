# 版本历史

本文档记录影响规则行为、目录结构、使用方式、脚本能力、校验结果或产物契约的版本变化。

版本号唯一来源为根目录 [RULE_VERSION](RULE_VERSION)。历史信息只能依据 Git diff、提交、tag、Release、已有版本文件或用户确认补充；无法确认时必须明确标记，不得编造。

## [Unreleased]

### Added

- 为现有 5 个 QA Skills 增加同目录 `skill-meta.yaml`，统一描述名称、能力分类、输入输出、使用场景、硬依赖和弱关联；Metadata 仅接入仓库结构校验，不改变现有 Skill 路由、测试流程、生成逻辑或产物协议。
- 新增内部规划 Skill `qa-orchestrator`，按 capability、usage、description、priority 读取 Metadata 并生成抽象模型级 WorkflowPlan；规划结果不执行 Skill，`related_skills` 不自动进入计划。
- 新增通用质量风险分析 Skill `qa-risk-analysis`，执行 `RequirementModel → RiskModel` 的只读分析并覆盖七类软件质量风险；RiskModel 固定为六字段，不生成或执行测试，不修改 Artifact。
- `qa-testcase-design` 增加可选 RiskModel 输入，只通过内存 Risk Focus Pass 增强已有范围内的 Scenario Planning、Data Planning 和 Test Focus；无 RiskModel 时保持原行为，RiskModel 不进入 BuildDocument、产物、XMind、归档或校验流程。

### Fixed

- 正式 Build 准备阶段统一规范化 testcase、Requirement Fact 和 Scenario 的 Evidence `source_refs`，兼容 input-relative、仓库相对和绝对路径；来源不存在或存在多个精确候选时在 Artifact 生成前明确失败。
- Lint、Build 和 Archive 在 CLI 层统一解析并复用 Artifact Identity；未显式传 ID 且 input basename 无匹配时可恢复唯一 Draft，多候选或显式 ID 缺失时拒绝回退和猜测。

## [9.1.21] - 2026-09-07

### Fixed

- 修复 Single Entry Requirement Fact Planning：普通 TC 显式引用唯一 entry Fact 且入口名称在 `business_path` 或 `test_point` 中可识别时视为已规划，允许多个独立单入口 TC 分别承接不同入口；单个 TC 引用多个入口时仍必须使用 `entry_branches`。

## [9.1.20] - 2026-08-31

### Changed

- 增加Simple Requirement轻量策略：单主题、有限Facts/入口、预计不超过20条TC且无复杂链路/SQL/Debug时，每个规则全文最多读取一次、Runtime最多一次、README/CODEBUDDY与源码读取为0、Profile最多1个。
- 将AGENTS中已由正式Skill和Runtime承载的阶段读取、Draft/Evidence生命周期细节改为单一Authority引用，减少重复Contract输入；Token目标仅作观测，不降低质量门禁。

### Tests

- 锁定Simple Preflight/Generation阶段读取、Profile/SQL预算、Blocking Fast Handoff、Canonical Action Budget及Token目标不跳过质量能力。

## [9.1.19] - 2026-08-31

### Changed

- Windows/PowerShell Normal Confirm收敛为唯一`--record-file`输入面，一个UTF-8/UTF-8-SIG文件承载单条或多条中文records；移除公开`--record-json`以避免Shell转义与编码调试。
- Confirm成功后CLI自行删除消费型record文件，Agent无需Delete/Remove-Item且不得直接写`user-confirmation.md`；失败时保留输入用于定位。

### Tests

- 覆盖中文路径、中文question/user_answer/normalized_conclusion、顿号、selectFlag=30、UTF-8-SIG、多记录一次Confirm、成功清理及record-json参数拒绝。

## [9.1.18] - 2026-08-31

### Changed

- Normal Confirm收敛为唯一可重复`--record-json`输入面，移除`--record-file`公开分支及临时确认文件路径；Windows中文与多记录仍由同一命令稳定处理。
- Normal Generation禁止CLI Discovery、Python版本探测和scripts目录探索；同一版本会话已读取规则不在Generation阶段重复加载，SQL规则仍只在included时读取。

### Tests

- 覆盖中文/多条record-json一次Confirm、record-file参数拒绝、无临时文件、Post-Confirmation只读Final Facts及阶段读取预算。

## [9.1.17] - 2026-08-31

### Fixed

- Confirmation成为已裁决semantic slot的当前业务Authority；旧conflicting Evidence仅保留历史与Traceability，不再重新生成Final Facts或改变Generation范围。
- Post-Confirmation使用已解析Final Facts直接进入Generation，不重写/重读requirement-source或重复Preflight；Normal Confirm改用可重复`--record-json`，取消临时确认JSON及删除动作。

### Tests

- 覆盖execution_scope排除委托、selectFlag确认规则、旧Candidate不再生成required Fact、多条record-json单次Confirm无临时文件及Fast Path静态契约。

## [9.1.16] - 2026-08-31

### Fixed

- 将跨Execution Scope独立TC的诊断签名要求前移到testcase-design：动作和预期相同时，首次Draft的测试点显式区分范围，避免可预测的首次Lint失败。
- 单一Scope和已合法合并场景不追加冗余范围文本；现有Lint与最多三次预算保持不变。

### Tests

- 锁定废弃preserve机制不再出现在正式契约，并覆盖跨范围相同签名继续失败、显式范围测试点首次Lint通过、单范围及合法合并不受影响。

## [9.1.15] - 2026-08-31

### Fixed

- 对齐Confirmation机器Contract与CLI，明确`confirmation_id`、`question`、`user_answer`、`normalized_conclusion`四个required字段及多Blocking一次数组写入规则。
- 用户完整解决当前全部Blocking后默认恢复原生成任务并同轮自动Handoff；部分回答只追问剩余项且不Confirm，用户明确暂停时才停止。

### Tests

- 增加多Blocking单次Confirm数组写入、机器字段契约、部分回答、自动Handoff、暂停和Blocking=0直达生成的模型无关测试。

## [9.1.14] - 2026-08-31

### Fixed

- `fact_candidate_groups` 成为正式 Requirement Analysis 必备结果：缺失表示 Candidate Detection 未执行并拒绝继续，空数组明确表示已检查且没有需要记录的候选组。
- 强化 Agent 顺序，禁止因预判无冲突而跳过 Candidate Detection；无冲突仍保持 Blocking=0 后直接 Generation。

### Tests

- 增加字段缺失、显式空数组及既有 conflict/unknown/confirmation Guard 的适用性定向测试，并为受治理 Fixture 显式补充空候选组。

## [9.1.13] - 2026-08-29

### Fixed

- Requirement Analysis 在 Final Requirement Fact 前按来源建立 Candidate Fact Group，并以有限 semantic slot 比较 `consistent`、`compatible`、`conflict` 和 `unknown`，防止冲突被提前合并。
- `conflict`/`unknown` 且影响测试结果时必须保留 Blocking，并禁止同槽位 required Final Fact；一致、兼容或经用户确认裁决后仍直接进入 Generation，不恢复强制两轮确认。

### Tests

- 增加执行范围冲突、兼容细化、仅有 selectFlag 样例、未裁决 Final Fact 绕过、确认后解除及无冲突直达生成的模型无关定向测试。

## [9.1.12] - 2026-08-29

### Fixed

- 明确当前有效 Evidence 中无法同时成立且会改变测试结果的需求事实冲突必须 Blocking；用户确认前不得选择更具体、更宽或更新的来源，也不得将冲突规范化为单一已确认 Fact。
- 明确格式、编号等非业务差异不自动阻断，单个示例值不得自动提升为过滤或其他业务规则。

### Tests

- 增加模型无关文档契约测试，锁定冲突保留、Blocking 判定、非业务差异及示例语义边界。

## [9.1.11] - 2026-08-28

### Changed

- 将Runtime Contract确立为模型无关Normal Generation唯一运行协议，固定8阶段、Action Budget、质量裁决边界和Cross-Model Baseline；模型只生成Draft，Core统一裁决质量。
- AGENTS和testcase-design删除重复计数/生命周期说明，只保留路由、职责与阶段边界；CodeBuddy适配明确为可选增强，不是Core正确性的前提。

### Tests

- 增加模型无关静态契约测试，锁定无模型专用QA分支、固定阶段、统一Action Budget、PASS即END、薄Wrapper和Adapter非Core依赖。

## [9.1.10] - 2026-08-28

### Fixed

- CodeBuddy组合请求固定为 requirement-analysis → Blocking Gate → testcase-design，禁止任务开始时同时激活两个正式Skill；Profile仅在Generation阶段加载，SQL规则仅在`SQL验证 = included`后加载。
- Runtime Contract补齐`analysis_sections`、`confirmed_scope`、`shared_entry_scope`和`entry_fact_refs`的精确类型、层级、映射方向及最小示例。
- Core Preflight对上述嵌套Shape返回结构化`REQUIREMENT_FACT_INVALID`，避免错误Shape静默通过或在shared entry规范化时抛出原生TypeError。
- Evidence excerpt mismatch的Normal路径固定为对照当前Evidence与Draft source_refs修Draft，禁止字符编码调试和临时Python。

### Tests

- 增加8个嵌套Shape正反向Lint案例，并锁定分阶段Skill、SQL/Profile加载时点、Debug边界和Runtime嵌套Contract。

## [9.1.9] - 2026-08-27

### Fixed

- 将正常生成收敛为需求预审与正式生成两阶段读取；Blocking 清零前不加载用例/XMind/Artifact/Runtime 或实现级材料，Debug 行为只由用户明确触发。
- 固定新独立任务与历史 continuation 边界、repo 根 canonical Draft 路径和一次 Confirm/Build/Validate；禁止 workspace 根枚举、历史 output 格式学习、CLI help、Draft Copy/Search 及 Post-Validate 二次审查。
- Runtime Contract 提供正常生成唯一命令模板和 Confirm record-file 生命周期；Build/Validate 返回足够时不重读产物，确有不足最多读取一次 generation report。

### Tests

- 锁定 staged reads、current/history 隔离、canonical Draft path、no CLI help、Confirm/Build/Validate 次数和 PASS 即 END。

## [9.1.8] - 2026-08-27

### Fixed

- 明确多个有限 execution scopes 必须在 Evidence Freeze 前整理为独立 Evidence 项、Source Inventory items 和 Requirement Facts；合并规划只消费原子 scope Facts。
- Core 使用既有 `REQUIREMENT_FACT_INVALID` 拒绝含顿号的复合 execution scope Fact，不修改通用清单解析器，也不自动拆分或创建 Fact。

### Tests

- 覆盖真实复合 Fact 拒绝、三个原子 Fact 的独立 TC、明确合法合并和明确禁止合并，并保持现有 Scope merge 行为。

## [9.1.7] - 2026-08-27

### Fixed

- 收紧 execution scope 合并确认判定：“不允许合并”“不可合并”“不能合并”或“禁止合并”的明确否定优先于肯定子串，避免用户要求分别验证时被错误放行。

### Tests

- 锁定四种否定表达、默认无合并声明、独立 TC 和明确允许合并的正反向行为。

## [9.1.6] - 2026-08-27

### Fixed

- Requirement Coverage Preflight 现在要求 required execution scope 在最终 grouped 业务路径中可独立识别；多个 scope 只有在既有 `requirement.confirmed_scope` 明确允许合并且路径完整显示全部 scope 时才可由同一 TC 覆盖，避免仅在测试点文本中拼接后误通过。
- 明确正式生成开始后冻结需求来源、用户确认和附件副本；技术 Lint 失败只修 Draft，Evidence 变化必须来自用户新输入、Blocking 回答或明确纠正后重新开始。
- 明确 Build 返回后 Draft 被事务清理是正常生命周期，成功只依据 CLI exit status、Build 返回结果和五文件输出判断，禁止据此搜索、重写或再次 Build。

### Tests

- 覆盖 scope 单 TC 文本拼接拒绝、独立 scope TC 通过、明确合并通过，以及 Evidence Freeze 和 Draft 生命周期文档契约。

## [9.1.5] - 2026-08-27

### Fixed

- 为正常测试用例生成增加最小读取模式，禁止通过 tests/fixtures、生产 Python、历史 testcases 或其他任务产物学习 BuildDocument；规则开发和排障任务保留显式例外。
- 在 Runtime Contract 增加自包含的 BuildDocument 最小标准骨架，并确立其为正常生成唯一格式说明来源，避免反向读取 Fixture 或实现代码。
- 单次正常生成限制为最多 3 次 Lint、1 次 Build、1 次 Validate；校验不收敛时提前停止，Validate 成功后立即结束且不执行仓库级 regression/release 检查。

### Tests

- 锁定正常生成读取白名单/黑名单、开发模式例外、Contract 唯一来源、最小骨架、次数上限、成功停止和 CodeBuddy 薄包装。

## [9.1.4] - 2026-08-27

### Fixed

- 为 qa-rules-validation 的 push 与 pull_request 同步补充 `CODEBUDDY.md`、`.codebuddy/**`、`docs/**` 和 `testcases/**` 触发路径，不改变 job、matrix 或执行命令。
- 修正 `.codebuddy/README.md` 的旧五 Skill 文案，改为 wrapper 与根 `skills/` 一一对应；移除 templates README 对不存在 `qa-source-models.md` 的引用。
- 将 `rules/templates` 纳入现有 README governance，并以真实 Markdown link 和定向测试保护 active Contract。

### Tests

- 锁定 push/PR paths 一致、CodeBuddy README 无历史数量、wrapper 一致性及 templates README 真实文件清单。

## [9.1.3] - 2026-08-27

### Fixed

- 将 Formal Index 唯一 Schema 固定为 `Artifact | Archive | Manifest`，并一次性把无历史数据的真实 `testcases/index.md` 从旧 11 列表头迁移为当前三列表头。
- `_prepare_index()` 对既有文件先校验表头、分隔行和数据行列数，非法 Schema 在 Archive 发布前失败；repository formal-scan 复用同一校验与 Header 事实来源。

### Tests

- 覆盖标准三列、旧 11 列、顺序错误、缺列、错误分隔行、四列数据行、缺失文件自动创建及真实仓库 Index。

## [9.1.2] - 2026-08-27

### Fixed

- 收紧 Source Inventory Contract：字段可完全不存在；一旦存在，每个声明类型必须使用非空 `items` 与有效非空 `source_refs` 对象，旧字符串数组以 `REQUIREMENT_FACT_INVALID` 拒绝。
- 删除数组格式绕过 Evidence → Inventory 校验的兼容分支；Core 不扫描来源、自动迁移数组或补 Inventory/Fact。当前仓库没有正式归档、testcases 或持久化 Fixture 依赖旧数组。

### Tests

- 增加旧数组、缺 items、缺 source_refs、空 source_refs rejection，并锁定完整新结构与无 source_inventory Draft 继续通过。

## [9.1.1] - 2026-08-27

### Fixed

- 补齐 Evidence 显式列表到 Source Inventory 的完整性门禁：新 Source Inventory 类型项使用既有 `source_refs` 定位完整 excerpt，Core 仅机械解析 `1. xxx` 和 `- xxx`，缺项返回 `SOURCE_INVENTORY_MISSING`。
- 保持旧字符串数组兼容；未声明为 Source Inventory 的普通说明列表不扫描，不支持 `1、xxx` 或其他列表语法，也不自动补 Inventory/Fact。

### Tests

- Golden E2E 增加编号列表、项目符号列表的 Evidence 定位，覆盖 Evidence 3/Inventory 2、完整清单、同数量错项、普通说明列表不误判和 Draft 不被自动修改。

## [9.1.0] - 2026-08-26

### Added

- BuildDocument 增加可选轻量 `source_inventory`，仅记录原始文本 Evidence 中可直接枚举的 entry、field、scenario 和 execution_scope 字符串清单；不承载业务解释、测试设计或风险信息。
- Core Preflight 在 Fact Inventory 与 Coverage 前执行 Source → Fact 名称级完整性核对，使用单一 `REQUIREMENT_FACT_MISSING` 报告明确清单漏项，并继续禁止 Core、Profile 或 RiskModel 自动补 Fact。

### Tests

- Golden E2E 增加 Source Inventory，并覆盖 Entry 完整/漏项、Field 漏项、Scenario 漏项、Execution Scope 漏项及同数量不同内容；保留现有 Inventory、Coverage、七分类和 Formal 边界。

## [9.0.1] - 2026-08-26

### Fixed

- 将缺少上下界、包含关系和超界结果的 `numeric-boundaries` 错误 Passed 基线改为业务 Blocking，并使用现有 `UNRESOLVED_BLOCKING` 门禁给出可直接回答的中文确认问题。
- 为 `metric-without-sql` 补充完成率公式、精度和示例结果，使其继续证明“明确指标不自动触发 SQL验证”；同时明确模糊指标口径与模糊边界结果不得生成正式用例。

### Tests

- 增加模糊/明确边界和模糊/明确指标四种回归覆盖，保持七分类、Requirement Fact、RiskModel、Scenario Contract 与 Formal Archive 边界不变。

## [9.0.0] - 2026-08-26

### Changed

- 固定测试分类由八类调整为七类并保持严格顺序：功能测试、数据测试、异常测试、权限测试、非功能测试、回归测试、SQL验证；删除独立“导出测试”，将导出能力归入功能测试，并将原兼容性分类升级为非功能测试。
- 非功能测试按明确 Requirement、Confirmation、Diff、代码或历史缺陷证据承载性能、并发、稳定性、兼容性、超时、大数据量和恢复能力风险；Profile 命中不自动生成分类或测试用例。
- Markdown/XMind、BuildDocument Dimension Scope、Fixture 与 Validator 同步使用七分类；保留现有 `dimension` 字段和唯一常量来源，不新增 Model、Pipeline 或兼容别名分支。

### Tests

- 更新分类顺序、Dimension Scope、Markdown/XMind exact-tree 与 Regression Fixtures，并增加旧“导出测试”“兼容性测试”一级分类拒绝校验及导出归入功能测试的回归覆盖。

## [8.7.1] - 2026-08-19

### Changed

- 收敛最终 Contract 架构并在 Runtime Contract 明确 Authoritative/Reference/Derived 矩阵、Legacy 边界、三类 Validator 职责、完整 Issue Code taxonomy 和 12 条稳定 Invariants；未新增 Planning、Fact/Scenario 类型、CLI、XMind 层级或业务能力。
- Lint 与 Build 统一复用同一个内存 Outline/Markdown 预检 helper，使确定性的 Markdown/Contract 错误在 artifact 阶段前返回相同 Issue Code；Build 仍保留文件解析、XMind、I/O、发布、归档和 Index 等独有 Runtime 失败边界。
- Requirement Fact shape/source/inventory 根因错误停止派生 Coverage 校验，减少 UNKNOWN/NOT_PLANNED/NOT_COVERED 级联噪音；既有稳定 Issue Code 保留，NOT_PLANNED 与 NOT_COVERED 职责不合并。

### Tests

- 将 `requirement-coverage-contract` 指定为最终 Golden E2E，组合锁定 2 Execution、9 Entry、5 Field、2 Behavior、3 Scenario、3 Exclusion、UI Literal、Canonical Order、Evidence、Lint → 单次 Build → Validate、五文件和一个 XMind。
- Golden mutation 覆盖漏入口、漏字段、漏模拟、漏最终均衡规则、丢失排除、漏 Scenario Example 和重新压缩入口；新增 Lint/Build 确定性错误同源 Invariant 与 Issue Inventory 完整性测试，保留所有局部回归。

## [8.7.0] - 2026-08-19

### Added

- BuildDocument 新增可选 `requirement_facts` 与 `requirement_fact_inventory`，支持 execution_scope、entry、field、behavior、scenario、exclusion 六类原子 Fact、required/superseded 状态、严格 source_refs 以及 TC/Dimension/Scenario/Entry 的多对多内部引用；Fact ID 和 Coverage metadata 不进入 XMind。
- Core Preflight 新增 Requirement Coverage 校验：Fact/来源/Inventory 有效性、未知引用、Execution/Field/Behavior TC Coverage、Entry Structure Planning、Scenario Planning 和 Exclusion Dimension Planning，使用 `REQUIREMENT_FACT_INVALID`、`REQUIREMENT_FACT_SOURCE_INVALID`、`REQUIREMENT_FACT_INVENTORY_MISMATCH`、`UNKNOWN_REQUIREMENT_FACT_REF`、`REQUIREMENT_FACT_NOT_PLANNED`、`REQUIREMENT_FACT_NOT_COVERED`。

### Changed

- Requirement Analysis 增加明确枚举 Fact Inventory：编号入口、字段清单、执行范围、核心规则、场景驱动和排除项不得压缩为“多个/相关”；Confirmation 更新最终 required Facts，旧事实可标记 superseded，Diff/Code Facts 必须保留真实来源且不得冒充用户原文。
- testcase-design 在 Scope/Entry/Scenario Planning 前消费最终 Fact Inventory，并在 Draft Lint 前执行 Requirement Fact Coverage Check；Core 不从 TC 反推 Facts、不做自然语言关键词扫描，也不把 Fact 原子化变成一 Fact 一 TC。

### Tests

- 新增 2 执行范围、9 入口、5 字段、2 行为、3 场景、3 排除 Fact 的完整 Lint/Build/Validate 回归；24 个 required Facts 由 7 个 TC 和一份 9 入口 shared scope 覆盖，并锁定漏入口 Inventory/Planning、漏字段、漏模拟、漏核心规则和丢失排除的 Lint 失败。

## [8.6.0] - 2026-08-19

### Added

- BuildDocument 新增可选内部 `scenario_requirements`，以稳定 scenario ID、业务 title、具体 example 和由 Testcase Evidence 支撑的 source_refs 表达必须具体化的关系/边界场景；Testcase 使用 `scenario_refs` 建立 Coverage，旧 Draft 缺失 Contract 时不从数字或关系词猜测。
- Lint/Core Preflight 新增显式 Scenario Contract 校验：`REQUIRED_SCENARIO_NOT_COVERED`、`REQUIRED_SCENARIO_EXAMPLE_MISSING`、`REQUIRED_SCENARIO_TITLE_NOT_VISIBLE` 和 `SCENARIO_CONTRACT_INVALID` 分别约束覆盖、具体示例进入 TC、浅层业务可读性及 Evidence 关联。

### Changed

- 正式生成链增加 Scenario/Data Planning：对大小、长短、相等、阈值、边界、精度、排序、状态转换和逐档变化优先使用 Evidence 中的具体示例；仅表达已确认关系的安全数据可由 Agent 设计，决定业务阈值、枚举、精度或成败标准的数据不得编造。
- Web UI 截断/宽度规则复用 Core Concrete Scenario Planning；Finance Profile 不再因页面示例包含金额或数量就推断精度、单位换算或数据一致性范围。具体数值用于 UI 算法时仍属于功能测试。

### Tests

- 新增正式/模拟双环境下左短右长、左长右短、左右等长的 7-TC 具体场景回归，保留四档有序 UI Literal 结果；新增 6 个 shared entries + 3 concrete scenarios 回归，最终仅一份共享入口树和 3 个 TC。

## [8.5.0] - 2026-08-19

### Added

- BuildDocument 新增向后兼容的内部 `dimension_scope`，对固定八维记录 `included`、`excluded` 或 `not_applicable` 及 Evidence 原因；旧 Draft 缺失时仅将已有 `primary_dimension` 派生为 included，其余维度安全设为 not_applicable，不新增 XMind 层级。
- Lint/Core Preflight 新增 Dimension Scope 机器校验，使用 `EXCLUDED_DIMENSION_HAS_TESTCASE`、`TESTCASE_OUTSIDE_DIMENSION_SCOPE`、`DIMENSION_SCOPE_INCOMPLETE` 和 `DIMENSION_SCOPE_INVALID` 阻止用例越过明确排除或无依据维度。

### Changed

- 正式设计链升级为 Confirmed Scope → Execution Scope Planning → Dimension Scope Planning → Entry Structure Planning → Draft → Lint；Profiles 统一定位为候选风险扫描，不能充当 TC Evidence、覆盖用户排除或把领域清单机械扩展为测试维度。
- 明确数据、异常、兼容性与回归维度的 Evidence 边界：UI 展示数据不自动变成数据测试，有弹窗/接口不自动变成异常测试，普通列宽变化不自动变成兼容性测试，每个 Requirement 也不强制生成回归 TC。

### Tests

- 新增正式 + 模拟 + 多入口 + UI Literal 的显式 Dimension Scope 回归，最终只包含功能与回归维度并排除数据/异常/兼容；新增 2 执行范围 × 6 共享入口 × 2 included 维度的防笛卡尔积回归，最终仅 3 个 TC 和一份共享入口树。

## [8.4.0] - 2026-08-19

### Added

- 新增通用 Execution Scope Planning：用户明确列出的独立验收范围即使业务规则相同，也必须在最终用例树中独立可见、可执行、可诊断；执行范围与 UI 入口分开规划，6+ 公共入口继续使用一次共享范围，避免机械笛卡尔积。

### Changed

- Finance Profile 的正式/模拟策略改为同时考虑业务差异与验收可见性：明确双范围默认拆为独立 TC，数据源、页面行为、状态、权限、动作、预期或诊断不同必须拆分；仅在用户允许或未要求独立验收且行为完全一致时合并，且合并后仍显示全部适用范围。
- testcase-design 在入口规划前先提取环境、角色、平台和其他执行范围；不得从 Profile 补充 Evidence 未出现的正式/模拟环境，也不得仅在深层步骤中用“分别执行”隐藏用户明确的双范围验收。

### Tests

- 新增正式交易 + 模拟交易 + UI Literal 的 Lint/Build/Validate 回归，以及两个环境共享 6 个入口但只生成 2 个 TC 和一份共享入口树的防爆炸回归；显式允许合并的既有 Fixture 保持单 TC 并显示双环境范围。

## [8.3.0] - 2026-08-19

### Added

- 新增正式只读命令 `qa.py lint --input <raw-input-dir> --artifact-id <artifact-id>`，在唯一正式 Build 前复用原始输入读取、BuildDocument 加载、Normalize、Core Preflight、内存 Outline/Markdown Validator 和 Canonical TC 顺序检查；Lint 不生成 XMind/五文件、不发布产物、不修改或删除 Draft。
- Lint 输出为问题保留稳定 code、`technical`/`business_blocking` category，并使用退出码 0/1/2；技术错误允许 Agent 原地修正同一 Draft 后再次 Lint，业务 Blocking 继续进入确认门禁，Lint PASS 后正式 Build 仍只允许一次且失败不重试。

### Changed

- Codex 与 CodeBuddy 共用的 testcase-design 工作流调整为 Draft → Lint → 技术修正或业务确认 → Lint PASS → 单次 Build → Validate，并明确 Lint 只能证明机器可检查的结构、Evidence 与 Markdown 质量。

## [8.2.1] - 2026-08-19

### Fixed

- 修复单入口步骤因字段列表、自然语言逗号、导航路径或 UI 字面量数值而被误判为多入口压缩的问题；Validator 不再用标点数量直接阻断，仅在明确复数/并列入口语言与入口列表证据同时存在时拒绝，并对 `entry_branches`、direct 与 shared scope 中的步骤统一保留真实多入口压缩保护。

## [8.2.0] - 2026-08-19

### Added

- 新增 `「」` UI 字面量协议：步骤和预期可原样表达被测页面真实显示的 `...` 或 `……`，测试用例 Skill、核心质量规则与 XMind 原样保留约束保持一致。

### Fixed

- Markdown Validator 仅在完整、非嵌套的 `「」` UI 字面量内部豁免省略号，同时继续拒绝普通测试语义截断、字面量外截断和未闭合字面量；新增完整 raw input 到 XMind/Evidence 回归。

## [8.1.1] - 2026-08-19

### Fixed

- 修复同一测试维度内相同一级业务分组交错出现时，Normalize 顺序与 Ordered Outline 聚合顺序不一致的问题；现在会在分配 `TC###` 前，按固定维度、顶层节点首次出现顺序和组内原始顺序建立唯一 Canonical Order，并保持 grouped/direct 混排与多入口内部顺序稳定。

## [8.1.0] - 2026-08-10

### Added

- 新增独立核心规则 `rules/core/sql-validation-rules.md`，约束 SQL验证的真实 Evidence、Blocking、完整可执行 SQL、格式、逻辑、查询范围和数据库方言。
- SQL regression 使用可执行查询并验证 Markdown/XMind 原样保留；文档契约覆盖未知库表字段、Join、计算口径和方言的 Blocking，以及非 SQL 任务不加载规则。

### Changed

- `qa-testcase-design` 仅在需求、Diff 或用户明确要求命中 SQL验证时加载新规则；`testcase-quality-rules.md` 只保留条件入口，不复制 SQL 规则正文。

## [8.0.0] - 2026-08-07

### Fixed

- 正式 Agent 确认改为优先使用 UTF-8/UTF-8-SIG `--record-file`，禁止 Windows/PowerShell 非 ASCII 确认经 stdin 管道传递，并在写入 Evidence 前拒绝明显编码损坏。
- 测试用例生成增加 Evidence 驱动的入口预规划，权限 Profile 示例不再充当真实入口或 TC Evidence，继续保留 2～5 平级入口、6+ 共享入口和首次失败即停规则。
- `normalize_once()` 在编号前按固定维度稳定排序 Testcase，使 BuildDocument、Markdown、XMind 与 Evidence 共用唯一 Canonical Order，同时保持同维度和业务树内部顺序。

### Removed

- 删除没有正式工作流调用方、会在 Windows/PowerShell 管道中损坏非 ASCII 确认的 `qa.py confirm --record-stdin`；自动化改用 `--record-file`。

## [7.0.0] - 2026-08-05

### Removed

- 物理删除接口自动化、知识管理、执行实例、测试价值评分、独立 DDL/SQL 工具链、禅道专项 Profile 和 Schema 导出，包括 Skill、CodeBuddy 包装、Python、规则、测试、Fixture、文档、CLI 与发布门禁。
- 删除旧 `qa_contracts.py` 及已无调用的模型、枚举、错误码和序列化分支。

### Changed

- `qa_validation.py` 收缩为 Markdown/XMind 核心质量与完整树校验；八维和 TC 编号常量迁入该现有模块，继续保留“SQL验证”维度。
- Evidence traceability 增加来源 SHA-256，Local Validate 同时复验来源存在性和内容哈希。
- release 只覆盖核心编译、测试、12+4 回归、五个 Skill/包装、Local、Formal、只读工作流、文档和临时残留。

## [6.0.0] - 2026-08-05

### Changed

- 将 BuildDocument 原始输入核心切换为默认 `qa.py build`，移除 `--engine` 双模式；Local 固定生成并校验五文件。
- `qa.py validate` 改为只接收五文件目录；`qa.py archive` 复用一次核心构建，再追加 Manifest、Index、Summary、Evidence 与审计信息。
- 建立 12 个成功、4 个阻断的真实原始输入回归，CI 和 release 门禁以 v6 契约为准。

### Removed

- 物理删除旧多模型构建器、规范化器、模型/Manifest 验证器，以及旧 Requirement/Risk/Testcase/Outline 语义 Fixture、Golden 和依赖测试。

### Added

- 建立需求预审、正式需求分析、测试用例/XMind 和代码 Diff 分析四个正式用户 Skill，以及对应 CodeBuddy 薄包装、共享需求质量/Diff 规则和静态一致性门禁。
- 将第一阶段冻结的 `rules/core/xmind-structure.md` 作为唯一展示结构入口；旧 `qa-diff-impact-analysis` 保留为临时兼容转发，不删除内部产物校验与可选能力。
- 新增 `qa.py review`、`qa.py analyze`、`qa.py diff` 三个只读命令，共用单一 Markdown 草稿、Source Snapshot、错误结构、输出白名单、原子发布和清理契约；既有 build/archive/validate 与 XMind 行为不变。

### Removed

- 当前调用方全部迁移到 `qa-code-diff-analysis` 后，删除旧 `qa-diff-impact-analysis` 根 Skill 与 CodeBuddy 包装；历史名称仅保留在版本记录和迁移报告。

### Fixed

- QA 预检改为 Requirement Evidence 单点保存、Risk/Testcase 关联继承；Testcase 可经 Requirement 或 Risk 完成追踪，独立 Risk 仍要求真实 Evidence。
- Evidence 根因错误聚合受影响 Risk/TC，多入口结构错误与 resolved Confirmation 解耦，保留首次预检失败即停、虚构 Evidence 和多入口可执行性门禁。
- 修复已有 `entry_branches` 被入口规范化提前跳过的问题；入口元数据仍在首次正式预检前确定性整理，但不再为格式统一而重写整句业务步骤。
- Local 在 official Preflight 前自动暂存仓库外文件/目录、对话文字和可访问链接，不再把仓库路径限制升级成业务阻断；临时 Source Snapshot 在成功和失败后均清理。
- `qa.py confirm` 新增 UTF-8 `--record-file` 与标准输入入口，并使用同目录临时文件和原子 rename 保存，避免 PowerShell 内联 JSON 转义及半成品文件。
- 修复单入口 TC 同时保留 `common_entry` 与模块路径导致的双布局、XMind 追踪分叉；多入口统一稳定分支 ID 并清空冲突顶层字段。Local Risk 覆盖改由关联 TC 的明确步骤和预期判定，Formal 的完整 Oracle 与入口覆盖保持不变。

## [5.1.0] - 2026-08-05

### Added

- 新增验证态最小核心 `scripts/qa_core/`：只使用一个 `BuildDocument` 根对象和一个隔离的 `build-draft.json`，从 `requirement-source.md`、可选 `user-confirmation.md` 及用户附件生成现有 Local 五文件。
- 为维护者增加临时 `qa.py build --engine v6` 分流；默认 `build`、`archive`、`validate` 以及正式 Skill 路由继续使用旧主链，待第五阶段验证后统一切换。
- 新增 5 个成功原始输入回归样例、3 个阻断样例和 5 个最小 BuildDocument 结构草稿；不保存三套语义 JSON 或完整自然语言 Golden。

### Changed

- 新核心复用现有 Markdown/XMind 转换与 Workbook 完整树校验，保持八维、`TC###`、单入口、多入口、6+ 共享范围及步骤到多预期结构不变。

### Removed

- 删除确认无固定路径、glob 行为断言或运行调用的 `tests/golden/xmind_topics_expected.json`；旧 build、Formal、模型 Fixture 和其余 Golden 均保留。

## [5.0.0] - 2026-08-05

### Changed

- 稳定化日常 Local 链：展示型入口范围元数据在模型契约前确定性规范化，真实来源 Evidence、建议确认状态、常见测试维度别名与仓库外 Local 输出路径由统一构建链处理。
- 保持既有 Markdown/XMind 树、TC 顺序、多入口平级分支和步骤—预期映射不变；缺失可派生展示名称降级为安全默认值或 Warning，业务范围、可执行步骤、可观察预期及 Evidence 真实性继续阻断。
- 真实需求回归新增权限联动、全局13入口、T0、正负值及万/亿单位边界样例，继续校验单次正式预检、单次 XMind、五文件和零残留。

## [4.1.0] - 2026-08-05

### Added

- 新增唯一真实需求稳定性入口 `python scripts/qa.py regression`，使用不少于十类固定基准校验单次 Local 构建、单次正式预检、单次 XMind、五文件范围和零临时残留。

### Changed

- 将入口前缀和追踪展示提示降级为 Warning；Normalizer 收敛为字段与结构的确定性处理，不再润色业务步骤。
- 新增框架修改门禁：单个需求的标点、同义措辞或轻微展示差异不得推动核心规则增长。

## [4.0.0] - 2026-08-04

### Changed

- Python 可执行契约成为唯一正式模型来源；仓库不再提交生成式 JSON Schema，`schema-check` 改为纯内存校验，并新增显式临时导出入口。
- 删除仅服务于 1.0.0 到 2.0.0 的旧模型迁移脚本、契约、Fixture、测试和 CI 自循环；当前 Local 与 Formal 流程继续直接使用现行模型。
- 合并 Codex 兼容跳转文档，移除一次性 release blocked 过程报告，并删除 CI 中重复执行的测试发现步骤。

## [3.0.3] - 2026-08-04

### Fixed

- 修复多入口 XMind Outline 仍要求每个步骤恰好一个预期子节点的残留规则，统一为每个步骤至少一个、允许多个直接预期子节点。
- 从 Testcase、Outline、Markdown、XMind、Workbook、Local 与 Formal 正式链路删除基线/快照 Oracle 阻断；“保持”“不变”“一致”等表达不再触发独立门禁，通用空值与纯模糊结果检查保持有效。
- Local 不再继承 Formal 的 confirmed Fact/Acceptance Criterion 重复 Evidence 状态链和 user_confirmation Bundle snapshot 约束；真实源文件存在性仍由 Source Registry 校验，Formal 归档约束保持不变。

## [3.0.2] - 2026-08-04

### Changed

- 将 Draft Model 的入口、步骤—预期、内部模块字段和有 Evidence 支撑的 Risk 显示别名移入正式 Preflight 前的确定性规范化，避免把生成器内部组织问题升级为用户确认问题。
- 收窄配置保持类 Oracle 与模糊断言门禁；普通字段改名不再强制升级前快照，同时保留可观察结果、Risk/Evidence、XMind 完整树和正式阶段一次失败即停。

## [3.0.1] - 2026-08-04

### Fixed

- 修复 Testcase Model Contract 将“一个步骤对应多个可观察预期”误判为步骤与预期数量不一致的问题；单步骤的全部预期现在均挂载为该步骤的直接子节点，多步骤非等量预期改为明确的映射歧义错误。

## [3.0.0] - 2026-08-03

### Changed

- 将日常 QA 正式入口收敛为 `scripts/qa.py`，仓库维护入口收敛为 `scripts/qa_repo.py`，移除旧 CLI 包装器并迁移全部调用方。
- 将单次构建编排迁移到 `qa_pipeline.py`，支持默认 Local、仓库外 Local、仓库内 Formal、原子回滚和精简阶段 Audit。
- 将入口布局、步骤/预期一一对应与模糊断言提升到 Testcase Model Contract 阶段，并统一结构化 Issue。

### Removed

- 删除 16 个重复、仅转发或已合并的 Python 脚本，不保留兼容包装入口。

### Removed

- 清空 `testcases/` 下历史业务产物；仍用于自动化回归的示例迁移到 `tests/fixtures/`。
- 删除旧确认状态机、独立确认/预检/XMind/任务校验包装脚本，以及三份重复流水线测试中的两份。

### Changed

- 日常入口统一为 `scripts/qa.py` 的 `confirm`、`preflight`、`build`、`validate`、`archive` 子命令。
- Local 校验改为进程内公共函数调用；Builder 审计改为 load、normalize、render、preflight、xmind、validate、publish、archive 阶段事件并自动汇总计数。
- Shared Entry Scope 构建逻辑从 Normalizer 移入 Artifact Builder，公共 QA 常量统一由 `qa_contracts.py` 提供。

### Added

- 新增无状态聊天确认保存入口、默认 Local 五项用户交付、Evidence Traceability 与 Generation Report，以及多入口歧义和业务目录临时 Python 增量门禁。
- 新增 Local/Formal Profile 路由、Local 无 Manifest 的 `validate_task`、coverage-plan 数组根节点 CLI 回归以及输出白名单/重复 XMind/临时脚本门禁。
- 新增有序 expected_results 格式规范化、逐项差异诊断、TC003 脱敏 Fixture，以及基于源模型 Hash 的 blocked 重试审计。
- 新增正式 `qa_pipeline.py`、只读 `preflight_qa_artifacts.py` 和共享确定性构建内核，支持从 Requirement/Risk/Testcase 单一模型链一次生成报告、XMind、Manifest、Index、摘要和真实 pipeline audit。
- 新增确定性字段、条件覆盖、单一来源渲染、预检失败停止和单次正式校验回归测试。
- 新增三类当前语义源模型模板、安全规范化器、真实 Evidence 绑定、UTF-8 分组诊断、追加式阻断审计和真实风格脱敏回归 Fixture。
- 新增低冗余正式生成运行契约、Risk/TC/shared scope/XMind 入口集合预检、Bundle Evidence 快照和可移植性回归。
- 新增多输入 Source Registry、全容器 Evidence 规范化、Confirmation 问题绑定、Shared Scope 分组绑定及 XMind 导航反向恢复回归。
- 新增真实失败现场只读 Fixture、Local/Formal 复杂度 E2E、十阶段失败注入和真实事件 one-pass Audit 计数。

### Changed

- 日常流程不再创建或依赖 task_id、run_id、qa-tasks、Checkpoint、confirmation-only 或 resume 状态；阻断项只在聊天中集中确认，用户回答保存为 `user-confirmation.md` 后执行一次正式构建。
- 普通 Skill 只加载一份精简运行契约，默认不读取全部 core、Schema、历史 testcases、其他 smoke-inputs、无关知识或历史产物。
- 正式入口默认使用 Local；“正式 XMind”不再隐式触发归档，只有明确归档词或 `--profile formal` 才追加 Manifest、Index、Evidence Bundle、Delivery Summary 和完整 Audit。
- 构建中间文件统一进入内部 `.qa-work/qa-build-*` 并默认清理；Formal Summary 改为在真实 Validator 全部通过后生成。
- 首次源模型现在严格分离稳定业务入口、`environment_refs` 环境和正式条件字段；环境/场景后缀不再被接受为入口。
- 六入口以上的无歧义公共集合统一使用既有 `shared_entry_scope`，包括只服务一个 TC 的范围，并保持 Markdown、XMind 和入口覆盖共同识别。
- Testcase Model 现在先生成唯一 Outline，并由同一对象渲染 Markdown、Workbook 和执行追踪校验；单步骤多条预期不再被 `zip` 截断。首次失败后停止，不提供自动或受控重试状态。
- 日常生成链在落盘前完成模型、覆盖、报告、追踪和 Markdown 内存预检，并复用同一个 Markdown outline 完成转换及正式 Manifest 校验。
- Delivery Summary 可消费已验证结果，正式构建不再为了展示状态重复扫描产物；Codex 与 CodeBuddy 继续共享根目录正式 Skills 和脚本。
- Requirement、Testcase 与 Artifact Skills 统一读取同一份源模型模板；无歧义旧字段由共享入口迁移，不可猜测 Risk 业务语义在正式写入前阻断。
- TC 编号改为按最终 Ordered Outline 深度优先顺序分配；Markdown 与 XMind 只消费该顺序，Shared Scope Group 与适用 TC 建立双向绑定。
- Local 与 Formal 均执行一次 profile-aware `validate_task`；隔离 Index 使用自身根目录解析 Manifest，不再依赖修改仓库正式 Index 后恢复。
- 正式 audit 区分确定性规范化、源模型 Patch 和正式产物 Patch；CodeBuddy 日常生成不再重复加载 README、发布说明和完整生成 Schema。

### Fixed

- 修复 coverage-plan 被对象专用 JSON 读取器拒绝、Validator 错误后继续、成功 Summary 状态硬编码、Local 写入归档产物及重复/临时产物缺少门禁的问题。
- 修复确定性字段、条件覆盖定位、Risk Evidence、计数和表现层数据在生成后才暴露并依赖临时脚本修补的问题。
- 修复 Evidence 占位 Hash/时间/行摘录、空入口分支、共享范围标题、模糊预期以及预检失败缺少可审计诊断的问题。
- 修复 Risk 文本声称覆盖全部入口但 TC/XMind 实际缺失仍可通过，以及 passed Bundle 依赖外部 smoke-inputs 的问题。
- 修复未登记 Evidence、无真实用户来源的 Confirmation 决策、blocking 状态绕过、已关闭问题重开和维度渲染导致的 TC 顺序重排。
- 修复失败现场临时脚本、重复 XMind、错误 Manifest 目标、硬编码成功 Summary 及失败后缺少阶段级 Audit 的回归覆盖。

## [2.17.0] - 2026-07-23

### Added

- 新增 CodeBuddy 兼容入口 `CODEBUDDY.md`，引导 CodeBuddy 继续使用根目录 `AGENTS.md`、正式 QA Skills、规则和校验脚本。
- 新增 `.codebuddy/skills/` 原生 Skill 包装层，使 CodeBuddy 可以发现和路由现有 6 个 QA Skills。
- 新增 `.codebuddy/README.md`，明确适配层的目录定位、使用入口和维护约束。
- 新增 CodeBuddy 适配自动化测试，覆盖入口缺失、包装清单漂移、描述不一致和错误正式 Skill 引用。

### Changed

- CodeBuddy 包装 Skill 仅引用根目录正式 `skills/*/SKILL.md`，不复制规则正文，避免形成 Codex 与 CodeBuddy 两套规则。
- 现有 Codex 使用方式、QA 工作流、规则路径、Schema、脚本和测试产物结构保持不变。
- 仓库文档校验器新增 CodeBuddy 适配门禁，校验总入口、包装 Skill 清单、Frontmatter 描述和正式 Skill 引用一致性。
- 将当前 active 正式测试产物重新校验并同步到 RULE_VERSION 2.17.0；保留已被替代产物的原始历史版本。
- CodeBuddy 总入口改为通过 `@AGENTS.md` 显式导入正式全局规则，包装 Skill 改为使用 `${CODEBUDDY_SKILL_DIR}` 和 `@file` 加载根目录正式 Skill。
- 更新 Codex 与 CodeBuddy 使用示例，新增需求预审提示词，明确正式需求用例任务的一次授权、集中确认和阻塞解除后自动续跑机制。
- 更新 README FAQ，移除已不适用的独立排序测试说明，并补充测试维度按证据生成、用例去重、Diff 比较和日常/发布校验说明。

## [2.16.0] - 2026-07-23

### Removed

- 移除未使用的 OpenSpec 需求来源支持；当前正式历史产物未使用 `openspec`，无需迁移。
- 保留 Markdown、`pasted_text`、`requirement`、禅道、截图及其他既有来源，不修改正式 QA 工作流、Evidence 机制或历史 Git 提交。

## [2.15.0] - 2026-07-22

### Added

- 新增仅由明确需求预审意图触发的 `pre_review`，复用 Requirement Analysis/Evidence/Fact/Confirmation，并禁止生成或自动续跑正式测试产物。
- 新增 `qa-knowledge-management` 的显式 `extract_candidate` 模式、只提示一次的候选提取邀请以及 candidate-only Schema；默认任务不自动检索、提取或持久化知识。

### Changed

- 文档统一为“6 个 QA Skills / 4 个核心交付链 Skills”，仓库文档校验器从实际 `skills/*/SKILL.md` 派生清单并与根 README 比对。

### Fixed

- `extract_candidate` 独立复验 completed 正式模型、Confirmation Summary 与 resolved Confirmation 来源，提示上下文支持用户简短回复“提取”；混合“需求评审并生成用例”继续进入 delivery。
- 知识候选请求在正向匹配前识别“不要/无需/暂不/先不/别提取”等明确否定意图，候选提示上下文中的否定短回复不再误触发提取。

## [2.14.0] - 2026-07-22

### Added

- 新增“一次授权、两阶段执行、集中确认、确认后自动续跑”的 `confirmation_only` Requirement Checkpoint、批量 Confirmation 回复状态迁移和确定性聊天渲染器。
- 新增 `validate_task.py` 当前业务产物快速校验与 `qa_repo.py release` 规则发布全量校验入口。

### Changed

- 新任务发现 blocking 后停止 Risk/Testcase/XMind/Manifest 下游生成，但继续完整扫描剩余需求并一次性返回全部确认问题；历史 pending Manifest 和 passed 正式产物保持兼容。

### Fixed

- 自动续跑同时要求 blocking、核心跳过和未解决核心 Fact 计数归零，且更新后的 Requirement Analysis Model 校验通过；仅回答 Confirmation 而未同步核心 Fact 时继续停留在 `confirmation_only`。
- `confirmation_only` 重复渲染时只展开仍为 pending 的 Confirmation，并用已处理 ID 摘要代替 resolved/skipped 问题全文。

## [2.13.0] - 2026-07-22

### Added

- 新增八类 `test_dimension_assessment`、`condition_matrix_applicability`、`scope_dispositions` 与 Testcase `secondary_dimensions` 的兼容 Schema 和确定性交叉校验。
- 新增对话“测试维度覆盖”固定章节及维度完整性、范围排除证据、主辅维度和单主维度复核错误码。

### Changed

- 当前规则版本的 passed requirement/combined 正式用例产物无条件要求八类 `test_dimension_assessment`；旧版本历史、pending/failed 与无 Requirement 的纯 diff 产物继续兼容。

### Fixed

- Evidence `excerpt` 改为按物理行闭区间精确匹配，并补充 CRLF/LF、BOM、空行、偏移、越界和缺失快照回归。
- 分析报告新增 FACT/RISK/CONF 主摘要重复门禁，并禁止 passed 报告残留草稿 TC/用例措辞。
- 对话摘要测试运行目录迁移到系统临时目录，异常退出也不再向固定 Fixture 目录遗留随机文件夹。

## [2.12.0] - 2026-07-22

### Added

- 新增不少于 6 个同规则入口的全局 `shared_entry_scope` 模型、固定 XMind 范围树和模型/XMind 追踪校验。
- 新增多入口阈值、完整入口展开、简称拒绝及全局范围 TC 引用一致性回归测试。

### Changed

- 规则版本从 2.11.0 升级到 2.12.0；2 至 5 个入口继续逐入口写操作步骤和预期，不少于 6 个同规则入口改为全局适用入口范围加 TC 公共步骤。
- 模拟交易、正式交易等范围都必须逐项列出完整入口，禁止“上述入口”“同上”“等入口”、省略号或外部入口清单代替。

### Fixed

- 修复大量同规则入口重复复制步骤和预期导致用例树冗长，同时又可能因简称遗漏正式交易真实入口的问题。

## [2.11.0] - 2026-07-18

### Added

- 新增枚举条件矩阵、required/excluded combination、行为型 `condition_coverage` 与稳定错误码门禁。
- 新增不含纯入口名称的 `core_deduplication_key`，以及正式产物统一扫描校验入口。
- 新增统一对话交付契约、Confirmation 聊天摘要、文件名称与固定用途展示，以及 passed/pending/failed 三种回复模板。
- 新增确定性 `render_delivery_summary.py` 与 `validate_delivery_summary.py`，从 Manifest 和结构化模型读取路径、数量、版本和状态并校验摘要一致性。
- 新增 47 项对话摘要回归测试，覆盖当前清仓权限 passed Manifest、临时 pending/failed Fixture、跨平台路径和无 ANSI 输出。

### Changed

- 规则版本从 2.10.0 升级到 2.11.0；配置存在性与配置行为覆盖分离，多入口同规则 TC 强制合并为平级入口分支。
- 权限组合覆盖按关系、目标范围、命中状态和指定用户数据形态确定性校验；CI 不再硬编码单一业务产物目录。
- 三个 QA Skill 接入对话交付契约；产物校验后使用渲染器生成最终聊天回复主体，并分开显示 `validation_status` 与 `sql_status`。

### Fixed

- 修复 XMind 按主维度分组时把合法的全局连续 TC 集合误判为必须按树遍历顺序递增，以及权限/分页需求被机械归入单一主维度的问题。

- 修复模拟/正式入口名称进入唯一键导致等价 TC 被拆分，以及明确枚举只生成配置项存在性用例而遗漏真实行为组合的问题。
- 修复 required combinations 自身漏项无法发现、多个组合共用同一超长步骤以及模糊关系 Oracle 可通过的问题；增加分组笛卡尔积复算和 branch/step/expected 定位，并在关系证据不足时保持 pending。

## [2.10.0] - 2026-07-18

### Added

- 新增 Workbook 完整树无损复验、索引与合法 Manifest 强一致校验，以及 Ubuntu/Windows、Python 3.10/3.12 的产物治理兼容矩阵。
- 新增真正可计算的 Testcase Value Assessment 模型组和 Golden 输出，并在评分前校验全部引用模型与跨模型链接。

### Changed

- 规则版本从 2.9.0 升级到 2.10.0；Manifest 组合来源 Hash 统一使用文本换行/BOM 归一化、二进制原始字节和规范化相对路径。
- 正式 CI 接入当前真实 Manifest、模型、Workbook、index 及临时 Workbook 复验。

### Fixed

- 阻止结构或容量 Evidence 推导自动去重等额外业务行为，阻止模糊统计口径和无基线回归断言。
- 修复 `insufficient_inputs` 产生低价值或简化建议的问题。

## [2.9.0] - 2026-07-18

### Added

- 新增证据精确定位、Acceptance/Risk 派生证据、confirmed 链路和字段结构不能推导业务行为的通用校验与回归测试。
- 新增 `validate_testcase_index.py` 和 `verify_xmind.py` 正式入口，校验 passed Manifest 唯一登记及 XMind 无损转换。

### Changed

- 规则版本从 2.8.0 升级到 2.9.0；Manifest 的测试设计状态与 SQL 状态正式分离，允许完整产物使用 `passed + sql_status=blocked`。
- XMind 模糊断言扩展到“按已确认规则处理”等占位表达，并继续保持无硬长度门禁、无损语义精简和混合逻辑括号规则。

### Fixed

- 修复机械复用首行证据、无关 Risk/Acceptance 证据、字段存在越权扩写行为用例，以及 passed Manifest 漏登或重复登记仍可完成的问题。

## [2.8.0] - 2026-07-18

### Added

- 新增 blocking Confirmation 解除后的完整状态迁移与原始任务自动续跑契约，覆盖 Confirmation 证据、关联 Fact、风险、验收标准、Risk Matrix、Testcase Model 和正式产物链。
- 新增 XMind 无损语义精简规则与校验测试，允许明确的比较、集合、逻辑和状态迁移符号；拒绝截断标记，并提示未加括号的混合 AND/OR。

### Changed

- 规则版本从 2.7.0 升级到 2.8.0；需求、用例与产物 Skill 在 blocking 归零后自动完成原始任务，不要求用户重复发送继续指令。
- 完整交付明确要求 Requirement Analysis Model、Risk Coverage Matrix、Testcase Model、XMind Markdown、Workbook、Manifest 和索引全部通过正式复验。

### Fixed

- 修复只更新需求报告和 XMind Markdown、未同步 JSON 模型与正式产物的问题。
- 明确 XMind 不使用固定字符上限，不因节点较长失败或告警，也不自动改写用户文本。

## [2.7.0] - 2026-07-17

### Added

- 新增独立、可选的 Testcase Value Assessment Model、生成式 JSON Schema 和七维确定性评分能力。
- 新增 P0 Risk 与历史缺陷回归保护、持久化结果全字段重算校验，以及路径、模型 ID、归一化 Hash 和 TC 完整性校验。
- `validate_testcase_quality.py` 新增可选 `--value-assessment`，稳定输出 error、warning、suggestion 和评分摘要。

### Changed

- 规则版本从 2.6.0 升级到 2.7.0；测试用例设计与产物校验 Skill 增加可选 Assessment 职责边界。
- 阶段一 warning 和 suggestion 保持非阻塞；Assessment 不影响 XMind 层级、Manifest 计数、Testcase Model、Execution Model 或既有交付流程。

## [2.6.0] - 2026-07-17

### Added

- Evidence Reference 真实来源、路径、哈希、时间和状态门禁。
- Schema 2.0.0、Missing Fact blocking Confirmation、Pending 草稿产物契约和 Execution Instance 证据契约。
- DDL 完整消费检查、SQL Identifier 真实来源校验、Risk/Diff 双向一致性校验和 API 健康断言白名单。

### Changed

- 规则版本从 2.5.0 升级到 2.6.0；结构化模型 Schema 从 1.0.0 升级到 2.0.0。
- SQL author 继续唯一读取 `rules-repository.json.sql_defaults.author`，默认配置仍为 `Rainx`。

### Fixed

- 阻止不存在或失真的 Evidence、Missing Fact、Pending Workbook、DDL nullable 推断、虚假报告 ID 和执行证据绕过正式校验。

### Removed

## [2.5.0] - 2026-07-17

### Added

- 新增真实 Requirement、Diff、Risk、Testcase 模型联合校验器 `scripts/validate_models.py`。
- 新增结构化疑似缺陷、风险处置状态、SQL 标识证据、Testcase 执行辅助字段与 API 参数健康断言范围契约。
- 新增统一 Evidence Reference、可选 Testcase Execution Instance，以及来源文件哈希变化后的 stale/reconfirm 校验。
- 新增 `tests/fixtures/anti_hallucination/` 八类独立反幻觉夹具、Golden 结果和 CI 统一回归入口。

### Changed

- 阻塞待确认点强制保持 pending，未分类待确认点不再默认为 nonblocking。
- 收紧 confirmed Fact、DDL complete/partial、P0/P1/P2 覆盖、步骤预期、模糊断言和 SQL 路径规则。
- SQL author 改由 `rules-repository.json.sql_defaults.author` 配置，默认 `Rainx`。
- 调整禅道证据优先级和权限相关场景的默认判断。
- Diff Impact 的 `impact_chains`、`risks`、`suspected_defects` 全面强类型化，并增加引用 ID 的存在性与双向交叉校验。
- Testcase 独立维护分支数和执行实例数；执行实例不计入 `case_count`，无实际执行证据时仅允许 `not_run`。
- Complete DDL 增加主键、唯一键、Duplicate/Aggregate Key、分区、分桶、索引、Engine、Properties 的完整解析门禁。

### Fixed

- 修复 inference 可伪装 confirmed、DDL 解析警告仍标记 complete、阻塞问题仍可 passed、风险静默丢失和 SQL 顶层空映射绕过校验的问题。
- 明确 `content.code=0` 与 `content.msg=OK` 仅证明参数组合健康，不代表业务响应数据正确。
- integrated 仓库缺少 `sql_defaults.author` 时改为明确迁移失败，禁止旧姓名、系统用户名和静默回退。

## [2.4.0] - 2026-07-17

### Added

- 新增功能目录 README 治理规则与统一的版本历史文件。
- 新增 `scripts/validate_repository_docs.py`，校验目录 README、CHANGELOG 与 RULE_VERSION 的一致性。
- 新增对应单元测试，并将文档治理校验接入 CI 发布门禁。

### Changed

- 根 README 和 AGENTS 增加目录导航、文档影响判断及版本维护入口。
- Schema、Manifest 示例和相关 Golden 数据更新为规则版本 2.4.0。

## [2.3.0] - 2026-07-10

### Baseline

- 以可验证的 2.3.0 仓库状态作为版本历史基线。
- 更早版本的具体变更缺少可验证依据，待通过 Commit、tag、Release 或用户确认补充。
