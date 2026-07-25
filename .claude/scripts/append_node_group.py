#!/usr/bin/env python3
"""Append a shader node group from a source .blend into the target.
Usage: python .claude/scripts/append_node_group.py --source <path> --group <name> [--rename <new_name>] [--target <path>]
"""

import argparse
import subprocess
import sys
import os

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
DEFAULT_TARGET = r"C:\Programs\BlenderProjects\Lab-B\Library.blend"

def append_node_group(source_path: str, node_group_name: str, target_path: str = DEFAULT_TARGET, rename: str = None):
    """Append a node group from source to target .blend file."""
    code = f"""
import bpy

source = r'{source_path}'
group_name = '{node_group_name}'
new_name = '{rename}' if '{rename}' != 'None' else None

# Append
with bpy.data.libraries.load(source, link=False) as (data_from, data_to):
    available = list(data_from.node_groups)
    if group_name not in available:
        print(f'ERROR: "{group_name}" not found. Available: {{available}}')
        result = {{'status': 'error', 'message': f'Node group not found: {{group_name}}'}}
    else:
        data_to.node_groups = [group_name]
        print(f'Appended: {{group_name}}')

ng = bpy.data.node_groups.get(group_name)
if ng:
    if new_name:
        ng.name = new_name
        print(f'Renamed: {{new_name}}')

    bpy.ops.wm.save_mainfile()
    result = {{
        'status': 'ok',
        'name': ng.name,
        'nodes': len(ng.nodes),
        'type': ng.type,
        'inputs': [(i.name, str(i.bl_socket_idname)) for i in ng.interface.items_tree if hasattr(i, 'in_out') and i.in_out == 'INPUT'] if hasattr(ng, 'interface') else [],
        'outputs': [(i.name, str(i.bl_socket_idname)) for i in ng.interface.items_tree if hasattr(i, 'in_out') and i.in_out == 'OUTPUT'] if hasattr(ng, 'interface') else [],
    }}
else:
    result = {{'status': 'error', 'message': 'Append succeeded but group not found in target'}}

print('__RESULT__' + __import__('json').dumps(result, ensure_ascii=False))
"""
    result = subprocess.run(
        [BLENDER, "--background", target_path, "--python-expr", code],
        capture_output=True, text=True, timeout=60
    )
    marker = "__RESULT__"
    for line in result.stdout.split("\n"):
        if line.startswith(marker):
            import json
            return json.loads(line[len(marker):])
    return {"status": "error", "message": "No result marker", "stdout": result.stdout}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="Source .blend file path")
    parser.add_argument("--group", required=True, help="Node group name to append")
    parser.add_argument("--rename", default=None, help="Rename appended group")
    parser.add_argument("--target", default=DEFAULT_TARGET, help="Target .blend file")
    args = parser.parse_args()

    result = append_node_group(args.source, args.group, args.target, args.rename)
    import json
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result.get("status") == "ok" else 1)

if __name__ == "__main__":
    main()
