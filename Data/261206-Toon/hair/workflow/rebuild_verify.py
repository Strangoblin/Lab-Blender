"""Blender 5.2 in background. All edit tests are discarded."""
import bpy,bmesh,sys,hashlib,json
from collections import Counter
from pathlib import Path
import numpy as np
from mathutils.bvhtree import BVHTree
D=bpy.data;C=bpy.context
assert bpy.app.background and not D.is_dirty
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from fringe_review import collisions,evaluated as mesh,triangles
def update(o):
    o.data.update_tag();o.update_tag();C.view_layer.update()
def points(m):
    return np.array([v.co[:] for v in m.vertices],np.float32)
def signature(o):
    m=mesh(o)
    h=hashlib.sha256(points(m).tobytes())
    h.update(repr([tuple(p.vertices) for p in m.polygons]).encode())
    h.update(repr(list(map(tuple,o.matrix_world))).encode())
    return h.hexdigest()
objects=[o for o in C.scene.objects if o.type in ('CURVES','MESH')]
targets=[o for o in objects if o.type=='CURVES' and ' · B | ' in o.name]
fixed={} if C.scene.get('curves_only') else {o.name:signature(o) for o in objects if o not in targets}
if C.scene.get('刘海版本')=='分层避让 1':
    assert '--' in sys.argv
    path=Path(sys.argv[-1])
    assert path.suffix=='.json' and not path.exists()
    path.write_text(json.dumps(fixed,ensure_ascii=False,indent=2),encoding='utf8')
    print('Retained geometry baseline',len(fixed))
    sys.exit(0)
assert C.scene.get('刘海版本')=='参考重建 1'
public=bool(C.scene.get('curves_only'))
if public:
    assert len(D.scenes)==1 and len(D.objects)==19
    assert len(D.meshes)==6 and all(m.name.startswith('截面 | ') and len(m.vertices)<=10 for m in D.meshes)
    assert not D.images and not D.libraries and not bpy.utils.blend_paths()
    assert all(o.type in {'CAMERA','FONT','MESH','CURVES'} and 'REF' not in o.name for o in D.objects)
    expected=json.loads(Path(__file__).with_name('editable_baseline.json').read_text(encoding='utf8'))
    assert {o.name:signature(o) for o in objects}==expected
    print('Editable edition matches all eight original curve outputs and six profiles.')
else:
    assert fixed==json.loads(Path(__file__).with_name('rebuild_baseline.json').read_text(encoding='utf8'))
assert len(targets)==4 and len(D.hair_curves)==8 and not D.libraries
assert all(l.is_valid for g in D.node_groups for l in g.links)
assert all(not o.animation_data or all(d.driver.is_valid for d in o.animation_data.drivers) for o in objects)
ob=C.active_object
assert ob.name=='Chen · B | 前刘海' and ob.data.attributes.active.name=='分离'
bpy.ops.object.mode_set(mode='EDIT')
for i,c in enumerate(ob.data.curves):
    wanted=ob.data.attributes['合纵组'].data[i].value==3
    assert all(ob.data.attributes['.selection'].data[j].value==wanted for j in range(c.first_point_index,c.first_point_index+c.points_length))
bpy.ops.object.mode_set(mode='OBJECT')
for style in ['Chen','Pelica']:
    ctrl=D.objects[style+' · B | 前刘海']
    obs=[o for o in targets if o.name.startswith(style)]
    assert len(obs)==2 and ctrl['显示层级']==3
    sizes=[]
    for k in (1,2,3):
        ctrl['显示层级']=k;update(ctrl);sizes.append(sum(len(mesh(o).vertices) for o in obs))
    assert sizes[0]<sizes[1]<sizes[2]
    trees=[]
    for o in obs:
        m,v,f=triangles(o,ctrl.matrix_world)
        assert np.isfinite(v).all() and all(p.area>1e-12 for p in m.polygons)
        trees.append(BVHTree.FromPolygons(v,f,all_triangles=True))
        assert collisions(o,None if public else D.objects[style+' · B | 脸模'])==(0,0,0,0),o.name
        o.data.attributes.remove(o.data.attributes['diag']);update(o)
        assert o.modifiers[0].node_group.name=='B · 发区组合'
        inp=o.modifiers[0].properties.inputs
        assert inp.Socket_7.value==(o==ctrl)
        if o==ctrl:
            base=mesh(o);on=points(base)
            layers=np.array([a.value for a in base.attributes['避让层'].data])
            inp.Socket_7.value=False;update(o)
            mm=mesh(o);off=points(mm)
            assert [tuple(p.vertices) for p in base.polygons]==[tuple(p.vertices) for p in mm.polygons]
            assert np.array_equal(on[layers<=1],off[layers<=1])
            delta=np.linalg.norm(on-off,axis=1)*1000
            print(style,'avoidance mm',[(l,round(float(delta[layers==l].max()),3)) for l in (2,3)])
            assert all(np.any(delta[layers==l]>.001) for l in (2,3))
            inp.Socket_7.value=True;update(o)
            assert np.array_equal(points(mesh(o)),on)
        d=o.data
        levels=Counter(d.attributes['层级'].data[i].value for i,t in enumerate(d.attributes['控制线'].data) if not t.value)
        print(o.name,dict(levels),'controls',len(d.curves)-sum(levels.values()))
    assert not trees[0].overlap(trees[1])
    print(style,'layer sizes',sizes,'no curve intersections', 'face test skipped' if public else 'no face hits')

def validate(m,count,mode):
    bm=bmesh.new();bm.from_mesh(m);bm.faces.ensure_lookup_table()
    ids=[p.value for p in m.attributes['合纵组'].data]
    assert all(e.is_manifold or e.is_boundary for e in bm.edges)
    assert all(f.calc_area()>1e-12 for f in bm.faces)
    assert all(len({ids[v.index] for v in f.verts})==1 for f in bm.faces)
    components=Counter();seen=set()
    for v in bm.verts:
        key=ids[v.index]
        if not key or v in seen:continue
        components[key]+=1
        todo=[v];edges=set();vertices=set();faces=set()
        while todo:
            t=todo.pop()
            if t in seen:continue
            seen.add(t);vertices.add(t);edges.update(t.link_edges);faces.update(t.link_faces)
            todo.extend(e.other_vert(t) for e in t.link_edges)
        assert len(vertices)-len(edges)+len(faces)==1,(key,mode)
    assert components=={k:(n if mode=='opened' else 1) for k,n in count.items()},(components,count,mode)
    if mode=='default':
        tree=BVHTree.FromBMesh(bm)
        for i,j in tree.overlap(tree):
            if i>=j:continue
            a,b=bm.faces[i],bm.faces[j]
            k=ids[a.verts[0].index]
            if k and k==ids[b.verts[0].index]:assert set(a.verts)&set(b.verts),(k,i,j)
    for k,n in count.items():
        assert sum(ids[f.verts[0].index]==k for f in bm.faces)==n*4*31
        if mode!='default':assert ids.count(k)==32*(n*5-(n-1 if mode=='closed' else 0))
    bm.free()
total=members=0
for o in objects:
    if o.type!='CURVES' or ' · B | ' not in o.name:continue
    d=o.data;att=d.attributes
    assert all(k not in att for k in ['分梢起点','开叉量','梢差'])
    assert all(v.value!=4 for v in att['截型'].data)
    ids=[k.value for k in att['合纵组'].data]
    count=Counter(k for k in ids if k)
    total+=len(count);members+=sum(count.values())
    m=mesh(o);validate(m,count,'default')
    print(o.name,dict(count),'v/f/tri',len(m.vertices),len(m.polygons),len(m.loop_triangles))
    if not count:continue
    before=points(m)
    values=[v.value for v in att['分离'].data]
    sizes=[]
    for mode in ('closed','opened'):
        for v in att['分离'].data:v.value=float(mode=='opened')
        update(o);mm=mesh(o);validate(mm,count,mode)
        sizes.append(len(mm.vertices))
    assert sizes[0]<len(before)<sizes[1],sizes
    for v,x in zip(att['分离'].data,values):v.value=x
    update(o);assert np.array_equal(before,points(mesh(o)))
assert (total,members)==(6,22),(total,members)
print('REBUILD OK',total,members)
for style in ['Chen','Pelica']:
    ctrl=D.objects[style+' · B | 前刘海']
    for o in [t for t in targets if t.name.startswith(style)]:
        before=points(mesh(o))
        for i,c in enumerate(o.data.curves):
            if o.data.attributes['控制线'].data[i].value:
                for key in ('position','handle_left','handle_right'):
                    for j in range(c.first_point_index,c.first_point_index+c.points_length):
                        o.data.attributes[key].data[j].vector.x+=.01
        update(o)
        assert np.allclose(points(mesh(o))-before,[.01,0,0],atol=2e-5),o.name
        ctrl['流向跟随']=0.;update(ctrl)
        assert np.allclose(points(mesh(o)),before,atol=2e-5)
        ctrl['流向跟随']=1.;update(ctrl)
print('FLOW OK, edits discarded')
