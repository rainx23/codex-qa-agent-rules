# SQL 验证规则

本规则只在需求、Diff 或用户明确要求命中“SQL验证”维度时加载。SQL验证是固定测试维度，不是业务 Profile；未命中时不得为了补齐维度而生成 SQL 用例。

## 真实性与 Blocking

SQL 中的 database、table、field、join table、join condition、where field、business key、calculation formula、aggregation rule、status value、date field、data scope 和 database dialect 必须来自当前任务的真实 Evidence。

允许的来源包括当前需求、用户确认、代码 Diff、mapper/repository/DAO、用户提供的 SQL 或表结构、数据库说明，以及当前任务中明确可信的代码实现。历史经验只能用于定位候选信息，不能成为本次 SQL 的事实。

当 SQL验证属于本次核心测试范围，而库表、字段、Join 关系、过滤字段、业务键、枚举值、计算口径、数据范围或数据库方言任一关键事实无法从当前 Evidence 唯一确定时，必须 Blocking：

1. 停止正式生成链并集中向用户确认。
2. 保存用户确认 Evidence。
3. 确认完成后再生成测试用例和 XMind。

确认前不得生成 SQL 用例、正式 XMind 或半成品 SQL，不得通过猜测完成内部构建。需求没有数据库验证要求且 Evidence 不足时，直接不生成“SQL验证”维度。

禁止根据中文字段名、页面字段、相似历史表或经验猜测库表、字段、关联关系、枚举、日期字段和计算口径。禁止使用 `<field>`、`<字段名>`、`xxx`、`TODO`、`某字段`、`某表` 等占位符，也不得输出伪 SQL。

## 可执行性

SQL验证 TC 必须包含可直接复制到数据库客户端执行的完整 SQL；测试人员最多只需替换明确测试值。不得只写“执行SQL验证区域属性”“查询数据库确认数据”“从某表获取字段”或“关联A表和B表检查结果”等自然语言摘要。

允许把待填写的测试值保留为空字符串：

```sql
select
    waybill_number
  , crm_receive_area_attribute
from dwd_biz.dwd_biz_waybill_extend_td
where waybill_number = ''
```

需求或用户已提供明确测试值时直接使用实际值。Markdown 和 XMind 必须完整保留 SQL，不得截断、改写成自然语言、只显示表名或只显示摘要。

## 格式规范

### 关键字与字段

- `select`、`from`、`where`、`inner join`、`left join`、`group by`、`order by`、`case when`、`with` 等 SQL 关键字使用小写。
- 多字段使用前置逗号；第一字段不加逗号，后续字段以两个空格和逗号开头。
- 默认不使用 `select *`，只查询当前验证需要的字段。
- 短表达式保持单行，例如 `case when t1.status = 10 then '正常' else '异常' end as status_name`。

```sql
select
    waybill_number
  , crm_receive_area_attribute
  , creation_date
from dwd_biz.dwd_biz_waybill_extend_td
where waybill_number = ''
```

### 表别名与 Join

简单单表 SQL 不强制别名。多表 SQL 统一使用 `t1`、`t2`、`t3`；只有 Evidence 明确两张表、关联字段、Join 关系和数据范围时才能写 Join。

```sql
select
    t1.waybill_number
  , t2.area_attribute
from database.table_a t1
inner join database.table_b t2
    on t2.id = t1.area_id
where t1.waybill_number = ''
```

不得仅因字段来自不同业务对象就猜测 Join，也不得为“看起来完整”增加无关表。

### CTE

CTE 使用 `v_` 前缀，注释放在 `with` 或前置逗号之前：

```sql
/*参数处理*/
with v_param as (
    select
        '${waybillNumber}' as waybill_number
)
/*区域属性*/
, v_area_attribute as (
    select
        t1.waybill_number
      , t1.crm_receive_area_attribute
    from dwd_biz.dwd_biz_waybill_extend_td t1
)
```

不得写成 `with` 后换行再写 CTE 名，也不得把注释放在 `with` 与 CTE 名之间。

### 参数、范围与注释

- 可复用参数使用明确语义名称，如 `${stockCode}`、`${strategyCode}`、`${startDate}`、`${endDate}`、`${queryDate}`、`${waybillNumber}`。
- 人工直接执行的简单查询可以用空字符串作为待替换测试值，不为参数化机械引入 CTE。
- 有明确业务键时必须使用有效 `where` 控制查询范围，禁止默认全表扫描。
- 默认不使用 `limit` 掩盖范围问题；仅在需求明确 TopN、分页或数量限制时使用。
- 不添加 author/create time 等顶部大段注释；只在必要时保留少量业务注释。

## 逻辑与方言

- 能提前限定的数据先过滤；后续 Join 只需要聚合结果时先聚合再 Join。
- 只关联验证当前结果必需的表，避免无效 Join 和无意义的数据炸开。
- JSON、数组仅在业务确需拆解时展开。
- Evidence 给出的表名、字段名、枚举值、关联字段和日期字段必须原样使用。
- 数量、金额、比例、汇总、指标和状态统计必须用完整 `sum`、`count`、`case when`、`group by` 等逻辑实现已确认口径。
- 计算公式、过滤范围或日期口径不明确时 Blocking，不能只写“通过SQL计算后和页面比较”。
- SQL 必须符合当前真实数据库类型与版本；方言影响可执行性而类型或版本未知时 Blocking。
- StarRocks/Doris 等场景只使用当前 Evidence 所指版本支持的语法和函数，不直接搬用不兼容的 MySQL、PostgreSQL 等方言。

## 用例表达

SQL验证 TC 的测试点、动作、完整 SQL 和可观察预期应保持连续、可执行，例如：

```text
SQL验证
→ TCxxx
→ 区域属性数据验证
→ 执行以下SQL查询指定运单区域属性
→ 完整SQL
→ 查询返回指定运单对应区域属性
→ SQL结果与页面展示结果一致
```

完整 SQL 可以与动作说明放在同一步骤文本中；预期应说明查询返回的具体业务数据以及与页面、接口或计算结果的比较关系。
