"""Render a front / side / rear / single-lock comparison, without saving the .blend."""
import bpy,sys
from mathutils import Vector, Matrix
from pathlib import Path
from math import pi
out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
if out.exists() or out.suffix!='.png':raise ValueError(out)
S=bpy.context.scene
single=bpy.data.objects['单束 · S 弯']
single.hide_set(False)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
parts=[]
for o in list(S.objects):
    if o.type not in {'CURVES','MESH'} or (o.hide_render and o!=single):continue
    result=o.evaluated_get(dg).evaluated_geometry()
    parts.append((o,result.mesh.copy(),o.matrix_world.copy()))
for o,m,world in parts:
    o.hide_render=True
    origins=[(.49,-.35)] if o==single else [(-.425,0),(-.095,-pi/2),(.244,pi+.14)]
    for x,angle in origins:
        tmp=bpy.data.objects.new('对照',m)
        S.collection.objects.link(tmp)
        pivot=Vector((-.33,0,1.516)) if o==single else Vector((0,-.018,1.516))
        tmp.matrix_world=Matrix.Translation((x,0,0)) @ Matrix.Rotation(angle,4,'Z') @ Matrix.Translation(-pivot) @ world
cam=S.camera
cam.location=(0,-2,.018)
cam.rotation_euler=(Vector((0,0,.006))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.ortho_scale=1.19
S.render.resolution_x=1536
S.render.resolution_y=540
S.render.filepath=str(out)
bpy.ops.render.render(write_still=True)
