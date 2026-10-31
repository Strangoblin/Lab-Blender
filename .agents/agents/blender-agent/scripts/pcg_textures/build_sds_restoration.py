"""Build the Blender restoration library for the SDS reference materials.

This script is intentionally independent of the plant/building PCG assets.  It
copies the SDS exported maps into a local texture folder, creates parameterised
Blender shader groups, builds a preview scene, and saves a new .blend.  The SDS
source directory is only read.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import shutil
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

PROJECT = Path(__file__).resolve().parents[5]
SDS = Path(r"C:\Programs\Adobe\SDS")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1"
TEX = OUT / "textures"
PREVIEWS = OUT / "previews"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"
BLEND_PATH = OUT / "SDS-Restoration-v1.blend"

MAP_ROLES = ("basecolor", "roughness", "metallic", "normal", "height", "ao")
COLOR_SPACES = {
    "basecolor": "sRGB",
    "roughness": "Non-Color",
    "metallic": "Non-Color",
    "normal": "Non-Color",
    "height": "Non-Color",
    "ao": "Non-Color",
}

MATERIALS = [
    {
        "name": "SDS_BlueBrick",
        "label": "BlueBrick",
        "source": "BlueBrick",
        "basecolor": SDS / "BlueBrick" / "BlueBrick_basecolor.png",
        "pbr_dir": SDS / "BlueBrick",
        "pbr_prefix": "BlueBrick",
        "dest_basecolor": "BlueBrick_basecolor.png",
        "dest_pbr_prefix": "BlueBrick",
    },
    {
        "name": "SDS_WoodSquareFloor",
        "label": "WoodSquareFloor",
        "source": "WoodSquareFloor",
        "basecolor": SDS / "WoodSquareFloor" / "WoodSquareFloor_basecolor.png",
        "pbr_dir": SDS / "WoodSquareFloor",
        "pbr_prefix": "WoodSquareFloor",
        "dest_basecolor": "WoodSquareFloor_basecolor.png",
        "dest_pbr_prefix": "WoodSquareFloor",
    },
    {
        "name": "SDS_BlanksInRow_A",
        "label": "BlanksInRow A",
        "source": "BlanksInRow / basecolor",
        "basecolor": SDS / "BlanksInRow" / "BlanksInRow_basecolor.png",
        "pbr_dir": SDS / "BlanksInRow",
        "pbr_prefix": "BlanksInRow",
        "dest_basecolor": "BlanksInRow_basecolor.png",
        "dest_pbr_prefix": "BlanksInRow",
    },
    {
        "name": "SDS_BlanksInRow_B",
        "label": "BlanksInRow B",
        "source": "BlanksInRow / basecolor2",
        "basecolor": SDS / "BlanksInRow" / "BlanksInRow_basecolor2.png",
        "pbr_dir": SDS / "BlanksInRow",
        "pbr_prefix": "BlanksInRow",
        "dest_basecolor": "BlanksInRow_basecolor2.png",
        "dest_pbr_prefix": "BlanksInRow",
    },
    {
        "name": "SDS_Fur",
        "label": "Fur",
        "source": "Fur",
        "basecolor": SDS / "Fur" / "Fur_basecolor.png",
        "pbr_dir": SDS / "Fur",
        "pbr_prefix": "Fur",
        "dest_basecolor": "Fur_basecolor.png",
        "dest_pbr_prefix": "Fur",
    },
    {
        "name": "SDS_Bird_Blue",
        "label": "Bird Blue",
        "source": "Bird / Blue",
        "basecolor": SDS / "Bird" / "Blue" / "Blue_basecolor.png",
        "pbr_dir": SDS / "Bird" / "Blue",
        "pbr_prefix": "Fur",
        "dest_basecolor": "Bird_Blue_basecolor.png",
        "dest_pbr_prefix": "Bird_Blue",
    },
    {
        "name": "SDS_Bird_Orange",
        "label": "Bird Orange",
        "source": "Bird / Orange, PBR shared from Bird / Blue",
        "basecolor": SDS / "Bird" / "Orange" / "Orange_basecolor.png",
        "pbr_dir": SDS / "Bird" / "Blue",
        "pbr_prefix": "Fur",
        "dest_basecolor": "Bird_Orange_basecolor.png",
        "dest_pbr_prefix": "Bird_Blue",
    },
    {
        "name": "SDS_Bird_White",
        "label": "Bird White",
        "source": "Bird / White, PBR shared from Bird / Blue",
        "basecolor": SDS / "Bird" / "White" / "White_basecolor.png",
        "pbr_dir": SDS / "Bird" / "Blue",
        "pbr_prefix": "Fur",
        "dest_basecolor": "Bird_White_basecolor.png",
        "dest_pbr_prefix": "Bird_Blue",
    },
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_dirs() -> None:
    if BLEND_PATH.exists():
        raise RuntimeError(f"Refusing to overwrite existing output: {BLEND_PATH}")
    for folder in (OUT, TEX, PREVIEWS, REPORTS, RECOVERY):
        folder.mkdir(parents=True, exist_ok=True)


def copy_map(source: Path, destination: Path) -> dict:
    if not source.is_file():
        raise FileNotFoundError(source)
    if not destination.exists():
        shutil.copy2(source, destination)
    source_hash = sha256(source)
    destination_hash = sha256(destination)
    if source_hash != destination_hash:
        raise RuntimeError(f"Copy hash mismatch: {source} -> {destination}")
    return {
        "source": str(source),
        "destination": str(destination),
        "sha256": destination_hash,
        "bytes": destination.stat().st_size,
    }


def image_pixels(image: bpy.types.Image) -> np.ndarray:
    values = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(values)
    return values.reshape((image.size[1], image.size[0], 4))


def detect_flip_g(height_image: bpy.types.Image, normal_image: bpy.types.Image) -> dict:
    height = image_pixels(height_image)[..., :3].mean(axis=2)
    normal = image_pixels(normal_image)[..., :3]
    step = max(1, height.shape[0] // 512)
    height = height[::step, ::step]
    normal = normal[::step, ::step]
    gy, gx = np.gradient(height)
    green = normal[..., 1] * 2.0 - 1.0
    magnitude = np.hypot(gx, gy)
    threshold = float(np.percentile(magnitude, 70.0))
    mask = np.isfinite(green) & np.isfinite(gy) & (magnitude >= threshold)
    if int(mask.sum()) < 50:
        return {
            "flip_g": True,
            "correlation_positive_y": None,
            "correlation_negative_y": None,
            "confidence": 0.0,
            "decision": "default_directx_flip_insufficient_samples",
        }
    positive = float(np.corrcoef(green[mask], gy[mask])[0, 1])
    negative = float(np.corrcoef(green[mask], -gy[mask])[0, 1])
    confidence = abs(positive - negative)
    if confidence < 0.01:
        return {
            "flip_g": True,
            "correlation_positive_y": positive,
            "correlation_negative_y": negative,
            "confidence": confidence,
            "decision": "default_directx_flip_low_confidence",
        }
    return {
        "flip_g": positive > negative,
        "correlation_positive_y": positive,
        "correlation_negative_y": negative,
        "confidence": confidence,
        "decision": "height_normal_correlation",
    }


def load_image(path: Path, name: str, color_space: str, cache: dict) -> bpy.types.Image:
    key = (str(path), color_space)
    if key in cache:
        return cache[key]
    image = bpy.data.images.load(str(path), check_existing=False)
    image.name = name
    image.colorspace_settings.name = color_space
    image.use_fake_user = True
    image.filepath = str(path)
    image.reload()
    cache[key] = image
    return image


def add_float_input(group, name: str, default: float, minimum: float, maximum: float, description: str = ""):
    socket = group.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketFloat")
    socket.default_value = default
    socket.min_value = minimum
    socket.max_value = maximum
    if description:
        socket.description = description
    return socket


def add_color_input(group, name: str, default, description: str = ""):
    socket = group.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketColor")
    socket.default_value = default
    if description:
        socket.description = description
    return socket


def add_bool_input(group, name: str, default: bool, description: str = ""):
    socket = group.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketBool")
    socket.default_value = default
    if description:
        socket.description = description
    return socket


def make_group(material: dict, images: dict, flip_info: dict) -> bpy.types.NodeTree:
    name = material["name"] + "_NodeGroup"
    group = bpy.data.node_groups.new(name, "ShaderNodeTree")
    group.description = "SDS map-backed material restoration with reversible tiling and normal controls."
    group["sds_source"] = material["source"]
    group["sds_normal_flip_g_default"] = bool(flip_info["flip_g"])

    add_float_input(group, "Scale", 1.0, 0.01, 100.0, "UV tiling scale.")
    add_float_input(group, "Rotation", 0.0, -math.tau, math.tau, "UV rotation in radians.")
    add_float_input(group, "Normal Strength", 1.0, 0.0, 4.0, "Normal map strength.")
    add_float_input(group, "Height Strength", 1.0, 0.0, 4.0, "Bump strength from height.")
    add_float_input(group, "Roughness Scale", 1.0, 0.0, 2.0, "Multiplier for the roughness map.")
    add_float_input(group, "AO Strength", 1.0, 0.0, 1.0, "How strongly AO darkens base color.")
    add_color_input(group, "Tint", (1.0, 1.0, 1.0, 1.0), "Multiplicative base color tint.")
    add_bool_input(group, "Flip Green", bool(flip_info["flip_g"]), "Invert normal map green channel for OpenGL/DirectX conversion.")
    group.interface.new_socket(name="Shader", in_out="OUTPUT", socket_type="NodeSocketShader")

    nodes = group.nodes
    links = group.links
    inp = nodes.new("NodeGroupInput")
    inp.location = (-1400, 0)
    out = nodes.new("NodeGroupOutput")
    out.location = (1100, 0)

    texcoord = nodes.new("ShaderNodeTexCoord")
    texcoord.location = (-1200, 350)
    mapping = nodes.new("ShaderNodeMapping")
    mapping.location = (-1000, 300)
    mapping.vector_type = "POINT"
    links.new(texcoord.outputs["UV"], mapping.inputs["Vector"])

    scale_xyz = nodes.new("ShaderNodeCombineXYZ")
    scale_xyz.location = (-1200, -50)
    links.new(inp.outputs["Scale"], scale_xyz.inputs["X"])
    links.new(inp.outputs["Scale"], scale_xyz.inputs["Y"])
    links.new(inp.outputs["Scale"], scale_xyz.inputs["Z"])
    links.new(scale_xyz.outputs["Vector"], mapping.inputs["Scale"])

    rotation_xyz = nodes.new("ShaderNodeCombineXYZ")
    rotation_xyz.location = (-1200, -200)
    links.new(inp.outputs["Rotation"], rotation_xyz.inputs["Z"])
    links.new(rotation_xyz.outputs["Vector"], mapping.inputs["Rotation"])

    def texture(image, label, x, y):
        node = nodes.new("ShaderNodeTexImage")
        node.image = image
        node.label = label
        node.interpolation = "Linear"
        node.extension = "REPEAT"
        node.location = (x, y)
        links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    base = texture(images["basecolor"], "Base Color (sRGB)", -750, 500)
    rough = texture(images["roughness"], "Roughness (Non-Color)", -750, 250)
    metal = texture(images["metallic"], "Metallic (Non-Color)", -750, 0)
    normal = texture(images["normal"], "Normal (Non-Color)", -750, -250)
    height = texture(images["height"], "Height (Non-Color)", -750, -500)
    ao = texture(images["ao"], "AO (Non-Color)", -750, -750)

    tint = nodes.new("ShaderNodeMixRGB")
    tint.label = "Tint"
    tint.blend_type = "MULTIPLY"
    tint.location = (-450, 500)
    tint.inputs[0].default_value = 1.0
    links.new(base.outputs["Color"], tint.inputs["Color1"])
    links.new(inp.outputs["Tint"], tint.inputs["Color2"])

    ao_mix = nodes.new("ShaderNodeMixRGB")
    ao_mix.label = "AO multiply"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.location = (-250, 500)
    links.new(inp.outputs["AO Strength"], ao_mix.inputs[0])
    links.new(tint.outputs["Color"], ao_mix.inputs["Color1"])
    links.new(ao.outputs["Color"], ao_mix.inputs["Color2"])

    rough_bw = nodes.new("ShaderNodeRGBToBW")
    rough_bw.location = (-450, 250)
    links.new(rough.outputs["Color"], rough_bw.inputs["Color"])
    rough_mul = nodes.new("ShaderNodeMath")
    rough_mul.operation = "MULTIPLY"
    rough_mul.location = (-250, 250)
    links.new(rough_bw.outputs["Val"], rough_mul.inputs[0])
    links.new(inp.outputs["Roughness Scale"], rough_mul.inputs[1])

    metal_bw = nodes.new("ShaderNodeRGBToBW")
    metal_bw.location = (-450, 0)
    links.new(metal.outputs["Color"], metal_bw.inputs["Color"])

    normal_parts = nodes.new("ShaderNodeSeparateColor")
    normal_parts.location = (-450, -250)
    links.new(normal.outputs["Color"], normal_parts.inputs["Color"])
    two_g = nodes.new("ShaderNodeMath")
    two_g.operation = "MULTIPLY"
    two_g.location = (-250, -180)
    links.new(normal_parts.outputs["Green"], two_g.inputs[0])
    two_g.inputs[1].default_value = 2.0
    one_minus = nodes.new("ShaderNodeMath")
    one_minus.operation = "SUBTRACT"
    one_minus.location = (-70, -180)
    one_minus.inputs[0].default_value = 1.0
    links.new(two_g.outputs[0], one_minus.inputs[1])
    flip_amount = nodes.new("ShaderNodeMath")
    flip_amount.operation = "MULTIPLY"
    flip_amount.location = (110, -180)
    links.new(one_minus.outputs[0], flip_amount.inputs[0])
    links.new(inp.outputs["Flip Green"], flip_amount.inputs[1])
    final_g = nodes.new("ShaderNodeMath")
    final_g.operation = "ADD"
    final_g.location = (290, -180)
    links.new(normal_parts.outputs["Green"], final_g.inputs[0])
    links.new(flip_amount.outputs[0], final_g.inputs[1])
    normal_combine = nodes.new("ShaderNodeCombineColor")
    normal_combine.location = (470, -250)
    links.new(normal_parts.outputs["Red"], normal_combine.inputs["Red"])
    links.new(final_g.outputs[0], normal_combine.inputs["Green"])
    links.new(normal_parts.outputs["Blue"], normal_combine.inputs["Blue"])
    normal_map = nodes.new("ShaderNodeNormalMap")
    normal_map.location = (650, -250)
    normal_map.inputs["Strength"].default_value = 1.0
    links.new(normal_combine.outputs["Color"], normal_map.inputs["Color"])
    links.new(inp.outputs["Normal Strength"], normal_map.inputs["Strength"])

    height_bw = nodes.new("ShaderNodeRGBToBW")
    height_bw.location = (-450, -500)
    links.new(height.outputs["Color"], height_bw.inputs["Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.location = (650, -500)
    bump.inputs["Distance"].default_value = 0.1
    links.new(inp.outputs["Height Strength"], bump.inputs["Strength"])
    links.new(height_bw.outputs["Val"], bump.inputs["Height"])
    links.new(normal_map.outputs["Normal"], bump.inputs["Normal"])

    principled = nodes.new("ShaderNodeBsdfPrincipled")
    principled.location = (850, 300)
    links.new(ao_mix.outputs["Color"], principled.inputs["Base Color"])
    links.new(rough_mul.outputs[0], principled.inputs["Roughness"])
    links.new(metal_bw.outputs["Val"], principled.inputs["Metallic"])
    links.new(bump.outputs["Normal"], principled.inputs["Normal"])
    principled.inputs["Alpha"].default_value = 1.0
    links.new(principled.outputs["BSDF"], out.inputs["Shader"])
    return group


def make_material(material: dict, images: dict, flip_info: dict) -> bpy.types.Material:
    group = make_group(material, images, flip_info)
    mat = bpy.data.materials.new(material["name"])
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    output = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (300, 0)
    group_node = mat.node_tree.nodes.new("ShaderNodeGroup")
    group_node.node_tree = group
    group_node.location = (0, 0)
    mat.node_tree.links.new(group_node.outputs["Shader"], output.inputs["Surface"])
    mat["sds_source"] = material["source"]
    mat["sds_normal_flip_g_default"] = bool(flip_info["flip_g"])
    mat["sds_normal_decision"] = flip_info["decision"]
    mat["sds_restoration"] = "SDS-Restoration-v1"
    mat["sds_notes"] = "Map-backed restoration; procedural replacement is a later phase."
    return mat


def make_emission_material(name: str, color=(0.9, 0.9, 0.9, 1.0)) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    emission = mat.node_tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = color
    emission.inputs["Strength"].default_value = 1.0
    output = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return mat


def make_preview(materials: list[tuple[dict, bpy.types.Material]]) -> None:
    scene = bpy.context.scene
    scene.name = "SDS_Restoration_Preview"
    world = bpy.data.worlds.new("SDS_Preview_World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.035, 0.04, 0.05, 1.0)
    background.inputs["Strength"].default_value = 0.35
    scene.world = world

    floor_mesh = bpy.data.meshes.new("SDS_Preview_Floor_Mesh")
    floor_mesh.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("SDS_Preview_Floor", floor_mesh)
    scene.collection.objects.link(floor)
    floor_mat = bpy.data.materials.new("SDS_Preview_Floor_Material")
    floor_mat.use_nodes = True
    principled = floor_mat.node_tree.nodes.get("Principled BSDF")
    principled.inputs["Base Color"].default_value = (0.055, 0.06, 0.065, 1.0)
    principled.inputs["Roughness"].default_value = 0.9
    floor_mesh.materials.append(floor_mat)

    label_mat = make_emission_material("SDS_Label_Material", (0.92, 0.94, 0.98, 1.0))
    for index, (definition, material) in enumerate(materials):
        column = index % 4
        row = index // 4
        x = (column - 1.5) * 2.55
        y = (0.5 - row) * 3.0
        bpy.ops.mesh.primitive_cube_add(size=1.55, location=(x, y, 0.82))
        obj = bpy.context.object
        obj.name = "PREVIEW_" + definition["name"]
        obj.data.materials.append(material)
        bevel = obj.modifiers.new("SDS_Preview_Bevel", "BEVEL")
        bevel.width = 0.075
        bevel.segments = 3
        obj.rotation_euler[2] = 0.16

        curve = bpy.data.curves.new("LABEL_" + definition["name"], type="FONT")
        curve.body = definition["label"]
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.19
        label = bpy.data.objects.new("LABEL_" + definition["name"], curve)
        label.location = (x, y - 1.02, 0.55)
        label.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        label.data.materials.append(label_mat)
        scene.collection.objects.link(label)

    camera_data = bpy.data.cameras.new("SDS_Preview_Camera")
    camera_data.lens = 52.0
    camera = bpy.data.objects.new("SDS_Preview_Camera", camera_data)
    camera.location = (8.2, -14.0, 8.8)
    camera.rotation_euler = (Vector((0.0, 0.0, 0.85)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera

    for name, location, energy, size in (
        ("SDS_Key", (5.0, -6.0, 8.0), 1000.0, 4.0),
        ("SDS_Fill", (-6.0, -4.0, 6.0), 550.0, 5.0),
        ("SDS_Rim", (0.0, 6.0, 7.0), 850.0, 3.5),
    ):
        light_data = bpy.data.lights.new(name, "AREA")
        light_data.energy = energy
        light_data.size = size
        light = bpy.data.objects.new(name, light_data)
        light.location = location
        light.rotation_euler = (Vector((0.0, 0.0, 1.0)) - light.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1100
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.render.film_transparent = False
    scene.render.filepath = str(PREVIEWS / "SDS-Restoration-v1.png")


def write_readme(manifest: dict) -> None:
    lines = [
        "# SDS-Restoration-v1",
        "",
        "把 `C:\\Programs\\Adobe\\SDS` 中的参考材质还原为 Blender 材质库。",
        "这是一版**贴图基准还原**：保留 SDS 导出的 PBR 贴图作为外观基准，",
        "在 Blender 中重建材质节点、参数和预览场景。SDS 源目录只读。",
        "",
        "## 边界",
        "",
        "- 不使用 `Data/261018-PCG-Plants` 或 `Data/261006-PCG` 中的材质、贴图或 PCG 资源。",
        "- 当前不把 SDS 的 Substance 节点图转换成 Blender 节点；本文件是独立重建的等价材质。",
        "- 程序化替换是下一阶段；本版先锁定外观、色彩空间、法线和粗糙度范围。",
        "",
        "## 材质",
        "",
    ]
    for item in manifest["materials"]:
        lines.append(f"- `{item['name']}`：{item['source']}；normal flip G = `{item['normal']['flip_g']}`")
    lines += [
        "",
        "## 使用",
        "",
        "1. 打开 `SDS-Restoration-v1.blend`。",
        "2. 在 `SDS_Restoration_Preview` 场景查看 4×2 材质板。",
        "3. 材质位于 `Material Properties`，名称以 `SDS_` 开头。",
        "4. 每个材质组暴露 `Scale`、`Rotation`、`Normal Strength`、`Height Strength`、`Roughness Scale`、`AO Strength`、`Tint` 和 `Flip Green`。",
        "5. `Flip Green` 用于在 DirectX/OpenGL 法线之间切换；默认值记录在材质自定义属性和 `reports/build.json`。",
        "",
        "`textures/` 与 `.blend` 必须一起移动。贴图当前使用相对路径引用，未打包，便于继续做程序化替换和 A/B。",
        "",
        "8 套法线贴图都通过高度梯度与 G 通道的相关性检测，判定为 DirectX 约定（G 向下），",
        "因此 `Flip Green` 默认 `True`，由节点组内的 `1 - 2G` 运算换算到 Blender 的 OpenGL 约定。",
        "",
        "## 来源",
        "",
        f"- SDS 根目录：`{manifest['source_root']}`",
        f"- 构建时间：`{manifest['created']}`",
        f"- Blender：`{manifest['blender']}`",
        "",
        "每个源贴图和复制贴图的 SHA-256 见 `reports/build.json`；完整 SDS 文件清单见 `reports/sds_inventory.json`。",
    ]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    image_cache = {}
    copied = {}
    materials = []
    manifest_materials = []

    for definition in MATERIALS:
        base_dest = TEX / definition["dest_basecolor"]
        base_info = copy_map(definition["basecolor"], base_dest)
        copied[definition["dest_basecolor"]] = base_info
        base_image = load_image(base_dest, definition["name"] + "_basecolor", "sRGB", image_cache)

        pbr_images = {}
        pbr_records = {}
        for role in ("roughness", "metallic", "normal", "height", "ao"):
            source_name = {
                "roughness": "roughness",
                "metallic": "metallic",
                "normal": "normal",
                "height": "height",
                "ao": "ambientocclusion",
            }[role]
            source = definition["pbr_dir"] / f"{definition['pbr_prefix']}_{source_name}.png"
            dest_name = f"{definition['dest_pbr_prefix']}_{role}.png"
            dest = TEX / dest_name
            info = copy_map(source, dest)
            copied[dest_name] = info
            pbr_records[role] = info
            pbr_images[role] = load_image(dest, f"SDS_{definition['dest_pbr_prefix']}_{role}", "Non-Color", image_cache)

        images = {"basecolor": base_image, **pbr_images}
        flip_info = detect_flip_g(images["height"], images["normal"])
        for role, image in images.items():
            image.colorspace_settings.name = COLOR_SPACES[role]
        mat = make_material(definition, images, flip_info)
        materials.append((definition, mat))
        manifest_materials.append({
            "name": definition["name"],
            "label": definition["label"],
            "source": definition["source"],
            "basecolor": base_info,
            "maps": pbr_records,
            "normal": flip_info,
            "resolution": [base_image.size[0], base_image.size[1]],
        })
        print("__SDS_MATERIAL__", definition["name"], flip_info["flip_g"], flush=True)

    make_preview(materials)

    readme_text = "\n".join([
        "SDS-Restoration-v1",
        "",
        "Blender restoration of the SDS reference materials.",
        "Source: C:/Programs/Adobe/SDS (read-only).",
        "Preview scene: SDS_Restoration_Preview.",
        "Materials: " + ", ".join(item["name"] for item in manifest_materials),
    ])
    text = bpy.data.texts.new("SDS_Restoration_README")
    text.write(readme_text)

    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)

    recovery_blend = RECOVERY / BLEND_PATH.name
    if recovery_blend.exists():
        raise RuntimeError(f"Refusing to overwrite existing recovery: {recovery_blend}")
    shutil.copy2(BLEND_PATH, recovery_blend)
    if sha256(BLEND_PATH) != sha256(recovery_blend):
        raise RuntimeError("Recovery copy hash mismatch")
    recovery_info = {
        "path": str(recovery_blend),
        "sha256": sha256(recovery_blend),
        "bytes": recovery_blend.stat().st_size,
    }

    manifest = {
        "schema": "lab-b.sds-restoration.v1",
        "created": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_root": str(SDS),
        "output_blend": str(BLEND_PATH),
        "blender": bpy.app.version_string,
        "materials": manifest_materials,
        "recovery": recovery_info,
        "copied_maps": list(copied.values()),
        "notes": [
            "Map-backed restoration of the SDS reference materials.",
            "No assets from 261018-PCG-Plants or 261006-PCG are used.",
            "Textures are linked with relative paths, not packed.",
            "Procedural replacement is a later phase.",
        ],
    }
    (REPORTS / "build.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_readme(manifest)
    print("__SDS_BUILT__", BLEND_PATH, flush=True)


if __name__ == "__main__":
    main()
