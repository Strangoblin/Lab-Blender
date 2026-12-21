"""Render Chen's two central joined locks, using the actual modifier. No file save."""
import bpy,sys,bmesh
from pathlib import Path
from mathutils import Vector
D=bpy.data;C=bpy.context;s=C.scene
target=Path(sys.argv[-1]).resolve()
assert bpy.app.background and not target.exists()
for ob in s.objects:ob.hide_render=True
def material(n,rgb):
 m=D.materials.new(n);m.diffuse_color=(*rgb,1)
 return m
white=material('Ivory',(.65,.75,.89));mint=material('Mint',(.20,.90,.74));blue=material('Topology',(.035,.14,.24))
def obj(d,x,z):
 o=D.objects.new('Sample',d);s.collection.objects.link(o)
 o.location=(x*.001,0,z*.001);return o
def label(text,x,z,sz=7,m=white):
 d=D.curves.new('caption','FONT');d.body=text;d.size=.001*sz;d.align_x=d.align_y='CENTER'
 d.materials.append(m);o=obj(d,x,z);o.rotation_euler.x=1.57079633;o.location.y=-.7
def piece(me,keep,x,z,wire=False):
 b=bmesh.new();b.from_mesh(me)
 bmesh.ops.delete(b,geom=[f for f in b.faces if not keep[f.index]],context='FACES')
 for f in b.faces:f.smooth=True
 center=Vector([(max(v.co[k] for v in b.verts)+min(v.co[k] for v in b.verts))/2 for k in range(3)])
 for v in b.verts:v.co-=center
 d=D.meshes.new('panel');b.to_mesh(d);b.free();d.materials.append(white)
 for p in d.polygons:p.material_index=0
 o=obj(d,x,z)
 if wire:
  lines=D.curves.new('Wire','CURVE')
  lines.dimensions='3D';lines.bevel_depth=.000117;lines.bevel_resolution=0;lines.resolution_u=1
  lines.materials.append(blue)
  for edge in d.edges:
   line=lines.splines.new('POLY');line.points.add(1)
   for pt,ix in zip(line.points,edge.vertices):pt.co=(*d.vertices[ix].co,1)
  wireobj=obj(lines,x,z);wireobj.location.y=-.00028
ref=D.objects['Chen · REF | 原始发型'].data
with D.libraries.load(str(Path(sys.argv[-2]).resolve()),link=False) as (fr,to):to.meshes=['03 · Chen']
study=to.meshes[0]
assert all(p.vertices[:]==q.vertices[:] for p,q in zip(ref.polygons,study.polygons))
label('CHEN    /    JOINED LOCKS',0,185,9,mint)
for i,name in enumerate(['SOURCE','SEAMS CLOSED','SPLIT ENDS','TOPOLOGY']):
 label(name,(i-1.5)*115,162,7.3,mint if i==2 else white)
o=D.objects['Chen · B | 前刘海']
def snapshot():
 o.data.update_tag();o.update_tag();C.view_layer.update()
 g=o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()
 return g.mesh.copy()
default=snapshot()
for v in o.data.attributes['分离'].data:v.value=0
closed=snapshot()
for row,(rank,group,n) in enumerate([(17,3,5),(31,4,3)]):
 z=76-row*168
 piece(ref,[x.value==rank for x in study.attributes['连通块序号'].data],-172.5,z)
 for i,me in enumerate((closed,default,default),1):
  piece(me,[me.attributes['合纵组'].data[p.vertices[0]].value==group for p in me.polygons],(i-1.5)*115,z,i==3)
 label('Reference '+str(rank),-172.5,z-76,5.2)
 label(str(n)+' guides',-57.5,z-76,5.2)
 label('Group 0'+str(group),57.5,z-76,5.2,mint)
 label('Shared roots',172.5,z-76,5.2)
s.camera.location=(0,-4,0);s.camera.data.ortho_scale=.47
s.render.resolution_x=1410;s.render.resolution_y=1194;s.render.resolution_percentage=100
s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8'
s.render.filepath=str(target)
bpy.ops.render.render(write_still=True)
