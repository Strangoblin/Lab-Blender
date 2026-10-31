"""Native whole-leader cubic variation, preserved source tails and attachments.

Macro zero bypasses old geometry. Positive macro amounts intentionally refit
the piecewise semantic leader to one bounded cubic; this is a documented
small-amount model transition, rather than a claim of exact asset restoration.
"""
from __future__ import annotations
import math
import bpy
from pcg_plants.build import Graph
from pcg_plants.experiments.fit_random_nodes import graph_copy, switch, scale, clamp, unit, scalar_random

NEW_CONTROLS=(('Macro Family','NodeSocketMenu','Auto',None,None),
 ('Macro Seed','NodeSocketInt',7,0,1000000),('Macro Variation','NodeSocketFloat',0.,0.,1.),
 ('Trunk Height Scale','NodeSocketFloat',1.,.65,1.5),('Lean Limit','NodeSocketFloat',25.,0.,35.),
 ('Bend Amount','NodeSocketFloat',.15,0.,.3),('First Branch Height','NodeSocketFloat',.35,0.,1.))
FAMILIES=('Auto','Upright','Swept','S-Curve')
SURFACE=('Surface Seed','Surface Variation','Surface Scale')
UI_PANELS=(
 ('Sources / Fit',True,('Curve Mode','Radius Mode','Trunk Prototype','Trunk Fit Blend')),
 ('Macro Shape',False,tuple(row[0] for row in NEW_CONTROLS)),
 ('Branch Controls',True,('Control Seed','Control Variation','Branch Control Strength','Branch Radius Limit')),
 ('Surface',True,('Bark Material','Radius Scale','Longitudinal Samples','Radial Segments','Wood Subdivision','Surface Seed','Surface Variation','Surface Scale')),
 ('Debug',True,('Debug View',)),
 ('Advanced Root Handles',True,('Root Start Offset','Control 1 Offset','Control 2 Offset','Root End Offset','S Bend','Root Control Strength')),
)

def layout_root_ui(tree):
    """Move existing socket objects into panels without rebuilding interfaces."""
    sockets={item.name:item for item in tree.interface.items_tree
             if item.item_type=='SOCKET' and item.in_out=='INPUT'}
    wanted={name for _,_,names in UI_PANELS for name in names}
    if wanted!=set(sockets):raise ValueError('UI requires exact declared root inputs: '+str(wanted.symmetric_difference(sockets)))
    for name,closed,names in UI_PANELS:
        panel=next((item for item in tree.interface.items_tree if item.item_type=='PANEL' and item.name==name),None)
        if panel is None:panel=tree.interface.new_panel(name)
        panel.default_closed=closed
        for index,socket_name in enumerate(names):tree.interface.move_to_parent(sockets[socket_name],panel,index)
    return tree

def add_inputs(g, family=False):
    for name,kind,value,lo,hi in NEW_CONTROLS:
        if name=='Macro Family':
            if family:g.input(name,kind)
            else:g.input('Resolved Macro Family','NodeSocketInt',0,0,3)
        else:g.input(name,kind,value,lo,hi)

def finish(g,description):
    g.tree.description=description;g.tree.use_fake_user=True;g.tree['pcgm_stage']=True
    for s in g.tree.interface.items_tree:
        if s.item_type=='SOCKET' and s.in_out=='INPUT' and s.socket_type!='NodeSocketGeometry':s.force_non_field=True
    return g.tree

def sample(g,curve,factor,value=None,kind='FLOAT'):
    n=g.node('GeometryNodeSampleCurve','Physical arc fraction',mode='FACTOR',use_all_curves=True,data_type=kind)
    g.put(n.inputs['Curves'],curve);g.put(n.inputs['Factor'],factor)
    if value is not None:g.put(n.inputs['Value'],value)
    return n

def index_sample(g,geometry,value,index,kind='FLOAT'):
    n=g.node('GeometryNodeSampleIndex','Observed final arc coordinate',data_type=kind,domain='POINT',clamp=True)
    for name,v in(('Geometry',geometry),('Value',value),('Index',index)):g.put(n.inputs[name],v)
    return n.outputs['Value']

def cut_index(g,count,cut):
    last=g.math('SUBTRACT',count,1.)
    internal=clamp(g,g.math('ROUND',g.math('MULTIPLY',last,cut)),1.,g.math('SUBTRACT',last,1.))
    return switch(g,g.math('LESS_THAN',cut,.9999999),last,internal)

def master_group(key,reference):
    import hashlib
    g=Graph('PCGM_'+key+'_Master');add_inputs(g)
    for name in('Root Start Offset','Control 1 Offset','Control 2 Offset','Root End Offset'):g.input(name,'NodeSocketVector')
    for name in('Master Curve','Master Control Points','Master Control Polygon'):g.output(name)
    for name in('Fork Requested','Fork Effective','Fork Target Source U','Fork Clamped'):g.output(name,'NodeSocketFloat')
    g.output('Active','NodeSocketBool');i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput')
    identity=int.from_bytes(hashlib.sha256(('pcgm/'+key).encode()).digest()[:4],'little')&0x7fffffff
    # A Value node makes whole-tree identity explicit in every random ID link.
    idnode=g.node('FunctionNodeInputInt','Persistent whole-tree identity');idnode.integer=identity
    rid=idnode.outputs[0];seed=i.outputs['Macro Seed'];v=clamp(g,i.outputs['Macro Variation'])
    rnd=lambda salt,lo,hi:scalar_random(g,rid,seed,salt,lo,hi)
    family=switch(g,g.math('COMPARE',i.outputs['Resolved Macro Family'],0),i.outputs['Resolved Macro Family'],
                  g.math('ADD',1.,g.math('FLOOR',rnd(3011,0.,2.999999))))
    phi=rnd(3023,-math.pi,math.pi)
    direction=g.combine(g.math('COSINE',phi),g.math('SINE',phi),0.)
    transverse=g.combine(g.math('MULTIPLY',g.math('SINE',phi),-1.),g.math('COSINE',phi),0.)
    ref=reference['reference_fit']['controls'];origin=reference['root_origin'];height=reference['reference_height']
    p0=g.vector('ADD',origin,i.outputs['Root Start Offset'])
    h=g.math('MULTIPLY',g.math('MULTIPLY',height,clamp(g,i.outputs['Trunk Height Scale'],.65,1.5)),
             g.math('ADD',1.,g.math('MULTIPLY',v,rnd(3037,-.12,.12))))
    lean=g.math('MULTIPLY',g.math('TANGENT',g.math('MULTIPLY',clamp(g,i.outputs['Lean Limit'],0.,35.),math.pi/180)),h)
    family_lean=switch(g,g.math('COMPARE',family,1.),rnd(3049,.35,1.),rnd(3049,.0,.18))
    generated=scale(g,direction,g.math('MULTIPLY',lean,family_lean))
    refxy=(ref[3][0]-origin[0],ref[3][1]-origin[1],0.)
    xy=g.vector('ADD',scale(g,refxy,g.math('SUBTRACT',1.,v)),scale(g,generated,v))
    leng=g.node('ShaderNodeVectorMath','Bound endpoint lean',operation='LENGTH');g.put(leng.inputs[0],xy)
    xy=scale(g,xy,g.math('MINIMUM',1.,g.math('DIVIDE',lean,g.math('MAXIMUM',leng.outputs['Value'],1e-10))))
    endoff=i.outputs['Root End Offset'];d=g.vector('ADD',xy,g.combine(0.,0.,h));p3=g.vector('ADD',g.vector('ADD',p0,d),endoff)
    # Handles use a horizontal axis perpendicular to the endpoint lean. Their
    # ordered heights therefore also have ordered endpoint-chord projections.
    sep=g.node('ShaderNodeSeparateXYZ');g.put(sep.inputs[0],d)
    normal=g.combine(g.math('MULTIPLY',sep.outputs['Y'],-1.),sep.outputs['X'],0.)
    nl=g.node('ShaderNodeVectorMath',operation='LENGTH');g.put(nl.inputs[0],normal)
    normal=switch(g,g.math('LESS_THAN',nl.outputs['Value'],1e-8),unit(g,normal,'Bend normal'),transverse,'VECTOR')
    a=g.math('ADD',g.math('MULTIPLY',1.-0.,g.math('MULTIPLY',g.math('SUBTRACT',1.,v),clamp(g,(ref[1][2]-origin[2])/height,.18,.42))),g.math('MULTIPLY',v,rnd(3061,.22,.4)))
    b=g.math('ADD',g.math('MULTIPLY',g.math('SUBTRACT',1.,v),clamp(g,(ref[2][2]-origin[2])/height,.58,.86)),g.math('MULTIPLY',v,rnd(3073,.62,.84)))
    amount=g.math('MULTIPLY',h,clamp(g,i.outputs['Bend Amount'],0.,.3))
    c=switch(g,g.math('COMPARE',family,3.),rnd(3089,.35,1.),rnd(3089,-.22,.22))
    c=switch(g,g.math('COMPARE',family,1.),c,g.math('MULTIPLY',c,.2))
    s=switch(g,g.math('COMPARE',family,3.),rnd(3109,-.18,.18),rnd(3109,.6,1.))
    bend1=g.math('MULTIPLY',amount,g.math('ADD',c,s));bend2=g.math('MULTIPLY',amount,g.math('SUBTRACT',c,s))
    refd=[ref[3][k]-origin[k] for k in range(3)]
    for j,oldbend in((1,bend1),(2,bend2)):
        progress=(ref[j][2]-origin[2])/height
        lateral=[ref[j][k]-origin[k]-progress*refd[k] for k in range(3)]
        dot=g.node('ShaderNodeVectorMath','Reference fitted handle trend',operation='DOT_PRODUCT');g.put(dot.inputs[0],lateral);g.put(dot.inputs[1],normal)
        mixed=g.math('ADD',g.math('MULTIPLY',g.math('SUBTRACT',1.,v),dot.outputs['Value']),g.math('MULTIPLY',v,oldbend))
        if j==1:bend1=mixed
        else:bend2=mixed
    controls=[p0,g.vector('ADD',p0,g.vector('ADD',scale(g,d,a),scale(g,normal,bend1))),
              g.vector('ADD',p0,g.vector('ADD',scale(g,d,b),scale(g,normal,bend2))),p3]
    # Existing offsets remain available as advanced controls. Their projection
    # cannot move an interior control backwards along the master chord.
    for j,name in((1,'Control 1 Offset'),(2,'Control 2 Offset')):
        off=i.outputs[name];dot=g.node('ShaderNodeVectorMath','Horizontal user handle offset',operation='DOT_PRODUCT');g.put(dot.inputs[0],off);g.put(dot.inputs[1],normal)
        controls[j]=g.vector('ADD',controls[j],scale(g,normal,clamp(g,dot.outputs['Value'],-height*.12,height*.12)))
    curve=g.node('GeometryNodeCurvePrimitiveBezierSegment','Single master cubic',mode='POSITION');curve.inputs['Resolution'].default_value=512
    for name,p in zip(('Start','Start Handle','End Handle','End'),controls):g.put(curve.inputs[name],p)
    g.put(o.inputs['Master Curve'],curve.outputs['Curve']);points=[];edges=[]
    for j,p in enumerate(controls):
        n=g.node('GeometryNodePoints','Actual master control '+str(j));n.inputs['Count'].default_value=1;n.inputs['Radius'].default_value=.045;g.put(n.inputs['Position'],p)
        points.append(g.store(n.outputs['Points'],'pgx_control_index',j,'INT'))
    for j in range(3):
        n=g.node('GeometryNodeCurvePrimitiveLine','Master control edge',mode='POINTS');g.put(n.inputs['Start'],controls[j]);g.put(n.inputs['End'],controls[j+1]);edges.append(n.outputs['Curve'])
    for name,items in(('Master Control Points',points),('Master Control Polygon',edges)):
        join=g.node('GeometryNodeJoinGeometry',name)
        for geo in items:g.put(join.inputs[0],geo)
        g.put(o.inputs[name],join.outputs[0])
    raw=i.outputs['First Branch Height'];lo,hi=reference['first_branch_capacity'];effective=clamp(g,raw,lo,hi)
    source_target=g.math('MULTIPLY',effective,reference['source_cuts']['0']/reference['phase_intervals']['0'][1])
    target=g.math('ADD',reference['first_source_u'],g.math('MULTIPLY',v,g.math('SUBTRACT',source_target,reference['first_source_u'])))
    for name,value in(('Fork Requested',raw),('Fork Effective',g.math('MULTIPLY',target,reference['phase_intervals']['0'][1]/reference['source_cuts']['0'])),
                       ('Fork Target Source U',target),('Fork Clamped',g.math('GREATER_THAN',g.math('ABSOLUTE',g.math('SUBTRACT',raw,effective)),1e-7)),
                       ('Active',g.math('GREATER_THAN',v,0.))):g.put(o.inputs[name],value)
    g.tree['pcgm_random_id']=identity
    return finish(g,'One stable whole-tree draw; bounded ordered cubic controls. Macro0 is bypassed by hierarchy. Positive variation introduces a unified-master refit.')

def leader_segment_group(surface_random,transport):
    g=Graph('PCGM_LeaderSegment')
    for name in('Original Curve','Master Curve'):g.input(name,'NodeSocketGeometry')
    g.input('Source Curve','NodeSocketObject');g.input('Active','NodeSocketBool',False)
    for name,value in(('Source Cut',1.),('Phase Begin',0.),('Phase End',1.),('Root Radius',.2),('Tip Radius',.01),('Radius Scale',1.),('Fork Requested',.35),('Fork Effective',.35),('Fork Clamped',0.)):
        g.input(name,'NodeSocketFloat',value)
    for name,value in(('Longitudinal Samples',65),('Axis ID',0),('Radius Mode',1),('Random ID',0),('Surface Seed',7)):g.input(name,'NodeSocketInt',value)
    g.input('Surface Variation','NodeSocketFloat',0.);g.input('Surface Scale','NodeSocketFloat',1.)
    g.output('Curve');i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput');count=i.outputs['Longitudinal Samples'];cut=i.outputs['Source Cut'];ci=cut_index(g,count,cut)
    idx=g.node('GeometryNodeInputIndex').outputs[0];last=g.math('SUBTRACT',count,1.)
    prefix_u=g.math('MULTIPLY',cut,g.math('DIVIDE',idx,ci))
    tail_u=g.math('ADD',cut,g.math('MULTIPLY',g.math('SUBTRACT',1.,cut),g.math('DIVIDE',g.math('SUBTRACT',idx,ci),g.math('MAXIMUM',g.math('SUBTRACT',last,ci),1.))))
    su=switch(g,g.math('GREATER_THAN',idx,ci),prefix_u,tail_u)
    phase=g.math('ADD',i.outputs['Phase Begin'],g.math('MULTIPLY',g.math('SUBTRACT',i.outputs['Phase End'],i.outputs['Phase Begin']),g.math('DIVIDE',su,cut)))
    master=sample(g,i.outputs['Master Curve'],phase);mastercut=sample(g,i.outputs['Master Curve'],i.outputs['Phase End'])
    old=sample(g,i.outputs['Original Curve'],su);oldcut=sample(g,i.outputs['Original Curve'],cut)
    trans=g.group(transport,'Transport retained side tail at semantic cut')
    for name,val in(('Vector',g.vector('SUBTRACT',old.outputs['Position'],oldcut.outputs['Position'])),('Source Tangent',oldcut.outputs['Tangent']),('Target Tangent',mastercut.outputs['Tangent'])):g.put(trans.inputs[name],val)
    tail=g.vector('ADD',mastercut.outputs['Position'],trans.outputs['Vector']);pos=switch(g,g.math('GREATER_THAN',idx,ci),master.outputs['Position'],tail,'VECTOR')
    line=g.node('GeometryNodeMeshLine','Exact cut vertex in retained source ordering',mode='OFFSET');g.put(line.inputs['Count'],count)
    setpos=g.node('GeometryNodeSetPosition','Master prefix / retained transported tail');g.put(setpos.inputs['Geometry'],line.outputs['Mesh']);g.put(setpos.inputs['Position'],pos)
    mesh=g.store(setpos.outputs['Geometry'],'pgx_source_u',su);mesh=g.store(mesh,'pgx_master_u',switch(g,g.math('GREATER_THAN',idx,ci),phase,-1.))
    convert=g.node('GeometryNodeMeshToCurve','One ordered leader axis');g.put(convert.inputs['Mesh'],mesh)
    u=g.node('GeometryNodeSplineParameter','Final physical axis coordinate').outputs['Factor'];geo=g.store(convert.outputs['Curve'],'pgx_u',u)
    cutu=index_sample(g,geo,g.attr('pgx_u'),ci);geo=g.store(geo,'pgx_macro_cut_u',cutu)
    raw=g.node('GeometryNodeObjectInfo','Immutable radius source',transform_space='ORIGINAL');g.put(raw.inputs['Object'],i.outputs['Source Curve'])
    inputrad=g.node('GeometryNodeInputRadius').outputs['Radius'];measured=sample(g,raw.outputs['Geometry'],g.attr('pgx_source_u'),inputrad).outputs['Value']
    linear=g.math('ADD',i.outputs['Root Radius'],g.math('MULTIPLY',g.attr('pgx_u'),g.math('SUBTRACT',i.outputs['Tip Radius'],i.outputs['Root Radius'])))
    base=switch(g,g.math('COMPARE',i.outputs['Radius Mode'],1),measured,linear)
    surface=g.group(surface_random,'Surface profile evaluated at final arc u');g.put(surface.inputs['U'],g.attr('pgx_u'))
    for name in('Random ID',*SURFACE):g.put(surface.inputs[name],i.outputs[name])
    radius=g.math('MULTIPLY',g.math('MULTIPLY',g.math('MAXIMUM',base,.0001),surface.outputs['Factor']),i.outputs['Radius Scale'])
    sr=g.node('GeometryNodeSetCurveRadius','Requested radius before recursive cap');g.put(sr.inputs['Curve'],geo);g.put(sr.inputs['Radius'],radius);geo=sr.outputs['Curve']
    for name,value,kind in(('pgx_axis',i.outputs['Axis ID'],'INT'),('pgx_radius',radius,'FLOAT'),('pgx_surface_factor',surface.outputs['Factor'],'FLOAT'),('pgx_random_id',i.outputs['Random ID'],'INT'),('pgx_surface_seed',i.outputs['Surface Seed'],'INT')):geo=g.store(geo,name,value,kind)
    oldgeo=g.store(i.outputs['Original Curve'],'pgx_source_u',g.attr('pgx_u'));oldgeo=g.store(oldgeo,'pgx_master_u',-1.);oldgeo=g.store(oldgeo,'pgx_macro_cut_u',cut)
    geo=switch(g,i.outputs['Active'],oldgeo,geo,'GEOMETRY')
    for name,port in(('pgx_macro_fork_requested','Fork Requested'),('pgx_macro_fork_effective','Fork Effective'),('pgx_macro_fork_clamped','Fork Clamped')):geo=g.store(geo,name,i.outputs[port])
    g.put(o.inputs['Curve'],geo)
    return finish(g,'Single-master arc prefix and exact cut plus properly transported original side tail. Recompute radius before parent cap; Macro0 exact geometry bypass.')

def source_u_resolver_group():
    g=Graph('PCGM_SourceToFinalU');g.input('Parent Curve','NodeSocketGeometry');g.input('Active','NodeSocketBool',False)
    for name,value in(('Source U',0.),('Source Cut',1.),('First Source U',.3),('First Target U',.3)):g.input(name,'NodeSocketFloat',value)
    g.input('Remap Primary','NodeSocketBool',False);g.input('Longitudinal Samples','NodeSocketInt',65);g.output('Final U','NodeSocketFloat')
    i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput');s=i.outputs['Source U'];a=i.outputs['First Source U'];b=i.outputs['First Target U'];c=i.outputs['Source Cut']
    low=g.math('MULTIPLY',b,g.math('DIVIDE',s,g.math('MAXIMUM',a,1e-9)))
    high=g.math('ADD',b,g.math('MULTIPLY',g.math('SUBTRACT',c,b),g.math('DIVIDE',g.math('SUBTRACT',s,a),g.math('MAXIMUM',g.math('SUBTRACT',c,a),1e-9))))
    mapped=switch(g,g.math('GREATER_THAN',s,a),low,high);s=switch(g,i.outputs['Remap Primary'],s,mapped)
    ci=cut_index(g,i.outputs['Longitudinal Samples'],c);last=g.math('SUBTRACT',i.outputs['Longitudinal Samples'],1.)
    ix0=g.math('MULTIPLY',g.math('DIVIDE',s,c),ci)
    ix1=g.math('ADD',ci,g.math('MULTIPLY',g.math('DIVIDE',g.math('SUBTRACT',s,c),g.math('MAXIMUM',g.math('SUBTRACT',1.,c),1e-9)),g.math('SUBTRACT',last,ci)))
    ix=switch(g,g.math('GREATER_THAN',s,c),ix0,ix1);floor=g.math('FLOOR',ix);ceil=g.math('CEIL',ix)
    u0=index_sample(g,i.outputs['Parent Curve'],g.attr('pgx_u'),floor);u1=index_sample(g,i.outputs['Parent Curve'],g.attr('pgx_u'),ceil)
    final=g.math('ADD',u0,g.math('MULTIPLY',g.math('SUBTRACT',ix,floor),g.math('SUBTRACT',u1,u0)))
    g.put(o.inputs['Final U'],switch(g,i.outputs['Active'],i.outputs['Source U'],final))
    return finish(g,'Monotone source-u to observed final parent arc-u. Equal source-u groups remain equal and continuation is pinned to exact cut.')

def clone_attach(original):
    g=graph_copy(original,'PCGM_AttachAxis');g.input('Already Placed','NodeSocketBool',False);g.input('Source Parent U','NodeSocketFloat',0.)
    i=next(n for n in g.tree.nodes if n.type=='GROUP_INPUT');o=next(n for n in g.tree.nodes if n.type=='GROUP_OUTPUT')
    for name in('Curve','Control Points','Control Polygon'):
        moved=o.inputs[name].links[0].from_socket;move=moved.node
        # The old SetPosition input already contains ALL recursive cap math.
        placed=move.inputs['Geometry'].links[0].from_socket if name=='Curve' else None
        result=switch(g,i.outputs['Already Placed'],moved,placed,'GEOMETRY') if placed else switch(g,i.outputs['Already Placed'],moved,None,'GEOMETRY')
        if name=='Curve':result=g.store(result,'pgx_source_parent_u',i.outputs['Source Parent U'])
        g.put(o.inputs[name],result)
    return finish(g,'Preserved parent-radius constraint; already-placed master axes bypass only rigid SetPosition attachment. Ordinary branch attachment is unchanged.')

def augment_hierarchy(original,recipe,reference,master,segment,resolver,attach):
    g=graph_copy(original,original.name+'_Macro');add_inputs(g)
    for name in('Master Curve','Master Control Points','Master Control Polygon'):g.output(name)
    i=next(n for n in g.tree.nodes if n.type=='GROUP_INPUT');o=next(n for n in g.tree.nodes if n.type=='GROUP_OUTPUT')
    m=g.group(master,'Whole-tree semantic leader form')
    for name,*_ in NEW_CONTROLS:
        port='Resolved Macro Family' if name=='Macro Family' else name;g.put(m.inputs[port],i.outputs[port])
    for name in('Root Start Offset','Control 1 Offset','Control 2 Offset','Root End Offset'):g.put(m.inputs[name],i.outputs[name])
    for name in('Master Curve','Master Control Points','Master Control Polygon'):g.put(o.inputs[name],m.outputs[name])
    leaders=set(reference['leader_ids']);primary=set(reference['primary_branch_ids']);axes={int(a['id']):a for a in recipe['axes']}
    for identity,record in axes.items():
        axis=g.tree.nodes['Axis_'+str(identity)];at=g.tree.nodes['Attach_'+str(identity)];at.node_tree=attach
        at.inputs['Source Parent U'].default_value=float(record['parent_u']);at.inputs['Already Placed'].default_value=False
        if identity in leaders:
            # A coherent master owns leader form, local ControlRandom remains
            # exact only at Macro0. Nonleader branches retain their own seed.
            g.put(axis.inputs['Control Variation'],switch(g,m.outputs['Active'],i.outputs['Control Variation'],0.))
            sg=g.group(segment,'Leader '+str(identity)+' master prefix and retained tail');sg.name='MacroSegment_'+str(identity)
            g.put(sg.inputs['Original Curve'],axis.outputs['Curve']);g.put(sg.inputs['Master Curve'],m.outputs['Master Curve']);g.put(sg.inputs['Active'],m.outputs['Active'])
            sg.inputs['Source Curve'].default_value=bpy.data.objects[record['source_object']];sg.inputs['Source Cut'].default_value=reference['source_cuts'][str(identity)]
            begin,end=reference['phase_intervals'][str(identity)];sg.inputs['Phase Begin'].default_value=begin;sg.inputs['Phase End'].default_value=end
            for name in('Longitudinal Samples','Radius Mode','Radius Scale',*SURFACE):g.put(sg.inputs[name],i.outputs[name])
            for name in('Root Radius','Tip Radius','Axis ID','Random ID'):g.put(sg.inputs[name],axis.inputs[name].links[0].from_socket if axis.inputs[name].is_linked else axis.inputs[name].default_value)
            for port in('Fork Requested','Fork Effective','Fork Clamped'):g.put(sg.inputs[port],m.outputs[port])
            g.put(at.inputs['Local Curve'],sg.outputs['Curve']);g.put(at.inputs['Already Placed'],m.outputs['Active'])
        if int(record['parent']) in leaders:
            pid=int(record['parent']);parent=g.tree.nodes['Attach_'+str(pid)];r=g.group(resolver,'Resolve source parent coordinate '+str(identity));r.name='MacroParentU_'+str(identity)
            g.put(r.inputs['Parent Curve'],parent.outputs['Curve']);g.put(r.inputs['Active'],m.outputs['Active']);r.inputs['Source U'].default_value=float(record['parent_u']);r.inputs['Source Cut'].default_value=reference['source_cuts'][str(pid)]
            r.inputs['Remap Primary'].default_value=identity in primary;r.inputs['First Source U'].default_value=reference['first_source_u'];g.put(r.inputs['First Target U'],m.outputs['Fork Target Source U']);g.put(r.inputs['Longitudinal Samples'],i.outputs['Longitudinal Samples']);g.put(at.inputs['Parent U'],r.outputs['Final U'])
    # Ordinary axes gain source-u diagnostics without changing coordinates.
    for identity in set(axes)-leaders:
        at=g.tree.nodes['Attach_'+str(identity)];source=at.inputs['Local Curve'].links[0].from_socket
        geo=g.store(source,'pgx_source_u',g.attr('pgx_u'));geo=g.store(geo,'pgx_master_u',-1.);geo=g.store(geo,'pgx_macro_cut_u',1.)
        for name,port in(('pgx_macro_fork_requested','Fork Requested'),('pgx_macro_fork_effective','Fork Effective'),('pgx_macro_fork_clamped','Fork Clamped')):geo=g.store(geo,name,m.outputs[port])
        g.put(at.inputs['Local Curve'],geo)
    # Control outputs from active leader Attach are empty; true master controls
    # join branch controls for Debug Controls. Macro0 keeps old geometry exact.
    for output,master_output in(('Control Points','Master Control Points'),('Control Polygon','Master Control Polygon')):
        old=o.inputs[output].links[0].from_socket;extra=switch(g,m.outputs['Active'],None,m.outputs[master_output],'GEOMETRY');join=g.node('GeometryNodeJoinGeometry','Branches plus actual master '+output)
        g.put(join.inputs[0],old);g.put(join.inputs[0],extra);g.put(o.inputs[output],join.outputs[0])
    return finish(g,'Fixed hierarchy with a shared whole-leader cubic and source-tail transport. Recursive radii and original parents remain in force.')

def augment_root(original,hierarchy,master):
    g=graph_copy(original,original.name+'_Macro');add_inputs(g,True)
    for name in('Master Curve','Master Control Points','Master Control Polygon'):g.output(name)
    i=next(n for n in g.tree.nodes if n.type=='GROUP_INPUT');o=next(n for n in g.tree.nodes if n.type=='GROUP_OUTPUT')
    h=next(n for n in g.tree.nodes if n.type=='GROUP' and 'Hierarchy' in n.node_tree.name);h.node_tree=hierarchy
    menu=g.node('GeometryNodeMenuSwitch','Macro Family',data_type='INT');menu.enum_definition.enum_items.clear()
    for index,name in enumerate(FAMILIES):menu.enum_definition.enum_items.new(name);menu.inputs[name].default_value=index
    g.put(menu.inputs['Menu'],i.outputs['Macro Family']);g.put(h.inputs['Resolved Macro Family'],menu.outputs[0])
    for name,*_ in NEW_CONTROLS[1:]:g.put(h.inputs[name],i.outputs[name])
    for name in('Master Curve','Master Control Points','Master Control Polygon'):g.put(o.inputs[name],h.outputs[name])
    for socket in g.tree.interface.items_tree:
        if socket.item_type=='SOCKET' and socket.in_out=='INPUT' and socket.name=='Macro Family':socket.default_value='Auto'
    layout_root_ui(g.tree)
    return finish(g,'Whole-tree macro form with independent macro, branch-control and surface seeds. Macro0 preserves all existing geometry and saved settings.')
