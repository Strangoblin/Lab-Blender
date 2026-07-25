#!/usr/bin/env python3
"""Dump scene info via Blender background mode. Usage: python .claude/scripts/read_scene.py [--json]"""

import json
import subprocess
import sys
import os

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
LIBRARY = r"C:\Programs\BlenderProjects\Lab-B\Library.blend"

def read_scene(blend_path: str = LIBRARY) -> dict:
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
    result = subprocess.run(
        [BLENDER, "--background", blend_path, "--python-expr", code],
        capture_output=True, text=True, timeout=60
    )
    marker = "__RESULT__"
    for line in result.stdout.split("\n"):
        if line.startswith(marker):
            return json.loads(line[len(marker):])
    return {"error": "No result marker found", "stdout": result.stdout[:500]}

def main():
    output_json = "--json" in sys.argv
    data = read_scene()
    if output_json:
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

if __name__ == "__main__":
    main()
