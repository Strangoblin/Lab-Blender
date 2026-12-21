"""Repack a pristine, multi-object A/B study. Blender 5.2 background only."""
import bpy, bmesh, sys
from pathlib import Path
from mathutils.kdtree import KDTree

D,C=bpy.data,bpy.context
out=Path(sys.argv[-1]).resolve()
study=Path(sys.argv[-2]).resolve()
assert bpy.app.background and not D.is_dirty and 'Chen · A | 刘海 · 扁楔' in D.objects
assert out.suffix=='.blend' and not out.exists()
palette={'data':(.12,.28,.50),'geo':(.13,.33,.25),'rule':(.41,.22,.09),'surf':(.43,.19,.36)}
sockets={'g':'Geometry','f':'Float','v':'Vector','i':'Int','b':'Bool','o':'Object','m':'Material'}
def group(name,ins,outs,cols):
    global G
    G=D.node_groups.new(name,'GeometryNodeTree')
    for direction,items in [('OUTPUT',outs),('INPUT',ins)]:
        for typ,key,*options in items:
            s=G.interface.new_socket(name=key,in_out=direction,socket_type='NodeSocket'+sockets[typ])
            if options:
                for k,v in options[0].items():setattr(s,k,v)
    a=node('NodeGroupInput',0,0)
    z=node('NodeGroupOutput',cols,0)
    return G,a,z
def node(typ,x,y,label='',**props):
    n=G.nodes.new(typ if typ.startswith(('Node','Shader','Function')) else 'GeometryNode'+typ)
    for k,v in props.items():setattr(n,k,v)
    n.location=(x*320,y)
    n.width=205
    n.label=label
    n.select=False
    return n
def sub(g,x,y,role):
    n=node('Group',x,y,g.name.split(' · ')[-1],node_tree=g)
    n.use_custom_color=True
    n.color=palette[role]
    return n
def link(a,i,b,j):
    src,dst=a.outputs[i],b.inputs[j]
    assert src.enabled and dst.enabled and src.type==dst.type,(a.name,i,b.name,j,src.type,dst.type)
    G.links.new(src,dst)
def val(n,i,x):n.inputs[i].default_value=x
def named(name,kind,x,y):
    n=node('InputNamedAttribute',x,y,name,data_type=kind)
    val(n,'Name',name)
    return n
geo=('g','曲线')
surface=('g','网格')
profiles={0:'自定义',1:'扁楔',2:'偏脊',3:'薄带',4:'双梢',5:'弧片',6:'发丝'}
closed=[0,1,2,5,6]
def clone(key,name):
    global G
    G=D.node_groups[key].copy()
    G.name=name
    return G
def attr_count(g):
    r=next(n for n in g.nodes if n.bl_idname=='GeometryNodeResampleCurve')
    n=named('采样数','INT',0,-380)
    size=node('FunctionNodeIntegerMath',1,-360,'每束至少 8 环',operation='MAXIMUM')
    link(n,0,size,0);val(size,1,8)
    link(size,0,r,'Count')
    g.interface.remove(g.interface.items_tree['每束采样'])

sweep=clone('发束 · Curve to Mesh','A · 逐束采样')
attr_count(sweep)
# Store the rest shape alongside each editable Bézier guide, inside the same data block.
guides,a,z=group('发区 · 分离主流线',[geo],[geo,('g','流向'),('g','原位')],6)
ctrl=named('控制线','BOOLEAN',0,-235)
sep=node('SeparateGeometry',1,0,'只扫掠普通引导线',domain='CURVE')
link(a,0,sep,0);link(ctrl,0,sep,'Selection')
link(sep,'Inverted',z,0);link(sep,0,z,1)
prev=node('CurveSetHandles',2,-270,'保留原位手柄坐标',handle_type='FREE',mode={'LEFT','RIGHT'})
link(sep,0,prev,0)
for i,(key,kind) in enumerate([('原位点',None),('原位左','LEFT'),('原位右','RIGHT')]):
    attr=named(key,'FLOAT_VECTOR',i+2,-630)
    mv=node('SetCurveHandlePositions',i+3,-290,key,mode=kind) if kind else node('SetPosition',3,-290,key)
    link(prev,0,mv,0);link(attr,0,mv,'Position');prev=mv
link(prev,0,z,2)

flow=clone('P0 · 主流线偏移','发区 · 流向偏移')
for i,key in enumerate(['流向','原位']):
    info=next(n for n in G.nodes if n.bl_idname=='GeometryNodeObjectInfo')
    samp=info.outputs['Geometry'].links[0].to_node
    G.nodes.remove(info)
    G.interface.items_tree[key].socket_type='NodeSocketGeometry'
    link(G.nodes['Group Input'],i+1,samp,'Curves')
base=clone('P0 · 采样和流向','发区 · 采样和流向')
attr_count(base)
for key in ('流向','原位'):G.interface.items_tree[key].socket_type='NodeSocketGeometry'
driver=next(n for n in G.nodes if n.type=='GROUP' and n.node_tree.name=='P0 · 主流线偏移')
driver.node_tree=flow
for i in range(1,4):link(G.nodes['Group Input'],i,driver,i)
link(G.nodes['Resample Curve'],0,driver,0)
link(driver,0,next(n for n in G.nodes if n.bl_idname=='GeometryNodeCaptureAttribute'),0)

custom=('o','自定义截面',dict(description='曲线域截型为 0 时读取该网格'))
single,a,z=group('A · 闭合束扫掠',[geo,custom],[surface],3)
prof=sub(D.node_groups['截面 · 读取闭合边环'],1,-260,'data')
link(a,1,prof,0)
strip=sub(sweep,2,0,'geo')
link(a,0,strip,0);link(prof,0,strip,1);link(strip,0,z,0)

def dispatch(tag):
    ids=list(profiles) if tag=='B' else closed
    paths,a,z=group(tag+' · 截型分流',[geo],[('g',profiles[i]) for i in ids],len(ids))
    prev=a
    for j,i in enumerate(ids[1:],1):
        b=sub(D.node_groups['P0 · 逐束截型'],j,-(j-1)*210,'rule')
        b.label=str(i)+' · '+profiles[i]
        link(prev,0,b,0);val(b,1,i);link(b,1,z,j);prev=b
    link(prev,0,z,0)
    args=[('f','半宽'),('f','压缩'),('v','切向'),('f','沿程')] if tag=='B' else []
    multi,a,z=group(tag+' · 多截面扫掠',[geo,*args,custom],[surface],5)
    split=sub(paths,1,0,'rule');link(a,0,split,0)
    join=node('JoinGeometry',4,0)
    for j,i in enumerate(ids):
        y=(len(ids)-1-2*j)*155
        obj=D.objects['截面 | '+profiles[i]] if i else None
        if tag=='B':
            b=sub(D.node_groups['P0 · 扫掠与分叉'],3,y,'geo')
            for k in range(1,5):link(a,k,b,k)
        else:
            b=sub(single,3,y,'geo')
        if i:val(b,len(args)+1,obj)
        else:link(a,len(args)+1,b,len(args)+1)
        b.label=str(i)+' · '+profiles[i]
        link(split,j,b,0);link(b,0,join,0)
    link(join,0,z,0)
    return multi

def generator(tag):
    b=tag=='B'
    multi=dispatch(tag)
    extra=[('i','显示层级',dict(min_value=1,max_value=3,default_value=3,force_non_field=True)),('f','跟随',dict(min_value=0.,max_value=2.,default_value=1.,force_non_field=True))] if b else []
    top,a,z=group(tag+' · 发区组合',[geo,('b','局部并集',dict(default_value=False,force_non_field=True)),('m','发色'),*extra,custom],[surface],8 if b else 5)
    top.is_modifier=True
    prev=a
    if b:
        guide=sub(guides,1,0,'data');link(a,0,guide,0)
        prev=sub(D.node_groups['P0 · 发块层级'],2,0,'rule')
        link(guide,0,prev,0);link(a,3,prev,1)
    part=sub(D.node_groups['拼合 · 选出蓝色标记'],3 if b else 1,0,'rule')
    link(prev,0,part,0);link(a,1,part,1)
    join=sub(D.node_groups['拼合 · 仅融合相交束'],6 if b else 3,0,'rule')
    for i in range(2):
        pipe=sub(multi,5 if b else 2,-i*365,'geo')
        pipe.label=['独立发束','标记闭合束'][i]
        if b:
            samp=sub(base,4,-i*365,'data')
            link(part,i,samp,0);link(guide,1,samp,1);link(guide,2,samp,2);link(a,4,samp,3)
            for j in range(5):link(samp,j,pipe,j)
        else:link(part,i,pipe,0)
        link(a,'自定义截面',pipe,'自定义截面')
        link(pipe,0,join,i)
    end=sub(D.node_groups['发束 · 平滑与材质'],7 if b else 4,0,'surf')
    link(join,0,end,0);link(a,2,end,1);link(end,0,z,0)
    return top
gens={k:generator(k) for k in 'AB'}
print('graphs ready')

def classify(style,label):
    if style=='Chen':
        if label in {'后脑汇流','扎点','束口','冠顶','颈侧'}:return None
        if label in {'尾束','尾翼','绕丝','回卷细束','尾端翻片','掠尾','束根'}:return '双马尾'
    else:
        if label in {'羽饰','羽下绒','侧绒','耳饰底层'}:return None
        if label in {'后发','长层','外层','外缘','收束','后层分梢','垂丝','侧卷','侧分梢','耳后细束','鬓发','鬓发细丝'}:return '长发束'
    return '前刘海'

regions={
    'Chen':{0,33,34,37,38,39,40,42,43,44,45,46,47},
    'Pelica':{18,19,22,23,24,25,29,30,36,37,38,39,41,42,55,56,59,60,61,62,64,65,68,69,71,72,73,74,76,77,78,79,*range(81,103)}-{83,84},
}
with D.libraries.load(str(study),link=False) as (fr,to):
    to.meshes=['03 · Chen','05 · Pelica']

def source_part(style,study_mesh):
    ref=D.objects[style+' · REF | 原始发型']
    me=ref.data.copy(); me.name=style+' · 原网格发域'
    assert len(me.polygons)==len(study_mesh.polygons)
    assert all(p.vertices[:]==q.vertices[:] for p,q in zip(me.polygons,study_mesh.polygons))
    ranks=[v.value for v in study_mesh.attributes['连通块序号'].data]
    pick=regions[style]
    # Retain the original split normals in loop order even after extraction.
    normals=[tuple(n.vector) for n in me.corner_normals]
    bm=bmesh.new();bm.from_mesh(me)
    layer=bm.faces.layers.int.new('连通块序号')
    loops=bm.loops.layers.int.new('orig_loop')
    for p in bm.faces:
        p[layer]=ranks[p.index]
        for l,li in zip(p.loops,me.polygons[p.index].loop_indices):l[loops]=li
    bmesh.ops.delete(bm,geom=[p for p in bm.faces if p[layer] not in pick],context='FACES')
    bm.to_mesh(me);bm.free()
    ids=[i.value for i in me.attributes['orig_loop'].data]
    me.attributes.remove(me.attributes['orig_loop'])
    me.normals_split_custom_set([normals[i] for i in ids]);me.update()
    assert len(me.polygons)==sum(r in pick for r in ranks)
    assert set(v.value for v in me.attributes['连通块序号'].data)==pick
    print(style,'source',len(me.polygons))
    return me

def socket(m,key):
    return getattr(m.properties.inputs,m.node_group.interface.items_tree[key].identifier)
def geometry(o):
    dg=C.evaluated_depsgraph_get()
    g=o.evaluated_get(dg).evaluated_geometry()
    me=g.mesh
    assert me and len(me.vertices),o.name
    return [tuple(v.co) for v in me.vertices],len(me.polygons),len(me.loop_triangles)
def merge(paths,name,box,master,rest):
    tag='B' if master else 'A'
    loc=paths[0].location.copy()
    by_id={};entries=[]
    for o in paths:
        assert (o.location-loc).length<1.e-6
        m=o.modifiers[0]
        count=socket(m,'每束采样').value
        orig=socket(m,'截面网格').value.name.split(' | ')[1]
        profile=next(i for i,v in profiles.items() if v==orig)
        for i,s in enumerate(o.data.curves):
            preset=o.data.attributes['截型'].data[i].value if master else 0
            flow_id=o.data.attributes['流向编号'].data[i].value if master else None
            if master:by_id[flow_id]=0
            entries.append((o,i,count,preset or profile,flow_id,False))
    for j,k in enumerate(sorted(by_id)):
        by_id[k]=j
        entries.append((master,k,0,0,k,True))
    d=D.hair_curves.new(name)
    d.add_curves([o.data.curves[i].points_length for o,i,*_ in entries])
    d.set_types(type='BEZIER')
    types=[(a.name,a.data_type,a.domain) for a in paths[0].data.attributes]
    extra=[('截型','INT','CURVE'),('采样数','INT','CURVE')]
    baseline={'原位点':'position','原位左':'handle_left','原位右':'handle_right'}
    if master:extra+=[('控制线','BOOLEAN','CURVE')]+[(k,'FLOAT_VECTOR','POINT') for k in baseline]
    for key,typ,dom in types+extra:
        if key not in d.attributes:d.attributes.new(key,typ,dom)
    cursor=0
    for j,(o,i,count,pid,flow_id,ctrl) in enumerate(entries):
        seg=o.data.curves[i]
        first=seg.first_point_index;n=seg.points_length
        for key,typ,dom in types:
            if key=='curve_type':continue
            prop={'FLOAT_VECTOR':'vector','FLOAT_COLOR':'color'}.get(typ,'value')
            src=o.data.attributes[key].data;dst=d.attributes[key].data
            for old,new in ([(i,j)] if dom=='CURVE' else zip(range(first,first+n),range(cursor,cursor+n))):
                setattr(dst[new],prop,getattr(src[old],prop))
        d.attributes['截型'].data[j].value=pid
        d.attributes['采样数'].data[j].value=count
        if master:
            d.attributes['流向编号'].data[j].value=by_id[flow_id]
            d.attributes['控制线'].data[j].value=ctrl
            if ctrl:
                for key,k in baseline.items():
                    for a in range(n):d.attributes[key].data[cursor+a].vector=rest.data.attributes[k].data[first+a].vector
        cursor+=n
    # Start edit mode with the regional flow guides selected, including handles.
    if master:
        for key in ('.selection','.selection_handle_left','.selection_handle_right'):
            d.attributes.new(key,'BOOLEAN','POINT')
            for j,spline in enumerate(d.curves):
                ctrl=d.attributes['控制线'].data[j].value
                for x in range(spline.first_point_index,spline.first_point_index+spline.points_length):
                    d.attributes[key].data[x].value=ctrl
    d.attributes.active=d.attributes['束控色']
    hair=paths[0].data.materials[0];d.materials.append(hair)
    ob=D.objects.new(name,d);box.objects.link(ob);ob.location=loc
    if master:ob['流向顺序']=' / '.join(['刘海','+X 侧','−X 侧','+X 长发','−X 长发','后脑'][k] for k in sorted(by_id))
    m=ob.modifiers.new(tag+' · 发区组合','NODES');m.node_group=gens[tag]
    ob.color=(.98,.39,.16,1) if name.endswith('前刘海') else (.085,.58,.62,1)
    socket(m,'自定义截面').value=D.objects['截面 | 扁楔']
    socket(m,'发色').value=hair
    socket(m,'局部并集').value=any(socket(o.modifiers[0],'局部并集').value for o in paths)
    ob.update_tag()
    return ob

def check(ob,paths):
    old=[geometry(o) for o in paths]
    xyz=[p for coords,_,_ in old for p in coords]
    verts,faces,tris=geometry(ob)
    print(ob.name,len(ob.data.curves),'splines',len(verts),len(xyz),'v',faces,sum(j for _,j,_ in old),'f',tris,'tris')
    assert (len(verts),faces,tris)==(len(xyz),sum(j for _,j,_ in old),sum(k for _,_,k in old))
    tree=KDTree(len(verts))
    for i,p in enumerate(verts):tree.insert(p,i)
    tree.balance()
    err=max(tree.find(p)[2] for p in xyz)
    print('max error m',err)
    assert err<1.e-6
    # The two meshes must also match with duplicate counts.
    assert sorted(verts)==sorted(xyz)

for style,study_mesh in zip(('Chen','Pelica'),to.meshes):
    src=source_part(style,study_mesh)
    D.meshes.remove(study_mesh)
    for tag in 'AB':
        prefix=style+' · '+tag+' | '
        cap=D.objects[prefix+'内衬']
        box=cap.users_collection[0]
        ref=D.objects[prefix+'脸模']
        ob=D.objects.new(prefix+('普通头发' if style=='Chen' else '鬓底与耳羽')+' · 原网格',src.copy() if tag=='B' else src)
        box.objects.link(ob);ob.location=ref.location;ob.color=(.53,.58,.74,1)
        old=[o for o in box.objects if o.type=='CURVES']
        master=D.objects.get(prefix+'流向编辑');rest=D.objects.get(prefix+'基线')
        batches={}
        for o in old:
            label=o.name.split(' | ')[1].split(' · ')[0]
            part=classify(style,label)
            if part:batches.setdefault(part,[]).append(o)
        assert len(batches)==2
        new={}
        for part,paths in batches.items():
            new[part]=merge(paths,prefix+part,box,master,rest)
            C.view_layer.update()
            check(new[part],paths)
        if master:
            owner=new['前刘海']
            for key,inp,lo,hi in [('显示层级','显示层级',1,3),('流向跟随','跟随',0.,2.)]:
                owner[key]=master[key];owner.id_properties_ui(key).update(min=lo,max=hi,default=master[key])
                for o in new.values():
                    drv=socket(o.modifiers[0],inp).driver_add('value').driver
                    drv.type='AVERAGE'
                    v=drv.variables.new();v.name='value';v.type='SINGLE_PROP'
                    v.targets[0].id=owner;v.targets[0].data_path='["'+key+'"]'
            controls=master.users_collection[0]
            old.extend([master,rest])
        for o in old+[cap]:
            data=o.data
            D.objects.remove(o,do_unlink=True)
            if not data.users:
                (D.hair_curves if isinstance(data,bpy.types.Curves) else D.meshes).remove(data)
        if tag=='B':D.collections.remove(controls)
        C.view_layer.update()

for o in C.selected_objects:o.select_set(False)
active=D.objects['Chen · B | 双马尾'];active.select_set(True);C.view_layer.objects.active=active
readme=D.texts['README · A B']
readme.clear()
readme.write("""Pelica / Chen     REF · A · B
每组两个曲线物体。前刘海含短侧发，双马尾或长发束含两侧长束。Tab 进入编辑，悬停后按 L 选单束。
陈的普通头发和佩丽卡的鬓底与耳羽取自原始网格，可单独隐藏。移除了程序化内衬。原始脸模与参考网格仅供本地研究。
曲线域「截型」0 修改器自定义截面、1 扁楔、2 偏脊、5 弧片、6 发丝，B 还支持 3 薄带、4 双梢。采样数至少 8。
手柄与束控色控制宽度和厚度。蓝色通道只标记需并集的闭合束。截面在 04 集合。
B 版前刘海物体的自定义属性统一控制显示层级 1–3 和流向跟随 0–2。
B 初次 Tab 编辑时已预选发区末尾的主流线，控制线为真，不出网格。顺序见物体自定义属性「流向顺序」，流向编号从 0 开始。
编辑主流线的控制点以联动发束。勿删改主流线顺序或原位点、原位左、原位右。复制普通束时保留控制线为假。
B 逐束可改层级、随动、分梢起点、开叉量和梢差，逐点可改拱高、脊偏。详见 hair/workflow/README.md。
""")
assert len([o for o in D.objects if o.type=='CURVES'])==8
assert all(l.is_valid for g in D.node_groups for l in g.links)
assert not out.exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
