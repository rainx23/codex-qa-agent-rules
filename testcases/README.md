# Testcases

当前无已归档业务测试用例。

## 目录定位

仅保存 Formal 流程追加的正式业务产物和索引；自动化示例与 Golden 数据统一位于 `tests/fixtures/`。

## 主要内容

| 路径 | 作用 | 是否手工维护 |
| --- | --- | --- |
| `index.md` | Formal 产物追加索引；当前仅保留空表头 | 否，由统一 CLI 更新 |

`index.md` 唯一正式表格结构为 `Artifact | Archive | Manifest`；当前没有历史归档数据行。

## 使用入口

- 使用 `python scripts/qa.py archive ...` 生成并登记第一条 Formal 产物。

## 维护约束

- 不在此目录保存示例、Golden、草稿或历史兼容产物。
- 当前不存在自动生成的业务产物；Formal 归档成功后才会新增版本目录和索引行。
- 已存在的 Index Schema 非法时必须在发布前失败，不做运行时自动迁移。

版本与完整变更历史统一见 [CHANGELOG.md](../CHANGELOG.md)。
