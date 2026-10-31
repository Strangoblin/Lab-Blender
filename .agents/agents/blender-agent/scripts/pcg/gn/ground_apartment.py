"""Native deterministic base pilot: descriptors, shell, anchors, parts, materials.

Only a fixed 18x10m research type is certified here. Three complete ground-floor
states share upper construction. No full-building variant mesh is selected.
"""
from pcg.gn.graph import Graph

OUTPUTS=('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')


def _point(g,position,**attributes):
    geometry=g.one_point(position)
    for name,(kind,value) in attributes.items():
        geometry=g.store(geometry,name,kind,value)
    return geometry


def _object(g,obj):
    n=g.node('GeometryNodeObjectInfo','Declared asset '+obj['b3_asset_group'],transform_space='ORIGINAL')
    n.inputs['Object'].default_value=obj
    n.inputs['As Instance'].default_value=False
    return n.outputs['Geometry']


def _install(g,points,obj):
    instance=g.node('GeometryNodeInstanceOnPoints','Install '+obj['b3_asset_group'])
    g.put(instance.inputs['Points'],points); g.put(instance.inputs['Instance'],_object(g,obj))
    realize=g.node('GeometryNodeRealizeInstances','Realize asset at declared boundary')
    g.put(realize.inputs['Geometry'],instance.outputs['Instances'])
    return realize.outputs['Geometry']


def compile_apartment(assets,palette):
    prefix='B3.BR.A.'
    resolved=Graph(prefix+'Resolve',[('Base Mode','Int',0)],
        [('Mode','Int'),('Shop Y','Float'),('Entry Y','Float'),('State','Geometry')],
        description='Resolve one of three complete finite first-storey plans; no random draw.')
    raw=resolved.input.outputs['Base Mode']
    mode=resolved.math('MINIMUM',resolved.math('MAXIMUM',raw,0),2)
    is1=resolved.compare('EQUAL',mode,1); is2=resolved.compare('EQUAL',mode,2)
    shop=resolved.switch('FLOAT',is2,resolved.switch('FLOAT',is1,-4.5,-3.3),-3.7)
    entry=resolved.switch('FLOAT',is2,-3.3,-2.1)
    state=_point(resolved,(0,0,0),b3_base_mode=('INT',mode),b3_requested_mode=('INT',raw),b3_valid=('BOOLEAN',True))
    for name,value in (('Mode',mode),('Shop Y',shop),('Entry Y',entry),('State',state)):
        resolved.out(name,value)

    layout=Graph(prefix+'Layout',[('Shop Y','Float'),('Entry Y','Float')],
        [('Body Domain','Geometry'),('Support Domain','Geometry'),('Opening Domain','Geometry')],
        description='Four occupied envelope boxes and five stable opening anchors, not finished geometry.')
    sy,ey=layout.input.outputs['Shop Y'],layout.input.outputs['Entry Y']
    sb=layout.math('ADD',sy,.08); eb=layout.math('ADD',ey,.09)
    boxes=[_point(layout,(0,0,10.2),b3_size=('FLOAT_VECTOR',(18,10,12.8)))]
    for x,width,front in ((-5.25,7.5,sb),(0,3,eb),(5.25,7.5,sb)):
        center=layout.vector(x,layout.math('MULTIPLY',layout.math('ADD',5,front),.5),1.9)
        size=layout.vector(width,layout.math('SUBTRACT',5,front),3.8)
        boxes.append(_point(layout,center,b3_size=('FLOAT_VECTOR',size)))
    hosts=[]
    for slot,x in enumerate((-7.17,-3.5,3.5,7.17,0)):
        hosts.append(_point(layout,layout.vector(x,sy if slot<4 else ey,0),b3_slot=('INT',slot)))
    layout.out('Body Domain',layout.join(*boxes)); layout.out('Opening Domain',layout.join(*hosts))
    layout.out('Support Domain',layout.one_point())

    boundary=Graph(prefix+'Boundary',[('Body Domain','Geometry')],[('Body','Geometry')],
        description='Actual union of the four occupied shell regions. Recesses remain external voids.')
    cube=boundary.node('GeometryNodeMeshCube','Closed unit construction cell'); cube.inputs['Size'].default_value=(1,1,1)
    size,_=boundary.named('b3_size','FLOAT_VECTOR')
    inst=boundary.node('GeometryNodeInstanceOnPoints','Occupy envelope descriptors')
    boundary.put(inst.inputs['Points'],boundary.input.outputs['Body Domain'])
    boundary.put(inst.inputs['Instance'],cube.outputs['Mesh']); boundary.put(inst.inputs['Scale'],size)
    realize=boundary.node('GeometryNodeRealizeInstances','Boundary inputs only')
    boundary.put(realize.inputs['Geometry'],inst.outputs['Instances'])
    union=boundary.node('GeometryNodeMeshBoolean','Remove internal common shell faces',operation='UNION',solver='EXACT')
    boundary.put(union.inputs['Mesh 2'],realize.outputs['Geometry'])
    if union.inputs.get('Self Intersection'):
        union.inputs['Self Intersection'].default_value=True
    boundary.out('Body',union.outputs['Mesh'])

    hosts_stage=Graph(prefix+'Hosts',[('Opening Domain','Geometry')],[('Hosts','Geometry')],
        description='Stable five-slot installation addresses supplied by Layout; never final mesh indices.')
    hosts=hosts_stage.store(hosts_stage.input.outputs['Opening Domain'],'b3_host_valid','BOOLEAN',True)
    hosts_stage.out('Hosts',hosts)

    essential=Graph(prefix+'Essential',[('Support Domain','Geometry'),('Hosts','Geometry')],[('Essential','Geometry')],
        description='Fixed columns, exposed beam and roof; moving thresholds follow opening anchors.')
    surface=Graph(prefix+'Surface',[('Support Domain','Geometry'),('Hosts','Geometry')],[('Surface','Geometry')],
        description='Required shop/entrance infill and fixed upper façade detail on actual hosts; no optional draw yet.')
    streams={essential:[],surface:[]}
    for key,obj in assets.items():
        family,role=key.split('_',1)
        g=essential if role in ('base','essential','roof','site') else surface
        if family in ('upper','fixed'):
            points=g.input.outputs['Support Domain']
        else:
            slot=4 if family=='entry' else int(family[-1])
            attribute,_=g.named('b3_slot','INT')
            selected=g.node('GeometryNodeSeparateGeometry','Select actual slot '+str(slot),domain='POINT')
            g.put(selected.inputs['Geometry'],g.input.outputs['Hosts'])
            g.put(selected.inputs['Selection'],g.compare('EQUAL',attribute,slot))
            points=selected.outputs['Selection']
        streams[g].append(_install(g,points,obj))
    essential.out('Essential',essential.join(*streams[essential]))
    surface.out('Surface',surface.join(*streams[surface]))

    material=Graph(prefix+'Material',
        [('Body','Geometry'),('Essential','Geometry'),('Surface','Geometry')]
        +[(key,'Material',value) for key,value in palette.items()],
        [('Body','Geometry'),('Essential','Geometry'),('Surface','Geometry')],
        description='Explicit material-role sockets; assignment belongs here, after construction.')
    role,_=material.named('b3_material_role','INT')
    for branch in ('Body','Essential','Surface'):
        geometry=material.input.outputs[branch]
        for i,key in enumerate(palette):
            if branch=='Body' and key!='brick':
                continue
            node=material.node('GeometryNodeSetMaterial',branch+' material '+key)
            material.put(node.inputs['Geometry'],geometry)
            if branch!='Body':
                material.put(node.inputs['Selection'],material.compare('EQUAL',role,i))
            material.put(node.inputs['Material'],material.input.outputs[key]); geometry=node.outputs['Geometry']
        material.out(branch,geometry)

    assembly=Graph(prefix+'Assembly',[(n,'Geometry') for n in ('Body','Essential','Surface','Hosts','State')],
        [(n,'Geometry') for n in OUTPUTS],description='Join completed streams only; no boundary repair or state selection.')
    b,e,s,h,t=(assembly.input.outputs[n] for n in ('Body','Essential','Surface','Hosts','State'))
    values=(assembly.join(b,e,s),b,assembly.join(e,s),b,e,s,h,t)
    for name,value in zip(OUTPUTS,values):
        assembly.out(name,value)

    master=Graph('PCG_B3_BR_Apartment_Study',[('Base Mode','Int',0)],[(n,'Geometry') for n in OUTPUTS],
        description='Deterministic British apartment first-storey pilot; fixed dimensions, three native domain states.')
    r=master.group(resolved.tree,'01 Resolve',**{'Base Mode':master.input.outputs['Base Mode']})
    l=master.group(layout.tree,'02 Layout',**{'Shop Y':r.outputs['Shop Y'],'Entry Y':r.outputs['Entry Y']})
    b=master.group(boundary.tree,'03 Boundary',**{'Body Domain':l.outputs['Body Domain']})
    h=master.group(hosts_stage.tree,'05 Hosts',**{'Opening Domain':l.outputs['Opening Domain']})
    e=master.group(essential.tree,'04 Essential',**{'Support Domain':l.outputs['Support Domain'],'Hosts':h.outputs['Hosts']})
    s=master.group(surface.tree,'06 Surface',**{'Support Domain':l.outputs['Support Domain'],'Hosts':h.outputs['Hosts']})
    m=master.group(material.tree,'07 Material',Body=b.outputs['Body'],Essential=e.outputs['Essential'],Surface=s.outputs['Surface'])
    a=master.group(assembly.tree,'08 Assembly',Body=m.outputs['Body'],Essential=m.outputs['Essential'],
        Surface=m.outputs['Surface'],Hosts=h.outputs['Hosts'],State=r.outputs['State'])
    for name in OUTPUTS:
        master.out(name,a.outputs[name])
    for index,node in enumerate((r,l,b,e,h,s,m,a)):
        node.location=(index*280,0)
    master.input.location=(-300,0); master.output.location=(2400,0)
    for stage in (resolved,layout,boundary,essential,hosts_stage,surface,material,assembly):
        stage.tree['b3_stage']=stage.tree.name.removeprefix(prefix)
    master.tree['b3_scope']='Deterministic fixed-dimension study only; not production seed/size certification'
    master.tree.is_modifier=True
    return master.tree
