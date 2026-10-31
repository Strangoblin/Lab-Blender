"""Inspect whole-building case candidates and their mesh semantics."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
BLEND = PROJECT / "Data" / "261006-PCG" / "261006-PCG.blend"
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library" / "reports" / "building-case-candidates.json"
TARGETS = [
    "PCG_Modular_release.06 British Courtyard Apartment",
    "PCG_Modular_release.07 Japanese L Gallery Apartment",
    "PCG_Modular_release.12 Georgian Raised-entry Terrace [Fixed size]",
    "PCG_Modular_release.15 Hong Kong Arcade Apartment [Fixed size]",
    "PCG_Modular_release.16 Classic British Stone Office [Fixed size]",
]

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
depsgraph = bpy.context.evaluated_depsgraph_get()
report = []
for name in TARGETS:
    obj = bpy.data.objects.get(name)
    if obj is None:
        report.append({"name": name, "error": "missing"})
        continue
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    attributes = []
    for attribute in mesh.attributes:
        values = []
        try:
            if attribute.domain == "POINT" and attribute.data_type in {"FLOAT", "INT", "BOOLEAN"}:
                values = [attribute.data[i].value for i in range(min(len(attribute.data), 64))]
            elif attribute.domain == "FACE" and attribute.data_type in {"FLOAT", "INT", "BOOLEAN"}:
                values = [attribute.data[i].value for i in range(min(len(attribute.data), 64))]
        except Exception:
            pass
        attributes.append(
            {
                "name": attribute.name,
                "domain": attribute.domain,
                "data_type": attribute.data_type,
                "sample": values,
            }
        )
    material_indices = Counter(poly.material_index for poly in mesh.polygons)
    item = {
        "name": name,
        "dimensions": [round(float(v), 4) for v in obj.dimensions],
        "location": [round(float(v), 4) for v in obj.location],
        "collection": obj.users_collection[0].name if obj.users_collection else None,
        "materials": [slot.material.name if slot.material else None for slot in obj.material_slots],
        "vertex_groups": [group.name for group in obj.vertex_groups],
        "custom_properties": {key: str(obj[key]) for key in obj.keys() if key != "_RNA_UI"},
        "modifiers": [
            {
                "name": modifier.name,
                "type": modifier.type,
                "node_group": modifier.node_group.name if getattr(modifier, "node_group", None) else None,
                "inputs": {
                    item.name: str(item.default_value)
                    for item in getattr(modifier, "inputs", [])
                    if hasattr(item, "default_value") and not item.is_linked
                },
            }
            for modifier in obj.modifiers
        ],
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "uv_layers": [layer.name for layer in mesh.uv_layers],
        "material_indices": {str(key): value for key, value in material_indices.items()},
        "attributes": attributes,
    }
    evaluated.to_mesh_clear()
    report.append(item)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"schema": "lab-b.pcg-texture-case.candidates.v1", "blend": str(BLEND), "objects": report}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__PCG_CASE_CANDIDATES__", OUT)
for item in report:
    print("OBJ", item.get("name"), "DIM", item.get("dimensions"), "VERTS", item.get("vertices"), "POLYS", item.get("polygons"), "UV", item.get("uv_layers"), "MATS", item.get("materials"), "MATIDX", item.get("material_indices"))
    print("ATTRS", [(a["name"], a["domain"], a["data_type"], a["sample"][:5]) for a in item.get("attributes", [])])