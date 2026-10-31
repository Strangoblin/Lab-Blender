"""Agent-independent project paths and Blender process/TCP helpers.

Importing this module never connects to Blender or starts a process.
"""

import json
import os
from pathlib import Path
import shutil
import socket
import subprocess


def project_root():
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "AGENTS.md").is_file() and (candidate / ".agents").is_dir():
            return candidate
    raise RuntimeError("Project root not found: expected AGENTS.md beside .agents/.")


PROJECT_ROOT = project_root()


def blend_file(value=None):
    """Resolve CLI/environment paths relative to the project root."""
    selected = value if value is not None else os.environ.get("BLENDER_FILE", "Library.blend")
    path = Path(selected).expanduser()
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def endpoint(host=None, port=None):
    host = host if host is not None else os.environ.get("BLENDER_HOST", "127.0.0.1")
    port = int(port if port is not None else os.environ.get("BLENDER_PORT", "9876"))
    if not host or not 1 <= port <= 65535:
        raise ValueError("BLENDER_HOST must be nonempty; BLENDER_PORT must be 1–65535.")
    return host, port


def _windows_blender():
    """Find registered Blender installations without assuming a machine path."""
    if os.name != "nt":
        return None
    import winreg

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\blender.exe", 0, winreg.KEY_READ | view) as key:
                    path = Path(winreg.QueryValueEx(key, "")[0].strip('"'))
                    if path.is_file():
                        return str(path)
            except OSError:
                pass
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", 0, winreg.KEY_READ | view) as uninstall:
                    for index in range(winreg.QueryInfoKey(uninstall)[0]):
                        try:
                            with winreg.OpenKey(uninstall, winreg.EnumKey(uninstall, index)) as entry:
                                name = winreg.QueryValueEx(entry, "DisplayName")[0]
                                if "blender" not in str(name).lower():
                                    continue
                                for field in ("InstallLocation", "DisplayIcon"):
                                    try:
                                        value = winreg.QueryValueEx(entry, field)[0]
                                        path = Path(str(value).rsplit(",", 1)[0].strip('"'))
                                        if field == "InstallLocation":
                                            path = path / "blender.exe"
                                        if path.is_file():
                                            return str(path)
                                    except OSError:
                                        pass
                        except OSError:
                            pass
            except OSError:
                pass
    return None


def blender_executable(value=None):
    selected = value if value is not None else os.environ.get("BLENDER_EXE")
    if selected:
        path = Path(selected).expanduser()
        if path.is_file():
            return str(path.resolve())
        found = shutil.which(str(selected))
        if found:
            return found
        raise FileNotFoundError(f"Blender executable not found: {selected!r}. Set BLENDER_EXE to a valid executable.")
    found = shutil.which("blender") or _windows_blender()
    if found:
        return found
    raise FileNotFoundError("Blender executable not found. Set BLENDER_EXE or add Blender to PATH.")


def mcp_request(code, timeout=300, host=None, port=None):
    """Send one NUL-terminated request and require a complete response."""
    with socket.create_connection(endpoint(host, port), timeout=timeout) as connection:
        request = {"type": "execute", "code": code, "strict_json": True}
        connection.sendall(json.dumps(request).encode("utf-8") + b"\0")
        buffer = bytearray()
        while b"\0" not in buffer:
            chunk = connection.recv(65536)
            if not chunk:
                raise ConnectionError("Blender MCP closed before the NUL-terminated response completed.")
            buffer.extend(chunk)
        response = json.loads(buffer[:buffer.index(b"\0")].decode("utf-8"))
        if not isinstance(response, dict):
            raise ValueError("Blender MCP response must be a JSON object.")
        return response


def run_background(code, target=None, blender=None, timeout=60):
    target = blend_file(target)
    if not target.is_file():
        raise FileNotFoundError(f"Blender file not found: {target}")
    try:
        completed = subprocess.run(
            [blender_executable(blender), "--background", str(target), "--python-expr", code],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.SubprocessError as error:
        raise RuntimeError(f"Blender background process failed: {error}") from error
    if completed.returncode:
        raise RuntimeError(f"Blender exited with code {completed.returncode}: {(completed.stderr or completed.stdout)[-2000:]}")
    marker = "__RESULT__"
    index = completed.stdout.rfind(marker)
    if index < 0:
        raise ValueError(f"Blender did not return {marker}: {completed.stdout[-2000:]}")
    result, _ = json.JSONDecoder().raw_decode(completed.stdout[index + len(marker):].lstrip())
    if not isinstance(result, dict):
        raise ValueError("Blender result must be a JSON object.")
    return result
