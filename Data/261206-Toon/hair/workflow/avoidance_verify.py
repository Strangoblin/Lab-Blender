"""Background tests only. Run on the layered file. Does not save trial edits."""
from pathlib import Path
import bpy,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
sys.dont_write_bytecode=True
from fringe_review import scene, graph, evaluated, collisions
assert bpy.app.background and scene.get('刘海版本')=='分层避让 1'
def refresh(ob):
    ob.data.update_tag()
    ob.update_tag()
    graph.update()
    me=evaluated(ob)
    assert not any(a.name.startswith('_th_') for a in me.attributes)
    xyz=np.empty((len(me.vertices),3),np.float32)
    me.vertices.foreach_get('co',xyz.ravel())
    return me,xyz
def field(m,key):
    return np.array([a.value for a in m.attributes[key].data])
def topology(m):
    return [tuple(p.vertices) for p in m.polygons]
for style,expect,disabled in [('Chen',25,29),('Pelica',8,11)]:
    ob=scene.objects[style+' · B | 前刘海']
    head=scene.objects[style+' · B | 脸模']
    assert ob.modifiers[0].node_group.name=='B · 发区组合'
    inputs=ob.modifiers[0].properties.inputs
    assert inputs.Socket_7.value
    m,on=refresh(ob)
    layers=field(m,'避让层')
    joint=field(m,'合纵组')
    assert collisions(ob,head)==(expect,0,0,0)
    ob.data.attributes.remove(ob.data.attributes['diag'])
    inputs.Socket_7.value=False
    mm,off=refresh(ob)
    assert topology(m)==topology(mm)
    assert collisions(ob,head)==(disabled,0,0,0)
    ob.data.attributes.remove(ob.data.attributes['diag'])
    assert np.array_equal(on[(joint>0)|(layers<=1)],off[(joint>0)|(layers<=1)])
    assert all(np.any(np.linalg.norm((on-off)[layers==i],axis=1)>1e-5) for i in (2,3))
    inputs.Socket_7.value=True
    delta=inputs.Socket_9.value
    inputs.Socket_9.value=0.
    assert np.array_equal(refresh(ob)[1],off)
    inputs.Socket_9.value=delta
    squash=inputs.Socket_10.value
    inputs.Socket_10.value=0.
    plain,rigid=refresh(ob)
    assert np.any(np.abs(rigid-on)>1.e-7)
    assert np.max(np.linalg.norm(rigid-off,axis=1))<=delta+1.e-6
    # Check that rigid mode really moves a cross-section as one unit.
    attr=ob.data.attributes.new('check_index','INT','CURVE')
    for i,t in enumerate(attr.data):t.value=i
    probe,positions=refresh(ob)
    assert np.array_equal(positions,rigid)
    ids=field(probe,'check_index')
    for i,c in enumerate(ob.data.curves):
        if not np.any(ids==i) or ob.data.attributes['合纵组'].data[i].value:continue
        rings=ob.data.attributes['采样数'].data[i].value
        shift=(rigid-off)[ids==i].reshape(rings,-1,3)
        assert np.max(np.abs(shift-shift[:,:1,:]))<1.e-6
    ob.data.attributes.remove(attr)
    inputs.Socket_10.value=squash
    assert np.array_equal(refresh(ob)[1],on)
    for key in ('避让权重','避让层'):
        values=field(ob.data,key)
        for a in ob.data.attributes[key].data:a.value=0
        assert np.array_equal(refresh(ob)[1],off),key
        for a,b in zip(ob.data.attributes[key].data,values):a.value=b.item()
    assert np.array_equal(refresh(ob)[1],on)
    print(style,'off -> on',disabled,expect,'rigid ring, zero cap, zero layers, zero weight, topology OK')
print('CLEARANCE OK')
