"""Three editable world-space curve layers; native GN assembly only."""
from pcg_plants.build import Graph


def _switch(g, flag, false, true):
    n=g.node('GeometryNodeSwitch',input_type='GEOMETRY')
    for name,value in [('Switch',flag),('False',false),('True',true)]:g.put(n.inputs[name],value)
    return n.outputs[0]


def _transform(g, geometry, matrix, label):
    n=g.node('GeometryNodeTransform',label)
    n.inputs['Mode'].default_value='Matrix'
    g.put(n.inputs['Geometry'],geometry);g.put(n.inputs['Transform'],matrix)
    return n.outputs['Geometry']


def tree_group(source_tree,parent_tree,surface_tree,binding):
    g=Graph('PCHW_ThreeLayers')
    panels={name:g.tree.interface.new_panel(name,default_closed=name!='Sources')
            for name in ('Sources','Trunk Shape','Scaffold Shape','Branch Shape','Surface','Debug')}
    def port(name,kind,default,panel,lo=None,hi=None):
        s=g.tree.interface.new_socket(name=name,in_out='INPUT',socket_type=kind,parent=panels[panel])
        if default is not None:s.default_value=default
        if lo is not None:s.min_value=lo
        if hi is not None:s.max_value=hi
        if kind not in ('NodeSocketObject','NodeSocketGeometry') and hasattr(s,'force_non_field'):s.force_non_field=True
        return s
    for label,key,radius in [('Trunk','trunk',.18),('Scaffold','scaffold',.065),('Branch','branch',.028)]:
        s=port(label+' Curve','NodeSocketObject',binding[key],'Sources')
        s.description='Editable world-space '+label.lower()+' curves; any number of open splines.'
        port(label+' Radius','NodeSocketFloat',radius,label+' Shape',1e-5,100.)
        port(label+' Tip Ratio','NodeSocketFloat',.08,label+' Shape',.001,1.)
    for name,kind,default,lo,hi in [
            ('Use Curve Radius','NodeSocketBool',True,None,None),
            ('Radius Scale','NodeSocketFloat',1.,.1,4.),
            ('Longitudinal Samples','NodeSocketInt',65,3,257),
            ('Radial Segments','NodeSocketInt',32,8,128),
            ('Wood Subdivision','NodeSocketInt',0,0,2),
            ('Branch Radius Limit','NodeSocketFloat',.8,.05,.95),
            ('Parent Search Distance','NodeSocketFloat',.15,0.,1000.)]:
        port(name,kind,default,'Surface',lo,hi)
    port('Bark Material','NodeSocketMaterial',binding['bark'],'Surface')
    debug_socket=port('Debug View','NodeSocketMenu',None,'Debug')
    for name in ('Geometry','Skeleton Curves','Root Points'):g.output(name)
    i,o=g.node('NodeGroupInput'),g.node('NodeGroupOutput')
    sources=[];final=[];offset=0;stage_nodes=[]
    for layer,label in enumerate(('Trunk','Scaffold','Branch')):
        source=g.group(source_tree,label+' — source to world')
        source.name='World_Source_'+str(layer);source.location=(-700.,450.-layer*360.)
        for target,value in [('Source Curve',i.outputs[label+' Curve']),
                ('Root Radius',i.outputs[label+' Radius']),('Tip Ratio',i.outputs[label+' Tip Ratio']),
                ('Layer ID',layer),('Axis Offset',offset)]:g.put(source.inputs[target],value)
        for name in ('Use Curve Radius','Radius Scale','Longitudinal Samples'):g.put(source.inputs[name],i.outputs[name])
        sources.append(source);curve=source.outputs['Curves']
        offset=g.math('ADD',offset,source.outputs['Source Spline Count'])
        if layer:
            parent=g.group(parent_tree,label+' — radius only, preserve world position')
            parent.name='World_Parent_'+str(layer);parent.location=(-350.,450.-layer*360.)
            g.put(parent.inputs['Curves'],curve);g.put(parent.inputs['Parent Curves'],final[layer-1])
            for name in ('Branch Radius Limit','Parent Search Distance'):g.put(parent.inputs[name],i.outputs[name])
            curve=parent.outputs['Curves'];stage_nodes.append(parent)
        final.append(curve)
    join=g.node('GeometryNodeJoinGeometry','Three final WORLD layers')
    for curve in final:g.put(join.inputs['Geometry'],curve)
    world_curves=join.outputs['Geometry']
    surface=g.group(surface_tree,'Sweep and subdivide in WORLD')
    surface.location=(0.,450.)
    g.put(surface.inputs['Curves'],world_curves)
    for name in ('Radial Segments','Wood Subdivision','Bark Material'):g.put(surface.inputs[name],i.outputs[name])
    roots=g.node('GeometryNodeCurveToPoints','One actual first point per drawn spline',mode='COUNT')
    g.put(roots.inputs['Curve'],world_curves);roots.inputs['Count'].default_value=1
    sphere=g.node('GeometryNodeMeshIcoSphere','World-space root markers')
    sphere.inputs['Radius'].default_value=.035;sphere.inputs['Subdivisions'].default_value=1
    inst=g.node('GeometryNodeInstanceOnPoints')
    g.put(inst.inputs['Points'],roots.outputs['Points']);g.put(inst.inputs['Instance'],sphere.outputs['Mesh'])
    real=g.node('GeometryNodeRealizeInstances');g.put(real.inputs['Geometry'],inst.outputs['Instances'])
    self_obj=g.node('GeometryNodeSelfObject','Generator full world transform')
    info=g.node('GeometryNodeObjectInfo','Read full host matrix; no TRS decomposition',transform_space='ORIGINAL')
    g.put(info.inputs['Object'],self_obj.outputs['Self Object']);info.inputs['As Instance'].default_value=False
    inverse=g.node('FunctionNodeInvertMatrix','WORLD to HOST boundary')
    g.put(inverse.inputs['Matrix'],info.outputs['Transform'])
    local=[]
    for geom,label in [(surface.outputs['Mesh'],'Surface'),(world_curves,'Skeleton'),(real.outputs['Geometry'],'Roots')]:
        value=_transform(g,geom,inverse.outputs['Matrix'],'Final world to host: '+label)
        local.append(_switch(g,inverse.outputs['Invertible'],None,value))
    menu=g.node('GeometryNodeMenuSwitch','Debug output',data_type='INT')
    menu.enum_definition.enum_items.clear()
    for index,label in enumerate(('Surface','Skeleton','Roots')):
        menu.enum_definition.enum_items.new(label);menu.inputs[label].default_value=index
    g.put(menu.inputs['Menu'],i.outputs['Debug View']);debug_socket.default_value='Surface'
    result=_switch(g,g.math('COMPARE',menu.outputs[0],1.),local[0],local[1])
    result=_switch(g,g.math('COMPARE',menu.outputs[0],2.),result,local[2])
    for name,value in [('Geometry',result),('Skeleton Curves',local[1]),('Root Points',local[2])]:g.put(o.inputs[name],value)
    i.location=(-1150.,450.);o.location=(1350.,450.)
    for nodes,title,color in [(sources,'Sources → World',(.18,.35,.30)),
            (stage_nodes,'Previous-layer radius only',(.36,.25,.16)),
            ([surface],'World circular surface',(.26,.30,.42))]:
        frame=g.node('NodeFrame',title);frame.label=title;frame.use_custom_color=True;frame.color=color
        for node in nodes:node.parent=frame
    g.tree.description='Three world-positioned multi-spline layers; no template replication or automatic movement.'
    g.tree.is_modifier=True;g.tree.use_fake_user=True
    return g.tree
