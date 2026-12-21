"""Regenerate B guides on the unchanged layered system. Use the editable edition or local BeforeRebuild archive."""
import bpy,sys,json,hashlib
from pathlib import Path
from mathutils import Vector
D=bpy.data;C=bpy.context;W=Path(__file__).parent
assert bpy.app.background and not D.is_dirty
public=bool(C.scene.get('curves_only'))
if public:
    assert C.scene.get('发型版本')=='参考重建 1' and len(D.hair_curves)==8
    assert len(D.meshes)==6 and all(m.name.startswith('截面 | ') for m in D.meshes)
else:
    assert hashlib.sha256(Path(D.filepath).read_bytes()).hexdigest()=='8e776294a55b3ca3425727c5c59b35cd11835e63a12be144ec286067b4ac3192'
plans=json.loads((W/'rebuild_guides.json').read_text(encoding='utf8'))
def target(key):
 s='Chen' if key.startswith('Chen') else 'Pelica'
 return D.objects[s+' · B | '+('前刘海' if key.endswith('Front') else '双马尾' if s=='Chen' else '长发束')]
def update():
 C.view_layer.update()
def build(key,plan):
 o=target(key)
 d=o.data
 ctrl=[(i,c) for i,c in enumerate(d.curves) if d.attributes['控制线'].data[i].value]
 assert max(t['flow'] for t in plan)<len(ctrl)
 new=D.hair_curves.new(o.name+' · 重建引导线')
 new.add_curves([len(t['points']) for t in plan]+[c.points_length for i,c in ctrl])
 new.set_types(type='BEZIER')
 for a in d.attributes:
    if a.name not in new.attributes:new.attributes.new(a.name,a.data_type,a.domain)
 for attr in ('来源块','束号'):
    if attr not in new.attributes:new.attributes.new(attr,'INT','CURVE')
 for i,(n,c) in enumerate(ctrl,len(plan)):
    for a in d.attributes:
        prop={'FLOAT_VECTOR':'vector','FLOAT_COLOR':'color'}.get(a.data_type,'value')
        for u,v in ([(n,i)] if a.domain=='CURVE' else [(c.first_point_index+j,new.curves[i].first_point_index+j) for j in range(c.points_length)]):
            setattr(new.attributes[a.name].data[v],prop,getattr(a.data[u],prop))
    new.attributes['来源块'].data[i].value=-1
 for i,t in enumerate(plan):
    c=new.curves[i];pts=t['points'];P=[Vector(q[:3])*.001 for q in pts]
    num=t['group'];lev=t['layer']
    source=int(''.join(ch for ch in t['key'].split('-')[0].split('.')[0] if ch.isdigit()))
    for name,value in [('来源块',source),('束号',i+1),('层级',lev),('避让层',1 if num else lev),('控制线',False),('截型',t['profile']),('合纵组',num),('束序',t['rank']),('流向编号',t['flow']),('随动',1.),('采样数',32 if num else 72 if t['key'] in ('15.1','16.1') and key=='ChenLong' else 40 if key.endswith('Long') else 26),('resolution',12)]:
        new.attributes[name].data[i].value=value
    new.attributes['横向'].data[i].vector=t['axis']
    new.attributes['避让方向'].data[i].vector=t.get('push',[0,0,0])
    for j,(q,p) in enumerate(zip(pts,P)):
        k=c.first_point_index+j
        def item(name):return new.attributes[name].data[k]
        l=p-P[max(0,j-1)];r=P[min(len(P)-1,j+1)]-p
        ll=l.length or r.length;lr=r.length or l.length
        width=q[3]*.001
        mul=max(.51,min(1.495,width/(.315*(ll+lr))))
        arm=(l.normalized()+r.normalized()).normalized()*(width/mul)
        item('position').vector=p
        item('handle_left').vector=p-arm*ll/(ll+lr)
        item('handle_right').vector=p+arm*lr/(ll+lr)
        item('handle_type_left').value=0;item('handle_type_right').value=0
        item('radius').value=1.
        item('tilt').value=q[4]
        item('束控色').color=(mul-.5,q[5],0.,1.)
        item('拱高').value=q[6];item('分离').value=q[7]
        item('避让权重').value=t['avoid'][j] if isinstance(t['avoid'],list) else t['avoid']
        for name in ('.selection','.selection_handle_left','.selection_handle_right'):
            if name in new.attributes:item(name).value=key=='ChenFront' and num==3
 for mat in d.materials:new.materials.append(mat)
 new.attributes.active=new.attributes['分离'] if key=='ChenFront' else new.attributes['避让层']
 o.data=new
 o.update_tag()
 if not d.users:D.hair_curves.remove(d)
for k,plan in plans.items():build(k,plan)
update()

C.scene['刘海版本']='参考重建 1'
C.scene['发型版本']='参考重建 1'
o=target('ChenFront')
for ob in C.selected_objects:ob.select_set(False)
o.select_set(True)
C.view_layer.objects.active=o
o.data.attributes.active=o.data.attributes['分离']
readme=D.texts['README · ToonHair']
if not public:
    readme.from_string(readme.as_string().rstrip()+"""

参考重建 1 · B 列的四个发区重新绘制，保留原有主流线、节点组与非曲线发域。
Chen 前刘海的合纵组 3 是五束宽片，组 4 是上方三束。Pelica 前刘海组 1 为平梢，长发组 1 为后片，组 2、3 为头顶左右侧。
显示层级 1 看主体，2 看中层，3 看最外层。固定合纵组的避让层始终为 1。
「束号」对应本物体内重建时的引导线序号。「来源块」对应研究文件中的参考连通块，手绘补片用相邻主片编号。
从正面、两侧和斜视核对轮廓，详见 hair/output/Rebuild/README.md。
""")
update()
destination=Path(sys.argv[-1]).resolve()
assert '--' in sys.argv and destination.suffix.lower()=='.blend' and not destination.exists()
assert bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)=={'FINISHED'}
