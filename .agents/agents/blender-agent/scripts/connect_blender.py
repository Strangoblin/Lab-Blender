#!/usr/bin/env python3
"""Read-only Blender MCP connection check; does not save or modify the scene."""

import argparse
import json
import os
import socket
import subprocess
import sys

from blender_runtime import endpoint, mcp_request

def check_port(host=None, port=None):
    try:
        with socket.create_connection(endpoint(host, port), timeout=2):
            return True
    except (OSError, ValueError):
        return False

def check_blender_process():
    """Inspect local processes; the MCP host can also be remote."""
    try:
        command = (["powershell", "-NoProfile", "-Command",
                    "$ErrorActionPreference = 'Stop'; Get-Process | Where-Object { $_.ProcessName -eq 'blender' } | Select-Object Id, MainWindowTitle"]
                   if os.name == "nt" else ["ps", "-A", "-o", "pid=,comm=,args="])
        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
        if result.returncode:
            return f"Process check failed: exit {result.returncode}: {result.stderr.strip()}"
        if os.name == "nt":
            return result.stdout.strip()
        return "\n".join(line for line in result.stdout.splitlines()
                         if len(line.split(maxsplit=2)) >= 2
                         and line.split(maxsplit=2)[1].lower() in {"blender", "blender.exe"}).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return f"Process check failed: {e}"

def test_mcp(host=None, port=None):
    """Send a test request to Blender MCP."""
    try:
        return mcp_request("import bpy\nresult = {'status': 'ok', 'scene': bpy.context.scene.name}", timeout=5, host=host, port=port)
    except (OSError, ValueError) as e:
        return {"status": "error", "message": str(e)}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", help="MCP host (default: BLENDER_HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, help="MCP port (default: BLENDER_PORT or 9876)")
    args = parser.parse_args(argv)
    status = {"mcp_port": False, "blender_running": False, "mcp_responding": False}
    status["mcp_port"] = check_port(args.host, args.port)
    status["blender_processes"] = check_blender_process()
    status["blender_running"] = bool(status["blender_processes"] and not status["blender_processes"].startswith("Process check failed:"))

    if status["mcp_port"]:
        resp = test_mcp(args.host, args.port)
        result = resp.get("result", {})
        status["mcp_responding"] = resp.get("status") == "ok" and not (isinstance(result, dict) and result.get("status") == "error")
        status["response"] = resp

    print(json.dumps(status, indent=2, ensure_ascii=False))
    return 0 if status["mcp_responding"] else 1

if __name__ == "__main__":
    sys.exit(main())
