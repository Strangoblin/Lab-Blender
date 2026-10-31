---
name: blender-mcp-cli
description: Complete reference for Blender MCP CLI commands and script interfaces
type: reference
---

# Blender MCP 协议与执行接口

项目使用官方 Blender MCP addon 的 `execute` 协议。addon 与 server 须来自兼容实现；社区 `ahujasid` 版协议不能混用。默认端点 `127.0.0.1:9876` 可通过运行环境配置覆盖。

## 只读握手

以下普通 Python 在 agent 主机运行；发送到 Blender 的代码显式 `import bpy`。NUL `\0` 分隔请求与响应，`strict_json` 使结果只含 JSON 基本类型。

```python
import json
import socket

code = """
import bpy
result = {
    'filepath': bpy.data.filepath,
    'is_dirty': bpy.data.is_dirty,
    'scene': bpy.context.scene.name,
    'version': bpy.app.version_string,
}
"""
with socket.create_connection(("127.0.0.1", 9876), timeout=5) as connection:
    request = {"type": "execute", "code": code, "strict_json": True}
    connection.sendall(json.dumps(request).encode("utf-8") + b"\0")
    buffer = bytearray()
    while b"\0" not in buffer:
        chunk = connection.recv(4096)
        if not chunk:
            raise ConnectionError("Connection closed before response terminator")
        buffer.extend(chunk)
    response = json.loads(buffer.split(b"\0", 1)[0].decode("utf-8"))
print(json.dumps(response, ensure_ascii=False))
```

确认响应成功，再核对 `result.filepath` 的规范化完整路径与预期目标；空路径表示未保存文件。端口和窗口标题不能单独证明目标文件身份；每次请求自行导入模块与查找数据块。

## 选择执行方式

| 方式 | 使用条件 |
|---|---|
| MCP TCP | 已确认目标交互实例；查询、小范围数据操作、可用时截图 |
| `blender --background` | 操作磁盘文件；写入前同步交互实例未保存状态 |
| `blender --python script.py` | 复杂脚本；显式指定文件与需要的上下文 |

后台操作和通用脚本见 [后台 CLI](blender-background.md)。只读场景查询：

```powershell
python .agents/agents/blender-agent/scripts/read_scene.py --json "Library.blend"
```

查询当前实例着色器节点组的请求代码：

```python
import bpy
result = [ng.name for ng in bpy.data.node_groups if ng.type == "SHADER"]
```

## 失败处理

连接拒绝、超时、截断响应和 JSON 错误见 [错误参考](../references/error-patterns.md)。超时或响应解析失败不代表写入未执行；变更请求先只读核查实际状态，不盲目重试或直接改用后台重复写入。无法确认执行结果时报告待核实项。
