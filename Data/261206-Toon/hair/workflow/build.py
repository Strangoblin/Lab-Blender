"""Blender 5.2 LTS. Build a fresh, self-contained study. Never overwrite a file."""
import bpy, bmesh, sys
from mathutils import Vector
from pathlib import Path
from math import sin, cos, pi

root=Path(__file__).resolve().parents[2]
plant=root.parent/'261006-PCG/plants/output/PCG-Plants-Prototype.blend'
out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
if out.exists() or out.suffix!='.blend':
    raise ValueError(f'Expected a new .blend path, got {out}')
D=bpy.data
assert Path(D.filepath).resolve()==root/'ToonBody.blend'
# Snapshot only the visible head, with no rig, drivers, shaders or external files.
heads=[]
for obj in ['ToonFace · 脸','ToonFace · 后脑']:
    o=D.objects[obj]
    heads.append((obj,[tuple(o.matrix_world@v.co) for v in o.data.vertices],
                  [tuple(f.vertices) for f in o.data.polygons],[f.material_index for f in o.data.polygons]))
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.name='ToonHair · 发束实验'
def collection(name):
    c=D.collections.new(name)
    S.collection.children.link(c)
    return c
main=collection('01 · 发型 | 多束')
study=collection('02 · 单束 | 展开后显示')
source=collection('03 · 截面 | 顶视图编辑')
ref=collection('04 · 头模 | 标准女')
rig=collection('05 · 预览')
def obj(name,data,col):
    o=D.objects.new(name,data)
    col.objects.link(o)
    return o
def mesh(name,v,f,col,edges=()):
    m=D.meshes.new(name)
    m.from_pydata(v,edges,f)
    m.update()
    return obj(name,m,col)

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
def mathop(op,x,y,label='',b=None,c=None):
    n=node('ShaderNodeMath',x,y,label,operation=op)
    if b is not None:val(n,1,b)
    if c is not None:val(n,2,c)
    return n
def vec(op,x,y,label=''):
    return node('ShaderNodeVectorMath',x,y,label,operation=op)
def capture(x,y,items):
    n=node('CaptureAttribute',x,y,domain='POINT')
    for typ,name,a,i in items:
        n.capture_items.new(typ,name)
        link(a,i,n,name)
    return n

with D.libraries.load(str(plant),link=False) as (src,dst):
    dst.node_groups=['曲线 · 手柄半径提取']
original=dst.node_groups[0]
handles=original.copy()
handles.name='发束 · 左右手柄间距'
handles.use_fake_user=False
original.use_fake_user=False
for n in handles.nodes:n.select=False
geo=('g','曲线')
cut=('g','轮廓')
surface=('g','网格')
res=('i','每束采样',dict(default_value=40,min_value=6,max_value=160,description='沿每根引导线等距采样的环数',force_non_field=True))
control='束控色'
dims,a,z=group('发束 · 手柄与点色',[geo],[geo,('f','半宽'),('f','压缩量')],6)
h=sub(handles,1,0,'data')
link(a,0,h,'Curve')
col=named(control,'FLOAT_COLOR',0,-285)
rgb=node('FunctionNodeSeparateColor',1,-335,'R 宽度 · G 扁平度')
link(col,'Attribute',rgb,'Color')
mult=mathop('MULTIPLY_ADD',2,-250,'R 0.5 → 原宽',.5,.25)
link(rgb,'Red',mult,0)
w=mathop('MULTIPLY',3,-135,'半宽')
link(h,'Radius',w,0)
link(mult,0,w,1)
safe=mathop('MAXIMUM',4,-155,'尖端保护 · 0.15 mm',.00015)
link(w,0,safe,0)
flat=mathop('MULTIPLY',3,-535,'G 1 → 保留 14% 厚度',-.86)
link(rgb,'Green',flat,0)
cap=capture(5,0,[('FLOAT','半宽',safe,0),('FLOAT','压缩量',flat,0)])
link(h,'Curve',cap,'Geometry')
for k in range(3):link(cap,k+int(k>0),z,k)

orient,a,z=group('发束 · 横向缺失时补轴',[('v','横向'),('v','切线')],[('v','有效横向')],6)
def cross_length(x,y,axis):
    cross=vec('CROSS_PRODUCT',x,y)
    link(a,1,cross,0)
    if axis:val(cross,1,axis)
    else:link(a,0,cross,1)
    length=vec('LENGTH',x+1,y)
    link(cross,0,length,0)
    near=node('FunctionNodeCompare',x+2,y,'平行或为空',data_type='FLOAT',operation='LESS_THAN')
    link(length,'Value',near,'A')
    val(near,'B',.001)
    return near
bad=cross_length(1,-135,None)
noX=cross_length(1,-455,(1,0,0))
fallback=node('Switch',4,-470,'默认 X · 水平时 Y',input_type='VECTOR')
link(noX,0,fallback,'Switch')
val(fallback,'False',(1,0,0))
val(fallback,'True',(0,1,0))
pick=node('Switch',5,0,'优先使用曲线横向',input_type='VECTOR')
link(bad,0,pick,'Switch')
link(a,0,pick,'False')
link(fallback,0,pick,'True')
link(pick,0,z,0)

frame,a,z=group('发束 · 稳定横轴',[geo],[geo,('v','中心'),('v','宽轴')],5)
axis=named('横向','FLOAT_VECTOR',-1,-255)
tan=node('InputTangent',-1,-540)
valid=sub(orient,0,-235,'rule')
link(axis,0,valid,0)
link(tan,0,valid,1)
up=vec('CROSS_PRODUCT',1,-235,'法向')
link(tan,0,up,0)
link(valid,0,up,1)
side=vec('CROSS_PRODUCT',2,-235,'正交化')
link(up,0,side,0)
link(tan,0,side,1)
unit=vec('NORMALIZE',3,-290)
link(side,0,unit,0)
free=node('SetCurveNormal',3,0,'沿发束定向')
val(free,'Mode','Free')
link(a,0,free,0)
link(unit,0,free,'Normal')
center=node('InputPosition',3,-540)
normal=node('InputNormal',3,-735)
cap=capture(4,0,[('VECTOR','中心',center,0),('VECTOR','宽轴',normal,0)])
link(free,0,cap,0)
for k in range(3):link(cap,k+int(k>0),z,k)

flatten,a,z=group('发束 · 仅压缩厚轴',[surface,('v','中心'),('v','宽轴'),('f','压缩量')],[surface],6)
pos=node('InputPosition',0,-360)
delta=vec('SUBTRACT',1,-180,'截面偏移')
link(pos,0,delta,0)
link(a,1,delta,1)
proj=vec('PROJECT',2,-395,'宽轴分量')
link(delta,0,proj,0)
link(a,2,proj,1)
depth=vec('SUBTRACT',3,-160,'厚轴分量')
link(delta,0,depth,0)
link(proj,0,depth,1)
scale=vec('SCALE',4,-190)
link(depth,0,scale,0)
link(a,3,scale,'Scale')
move=node('SetPosition',5,0)
link(a,0,move,0)
link(scale,0,move,'Offset')
link(move,0,z,0)

sweep,a,z=group('发束 · Curve to Mesh',[geo,cut,res],[surface],7)
read=sub(dims,1,0,'data')
link(a,0,read,0)
sample=node('ResampleCurve',2,0,'根 → 梢 · 等距采样')
link(read,0,sample,0)
link(a,2,sample,'Count')
basis=sub(frame,3,0,'data')
link(sample,0,basis,0)
ctm=node('CurveToMesh',4,0,'自定义截面 · 封口')
link(basis,0,ctm,'Curve')
link(a,1,ctm,'Profile Curve')
link(read,1,ctm,'Scale')
val(ctm,'Fill Caps',True)
compress=sub(flatten,5,0,'geo')
link(ctm,0,compress,0)
link(basis,1,compress,1)
link(basis,2,compress,2)
link(read,2,compress,3)
link(compress,0,z,0)


split,a,z=group('拼合 · 选出蓝色标记',[geo,('b','局部并集')],[('g','独立'),('g','并集')],5)
attr=named(control,'FLOAT_COLOR',0,-270)
sep=node('FunctionNodeSeparateColor',1,-265,'B · 全束标记')
link(attr,0,sep,0)
cmp=node('FunctionNodeCompare',2,-250,'B 均值 > 0.5',data_type='FLOAT',operation='GREATER_THAN')
link(sep,'Blue',cmp,'A')
val(cmp,'B',.5)
gate=node('FunctionNodeBooleanMath',3,-175,operation='AND')
link(a,1,gate,0)
link(cmp,0,gate,1)
part=node('SeparateGeometry',4,0,'按整根曲线分流',domain='CURVE')
link(a,0,part,0)
link(gate,0,part,'Selection')
link(part,'Inverted',z,0)
link(part,'Selection',z,1)

prof,a,z=group('截面 · 读取闭合边环',[('o','截面网格')],[cut],3)
info=node('ObjectInfo',1,0,'原始局部坐标',transform_space='ORIGINAL')
link(a,0,info,0)
loop=node('MeshToCurve',2,0,'单圈 · 无分叉')
link(info,'Geometry',loop,0)
link(loop,0,z,0)

join,a,z=group('拼合 · 仅融合相交束',[('g','独立'),('g','并集')],[surface],5)
boolean=node('MeshBoolean',1,-180,'精确并集 · 自相交',operation='UNION',solver='EXACT')
val(boolean,'Self Intersection',True)
link(a,1,boolean,'Mesh')
pos=node('InputPosition',1,-530)
blur=node('BlurAttribute',2,-505,'仅平顺交线',data_type='FLOAT_VECTOR')
link(pos,0,blur,'Value')
val(blur,'Iterations',2)
val(blur,'Weight',.6)
soft=node('SetPosition',3,-160,'交线顶点')
link(boolean,0,soft,0)
link(boolean,'Intersecting Edges',soft,'Selection')
link(blur,0,soft,'Position')
combine=node('JoinGeometry',4,0)
link(a,0,combine,0)
link(soft,0,combine,0)
link(combine,0,z,0)
finish,a,z=group('发束 · 平滑与材质',[surface,('m','发色')],[surface],3)
sm=node('SetShadeSmooth',1,0,domain='FACE')
link(a,0,sm,0)
setmat=node('SetMaterial',2,0)
link(sm,0,setmat,0)
link(a,1,setmat,'Material')
link(setmat,0,z,0)
top,a,z=group('ToonHair · 曲线发型',[geo,('o','截面网格',dict(description='局部 XY 平面的单圈网格，X 为宽轴')),res,('b','局部并集',dict(default_value=True,force_non_field=True,description='仅对束控色 B 均值大于 0.5 的发束求并集')),('m','发色')],[surface],5)
top.is_modifier=True
select=sub(split,1,0,'rule')
link(a,0,select,0)
link(a,3,select,1)
contour=sub(prof,1,-305,'data')
link(a,1,contour,0)
merge=sub(join,3,0,'rule')
for k in range(2):
    gen=sub(sweep,2,-k*305,'geo')
    gen.label=['独立束 · 扫掠','标记束 · 扫掠'][k]
    link(select,k,gen,0)
    link(contour,0,gen,1)
    link(a,2,gen,2)
    link(gen,0,merge,k)
polish=sub(finish,4,0,'surf')
link(merge,0,polish,0)
link(a,4,polish,1)
link(polish,0,z,0)

def material(name,col,rough=.45):
    m=D.materials.new(name)
    m.diffuse_color=(*col,1)
    bs=m.node_tree.nodes.get('Principled BSDF') if m.node_tree else None
    if not bs:
        m.use_nodes=True
        bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(*col,1)
    bs.inputs['Roughness'].default_value=rough
    return m
hair=material('藕紫 · 主发',(.198,.124,.278),.36)
# XY perimeter. One soft ridge, offset from centre, narrower inside.
points=[(1,0),(.88,.36),(.58,.63),(.18,.83),(-.13,.87),(-.48,.73),(-.8,.46),(-.96,.2),(-1,0),(-.76,-.31),(-.37,-.48),(.08,-.52),(.51,-.43),(.85,-.24)]
N=len(points)
profile=mesh('截面 · 偏脊叶形',[(x,y,0) for x,y in points],[],source,[(i,(i+1)%N) for i in range(N)])
profile.location=(.31,0,1.50)
profile.scale=(.06,)*3
profile.hide_render=True
profile.hide_set(True)
def guide(name,col,paths,mat,union):
    d=D.hair_curves.new(name)
    d.add_curves([len(p) for p,_,_ in paths])
    d.set_types(type='BEZIER')
    for key,ty,domain in [('curve_type','INT8','CURVE'),('resolution','INT','CURVE'),('cyclic','BOOLEAN','CURVE'),('radius','FLOAT','POINT'),('tilt','FLOAT','POINT'),('handle_left','FLOAT_VECTOR','POINT'),('handle_right','FLOAT_VECTOR','POINT'),('handle_type_left','INT8','POINT'),('handle_type_right','INT8','POINT'),('横向','FLOAT_VECTOR','CURVE'),(control,'FLOAT_COLOR','POINT')]:
        if key not in d.attributes:d.attributes.new(key,ty,domain)
    def data(k,i):return d.attributes[k].data[i]
    j=0
    for i,(path,axis,blue) in enumerate(paths):
        assert data('curve_type',i).value==2
        data('resolution',i).value=12
        data('横向',i).vector=Vector(axis).normalized()
        ps=[Vector(q[:3])*.001 for q in path]
        for t,(p,q) in enumerate(zip(ps,path)):
            tangent=(ps[min(t+1,len(ps)-1)]-ps[max(t-1,0)]).normalized()
            arm=tangent*(q[3]*.0005)
            data('position',j).vector=p
            data('handle_left',j).vector=p-arm
            data('handle_right',j).vector=p+arm
            data('handle_type_left',j).value=3
            data('handle_type_right',j).value=3
            data('radius',j).value=1
            data(control,j).color=(q[5] if len(q)>5 else .5,q[4],blue,1)
            j+=1
    d.attributes.active=d.attributes[control]
    o=obj(name,d,col)
    o.location.z=1.516
    d.materials.append(mat)
    mod=o.modifiers.new('发束 · 扫掠与拼合','NODES')
    mod.node_group=top
    for key,v in [('截面网格',profile),('局部并集',union),('发色',mat)]:
        getattr(mod.properties.inputs,top.interface.items_tree[key].identifier).value=v
    o.update_tag()
    return o
lock=guide('单束 · S 弯',study,[([(-34,0,138,19,.38),(-8,-13,79,65,.54,.63),(10,1,-4,56,.76),(3,14,-83,34,.6,.4),(34,2,-137,2,.88,.18)],(1,0,0),0)],hair,False)
lock.location.x=-.33
bpy.context.view_layer.update()
def test(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    result=ev.evaluated_geometry()
    m=result.mesh
    print(o.name,len(m.vertices),len(m.polygons))
    assert len(m.polygons)>100

test(lock)
lock.hide_set(True)
lock.hide_render=True


# Paths in mm, relative to the ToonBody head mount. Each knot is
# x, y, z, full handle span, green (flattening), optional red (width).
bangs=[
([(-19,-34,151,16,.5),(-7,-87,126,44,.48),(15,-123,84,44,.47),(24,-133,35,31,.62),(9,-128,-12,.9,.75)],(1,.1,0),1),
([(-13,-39,149,15,.54),(10,-84,129,38,.48),(39,-114,91,43,.45),(50,-119,52,30,.6),(39,-115,5,.85,.81)],(1,.26,0),1),
([(-10,-31,148,17,.5),(29,-73,134,38,.36),(62,-97,98,44,.56),(78,-94,52,31,.6),(84,-92,-13,1,.84)],(1,.52,0),0),
([(-22,-37,149,18,.45),(-33,-84,125,43,.42),(-39,-120,82,46,.46),(-31,-130,41,31,.57),(-14,-125,-3,.85,.81)],(1,-.22,0),0),
([(-26,-30,148,18,.5),(-55,-68,124,44,.45),(-70,-96,88,46,.39),(-72,-104,43,32,.57),(-61,-101,1,1.4,.72)],(1,-.55,0),0),
([(-17,-62,141,5,.5),(-22,-106,112,15,.64),(-11,-134,78,17,.58),(-4,-141,47,10,.68),(-14,-133,9,.75,.86)],(1,0,0),0),
([(-24,-58,143,5,.5),(-54,-93,113,13,.57),(-59,-117,81,16,.61),(-53,-125,48,10,.66),(-57,-119,17,1,.8)],(1,-.25,0),0)]
front=guide('ToonHair · 刘海',main,bangs,hair,True)
sidepaths=[]
for s in (-1,1):
    def mirror(points):return [(s*x,y,z,w,g) for x,y,z,w,g in points]
    sidepaths.append((mirror([(13,-27,149,16,.4),(65,-62,122,45,.29),(93,-72,65,53,.39),(97,-77,-4,45,.42),(87,-86,-67,33,.55),(70,-75,-110+s*9,2,.72)]),(.45,s,0),0))
    sidepaths.append((mirror([(26,-15,148,13,.45),(81,-39,110,41,.46),(108,-44,38,48,.44),(110,-42,-27,45,.38),(99,-51,-100,32,.51),(108,-66,-148-s*9,2,.8)]),(.21,s,0),0))
    sidepaths.append((mirror([(42,-77,121,4,.7),(72,-106,88,12,.53),(87,-105,58,16,.44),(96,-99,11,16,.55),(91,-103,-41,12,.56),(101,-102,-90,.85,.81)]),(.72,s,0),0))
sides=guide('鬓发 · 两侧',main,sidepaths,material('藤紫 · 鬓发',(.157,.092,.234),.39),False)
backpaths=[]
for i in range(13):
    ang=-.09+(pi+.18)*i/12
    x,y=cos(ang),sin(ang)
    def point(r,z,width,g,swirl):
        return (106*r*x-y*swirl-15*(1-r),-15+118*r*y+x*swirl,z,width,g)
    tip=-140+12*cos(i*2.51)-25*y
    drift=sin(i*1.83)*8
    path=[point(.07,148,11,.44,-3),point(.52,136+2*sin(i),33,.44,6),point(.92,87,46,.4,10+drift*.4),
          point(1.04,20,47,.34,6+drift),point(1.03,-54,46,.33,-4+drift),point(.92,tip+39,35,.48,-10),point(.78+.14*cos(i*2.92),tip,1.1,.75,-8-drift)]
    backpaths.append((path,(-y,x,0),0))
for i in [2,5,8,11]:
    a=-.09+(pi+.18)*(i-.48)/12
    x,y=cos(a),sin(a)
    path=[point(.65,110,5,.45,12),point(1.05,60,16,.57,19),point(1.145,4,17,.54,14),point(1.116,-53,12,.45,-5),point(1.01,-113+16*cos(i),1,.64,-19)]
    backpaths.append((path,(-y,x,0),0))
back=guide('后发 · 扇形分区',main,backpaths,material('暮紫 · 后发',(.114,.072,.18),.41),False)
# Loose outer locks rise from the crown, clear of the silhouette.
accents=[
([(-23,-26,143,9,.32),(-7,-38,167,16,.44),(20,-37,177,15,.41),(44,-26,172,10,.64),(56,-13,154,.8,.8)],(0,1,0),0),
([(-25,-33,147,5,.44),(-15,-48,160,10,.47),(5,-55,165,9,.6),(32,-52,153,.8,.71)],(0,-1,0),0)]
for s in [-1,1]:
    accents.append(([(80*s,-44,99,4,.49),(113*s,-48,46,10,.52),(122*s,-52,-28,11,.48),(118*s,-63,-86,8,.53),(128*s,-71,-113+s*9,.8,.62)],(.56,s,0),0))
tufts=guide('游丝 · 翘发',main,accents,material('雾紫 · 游丝',(.24,.155,.319),.38),False)
# A separate inner shell covers the parting without welding the locks.
def shell():
    verts=[(-.009,-.015,1.667)]
    faces=[]
    seg=72
    rings=22
    for j in range(1,rings+1):
        for i in range(seg):
            t=i*2*pi/seg
            r=j/rings
            a=r*(1.91+.78*sin(t))
            verts.append((.099*sin(a)*cos(t)-.009*(1-r)**3,-.015+.115*sin(a)*sin(t),1.535+.132*cos(a)))
            cur=1+(j-1)*seg+i
            nxt=1+(j-1)*seg+(i+1)%seg
            faces.append((0,cur,nxt) if j==1 else (cur-seg,cur,nxt,nxt-seg))
    o=mesh('内层 · 发根衬底',verts,faces,main)
    o.data.materials.append(D.materials['暮紫 · 后发'])
    for p in o.data.polygons:p.use_smooth=True
    return o
base=shell()
colors=[('瓷肤',(.85,.55,.42)),('虹膜',(.116,.048,.08)),('瞳光',(.98,.95,.94)),('眼白',(.96,.9,.86)),('睫眉',(.038,.014,.042)),('唇',(.39,.095,.09))]
mats=[material(k,v) for k,v in colors]
for name,v,f,indices in heads:
    o=mesh(name+' · 参考',v,f,ref)
    for m in mats[:max(indices)+1]:o.data.materials.append(m)
    for face,idx in zip(o.data.polygons,indices):
        face.material_index=idx
        face.use_smooth=True
    if '脸' in name:
        temp=bmesh.new()
        temp.from_mesh(o.data)
        bmesh.ops.remove_doubles(temp,verts=list(temp.verts),dist=.000001)
        temp.to_mesh(o.data)
        temp.free()
        o.data.update()
    o.hide_select=True
bpy.context.view_layer.update()
for o in [front,sides,back,tufts]:test(o)

def aim(o,location,target=(0,-.018,1.523)):
    o.location=location
    o.rotation_euler=(Vector(target)-Vector(location)).to_track_quat('-Z','Y').to_euler()
cam=obj('正交 · 发型',D.cameras.new('发型预览'),rig)
cam.data.type='ORTHO'
cam.data.ortho_scale=.406
cam.data.clip_start=.005
aim(cam,(.44,-1.1,1.62))
S.camera=cam
cam.hide_set(True)
S.world=D.worlds.new('灰紫背景')
S.world.color=(.115,.141,.204)
S.render.engine='BLENDER_WORKBENCH'
S.view_settings.view_transform='Standard'
S.render.resolution_x=1080
S.render.resolution_y=1080
S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.render.image_settings.color_depth='8'
S.render.image_settings.color_mode='RGB'
def solid(sh):
    sh.light='STUDIO'
    sh.studio_light='studio.sl'
    sh.show_specular_highlight=True
    sh.color_type='MATERIAL'
    sh.show_cavity=True
    sh.cavity_type='BOTH'
    sh.curvature_ridge_factor=.45
    sh.curvature_valley_factor=1.1
    sh.cavity_ridge_factor=.4
    sh.cavity_valley_factor=1.25
    sh.show_object_outline=False
    sh.background_type='WORLD'
solid(S.display.shading)
S.display.matcap_ssao_distance=.009
for screen in D.screens:
    for ar in screen.areas:
        sp=ar.spaces.active
        if ar.type=='VIEW_3D':
            sp.clip_start=.001
            sp.clip_end=100
            sp.region_3d.view_perspective='ORTHO'
            sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            sp.region_3d.view_location=(0,-.018,1.523)
            sp.region_3d.view_distance=.59
            sp.overlay.show_floor=False
            sp.overlay.show_axis_x=False
            sp.overlay.show_axis_y=False
            sp.overlay.show_cursor=False
            sp.overlay.show_outline_selected=True
            sp.shading.type='SOLID'
            solid(sp.shading)
        if ar.type=='PROPERTIES':
            sp.context='MODIFIER'
bpy.context.view_layer.objects.active=front
front.select_set(True)
D.workspaces['Layout'].name='Hair'
D.texts.new('README · ToonHair').write("""ToonHair  /  贝塞尔发束实验
01 选发区，Tab 编辑。手柄间距决定基础宽度，改动手柄也影响弯曲。
02 单束样件默认隐藏。显示后选中并用小键盘 . 聚焦。
03 截面是一个 XY 闭合边环。显示、聚焦、顶视编辑，保留原点在内部。
04 头模只供对位。内层衬底独立，可暂时隐藏。
束控色  /  点域线性 RGBA
R 0.5 原宽，G 0 原厚、1 压至 14%，B 整束平均 > 0.5 加入局部并集。
刘海前两束已标记，关闭修改器的局部并集可检查分离效果。
复制曲线时保留横向属性。详见 hair/workflow/README.md。
""")
assert all(not g.library for g in D.node_groups)
assert not out.exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
