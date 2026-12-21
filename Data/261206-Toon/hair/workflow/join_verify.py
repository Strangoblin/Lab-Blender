"""Read-only Blender 5.2 regression, on the published file or BeforeJoin snapshot."""
import bpy,bmesh,hashlib,sys,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
from collections import Counter
import numpy as np
D,C=bpy.data,bpy.context
assert bpy.app.background
def update(o):
    o.data.update_tag();o.update_tag();C.view_layer.update()
def mesh(o):
    geo=o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()
    return geo.mesh.copy()
def points(m):
    return np.array([v.co[:] for v in m.vertices],np.float32)
def signature(o):
    m=mesh(o)
    use=np.ones(len(m.vertices),bool)
    if o.type=='CURVES' and ' · B | ' in o.name:
        if '合纵组' in m.attributes:use=np.array([x.value==0 for x in m.attributes['合纵组'].data])
        else:use=np.array([x.value!=4 for x in m.attributes['截型'].data])
    verts=[tuple(map(float,v.co)) for v in m.vertices]
    faces=[tuple(verts[i] for i in f.vertices) for f in m.polygons if use[f.vertices[0]]]
    h=hashlib.sha256()
    h.update(repr(sorted(verts[i] for i in np.flatnonzero(use))).encode())
    h.update(repr(sorted(faces)).encode())
    return [int(sum(use)),len(faces),h.hexdigest()]
objects=[o for o in C.scene.objects if o.type in ('CURVES','MESH') and not o.name.startswith('截面 |')]
original='截面 | 双梢' in D.objects
baseline=Path(sys.argv[-1]).resolve() if '--' in sys.argv else Path(__file__).with_name('join_baseline.json')
sig={o.name:signature(o) for o in objects}
if original:
    assert not baseline.exists() and baseline.suffix=='.json'
    baseline.write_text(json.dumps(sig,ensure_ascii=False,indent=2),encoding='utf8')
    print('BeforeJoin signatures',len(sig))
    sys.exit(0)
old=json.loads(baseline.read_text(encoding='utf8'))
assert old.keys()==sig.keys()
if C.scene.get('刘海版本') == 'P0-12':
    # Only these two B objects changed after the joined-tip migration.
    old.update({
        'Pelica · B | 前刘海': [4140, 3860, 'de868f29c23cd8657c0121939ee08940adce0bef965c9e1c728edfafc7fe19b7'],
        'Chen · B | 前刘海': [4852, 4482, '10c161b14f4f85a600ad9149ee9962599c7a3cf5c9cfc460fb24671cea30642d'],
    })
elif C.scene.get('刘海版本') == '分层避让 1':
    old.update({
        'Pelica · B | 前刘海': [4140, 3860, 'a52d001c67d2546e8d5acb6646c417c816e8a37719ecc79e69777bd4fe167ac1'],
        'Chen · B | 前刘海': [4852, 4482, '21148245311037a6152bd2772a81ab11b1d2a7822bdefbe664660862ae61622d'],
    })
for k in sig:assert old[k]==sig[k],(k,old[k],sig[k])
print('Identical retained vertices and polygons:',len(sig))
assert len(D.hair_curves)==8 and not D.libraries
for g in D.node_groups:
    assert '双梢' not in g.name and '分叉' not in g.name
    assert all(l.is_valid for l in g.links)
    assert all(n.type!='FRAME' and '双梢' not in n.label for n in g.nodes)
assert all(not ob.animation_data or all(d.driver.is_valid for d in ob.animation_data.drivers) for ob in D.objects)
assert C.active_object.name=='Chen · B | 前刘海'
bpy.ops.object.mode_set(mode='EDIT')
ob=C.active_object
for i,spline in enumerate(ob.data.curves):
    expected=ob.data.attributes['合纵组'].data[i].value==3
    assert all(ob.data.attributes['.selection'].data[j].value==expected for j in range(spline.first_point_index,spline.first_point_index+spline.points_length))
bpy.ops.object.mode_set(mode='OBJECT')
assert ob.data.attributes.active.name=='分离'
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
    # Reassign the first group to a larger number, forcing an actual sort.
    # Sorting can change vertex order, but cannot change the shape.
    for i,num in enumerate(ids):
        if num==1:att['合纵组'].data[i].value=73
    update(o)
    assert sorted(map(tuple,points(mesh(o))))==sorted(map(tuple,before))
    for i,num in enumerate(ids):att['合纵组'].data[i].value=num
    update(o)
    # Relabel one former member as an independent open ribbon.
    other=next(i for i,x in enumerate(ids) if x)
    att['合纵组'].data[other].value=0;update(o)
    mm=mesh(o)
    assert sum(x.value==1 for x in mm.attributes['合纵组'].data)==32*5
    att['合纵组'].data[other].value=1;update(o)
    assert np.array_equal(before,points(mesh(o)))
    c=d.curves[other];j=c.first_point_index+c.points_length-1
    for key in ('position','handle_left','handle_right'):att[key].data[j].vector.y+=.002
    update(o)
    changed=points(mesh(o))
    assert changed.shape==before.shape and np.max(abs(changed-before))>.001
    for key in ('position','handle_left','handle_right'):att[key].data[j].vector.y-=.002
    update(o)
assert (total,members)==(15,34),(total,members)
for style in ['Chen','Pelica']:
    ctrl=D.objects[style+' · B | 前刘海']
    obs=[o for o in objects if o.name.startswith(style+' · B | ') and o.type=='CURVES']
    sizes=[]
    for k in (1,2,3):
        ctrl['显示层级']=k;update(ctrl);sizes.append(sum(len(mesh(o).vertices) for o in obs))
    assert sizes[0]<sizes[1]<sizes[2],sizes
    for o in obs:
        before=points(mesh(o))
        for i,spline in enumerate(o.data.curves):
            if o.data.attributes['控制线'].data[i].value:
                for key in ('position','handle_left','handle_right'):
                    for j in range(spline.first_point_index,spline.first_point_index+spline.points_length):
                        o.data.attributes[key].data[j].vector.x+=.01
        update(o)
        assert np.allclose(points(mesh(o))-before,[.01,0,0],atol=2e-5)
        ctrl['流向跟随']=0.;update(ctrl)
        assert np.allclose(points(mesh(o)),before,atol=2e-5)
        ctrl['流向跟随']=1.;update(ctrl)
    print(style,'layers',sizes)
print('JOIN OK',total,members,'test edits discarded')
