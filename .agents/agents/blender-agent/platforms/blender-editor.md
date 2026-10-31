---
name: blender-editor-platform
description: Blender Editor availability detection and capability matrix
type: platform
---

# Blender Editor 可用性

执行 Blender 操作前检查进程、端口和目标文件，按能力选 MCP 或后台 CLI，不以 agent 品牌区分。

```powershell
Get-Process blender -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle
Get-NetTCPConnection -LocalPort 9876 -State Listen -ErrorAction SilentlyContinue
```

随后使用 [MCP 只读握手](../cli/blender-mcp.md) 检查协议、`filepath`、scene、`is_dirty`。端口监听只是连接线索，不证明端口所属进程或当前文件正确。

| 状态 | 可用能力 | 处理 |
|---|---|---|
| Connected：握手成功且文件已核对 | MCP 场景查询、支持的节点/材质操作、可用时截图；后台 CLI | 小型操作可用 MCP；后台写入先同步未保存状态 |
| Disconnected：无可用 MCP | 后台只读检查、脚本编写；已同步后磁盘写入 | 排除其他交互实例持有目标文件，不把不可达当安全证据 |
| Degraded：端口占用或协议/目标不符 | 文件与进程诊断、后台只读查询 | 找到端口进程并验证目标，避免操作错误实例 |

后台模式没有交互窗口截图；读取当前场景和读取磁盘文件是不同快照。只有任务要求文件持久化时保存，并在退出前核验结果。

## 多实例与恢复

- 一个端点只连接一个实例；它不是所有 Blender 实例的默认主实例。
- 窗口标题辅助定位，MCP 响应的完整文件路径用于核验；同时检查其他实例是否打开同一文件。
- 重启后可等待 addon 重新监听，常见为数秒；然后重新只读握手。
- 非 Blender 进程占用端口时，报告进程与冲突；不自动关闭用户进程。
- MCP CLI 不可用时，若 addon 确实匹配，可使用 TCP；写入结果不明时先核查，不切换通道重发。
- 后台修改同一 `.blend` 前保存或隔离用户改动，完成后说明结果位置；重新载入前确认没有新改动。

详细同步条件见 [安全参考](../references/safety.md)。
