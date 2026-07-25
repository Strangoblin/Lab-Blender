---
name: error-patterns
description: Common Blender MCP and bpy error patterns with diagnostic strategies
type: reference
tags: [blender, troubleshooting, error-patterns]
last_updated: 2026-07-25
source: initial-seed
---

# Error Patterns

## MCP Connection Errors

| 错误 | 症状 | 诊断方向 |
|------|------|----------|
| Connection Refused | `[Errno 61] Connection refused` | Blender 未运行或 addon 未启动 |
| Timeout | `socket.timeout` / 无响应 | Blender 主线程阻塞（渲染/计算） |
| Incomplete JSON | `json.JSONDecodeError` | 协议不匹配（缺少 `\0` 分隔符） |
| Unknown request type | `"Unknown request type"` | 使用了 ahujasid 格式而非官方 `{"type":"execute"}` |

## bpy 代码执行错误

| 错误 | 症状 | 诊断方向 |
|------|------|----------|
| `AttributeError: 'NoneType'` | 对象/数据块不存在 | 使用 `.get()` 而非 `[]` 索引 |
| `AttributeError: 'CompositorNodeTree' has no attribute 'inputs'` | Compositor 节点树没有 shader 接口 | 过滤 `ng.type == 'SHADER'` |
| `ReferenceError: StructRNA` | 数据块被释放 | 使用名称而非直接引用跨操作 |
| 非 JSON 可序列化 | `TypeError: Object of type X is not JSON serializable` | `result` 中只返回基本类型 |

## 节点组操作错误

| 错误 | 症状 | 诊断方向 |
|------|------|----------|
| 追加后找不到 | `bpy.data.node_groups.get()` 返回 None | 文件未保存导致数据丢失 |
| 节点组名冲突 | 同名组已存在 | 追加前检查或使用 `.copy()` 重命名 |
| Socket 连接失败 | `links.new()` 报错 | socket 类型不兼容或 index 不对 |
| 修改未生效 | 场景无变化 | 需要 `bpy.ops.wm.save_mainfile()` + 用户端 revert |

## 模式策略

### Research 模式
- 遇到任何错误 → 暂停，输出诊断信息，等待用户确认

### Production 模式
- MCP 连接错误 → 自动重试 2 次，然后回退到后台模式
- bpy 代码错误 → 自动修复（最多 3 次），记录到 learnings
- 节点组操作错误 → 检查并报告，不自动修复
