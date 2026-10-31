# PCG 历史证据归档

日常研发从[工作流](../../../.agents/agents/blender-agent/workflows/building-pcg-development.md)进入。三份正式文件已完成模块化切换，详情见[第6步交接](../../../.agents/agents/blender-agent/references/pcg/finalization-step6.md)。本目录收纳旧报告、预览和退出活动链的源码；活动绑定、文档直链、编译来源包及有效恢复继续保留。本次重构已收尾，不重写Git历史或删除仍有维护用途的资产。

2026-10-17：新增 `source-20261017/index.json` 与源码压缩包，按 Git `434be04` 原相对目录保存 243 个脚本、测试及配套文件；完整恢复并在独立目录导入旧开发入口后，移出了 60 个已无活动消费者的旧工具。当前执行清单由 `qa/tool_inventory.py` 的显式入口与导入闭包产生，不扫描旧研究工具。归档包含原始依赖，当前文档直链及注册表绑定仍原位保留。

`history-20261016/index.json` 将原始仓库路径、字节数和 SHA256 映射到 `evidence.zip` 内同名成员，并绑定整个压缩包。历史收据及成员原始字节未改写；旧 JSON 内部引用保留原路径，可通过映射查询。活动注册表直接绑定和当前四个包级命令读取的输入均保留物理文件。

从仓库根操作（纯 Python，不连接 Blender）：

```powershell
python .agents/agents/blender-agent/scripts/pcg/core/archive.py verify --index Data/261006-PCG/archives/history-20261016/index.json
python .agents/agents/blender-agent/scripts/pcg/core/archive.py restore --index Data/261006-PCG/archives/history-20261016/index.json --destination .git/pcg-restore-history-20261016
python .agents/agents/blender-agent/scripts/pcg/core/archive.py restore --index Data/261006-PCG/archives/source-20261017/index.json --destination .git/pcg-restore-source-20261017
```

恢复目录必须全新，文件按原始相对目录展开，不覆盖工作区。Python 调用 `read_archived` 可读取单个原路径并核对成员摘要；批量审计先 `verify_archive` 一次，避免每个记录反复读取整个压缩包。

旧验证器使用直接路径读取，不能在缺失历史成员的当前工作区运行。需要重放时，在独立目录检出对应 Git 锚点，再将完整恢复树叠加到该目录；先核对归档记录与检出文件一致，不覆盖冲突文件。归档前完整树锚点为 `202f7aa`；各阶段凭据内更早的锚点仍有效。已有 Git 历史也可恢复当时完整树。

清理与恢复核验见[本轮维护回执](../reports/maintenance-20261016/result.json)。工作区文件减少与压缩节省是本地盘上的结果；历史 Git 对象仍保留，不改写提交历史。
