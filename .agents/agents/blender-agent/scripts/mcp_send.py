"""Run a local Python file inside the live Blender GUI via MCP.

Usage: python .agents/agents/blender-agent/scripts/mcp_send.py <file.py>
The file executes in the addon namespace and must import bpy itself.
Executing a script can modify the live scene; this helper does not save it.
"""

import argparse
import ast
import json
from pathlib import Path
import sys

from blender_runtime import PROJECT_ROOT, mcp_request


def ask(code, timeout=300, *, host=None, port=None):
    return mcp_request(code, timeout=timeout, host=host, port=port)


def file_code(path, remote_file=None):
    """Read locally; unwrap project adapters before sending code to Blender."""
    path = Path(path).expanduser().resolve()
    code = path.read_text(encoding="utf-8")
    legacy = PROJECT_ROOT / ".claude" / "scripts"
    if path.parent == legacy and code.startswith('"""Compatibility entry; edit .agents/agents/blender-agent/scripts/'):
        path = Path(__file__).resolve().parent / path.name
        code = path.read_text(encoding="utf-8")
    module = ast.parse(code, filename=path.name)
    needs_file = any(isinstance(node, ast.Name) and node.id == "__file__" for node in ast.walk(module))
    if needs_file and remote_file is None:
        raise ValueError(f"{path.name} requires __file__. Supply --remote-file with its path on the Blender host; any sibling imports must exist there.")
    if remote_file is not None:
        # The caller explicitly supplies a Blender-host path; never infer it
        # from the local input file, which may be on a different computer.
        return ("import os as _mcp_os, sys as _mcp_sys\n"
                f"__file__ = {str(remote_file)!r}\n"
                "__name__ = '__main__'\n"
                "_mcp_directory = _mcp_os.path.dirname(_mcp_os.path.abspath(__file__))\n"
                "if _mcp_directory not in _mcp_sys.path:\n"
                "    _mcp_sys.path.insert(0, _mcp_directory)\n"
                f"exec(compile({code!r}, __file__, 'exec'), globals())\n")
    # Compile separately so a script's future imports remain valid even though
    # the execute request first establishes its file-execution namespace.
    return ("__name__ = '__main__'\n"
            f"exec(compile({code!r}, {path.name!r}, 'exec'), globals())\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Python file to execute in the live Blender session")
    parser.add_argument("--host", help="MCP host (default: BLENDER_HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, help="MCP port (default: BLENDER_PORT or 9876)")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--remote-file", help="Explicit script path on the Blender host for __file__ and sibling imports; does not upload sibling files")
    args = parser.parse_args(argv)
    try:
        response = ask(file_code(args.file, args.remote_file), args.timeout, host=args.host, port=args.port)
    except (OSError, ValueError, SyntaxError) as error:
        response = {"status": "error", "message": str(error)}
    print(json.dumps(response, ensure_ascii=False))
    result = response.get("result", {})
    return 1 if response.get("status") == "error" or (isinstance(result, dict) and result.get("status") == "error") else 0


if __name__ == "__main__":
    sys.exit(main())
