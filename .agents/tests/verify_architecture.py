#!/usr/bin/env python3
"""Validate local agent entries, references, formats and Python syntax offline.

Usage: python .agents/tests/verify_architecture.py
No bpy imports, sockets, subprocesses, asset writes or third-party dependencies.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from urllib.parse import unquote

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BLENDER_ROOT = PROJECT_ROOT / '.agents/agents/blender-agent'
ROLES = ('blender-agent', 'maintainer-agent')
SKILLS = (
    'blender-material-apply', 'blender-mcp-connect', 'blender-node-reference',
    'blender-node-group-ops', 'blender-shader-io', 'memory-maintenance',
)
SCRIPTS = (
    'add_subsurf_apply', 'append_node_group', 'bind_surface_deform',
    'build_voronoi_fill', 'clear_armature_binding', 'connect_blender',
    'dry_run_voronoi_fill', 'layout_node_tree', 'mcp_send', 'pre_op_save', 'read_scene',
)


def check() -> tuple[dict, list[str]]:
    errors: list[str] = []
    required = [
        'AGENTS.md', 'CLAUDE.md', '.agents/README.md', '.claude/CLAUDE.md',
        '.codex/AGENTS.md', '.agents/agents/README.md', '.agents/skills/README.md',
        '.agents/rules/README.md', '.agents/knowledge/README.md',
        '.agents/interfaces/agent-adapters.md', '.agents/interfaces/project-structure.md',
        '.agents/agents/blender-agent/memory/MEMORY.md',
        '.agents/agents/maintainer-agent/memory/MEMORY.md',
        '.agents/agents/blender-agent/scripts/README.md',
        '.agents/agents/blender-agent/workflows/README.md',
    ]
    required += [f'.agents/agents/{role}/AGENT.md' for role in ROLES]
    required += [f'.agents/skills/{name}/SKILL.md' for name in SKILLS]
    required += [f'.claude/skills/{name}/SKILL.md' for name in SKILLS]
    required += [f'.agents/agents/blender-agent/scripts/{name}.py' for name in SCRIPTS]
    required += [f'.claude/scripts/{name}.py' for name in SCRIPTS]
    for relative in required:
        if not (PROJECT_ROOT / relative).is_file():
            errors.append(f'Missing required entry: {relative}')

    def relative(path: Path) -> str:
        return path.relative_to(PROJECT_ROOT).as_posix()

    markdown = [PROJECT_ROOT / 'AGENTS.md', PROJECT_ROOT / 'CLAUDE.md']
    for directory in ('.agents', '.claude', '.codex'):
        markdown.extend((PROJECT_ROOT / directory).rglob('*.md'))
    links = 0
    for path in markdown:
        if not path.is_file():
            continue
        content = path.read_text(encoding='utf-8')
        if '\ufffd' in content or re.search(r'\?{3,}', content):
            errors.append(f'{relative(path)}: possible text encoding loss')
        # Code examples can contain placeholder links; validate rendered prose.
        prose = re.sub(r'(?ms)^\s*```[^\n]*\n.*?^\s*```\s*$', '', content)
        for match in re.finditer(r'\[[^\]\n]+\]\(([^)\n]+)\)', prose):
            target = match.group(1).strip().split(' "', 1)[0].strip('<>')
            target = unquote(target.split('#', 1)[0])
            if not target or re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target):
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.is_relative_to(PROJECT_ROOT):
                errors.append(f'{relative(path)}: link leaves repository: {target}')
            elif not resolved.exists():
                errors.append(f'{relative(path)}: broken link: {target}')
            links += 1

    for name in SKILLS:
        path = PROJECT_ROOT / f'.agents/skills/{name}/SKILL.md'
        if not path.is_file():
            continue
        content = path.read_text(encoding='utf-8')
        header = re.match(r'\A---\n(.*?)\n---(?:\n|$)', content, re.S)
        if not header:
            errors.append(f'{relative(path)}: missing frontmatter')
            continue
        fields = dict(re.findall(r'^([a-z][a-z_-]*):\s*(.*)$', header.group(1), re.M))
        if fields.get('name') != name or not fields.get('description', '').strip():
            errors.append(f'{relative(path)}: invalid name or description')
        if set(fields) - {'name', 'description', 'license', 'allowed-tools', 'metadata'}:
            errors.append(f'{relative(path)}: unsupported skill frontmatter')
        if 'Skill(' in content or 'SendMessage(' in content:
            errors.append(f'{relative(path)}: client-specific invocation in shared skill')

    for role in ROLES:
        path = PROJECT_ROOT / f'.agents/agents/{role}/AGENT.md'
        if path.is_file():
            content = path.read_text(encoding='utf-8')
            if re.search(r'^(model|tools|system_prompt_ref):', content, re.M):
                errors.append(f'{relative(path)}: client-specific role metadata')

    python = []
    for directory in ('.agents', '.claude'):
        python.extend((PROJECT_ROOT / directory).rglob('*.py'))
    for path in python:
        try:
            ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
        except (SyntaxError, UnicodeError) as exc:
            errors.append(f'{relative(path)}: {exc}')

    for filename in ('.claude/settings.json', '.mcp.json'):
        try:
            json.loads((PROJECT_ROOT / filename).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            errors.append(f'{filename}: {exc}')

    # Each legacy memory entry must resolve to the only editable memory file.
    for legacy in (PROJECT_ROOT / '.claude/memory').glob('*.md'):
        canonical = BLENDER_ROOT / 'memory' / legacy.name
        if not canonical.is_file():
            errors.append(f'Unmigrated memory: {relative(legacy)}')
        else:
            target = f'.agents/agents/blender-agent/memory/{legacy.name}'
            if target not in legacy.read_text(encoding='utf-8'):
                errors.append(f'Legacy memory does not route to canonical file: {relative(legacy)}')

    return {
        'status': 'error' if errors else 'ok',
        'required_entries': len(required), 'markdown_files': len(markdown),
        'local_links': links, 'skills': len(SKILLS), 'python_files': len(python),
        'scope': 'offline files only',
    }, errors


if __name__ == '__main__':
    result, failures = check()
    result['errors'] = failures
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(bool(failures))
