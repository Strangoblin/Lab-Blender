"""Launch independent Blender workers without importing historical PCG entrypoints."""
from pathlib import Path
import os
import shutil
import subprocess

from pcg.core.paths import project_root


def blender_executable(value=None):
    selected = value or os.environ.get('BLENDER_EXE')
    if selected:
        path = Path(selected).expanduser()
        if path.is_file():
            return str(path.resolve())
        found = shutil.which(str(selected))
        if found:
            return found
        raise FileNotFoundError('BLENDER_EXE/--blender-exe does not resolve to an executable')
    found = shutil.which('blender')
    if found:
        return found
    raise FileNotFoundError('Set BLENDER_EXE or --blender-exe; no Blender executable is on PATH')


def run_worker(script, arguments=(), blender=None):
    """Factory-startup isolates workers; the worker opens any source explicitly."""
    root = project_root()
    script = Path(script).resolve()
    if not script.is_relative_to(root / '.agents') or not script.is_file():
        raise ValueError('Worker must be an existing shared .agents script')
    command = [blender_executable(blender), '--background', '--factory-startup',
               '--python-exit-code', '1', '--python', str(script), '--', *map(str, arguments)]
    return subprocess.call(command, cwd=root)
