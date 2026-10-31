#!/usr/bin/env python3
"""
Pre-operation save: ensure user's unsaved changes are committed before agent operates.

Usage: python .agents/agents/blender-agent/scripts/pre_op_save.py [blend_path]
Exit 0 if safe to proceed, exit 1 if conflict needs manual resolution.
May save the currently open .blend when the target matches and has pending changes.
"""
import argparse
import json
import sys

from blender_runtime import blend_file, endpoint, mcp_request
from connect_blender import check_blender_process

BLEND_PATH = str(blend_file())


def mcp_send(code: str, *, host=None, port=None) -> dict:
    """Send code to Blender MCP and return response."""
    try:
        return mcp_request(code, timeout=5, host=host, port=port)
    except (OSError, ValueError) as e:
        return {"status": "error", "message": str(e)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blend_path", nargs="?", help="Target .blend (default: BLENDER_FILE or project Library.blend)")
    parser.add_argument("--target", help="Target .blend; takes precedence over the positional path")
    parser.add_argument("--host", help="MCP host (default: BLENDER_HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, help="MCP port (default: BLENDER_PORT or 9876)")
    args = parser.parse_args(argv)
    target = str(blend_file(args.target or args.blend_path))
    # Step 1: Check if Blender is running and has the file open
    resp = mcp_send(f"""
import bpy, os
target = {target!r}
current = bpy.data.filepath
target_norm = os.path.normcase(os.path.realpath(target))
current_norm = os.path.normcase(os.path.realpath(current)) if current else ''
is_same = target_norm == current_norm
is_dirty = bpy.data.is_dirty
result = {{
    'blender_running': True,
    'file_open': current,
    'is_same_file': is_same,
    'is_dirty': is_dirty,
}}
""", host=args.host, port=args.port)

    if resp.get("status") == "error":
        # A successful local process check can establish that no editor is open.
        # An unavailable process checker or unreachable remote host cannot.
        try:
            host, _ = endpoint(args.host, args.port)
        except ValueError:
            host = None
        if host in {"127.0.0.1", "localhost", "::1"}:
            processes = check_blender_process()
            if not processes:
                print(json.dumps({"status": "ok", "action": "proceed_background",
                                 "reason": "Local process check succeeded: no Blender editor is running"}))
                return 0
        print(json.dumps({"status": "error", "action": "manual_resolve",
                         "reason": f"Cannot verify open-file state: {resp.get('message', 'MCP unavailable')}",
                         "hint": "Before a background write, confirm that no editor has unsaved changes to this target"}))
        return 1

    result = resp.get("result", {})
    if (resp.get("status") != "ok" or not isinstance(result, dict)
            or not {"is_same_file", "is_dirty", "file_open"} <= result.keys()
            or not isinstance(result["is_same_file"], bool)
            or not isinstance(result["is_dirty"], bool)
            or not isinstance(result["file_open"], str)):
        print(json.dumps({"status": "error", "action": "manual_resolve",
                         "reason": "Blender MCP returned an incomplete pre-operation result"}))
        return 1
    if not result.get("is_same_file"):
        # The MCP instance does not establish the state of other open editors.
        print(json.dumps({"status": "error", "action": "manual_resolve",
                         "reason": "MCP is attached to a different file; the target may be open in another Blender instance",
                         "hint": "Confirm that all Blender instances have no unsaved changes to this target before a background write"}))
        return 1

    if result.get("is_dirty"):
        # Step 2: File is dirty — save user's changes first
        save_resp = mcp_send("""
import bpy
try:
    bpy.ops.wm.save_mainfile()
    result = {'status': 'ok', 'saved': True}
except Exception as e:
    result = {'status': 'error', 'message': str(e)}
""", host=args.host, port=args.port)
        saved = save_resp.get("result", {})
        if save_resp.get("status") != "ok" or not isinstance(saved, dict) or saved.get("status") != "ok" or saved.get("saved") is not True:
            message = saved.get("message") if isinstance(saved, dict) else None
            print(json.dumps({"status": "error", "action": "manual_resolve",
                             "reason": f"Failed to save: {message or save_resp.get('message', 'save was not confirmed')}"}))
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
