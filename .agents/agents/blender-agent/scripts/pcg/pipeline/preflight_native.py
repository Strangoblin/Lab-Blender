"""Coordinate fresh candidate writes, including known background-only workers.

The existing pre-op check remains authoritative when it succeeds. A generic
MCP-unreachable result can be resolved only by recording every Blender process
as a factory-startup shared PCG worker, with none owning a requested target.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

from pcg.core.io import file_record, write_json
from pcg.core.paths import project_root, resolve_project_path

ROOT = project_root()


def background_only(processes, targets):
    for process in processes:
        command = process.get('CommandLine') or ''
        lower = command.replace('\\', '/').casefold()
        if not re.search(r'(?:^|\s)(?:--background|-b)(?=\s|$)', lower) or not re.search(r'(?:^|\s)--factory-startup(?=\s|$)', lower):
            return False
        if not re.search(r'(?:^|[\s"/])\.agents/agents/blender-agent/scripts/pcg/', lower):
            return False
        if any(path.name.casefold() in lower for path in targets):
            return False
    return True


def preflight(targets, report):
    targets = [resolve_project_path(path, ROOT) for path in targets]
    allowed = ROOT / 'Data/261006-PCG/candidates'
    if not targets or len(targets) != len(set(targets)) or any(
            path.exists() or path.suffix.lower() != '.blend' or not path.is_relative_to(allowed) for path in targets):
        raise ValueError('Fresh, distinct PCG candidate targets are required')
    checker = ROOT / '.agents/agents/blender-agent/scripts/pre_op_save.py'
    checks = []
    for target in targets:
        result = subprocess.run([sys.executable, str(checker), str(target)], cwd=ROOT,
                                capture_output=True, text=True, encoding='utf-8', errors='replace')
        checks.append({'target': target.relative_to(ROOT).as_posix(), 'exit_code': result.returncode,
                       'stdout': result.stdout, 'stderr': result.stderr})
    process_result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
        "@(Get-CimInstance Win32_Process -Filter \"Name='blender.exe'\" | Select-Object ProcessId,Name,CommandLine) | ConvertTo-Json -Compress"],
        capture_output=True, text=True, encoding='utf-8', errors='replace')
    if process_result.returncode:
        raise RuntimeError('Cannot independently inspect Blender process ownership')
    processes = json.loads(process_result.stdout) if process_result.stdout.strip() else []
    if isinstance(processes, dict):
        processes = [processes]
    primary_ok = all(row['exit_code'] == 0 for row in checks)
    resolved_background_only = background_only(processes, targets)
    if not primary_ok and not resolved_background_only:
        raise RuntimeError('Pre-op check failed and an editor/unknown writer conflict remains')
    if any(path.exists() for path in targets):
        raise RuntimeError('A candidate appeared during save coordination')
    result = {'schema': 'pcg.fresh-write-preflight/v1', 'passed': True,
        'checked_utc': datetime.now(timezone.utc).isoformat(), 'checks': checks,
        'processes': processes, 'background_only_resolution': not primary_ok,
        'targets': [p.relative_to(ROOT).as_posix() for p in targets],
        'checker': file_record(checker), 'resolver': file_record(__file__)}
    write_json(report, result)
    return result
