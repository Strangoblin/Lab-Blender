---
name: blender-mcp-connection
description: How to connect to Blender via MCP for tool execution, including protocol details and troubleshooting
type: configuration
tags: [blender, mcp, connection, protocol, troubleshooting]
last_updated: 2026-08-30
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
- Full `bpy` access
- Return data via `result = {"key": value}` dict
- Avoid returning Blender objects directly (not JSON-serializable)
- Use `check_is_finished` for long-running deferred operations

## VS Code MCP Bridge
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
| Port in use by another process | `netstat -ano \| grep 9876` — Blender should be LISTENING |
| Connection refused | Blender MCP addon not started; toggle it in preferences or restart Blender |
| Multiple Blender instances | Only one can use port 9876; stop the other or change ports |
| `blender-mcp.exe` not found | Reinstall via `pip install` from `projects.blender.org/lab/blender_mcp.git` |
| `JSONDecodeError: Expecting ',' delimiter` | Manual JSON with escaped quotes breaks (e.g. `\"` inside single-quoted Python bytes). Build requests with `json.dumps({"type":"execute","code":code,"strict_json":True})` and append `\0` |
