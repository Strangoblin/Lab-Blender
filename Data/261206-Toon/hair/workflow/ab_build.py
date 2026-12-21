"""Blender 5.2. Run from hair/reference/ToonHair-Prototype.blend. See hair/workflow/README.md."""
import bpy,sys,math,runpy
import numpy as np
from mathutils import Vector,Quaternion
from pathlib import Path
from math import sin,cos,pi
here=Path(__file__).parent
root=here.parents[1]
out=Path(sys.argv[-1]).resolve()
if not bpy.app.background or bpy.data.is_dirty:
    raise RuntimeError('Build in a fresh Blender background process only')
assert Path(bpy.data.filepath).resolve()==here.parent/'reference'/'ToonHair-Prototype.blend'
assert out.suffix=='.blend' and not out.exists()
D=bpy.data;C=bpy.context
orig=D.node_groups['ToonHair · 曲线发型']
# Hold a private, unchanged copy of the original modifier and all its dependencies.
A=orig.copy();A.name='A · 原版曲线发型'
A.use_fake_user=True
S=bpy.context.scene
S.name='ToonHair · Pelica + Chen'
for o in list(S.objects):
    D.objects.remove(o,do_unlink=True)
for c in list(D.collections):D.collections.remove(c)
for t in list(D.texts):D.texts.remove(t)
D.node_groups.remove(orig)

def col(name,parent=None):
    c=D.collections.new(name);(parent if parent else S.collection).children.link(c);return c
def obj(key,data,c):
    o=D.objects.new(key,data);c.objects.link(o);return o
def mesh(key,vs,fs,c,edges=[]):
    m=D.meshes.new(key);m.from_pydata(vs,edges,fs);m.update()
    return obj(key,m,c)
def mat(n,c):
    m=D.materials.new(n);m.diffuse_color=(*c,1);return m
hair=mat('银灰 · 统一对照',(.48,.556,.684))
face=mat('瓷 · 基准',(.76,.545,.43))
lash=mat('眉睫',(.046,.033,.055))
eye=mat('虹膜',(.099,.068,.113))
light=mat('眼白',(.87,.805,.738))
txt=mat('银字',(.82,.89,.98))
mint=mat('青绿',(.39,.97,.82))
profiles=col('04 | 截面库 · 显示后顶视编辑')
labels=col('05 | 对照标记')
studio=col('06 | 正交机位')
library={}
for j,(name,pts) in enumerate({
  '偏脊':[ (1,0),(.79,.45),(.38,.72),(-.18,.86),(-.63,.63),(-.91,.29),(-1,0),(-.68,-.35),(-.04,-.52),(.5,-.4)],
  '扁楔':[(1,0),(.58,.35),(-.12,.53),(-.76,.26),(-1,0),(-.49,-.17),(.18,-.22),(.78,-.12)],
  '发丝':[(1,0),(.5,.71),(-.46,.8),(-1,0),(-.37,-.55),(.5,-.5)],
  '弧片':[(1,0),(.53,.2),(.0,.3),(-.53,.2),(-1,0),(-.5,-.07),(.08,-.1),(.7,-.06)],
  '薄带':[(-1,0),(-.68,.1),(-.22,.14),(.3,.15),(.75,.06),(1,0)],
  '双梢':[(-1,0),(-.75,0),(-.5,0),(-.25,0),(0,0),(0,0),(.25,0),(.5,0),(.75,0),(1,0)]
}.items()):
    ed=[(i,i+1) for i in range(len(pts)-1) if name!='双梢' or i!=4]
    if name not in ('薄带','双梢'):ed.append((len(pts)-1,0))
    o=mesh('截面 | '+name,[(x,y,0) for x,y in pts],[],profiles,ed)
    if name=='双梢':
        for k,typ,vals in [('翼侧','FLOAT',[-1.]*5+[1.]*5),('缝线','BOOLEAN',[i in (4,5) for i in range(10)])]:
            a=o.data.attributes.new(k,typ,'POINT')
            for it,val in zip(a.data,vals):it.value=val
    o.location=(1.1+j*.18,0,0);o.scale=(.074,)*3;o.hide_render=True;o.hide_set(True)
    library[name]=o

B=runpy.run_path(str(here/'ab_nodes.py'))['top']
def param(m,k,v):
    getattr(m.properties.inputs,m.node_group.interface.items_tree[k].identifier).value=v

def bez(name,paths,c,where):
    d=D.hair_curves.new(name)
    d.add_curves([len(p['pts']) for p in paths]);d.set_types(type='BEZIER')
    props=[('脊偏','FLOAT','POINT'),('截型','INT','CURVE'),('handle_left','FLOAT_VECTOR','POINT'),('handle_right','FLOAT_VECTOR','POINT'),('handle_type_left','INT8','POINT'),('handle_type_right','INT8','POINT'),('cyclic','BOOLEAN','CURVE'),('resolution','INT','CURVE'),('radius','FLOAT','POINT'),('tilt','FLOAT','POINT'),('横向','FLOAT_VECTOR','CURVE'),('束控色','FLOAT_COLOR','POINT'),('流向编号','INT','CURVE'),('随动','FLOAT','CURVE'),('层级','INT','CURVE'),('分梢起点','FLOAT','CURVE'),('开叉量','FLOAT','CURVE'),('梢差','FLOAT','CURVE'),('拱高','FLOAT','POINT')]
    for k,typ,dom in props:
        if k not in d.attributes:d.attributes.new(k,typ,dom)
    def at(k,i):return d.attributes[k].data[i]
    j=0
    for i,p in enumerate(paths):
        for k,v in [('resolution',12),('流向编号',p['flow']),('层级',p['layer']),('随动',p['weight']),('分梢起点',p['fork'][0]),('开叉量',p['fork'][1]),('梢差',p['fork'][2]*.001)]:at(k,i).value=v
        at('横向',i).vector=p['axis']
        at('截型',i).value=p.get('preset',0)
        ps=[Vector(q[:3])*.001 for q in p['pts']]
        for h,(pt,q) in enumerate(zip(ps,p['pts'])):
            a=ps[max(0,h-1)];b=ps[min(len(ps)-1,h+1)]
            l=(pt-a).length or (b-pt).length
            r=(b-pt).length or (pt-a).length
            width=q[3]*.001
            mult=max(.51,min(1.49,width/(.32*(l+r))))
            arm=(b-a).normalized()*(width/mult)
            at('position',j).vector=pt
            at('handle_left',j).vector=pt-arm*l/(l+r)
            at('handle_right',j).vector=pt+arm*r/(l+r)
            at('handle_type_left',j).value=3;at('handle_type_right',j).value=3
            at('radius',j).value=1
            at('tilt',j).value=math.radians(q[4] if len(q)>4 else 0)
            at('束控色',j).color=(mult-.5,q[5] if len(q)>5 else p['flat'],p['union'],1)
            at('脊偏',j).value=0 if p['fork'][2] or p.get('preset')==4 else .155*math.sin((h/(len(ps)-1)*1.52+i*.47)*pi)
            at('拱高',j).value=(q[6] if len(q)>6 else p['arch']*(.45+.65*math.sin(pi*h/(len(ps)-1))))
            j+=1
    if ' · A | ' in name:
        for k in ('层级','流向编号','随动','分梢起点','开叉量','梢差','脊偏','拱高','截型'):
            d.attributes.remove(d.attributes[k])
    d.attributes.active=d.attributes['束控色']
    o=obj(name,d,c);o.location=where
    return o

def text(x,z,string,sz,color):
    c=D.curves.new('type','FONT');c.body=string;c.size=sz;c.align_x='CENTER';c.align_y='CENTER'
    c.materials.append(color)
    o=obj(string,c,labels);o.location=(x,-.64,z);o.rotation_euler.x=pi/2;o.hide_select=True

# Isolate the two local base meshes, without materials or rig modifiers.
src=root.parents[2]/'Samples'/'终末地.blend'
assert src.exists(),src
keys=['S_actor_'+n+'_'+part+'_01_lod0' for n in ['pelica','chen'] for part in ['hair','face']]
with D.libraries.load(str(src),link=False) as (fr,to):

    to.meshes=[next(i for i in fr.meshes if i.startswith(k)) for k in keys]
refs={}
for k,me in zip(keys,to.meshes):
    assert me is not None,k
    data=me.copy()

    data.name='参考 | '+k
    slots=[m.name if m else '' for m in data.materials]
    indices=[p.material_index for p in data.polygons]
    data.materials.clear()
    for name in slots:
        data.materials.append(hair if 'hair' in k else eye if 'iris' in name.lower() else lash if 'brow' in name.lower() else face)
    for p,ix in zip(data.polygons,indices):p.material_index=ix
    if 'chen_face' in k:
        # The base iris island is offset in the unposed source mesh. Re-seat the
        # island on the face copy, identically across all three columns.
        for idx in {i for p in data.polygons if p.material_index==2 for i in p.vertices}:
            data.vertices[idx].co+=Vector((-.013,.026,.040))
        data.update()
    refs[k]=data


def shell(style,name,c,where):
    # Refit the existing independent inner shell to the two head envelopes.
    n=72;rows=22
    pel=style=='Pelica'
    top=130 if pel else 139
    base=37 if pel else 44
    depth=top-base
    vs=[(0,.008,top*.001)];fs=[]
    for j in range(1,rows+1):
        t=j/rows
        for i in range(n):
            a=2*pi*i/n
            end=1.98+.63*sin(a) if pel else 1.79+.85*sin(a)+.42*cos(a)**2
            v=t*end
            rear=max(0,sin(a))
            front=max(0,-sin(a))
            rad=sin(v)
            ripple=0 if pel else (.65*sin(v*23+6*abs(cos(a)))+.5*cos(7*a))*rear*rad
            x=((87 if pel else 99)*rad+ripple)*cos(a)
            y=8+((100 if pel else 105)*rad+ripple)*sin(a)+t*t*rear*8
            z=base+depth*cos(v)-(15 if pel else 28)*t**3*rear+10*t**4*front
            vs.append((x*.001,y*.001,z*.001))
            r=(j-1)*n+i+1;u=(j-1)*n+(i+1)%n+1
            fs.append((0,r,u) if j==1 else (r-n,r,u,u-n))
    o=mesh(name,vs,fs,c);o.location=where;o.data.materials.append(hair)
    for p in o.data.polygons:p.use_smooth=True
    return o

def flowpaths(style):
    pel=style=='Pelica'
    top=134 if pel else 143
    ps=[[(0,-52,125,7),(0,-97,64,24),(0,-102,-12,4)]]
    for s in (1,-1):
        ps.append([(8*s,-37,131,8),(80*s,-47,53,31),(92*s,-38,-35,5)])
    for s in (1,-1):
        ps.append([(9*s,4,132,6),(85*s,55,44,32),(96*s,73,-145,36),(88*s,95,-266,6)] if pel else [(71*s,98,16,5),(75*s,135,-140,46),(126*s,208,-323,54),(157*s,312,-460,42),(129*s,250,-577,6)])
    ps.append([(0,14,top,5),(0,114,36,36),(0,123,-146,29),(0,105,-272,3)] if pel else [(0,20,139,6),(0,113,55,34),(0,62,-71,4)])
    return [dict(pts=p,flow=0,axis=(1,0,0),layer=1,weight=0.,fork=(.5,.8,1.),flat=.5,arch=0,union=0) for p in ps]

styles=runpy.run_path(str(here/'ab_styles.py'))['styles']
first=None
for row,style in enumerate(['Pelica','Chen']):
    parent=col('0'+str(row+1)+' | '+style)
    pel=style=='Pelica'
    z0=.385 if pel else -.166
    basez=1.528 if pel else 1.534
    for j,tag in enumerate(('REF','A','B')):
        series=style+' · '+tag
        box=col(series+' | '+['源网格','原版','P0'][j],parent)
        x=(j-1)*.552
        where=(x,0,z0)
        text(x,z0+.19,style.upper()+'     /     '+['REFERENCE','A     BASE','B     P0'][j],.026,mint if j==2 else txt)
        for part in (['face','hair'] if not j else ['face']):
            o=obj(series+' | '+('原始发型' if part=='hair' else '脸模'),refs['S_actor_'+style.lower()+'_'+part+'_01_lod0'],box)
            o.location=(x,0,z0-basez)
            if part=='face':o.hide_select=True
        if not j:continue
        shell(style,series+' | 内衬',box,where)
        if j==2:
            guidecol=col(series+' | 流向控制 · 打开眼睛',box)
            master=bez(series+' | 流向编辑',flowpaths(style),guidecol,where)
            rest=obj(series+' | 基线',master.data.copy(),guidecol);rest.location=where
            for ob in (master,rest):
                ob.hide_set(True);ob.hide_render=True;ob.show_in_front=True;ob.display_type='WIRE'
            rest.hide_select=True
            for key,value,low,high in [('显示层级',3,1,3),('流向跟随',1.0,0.,2.)]:
                master[key]=value
                master.id_properties_ui(key).update(min=low,max=high,default=value)
        for (label,profile),paths in styles(style,j==2).items():
            o=bez(series+' | '+label+' · '+profile,paths,box,where)
            o.data.materials.append(hair)
            m=o.modifiers.new('A · 原版' if j==1 else 'B · P0','NODES')
            m.node_group=A if j==1 else B
            count=43 if label in ('尾束','尾翼','绕丝','掠尾','回卷细束') else 32 if len(paths[0]['pts'])>6 else 18 if label not in ('羽饰','后脑汇流') else 14
            param(m,'每束采样',count)
            param(m,'截面网格',library[profile])
            param(m,'发色',hair)
            if j==1:param(m,'局部并集',any(p['union'] for p in paths))
            else:
                param(m,'流向',master);param(m,'原位',rest)
                for socket,key in [('显示层级','显示层级'),('跟随','流向跟随')]:
                    identifier=m.node_group.interface.items_tree[socket].identifier
                    data=getattr(m.properties.inputs,identifier)
                    drv=data.driver_add('value').driver
                    drv.type='AVERAGE'
                    variable=drv.variables.new()
                    variable.name='value';variable.type='SINGLE_PROP'
                    variable.targets[0].id=master;variable.targets[0].data_path='["'+key+'"]'
                if not first and profile=='双梢':first=o
            o.update_tag()
C.view_layer.update()
for o in C.visible_objects:
    if o.type=='CURVES':
        ev=o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()
        assert ev.mesh and len(ev.mesh.polygons),o.name
        assert max(o.dimensions)<1.1,(o.name,o.dimensions[:])
assert first
C.view_layer.objects.active=first;first.select_set(True)
cam=obj('正面 | 参考 A B',D.cameras.new('正交'),studio)
cam.data.type='ORTHO';cam.data.ortho_scale=1.67
cam.location=(0,-4,-.094);cam.rotation_euler=(pi/2,0,0)
S.camera=cam;cam.hide_set(True)
S.world.color=(.026,.036,.056)
S.render.resolution_x=1500;S.render.resolution_y=1260;S.render.resolution_percentage=100
for scr in D.screens:
    for ar in scr.areas:
        if ar.type=='VIEW_3D':
            sp=ar.spaces.active
            sp.region_3d.view_distance=1.94;sp.region_3d.view_location=(0,0,-.092)
            sp.region_3d.view_rotation=Quaternion((.70710678,.70710678,0,0))
            sp.overlay.show_ortho_grid=False;sp.overlay.show_outline_selected=False
            sp.overlay.show_text=True;sp.shading.show_specular_highlight=False
            sp.overlay.show_outline_selected=True
S.display.shading.show_specular_highlight=False
S.display.shading.curvature_valley_factor=1.17
S.display.matcap_ssao_distance=.007
D.texts.new('README · A B').write("""Pelica / Chen     REF · A · B
左侧为终末地静态参照，中间为原版节点，右侧为 P0 节点。选中发束 Tab 编辑。按 F12 对照。
B 流向编辑对象的自定义属性控制层级 1 主形 / 2 加辅束 / 3 加游丝。打开流向编辑对象的眼睛，Tab 编辑，基线保持隐藏。
曲线域 截型 0 默认、1 扁楔、2 偏脊、3 薄带、4 双梢。\n曲线域 流向编号 0 刘海、1/2 侧区、3/4 长发、5 后脑。随动控制主流向影响量。
双梢截面有两个半片，分梢起点、开叉量、梢差按曲线编辑。点域拱高、脊偏沿程插值。双梢截面的脊偏保留为零。
灰模为本地形态研究，原始脸模和参照网格权利归各自作者。详见 hair/workflow/README.md。
""")
# Purge only unused data in this fresh candidate, including imported material dependencies.
for thing in [*D.materials,*D.images,*D.node_groups,*D.meshes]:
    if thing.use_fake_user:thing.use_fake_user=False
D.orphans_purge(do_recursive=True)
assert all(l.is_valid for g in D.node_groups for l in g.links)
assert not out.exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
