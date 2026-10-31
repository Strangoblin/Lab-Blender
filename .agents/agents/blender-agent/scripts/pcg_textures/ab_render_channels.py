import bpy, numpy as np, json, math
from pathlib import Path

ROOT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = ROOT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v1"
CH = OUT / "reports" / "ab_channels"
CH.mkdir(parents=True, exist_ok=True)
SDS = Path(r"C:\Programs\Adobe\SDS")
RES = 512

bpy.ops.wm.open_mainfile(filepath=str(OUT / "SDS-Procedural-v1.blend"))
scene = bpy.context.scene
for ob in list(scene.objects):
    bpy.data.objects.remove(ob, do_unlink=True)

# flat plane, UV 0..1
bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0,0,0))
plane = bpy.context.object
mesh = plane.data
uv = mesh.uv_layers.new(name="UVMap")
for loop in mesh.loops:
    v = mesh.vertices[loop.vertex_index].co
    uv.data[loop.index].uv = ((v.x + 1.0) * 0.5, (v.y + 1.0) * 0.5)

cam_data = bpy.data.cameras.new("AB_Cam")
cam = bpy.data.objects.new("AB_Cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (0,0,2.0)
cam.rotation_euler = (0,0,0)
cam_data.type = 'ORTHO'
cam_data.ortho_scale = 2.0
scene.camera = cam
world = bpy.data.worlds.new("AB_World")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
scene.world = world
scene.render.engine = 'CYCLES'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.resolution_x = RES
scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_depth = '32'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0

def make_channel_mat(group, channel):
    mat = bpy.data.materials.new(f"AB_{group.name}_{channel}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location=(600,0)
    emit = nt.nodes.new("ShaderNodeEmission"); emit.location=(350,0)
    g = nt.nodes.new("ShaderNodeGroup"); g.node_tree = group; g.location=(-50,0)
    src = g.outputs[channel]
    if channel == 'Normal':
        scale = nt.nodes.new("ShaderNodeVectorMath"); scale.operation='SCALE'; scale.inputs['Scale'].default_value=0.5; scale.location=(100,0)
        add = nt.nodes.new("ShaderNodeVectorMath"); add.operation='ADD'; add.inputs[1].default_value=(0.5,0.5,0.5); add.location=(220,0)
        nt.links.new(src, scale.inputs[0]); nt.links.new(scale.outputs[0], add.inputs[0]); nt.links.new(add.outputs[0], emit.inputs['Color'])
    else:
        nt.links.new(src, emit.inputs['Color'])
    nt.links.new(emit.outputs[0], out.inputs['Surface'])
    return mat

def render_channel(group, channel):
    path = CH / f"{group.name}__{channel}.exr"
    mat = make_channel_mat(group, channel)
    plane.data.materials.clear(); plane.data.materials.append(mat)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.materials.remove(mat)
    return path

groups = [bpy.data.node_groups[n] for n in ["SDS_Gen_Brick","SDS_Gen_WoodPlanks","SDS_Gen_Blanks","SDS_Gen_Fur","SDS_Gen_Feather"]]
channels = ["BaseColor","Height","Roughness","Metallic","Normal","AO"]
rendered = {}
for g in groups:
    for c in channels:
        rendered.setdefault(g.name, {})[c] = str(render_channel(g, c))

(OUT / "reports" / "ab_renders.json").write_text(json.dumps(rendered, indent=2), encoding="utf-8")
print("RENDERED", sum(len(v) for v in rendered.values()))
