#!/usr/bin/env python3
"""
Pre-operation save: ensure user's unsaved changes are committed before agent operates.

Usage: python .claude/scripts/pre_op_save.py [blend_path]
Exit 0 if safe to proceed, exit 1 if conflict needs manual resolution.
"""
import socket
import json
import sys
import os

BLEND_PATH = sys.argv[1] if len(sys.argv) > 1 else r"C:\Programs\BlenderProjects\Lab-B\Library.blend"
HOST, PORT = "127.0.0.1", 9876


def mcp_send(code: str) -> dict:
    """Send code to Blender MCP and return response."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(5)
    try:
        s.connect((HOST, PORT))
        req = json.dumps({"type": "execute", "code": code, "strict_json": True})
        s.sendall(req.encode() + b"\0")
        buf = bytearray()
        while b"\0" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf.extend(chunk)
        return json.loads(buf[:buf.index(b"\0")].decode())
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        s.close()


def main():
    # Step 1: Check if Blender is running and has the file open
    resp = mcp_send(f"""
import bpy, os
target = r'{BLEND_PATH}'
current = bpy.data.filepath
target_norm = os.path.normpath(target).lower()
current_norm = os.path.normpath(current).lower() if current else ''
is_same = target_norm == current_norm
is_dirty = bpy.data.is_dirty
result = {{
    'blender_running': True,
    'file_open': current,
    'is_same_file': is_same,
    'is_dirty': is_dirty,
}}
""")

    if resp.get("status") == "error":
        # Blender not reachable via MCP — safe to use background mode
        print(json.dumps({"status": "ok", "action": "proceed_background",
                         "reason": "Blender not reachable via MCP"}))
        return 0

    result = resp.get("result", {})
    if not result.get("is_same_file"):
        # Different file open, or Blender has no file — safe
        print(json.dumps({"status": "ok", "action": "proceed_background",
                         "reason": "Different file open in Blender"}))
        return 0

    if result.get("is_dirty"):
        # Step 2: File is dirty — save user's changes first
        save_resp = mcp_send("""
import bpy
try:
    bpy.ops.wm.save_mainfile()
    result = {'status': 'ok', 'saved': True}
except Exception as e:
    result = {'status': 'error', 'message': str(e)}
""")
        if save_resp.get("status") == "error":
            print(json.dumps({"status": "error", "action": "manual_resolve",
                             "reason": f"Failed to save: {save_resp.get('message')}"}))
            return 1

        print(json.dumps({"status": "ok", "action": "saved_then_proceed",
                         "reason": "Saved user's pending changes before agent operation",
                         "hint": "User should File → Revert after agent completes"}))
        return 0
    else:
        # Clean file — safe
        print(json.dumps({"status": "ok", "action": "proceed_background",
                         "reason": "File is clean"}))
        return 0


if __name__ == "__main__":
    sys.exit(main())
