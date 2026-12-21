"""Build layered clearance from ToonHair-BeforeAvoidance.blend in Blender 5.2.
The file is never overwritten. Supply a fresh .blend destination after --.
"""
import bpy,sys,hashlib
from pathlib import Path
D,C=bpy.data,bpy.context
assert bpy.app.background and not D.is_dirty
assert hashlib.sha256(Path(D.filepath).read_bytes()).hexdigest()=='f3b124b3cb90d09561380c1504f7eb1fb14cb8909b7619ec78c9fbd08b47628f'
out=Path(sys.argv[-1]).resolve()
assert out.suffix=='.blend' and not out.exists()
palette={'data':(.12,.28,.50),'geo':(.13,.33,.25),'rule':(.41,.22,.09),'surf':(.43,.19,.36)}
sockets={'g':'Geometry','f':'Float','v':'Vector','i':'Int','b':'Bool','o':'Object','m':'Material'}
def group(name,ins,outs,cols):
    global G
    assert name not in D.node_groups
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
    n.location=(x*320,y*1.35)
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

geo=('g','曲线')
mesh=('g','网格')
half=('f','半宽')
axis=('v','宽轴')
tan=('v','切向')
def clone(src,key):
    assert key not in D.node_groups
    global G
    G=D.node_groups[src].copy()
    G.name=key
    return G
def integer(op,x,y,label,b=None):
    n=node('FunctionNodeIntegerMath',x,y,label,operation=op)
    if b!=None:val(n,1,b)
    return n
def compare(op,x,y,label,b=None,typ='INT'):
    n=node('FunctionNodeCompare',x,y,label,data_type=typ,operation=op)
    if b!=None:val(n,'B',b)
    return n
def boolean(x,y,title,a,b,op='AND'):
    n=node('FunctionNodeBooleanMath',x,y,title,operation=op)
    link(a,0,n,0);link(b,0,n,1)
    return n

def store(key,typ,col,y,src,field,i=0):
    n=node('StoreNamedAttribute',col,y,key,data_type=typ,domain='POINT')
    val(n,'Name',key)
    link(src,0,n,'Geometry');link(field,i,n,'Value')
    return n
def transfer(x,y,keys):
    for key in keys:link(x,key,y,key)
def vop(op,x,y,title,a,b=None,i=0,j=0):
    n=vec(op,x,y,title);link(a,i,n,0)
    if b:link(b,j,n,'Scale' if op=='SCALE' else 1)
    return n
def fop(op,x,y,title,a,b=None,i=0,j=0):
    n=mathop(op,x,y,title)
    link(a,i,n,0)
    if isinstance(b,(float,int)):val(n,1,b)
    elif b is not None:link(b,j,n,1)
    return n
def choose(typ,x,y,title,cond,no,yes,ni=0,yi=0,ci=0):
    n=node('Switch',x,y,title,input_type=typ);link(cond,ci,n,'Switch')
    for name,item,i in [('False',no,ni),('True',yes,yi)]:
        if isinstance(item,(float,int)):val(n,name,item)
        else:link(item,i,n,name)
    return n
ring='_th_ring'
normal='_th_thick'
center='_th_origin'
def ringmax(src,x,y,title):
    key=named(ring,'INT',x-1,y-250)
    n=node('FieldMinAndMax',x,y,title,data_type='FLOAT',domain='POINT')
    link(src,0,n,'Value');link(key,0,n,'Group ID')
    return n

# Record the complete ring ID before routing by profile. No reliance on vertex count.
index,a,z=group('避让 · 截面环号',[geo],[geo],3)
ix=node('InputIndex',0,-200)
inc=integer('ADD',1,-200,'零留给合纵及布尔支路',1);link(ix,0,inc,0)
save=store(ring,'INT',2,0,a,inc);link(save,0,z,0)
basis,a,z=group('避让 · 截面坐标',[mesh,('v','中心'),axis,tan],[mesh],5)
thick=vop('CROSS_PRODUCT',1,-230,'厚轴',a,a,'切向','宽轴')
unit=vop('NORMALIZE',2,-230,'单位化',thick)
middle=store(center,'FLOAT_VECTOR',2,80,a,a,'中心')
last=store(normal,'FLOAT_VECTOR',4,80,middle,unit);link(last,0,z,0)
surface=clone('发束 · 单截面扫掠','发束 · 扫掠与截面坐标')
z=G.nodes['Group Output'];z.location.x=6*320
keep=sub(basis,5,0,'data')
link(G.nodes['Group.003'],0,keep,0)
transfer(G.nodes['Group'],keep,['中心','宽轴']);link(G.nodes['Group Input'],'切向',keep,'切向')
link(keep,0,z,0)
profiles=clone('独立束 · 多截面扫掠','独立束 · 保留截面坐标')
for n in G.nodes:
    if n.type=='GROUP' and n.node_tree.name=='发束 · 单截面扫掠':n.node_tree=surface
ind=clone('独立束 · 扫掠与局部并集','独立束 · 分层扫掠与局部并集')
for key in ('Group.003','Group.005','Group.001','Group Output'):G.nodes[key].location.x+=320
pre=G.nodes['Group.002'];sweep=G.nodes['Group.003'];sweep.node_tree=profiles
tok=sub(index,3,0,'data');link(pre,0,tok,0);link(tok,0,sweep,0)
# A merged boolean surface or a shared seam must never be pulled apart.
classify,a,z=group('避让 · 固定内层与活动层',[],[('i','有效层')],6)
layer=named('避让层','INT',0,50)
joint=named('合纵组','INT',0,-220)
key=named(ring,'INT',0,-460)
mm=node('FieldMinAndMax',1,0,'合纵成员整组启停',data_type='INT',domain='POINT')
link(layer,0,mm,'Value');link(joint,0,mm,'Group ID')
isj=compare('GREATER_THAN',1,-240,'共边片',0);link(joint,0,isj,0)
active=compare('GREATER_THAN',1,-490,'独立环',0);link(key,0,active,0)
enabled=compare('GREATER_THAN',2,0,'合纵组至少一束启用',0);link(mm,'Max',enabled,0)
base=choose('INT',3,0,'共边片固定为底层',enabled,0,1)
cap=integer('MINIMUM',2,-350,'最高第三层',3);link(layer,0,cap,0)
indep=choose('INT',3,-350,'局部布尔支路旁路',active,0,cap)
kind=choose('INT',4,0,'避让层与显示层级独立',isj,indep,base);link(kind,0,z,0)
# Default frame is the outward side of the swept section. The artist may override direction.
direction,a,z=group('避让 · 局部外向',[],[('v','外向')],6)
ctr=named(center,'FLOAT_VECTOR',0,0);axisN=named(normal,'FLOAT_VECTOR',0,-240)
rad=vop('SUBTRACT',1,0,'头部局部参考点',ctr);val(rad,1,(0,0,.032))
dot=vop('DOT_PRODUCT',2,0,'判定正反侧',rad,axisN)
sign=compare('LESS_THAN',3,0,'翻转内向厚轴',0.,'FLOAT');link(dot,'Value',sign,'A')
rev=vop('SCALE',2,-240,'反向',axisN);val(rev,'Scale',-1)
ori=choose('VECTOR',4,0,'默认沿厚轴',sign,axisN,rev)
custom=named('避让方向','FLOAT_VECTOR',0,-520)
length=vop('LENGTH',1,-520,'自定方向长度',custom)
use=compare('GREATER_THAN',2,-520,'零向量回退',.00001,'FLOAT');link(length,'Value',use,'A')
unit=vop('NORMALIZE',3,-520,'自定方向单位化',custom)
chosen=choose('VECTOR',5,0,'自定方向优先',use,ori,unit);link(chosen,0,z,0)
distance=('f','最小间距')
limit=('f','最大位移')
crush=('f','压缩上限')
basearg=('g','已定层')
direct=('v','外向')
rise=('f','抬升')
cast,a,z=group('避让 · 从外侧回投',[basearg,direct,distance,limit],[rise],8)
p=node('InputPosition',1,190)
reach=fop('ADD',1,-190,'探测范围',a,a,'最大位移','最小间距')
reach=fop('ADD',2,-190,'外侧余量 1 mm',reach,.001)
vec0=vop('SCALE',3,0,'外移起点',a,reach,'外向')
start=vop('ADD',4,0,'从外侧开始',vec0,p)
back=vop('SCALE',3,-260,'向内探测',a,i='外向');val(back,'Scale',-1)
depth=fop('ADD',3,-530,'保留最小间距',reach,a,j='最小间距')
ray=node('Raycast',5,0,'已定层的首个表面',data_type='FLOAT')
link(a,'已定层',ray,'Target Geometry');link(start,0,ray,'Source Position')
link(back,0,ray,'Ray Direction');link(depth,0,ray,'Ray Length')
need=fop('SUBTRACT',6,-190,'欠缺的间距',depth,ray,j='Hit Distance')
mask=choose('FLOAT',7,0,'未命中保持原位',ray,0.,need,ci='Is Hit');link(mask,0,z,0)
smooth,a,z=group('避让 · 整环限幅与过渡',[rise,limit],[rise],8)
clamp=fop('MINIMUM',1,0,'位移预算',a,a,0,1)
peak=ringmax(clamp,2,0,'同环取最大值')
blur=node('BlurAttribute',3,0,'相邻截面平滑',data_type='FLOAT')
val(blur,'Iterations',3);link(peak,'Max',blur,'Value')
balance=fop('MULTIPLY_ADD',4,0,'保留局部峰值',blur,.67)
part=fop('MULTIPLY',3,-330,'本环贡献',peak,.33,'Max')
link(part,0,balance,2)
again=ringmax(balance,5,0,'开口截面统一位移')
w=named('避让权重','FLOAT',3,-620)
fallback=choose('FLOAT',4,-620,'无权重属性时全量',w,1.,w,ci='Exists')
bound=node('ShaderNodeClamp',5,-620,'点权重 0 至 1');link(fallback,0,bound,'Value')
gain=fop('MULTIPLY',6,0,'应用沿程权重',again,bound,'Max');link(gain,0,z,0)
press,a,z=group('避让 · 内侧厚度压缩',[direct,rise,crush],[('v','收厚')],7)
p=node('InputPosition',0,-300);ctr=named(center,'FLOAT_VECTOR',0,-500)
n=named(normal,'FLOAT_VECTOR',1,-550)
q=vop('SUBTRACT',1,-280,'相对中心',p,ctr)
thick=vop('PROJECT',2,-280,'仅厚轴分量',q,n)
side=vop('DOT_PRODUCT',3,-280,'厚度朝向',thick,a,j='外向')
inside=compare('LESS_THAN',4,-280,'只压内侧',0.,'FLOAT');link(side,'Value',inside,'A')
intensity=fop('MULTIPLY',1,0,'两毫米渐入',a,500.,'抬升');intensity.use_clamp=True
gain=fop('MULTIPLY',2,0,'压缩上限',intensity,a,j='压缩上限')
neg=fop('MULTIPLY',3,0,'沿厚轴收回',gain,-1.)
fac=choose('FLOAT',5,0,'保留外缘',inside,0.,neg)
delta=vop('SCALE',6,0,'保留宽度',thick,fac);link(delta,0,z,0)
params=[distance,limit,crush]
controls=[x[1] for x in params]
solve,a,z=group('避让 · 修正当前层',[mesh,('i','当前层'),*params],[mesh],9)
kind=sub(classify,0,-480,'data')
prev=compare('LESS_THAN',1,-300,'排除当前及后续层');link(kind,0,prev,0);link(a,'当前层',prev,1)
positive=compare('GREATER_THAN',1,-580,'跳过零层',0);link(kind,0,positive,0)
mask=boolean(2,-300,'只读已定层',prev,positive)
sel=compare('EQUAL',2,0,'仅移动本层');link(kind,0,sel,0);link(a,'当前层',sel,1)
sep=node('SeparateGeometry',3,-300,'提取已定表面',domain='FACE')
link(a,0,sep,0);link(mask,0,sep,'Selection')
orient=sub(direction,3,-570,'data')
test=sub(cast,4,-300,'rule')
link(sep,0,test,0);link(orient,0,test,1);transfer(a,test,controls[:2])
lift=sub(smooth,5,-300,'rule');link(test,0,lift,0);transfer(a,lift,['最大位移'])
move=vop('SCALE',6,-230,'保持整环形状',orient,lift)
thin=sub(press,6,-500,'geo');link(orient,0,thin,0);link(lift,0,thin,1);link(a,'压缩上限',thin,2)
offset=vop('ADD',7,-230,'整环平移及内侧压缩',move,thin)
setp=node('SetPosition',8,0,'保留原索引与拓扑')
link(a,0,setp,0);link(sel,0,setp,'Selection');link(offset,0,setp,'Offset');link(setp,0,z,0)
clean,a,z=group('避让 · 释放临时坐标',[mesh],[mesh],4)
last=a
for i,k in enumerate((ring,center,normal)):
    rm=node('RemoveAttribute',i+1,0,'移除 '+k)
    val(rm,'Name',k);link(last,0,rm,0);last=rm
link(last,0,z,0)
switcharg=('b','分层避让')
avoid,a,z=group('发束 · 分层避让',[mesh,switcharg,*params],[mesh],7)
ro=node('RepeatOutput',4,0,'累积修正后的表面')
ri=node('RepeatInput',1,0,'先中层 · 后外层');ri.pair_with_output(ro)
val(ri,'Iterations',2)
link(a,0,ri,'Geometry')
layer=integer('ADD',2,-100,'当前为第 2 或 3 层',2);link(ri,'Iteration',layer,0)
do=sub(solve,3,0,'geo');link(ri,'Geometry',do,0);link(layer,0,do,1)
transfer(a,do,controls);link(do,0,ro,'Geometry')
result=choose('GEOMETRY',5,0,'关闭时直接通过',a,a,ro,ci='分层避让')
clear=sub(clean,6,0,'surf');link(result,0,clear,0);link(clear,0,z,0)
top=clone('B · 发区组合','B · 发区组合 · 层间避让')
top.nodes['Group.003'].node_tree=ind
sids={}
for (typ,title),value,ceiling,desc in zip([switcharg,*params],[False,.00065,.005,.17],[None,.005,.02,.4],
    ['按避让层处理独立束。合纵束用作固定底层，0 层旁路。','沿局部外向测量的目标间距，不能保证全部消除穿插。','每个截面中心的抬升上限。深穿插请先修引导线。','只在内侧压缩厚轴，0 保持截面形状。']):
    s=top.interface.new_socket(name=title,in_out='INPUT',socket_type='NodeSocket'+sockets[typ])
    s.description=desc
    if ceiling:
        s.subtype='FACTOR' if typ=='f' and title=='压缩上限' else 'DISTANCE'
        s.min_value=0.;s.max_value=ceiling
    s.default_value=value;s.force_non_field=True
    sids[title]=s.identifier
avoidnode=sub(avoid,6,0,'rule')
link(top.nodes['Join Geometry'],0,avoidnode,0)
transfer(top.nodes['Group Input'],avoidnode,list(sids))
top.nodes['Group.008'].location.x=2240;top.nodes['Group Output'].location.x=2560
link(avoidnode,0,top.nodes['Group.008'],0)
for g in D.node_groups:
    for l in g.links:assert l.is_valid,(g.name,l.from_node.name,l.to_node.name)
# Keep the data flow legible even with distance parameters and profile sockets.
top.nodes['Group.004'].location.y=-460
top.nodes['Group Input'].width=215
top.is_modifier=True
def update(ob):
    ob.data.update_tag();ob.update_tag();C.view_layer.update()
def setting(ob,key,x):
    getattr(ob.modifiers[0].properties.inputs,sids[key]).value=x
def assign(ob):
    mod=ob.modifiers[0]
    settings={k:getattr(mod.properties.inputs,k).value for k in ['Socket_2','Socket_3','Socket_4','Socket_5','Socket_6']}
    mod.node_group=top
    for key,x in settings.items():getattr(mod.properties.inputs,key).value=x
    d=ob.data
    active=d.attributes.active.name
    for k,t,domain in [('避让层','INT','CURVE'),('避让权重','FLOAT','POINT'),('避让方向','FLOAT_VECTOR','CURVE')]:
        assert k not in d.attributes
        d.attributes.new(k,t,domain)
    for i,c in enumerate(d.curves):
        if d.attributes['控制线'].data[i].value:continue
        group_id=d.attributes['合纵组'].data[i].value
        profile=d.attributes['截型'].data[i].value
        d.attributes['避让层'].data[i].value=1 if group_id else 3 if profile==6 else 2
        for j in range(c.points_length):
            d.attributes['避让权重'].data[c.first_point_index+j].value=1.0
    d.attributes.active=d.attributes[active]
    setting(ob,'分层避让',ob.name.endswith('前刘海'))
    update(ob)
for ob in D.objects:
    if ob.type=='CURVES' and ' · B | ' in ob.name:assign(ob)
import numpy as np
# Reposition only the listed independent guides. Edits are local millimetres,
# with one continuous handle scale and a separate, much smaller tip offset.
def arrange(ob,plan):
    d=ob.data
    for key,(root,body,tip,width) in plan.items():
        i=int(key)
        assert not d.attributes['控制线'].data[i].value and not d.attributes['合纵组'].data[i].value
        c=d.curves[i]
        sign=1 if d.attributes['position'].data[c.first_point_index+c.points_length//2].vector.x>0 else -1
        for j in range(c.points_length):
            u=j/(c.points_length-1)
            t=min(1.,u*2.75);q=max(0.,(u-.39)/.61)
            offset=(np.array(root)*(1-t)+np.array(body)*t)*(1-q)+np.array(tip)*q
            offset[0]*=sign
            scale=1.+(width-1.)*min(1.,u*5+.65)*(1-q)
            k=c.first_point_index+j
            p=np.array(d.attributes['position'].data[k].vector)
            for name in ('position','handle_left','handle_right'):
                pt=d.attributes[name].data[k]
                pt.vector=p+offset*.001+(np.array(pt.vector)-p)*scale
    update(ob)
plans={
    'Chen': {'7': [[-4.4, -0.1, -1.7], [3.9, 5.8, -6.2], [0.5, 0.7, -0.7], 0.85], '25': [[-3.7, -0.9, -3.7], [2.7, -3.1, -7.0], [0.6, -0.7, -1.5], 0.85], '30': [[0.0, 0.0, 0.52], [0, 0, 4], [0.0, 0.0, 1.32], 0.9], '36': [[1.04, 0.0, 0.0], [8, 0, 0], [2.64, 0.0, 0.0], 0.9], '5': [[0, 0, 4], [0.0, 0.0, 1.72], [0, 0, 0], 1], '6': [[0.0, 0.0, 0.0], [0, 0, 0], [0.0, 0.0, 0.0], 0.94], '12': [[4, 5, 0], [1.72, 2.15, 0.0], [0, 0, 0], 1], '13': [[0.52, 0.0, 0.52], [4, 0, 4], [1.32, 0.0, 1.32], 0.9], '14': [[0.0, 0.0, 0.52], [0, 0, 4], [0.0, 0.0, 1.32], 0.9], '27': [[0, 0, 4], [0.0, 0.0, 1.72], [0, 0, 0], 1], '28': [[0.0, 0.0, 0.0], [0, 0, 0], [0.0, 0.0, 0.0], 0.94], '35': [[3, -2, -1], [13, -1, -4], [2, 0, 0], 0.95], '39': [[4.3, 3.2, -0.2], [-1.5, 3.5, -3.4], [-0.6, 1.4, -1.4], 0.85], '41': [[4, -10, 0], [1.72, -4.3, 0.0], [0, 0, 0], 1], '15': [[12, 0, 4], [5.16, 0.0, 1.72], [0, 0, 0], 1], '16': [[12, 0, 4], [5.16, 0.0, 1.72], [0, 0, 0], 1], '37': [[0.52, 1.3, 0.52], [4, 10, 4], [1.32, 3.3, 1.32], 0.9], '38': [[0, -5, 0], [0.0, -2.15, 0.0], [0, 0, 0], 1], '40': [[1.0, -1.8, -3.4], [-1.5, -8.9, -7.0], [-0.2, -1.3, -1.0], 0.85], '42': [[4, 5, 4], [1.72, 2.15, 1.72], [0, 0, 0], 1], '52': [[2.3, 0.7, -3.1], [3.7, -2.3, -7.0], [0.1, -0.1, -0.2], 1.0]},
    'Pelica': {'2': [[-0.52, 0.0, 0.0], [-4, 0, 0], [-1.32, 0.0, 0.0], 0.9], '3': [[0.0, -0.65, 0.0], [0, -5, 0], [0.0, -1.65, 0.0], 0.9], '13': [[2.6, 3.9, -0.0], [-1.6, 0.4, -4.0], [-0.6, 0.1, -1.4], 0.92], '11': [[-0.52, 0.65, 0.52], [-4, 5, 4], [-1.32, 1.65, 1.32], 0.9], '12': [[6.8, -8.5, 0.0], [8, -10, 0], [1.2, -1.5, 0.0], 0.94], '17': [[0.0, 0.0, 0.52], [0, 0, 4], [0.0, 0.0, 1.32], 0.9], '1': [[-0.52, 0.0, 0.52], [-4, 0, 4], [-1.32, 0.0, 1.32], 0.9], '28': [[0.1, -0.6, -2.1], [-4.8, 6.7, -2.6], [-1.5, 2.1, -0.8], 1.0], '33': [[3, -2, -1], [9, -1, 4], [2, 0, 0], 0.95], '34': [[4, -5, 0], [1.72, -2.15, 0.0], [0, 0, 0], 1], '35': [[4, -5, 0], [1.72, -2.15, 0.0], [0, 0, 0], 1]}
}
for sty,plan in plans.items():arrange(D.objects[sty+' · B | 前刘海'],plan)

arrange(D.objects['Chen · B | 前刘海'],{
    '44': [[10.8, -2.0, 9.8], [2.1, 0.9, -1.5], [0.0, 0.0, 0.0], 1.0],
    '35': [[1, -1, 2], [1, 2, 7], [0.5, 0, 0], 1.03],
    '37': [[4, -1, -1], [-3, -5, -3], [0, 0, 0], 0.87]
})
# Per-lock directions and point weights for the two existing demonstrations only.
config={
    'Chen': [{'-6': 1, '-5': 1, '-4': 1, '-3': 1, '-2': 1, '-1': 1, '0': 2, '5': 2, '6': 2, '7': 1, '8': 2, '9': 3, '10': 2, '11': 1, '12': 2, '13': 2, '14': 2, '15': 3, '16': 3, '25': 1, '26': 1, '27': 2, '28': 2, '29': 1, '30': 1, '35': 2, '36': 1, '37': 3, '38': 3, '39': 2, '40': 3, '41': 2, '42': 3, '43': 3, '44': 3, '45': 3, '46': 3, '47': 3, '48': 3, '49': 3, '50': 3, '51': 3, '52': 3}, {'5': [[0.2897, 0.378, 0.8793], [0, 0.55, 1, 1, 1, 0.3]], '6': [[-0.8004, 0.556, 0.2241], [1, 1, 1, 0.4, 0, 0]], '8': [[-0.2451, 0.2017, -0.9483], [0, 0.55, 1, 1, 0.3]], '10': [[-0.5268, -0.0933, 0.8448], [1, 1, 1, 1, 1]], '12': [[-0.1639, 0.6092, 0.7759], [1, 1, 1, 1, 1]], '13': [[0, 0, 0], [0, 0, 0, 0, 0, 0]], '14': [[0.7363, -0.2256, -0.6379], [0, 0.55, 1, 1, 1, 0.3]], '27': [[0.6643, 0.2428, 0.7069], [1, 1, 1, 0.4, 0, 0, 0, 0]], '28': [[-0.2341, 0.2144, 0.9483], [1, 1, 1, 0.4, 0, 0, 0, 0]], '35': [[-0.9173, 0.0374, 0.3966], [1, 1, 1, 1, 1, 1]], '9': [[-0.2341, 0.2144, 0.9483], [1, 1, 1, 0.4, 0]], '37': [[0.6896, 0.5819, 0.431], [1, 1, 1, 0.4, 0]], '38': [[0.5398, -0.8374, -0.0862], [1, 1, 1, 1, 1]], '40': [[0.167, 0.9785, -0.1207], [1, 1, 1, 0.4, 0]], '44': [[0, 0, 0], [0, 0, 0, 0]], '48': [[0, 0, 0], [0, 0, 0, 0]], '49': [[-0.5268, -0.0933, 0.8448], [0, 0.55, 1, 0.3]], '50': [[0.9573, 0.1295, 0.2586], [1, 1, 1, 1]], '52': [[-0.2451, 0.2017, -0.9483], [0, 0.55, 1, 0.3]]}],
    'Pelica': [{'-2': 1, '-1': 1, '0': 3, '1': 3, '2': 1, '3': 1, '4': 2, '5': 1, '6': 2, '7': 2, '8': 2, '9': 2, '10': 1, '11': 2, '12': 2, '13': 1, '14': 1, '15': 3, '16': 3, '17': 2, '18': 3, '19': 3, '20': 3, '21': 3, '22': 3, '23': 3, '28': 3, '29': 2, '30': 2, '31': 2, '32': 2, '33': 3, '34': 3, '35': 3}, {'9': [[0.6643, 0.2428, 0.7069], [1, 1, 1, 0.4, 0, 0]], '11': [[0.0355, -0.4046, 0.9138], [1, 1, 1, 1, 1, 1]], '12': [[0.8846, 0.4661, -0.0172], [0, 0.55, 1, 1, 1, 0.3]], '30': [[-0.2451, 0.2017, -0.9483], [1, 1, 1, 0.4, 0]], '16': [[0.0185, 0.5347, -0.8448], [1, 1, 1, 1, 1]], '22': [[0.9573, 0.1295, 0.2586], [1, 1, 1, 1, 1]], '28': [[-0.6262, 0.0769, -0.7759], [1, 1, 1, 0.4, 0]], '33': [[0, 0, 0], [0, 0, 0, 0, 0]]}]
}
for sty,(lay,settings) in config.items():
    ob=D.objects[sty+' · B | 前刘海']
    d=ob.data
    setting(ob,'最小间距',.0007)
    setting(ob,'最大位移',.0045)
    for key,level in lay.items():
        k=int(key)
        if k<0:continue
        d.attributes['避让层'].data[k].value=level
        c=d.curves[k]
        vec0,weights=settings.get(key,([0,0,0],[0]*c.points_length))
        d.attributes['避让方向'].data[k].vector=vec0
        assert len(weights)==c.points_length
        for j,value in enumerate(weights):d.attributes['避让权重'].data[c.first_point_index+j].value=value
    update(ob)


C.scene['刘海版本']='分层避让 1'
read=D.texts['README · ToonHair']
read.write('''
分层避让 · 先画内层并检查侧视，再加中层和外层。每层都先关避让检查走向，再开避让校正小幅相撞。
B 修改器的「分层避让」可单独开关。两件前刘海默认开，双马尾和长发束默认关。
曲线域「避让层」0 跳过、1 固定、2 读取内层、3 读取内层与修正后的中层。与显示层级分开。
合纵组统一作固定内层。整组设 0 可排除。参与局部布尔的闭合束旁路。
独立束点域「避让权重」0 锁定，1 全量。新画曲线要先指定层和权重。曲线域「避让方向」为局部向量，零值自动定向。
若中心轨迹跨过邻片，应先修控制点和手柄。超出探测范围、同层、跨物体与外部原网格碰撞需手动检查。
''')
for key in ('B · 发区组合','独立束 · 扫掠与局部并集'):
    src=D.node_groups[key]
    assert not src.users,(src.name,src.users)
    D.node_groups.remove(src)
top.name='B · 发区组合'
C.view_layer.update()
assert not out.exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
