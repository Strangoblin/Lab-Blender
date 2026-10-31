"""Refine the SDS-Restoration-v1 preview for high-fidelity visual comparison.

The source textures stay untouched.  This script:
  * sets Height Strength default to 0 (the exported normal map already encodes
    the surface relief; the height map remains available as an explicit control),
  * replaces the cube showcase with a flat 4x2 material board so the full SD
    texture is visible without perspective/cube-face distortion,
  * renders the final PBR board and a separate BaseColor reference board,
  * keeps an independent recovery copy and updates the build manifest.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import shutil
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1"
BLEND = OUT / "SDS-Restoration-v1.blend"
PREVIEWS = OUT / "previews"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"
MANIFEST = REPORTS / "build.json"

MATERIALS = [
    ("SDS_BlueBrick", "BlueBrick"),
    ("SDS_WoodSquareFloor", "WoodSquareFloor"),
    ("SDS_BlanksInRow_A", "BlanksInRow A"),
    ("SDS_BlanksInRow_B", "BlanksInRow B"),
    ("SDS_Fur", "Fur"),
    ("SDS_Bird_Blue", "Bird Blue"),
    ("SDS_Bird_Orange", "Bird Orange"),
    ("SDS_Bird_White", "Bird White"),
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def remove_object(obj: bpy.types.Object) -> None:
    bpy.data.objects.remove(obj, do_unlink=True)


def clear_preview_scene(scene: bpy.types.Scene) -> None:
    for obj in list(scene.objects):
        remove_object(obj)


def make_board_preview(scene: bpy.types.Scene) -> None:
    scene.name = "SDS_Restoration_Preview"
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1100
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.85
    scene.view_settings.gamma = 1.0

    world = bpy.data.worlds.get("SDS_Preview_World")
    if world is None:
        world = bpy.data.worlds.new("SDS_Preview_World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.05, 0.05, 0.05, 1.0)
    background.inputs["Strength"].default_value = 0.35
    scene.world = world

    label_mat = bpy.data.materials.get("SDS_Label_Material")
    if label_mat is None:
        label_mat = bpy.data.materials.new("SDS_Label_Material")
        label_mat.use_nodes = True
        emission = label_mat.node_tree.nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = (0.92, 0.94, 0.98, 1.0)
        emission.inputs["Strength"].default_value = 1.0
        output = label_mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        label_mat.node_tree.links.new(emission.outputs[0], output.inputs["Surface"])

    for index, (name, label) in enumerate(MATERIALS):
        column = index % 4
        row = index // 4
        x = (column - 1.5) * 1.0
        z = (0.5 - row) * 1.24
        bpy.ops.mesh.primitive_plane_add(size=0.92, location=(x, 0.0, z), rotation=(math.pi / 2, 0.0, 0.0))
        obj = bpy.context.object
        obj.name = "PREVIEW_" + name
        obj.data.materials.append(bpy.data.materials[name])

        curve = bpy.data.curves.new("LABEL_" + name, type="FONT")
        curve.body = label
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.055
        text = bpy.data.objects.new("LABEL_" + name, curve)
        text.location = (x, -0.02, z - 0.54)
        text.rotation_euler = (math.pi / 2, 0.0, 0.0)
        text.data.materials.append(label_mat)
        scene.collection.objects.link(text)

    curve = bpy.data.curves.new("TITLE", type="FONT")
    curve.body = "SDS-Restoration-v1  \u00b7  SD map-backed PBR"
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = 0.085
    title = bpy.data.objects.new("TITLE", curve)
    title.location = (0.0, -0.02, 1.36)
    title.rotation_euler = (math.pi / 2, 0.0, 0.0)
    title.data.materials.append(label_mat)
    scene.collection.objects.link(title)

    camera_data = bpy.data.cameras.new("SDS_Preview_Camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 4.6
    camera = bpy.data.objects.new("SDS_Preview_Camera", camera_data)
    camera.location = (0.0, -6.0, 0.0)
    camera.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(camera)
    scene.camera = camera

    # Three suns give even illumination across the flat board while retaining
    # directional normal-map shading.  Sun lights are position-independent.
    for name, direction, energy, angle_deg in (
        ("SDS_Key", (2.0, -5.0, 4.0), 2.2, 12.0),
        ("SDS_Fill", (-4.0, -5.0, 1.0), 0.7, 25.0),
        ("SDS_Rim", (3.0, -5.0, -2.0), 0.35, 35.0),
    ):
        light_data = bpy.data.lights.new(name, "SUN")
        light_data.energy = energy
        light_data.angle = math.radians(angle_deg)
        light = bpy.data.objects.new(name, light_data)
        light.location = direction
        light.rotation_euler = (Vector((0.0, 0.0, 0.0)) - light.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)

    scene.render.filepath = str(PREVIEWS / "SDS-Restoration-v1.png")


def set_height_defaults() -> None:
    for name, _label in MATERIALS:
        material = bpy.data.materials.get(name)
        if material is None:
            raise RuntimeError(f"Missing material: {name}")
        group_node = next((node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeGroup"), None)
        if group_node is None or group_node.node_tree is None:
            raise RuntimeError(f"Material {name} has no shader group")
        group = group_node.node_tree
        for entry in group.interface.items_tree:
            if entry.item_type == "SOCKET" and entry.in_out == "INPUT" and entry.name == "Height Strength":
                entry.default_value = 0.0
        group_node.inputs["Height Strength"].default_value = 0.0
        material["sds_height_default"] = 0.0
        material["sds_height_note"] = "Normal map is the default relief; height remains an explicit control."


def render_basecolor_board() -> None:
    """Render an emission-only BaseColor board for channel-level comparison."""
    scene = bpy.data.scenes.new("SDS_BaseColor_Reference")
    bpy.context.window.scene = scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1100
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    world = bpy.data.worlds.new("SDS_BaseColor_Black")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    background.inputs["Strength"].default_value = 0.0
    scene.world = world

    for index, (name, _label) in enumerate(MATERIALS):
        column = index % 4
        row = index // 4
        x = (column - 1.5) * 1.0
        z = (0.5 - row) * 1.24
        bpy.ops.mesh.primitive_plane_add(size=0.92, location=(x, 0.0, z), rotation=(math.pi / 2, 0.0, 0.0))
        obj = bpy.context.object
        source_material = bpy.data.materials[name]
        group_node = next(node for node in source_material.node_tree.nodes if node.bl_idname == "ShaderNodeGroup")
        base_node = next(
            node
            for node in group_node.node_tree.nodes
            if node.bl_idname == "ShaderNodeTexImage" and node.label.startswith("Base Color")
        )
        material = bpy.data.materials.new("EMIT_" + name)
        material.use_nodes = True
        tree = material.node_tree
        tree.nodes.clear()
        output = tree.nodes.new("ShaderNodeOutputMaterial")
        texture = tree.nodes.new("ShaderNodeTexImage")
        texture.image = base_node.image
        texture.interpolation = "Linear"
        texture.extension = "REPEAT"
        texcoord = tree.nodes.new("ShaderNodeTexCoord")
        emission = tree.nodes.new("ShaderNodeEmission")
        emission.inputs["Strength"].default_value = 1.0
        tree.links.new(texcoord.outputs["UV"], texture.inputs["Vector"])
        tree.links.new(texture.outputs["Color"], emission.inputs["Color"])
        tree.links.new(emission.outputs[0], output.inputs["Surface"])
        obj.data.materials.append(material)

    camera_data = bpy.data.cameras.new("SDS_BaseColor_Camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 4.6
    camera = bpy.data.objects.new("SDS_BaseColor_Camera", camera_data)
    camera.location = (0.0, -6.0, 0.0)
    camera.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.filepath = str(PREVIEWS / "SDS-Restoration-v1-basecolor.png")
    bpy.ops.render.render(write_still=True, scene=scene.name)


def write_readme() -> None:
    text = """# SDS-Restoration-v1

把 `C:\\Programs\\Adobe\\SDS` 中的参考材质还原为 Blender 材质库。

这是一版**贴图基准还原**：保留 SDS 导出的 PBR 贴图作为外观基准，在 Blender 中重建材质节点、参数和预览场景。SDS 源目录只读。

## 边界

- 不使用 `Data/261018-PCG-Plants` 或 `Data/261006-PCG` 中的材质、贴图或 PCG 资源。
- 当前不把 SDS 的 Substance 节点图逐节点转换成 Blender 节点；本文件是独立重建的等价材质。
- `SDS-Procedural-v2` 是程序化近似版本；高保真交付以本文件为准。

## 材质

- `SDS_BlueBrick`：BlueBrick；normal flip G = `True`
- `SDS_WoodSquareFloor`：WoodSquareFloor；normal flip G = `True`
- `SDS_BlanksInRow_A`：BlanksInRow / basecolor；normal flip G = `True`
- `SDS_BlanksInRow_B`：BlanksInRow / basecolor2；normal flip G = `True`
- `SDS_Fur`：Fur；normal flip G = `True`
- `SDS_Bird_Blue`：Bird / Blue；normal flip G = `True`
- `SDS_Bird_Orange`：Bird / Orange，PBR 共享自 Bird / Blue；normal flip G = `True`
- `SDS_Bird_White`：Bird / White，PBR 共享自 Bird / Blue；normal flip G = `True`

## 使用

1. 打开 `SDS-Restoration-v1.blend`。
2. 在 `SDS_Restoration_Preview` 场景查看 4×2 平板材质对照。
3. 材质位于 `Material Properties`，名称以 `SDS_` 开头。
4. 每个材质组暴露 `Scale`、`Rotation`、`Normal Strength`、`Height Strength`、`Roughness Scale`、`AO Strength`、`Tint` 和 `Flip Green`。
5. `Normal Strength` 默认 `1.0`；`Height Strength` 默认 `0.0`。SDS 导出的法线贴图已经编码表面起伏，高度图作为可选的位移/额外凹凸控制保留，默认不叠加，避免双重浮雕。
6. `Flip Green` 用于在 DirectX/OpenGL 法线之间切换；默认值记录在材质自定义属性和 `reports/build.json`。

`textures/` 与 `.blend` 必须一起移动。贴图当前使用相对路径引用，未打包，便于继续做程序化替换和 A/B。

## 验证与预览

- `previews/SDS-Restoration-v1.png`：最终 PBR 平板预览（1800×1100）。
- `previews/SDS-Restoration-v1-basecolor.png`：BaseColor 发射对照（1800×1100），用于验证颜色与图案。
- `reports/visual_validation.json`：逐材质 BaseColor 与最终 PBR 的结构、颜色和误差指标。
- `reports/verification.json`：独立重开 `.blend` 后的结构与贴图检查。
- `reports/preview.json`：预览图统计与 8 块材质板的屏幕取样。
- `reports/sds_inventory.json`：SDS 源文件清单与 SHA-256。
- `recovery/SDS-Restoration-v1.blend`：与正式文件 SHA-256 一致的独立恢复副本。
- `recovery/SDS-Restoration-v1-pre-board-20261019.blend`：改用平板预览前的恢复副本。

8 套法线贴图都通过高度梯度与 G 通道的相关性检测，判定为 DirectX 约定（G 向下），因此 `Flip Green` 默认 `True`，由节点组内的 `1 - 2G` 运算换算到 Blender 的 OpenGL 约定。

## 构建脚本

- `.agents/agents/blender-agent/scripts/pcg_textures/build_sds_restoration.py`：复制 SDS 贴图并构建材质库；目标已存在时拒绝覆盖。
- `refine_sds_restoration.py`：把默认高度凹凸归零、重建 4×2 平板预览、生成 BaseColor 对照和更新恢复副本。
- `verify_sds_restoration.py`：独立重开 `.blend` 的验证脚本。
- `render_sds_preview.py`、`analyse_sds_preview.py`、`sample_sds_preview.py`：预览渲染、统计与材质板取样。

## 来源

- SDS 根目录：`C:\\Programs\\Adobe\\SDS`
- 构建时间：见 `reports/build.json`
- Blender：`5.2.0 LTS`

每个源贴图和复制贴图的 SHA-256 见 `reports/build.json`；完整 SDS 文件清单见 `reports/sds_inventory.json`。
"""
    (OUT / "README.md").write_text(text, encoding="utf-8")


def main() -> None:
    if not BLEND.is_file():
        raise FileNotFoundError(BLEND)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if Path(bpy.data.filepath) != BLEND:
        raise RuntimeError(f"Unexpected open file: {bpy.data.filepath}")
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    RECOVERY.mkdir(parents=True, exist_ok=True)

    set_height_defaults()
    scene = bpy.data.scenes.get("SDS_Restoration_Preview")
    if scene is None:
        scene = bpy.data.scenes.new("SDS_Restoration_Preview")
    clear_preview_scene(scene)
    make_board_preview(scene)
    bpy.context.window.scene = scene

    text = bpy.data.texts.get("SDS_Restoration_README")
    if text is None:
        text = bpy.data.texts.new("SDS_Restoration_README")
    text.clear()
    text.write("SDS-Restoration-v1\n\nSD map-backed Blender material restoration.\nThe final preview is a 4x2 flat material board.\nHeight Strength defaults to 0; the normal map carries the default relief.")

    bpy.context.preferences.filepaths.save_version = 1
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    main_hash = sha256(BLEND)

    recovery_blend = RECOVERY / BLEND.name
    shutil.copy2(BLEND, recovery_blend)
    if sha256(recovery_blend) != main_hash:
        raise RuntimeError("Recovery copy hash mismatch")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["created_last_visual_refinement"] = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    manifest["recovery"] = {
        "path": str(recovery_blend),
        "sha256": main_hash,
        "bytes": recovery_blend.stat().st_size,
    }
    manifest["material_defaults"] = {
        "Normal Strength": 1.0,
        "Height Strength": 0.0,
        "Roughness Scale": 1.0,
        "AO Strength": 1.0,
        "Scale": 1.0,
        "Rotation": 0.0,
        "Flip Green": True,
    }
    manifest["preview"] = {
        "scene": "SDS_Restoration_Preview",
        "layout": "4x2 flat material boards",
        "resolution": [1800, 1100],
        "view_transform": "Standard",
        "exposure": 0.85,
        "engine": "BLENDER_EEVEE",
        "lighting": "three sun lights",
        "basecolor_reference": str(PREVIEWS / "SDS-Restoration-v1-basecolor.png"),
    }
    manifest["visual_fidelity_note"] = (
        "The source maps are byte-identical to SDS. Height Strength defaults to 0 "
        "because the SD normal map already carries the relief; adding the height map "
        "as a second bump produced visibly deeper grooves than the SD output."
    )
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_readme()
    print("__REFINED__", BLEND, main_hash, flush=True)

    bpy.ops.render.render(write_still=True, scene=scene.name)
    print("__PBR_RENDERED__", scene.render.filepath, flush=True)
    render_basecolor_board()
    print("__BASECOLOR_RENDERED__", flush=True)


if __name__ == "__main__":
    main()
