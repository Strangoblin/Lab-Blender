#!/usr/bin/env python3
"""Read a .blend scene in a separate background process without saving it."""

import argparse
import json
import sys

from blender_runtime import blend_file, run_background

LIBRARY = str(blend_file())

def read_scene(blend_path: str = None, *, blender=None) -> dict:
    """Read scene structure from a .blend file via background mode."""
    code = """
import bpy, json

def get_mat_info(mat):
    info = {'name': mat.name}
    if mat.node_tree:
        nodes = []
        for n in mat.node_tree.nodes:
            nd = {'name': n.name, 'type': n.bl_idname}
            if hasattr(n, 'node_tree') and n.node_tree:
                nd['node_group'] = n.node_tree.name
            nodes.append(nd)
        info['nodes'] = nodes
    return info

data = {
    'file': bpy.data.filepath,
    'scene': bpy.context.scene.name,
    'objects': [
        {
            'name': o.name, 'type': o.type,
            'materials': [get_mat_info(m) for m in (o.data.materials if hasattr(o.data, 'materials') else [])]
        }
        for o in bpy.data.objects
    ],
    'node_groups': [
        {'name': ng.name, 'type': ng.type, 'nodes': len(ng.nodes)}
        for ng in bpy.data.node_groups
    ],
    'materials': [
        get_mat_info(m) for m in bpy.data.materials
    ]
}
print('__RESULT__' + json.dumps(data, indent=2, ensure_ascii=False))
"""
    try:
        return run_background(code, target=blend_path, blender=blender)
    except (OSError, ValueError, RuntimeError) as error:
        return {"error": str(error)}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blend_path", nargs="?", help="Scene to inspect (default: BLENDER_FILE or project Library.blend)")
    parser.add_argument("--target", help="Scene path; takes precedence over the positional path")
    parser.add_argument("--blender", help="Blender executable (default: BLENDER_EXE, PATH, or Windows registry)")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a summary")
    args = parser.parse_args(argv)
    data = read_scene(args.target or args.blend_path, blender=args.blender)
    if args.json or "error" in data:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        # Human-readable summary
        print(f"Scene: {data.get('scene', '?')}")
        print(f"Objects ({len(data.get('objects', []))}):")
        for o in data.get('objects', []):
            mats = [m['name'] for m in o.get('materials', [])]
            print(f"  [{o['type']}] {o['name']} — {', '.join(mats) if mats else 'no material'}")
        print(f"\nNode Groups ({len(data.get('node_groups', []))}):")
        for ng in data.get('node_groups', []):
            print(f"  [{ng['type']}] {ng['name']} ({ng['nodes']} nodes)")
        print(f"\nMaterials ({len(data.get('materials', []))}):")
        for m in data.get('materials', []):
            nodes = [n['name'] for n in m.get('nodes', [])]
            print(f"  {m['name']}: {', '.join(nodes[:5])}{'...' if len(nodes) > 5 else ''}")
    return 1 if "error" in data else 0

if __name__ == "__main__":
    sys.exit(main())
