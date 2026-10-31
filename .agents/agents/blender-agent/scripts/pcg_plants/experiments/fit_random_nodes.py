"""Native fitted cubic, stable control random and low-frequency radius stages.

All randomness is keyed by an explicit persistent recipe/axis ID. Surface
variation changes only the requested radius before the existing parent limit.
"""
from __future__ import annotations

import math
import bpy
from pcg_plants.build import Graph

CURVE_MODES=('Measured Polyline','Bezier 4 Controls','Straight','Fitted Bezier')
NEW_CONTROLS=(('Control Seed','NodeSocketInt',7,0,1000000),
              ('Control Variation','NodeSocketFloat',0.,0.,1.),
              ('Root Control Strength','NodeSocketFloat',1.,0.,1.),
              ('Branch Control Strength','NodeSocketFloat',1.,0.,1.),
              ('Surface Seed','NodeSocketInt',7,0,1000000),
              ('Surface Variation','NodeSocketFloat',0.,0.,1.),
              ('Surface Scale','NodeSocketFloat',1.,.25,3.))
FIT_NAMES=('Fit Start','Fit Control 1','Fit Control 2','Fit End')
CONTROL_NAMES=('Start','Control 1','Control 2','End')


def graph_copy(tree,name,clear=False):
    result=tree.copy();result.name=name
    if clear:result.nodes.clear()
    g=Graph.__new__(Graph);g.tree=result;g.index=len(result.nodes)
    result.use_fake_user=True;result['pce_fit_random']=True
    return g


def add_inputs(g,controls=NEW_CONTROLS):
    for name,kind,value,low,high in controls:
        description={'Control Seed':'Persistent recipe/axis IDs; independent of surface random.',
                     'Control Variation':'Bounded four-control perturbation; zero restores the selected manual or fitted cubic.',
                     'Surface Variation':'Low-frequency radius change along each axis before the recursive parent radius limit; does not move the skeleton.',
                     'Surface Scale':'Frequency of smooth radius variation along normalized axis length; no circumference noise.'}.get(name,'')
        socket=g.input(name,kind,value,low,high,description=description);socket.force_non_field=True


def scale(g,v,factor):return g.vector('MULTIPLY',v,g.combine(factor,factor,factor))


def switch(g,flag,a,b,kind='FLOAT'):
    n=g.node('GeometryNodeSwitch','Explicit fitted/random stage',input_type=kind)
    for name,value in(('Switch',flag),('False',a),('True',b)):g.put(n.inputs[name],value)
    return n.outputs[0]


def clamp(g,value,low=0.,high=1.):return g.math('MINIMUM',g.math('MAXIMUM',value,low),high)


def unit(g,value,label):
    n=g.node('ShaderNodeVectorMath',label,operation='NORMALIZE');g.put(n.inputs[0],value);return n.outputs['Vector']


def scalar_random(g,identity,seed,salt,low,high):
    n=g.node('FunctionNodeRandomValue','Persistent axis channel '+str(salt),data_type='FLOAT')
    g.put(next(s for s in n.inputs if s.name=='Min'and s.type=='VALUE'),low)
    g.put(next(s for s in n.inputs if s.name=='Max'and s.type=='VALUE'),high)
    g.put(n.inputs['ID'],identity);g.put(n.inputs['Seed'],g.math('ADD',seed,salt))
    return next(s for s in n.outputs if s.type=='VALUE')


def random_offset(g,identity,seed,salt,basis,length,amount,lateral,axial):
    n=g.node('FunctionNodeRandomValue','Stable control vector '+str(salt),data_type='FLOAT_VECTOR')
    for name,value in(('Min',(-1.,-1.,-1.)),('Max',(1.,1.,1.))):
        g.put(next(s for s in n.inputs if s.name==name and s.type=='VECTOR'),value)
    g.put(n.inputs['ID'],identity);g.put(n.inputs['Seed'],g.math('ADD',seed,salt))
    values=next(s for s in n.outputs if s.type=='VECTOR')
    separate=g.node('ShaderNodeSeparateXYZ','Local control perturbation');g.put(separate.inputs['Vector'],values)
    terms=[scale(g,vector,g.math('MULTIPLY',separate.outputs[k],lateral if k<2 else axial))for k,vector in enumerate(basis)]
    vector=g.vector('ADD',g.vector('ADD',terms[0],terms[1]),terms[2])
    return scale(g,vector,g.math('MULTIPLY',length,amount))


def control_random_group():
    g=Graph('PCFR_ControlRandom')
    for name in CONTROL_NAMES:g.input(name,'NodeSocketVector')
    g.input('S Direction','NodeSocketVector',(1.,0.,0.));g.input('Is Root','NodeSocketBool',False);g.input('Random ID','NodeSocketInt',0)
    add_inputs(g,NEW_CONTROLS[:4])
    for name in CONTROL_NAMES:g.output(name,'NodeSocketVector')
    i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput')
    chord=g.vector('SUBTRACT',i.outputs['End'],i.outputs['Start'])
    length=g.node('ShaderNodeVectorMath','Current axis chord length',operation='LENGTH');g.put(length.inputs[0],chord)
    direction=unit(g,chord,'Axis chord direction');transverse=unit(g,i.outputs['S Direction'],'Fixed source bend plane')
    side=unit(g,g.vector('CROSS_PRODUCT',direction,transverse),'Second transverse direction')
    strength=switch(g,i.outputs['Is Root'],i.outputs['Branch Control Strength'],i.outputs['Root Control Strength'])
    amount=g.math('MULTIPLY',clamp(g,i.outputs['Control Variation']),clamp(g,strength))
    altered=[i.outputs[name]for name in CONTROL_NAMES]
    for index,salt in((1,1711),(2,1723),(3,1741)):
        offset=random_offset(g,i.outputs['Random ID'],i.outputs['Control Seed'],salt,(transverse,side,direction),length.outputs['Value'],amount,
                             .025 if index==3 else .06,.015 if index==3 else .03)
        altered[index]=g.vector('ADD',i.outputs[CONTROL_NAMES[index]],offset)
    # Project only nonzero random results. The zero-strength bridge bypasses
    # this reconstruction to preserve accepted floating-point coordinates.
    new_chord=g.vector('SUBTRACT',altered[3],altered[0])
    new_length=g.node('ShaderNodeVectorMath','Perturbed endpoint chord length',operation='LENGTH');g.put(new_length.inputs[0],new_chord)
    new_unit=unit(g,new_chord,'Perturbed chord direction');progress=[];laterals=[]
    for index in(1,2):
        delta=g.vector('SUBTRACT',altered[index],altered[0])
        dot=g.node('ShaderNodeVectorMath','Handle progress',operation='DOT_PRODUCT');g.put(dot.inputs[0],delta);g.put(dot.inputs[1],new_unit)
        progress.append(clamp(g,g.math('DIVIDE',dot.outputs['Value'],new_length.outputs['Value']),.05 if index==1 else .10,.90 if index==1 else .95))
        perpendicular=g.vector('SUBTRACT',delta,scale(g,new_unit,dot.outputs['Value']))
        lateral_length=g.node('ShaderNodeVectorMath','Handle lateral extent',operation='LENGTH');g.put(lateral_length.inputs[0],perpendicular)
        limit=g.math('MULTIPLY',new_length.outputs['Value'],.45)
        ratio=g.math('MINIMUM',1.,g.math('DIVIDE',limit,g.math('MAXIMUM',lateral_length.outputs['Value'],1e-12)))
        laterals.append(scale(g,perpendicular,ratio))
    progress[0]=g.math('MINIMUM',progress[0],g.math('SUBTRACT',progress[1],.04))
    active=g.math('GREATER_THAN',amount,0.)
    for index in(1,2):
        bounded=g.vector('ADD',altered[0],g.vector('ADD',scale(g,new_chord,progress[index-1]),laterals[index-1]))
        altered[index]=switch(g,active,i.outputs[CONTROL_NAMES[index]],bounded,'VECTOR')
    for name,value in zip(CONTROL_NAMES,altered):g.put(o.inputs[name],value)
    g.tree['pcfr_stage']='ControlRandom';g.tree.description='Stable axis-ID four-control random. Start fixed; offsets bounded relative to each axis chord.'
    return g.tree


def surface_random_group():
    g=Graph('PCFR_SurfaceRadiusRandom')
    g.input('U','NodeSocketFloat',0.);g.input('Random ID','NodeSocketInt',0);add_inputs(g,NEW_CONTROLS[4:]);g.output('Factor','NodeSocketFloat')
    i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput');u=i.outputs['U']
    phase1=scalar_random(g,i.outputs['Random ID'],i.outputs['Surface Seed'],2833,0.,math.tau)
    phase2=scalar_random(g,i.outputs['Random ID'],i.outputs['Surface Seed'],2851,0.,math.tau)
    frequency=g.math('MULTIPLY',u,clamp(g,i.outputs['Surface Scale'],.25,3.))
    wave1=g.math('SINE',g.math('ADD',g.math('MULTIPLY',frequency,math.pi),phase1))
    wave2=g.math('SINE',g.math('ADD',g.math('MULTIPLY',frequency,math.tau),phase2))
    wave=g.math('ADD',g.math('MULTIPLY',wave1,.65),g.math('MULTIPLY',wave2,.35))
    fade=g.math('SINE',g.math('MULTIPLY',u,math.pi));fade=g.math('MULTIPLY',fade,fade)
    factor=g.math('ADD',1.,g.math('MULTIPLY',g.math('MULTIPLY',wave,fade),g.math('MULTIPLY',clamp(g,i.outputs['Surface Variation']),.12)))
    g.put(o.inputs['Factor'],factor)
    g.tree['pcfr_stage']='SurfaceRadiusRandom';g.tree.description='Smooth low-frequency along-axis radius factor .88..1.12; root and tip fade to one. No skeleton displacement or circumference noise.'
    return g.tree


def fit_random_axis(original,control_random,surface_random):
    """Copy the accepted interface IDs, then rebuild only its shared internals."""
    g=graph_copy(original,'PCE_AxisCurve_FitRandom',clear=True)
    for name in FIT_NAMES:g.input(name,'NodeSocketVector')
    g.input('Is Root','NodeSocketBool',False)
    g.input('Random ID','NodeSocketInt',0)
    add_inputs(g)
    i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput')
    source=g.node('GeometryNodeObjectInfo','Immutable measured source axis',transform_space='ORIGINAL')
    g.put(source.inputs['Object'],i.outputs['Source Curve'])
    fitted=g.math('COMPARE',i.outputs['Curve Mode'],3.)
    chord=g.vector('SUBTRACT',i.outputs['End'],i.outputs['Start'])
    length_node=g.node('ShaderNodeVectorMath','Control perturbation scales with each axis chord',operation='LENGTH');g.put(length_node.inputs[0],chord)
    length=length_node.outputs['Value']
    # Manual S controls exactly preserve the preceding accepted operation order.
    manual_s=scale(g,i.outputs['S Direction'],g.math('MULTIPLY',clamp(g,i.outputs['S Bend'],0.,.2),length))
    manual=(i.outputs['Start'],g.vector('ADD',i.outputs['Control 1'],manual_s),
            g.vector('SUBTRACT',i.outputs['Control 2'],manual_s),i.outputs['End'])
    controls=[switch(g,fitted,a,i.outputs[b],'VECTOR')for a,b in zip(manual,FIT_NAMES)]
    control_node=g.group(control_random,'Independent stable control random')
    for name,value in zip(CONTROL_NAMES,controls):g.put(control_node.inputs[name],value)
    for name in('S Direction','Is Root','Random ID',*[row[0]for row in NEW_CONTROLS[:4]]):g.put(control_node.inputs[name],i.outputs[name])
    controls=[control_node.outputs[name]for name in CONTROL_NAMES]
    cubic=g.node('GeometryNodeCurvePrimitiveBezierSegment','Manual / fitted cubic, no extra S in fitted mode',mode='POSITION')
    g.put(cubic.inputs['Resolution'],g.math('MAXIMUM',64.,g.math('MULTIPLY',i.outputs['Longitudinal Samples'],4.)))
    for name,value in zip(('Start','Start Handle','End Handle','End'),controls):g.put(cubic.inputs[name],value)
    line=g.node('GeometryNodeCurvePrimitiveLine','Straight diagnostic',mode='POINTS')
    g.put(line.inputs['Start'],controls[0]);g.put(line.inputs['End'],controls[3])
    curve=switch(g,g.math('COMPARE',i.outputs['Curve Mode'],0),cubic.outputs['Curve'],source.outputs['Geometry'],'GEOMETRY')
    curve=switch(g,g.math('COMPARE',i.outputs['Curve Mode'],2),curve,line.outputs['Curve'],'GEOMETRY')
    resample=g.node('GeometryNodeResampleCurve','Saved longitudinal ring count');resample.inputs['Mode'].default_value='Count'
    g.put(resample.inputs['Curve'],curve);g.put(resample.inputs['Count'],i.outputs['Longitudinal Samples'])
    u=g.node('GeometryNodeSplineParameter','Normalized physical curve length').outputs['Factor']
    source_radius=g.node('GeometryNodeInputRadius','Measured source radii')
    sample=g.node('GeometryNodeSampleCurve','Measured radius at physical source arc fraction',mode='FACTOR',use_all_curves=True,data_type='FLOAT')
    for name,value in(('Curves',source.outputs['Geometry']),('Factor',u),('Value',source_radius.outputs['Radius'])):g.put(sample.inputs[name],value)
    linear=g.math('ADD',i.outputs['Root Radius'],g.math('MULTIPLY',u,g.math('SUBTRACT',i.outputs['Tip Radius'],i.outputs['Root Radius'])))
    base=switch(g,g.math('COMPARE',i.outputs['Radius Mode'],1),sample.outputs['Value'],linear)
    surface_node=g.group(surface_random,'Independent low-frequency radius random before attachment')
    g.put(surface_node.inputs['U'],u)
    for name in('Random ID',*[row[0]for row in NEW_CONTROLS[4:]]):g.put(surface_node.inputs[name],i.outputs[name])
    surface_factor=surface_node.outputs['Factor']
    requested=g.math('MULTIPLY',g.math('MULTIPLY',g.math('MAXIMUM',base,.0001),surface_factor),i.outputs['Radius Scale'])
    radius=g.node('GeometryNodeSetCurveRadius','Requested low-frequency profile before shared parent constraint')
    g.put(radius.inputs['Curve'],resample.outputs['Curve']);g.put(radius.inputs['Radius'],requested)
    geometry=radius.outputs['Curve']
    diagnostics=(('pgx_axis',i.outputs['Axis ID'],'INT'),('pgx_u',u,'FLOAT'),('pgx_radius',requested,'FLOAT'),
                 ('pgx_fit_mode',fitted,'INT'),('pgx_random_id',i.outputs['Random ID'],'INT'),
                 ('pgx_control_seed',i.outputs['Control Seed'],'INT'),('pgx_control_variation',i.outputs['Control Variation'],'FLOAT'),
                 ('pgx_surface_seed',i.outputs['Surface Seed'],'INT'),('pgx_surface_factor',surface_factor,'FLOAT'))
    for name,value,kind in diagnostics:geometry=g.store(geometry,name,value,kind)
    g.put(o.inputs['Curve'],geometry)
    points=[];edges=[]
    for index,value in enumerate(controls):
        n=g.node('GeometryNodePoints','Actual control '+str(index));n.inputs['Count'].default_value=1;n.inputs['Radius'].default_value=.035
        g.put(n.inputs['Position'],value);geo=g.store(n.outputs['Points'],'pgx_axis',i.outputs['Axis ID'],'INT')
        geo=g.store(geo,'pgx_control_index',index,'INT');points.append(geo)
    for index in range(3):
        n=g.node('GeometryNodeCurvePrimitiveLine','Actual control edge '+str(index),mode='POINTS')
        g.put(n.inputs['Start'],controls[index]);g.put(n.inputs['End'],controls[index+1]);edges.append(n.outputs['Curve'])
    for name,items in(('Control Points',points),('Control Polygon',edges)):
        n=g.node('GeometryNodeJoinGeometry',name)
        for geometry in items:g.put(n.inputs['Geometry'],geometry)
        g.put(o.inputs[name],n.outputs['Geometry'])
    for socket in g.tree.interface.items_tree:
        if socket.item_type=='SOCKET'and socket.in_out=='INPUT'and socket.socket_type!='NodeSocketGeometry':socket.force_non_field=True
    g.tree.description='Shared cubic fitting, stable axis-ID control random, and low-frequency radius random before the preserved recursive parent constraint.'
    return g.tree


def augment_hierarchy(original,axis,fit_records,prototype_controls,random_ids):
    """Keep all existing frames/links and add constant fit/control channels."""
    g=graph_copy(original,original.name+'_FitRandom')
    add_inputs(g)
    g.input('Resolved Trunk Prototype','NodeSocketInt',0)
    g.input('Trunk Fit Blend','NodeSocketFloat',1.,0.,1.)
    i=next(n for n in g.tree.nodes if n.type=='GROUP_INPUT')
    for record in fit_records:
        identity=int(record['axis_id']);node=g.tree.nodes['Axis_'+str(identity)];node.node_tree=axis
        node.inputs['Random ID'].default_value=random_ids[identity]
        root=bool(record['parent']<0);node.inputs['Is Root'].default_value=root
        for name,*_ in NEW_CONTROLS:g.put(node.inputs[name],i.outputs[name])
        for index,name in enumerate(FIT_NAMES):
            value=record['controls'][index]
            if root and index in(1,2):
                chosen=value
                for prototype_index,prototype in enumerate(prototype_controls,1):
                    chosen=switch(g,g.math('COMPARE',i.outputs['Resolved Trunk Prototype'],prototype_index),chosen,prototype['retargeted_controls'][index],'VECTOR')
                value=g.vector('ADD',value,scale(g,g.vector('SUBTRACT',chosen,value),clamp(g,i.outputs['Trunk Fit Blend'])))
            if root:
                offset=('Root Start Offset','Control 1 Offset','Control 2 Offset','Root End Offset')[index]
                value=g.vector('ADD',value,i.outputs[offset])
            g.put(node.inputs[name],value)
    return g.tree


def augment_root(original,hierarchy,labels):
    g=graph_copy(original,original.name+'_FitRandom')
    add_inputs(g)
    g.input('Trunk Prototype','NodeSocketMenu')
    g.input('Trunk Fit Blend','NodeSocketFloat',1.,0.,1.)
    i=next(n for n in g.tree.nodes if n.type=='GROUP_INPUT')
    h=next(n for n in g.tree.nodes if n.type=='GROUP'and 'Hierarchy'in n.node_tree.name);h.node_tree=hierarchy
    for name,*_ in NEW_CONTROLS:g.put(h.inputs[name],i.outputs[name])
    g.put(h.inputs['Trunk Fit Blend'],i.outputs['Trunk Fit Blend'])
    old_menu=next(n for n in g.tree.nodes if n.bl_idname=='GeometryNodeMenuSwitch'and n.label=='Curve Mode')
    old_menu.enum_definition.enum_items.new('Fitted Bezier');old_menu.inputs['Fitted Bezier'].default_value=3
    menu=g.node('GeometryNodeMenuSwitch','Root-only compatible measured prototypes',data_type='INT')
    menu.enum_definition.enum_items.clear()
    for index,label in enumerate(labels):menu.enum_definition.enum_items.new(label);menu.inputs[label].default_value=index
    g.put(menu.inputs['Menu'],i.outputs['Trunk Prototype']);g.put(h.inputs['Resolved Trunk Prototype'],menu.outputs[0])
    for socket in g.tree.interface.items_tree:
        if socket.item_type=='SOCKET'and socket.in_out=='INPUT':
            if socket.socket_type!='NodeSocketGeometry':socket.force_non_field=True
            if socket.name=='Trunk Prototype':socket.default_value='Asset Fit'
    return g.tree
