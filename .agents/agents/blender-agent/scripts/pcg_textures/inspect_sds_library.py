"""Inspect the v2 SDS library structure and material parameters."""
import json
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
BLEND = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library-v2" / "SDS-Texture-Library-v2.blend"
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library" / "reports" / "library-structure-audit.json"

bpy.ops.wm.open_mainfile(filepath=str(BLEND))


def scalar(value):
    if hasattr(value, "name"):
        return value.name
    if hasattr(value, "__len__") and not isinstance(value, str):
        return [round(float(v), 6) for v in value]
    if isinstance(value, (bool, int, str)) or value is None:
        return value
    return round(float(value), 6)


def material_record(material):
    if not material or not material.use_nodes:
        return None
    nodes = []
    for node in material.node_tree.nodes:
        item = {
            "name": node.name,
            "type": node.bl_idname,
            "label": node.label,
            "inputs": {},
        }
        for socket in node.inputs:
            if hasattr(socket, "default_value"):
                item["inputs"][socket.name] = scalar(socket.default_value)
        if node.bl_idname == "ShaderNodeGroup" and node.node_tree:
            item["node_tree"] = node.node_tree.name
        nodes.append(item)
    return {
        "name": material.name,
        "diffuse_color": scalar(material.diffuse_color),
        "nodes": nodes,
        "links": [
            {
                "from": link.from_node.name,
                "from_socket": link.from_socket.name,
                "to": link.to_node.name,
                "to_socket": link.to_socket.name,
            }
            for link in material.node_tree.links
        ],
    }


report = {
    "blend": str(BLEND),
    "scenes": [
        {
            "name": scene.name,
            "camera": scene.camera.name if scene.camera else None,
            "engine": scene.render.engine,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
            "objects": [
                {
                    "name": obj.name,
                    "type": obj.type,
                    "location": scalar(obj.location),
                    "rotation": scalar(obj.rotation_euler),
                    "scale": scalar(obj.scale),
                    "materials": [slot.material.name if slot.material else None for slot in obj.material_slots],
                }
                for obj in scene.objects
            ],
        }
        for scene in bpy.data.scenes
    ],
    "groups": [
        {
            "name": group.name,
            "nodes": len(group.nodes),
            "links": len(group.links),
            "interface": [
                {
                    "name": item.name,
                    "in_out": item.in_out,
                    "socket_type": item.socket_type,
                    "default": scalar(item.default_value) if hasattr(item, "default_value") else None,
                }
                for item in group.interface.items_tree
                if item.item_type == "SOCKET"
            ],
        }
        for group in bpy.data.node_groups
        if group.name.startswith("SDS_")
    ],
    "materials": [
        material_record(material)
        for material in bpy.data.materials
        if material.name.startswith("SDS_")
    ],
    "images": [image.name for image in bpy.data.images],
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__LIBRARY_STRUCTURE_AUDIT__", OUT)
print("SCENES", [(scene["name"], scene["camera"], [obj["name"] for obj in scene["objects"]]) for scene in report["scenes"]])
print("MATERIALS", [material["name"] for material in report["materials"]])
print("GROUPS", [(group["name"], group["nodes"], group["links"]) for group in report["groups"]])
