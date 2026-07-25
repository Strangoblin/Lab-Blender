---
name: blender-editor-platform
description: Blender Editor availability detection and capability matrix
type: platform
---

# Blender Editor Platform

## 可用性检测

在执行任何 Blender 操作前，检测 Editor 状态：

```bash
# 检查 Blender 进程
Get-Process blender -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle

# 检查 MCP 端口
netstat -ano | grep 9876
```

## 状态矩阵

### Connected（Blender 运行 + MCP 端口开放）
- ✅ MCP `execute_code`（直连 TCP）
- ✅ 场景读取/修改
- ✅ 节点组操作
- ✅ 材质创建/修改
- ✅ 截图（通过 MCP）
- ✅ 后台 Blender 模式（单独进程）

### Disconnected（Blender 未运行或 MCP 未启动）
- ✅ 后台 Blender 模式（`blender --background`）
- ✅ 文件读取（直接读 .blend）
- ✅ 脚本编写（Python/bpy）
- ❌ MCP 直连
- ❌ 交互式场景操作
- ⚠️ 所有操作需通过 `blender --background --python-expr "..."` 完成

### Degraded（Blender 运行但 MCP 端口被占用）
- ⚠️ 检测占用端口的进程
- ⚠️ 如果另一个 Blender 实例占用 → 使用 MCP 通信
- ⚠️ 如果非 Blender 进程占用 → 提示用户清理端口

## 操作策略

### Connected 模式
- 小型查询 → MCP `{"type": "execute", "code": "..."}`
- 节点组追加 → 后台 Blender `--background`（避免干扰用户交互会话）
- 优先级：MCP 直连 > 后台模式

### Disconnected 模式
- 所有操作 → 后台 Blender `--background`
- 操作后输出追加标记："Blender not running interactively — background mode used"
- 无法截图
- 修改后自动保存 `.blend`

## 连接恢复
- 如果 Blender 重新启动：等待 MCP addon 自动绑定端口（通常 2-5 秒）
- 如果端口被占用：检查是否另一个 Blender 实例，可能是正常的
- 如果 `blender-mcp.exe` 不可用：使用直接 TCP 作为后备

## 多实例处理
用户可能同时运行多个 Blender 实例。此时：
- 只有一个实例可以占用端口 9876
- 通过 MCP 连接的实例是"主"实例
- 其他实例的文件通过后台模式操作
- 通过窗口标题（MainWindowTitle）区分不同实例操作的文件
