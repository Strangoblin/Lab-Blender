"""Three original house recipes extracted into eight native stages.

The byte-bound offline plans are the only construction authority. This module
does not import historical business generators and does not discover assets by
searching data. Legacy hosts survive exactly; missing wing/anchor certification
is explicit and does not masquerade as a portable installation capability.
"""
import json
from pcg.gn.graph import Graph
from pcg.gn.native_stages_v2 import (NativePlan,declared_sockets,decode_domains,
    extract_configured_stage,forward_spec,interface,ops,pack_domains)

PUBLIC_OUTPUTS=('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')
DAILY=('Width','Depth','Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')

def enrich_state(result,plan,spec,recipe):
    graph=ops(result.tree)
    state=graph.output.inputs['Resolved State'].links[0].from_socket
    by_name={v:k for k,v in spec.items()}
    clamped=False
    for field,label,kind in (('width','Width','FLOAT'),('depth','Depth','FLOAT'),('floors','Floors','INT'),
        ('floor_height','Floor Height','FLOAT'),('roof_height','Roof Height','FLOAT'),('units','Units','INT')):
        interface(result.tree,label,'INPUT','Int' if kind=='INT' else 'Float')
        actual=result.tree.nodes[plan.nodes[by_name[label]]['name']].outputs[0]
        asked=graph.input.outputs[label]
        state=graph.store(state,'pcg_core_requested_'+field,kind,asked)
        state=graph.store(state,'pcg_core_effective_'+field,kind,actual)
        clamped=graph.boolean('OR',clamped,graph.compare('NOT_EQUAL',asked,actual,kind='FLOAT'))
    for name,kind,value in (('schema_version','INT',1),('rule_version','INT',1),('assets_version','INT',1),
        ('recipe_id','INT',recipe),('structure_state','INT',result.tree.nodes[plan.nodes[by_name['Candidate ID']]['name']].outputs[0]),
        ('valid','BOOLEAN',result.tree.nodes[plan.nodes[by_name['Valid']]['name']].outputs[0]),
        ('error_code','INT',result.tree.nodes[plan.nodes[by_name['Error']]['name']].outputs[0]),
        ('fallback','INT',graph.switch('INT',clamped,0,1))):
        state=graph.store(state,'pcg_core_'+name,kind,value)
    graph.out('Resolved State',state)

def enrich_hosts(result,source,spec,recipe):
    graph=ops(result.tree)
    geometry=graph.output.inputs['Hosts'].links[0].from_socket
    for name,kind,old in (('facade','INT','facade_id'),('unit','INT','unit_id'),('floor','INT','floor_id'),
        ('semantic_slot','INT','semantic_slot'),('role','INT','host_role'),('rotation','FLOAT_VECTOR','orientation'),
        ('nominal_size','FLOAT_VECTOR','nominal_size'),('family_id','INT','allowed_family'),
        ('support_slot','INT','support_id'),('opening_slot','INT','opening_id'),('roof_slot','INT','roof_plane_id')):
        field,_=graph.named(old,kind,label='Explicit source '+old+' projection')
        geometry=graph.store(geometry,'pcg_core_'+name,kind,field)
    scalar,_=graph.named('clearance','FLOAT')
    geometry=graph.store(geometry,'pcg_core_clearance','FLOAT_VECTOR',graph.vector(scalar,scalar,scalar))
    for name,kind,value in (('schema_version','INT',1),('recipe_id','INT',recipe),('wing','INT',-1),
        ('address_valid','BOOLEAN',False),('anchor_kind','INT',-1)):
        geometry=graph.store(geometry,'pcg_core_'+name,kind,value)
    graph.out('Hosts',geometry)
    interface(result.tree,'Opening Slots','OUTPUT','Geometry')
    roles,_=graph.named('host_role','INT')
    selected=False
    for role in (1,2,3,5):
        selected=graph.boolean('OR',selected,graph.compare('EQUAL',roles,role))
    separate=graph.node('GeometryNodeSeparateGeometry','Native real opening references; no inferred placement',domain='POINT')
    graph.put(separate.inputs['Geometry'],geometry)
    graph.put(separate.inputs['Selection'],selected)
    graph.out('Opening Slots',separate.outputs['Selection'])
    interface(result.tree,'Installation Domains','OUTPUT','Geometry')
    graph.out('Installation Domains',graph.input.outputs['Installation Domains'])
    forward_spec(result,source,spec)
    result.tree['pcg_core_reference_scope']=json.dumps({
        'wing':'Unknown -1; the original local host identities do not certify a shared wing-domain contract.',
        'address_valid':False,'anchor_kind':-1,
        'anchor':'Legacy object-space coordinates preserved. Cross-family center/base conventions are not certified.',
        'references':'Original support_id/opening_id/roof_plane_id projected without rewriting; Opening Slots carries actual legacy opening references.',
        'clearance':'Explicit isotropic projection of source scalar, not measured free-space certification.',
        'family_id':'Original recipe-scoped allowed_family codes; no cross-recipe equivalence claimed.'},sort_keys=True)

def enrich_material(result,role_materials):
    graph=ops(result.tree)
    for stream in ('Body Shell','Essential Structure','Required Surface','Optional Surface'):
        geometry=graph.output.inputs[stream].links[0].from_socket
        role=-1
        for name,(material,ordinal) in sorted(role_materials.items()):
            label='Material: '+name
            interface(result.tree,label,'INPUT','Material',material)
            select=graph.node('GeometryNodeMaterialSelection',stream+': registered role '+str(ordinal))
            graph.put(select.inputs['Material'],graph.input.outputs[label])
            role=graph.switch('INT',select.outputs['Selection'],role,ordinal)
        graph.out(stream,graph.store(geometry,'pcg_core_material_role','INT',role,domain='FACE'))
    result.tree['pcg_core_material_policy']='Original exact replacement order; explicit capture-bound material-role IDs; no RNG or repair'

def compile_recipe(source,capture,address_plan):
    import bpy
    recipe=address_plan['recipe_id']
    ports={(i,s):name for i,s,name in address_plan['ports']}
    spec={int(i):name for i,name in address_plan['spec'].items()}
    plan=NativePlan(source,capture,address_plan,ports=ports,public_names={'Seed':'Surface Seed'})
    raw=address_plan['raw'];roles=address_plan['roles'];public=address_plan['public']
    wanted={'Resolve':{**{(i,0):name for i,name in spec.items()},(public['Resolved State'],0):'Resolved State'},
        'Layout':{(d['canonical_source'],0):f'Domain {d["id"]:02d}' for d in plan.domains},
        'Boundary':{(raw[0],0):'Raw Body'},'Essential':{(raw[1],0):'Raw Essential'},
        'Hosts':{(address_plan['host'],0):'Hosts'},
        'Surface':{(raw[2],0):'Raw Required',(raw[3],0):'Raw Optional',(address_plan['palette'],0):'Palette Choice'},
        'Material':{(i,0):name for i,name in zip(roles,('Body Shell','Essential Structure','Required Surface','Optional Surface'))},
        'Assembly':{(i,0):name for name,i in public.items() if name!='Resolved State'}}
    stages,dependencies={},{}
    stem=address_plan['root_group'].removeprefix('PCG_Recipe_').removesuffix('_v1')
    for stage in ('Resolve','Layout','Boundary','Essential','Hosts','Surface','Material','Assembly'):
        print('Extracting',recipe,stage,flush=True)
        stages[stage],pointers=extract_configured_stage(source,plan,stage,f'PCG_{stem}_{stage}_v1',wanted[stage])
        dependencies.update(pointers)
    tag=f'pcg_house{recipe}_domain_v1'
    pack_domains(stages['Layout'],source,plan,tag,spec=spec)
    for stage in ('Boundary','Essential','Hosts','Surface'):
        decode_domains(stages[stage],plan,tag)
    enrich_state(stages['Resolve'],plan,spec,recipe)
    enrich_hosts(stages['Hosts'],source,spec,recipe)
    materials={name:(bpy.data.materials[name],ordinal) for name,ordinal in address_plan['material_roles'].items()}
    enrich_material(stages['Material'],materials)
    dependencies.update({'Material: '+name:value[0] for name,value in materials.items()})
    assembly=ops(stages['Assembly'].tree)
    interface(assembly.tree,'Resolved State','INPUT','Geometry')
    interface(assembly.tree,'Resolved State','OUTPUT','Geometry')
    assembly.out('Resolved State',assembly.input.outputs['Resolved State'])
    inputs=[]
    for item in declared_sockets(source,'INPUT'):
        name='Surface Seed' if item.name=='Seed' else item.name
        default=True if name=='Structure Variation' else 1 if name=='Wing Mode' else item.default_value
        inputs.append((name,item.socket_type.removeprefix('NodeSocket'),default))
    inputs.extend((name,'Object' if name.startswith('Object: ') else 'Material',value) for name,value in sorted(dependencies.items()))
    root=Graph(address_plan['root_group'],inputs,[(name,'Geometry') for name in PUBLIC_OUTPUTS],
        description='Native house: Resolve -> clean Layout -> Boundary/Essential/Hosts -> compatible Surface -> Material -> Assembly')
    root.tree.is_modifier=True
    original_inputs={('Surface Seed' if item.name=='Seed' else item.name):item for item in declared_sockets(source,'INPUT')}
    for item in declared_sockets(root.tree,'INPUT'):
        original=original_inputs.get(item.name)
        if original is not None:
            for field in ('min_value','max_value','description'):
                if hasattr(item,field) and hasattr(original,field):
                    setattr(item,field,getattr(original,field))
    private=root.tree.interface.new_panel('Private acceptance controls',default_closed=True)
    assets=root.tree.interface.new_panel('Registered dependency bindings',default_closed=True)
    for item in declared_sockets(root.tree,'INPUT'):
        if item.name not in DAILY:
            root.tree.interface.move_to_parent(item,assets if item.name in dependencies else private,0)
            item.hide_in_modifier=True
    trees={name:result.tree for name,result in stages.items()}
    calls={name:root.group(tree,name) for name,tree in trees.items()}
    producers={label:'Resolve' for label in spec.values()}
    producers.update({'Raw Body':'Boundary','Raw Essential':'Essential','Raw Required':'Surface','Raw Optional':'Surface',
        'Palette Choice':'Surface','Body Shell':'Material','Essential Structure':'Material','Required Surface':'Material',
        'Optional Surface':'Material','Hosts':'Hosts','Resolved State':'Resolve'})
    for stage,tree in trees.items():
        tree['pcg_core_stage']=stage.lower()
        for item in declared_sockets(tree,'INPUT'):
            name=item.name
            if name in spec.values() and stage!='Resolve':
                upstream='Resolve' if stage=='Layout' else 'Hosts' if stage=='Surface' else 'Layout'
                root.put(calls[stage].inputs[name],calls[upstream].outputs[name])
            elif name=='Installation Domains':
                root.put(calls[stage].inputs[name],calls['Hosts' if stage=='Surface' else 'Layout'].outputs[name])
            elif name in producers and stage not in ('Resolve','Layout'):
                root.put(calls[stage].inputs[name],calls[producers[name]].outputs[name])
            else:
                root.put(calls[stage].inputs[name],root.input.outputs[name])
    root.put(calls['Assembly'].inputs['Resolved State'],calls['Resolve'].outputs['Resolved State'])
    for name in PUBLIC_OUTPUTS:
        root.out(name,calls['Assembly'].outputs[name])
    positions={'Resolve':(0,0),'Layout':(650,0),'Boundary':(1300,700),'Essential':(1300,0),'Hosts':(1300,-950),
        'Surface':(2000,-950),'Material':(2750,200),'Assembly':(3450,200)}
    root.input.location=(-650,0);root.output.location=(4150,200)
    for name,node in calls.items():
        node.location,node.width=positions[name],340
    root.tree['pcg_core_recipe_id']=recipe
    root.tree['pcg_core_source_id']={1:1,3:2,4:3}[recipe]
    root.tree['pcg_core_rule_version']=1
    root.tree['pcg_core_assets_version']=1
    root.tree['pcg_core_daily_parameters']=json.dumps(DAILY)
    root.tree['pcg_core_reference_scope']=trees['Hosts']['pcg_core_reference_scope']
    return root.tree,{'recipe_id':recipe,'source_id':{1:1,3:2,4:3}[recipe],
        'stages':{name:{'group':tree.name,'nodes':len(tree.nodes),'links':len(tree.links)} for name,tree in trees.items()},
        'frontiers':{name:r.boundaries for name,r in stages.items()},'domain_count':len(plan.domains),
        'source_line_count':len(plan.lines),'dependencies':{name:value.name for name,value in sorted(dependencies.items())},
        'reference_scope':json.loads(trees['Hosts']['pcg_core_reference_scope'])}
