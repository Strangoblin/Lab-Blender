---
name: blender-mcp-connect
description: Verify and troubleshoot Blender MCP connection
author: system
version: 1.0.0
---

# blender-mcp-connect

验证 Blender MCP 是否可达并响应。

## 快速检查
```bash
netstat -ano | grep 9876
Get-Process blender -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle
```

## 深度验证（直连 TCP）
```python
import socket, json
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(5)
s.connect(("127.0.0.1", 9876))
req = json.dumps({"type": "execute", "code": "result = {'status': 'ok', 'scene': bpy.context.scene.name}", "strict_json": True})
s.sendall(req.encode() + b"\0")
buf = bytearray()
while b"\0" not in buf:
    buf.extend(s.recv(4096))
resp = json.loads(buf[:buf.index(b"\0")].decode())
print(resp["status"])
s.close()
```

## 诊断表
| 症状 | 诊断 | 解决 |
|------|------|------|
| 端口未监听 | Blender 未启动或 addon 未启用 | 启动 Blender → Preferences → 启用 MCP addon |
| 连接成功但无响应 | 协议不匹配 | 确认使用 `{"type":"execute",...}\0` 格式 |
| 多个 Blender 实例 | 只有一个占用 9876 | 关闭不需要的实例或使用后台模式 |
| 响应超时 | Blender 主线程忙 | 等待 Blender 完成当前操作后重试 |

## 后备方案
如果 MCP 不可用，使用后台模式：
```bash
blender --background "Library.blend" --python-expr "..."
```
