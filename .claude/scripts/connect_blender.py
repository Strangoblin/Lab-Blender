#!/usr/bin/env python3
"""Verify Blender MCP connection. Usage: python .claude/scripts/connect_blender.py"""

import json
import socket
import subprocess
import sys

HOST = "127.0.0.1"
PORT = 9876

def check_port():
    """Check if port 9876 is listening."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(2)
    try:
        sock.connect((HOST, PORT))
        sock.close()
        return True
    except (ConnectionRefusedError, socket.timeout, OSError):
        return False

def check_blender_process():
    """Check if Blender is running."""
    try:
        result = subprocess.run(
            ["powershell", "-Command",
             "Get-Process blender -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle"],
            capture_output=True, text=True, timeout=5
        )
        return result.stdout.strip()
    except Exception as e:
        return f"Process check failed: {e}"

def test_mcp():
    """Send a test request to Blender MCP."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)
    try:
        sock.connect((HOST, PORT))
        req = json.dumps({
            "type": "execute",
            "code": "result = {'status': 'ok', 'scene': bpy.context.scene.name}",
            "strict_json": True
        })
        sock.sendall(req.encode("utf-8") + b"\0")
        buf = bytearray()
        while b"\0" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buf.extend(chunk)
        resp = json.loads(buf[:buf.index(b"\0")].decode("utf-8"))
        return resp
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        sock.close()

def main():
    status = {"mcp_port": False, "blender_running": False, "mcp_responding": False}
    status["mcp_port"] = check_port()
    status["blender_processes"] = check_blender_process()

    if status["mcp_port"]:
        resp = test_mcp()
        status["mcp_responding"] = resp.get("status") == "ok"
        status["response"] = resp

    print(json.dumps(status, indent=2, ensure_ascii=False))
    return 0 if status["mcp_responding"] else 1

if __name__ == "__main__":
    sys.exit(main())
