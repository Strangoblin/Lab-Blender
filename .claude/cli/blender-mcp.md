---
name: blender-mcp-cli
description: Complete reference for Blender MCP CLI commands and script interfaces
type: reference
---

# Blender MCP CLI Reference

## MCP 直连（TCP Socket）

### 发送请求
```python
import socket, json
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.connect(("127.0.0.1", 9876))
req = json.dumps({"type": "execute", "code": "<python>", "strict_json": True})
s.sendall(req.encode() + b"\0")
```

### 读取响应
```python
buf = bytearray()
while b"\0" not in buf:
    buf.extend(s.recv(4096))
resp = json.loads(buf[:buf.index(b"\0")].decode())
```

## 后台 Blender 模式

### 单行执行
```bash
blender --background "Library.blend" --python-expr "import bpy; print(bpy.context.scene.name)"
```

### 脚本执行
```bash
blender --background "Library.blend" --python script.py
```

### 常用操作速查
```bash
# 追加节点组
blender --background "Library.blend" --python-expr "
import bpy
with bpy.data.libraries.load('source.blend', link=False) as (df, dt):
    dt.node_groups = ['GroupName']
bpy.ops.wm.save_mainfile()
"

# 列出所有着色器节点组
blender --background "Library.blend" --python-expr "
import bpy
for ng in bpy.data.node_groups:
    if ng.type=='SHADER': print(ng.name)
"

# 场景快照
blender --background "Library.blend" --python-expr "
import bpy, json
data = {o.name: o.type for o in bpy.data.objects}
print(json.dumps(data, indent=2))
"
```

## vs Blender 内置 Python

| 方式 | 适用场景 |
|------|----------|
| MCP TCP (`localhost:9876`) | 交互式查询、小操作 |
| `blender --background` | 批量操作、文件级操作 |
| `blender --python script.py` | 复杂脚本、需要多次运行 |
