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


import bpy
D=bpy.data
geo=('g','曲线')
surface=('g','网格')
v=('v','宽轴')
f=('f','半宽')
tg=('v','切向')
fac=('f','沿程')
u=('f','横坐标')
sp=('f','分离')

def mulvec(x,y,a,k,b,l,lab=''):
    n=vec('SCALE',x,y,lab)
    link(a,k,n,0)
    link(b,l,n,'Scale')
    return n
def mul(x,y,a,k,b,l,lab=''):
    n=mathop('MULTIPLY',x,y,lab)
    link(a,k,n,0)
    link(b,l,n,1)
    return n
def plus(x,y,a,k,b,l,op='ADD'):
    n=vec(op,x,y)
    link(a,k,n,0)
    link(b,l,n,1)
    return n

flow,a,z=group('P0 · 主流线偏移',[geo,('o','流向'),('o','原位'),('f','跟随')],[geo],6)
idx=named('流向编号','INT',0,-315)
param=node('SplineParameter',0,-550,'根到梢')
sam=[]
for i in range(2):
    info=node('ObjectInfo',1,-260-410*i,'编辑流向' if i==0 else '原始基线',transform_space='ORIGINAL')
    link(a,i+1,info,0)
    p=node('SampleCurve',2,-250-420*i,'按发区索引')
    link(info,'Geometry',p,'Curves')
    link(idx,0,p,'Curve Index')
    link(param,'Factor',p,'Factor')
    sam.append(p)
delta=plus(3,-310,sam[0],'Position',sam[1],'Position','SUBTRACT')
weight=named('随动','FLOAT',2,-1060)
amt=mul(3,-760,a,3,weight,0)
dv=mulvec(4,-285,delta,0,amt,0,'相对位移')
mv=node('SetPosition',5,0)
link(a,0,mv,0)
link(dv,0,mv,'Offset')
link(mv,0,z,0)

# Rank is per spline. Detail levels can be muted without deleting paths.
level,a,z=group('P0 · 发块层级',[geo,('i','显示层级')],[geo],3)
rank=named('层级','INT',0,-255)
cmp=node('FunctionNodeCompare',1,-195,'主形 1 / 辅束 2 / 游丝 3',data_type='INT',operation='GREATER_THAN')
link(rank,0,cmp,'A')
link(a,1,cmp,'B')
delete=node('DeleteGeometry',2,0,'整束筛选',domain='CURVE')
link(a,0,delete,0)
link(cmp,0,delete,'Selection')
link(delete,0,z,0)

# Base profile is editable. The split profile has two rails sharing a centreline.
profile,a,z=group('P0 · 截面与横坐标',[('o','轮廓')],[geo],4)
info=node('ObjectInfo',1,0,transform_space='ORIGINAL')
link(a,0,info,0)
pos=node('InputPosition',0,-320)
sep=node('ShaderNodeSeparateXYZ',1,-435)
link(pos,0,sep,0)
p=node('StoreNamedAttribute',2,0,'归一化横坐标',data_type='FLOAT',domain='POINT')
val(p,'Name','截面X')
link(info,'Geometry',p,0)
link(sep,0,p,'Value')
mc=node('MeshToCurve',3,0,'闭合或开放')
link(p,0,mc,0)
link(mc,0,z,0)

arch,a,z=group('P0 · 脊线与弧度',[u,f,v,tg,sp],[('v','弓高偏移')],8)
sq=mul(1,-100,a,0,a,0)
inv=mathop('SUBTRACT',2,-100,'中轴抬高')
val(inv,0,1.0)
link(sq,0,inv,1)
attr=named('拱高','FLOAT',1,-385)
strength=mul(3,-160,inv,0,attr,0,'截面弓高')
amp=mul(4,-160,strength,0,a,1)
fall=mathop('SUBTRACT',3,-485,'分梢渐平')
val(fall,0,1.)
link(a,4,fall,1)
amp2=mul(5,-205,amp,0,fall,0)
out=plus(4,-505,a,3,a,2,'CROSS_PRODUCT')
dv=mulvec(6,0,out,0,amp2,0)
skew=named('脊偏','FLOAT',2,-755)
skewx=mul(4,-875,skew,0,inv,0,'保留双缘位置')
dx=mul(5,-847,skewx,0,a,1,'脊线偏心')
slide=mulvec(6,-645,a,2,dx,0)
merge=plus(7,-25,dv,0,slide,0)
link(merge,0,z,0)

fork,a,z=group('P0 · 双梢开合',[u,f,v,tg,sp],[('v','双梢偏移')],7)
rail=named('翼侧','FLOAT',0,-335)
opening=named('开叉量','FLOAT',0,-560)
tip=mul(1,-280,rail,0,opening,0,'双梢横向落点')
dif=mathop('SUBTRACT',2,-210,'向独立梢端收束')
link(tip,0,dif,0)
link(a,0,dif,1)
xamp=mul(3,-155,dif,0,a,1)
cross=mulvec(4,-100,a,2,xamp,0)
asym=named('梢差','FLOAT',1,-600)
dif2=mul(2,-550,asym,0,rail,0,'两端长度差')
long=mulvec(4,-515,a,3,dif2,0)
off=plus(5,-110,cross,0,long,0)
move=mulvec(6,0,off,0,a,4)
link(move,0,z,0)

shape,a,z=group('P0 · 沿程截面与共根',[surface,f,v,tg,fac],[surface],8)
attr=named('分梢起点','FLOAT',0,-320)
pct=node('ShaderNodeMapRange',1,-260,'起点前保持共根',clamp=True,interpolation_type='SMOOTHSTEP')
link(a,4,pct,'Value')
link(attr,0,pct,'From Min')
val(pct,'From Max',1.)
rail=named('翼侧','FLOAT',0,-590)
ab=mathop('ABSOLUTE',1,-690)
link(rail,0,ab,0)
facnode=mul(2,-360,ab,0,pct,0,'对双翼截面生效')
limited=mathop('MULTIPLY',3,-455,'防止尖端退化',.975)
link(facnode,0,limited,0)
x=named('截面X','FLOAT',2,-705)
subs=[]
for i,gg in enumerate((arch,fork)):
    fn=sub(gg,4,-210-365*i,'geo')
    link(x,0,fn,0)
    for k in (1,2,3):link(a,k,fn,k)
    link(limited,0,fn,4)
    subs.append(fn)
offset=plus(5,-270,subs[0],0,subs[1],0)
mv=node('SetPosition',6,0)
link(a,0,mv,0)
link(offset,0,mv,'Offset')
# Merge only the coincident rail centres above the fork, no global welding.
weld=node('MergeByDistance',7,0,'缝合共根中线')
val(weld,'Distance',.000001)
link(mv,0,weld,0)
mask=named('缝线','BOOLEAN',6,-355)
link(mask,0,weld,'Selection')
link(weld,0,z,0)

res=('i','每束采样',dict(default_value=32,min_value=8,max_value=128,force_non_field=True))
drivers=[('o','流向'),('o','原位'),('f','跟随',dict(default_value=1.,min_value=0.,max_value=2.,force_non_field=True))]
base,a,z=group('P0 · 采样和流向',[geo,res,*drivers],[geo,f,('f','压缩'),tg,fac],5)
dims=sub(D.node_groups['发束 · 手柄与点色'],1,0,'data')
link(a,0,dims,0)
sample=node('ResampleCurve',2,0)
link(dims,0,sample,0)
link(a,1,sample,'Count')
driver=sub(flow,3,0,'rule')
link(sample,0,driver,0)
for k in (1,2,3):link(a,k+1,driver,k)
tan=node('InputTangent',3,-330)
spline=node('SplineParameter',3,-537)
cap=capture(4,0,[('VECTOR','切向',tan,0),('FLOAT','沿程',spline,0)])
link(driver,0,cap,0)
link(cap,0,z,0)
link(dims,1,z,1)
link(dims,2,z,2)
link(cap,'切向',z,3)
link(cap,'沿程',z,4)

surf,a,z=group('P0 · 扫掠与分叉',[geo,f,('f','压缩'),tg,fac,('o','截面网格')],[surface],5)
basis=sub(D.node_groups['发束 · 稳定横轴'],1,0,'data')
link(a,0,basis,0)
cut=sub(profile,1,-345,'data')
link(a,5,cut,0)
ctm=node('CurveToMesh',2,0,'闭环封口 · 开带留边')
link(basis,0,ctm,'Curve')
link(cut,0,ctm,'Profile Curve')
link(a,1,ctm,'Scale')
val(ctm,'Fill Caps',True)
flat=sub(D.node_groups['发束 · 仅压缩厚轴'],3,0,'geo')
link(ctm,0,flat,0)
link(basis,1,flat,1)
link(basis,2,flat,2)
link(a,2,flat,3)
form=sub(shape,4,0,'geo')
link(flat,0,form,0)
link(a,1,form,1)
link(basis,2,form,2)
link(a,3,form,3)
link(a,4,form,4)
link(form,0,z,0)



pick,a,z=group('P0 · 逐束截型',[geo,('i','编号')],[('g','余下'),('g','选中')],3)
idx=named('截型','INT',0,-244)
cmp=node('FunctionNodeCompare',1,-180,'按曲线编号分流',data_type='INT',operation='EQUAL')
link(idx,0,cmp,'A')
link(a,1,cmp,'B')
split=node('SeparateGeometry',2,0,domain='CURVE')
link(a,0,split,0)
link(cmp,0,split,'Selection')
link(split,'Inverted',z,0)
link(split,'Selection',z,1)

presets=['扁楔','偏脊','薄带','双梢']
dispatch,a,z=group('P0 · 原型和四种覆盖',[geo],[('g','默认')]+[('g',p) for p in presets],5)
previous=a
for i,p in enumerate(presets):
    branch=sub(pick,i+1,-i*211,'rule')
    branch.label=str(i+1)+' · '+p
    link(previous,0,branch,0);val(branch,1,i+1)
    link(branch,1,z,i+1)
    previous=branch
link(previous,0,z,0)

# Anonymous fields survive curve-domain separation.
multi,a,z=group('P0 · 截型与扫掠',[geo,f,('f','压缩'),tg,fac,('o','截面网格')],[surface],4)
paths=sub(dispatch,1,0,'rule')
link(a,0,paths,0)
join=node('JoinGeometry',3,0)
for i,p in enumerate(['默认']+presets):
    branch=sub(surf,2,540-i*305,'geo')
    branch.label=str(i)+' · '+p
    link(paths,i,branch,0)
    for k in range(1,5):link(a,k,branch,k)
    if i==0:link(a,5,branch,5)
    else:val(branch,5,D.objects['截面 | '+p])
    link(branch,0,join,0)
link(join,0,z,0)

pipeline,a,z=group('P0 · 分层扫掠',[geo,('o','截面网格'),res,*drivers],[surface],3)
pre=sub(base,1,0,'data')
link(a,0,pre,0)
for k,sk in enumerate([2,3,4,5]):link(a,sk,pre,k+1)
body=sub(multi,2,0,'geo')
for k in range(5):link(pre,k,body,k)
link(a,1,body,5)
link(body,0,z,0)

top,a,z=group('ToonHair · P0 分层发型',[geo,('o','截面网格'),res,('i','显示层级',dict(min_value=1,max_value=3,default_value=3,force_non_field=True,description='1 主形，2 加入辅束，3 加入游丝')),*drivers,('m','发色'),('b','局部并集',dict(default_value=False,force_non_field=True,description='仅对闭合截面使用原版 B 通道并集'))],[surface],6)
top.is_modifier=True
rank=sub(level,1,0,'rule')
link(a,0,rank,0)
link(a,3,rank,1)
part=sub(D.node_groups['拼合 · 选出蓝色标记'],2,0,'rule')
link(rank,0,part,0)
link(a,8,part,1)
join=sub(D.node_groups['拼合 · 仅融合相交束'],4,0,'rule')
for i in range(2):
    body=sub(pipeline,3,-i*360,'geo')
    body.label=['独立束与分梢','标记闭合束'][i]
    link(part,i,body,0)
    for j,k in enumerate((1,2,4,5,6)):link(a,k,body,j+1)
    link(body,0,join,i)
sm=sub(D.node_groups['发束 · 平滑与材质'],5,0,'surf')
link(join,0,sm,0)
link(a,7,sm,1)
link(sm,0,z,0)
