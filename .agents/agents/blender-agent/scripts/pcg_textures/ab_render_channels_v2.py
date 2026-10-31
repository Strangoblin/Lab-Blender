"""Render each v2 material's group outputs with its own parameter overrides."""
import json
from pathlib import Path

import bpy

ROOT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = ROOT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v2"
CH = OUT / "reports" / "ab_channels"
CH.mkdir(parents=True, exist_ok=True)
RES = 512
CHANNELS = ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"]

bpy.ops.wm.open_mainfile(filepath=str(OUT / "SDS-Procedural-v2.blend"))
scene = bpy.context.scene
for ob in list(scene.objects):
    bpy.data.objects.remove(ob, do_unlink=True)

bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
plane = bpy.context.object
mesh = plane.data
uv = mesh.uv_layers.new(name="UVMap")
for loop in mesh.loops:
    co = mesh.vertices[loop.vertex_index].co
    uv.data[loop.index].uv = ((co.x + 1.0) * 0.5, (co.y + 1.0) * 0.5)

cam_data = bpy.data.cameras.new("AB_Cam")
cam = bpy.data.objects.new("AB_Cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (0, 0, 2.0)
cam.rotation_euler = (0, 0, 0)
cam_data.type = "ORTHO"
cam_data.ortho_scale = 2.0
scene.camera = cam

world = bpy.data.worlds.new("AB_World")
world.use_nodes = True
background = world.node_tree.nodes.get("Background")
if background is None:
    background = world.node_tree.nodes.new("ShaderNodeBackground")
    output = world.node_tree.nodes.get("World Output") or world.node_tree.nodes.new("ShaderNodeOutputWorld")
    world.node_tree.links.new(background.outputs[0], output.inputs["Surface"])
background.inputs["Strength"].default_value = 0.0
scene.world = world

scene.render.engine = "CYCLES"
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.resolution_x = RES
scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_depth = "32"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0


def material_group(mat):
    node = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeGroup")
    return node


def make_channel_mat(source_group, channel, tag):
    mat = bpy.data.materials.new("AB_" + tag + "_" + channel)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (700, 0)
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.location = (430, 0)
    group = nt.nodes.new("ShaderNodeGroup")
    group.node_tree = source_group.node_tree
    group.location = (20, 0)
    for socket in source_group.inputs:
        target = group.inputs.get(socket.name)
        if target is not None and not target.is_linked:
            target.default_value = socket.default_value
    src = group.outputs[channel]
    if channel == "Normal":
        scale = nt.nodes.new("ShaderNodeVectorMath")
        scale.operation = "SCALE"
        scale.inputs["Scale"].default_value = 0.5
        scale.location = (160, 0)
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        add.inputs[1].default_value = (0.5, 0.5, 0.5)
        add.location = (290, 0)
        nt.links.new(src, scale.inputs[0])
        nt.links.new(scale.outputs[0], add.inputs[0])
        nt.links.new(add.outputs[0], emit.inputs["Color"])
    else:
        nt.links.new(src, emit.inputs["Color"])
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    return mat


def render(source_group, channel, tag):
    path = CH / f"{tag}__{channel}.exr"
    mat = make_channel_mat(source_group, channel, tag)
    plane.data.materials.clear()
    plane.data.materials.append(mat)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.materials.remove(mat)
    return str(path)


jobs = [
    ("Brick", "SDS_P_BlueBrick", CHANNELS),
    ("Wood", "SDS_P_WoodSquareFloor", CHANNELS),
    ("Blanks", "SDS_P_BlanksInRow_A", CHANNELS),
    ("Fur", "SDS_P_Fur", CHANNELS),
    ("FeatherBlue", "SDS_P_Bird_Blue", ["BaseColor"]),
    ("FeatherOrange", "SDS_P_Bird_Orange", ["BaseColor"]),
    ("FeatherWhite", "SDS_P_Bird_White", ["BaseColor"]),
]

rendered = {}
for tag, material_name, channels in jobs:
    source = material_group(bpy.data.materials[material_name])
    rendered[tag] = {}
    for channel in channels:
        rendered[tag][channel] = render(source, channel, tag)
        print("RENDERED", tag, channel, flush=True)

(OUT / "reports" / "ab_renders.json").write_text(json.dumps(rendered, indent=2) + "\n", encoding="utf-8")
print("__SDS_AB_RENDERED__", sum(len(v) for v in rendered.values()))
