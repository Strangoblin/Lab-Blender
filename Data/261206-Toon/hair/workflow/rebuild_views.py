import bpy,sys,numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree as BV
from collections import Counter
D=bpy.data;C=bpy.context;S=C.scene
W=Path(__file__).parent
styles=('Chen','Pelica')
def mesh(o):
 g=o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()
 return g.mesh.copy()
def render(path,angles,models,dx=367,dy=272):
 import bmesh
 for o in list(S.objects):o.hide_render=True
 def obj(d,x,z):
  ob=D.objects.new('trial',d);S.collection.objects.link(ob);ob.location=(x/1000,0,z/1000);return ob
 for row,s in enumerate(styles):
  for j,(model,angle) in enumerate(zip(models[s],angles)):
   x=(j-(len(angles)-1)/2)*dx; z=(.5-row)*dy
   for me,tr in model[1]:
    b=bmesh.new();b.from_mesh(me);b.transform(Matrix.Rotation(np.radians(angle),4,'Z')@tr)
    bmesh.ops.bisect_plane(b,geom=list(b.verts)+list(b.edges)+list(b.faces),plane_co=(0,0,-.083),plane_no=(0,0,-1),clear_outer=True)
    bmesh.ops.bisect_plane(b,geom=list(b.verts)+list(b.edges)+list(b.faces),plane_co=(0,.124,0),plane_no=(0,1,0),clear_outer=True)
    m=D.meshes.new('temp')
    for mat in me.materials:m.materials.append(mat)
    b.to_mesh(m);b.free()
    obj(m,x,z-43)
   t=D.curves.new('title','FONT');t.body=(s.upper()+'    /    '+model[0]);t.size=.012;t.align_x=t.align_y='CENTER';t.materials.append(D.materials['青绿' if j==len(angles)-1 else '银字'])
   a=obj(t,x,z+117);a.rotation_euler.x=np.pi/2;a.location.y=-.45
 S.camera.location=(0,-4,0);S.camera.data.ortho_scale=dx*len(angles)/1000
 S.render.resolution_x=1500;S.render.resolution_y=int(1500*dy*2/dx/len(angles));S.render.resolution_percentage=100
 S.render.image_settings.color_mode='RGB';S.render.image_settings.color_depth='8'
 S.render.filepath=str(path);bpy.ops.render.render(write_still=True)
def model(s,t):
 out=[]
 for o in list(S.objects):
  if o.type not in ('MESH','CURVES') or not o.name.startswith(s+' · '+t+' | '):continue
  tr=o.matrix_world.copy();tr.translation.x=0;tr.translation.z-=.385 if s=='Pelica' else -.166
  out.append((mesh(o),tr))
 return out

assert bpy.app.background and not D.is_dirty
root=Path(sys.argv[-1]).resolve()
archive=Path(sys.argv[-2]).resolve()
assert S.get('刘海版本')=='分层避让 1'
def freeze(me,tr):
 return ([tuple(v.co) for v in me.vertices],[tuple(p.vertices) for p in me.polygons],[p.use_smooth for p in me.polygons],[p.material_index for p in me.polygons],[m.name if m else None for m in me.materials],tr.copy())
old={s:[freeze(*pair) for pair in model(s,'B')] for s in styles}
bpy.ops.wm.open_mainfile(filepath=str(archive),load_ui=False,use_scripts=False)
D=bpy.data;C=bpy.context;S=C.scene
assert S.get('刘海版本')=='参考重建 1'
def thaw(item):
 v,f,smooth,ix,mats,tr=item
 m=D.meshes.new('Previous')
 m.from_pydata(v,[],f)
 for a in mats:m.materials.append(D.materials.get(a) if a else None)
 for p,b,i in zip(m.polygons,smooth,ix):p.use_smooth=b;p.material_index=i
 return (m,tr)
models={s:[('REF',model(s,'REF')),('BEFORE',[thaw(item) for item in old[s]]),('REBUILT',model(s,'B'))] for s in styles}
root.mkdir(exist_ok=True,parents=True)
for angle,name in [(90,'Side'),(-90,'Reverse'),(0,'Front'),(-45,'Oblique'),(45,'Quarter')]:
 path=root/(name+'.png')
 assert not path.exists()
 render(path,[angle]*3,models,dx=369,dy=272)
