# 共享技能索引

这里是项目技能的唯一编辑位置。任意 agent 可按任务直接读取对应 `SKILL.md`；平台发现入口只链接到此处，不维护第二份正文。

| 技能 | 何时读取 |
|---|---|
| [blender-mcp-connect](blender-mcp-connect/SKILL.md) | 连接检查、协议及目标实例诊断 |
| [blender-node-reference](blender-node-reference/SKILL.md) | 节点类型、接口和 socket 连接 |
| [blender-node-group-ops](blender-node-group-ops/SKILL.md) | 克隆、重命名和节点组连接 |
| [blender-material-apply](blender-material-apply/SKILL.md) | 创建材质并分配给指定物体 |
| [blender-shader-io](blender-shader-io/SKILL.md) | 在 `.blend` 文件之间追加或导出节点组 |
| [memory-maintenance](memory-maintenance/SKILL.md) | 维护角色记忆索引及事实一致性 |
| [pcg-change-validation](pcg-change-validation/SKILL.md) | PCG 按变更选择检查、复用证据、控制批处理和报告规模 |
| [pcg-geometry-review](pcg-geometry-review/SKILL.md) | 建筑几何与语义验收、风险部位精查及视觉抽检 |

技能以 `name`、`description` frontmatter 供发现；直接读取正文即可执行，客户端适配仅负责发现与入口。
