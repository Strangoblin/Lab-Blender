"""Inspect candidate buildings in 261006-PCG.blend without modifying it."""
from __future__ import annotations

import json
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
BLEND = PROJECT / "Data" / "261006-PCG" / "261006-PCG.blend"
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library" / "reports" / "building-source-audit.json"

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
depsgraph = bpy.context.evaluated_depsgraph_get()


def object_info(obj):
    item = {
        "name": obj.name,
        "type": obj.type,
        "collection": obj.users_collection[0].name if obj.users_collection else None,
        "location": [round(float(v), 4) for v in obj.location],
        "dimensions": [round(float(v), 4) for v in obj.dimensions],
        "materials": [slot.material.name if slot.material else None for slot in obj.material_slots],
        "modifiers": [modifier.name for modifier in obj.modifiers],
    }
    if obj.type != "MESH":
        return item
    try:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        item.update(
            {
                "vertices": len(mesh.vertices),
                "polygons": len(mesh.polygons),
                "uv_layers": [layer.name for layer in mesh.uv_layers],
                "material_indices": sorted({poly.material_index for poly in mesh.polygons}),
            }
        )
        evaluated.to_mesh_clear()
    except Exception as exc:
        item["mesh_error"] = str(exc)
    return item


scenes = []
for scene in bpy.data.scenes:
    candidates = []
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        if not any(token in obj.name for token in ("PCG", "B3_", "PCG_", "Sample", "Live")):
            continue
        info = object_info(obj)
        if info.get("polygons", 0) > 0:
            candidates.append(info)
    scenes.append(
        {
            "scene": scene.name,
            "objects": len(scene.objects),
            "candidate_meshes": len(candidates),
            "candidates": sorted(candidates, key=lambda item: item["name"]),
        }
    )

report = {
    "schema": "lab-b.pcg-texture-case.source-audit.v1",
    "blend": str(BLEND),
    "blender": bpy.app.version_string,
    "scenes": scenes,
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__PCG_BUILDING_AUDIT__", OUT)
for scene in scenes:
    print("SCENE", scene["scene"], "OBJECTS", scene["objects"], "CANDIDATES", scene["candidate_meshes"])
    for item in scene["candidates"][:20]:
        print("CAND", scene["scene"], item["name"], item.get("vertices"), item.get("polygons"), item.get("uv_layers"), item.get("materials"), item.get("dimensions"))