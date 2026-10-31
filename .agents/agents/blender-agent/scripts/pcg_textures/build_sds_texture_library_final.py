"""Build the single formal SDS texture library and its Georgian terrace case."""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import shutil
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
ROOT = PROJECT / "Data" / "261018-PCG-Textures"
SOURCE_LIBRARY = ROOT / "archives" / "SDS-Texture-Library-v2" / "SDS-Texture-Library-v2.blend"
BUILDING_SOURCE = PROJECT / "Data" / "261006-PCG" / "261006-PCG.blend"
OUT = ROOT / "SDS-Texture-Library"
BLEND_PATH = OUT / "SDS-Texture-Library.blend"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"
TEMP_CASE = REPORTS / "building-case-source.tmp.blend"
TARGET = "PCG_Modular_release.12 Georgian Raised-entry Terrace [Fixed size]"
CASE_OBJECT = "SDS_Case_Georgian_Terrace"
UV_TILE_M = 1.8


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def set_group_input(material, name, value):
    for node in material.node_tree.nodes:
        if node.type == "GROUP" and node.node_tree and node.node_tree.name.startswith("SDS_Gen_"):
            socket = node.inputs.get(name)
            if socket is None:
                raise KeyError(f"Missing {name} on {material.name}")
            socket.default_value = value
            return
    raise RuntimeError(f"No SDS generator group in {material.name}")


def clone_material(name, source_name, parameters, role):
    material = bpy.data.materials[source_name].copy()
    material.name = name
    for key, value in parameters.items():
        set_group_input(material, key, value)
    material.diffuse_color = parameters.get("Color A", (0.5, 0.5, 0.5, 1.0))
    material["sds_case_role"] = role
    material["sds_case_source"] = source_name
    return material


def get_principled_nodes(material):
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
    if shader is None:
        shader = nodes.new("ShaderNodeBsdfPrincipled")
    output = next((node for node in nodes if node.type == "OUTPUT_MATERIAL"), None)
    if output is None:
        output = nodes.new("ShaderNodeOutputMaterial")
    if not shader.outputs["BSDF"].is_linked:
        links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    return shader


def make_principled(name, color, roughness, metallic, **extra):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    shader = get_principled_nodes(material)
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    for socket, value in extra.items():
        target = shader.inputs.get(socket)
        if target is not None:
            target.default_value = value
    material["sds_case_role"] = "simple-principled"
    return material


def make_glass():
    return make_principled(
        "SDS_Case_Glass",
        (0.028, 0.075, 0.082),
        0.075,
        0.08,
        **{
            "IOR": 1.46,
            "Transmission Weight": 0.32,
            "Coat Weight": 0.22,
            "Coat Roughness": 0.035,
            "Specular IOR Level": 0.58,
        },
    )


def make_terracotta():
    material = bpy.data.materials.new("SDS_Case_Terracotta")
    material.diffuse_color = (0.23, 0.075, 0.035, 1.0)
    shader = get_principled_nodes(material)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader.inputs["Roughness"].default_value = 0.74
    coords = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 7.0
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.62
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.24
    ramp.color_ramp.elements[0].color = (0.18, 0.045, 0.018, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.46, 0.145, 0.06, 1.0)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 0.008
    links.new(coords.outputs["UV"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    material["sds_case_role"] = "procedural-clay"
    return material


def make_slate_roof():
    material = bpy.data.materials.new("SDS_Case_Roof_Slate")
    material.diffuse_color = (0.078, 0.092, 0.105, 1.0)
    shader = get_principled_nodes(material)
    nodes = material.node_tree.nodes
    links = material.node_tree.links

    coords = nodes.new("ShaderNodeTexCoord")
    tiles = nodes.new("ShaderNodeTexBrick")
    tiles.offset = 0.5
    tiles.offset_frequency = 2
    tiles.squash = 1.0
    tiles.squash_frequency = 2
    tiles.inputs["Scale"].default_value = 1.0
    tiles.inputs["Brick Width"].default_value = 0.24
    tiles.inputs["Row Height"].default_value = 0.11
    tiles.inputs["Mortar Size"].default_value = 0.0045
    tiles.inputs["Mortar Smooth"].default_value = 0.22
    tiles.inputs["Color1"].default_value = (0.050, 0.063, 0.075, 1.0)
    tiles.inputs["Color2"].default_value = (0.115, 0.132, 0.146, 1.0)
    tiles.inputs["Mortar"].default_value = (0.012, 0.017, 0.022, 1.0)

    broad_noise = nodes.new("ShaderNodeTexNoise")
    broad_noise.inputs["Scale"].default_value = 5.0
    broad_noise.inputs["Detail"].default_value = 4.0
    broad_noise.inputs["Roughness"].default_value = 0.58
    broad_ramp = nodes.new("ShaderNodeValToRGB")
    broad_ramp.color_ramp.elements[0].position = 0.20
    broad_ramp.color_ramp.elements[0].color = (0.58, 0.63, 0.69, 1.0)
    broad_ramp.color_ramp.elements[1].position = 0.80
    broad_ramp.color_ramp.elements[1].color = (1.04, 1.03, 1.01, 1.0)
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs["Fac"].default_value = 0.34

    micro_noise = nodes.new("ShaderNodeTexNoise")
    micro_noise.inputs["Scale"].default_value = 52.0
    micro_noise.inputs["Detail"].default_value = 2.4
    micro_noise.inputs["Roughness"].default_value = 0.72

    tile_height = nodes.new("ShaderNodeMath")
    tile_height.operation = "SUBTRACT"
    tile_height.inputs[0].default_value = 1.0
    micro_height = nodes.new("ShaderNodeMath")
    micro_height.operation = "MULTIPLY"
    micro_height.inputs[1].default_value = 0.16
    height_sum = nodes.new("ShaderNodeMath")
    height_sum.operation = "ADD"
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.58
    bump.inputs["Distance"].default_value = 0.012

    roughness = nodes.new("ShaderNodeMath")
    roughness.operation = "MULTIPLY_ADD"
    roughness.inputs[1].default_value = 0.10
    roughness.inputs[2].default_value = 0.74

    links.new(coords.outputs["UV"], tiles.inputs["Vector"])
    links.new(coords.outputs["UV"], broad_noise.inputs["Vector"])
    links.new(coords.outputs["UV"], micro_noise.inputs["Vector"])
    links.new(broad_noise.outputs["Fac"], broad_ramp.inputs["Fac"])
    links.new(tiles.outputs["Color"], tint.inputs["Color1"])
    links.new(broad_ramp.outputs["Color"], tint.inputs["Color2"])
    links.new(tint.outputs["Color"], shader.inputs["Base Color"])
    links.new(tiles.outputs["Fac"], tile_height.inputs[1])
    links.new(micro_noise.outputs["Fac"], micro_height.inputs[0])
    links.new(tile_height.outputs["Value"], height_sum.inputs[0])
    links.new(micro_height.outputs["Value"], height_sum.inputs[1])
    links.new(height_sum.outputs["Value"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    links.new(micro_noise.outputs["Fac"], roughness.inputs[0])
    links.new(roughness.outputs["Value"], shader.inputs["Roughness"])

    shader.inputs["Metallic"].default_value = 0.0
    shader.inputs["Specular IOR Level"].default_value = 0.38
    shader.inputs["Coat Weight"].default_value = 0.05
    shader.inputs["Coat Roughness"].default_value = 0.24
    material["sds_case_role"] = "slate-tile-roof"
    material["sds_case_source"] = "procedural staggered slate tiles"
    return material


def make_clean_metal(name, color, roughness, metallic, noise_scale, bump_strength):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    shader = get_principled_nodes(material)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Specular IOR Level"].default_value = 0.55
    shader.inputs["Coat Weight"].default_value = 0.10
    shader.inputs["Coat Roughness"].default_value = 0.18

    coords = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 2.8
    noise.inputs["Roughness"].default_value = 0.62
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.0035
    links.new(coords.outputs["UV"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    material["sds_case_role"] = "clean-metal"
    material["sds_case_source"] = "procedural clean dark metal"
    return material


def create_case_materials():
    materials = {}
    materials["Brick_Main"] = clone_material(
        "SDS_Case_Brick_Main", "SDS_T3_GrayBrickWall", {
            "Scale": 1.0, "Variation": 0.58, "Seed": 12.0,
            "Roughness": 0.78, "Metallic": 0.0, "Normal Strength": 0.95,
            "AO Strength": 0.90, "Brick Columns": 8.0, "Brick Rows": 20.0,
            "Gap Width": 0.0012, "Bevel Width": 0.0030, "Cloud Scale": 2.6,
            "Detail Weight": 0.12, "Tone Weight": 0.05,
            "Color A": (0.220, 0.225, 0.238, 1.0),
            "Color B": (0.390, 0.395, 0.405, 1.0),
            "Color C": (0.135, 0.140, 0.150, 1.0),
            "Highlight Color": (0.560, 0.570, 0.580, 1.0),
            "Stain Color": (0.075, 0.078, 0.082, 1.0),
            "Seam Color": (0.360, 0.365, 0.370, 1.0),
        }, "gray brick facade")
    materials["Brick_Dark"] = clone_material(
        "SDS_Case_Brick_Dark", "SDS_T3_GrayBrickWall", {
            "Scale": 1.05, "Variation": 0.50, "Seed": 19.0,
            "Roughness": 0.84, "Metallic": 0.0, "Normal Strength": 0.90,
            "AO Strength": 0.92, "Brick Columns": 8.0, "Brick Rows": 20.0,
            "Gap Width": 0.0014, "Bevel Width": 0.0030, "Cloud Scale": 2.2,
            "Detail Weight": 0.10, "Tone Weight": 0.04,
            "Color A": (0.085, 0.088, 0.094, 1.0),
            "Color B": (0.185, 0.185, 0.188, 1.0),
            "Color C": (0.045, 0.047, 0.052, 1.0),
            "Highlight Color": (0.310, 0.310, 0.315, 1.0),
            "Stain Color": (0.024, 0.025, 0.027, 1.0),
            "Seam Color": (0.205, 0.205, 0.208, 1.0),
        }, "dark brick plinth and chimneys")
    materials["Painted_Render"] = clone_material(
        "SDS_Case_Painted_Render", "SDS_T3_BlanksInRow", {
            "Scale": 1.0, "Variation": 0.18, "Seed": 17.0,
            "Roughness": 0.68, "Metallic": 0.0, "Normal Strength": 0.36,
            "AO Strength": 0.84, "Panel Rows": 36.0,
            "Gap Width": 0.0005, "Bevel Width": 0.0012, "Cloud Scale": 2.0,
            "Detail Weight": 0.08, "Tone Weight": 0.03,
            "Color A": (0.620, 0.600, 0.530, 1.0),
            "Color B": (0.730, 0.700, 0.620, 1.0),
            "Color C": (0.830, 0.790, 0.700, 1.0),
            "Highlight Color": (0.900, 0.840, 0.720, 1.0),
            "Stain Color": (0.380, 0.350, 0.290, 1.0),
            "Seam Color": (0.450, 0.420, 0.360, 1.0),
        }, "painted stucco and fine joinery")
    materials["Stone_Trim"] = clone_material(
        "SDS_Case_Stone_Trim", "SDS_T3_GrayBrickWall", {
            "Scale": 1.0, "Variation": 0.36, "Seed": 29.0,
            "Roughness": 0.72, "Metallic": 0.0, "Normal Strength": 0.80,
            "AO Strength": 0.86, "Brick Columns": 4.0, "Brick Rows": 9.0,
            "Gap Width": 0.0015, "Bevel Width": 0.0050, "Cloud Scale": 2.8,
            "Detail Weight": 0.12, "Tone Weight": 0.05,
            "Color A": (0.330, 0.310, 0.270, 1.0),
            "Color B": (0.450, 0.420, 0.370, 1.0),
            "Color C": (0.240, 0.220, 0.190, 1.0),
            "Highlight Color": (0.580, 0.530, 0.450, 1.0),
            "Stain Color": (0.120, 0.108, 0.090, 1.0),
            "Seam Color": (0.220, 0.200, 0.170, 1.0),
        }, "warm ashlar trim")
    materials["Stone_Dark"] = clone_material(
        "SDS_Case_Stone_Dark", "SDS_T3_GrayBrickWall", {
            "Scale": 1.15, "Variation": 0.32, "Seed": 37.0,
            "Roughness": 0.82, "Metallic": 0.0, "Normal Strength": 0.82,
            "AO Strength": 0.90, "Brick Columns": 4.0, "Brick Rows": 9.0,
            "Gap Width": 0.0018, "Bevel Width": 0.0045, "Cloud Scale": 2.4,
            "Detail Weight": 0.10, "Tone Weight": 0.04,
            "Color A": (0.070, 0.073, 0.078, 1.0),
            "Color B": (0.155, 0.158, 0.162, 1.0),
            "Color C": (0.040, 0.043, 0.048, 1.0),
            "Highlight Color": (0.270, 0.270, 0.268, 1.0),
            "Stain Color": (0.022, 0.023, 0.025, 1.0),
            "Seam Color": (0.105, 0.105, 0.108, 1.0),
        }, "dark stone base")
    materials["Joinery"] = clone_material(
        "SDS_Case_Joinery", "SDS_T3_BlanksInRow", {
            "Scale": 1.8, "Variation": 0.42, "Seed": 43.0,
            "Roughness": 0.46, "Metallic": 0.0, "Normal Strength": 0.62,
            "AO Strength": 0.90, "Panel Rows": 16.0,
            "Gap Width": 0.0008, "Bevel Width": 0.0025, "Cloud Scale": 2.0,
            "Detail Weight": 0.12, "Tone Weight": 0.04,
            "Color A": (0.035, 0.060, 0.055, 1.0),
            "Color B": (0.070, 0.110, 0.100, 1.0),
            "Color C": (0.120, 0.170, 0.150, 1.0),
            "Highlight Color": (0.220, 0.280, 0.240, 1.0),
            "Stain Color": (0.015, 0.025, 0.022, 1.0),
            "Seam Color": (0.010, 0.018, 0.016, 1.0),
        }, "painted window and door joinery")
    materials["Door_Wood"] = clone_material(
        "SDS_Case_Door_Wood", "SDS_T3_BlanksInRow", {
            "Scale": 1.1, "Variation": 0.55, "Seed": 53.0,
            "Roughness": 0.38, "Metallic": 0.0, "Normal Strength": 0.66,
            "AO Strength": 0.92, "Panel Rows": 10.0,
            "Gap Width": 0.0012, "Bevel Width": 0.0040, "Cloud Scale": 2.2,
            "Detail Weight": 0.14, "Tone Weight": 0.06,
            "Color A": (0.075, 0.028, 0.012, 1.0),
            "Color B": (0.180, 0.070, 0.025, 1.0),
            "Color C": (0.300, 0.130, 0.050, 1.0),
            "Highlight Color": (0.420, 0.200, 0.080, 1.0),
            "Stain Color": (0.030, 0.012, 0.005, 1.0),
            "Seam Color": (0.020, 0.008, 0.003, 1.0),
        }, "oak entrance door")
    materials["Roof_Slate"] = make_slate_roof()
    materials["Metal"] = make_clean_metal(
        "SDS_Case_Metal", (0.060, 0.072, 0.086), 0.50, 0.58, 34.0, 0.18
    )
    materials["Metal_Light"] = make_clean_metal(
        "SDS_Case_Metal_Light", (0.255, 0.285, 0.315), 0.42, 0.62, 42.0, 0.12
    )
    materials["Glass"] = make_glass()
    materials["Terracotta"] = make_terracotta()
    materials["Paving"] = clone_material(
        "SDS_Case_Paving", "SDS_T3_GrayBrickWall", {
            "Scale": 1.0, "Variation": 0.30, "Seed": 79.0,
            "Roughness": 0.90, "Metallic": 0.0, "Normal Strength": 0.65,
            "AO Strength": 0.82, "Brick Columns": 6.0, "Brick Rows": 6.0,
            "Gap Width": 0.0025, "Bevel Width": 0.006, "Cloud Scale": 2.6,
            "Detail Weight": 0.12, "Tone Weight": 0.04,
            "Color A": (0.105, 0.110, 0.115, 1.0),
            "Color B": (0.180, 0.185, 0.190, 1.0),
            "Color C": (0.060, 0.064, 0.068, 1.0),
            "Highlight Color": (0.280, 0.285, 0.285, 1.0),
            "Stain Color": (0.035, 0.038, 0.040, 1.0),
            "Seam Color": (0.045, 0.048, 0.050, 1.0),
        }, "stone paving")
    return materials


CASE_MAP = {
    "B3.brick": "Brick_Main",
    "B3.brick_dark": "Brick_Dark",
    "B3.ivory": "Painted_Render",
    "B3.stone": "Stone_Trim",
    "B3.stone_dark": "Stone_Dark",
    "B3.wood": "Joinery",
    "B3.wood_light": "Door_Wood",
    "B3.plaster": "Painted_Render",
    "B3.roof": "Roof_Slate",
    "B3.glass": "Glass",
    "B3.metal": "Metal",
    "B3.metal_light": "Metal_Light",
    "B3.terracotta": "Terracotta",
    "B3.concrete": "Stone_Trim",
    "B3.sign": "Metal",
}


def box_uv(mesh, tile=UV_TILE_M):
    layer = mesh.uv_layers.get("SDS_BoxProjection")
    if layer is None:
        layer = mesh.uv_layers.new(name="SDS_BoxProjection")
    for polygon in mesh.polygons:
        normal = polygon.normal
        ax, ay, az = abs(normal.x), abs(normal.y), abs(normal.z)
        for loop_index in polygon.loop_indices:
            vertex = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            if az >= ax and az >= ay:
                u = vertex.x
                v = vertex.y * (1.0 if normal.z >= 0.0 else -1.0)
            elif ax >= ay:
                u = vertex.y * (1.0 if normal.x >= 0.0 else -1.0)
                v = vertex.z
            else:
                u = vertex.x * (-1.0 if normal.y >= 0.0 else 1.0)
                v = vertex.z
            layer.data[loop_index].uv = (u / tile, v / tile)
    layer.active = True
    layer.active_render = True
    mesh.update()


def extract_case():
    bpy.ops.wm.open_mainfile(filepath=str(BUILDING_SOURCE))
    obj = bpy.data.objects.get(TARGET)
    if obj is None:
        raise RuntimeError(TARGET)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
    mesh.name = CASE_OBJECT + "_Mesh"
    mesh.transform(obj.matrix_world)
    coords = [vertex.co for vertex in mesh.vertices]
    minimum = Vector((min(v.x for v in coords), min(v.y for v in coords), min(v.z for v in coords)))
    maximum = Vector((max(v.x for v in coords), max(v.y for v in coords), max(v.z for v in coords)))
    center = (minimum + maximum) * 0.5
    mesh.transform(Matrix.Translation((-center.x, -center.y, -minimum.z)))
    source_materials = [material.name if material else None for material in mesh.materials]
    source_indices = [polygon.material_index for polygon in mesh.polygons]
    bbox = [[round(min(v[i] for v in coords), 5) for i in range(3)], [round(max(v[i] for v in coords), 5) for i in range(3)]]
    box_uv(mesh)
    mesh.materials.clear()
    case = bpy.data.objects.new(CASE_OBJECT, mesh)
    temp_collection = bpy.data.collections.new("SDS_Case_Source_Temp")
    bpy.context.scene.collection.children.link(temp_collection)
    temp_collection.objects.link(case)
    case["sds_source_material_slots"] = json.dumps(source_materials)
    case["sds_polygon_material_indices"] = json.dumps(source_indices)
    case["sds_source_object"] = TARGET
    case["sds_source_blend"] = str(BUILDING_SOURCE)
    case["sds_static_mesh"] = True
    case["sds_uv_strategy"] = f"world-space box projection; {UV_TILE_M:.2f} m tile; outward-facing U orientation"
    TEMP_CASE.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(TEMP_CASE), {case}, fake_user=True)
    result = {
        "object": CASE_OBJECT,
        "source_object": TARGET,
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "source_materials": source_materials,
        "material_index_distribution": {str(index): source_indices.count(index) for index in sorted(set(source_indices))},
        "source_bbox_m": bbox,
        "normalized_bbox_m": [[-round((maximum.x-minimum.x)/2, 5), -round((maximum.y-minimum.y)/2, 5), 0.0], [round((maximum.x-minimum.x)/2, 5), round((maximum.y-minimum.y)/2, 5), round(maximum.z-minimum.z, 5)]],
        "dimensions_m": [round(maximum.x-minimum.x, 5), round(maximum.y-minimum.y, 5), round(maximum.z-minimum.z, 5)],
        "uv_layers": [layer.name for layer in mesh.uv_layers],
    }
    return result


def append_case():
    with bpy.data.libraries.load(str(TEMP_CASE), link=False) as (data_from, data_to):
        data_to.objects = data_from.objects
    objects = [obj for obj in data_to.objects if obj is not None]
    if len(objects) != 1:
        raise RuntimeError(f"Expected one case object, got {len(objects)}")
    return objects[0]


def add_ground(scene, collection, material):
    mesh = bpy.data.meshes.new("SDS_Case_Ground_Mesh")
    size = 42.0
    mesh.from_pydata([(-size, -size, -0.02), (size, -size, -0.02), (size, size, -0.02), (-size, size, -0.02)], [], [(0, 1, 2, 3)])
    box_uv(mesh)
    mesh.materials.append(material)
    obj = bpy.data.objects.new("SDS_Case_Ground", mesh)
    collection.objects.link(obj)
    return obj


def add_area(collection, name, location, target, energy, size, color):
    data = bpy.data.lights.new(name, type="AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    collection.objects.link(obj)
    look_at(obj, target)
    return obj


def add_camera(collection, name, location, target, lens):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.sensor_width = 36.0
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    collection.objects.link(obj)
    look_at(obj, target)
    return obj


def build_scene(case_obj, materials):
    scene = bpy.data.scenes.new("SDS_Building_Case")
    collection = bpy.data.collections.new("SDS_Building_Case")
    scene.collection.children.link(collection)
    collection.objects.link(case_obj)
    ground = add_ground(scene, collection, materials["Paving"])
    main = add_camera(collection, "SDS_Case_Camera", (19.5, -31.0, 9.7), (0.0, 0.0, 7.3), 48.0)
    detail = add_camera(collection, "SDS_Case_Detail_Camera", (7.2, -14.0, 4.6), (1.0, -4.6, 2.3), 55.0)
    scene.camera = main
    add_area(collection, "SDS_Case_Key", (10.0, -15.0, 17.0), (0.0, 0.0, 7.0), 1400.0, 8.0, (1.0, 0.92, 0.82))
    add_area(collection, "SDS_Case_Fill", (-17.0, -7.0, 9.0), (0.0, 0.0, 6.0), 850.0, 9.0, (0.68, 0.80, 1.0))
    add_area(collection, "SDS_Case_Rim", (2.0, 17.0, 13.0), (0.0, 0.0, 7.0), 1200.0, 7.0, (0.72, 0.84, 1.0))
    sun_data = bpy.data.lights.new("SDS_Case_Sun", type="SUN")
    sun_data.energy = 2.5
    sun_data.angle = math.radians(2.2)
    sun = bpy.data.objects.new("SDS_Case_Sun", sun_data)
    sun.location = (8.0, -10.0, 20.0)
    collection.objects.link(sun)
    look_at(sun, (0.0, 0.0, 0.0))
    world = bpy.data.worlds.new("SDS_Case_World")
    world.use_nodes = True
    world_nodes = world.node_tree.nodes
    world_links = world.node_tree.links
    background = next((node for node in world_nodes if node.type == "BACKGROUND"), None)
    if background is None:
        background = world_nodes.new("ShaderNodeBackground")
    world_output = next((node for node in world_nodes if node.type == "OUTPUT_WORLD"), None)
    if world_output is None:
        world_output = world_nodes.new("ShaderNodeOutputWorld")
    if not background.outputs["Background"].is_linked:
        world_links.new(background.outputs["Background"], world_output.inputs["Surface"])
    background.inputs["Color"].default_value = (0.024, 0.032, 0.045, 1.0)
    background.inputs["Strength"].default_value = 0.42
    scene.world = world
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    try:
        scene.eevee.taa_render_samples = 64
        scene.eevee.use_raytracing = True
    except AttributeError:
        pass
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = 0.25
    scene["sds_case_title"] = "Georgian Raised-entry Terrace study with procedural SDS materials"
    scene["sds_case_source_blend"] = str(BUILDING_SOURCE)
    scene["sds_case_source_object"] = TARGET
    return scene, main, detail, ground


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    RECOVERY.mkdir(parents=True, exist_ok=True)
    source_library_hash = sha256(SOURCE_LIBRARY) if SOURCE_LIBRARY.exists() else None
    building_hash = sha256(BUILDING_SOURCE)
    case_info = extract_case()
    info_path = REPORTS / "building-case-source.json"
    info_path.write_text(json.dumps({"schema": "lab-b.sds-texture-building-case.source.v1", "created": now(), "source_blend": str(BUILDING_SOURCE), "source_sha256": building_hash, "case": case_info}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_LIBRARY))
    case = append_case()
    materials = create_case_materials()
    source_slots = json.loads(case["sds_source_material_slots"])
    case_materials = [materials[CASE_MAP.get(name, "Stone_Trim")] for name in source_slots]
    case.data.materials.clear()
    for material in case_materials:
        case.data.materials.append(material)
    indices = json.loads(case["sds_polygon_material_indices"])
    if len(indices) != len(case.data.polygons):
        raise RuntimeError(f"Material index count mismatch: {len(indices)} != {len(case.data.polygons)}")
    for polygon, material_index in zip(case.data.polygons, indices):
        if material_index < 0 or material_index >= len(case.data.materials):
            raise RuntimeError(f"Invalid material index {material_index}")
        polygon.material_index = material_index
    case.data.update()
    scene, main_cam, detail_cam, ground = build_scene(case, materials)
    case["sds_material_map"] = json.dumps({name: materials[CASE_MAP.get(name, "Stone_Trim")].name for name in source_slots}, ensure_ascii=False, sort_keys=True)
    case["sds_mesh_material_names"] = json.dumps([material.name for material in case.data.materials], ensure_ascii=False)
    case["sds_uv_layer"] = "SDS_BoxProjection"
    case["sds_uv_tile_m"] = UV_TILE_M
    case["sds_vertices"] = len(case.data.vertices)
    case["sds_polygons"] = len(case.data.polygons)
    text = bpy.data.texts.get("SDS_T3_README") or bpy.data.texts.new("SDS_T3_README")
    text.clear()
    text.write("SDS Texture Library\n")
    text.write("Single formal library; four architectural PBR generators share SDS_IMG_Common.\n")
    text.write("Case: Georgian Raised-entry Terrace copied as a static evaluated mesh from 261006-PCG.blend.\n")
    text.write("Case materials use procedural shader nodes only; no image textures are sampled.\n")
    text.write("Roof: staggered slate tiles. Metal: clean dark and light finishes without rust.\n")
    text.write("UV: world-space box projection, 1.8 m tile, outward-facing U orientation.\n")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    blend_hash = sha256(BLEND_PATH)
    recovery_path = RECOVERY / BLEND_PATH.name
    shutil.copy2(BLEND_PATH, recovery_path)
    if sha256(recovery_path) != blend_hash:
        raise RuntimeError("Recovery copy mismatch")
    if sha256(BUILDING_SOURCE) != building_hash:
        raise RuntimeError("Building source changed")
    group_counts = {group.name: {"nodes": len(group.nodes), "links": len(group.links)} for group in bpy.data.node_groups if group.name.startswith("SDS_")}
    build = {
        "schema": "lab-b.sds-texture-library.build.final.v1",
        "created": now(),
        "source_library": {"path": str(SOURCE_LIBRARY), "sha256": source_library_hash},
        "building_source": {"path": str(BUILDING_SOURCE), "sha256": building_hash, "unchanged": True},
        "output": {"path": str(BLEND_PATH), "bytes": BLEND_PATH.stat().st_size, "sha256": blend_hash},
        "recovery": {"path": str(recovery_path), "bytes": recovery_path.stat().st_size, "sha256": sha256(recovery_path)},
        "blender": bpy.app.version_string,
        "groups": group_counts,
        "group_node_total": sum(value["nodes"] for value in group_counts.values()),
        "materials": sorted(material.name for material in bpy.data.materials if material.name.startswith("SDS_")),
        "case": case_info,
        "case_scene": {
            "name": scene.name,
            "camera": main_cam.name,
            "detail_camera": detail_cam.name,
            "materials": [material.name for material in case.data.materials],
            "material_roles": {material.name: material.get("sds_case_role", "") for material in case.data.materials},
            "material_map": json.loads(case["sds_material_map"]),
            "uv_layer": case["sds_uv_layer"],
            "uv_tile_m": case["sds_uv_tile_m"],
            "generated_textures": True,
        },
        "notes": [
            "The case is a static evaluated copy; the source 261006-PCG.blend is never modified.",
            "The formal library keeps one canonical .blend and one recovery copy.",
            "All four texture generators share SDS_IMG_Common exactly once.",
        ],
    }
    (REPORTS / "build.json").write_text(json.dumps(build, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (REPORTS / "building-case.json").write_text(json.dumps({"schema": "lab-b.sds-texture-building-case.v1", "created": now(), **case_info, "scene": build["case_scene"], "scene_objects": sorted(obj.name for obj in scene.objects)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    TEMP_CASE.unlink(missing_ok=True)
    print("__SDS_FINAL_LIBRARY_BUILT__", BLEND_PATH)
    print("__BLEND_SHA256__", blend_hash)
    print("__CASE__", case_info)
    print("__GROUPS__", group_counts)


if __name__ == "__main__":
    main()
