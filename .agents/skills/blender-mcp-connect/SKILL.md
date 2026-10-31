---
name: blender-mcp-connect
description: Verify and troubleshoot Blender MCP connection
---

# Blender MCP 连接

先查进程和端口，再发送只读握手。端口 `9876` 开放只说明服务监听，不证明当前实例打开了目标 `.blend` 文件。

```powershell
Get-Process blender -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle
Get-NetTCPConnection -LocalPort 9876 -State Listen -ErrorAction SilentlyContinue
```

读取 [MCP 协议与握手示例](../../agents/blender-agent/cli/blender-mcp.md)，核对响应中的 `filepath`、`is_dirty`、scene 和预期文件。官方 addon 使用 NUL 分隔的 `{"type":"execute","code":"...","strict_json":true}`；请求代码必须自行 `import bpy`，不能假定前次请求保留全局变量。

| 症状 | 处理 |
|---|---|
| 未监听 | 检查 Blender 与 MCP addon 是否启动 |
| 连接成功但无响应 | 核对 addon/server 来源、协议、NUL 分隔及主线程是否繁忙 |
| 多实例 | 查询连接实例的完整文件路径；窗口标题只作辅助 |
| 超时或响应解析失败 | 写入可能已经执行；先只读核查状态，不盲目重发 |
| 文件路径不符 | 选择正确实例或目标文件，不通过关闭其他用户实例解决 |

只读查询可在原因排除后重试。变更请求若结果不明，先核验目标状态；无法判定时报告阻塞。改用 [后台模式](../../agents/blender-agent/cli/blender-background.md) 前，必须同步用户未保存状态；MCP 不可达本身不证明后台写入安全。
