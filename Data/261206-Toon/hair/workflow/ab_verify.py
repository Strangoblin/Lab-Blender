"""Open a saved A/B study in Blender 5.2, run read-only diagnostics and in-memory edits."""
import bpy,bmesh,math
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
D=bpy.data;C=bpy.context
compact='Chen · B | 双马尾' in D.objects
if compact:
    assert C.active_object.name=='Chen · B | 双马尾'
    for o in D.objects:
        if o.type!='CURVES' or ' · B | ' not in o.name:continue
        C.active_object.select_set(False)
        C.view_layer.objects.active=o
        o.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        assert o.mode=='EDIT'
        for i,spline in enumerate(o.data.curves):
            sel=o.data.attributes['控制线'].data[i].value
            assert all(o.data.attributes['.selection'].data[j].value==sel for j in range(spline.first_point_index,spline.first_point_index+spline.points_length))
        bpy.ops.object.mode_set(mode='OBJECT')
    print('Edit mode: embedded guides selected')
    assert len(D.hair_curves)==8 and len([o for o in D.objects if o.type=='CURVES'])==8
assert not D.libraries
assert not any(n.type=='FRAME' for g in D.node_groups for n in g.nodes)
assert all(l.is_valid for g in D.node_groups for l in g.links)
assert all(not ob.animation_data or all(d.driver.is_valid for d in ob.animation_data.drivers) for ob in D.objects)
def evaluated(o):
    return o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()
def points(o):
    geo=evaluated(o)
    return np.array([v.co[:] for v in geo.mesh.vertices]) if geo.mesh else np.empty((0,3))
def update(o):
    o.data.update_tag();o.update_tag();C.view_layer.update()
def region(style,tag):
    return [o for o in C.scene.objects if o.name.startswith(style+' · '+tag+' | ') and (o.type=='MESH' or o.modifiers)]
def validate(o,m):
    bm=bmesh.new();bm.from_mesh(m)
    assert all(e.is_manifold or e.is_boundary for e in bm.edges),o.name
    assert all(f.area>1.e-12 and math.isfinite(f.area) for f in m.polygons),o.name
    comp={}
    for v in bm.verts:
        if v in comp:continue
        q=[v]
        while q:
            w=q.pop()
            if w in comp:continue
            comp[w]=v.index
            q.extend(e.other_vert(w) for e in w.link_edges)
    bvh=BVHTree.FromBMesh(bm);bm.faces.ensure_lookup_table()
    for i,j in bvh.overlap(bvh):
        if i>=j:continue
        a,b=bm.faces[i],bm.faces[j]
        if comp[a.verts[0]]==comp[b.verts[0]]:
            assert set(a.verts)&set(b.verts),(o.name,i,j)
    n=len(o.data.curves)
    if compact:
        if '控制线' in o.data.attributes:n-=sum(p.value for p in o.data.attributes['控制线'].data)
        if o.name=='Chen · A | 前刘海':n-=1
    if ' · A | 刘海 · 扁楔' in o.name and 'Chen' in o.name:n-=1
    assert len(set(comp.values()))==n,(o.name,n,len(set(comp.values())))
    if o.name.endswith('· 双梢'):
        assert sum(e.is_boundary for e in bm.edges)>0
        assert max(len(e.link_faces) for e in bm.edges)==2
    bm.free()
def capture(style,tag):
    verts=[];faces=[];skin=[];nf=0;curves=0
    origin=Vector(({'REF':-.552,'A':0,'B':.552}[tag],0,.385 if style=='Pelica' else -.166))
    for o in region(style,tag):
        geo=evaluated(o)
        m=geo.mesh
        if o.type=='CURVES':
            assert o.modifiers[0].node_group.name==(tag+' · 发区组合' if compact else 'A · 原版曲线发型' if tag=='A' else 'ToonHair · P0 分层发型')
            validate(o,m);curves+=len(o.data.curves)
            if compact and tag=='B':curves-=sum(p.value for p in o.data.attributes['控制线'].data)
        offset=len(verts)
        verts.extend(o.matrix_world@v.co-origin for v in m.vertices)
        m.calc_loop_triangles()
        faces.extend(tuple(offset+i for i in f.vertices) for f in m.loop_triangles)
        skin.extend(['脸模' in o.name]*len(m.loop_triangles))
        if '脸模' not in o.name:nf+=len(m.loop_triangles)
    print(style,tag,curves,'guides',nf,'hair triangles incl. cap')
    return verts,faces,skin
def mask(model,angle,style):
    verts,faces,skin=model
    R=Matrix.Rotation(math.radians(angle),3,'Z')
    tree=BVHTree.FromPolygons([R@v for v in verts],faces,all_triangles=True)
    x0,x1=(-195,195) if style=='Pelica' else (-480,480)
    z0,z1=(-300,152) if style=='Pelica' else (-610,160)
    dx=2
    out=np.zeros(((z1-z0)//dx,(x1-x0)//dx),dtype=bool)
    for i,z in enumerate(range(z0,z1,dx)):
        for j,x in enumerate(range(x0,x1,dx)):
            k=tree.ray_cast((x*.001,-1,z*.001),(0,1,0))[2]
            if k is not None and not skin[k]:out[i,j]=True
    return out
for style in ('Pelica','Chen'):
    models=[capture(style,t) for t in ('REF','A','B')]
    for angle in (0,45,90,180):
        ref,a,b=[mask(m,angle,style) for m in models]
        print(style,angle,'IoU',*[round(np.count_nonzero(ref&m)/np.count_nonzero(ref|m)*100,2) for m in (a,b)])
    prefix=style+' · B | '
    ctrl=D.objects[prefix+('前刘海' if compact else '流向编辑')]
    obs=[o for o in region(style,'B') if o.modifiers]
    counts=[]
    for value in (1,2,3):
        ctrl['显示层级']=value;update(ctrl)
        counts.append(sum(len(points(o)) for o in obs))
    print(style,'layer vertices',counts)
    assert counts[0]<counts[1]<counts[2]
    a=next(o for o in region(style,'A') if o.modifiers)
    prevA=points(a)
    fringe=next(o for o in obs if '刘海' in o.name)
    if compact:
        assert len(obs)==2
        for tag in 'AB':
            reg=region(style,tag)
            assert len(reg)==4
            orig=next(o for o in reg if o.name.endswith('原网格'))
            src=D.objects[style+' · REF | 原始发型']
            assert (orig.location-src.location).yz.length<1e-7
            assert len(orig.data.polygons)==(3361 if style=='Chen' else 4934)
            assert not orig.modifiers and 'UV0' in orig.data.attributes
            verts={tuple(v.co) for v in src.data.vertices}
            assert all(tuple(v.co) in verts for v in orig.data.vertices)
        for o in obs:
            att=o.data.attributes
            rest=points(o)
            controls=[i for i,x in enumerate(att['控制线'].data) if x.value]
            assert controls==list(range(len(o.data.curves)-len(controls),len(o.data.curves)))
            for i in controls:
                s=o.data.curves[i]
                for k in ('position','handle_left','handle_right'):
                    for j in range(s.first_point_index,s.first_point_index+s.points_length):
                        att[k].data[j].vector.x+=.01
            update(o)
            assert np.allclose(points(o)-rest,[.01,0,0],atol=2e-5),o.name
            assert np.allclose(prevA,points(a))
            ctrl['流向跟随']=0.;update(ctrl)
            assert np.allclose(points(o),rest,atol=2e-5),o.name
            ctrl['流向跟随']=1.;update(ctrl)
        ctrl['流向跟随']=0.;update(ctrl)
        att=fringe.data.attributes
        ix=next(i for i,p in enumerate(att['截型'].data) if p.value==4)
        old=points(fringe)
        att['分梢起点'].data[ix].value=.24;update(fringe)
        split=points(fringe)
        assert len(split)>len(old)
        for p in att['拱高'].data:p.value+=.1
        update(fringe)
        assert np.max(abs(points(fringe)-split))>.0001
        att['截型'].data[ix].value=3;update(fringe)
        assert len(points(fringe))<len(split)
        af=D.objects[style+' · A | 前刘海']
        aa=af.data.attributes
        if style=='Chen':
            mod=af.modifiers[0]
            prop=getattr(mod.properties.inputs,mod.node_group.interface.items_tree['局部并集'].identifier)
            assert prop.value
            nv=len(points(af))
            prop.value=False;update(af)
            assert len(points(af))!=nv
        nv=len(points(af))
        aa['采样数'].data[0].value+=3;update(af)
        assert len(points(af))-nv in (18,24,30)
        before=points(af)
        aa['束控色'].data[0].color[0]+=.15;update(af)
        assert np.max(abs(points(af)-before))>1e-6
        for ob in (af,fringe):
            mod=ob.modifiers[0]
            prop=getattr(mod.properties.inputs,mod.node_group.interface.items_tree['自定义截面'].identifier)
            attr=ob.data.attributes
            attr['截型'].data[0].value=0;update(ob)
            nv=len(points(ob))
            prop.value=D.objects['截面 | 发丝'];update(ob)
            assert len(points(ob))==nv-2*attr['采样数'].data[0].value
        print(style,'compact edit checks OK')
        continue
    old=points(fringe)
    for k in ['position','handle_left','handle_right']:
        for p in ctrl.data.attributes[k].data[:3]:p.vector.x+=.01
    update(ctrl)
    delta=points(fringe)-old
    print('10mm master motion',delta.mean(0))
    assert np.allclose(delta,[.01,0,0],atol=2.e-5)
    assert np.allclose(prevA,points(a))
    ctrl['流向跟随']=0.;update(ctrl)
    assert np.allclose(old,points(fringe),atol=2.e-5)
    fork=next(o for o in obs if o.name.endswith('· 双梢'))
    att=fork.data.attributes
    old=points(fork)
    att['分梢起点'].data[0].value=.24;update(fork)
    split=points(fork)
    assert len(split)>len(old),'earlier split must create fewer welded points'
    for p in att['拱高'].data:p.value+=.1
    update(fork)
    assert np.max(abs(points(fork)-split))>.0001
    att['截型'].data[0].value=3;update(fork)
    assert len(points(fork))<len(split)
print('AB OK. All test edits discarded on exit.')
