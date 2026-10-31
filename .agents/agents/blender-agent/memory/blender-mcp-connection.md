---
name: blender-mcp-connection
description: How to connect to Blender via MCP for tool execution, including protocol details and troubleshooting
type: configuration
tags: [blender, mcp, connection, protocol, troubleshooting]
last_updated: 2026-10-06
source: initial-seed
---

# Blender MCP Connection

## Addon Details
- **Extension**: `lab_blender_org/mcp` v1.0.0 (Blender Foundation official)
- **Installed at**: `%APPDATA%/Blender Foundation/Blender/5.2/extensions/lab_blender_org/mcp/`
- **TCP Socket**: `localhost:9876`
- **Protocol**: Null-byte-delimited JSON over TCP

## Protocol Format

### Request
```json
{"type": "execute", "code": "<python code>", "strict_json": true}
```
Terminated by `\0` (null byte). Max request size: 10 MiB.

### Response
```json
{"status": "ok", "result": {"key": "value"}}
```
Or `{"status": "error", "message": "traceback..."}`. Also null-byte terminated.

### Response may include
- `stdout` — captured print output
- `stderr` — captured error output

## Python API (via execute_code)
- 显式 `import bpy` 后访问 bpy；addon 的执行命名空间不预置它
- Return data via `result = {"key": value}` dict
- Avoid returning Blender objects directly (not JSON-serializable)
- Use `check_is_finished` for long-running deferred operations

## Current Project Bridge
根 `.mcp.json` 使用 `uvx` 运行 `otinori/blender-mcp-bridge`，设置 `BLENDER_HOST=localhost`、`BLENDER_PORT=9876`。配置以该文件为准；不同客户端自行映射 MCP 注册。

## Historical VS Code MCP Bridge (2026-08-30)
- **Command**: `C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\Scripts\blender-mcp.exe`
- **Type**: stdio → TCP bridge
- **Protocol**: MCP stdio ↔ Blender MCP TCP (same repo, naturally compatible)

## Background Mode Access
```bash
blender --background "Library.blend" --python-expr "..."
```
For operations that need full Blender context outside the MCP addon.

## Troubleshooting

| Symptom | Check |
|---------|-------|
| No response from MCP | Is Blender running? Is the addon enabled? |
| Port in use by another process | PowerShell `Get-NetTCPConnection -LocalPort 9876 -ErrorAction SilentlyContinue` — Blender should be LISTENING |
| Connection refused | Blender MCP addon not started; toggle it in preferences or restart Blender |
| Multiple Blender instances | Only one can use port 9876; stop the other or change ports |
| `blender-mcp.exe` not found | Reinstall via `pip install` from `projects.blender.org/lab/blender_mcp.git` |
| `JSONDecodeError: Expecting ',' delimiter` | Manual JSON with escaped quotes breaks (e.g. `\"` inside single-quoted Python bytes). Build requests with `json.dumps({"type":"execute","code":code,"strict_json":True})` and append `\0` |

## Target identity and retry
多实例通过 `bpy.data.filepath` 与 `bpy.data.is_dirty` 确认目标。写入超时后先读回实际状态，不盲目重复执行。MCP 和直接 TCP 是不同通道，见 [接入契约](../../../interfaces/agent-adapters.md)。
