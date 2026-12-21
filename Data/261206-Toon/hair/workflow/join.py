"""Blender 5.2. Migrate the saved BeforeJoin study into a new, standalone ToonHair."""
import bpy,sys,math
from pathlib import Path
from mathutils import Vector,Quaternion
D,C=bpy.data,bpy.context
assert bpy.app.background and not D.is_dirty
out=Path(sys.argv[-1]).resolve()
assert out.suffix=='.blend' and not out.exists()
assert '截面 | 双梢' in D.objects and 'Chen · B | 前刘海' in D.objects
RINGS=32
COLS=5
STEP=RINGS*COLS-COLS+1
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

geo=('g','曲线')
mesh=('g','网格')
half=('f','半宽')
axis=('v','宽轴')
tan=('v','切向')
def clone(src,key):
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
def switch(typ,x,y,title,condition):
    n=node('Switch',x,y,title,input_type=typ)
    link(condition,0,n,'Switch')
    return n
def boolean(x,y,title,a,b,op='AND'):
    n=node('FunctionNodeBooleanMath',x,y,title,operation=op)
    link(a,0,n,0);link(b,0,n,1)
    return n
def lookup(typ,x,y,title,src,idx,i=0):
    n=node('FieldAtIndex',x,y,title,data_type=typ,domain='POINT')
    link(src,0,n,'Value');link(idx,i,n,'Index')
    return n
def cast(src,i,x,y):
    # Blender's native exact conversion for the small integer sort keys.
    n=mathop('ADD',x,y,'整数排序键',0.)
    assert src.outputs[i].type=='INT'
    G.links.new(src.outputs[i],n.inputs[0])
    return n

# Preserve the independent profile deformation, strip out all fork fields.
arch=clone('P0 · 脊线与弧度','发束 · 脊线与弧度')
link(G.nodes['Math.003'],0,G.nodes['Vector Math.001'],'Scale')
for k in ['Math.004','Math.005']:G.nodes.remove(G.nodes[k])
G.interface.remove(G.interface.items_tree['分离'])
shape,a,z=group('发束 · 截面隆起',[mesh,half,axis,tan],[mesh],3)
x=named('截面X','FLOAT',0,-315)
b=sub(arch,1,-155,'geo')
link(x,0,b,0)
for k in [1,2,3]:link(a,k,b,k)
mv=node('SetPosition',2,0);link(a,0,mv,0);link(b,0,mv,'Offset');link(mv,0,z,0)
surf=clone('P0 · 扫掠与分叉','发束 · 单截面扫掠')
a=G.nodes['Group Input'];z=G.nodes['Group Output']
G.nodes.remove(G.nodes['Group.003'])
G.interface.remove(G.interface.items_tree['沿程'])
post=sub(shape,4,0,'geo')
link(G.nodes['Group.002'],0,post,0);link(a,1,post,1)
link(G.nodes['Group'],2,post,2);link(a,3,post,3);link(post,0,z,0)
presets={0:'自定义',1:'扁楔',2:'偏脊',3:'薄带',5:'弧片',6:'发丝'}
dispatch,a,z=group('独立束 · 截型分流',[geo],[('g',p) for p in presets.values()],6)
prev=a
for j,i in enumerate(list(presets)[1:],1):
    b=sub(D.node_groups['P0 · 逐束截型'],j,-(j-1)*205,'rule')
    b.label='%s · %s'%(i,presets[i]);val(b,1,i)
    link(prev,0,b,0);link(b,1,z,j)
    prev=b
link(prev,0,z,0)
custom=('o','自定义截面')
multi,a,z=group('独立束 · 多截面扫掠',[geo,half,('f','压缩'),tan,custom],[mesh],4)
split=sub(dispatch,1,0,'rule');link(a,0,split,0)
join=node('JoinGeometry',3,0)
for j,(i,name) in enumerate(presets.items()):
    b=sub(surf,2,700-j*285,'geo');b.label='%s · %s'%(i,name)
    link(split,j,b,0)
    for k in (1,2,3):link(a,k,b,k)
    if i:val(b,4,D.objects['截面 | '+name])
    else:link(a,4,b,4)
    link(b,0,join,0)
link(join,0,z,0)
flowargs=[('g','流向'),('g','原位'),('f','跟随')]
ind,a,z=group('独立束 · 扫掠与局部并集',[geo,*flowargs,custom,('b','局部并集')],[mesh],5)
part=sub(D.node_groups['拼合 · 选出蓝色标记'],1,0,'rule')
link(a,0,part,0);link(a,5,part,1)
union=sub(D.node_groups['拼合 · 仅融合相交束'],4,0,'rule')
for i in range(2):
    pre=sub(D.node_groups['发区 · 采样和流向'],2,-i*360,'data')
    link(part,i,pre,0)
    for k in [1,2,3]:link(a,k,pre,k)
    body=sub(multi,3,-i*360,'geo');body.label=['独立束','标记闭合束'][i]
    for k in range(4):link(pre,k,body,k)
    link(a,4,body,4);link(body,0,union,i)
link(union,0,z,0)

route,a,z=group('发区 · 按合纵组分流',[geo],[('g','独立束'),('g','合纵束')],3)
gid=named('合纵组','INT',0,-250)
check=compare('GREATER_THAN',1,-215,'正整数才参与合纵',0);link(gid,0,check,'A')
sep=node('SeparateGeometry',2,0,domain='CURVE');link(a,0,sep,0);link(check,0,sep,'Selection')
link(sep,'Inverted',z,0);link(sep,0,z,1)

order,a,z=group('合纵束 · 组内排序',[geo],[geo],4)
gid=named('合纵组','INT',0,-235);num=named('束序','INT',0,-500)
first=node('SortElements',2,0,'先按组号连续排列',domain='CURVE')
second=node('SortElements',3,0,'再按横向束序排列',domain='CURVE')
link(a,0,first,0);link(first,0,second,0);link(gid,0,second,'Group ID')
link(cast(gid,0,1,-245),0,first,'Sort Weight');link(cast(num,0,1,-525),0,second,'Sort Weight');link(second,0,z,0)
# Strips use a fixed sample count so neighbours share the same row at every length fraction.
prejoint=clone('发区 · 采样和流向','合纵束 · 等环采样与流向')
for k in ['Named Attribute','Integer Math']:G.nodes.remove(G.nodes[k])
sample=G.nodes['Resample Curve'];val(sample,'Count',RINGS);sample.label='每束 %d 环 · 邻束对齐'%RINGS

# For each half of a strip resolve the same seam address on both neighbours.
bounds,a,z=group('合纵束 · 同环邻边索引',[('i','顶点编号')],[('i','前束右缘'),('i','后束左缘'),('b','左半'),('b','外缘'),('f','影响')],6)
q=integer('MODULO',1,-205,'截面点序',COLS);link(a,0,q,0)
start=integer('SUBTRACT',2,0,'本环首点');link(a,0,start,0);link(q,0,start,1)
left=compare('LESS_THAN',2,-240,'左半',2);link(q,0,left,'A')
step=switch('INT',3,-215,'前束右缘偏移',left);val(step,'True',-STEP);val(step,'False',COLS-1)
win=integer('ADD',4,0,'缝线唯一编号');link(start,0,win,0);link(step,0,win,1)
peer=integer('ADD',5,-135,'后束左缘',STEP);link(win,0,peer,0)
diff=integer('SUBTRACT',2,-580,'距中点的点数',2);link(q,0,diff,0)
dist=integer('ABSOLUTE',3,-580,'距中点');link(diff,0,dist,0)
end=compare('EQUAL',4,-485,'仅最外侧顶点',2);link(dist,0,end,'A')
fac=mathop('MULTIPLY',4,-820,'向脊线衰减',.5)
G.links.new(dist.outputs[0],fac.inputs[0])
for i,n in enumerate([win,peer,left,end,fac]):link(n,0,z,i)

gate,a,z=group('合纵束 · 邻接与分离',[('i','前束右缘'),('i','后束左缘')],[('b','同组'),('f','分离'),('b','共缝')],5)
gid=named('合纵组','INT',0,-260)
p=lookup('INT',1,0,'前束组号',gid,a)
q=lookup('INT',1,-260,'后束组号',gid,a,1)
eq=compare('EQUAL',2,0,'相邻同组');link(p,0,eq,'A');link(q,0,eq,'B')
pos=compare('GREATER_THAN',2,-310,'排除越界',0);link(p,0,pos,'A')
ok=boolean(3,0,'可连接',eq,pos)
sep=named('分离','FLOAT',0,-650)
amt=lookup('FLOAT',1,-650,'前束控制右侧缝',sep,a)
ramp=node('ShaderNodeMapRange',2,-650,'沿控制点平滑打开',interpolation_type='SMOOTHSTEP',clamp=True)
link(amt,0,ramp,'Value')
zero=compare('LESS_EQUAL',3,-450,'零值共缝',0.,'FLOAT');link(amt,0,zero,'A')
weld=boolean(4,-295,'同组且尚未打开',ok,zero)
link(ok,0,z,0);link(ramp,0,z,1);link(weld,0,z,2)
# Move the two edges to their common midpoint. At positive separation recover the
# authored rails and inset a small fraction of the edge to guarantee a visible slit.
shrink,a,z=group('合纵束 · 裂口收边',[('f','分离')],[('v','收边量')],7)
idx=node('InputIndex',0,-245)
q=integer('MODULO',1,-270,'截面点序',COLS);link(idx,0,q,0)
origin=integer('SUBTRACT',2,-120,'本环起点');link(idx,0,origin,0);link(q,0,origin,1)
mid=integer('ADD',3,-140,'脊线',2);link(origin,0,mid,0)
pos=node('InputPosition',3,-445)
spine=lookup('FLOAT_VECTOR',4,-230,'本束脊线',pos,mid)
inward=vec('SUBTRACT',5,-115,'向内收边');link(spine,0,inward,0);link(pos,0,inward,1)
factor=mathop('MULTIPLY',5,-475,'裂口两侧各收 24%',.24);link(a,0,factor,0)
step=vec('SCALE',6,0);link(inward,0,step,0);link(factor,0,step,'Scale');link(step,0,z,0)
delta,a,z=group('合纵束 · 边界过渡',[('i','前束右缘'),('i','后束左缘'),('b','左半'),('f','影响'),('b','同组'),('f','分离')],[('v','偏移')],8)
pos=node('InputPosition',0,-375)
p=lookup('FLOAT_VECTOR',1,0,'前束边界',pos,a)
q=lookup('FLOAT_VECTOR',1,-335,'后束边界',pos,a,1)
dif=vec('SUBTRACT',2,0,'边界间距');link(q,0,dif,0);link(p,0,dif,1)
sign=node('Switch',2,-310,'各走一半',input_type='FLOAT');link(a,2,sign,'Switch')
val(sign,'True',-.5);val(sign,'False',.5)
inv=mathop('SUBTRACT',2,-600,'合拢权重');val(inv,0,1.);link(a,5,inv,1)
m=mathop('MULTIPLY',3,-345);link(sign,0,m,0);link(inv,0,m,1)
amp=mathop('MULTIPLY',4,-285);link(a,3,amp,0);link(m,0,amp,1)
move=vec('SCALE',5,0,'两侧向中线靠拢');link(dif,0,move,0);link(amp,0,move,'Scale')
inset=sub(shrink,5,-475,'geo');link(a,5,inset,0)
combine=vec('ADD',6,0,'贴合与收边');link(move,0,combine,0);link(inset,0,combine,1)
control=node('Switch',7,0,'跨组保持原形',input_type='VECTOR')
link(a,4,control,'Switch');link(combine,0,control,'True');val(control,'False',(0.,0.,0.));link(control,0,z,0)
stitch,a,z=group('合纵束 · 共边与开缝',[mesh],[mesh],7)
idx=node('InputIndex',0,-248)
bnd=sub(bounds,1,-230,'data');link(idx,0,bnd,0)
rule=sub(gate,2,-390,'rule')
for k in (0,1):link(bnd,k,rule,k)
off=sub(delta,3,-205,'geo')
for j,k in enumerate([0,1,2,4]):link(bnd,k,off,j)
link(rule,0,off,4);link(rule,1,off,5)
mv=node('SetPosition',4,0,'内缘贴合');link(a,0,mv,0);link(off,0,mv,'Offset')
mask=node('FunctionNodeBooleanMath',3,-675,'只连同组边界',operation='AND');link(bnd,3,mask,0);link(rule,2,mask,1)
key=switch('INT',4,-525,'同缝同编号',mask);link(idx,0,key,'False');link(bnd,0,key,'True')
merge=node('MergePoints',5,0,'按编号共用顶点');link(mv,0,merge,0);link(key,0,merge,'Merge ID')
flip=node('FlipFaces',6,0,'弧带正面朝外')
link(merge,0,flip,0);link(flip,0,z,0)

# One editable five-vertex cross-section, ordered from -X to +X.
old=D.objects['截面 | 双梢']
data=D.meshes.new('截面 | 合纵弧带')
data.from_pydata([(-1,0,0),(-.5,.085,0),(0,.135,0),(.5,.085,0),(1,0,0)],[(i,i+1) for i in range(4)],[])
data.update()
prof=D.objects.new(data.name,data);old.users_collection[0].objects.link(prof)
prof.matrix_world=old.matrix_world.copy();prof.hide_render=True;prof.hide_set(True)
# Keep the rail indexing stable after subdividing a profile edge in edit mode.
strip=clone(surf.name,'合纵束 · 五点弧带')
cut=G.nodes['Group.001'];cut.location=(320,-390)
ctm=G.nodes['Curve to Mesh']
resample=node('ResampleCurve',2,-435,'统一为五点弧带')
val(resample,'Count',COLS);link(cut,0,resample,0);link(resample,0,ctm,'Profile Curve')
for key in ['Curve to Mesh','Group.002','Group Output']:
    G.nodes[key].location.x+=320
next(n for n in G.nodes if n.type=='GROUP' and n.node_tree==shape).location.x+=320
joint,a,z=group('合纵束 · 连接发片',[geo,*flowargs],[mesh],5)
sort=sub(order,1,0,'rule');link(a,0,sort,0)
res=sub(prejoint,2,0,'data');link(sort,0,res,0)
for k in (1,2,3):link(a,k,res,k)
band=sub(strip,3,0,'geo');val(band,4,prof)
for k in range(4):link(res,k,band,k)
joined=sub(stitch,4,0,'geo');link(band,0,joined,0);link(joined,0,z,0)

# Keep the previous modifier interface identifiers for its drivers.
source=D.node_groups['B · 发区组合']
top=clone(source.name,'B · 发区组合 · 合纵')
a=G.nodes['Group Input'];z=G.nodes['Group Output']
guide=G.nodes['Group'];level=G.nodes['Group.001'];smooth=G.nodes['Group.008']
for n in list(G.nodes):
    if n not in (a,z,guide,level,smooth):G.nodes.remove(n)
route_node=sub(route,3,0,'rule');link(level,0,route_node,0)
assemble=node('JoinGeometry',5,0,'保留各发块拓扑')
for i,g in enumerate([ind,joint]):
    n=sub(g,4,-i*365,'geo')
    link(route_node,i,n,0)
    link(guide,1,n,1);link(guide,2,n,2);link(a,'跟随',n,3)
    if i==0:link(a,'自定义截面',n,4);link(a,'局部并集',n,5)
    link(n,0,assemble,0)
smooth.location.x=1920;z.location.x=2240;link(assemble,0,smooth,0)
print('GN ready',len(G.nodes))
# Pinning an obsolete editor tree would leave an empty Geometry Nodes editor.
for scr in D.screens:
    for ar in scr.areas:
        if ar.type=='NODE_EDITOR' and ar.spaces.active.tree_type=='GeometryNodeTree':
            ar.spaces.active.pin=False

# Millimetres: (x, y, z, full width[, tilt degrees]). Each member controls
# its own right seam. Different separation schedules across the same block.
broad=[
 (-.46,[(1,-65,111,1.4),(-5,-91,84,11),(-12,-100,56,15),(-19,-100,28,13),(-27,-94,-2,12),(-32,-89,-17,11,11)],[0,0,0,0,.48,1]),
 (-.24,[(3,-65,111,1.1),(2,-94,84,5),(-3,-103,56,6),(-9,-103,28,5),(-17,-99,-2,4),(-23,-94,-18,2,6)],[0,0,0,.16,.72,1]),
 (.02,[(5.6,-65,111,3.7),(10,-94,84,14),(9,-105,56,19),(4,-105,28,21),(-1,-100,-2,21),(-6,-96,-20,17,5)],[0,0,0,0,.34,1]),
 (.26,[(8.4,-65,111,1.2),(20,-91,84,6),(22,-103,56,7),(20,-103,28,8),(14,-100,-2,5),(7,-95,-19,1,7)],[0,0,.06,.43,.83,1]),
 (.46,[(10.1,-65,111,1.8),(26,-85,84,9),(31,-96,56,11),(32,-96,28,12),(28,-92,-2,8),(21,-86,-16,1,6)],[0]*6)]
slender=[
 (-.12,[(4,-72,117,1.2),(10,-102,82,6),(5,-114,50,9),(-9,-116,20,6),(-37,-107,-1,.6)],[0,0,0,.48,1]),
 (.10,[(6,-72,117,2.5),(17,-101,82,11),(15,-113,50,15),(3,-114,20,16),(-24,-113,-2,1.2)],[0,0,.09,.78,1]),
 (.34,[(8,-72,117,1.3),(23,-99,82,5),(25,-110,50,6),(20,-111,20,5),(14,-108,2,.55)],[0]*5)]

def auto_members(d,i):
    s=d.curves[i]
    def attr(k):return d.attributes[k].data[i].value
    lateral=Vector(d.attributes['横向'].data[i].vector)
    onset=attr('分梢起点')
    members=[]
    for side in (-1,1):
        track=[];gap=[]
        for k in range(s.points_length):
            j=s.first_point_index+k;t=k/(s.points_length-1)
            def vecval(key):return Vector(d.attributes[key].data[j].vector)
            p=vecval('position')*1000
            h=vecval('handle_right')-vecval('handle_left')
            width=h.length*1000*(.5+d.attributes['束控色'].data[j].color[0])
            tangent=h.normalized()
            tilt=d.attributes['tilt'].data[j].value
            across=Quaternion(tangent,tilt)@(lateral-tangent*lateral.dot(tangent)).normalized()
            fac=max(0.,min(1.,(t-onset)/(1-onset)))
            sep=fac*fac*(3-2*fac)
            distance=width*(.245*(1-sep)+.5*attr('开叉量')*sep)
            mid=p+side*(across*distance+tangent*attr('梢差')*1000*sep)
            size=width*(.48-.42*sep)
            track.append((*mid,max(.68,size),math.degrees(tilt)))
            gap.append(fac if side<0 else 0.)
        members.append((None,track,gap))
    return members

def migrate(ob):
    d=ob.data
    records=[];group_id=0
    for i,s in enumerate(d.curves):
        if d.attributes['截型'].data[i].value!=4:
            records.append((i,0,0,None));continue
        group_id+=1
        if ob.name=='Chen · B | 前刘海' and i in (15,16):
            mem=broad if i==15 else slender
        else:mem=auto_members(d,i)
        for j,entry in enumerate(mem):records.append((i,group_id,j+1,entry))
    print(ob.name,'groups',group_id,'guides',len(d.curves),'->',len(records))
    new=D.hair_curves.new(ob.name+' · 引导线')
    new.add_curves([len(e[1]) if e else d.curves[i].points_length for i,g,j,e in records])
    new.set_types(type='BEZIER')
    props=[(a.name,a.domain,a.data_type) for a in d.attributes if a.name not in ('curve_type','分梢起点','开叉量','梢差')]
    for key,dom,typ in props+[('合纵组','CURVE','INT'),('束序','CURVE','INT'),('分离','POINT','FLOAT')]:
        if key not in new.attributes:new.attributes.new(key,typ,dom)
    for k,(i,num,rank,entry) in enumerate(records):
        s=d.curves[i];c=new.curves[k]
        u,v=s.first_point_index,c.first_point_index
        assert c.points_length==s.points_length
        for name,domain,typ in props:
            prop={'FLOAT_VECTOR':'vector','FLOAT_COLOR':'color'}.get(typ,'value')
            a=d.attributes[name].data;b=new.attributes[name].data
            for old,j in ([(i,k)] if domain=='CURVE' else [(u+h,v+h) for h in range(s.points_length)]):
                setattr(b[j],prop,getattr(a[old],prop))
        if not entry:continue
        across,track,gaps=entry
        for name,value in [('合纵组',num),('束序',rank),('截型',3),('采样数',RINGS)]:
            new.attributes[name].data[k].value=value
        if across is not None:new.attributes['横向'].data[k].vector=(1,across,0)
        pts=[Vector(p[:3])*.001 for p in track]
        for j,(p,q) in enumerate(zip(pts,track)):
            a=pts[max(0,j-1)];b=pts[min(len(pts)-1,j+1)]
            l=(p-a).length or (b-p).length;r=(b-p).length or (p-a).length
            width=q[3]*.001
            mul=max(.51,min(1.49,width/(.32*(l+r))))
            handle=(b-a).normalized()*(width/mul)
            def item(key):return new.attributes[key].data[v+j]
            item('position').vector=p
            item('handle_left').vector=p-handle*(l/(l+r))
            item('handle_right').vector=p+handle*(r/(l+r))
            item('tilt').value=math.radians(q[4] if len(q)>4 else 0)
            item('束控色').color=(mul-.5,.62,0.,1.)
            item('拱高').value=.11 if across is not None else .16
            item('脊偏').value=0.
            item('分离').value=gaps[j]
            for key in ('.selection','.selection_handle_left','.selection_handle_right'):
                if key in new.attributes:item(key).value=ob.name=='Chen · B | 前刘海' and num==3
    for mat in d.materials:new.materials.append(mat)
    new.attributes.active=new.attributes['分离'] if group_id else new.attributes['束控色']
    if ob.name=='Chen · B | 前刘海':
        for k,(i,num,rank,e) in enumerate(records):
            if num==3:continue
            s=new.curves[k]
            for key in ('.selection','.selection_handle_left','.selection_handle_right'):
                for j in range(s.first_point_index,s.first_point_index+s.points_length):new.attributes[key].data[j].value=False
    ob.data=new
    if d.users==0:D.hair_curves.remove(d)
    m=ob.modifiers[0]
    m.node_group=top
    ob.update_tag()
    return group_id

for o in list(D.objects):
    if o.type=='CURVES' and ' · B | ' in o.name:migrate(o)
C.view_layer.update()
obsolete=['B · 发区组合','B · 多截面扫掠','B · 截型分流','P0 · 分层扫掠','P0 · 截型与扫掠','P0 · 原型和四种覆盖','P0 · 采样和流向','P0 · 主流线偏移','P0 · 扫掠与分叉','P0 · 沿程截面与共根','P0 · 双梢开合','P0 · 脊线与弧度']
for key in obsolete:
    g=D.node_groups.get(key)
    if g:
        assert not g.users,(key,g.users)
        D.node_groups.remove(g)
top.name='B · 发区组合'
oldme=old.data
D.objects.remove(old,do_unlink=True)
if not oldme.users:D.meshes.remove(oldme)
for o in C.selected_objects:o.select_set(False)
ob=D.objects['Chen · B | 前刘海'];ob.select_set(True);C.view_layer.objects.active=ob
for o in D.collections['05 | 对照标记'].objects:
    o.data.body=o.data.body.replace('B     P0','B     JOIN')
C.scene.name='ToonHair · Pelica + Chen'
read=D.texts['README · A B']
read.name='README · ToonHair'
read.clear()
read.write("""ToonHair  /  REF   ·   A   ·   B
左为本地原网格，中为 A 基础扫掠，右为 B 独立束与合纵束。每组仍为两个曲线物体和一个可隐藏原网格。
选中 Chen · B | 前刘海，Tab 初次预选合纵组 3 的五根曲线。取消选择，悬停 L 选单束。
曲线域 合纵组 = 0 走独立束；同一物体内相同正整数构成合纵束。束序从小到大沿截面局部 −X 到 +X。
点域 分离 控制本束与下一束。0 共享边界，正值打开，1 完全分开并略收内缘。选一段尾部控制点，F3 → Set Attribute。
同组建议同层级、同向、从根到梢依次绘制。每组最后一束的分离无效。合纵弧带保留 5 个点，开放片不做布尔。
独立束截型 0 自定义，1 扁楔，2 偏脊，3 薄带，5 弧片，6 发丝。手柄、束控色、倾斜与点域拱高可调。
B 前刘海物体属性统一调显示层级和流向跟随。控制线不出网格，按各物体的流向顺序驱动。
原网格和脸模供本地研究。详见 hair/workflow/README.md。
""")
C.view_layer.update()
for o in C.scene.objects:
    if o.type!='CURVES':continue
    geo=o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()
    assert geo.mesh and len(geo.mesh.polygons),o.name
    print(o.name,len(geo.mesh.vertices),len(geo.mesh.polygons))
assert all(l.is_valid for g in D.node_groups for l in g.links)
assert not out.exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
