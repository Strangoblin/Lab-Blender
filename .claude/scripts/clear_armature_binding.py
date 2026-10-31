"""Compatibility entry; edit .agents/agents/blender-agent/scripts/clear_armature_binding.py instead."""
if "__file__" not in globals():
    raise RuntimeError("This legacy entry needs a filesystem path. Copy the canonical .agents/agents/blender-agent/scripts/clear_armature_binding.py body into Blender, or send this file through mcp_send.py.")

from pathlib import Path as _Path
import runpy as _runpy
import sys as _sys

_shared = _Path(__file__).resolve().parents[2] / ".agents" / "agents" / "blender-agent" / "scripts"
if str(_shared) not in _sys.path:
    _sys.path.insert(0, str(_shared))

if __name__ == "__main__":
    _runpy.run_path(str(_shared / "clear_armature_binding.py"), run_name="__main__")
else:
    _exports = _runpy.run_path(str(_shared / "clear_armature_binding.py"), run_name=__name__)
    globals().update({key: value for key, value in _exports.items()
                      if key not in {"__name__", "__file__", "__package__", "__spec__", "__loader__", "__cached__"}})
