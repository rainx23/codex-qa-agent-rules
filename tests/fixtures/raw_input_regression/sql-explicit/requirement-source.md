# 显式 SQL 校验

## 需求

使用以下 SQL 查询指定运单的区域属性，并验证“查询结果与页面数据一致”：

```sql
select
    waybill_number
  , crm_receive_area_attribute
from dwd_biz.dwd_biz_waybill_extend_td
where waybill_number = ''
```

