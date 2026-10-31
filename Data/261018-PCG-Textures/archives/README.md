# SDS Texture Library 归档

这里保存 SDS 正式纹理库的历史基线，仅用于回滚、对照和证据复核。活动正式入口是 `../SDS-Texture-Library/SDS-Texture-Library.blend`。

## 内容

| 目录 | 基线 | SHA256 |
|---|---|---|
| `SDS-Texture-Library-v1/` | 原始正式基线，Common 79 节点 / 124 连线 | `98796592c96750b4a47788c88d268f56747c3d2957da447d86d2141c453fd375` |
| `SDS-Texture-Library-v2/` | Common 去重基线，63 节点 / 107 连线 | `8c01ca4e21b5a4da76bdd07dccb37608ce7ab5547a31940c718c10a79a9777a3` |

每个目录都保留自己的 README、previews、recovery 和历史 reports。文件未修改，哈希与归档前一致。

## 使用边界

- 不要把这些 `.blend` 链接为活动资产或生产依赖。
- 需要回滚时，先复制目标文件到临时位置，再按正式版验证流程检查；不要直接覆盖唯一正式入口。
- 正式版构建脚本从 `SDS-Texture-Library-v2/` 读取去重后的 Common 基线；归档目录移动会破坏脚本路径，应先恢复路径或修改脚本常量。
- 归档不是新的版本分支；后续纹理开发从 `../SDS-Texture-Library/` 派生，不在此目录继续修改。