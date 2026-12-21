"""Read-only checks for the initial ToonHair candidate. Run with Blender 5.2."""
import bpy, bmesh
import numpy as np
from mathutils.bvhtree import BVHTree

D,C=bpy.data,bpy.context
assert not D.libraries
assert C.workspace.name=='Hair'
assert not [l for g in [*D.node_groups,*(m.node_tree for m in D.materials if m.node_tree)] for l in g.links if not l.is_valid]
assert all(n.type!='FRAME' for g in D.node_groups for n in g.nodes)
print('local groups',len(D.node_groups),'invalid links=0, frames=0, libraries=0')
profile=D.objects['截面 · 偏脊叶形']
single=D.objects['单束 · S 弯']
front=D.objects['ToonHair · 刘海']
top=D.node_groups['ToonHair · 曲线发型']
assert C.active_object==front and single.hide_get() and profile.hide_get()
assert len(profile.data.vertices)==len(profile.data.edges)==14 and not profile.data.polygons
assert all(sum(v.index in e.vertices[:] for e in profile.data.edges)==2 for v in profile.data.vertices)
assert all(abs(v.co.z)<1.e-7 for v in profile.data.vertices)

def socket(o,name):
    return getattr(o.modifiers[0].properties.inputs,top.interface.items_tree[name].identifier)

def evaluate(o):
    o.data.update_tag()
    o.update_tag()
    C.view_layer.update()
    return o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()

def check(o,count):
    geo=evaluate(o)
    me=geo.mesh
    assert me and len(me.polygons)>0 and all(f.area>1.e-12 for f in me.polygons)
    assert all(np.isfinite(v.co[:]).all() for v in me.vertices)
    assert all(me.materials[f.material_index].original==socket(o,'发色').value for f in me.polygons)
    bm=bmesh.new()
    bm.from_mesh(me)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True)>0
    comp={}
    for v in bm.verts:
        if v in comp:continue
        queue=[v]
        while queue:
            w=queue.pop()
            if w in comp:continue
            comp[w]=v.index
            queue.extend(e.other_vert(w) for e in w.link_edges)
    islands=len(set(comp.values()))
    assert islands==count,(o.name,count,islands)
    bvh=BVHTree.FromBMesh(bm)
    bm.faces.ensure_lookup_table()
    for a,b in bvh.overlap(bvh):
        if a>=b:continue
        va,vb=bm.faces[a].verts,bm.faces[b].verts
        if comp[va[0]]==comp[vb[0]]:
            assert set(va)&set(vb),(o.name,a,b)
    bm.free()
    print(o.name,'union',socket(o,'局部并集').value,'V/F',len(me.vertices),len(me.polygons),'islands',islands)
    return np.array([v.co[:] for v in me.vertices])

single.hide_set(False)
for name,n in [('单束 · S 弯',1),('后发 · 扇形分区',17),('游丝 · 翘发',4),('鬓发 · 两侧',6),('ToonHair · 刘海',7)]:
    o=D.objects[name]
    assert o.type=='CURVES' and len(o.data.curves)==n and o.modifiers[0].node_group==top
    assert socket(o,'截面网格').value==profile and socket(o,'每束采样').value==40
    assert all(v.value==2 for v in o.data.attributes['curve_type'].data)
    a=o.data.attributes['束控色']
    assert a.data_type=='FLOAT_COLOR' and a.domain=='POINT' and a==o.data.attributes.active
    result=check(o,n-int(o==front))
    if o==front:
        merged=result
        continue
    assert len(result)==560*n

# Switching B off and disabling the modifier switch should give identical meshes.
switch=socket(front,'局部并集')
switch.value=False
free=check(front,7)
switch.value=True
for c in front.data.attributes['束控色'].data:c.color[2]=0.
assert np.allclose(check(front,7),free,atol=1.e-7)
# Exercise Blender's real edit-mode operation on the selected control points.
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.curves.select_all(action='SELECT')
assert bpy.ops.curves.attribute_set.poll()
bpy.ops.curves.attribute_set(value_color=(.4,.6,0.,1.))
bpy.ops.object.mode_set(mode='OBJECT')
assert all(abs(c.color[0]-.4)<1e-6 for c in front.data.attributes['束控色'].data)
assert len(check(front,7))==len(free)
# The unmarked five locks must be untouched by the default union.
set_merged={tuple(q) for q in merged}
assert all(tuple(p) in set_merged for p in free[2*560:])

def ring():
    geo=evaluate(single)
    return np.array([v.co[:] for v in geo.mesh.vertices[:14]])*1000

def size(r):
    # The custom profile has X extrema at points 0 and 8.
    width=np.linalg.norm(r[0]-r[8])
    x=(r[0]-r[8])/width
    delta=r[4]-r[11]
    thickness=np.linalg.norm(delta-x*(x@delta))
    return np.array([width,thickness])

attrs=single.data.attributes
color=attrs['束控色'].data[0]
base=size(ring())
assert abs(base[0]-19)<.001
color.color=(1,.38,0,1)
wide=size(ring())
assert np.allclose(wide,base*1.5,atol=.001)
color.color=(.5,0,0,1)
full=size(ring())
color.color=(.5,1,0,1)
flat=size(ring())
assert np.allclose(flat,full*[1,.14],atol=.001)
color.color=(.5,.38,0,1)
r0=ring()
attrs['tilt'].data[0].value=1.
r1=ring()
assert np.allclose(size(r0),size(r1),atol=.001) and np.linalg.norm(r0-r1)>1
attrs['tilt'].data[0].value=0.
for key in ('handle_left','handle_right'):
    arm=attrs[key].data[0]
    pivot=attrs['position'].data[0].vector
    arm.vector=pivot+(arm.vector-pivot)*1.2
moved=size(ring())
assert np.allclose(moved,base*1.2,atol=.001)
profile.data.vertices[0].co.x=1.4
profile.data.update()
changed=size(ring())
assert np.allclose(changed,moved*[1.2,1],atol=.001)
socket(single,'每束采样').value=24
assert len(check(single,1))==24*14
print('width and depth in mm',dict(zip(['default','R=1','G=0','G=1','handles x1.2','profile +X'],[v.round(4).tolist() for v in [base,wide,full,flat,moved,changed]])))
print('ToonHair checks passed. No file saved.')
