#!/usr/bin/env python3
"""Append a shader node group from a source .blend into the target.
Usage: python .agents/agents/blender-agent/scripts/append_node_group.py --source <path> --group <name> [--rename <new_name>] [--target <path>]
This starts a background Blender process and saves the target .blend on success.
"""

import argparse
import sys
import json

from blender_runtime import blend_file, run_background

DEFAULT_TARGET = str(blend_file())

def append_node_group(source_path: str, node_group_name: str, target_path: str = None, rename: str = None, *, blender=None):
    """Append a node group from source to target .blend file."""
    code = f"""
import bpy

source = {str(blend_file(source_path))!r}
group_name = {node_group_name!r}
new_name = {rename!r}

# Append
with bpy.data.libraries.load(source, link=False) as (data_from, data_to):
    available = list(data_from.node_groups)
    if group_name not in available:
        print(f'ERROR: "{{group_name}}" not found. Available: {{available}}')
        result = {{'status': 'error', 'message': f'Node group not found: {{group_name}}'}}
    else:
        data_to.node_groups = [group_name]
        print(f'Appended: {{group_name}}')

ng = data_to.node_groups[0] if group_name in available else None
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
    if group_name in available:
        result = {{'status': 'error', 'message': 'Append succeeded but group not found in target'}}

print('__RESULT__' + __import__('json').dumps(result, ensure_ascii=False))
"""
    try:
        return run_background(code, target=target_path, blender=blender)
    except (OSError, ValueError, RuntimeError) as error:
        return {"status": "error", "message": str(error)}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="Source .blend file path")
    parser.add_argument("--group", required=True, help="Node group name to append")
    parser.add_argument("--rename", default=None, help="Rename appended group")
    parser.add_argument("--target", help="Target .blend file (default: BLENDER_FILE or project Library.blend)")
    parser.add_argument("--blender", help="Blender executable (default: BLENDER_EXE, PATH, or Windows registry)")
    args = parser.parse_args(argv)

    result = append_node_group(args.source, args.group, args.target, args.rename, blender=args.blender)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("status") == "ok" else 1

if __name__ == "__main__":
    sys.exit(main())
