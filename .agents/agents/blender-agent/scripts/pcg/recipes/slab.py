"""Byte-bound modernist slab compiled into eight native recipe stages.

No historical generator import or global final-Index address decoding.  Core
addresses are written on each final realized local branch before its old Join.
"""
import json

from pcg.gn.graph import Graph
from pcg.gn.native_stages_v2 import (NativePlan, declared_sockets, decode_domains,
    extract_configured_stage, forward_spec, interface, ops, pack_domains)

SOURCE_GROUP = 'PCG2V2_BR_MODERNIST_SLAB_TOWER'
SOURCE_SHA = '5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d'
CAPTURE_SHA = 'f102c917bbe2c19086e6ebe0f84d17b3fa164061b56412341848f3c5a9c2b64e'
ROOT_GROUP = 'PCG_Recipe_BR_Slab_v1'
PUBLIC_OUTPUTS = ('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')
SPEC = {13:'Units Hint',16:'Width',19:'Depth',21:'Floor Height',23:'Floors',
        24:'Ground Height',25:'Residential Floors',27:'Roof Level',30:'Structure State',
        31:'Continuous Balconies',32:'Vertical Groups',33:'Threefloor Bands',
        34:'Half Width',35:'Half Depth',36:'Core Width',37:'Core Depth',
        38:'Secondary Core Width',39:'Secondary Core Depth',40:'Core Min X',
        41:'Core Back',43:'Core Top',45:'Rear Min X',53:'Front Bays',
        54:'Dwelling Cell Width',55:'Dwelling Pairs',59:'Front Y',
        1681:'Core Center X',2156:'Access Width',2157:'Access Depth',
        2158:'Access Center Y',2161:'Roof Height',2162:'Access Height',
        2302:'Access Top',2446:'Gallery Groups'}
PORTS = {(i,0):label for i,label in SPEC.items()}
PORTS.update({(2358,0):'Raw Body',(2791,0):'Raw Essential',(2792,0):'Raw Surface',
              (2831,0):'Body Shell',(2832,0):'Essential Structure',(2833,0):'Surface',
              (2838,0):'Hosts',(2830,0):'Resolved State'})
DAILY = ('Footprint Width','Footprint Depth','Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')
DOMAIN_TAG = 'pcg_slab_domain_v1'
MATERIAL_KEYS = ('wall','roof','trim','wood','metal','glass','door','base','secondarywall')
FRONT_FINAL_REALIZES = (498,550,602,979,1031,1083)
HOST_BRANCHES = {242:(0,0,'ground'),1441:(1,0,'residential'),1555:(2,0,'residential'),
                 1667:(3,0,'residential'),1780:(4,1,'residential'),1879:(5,1,'ground'),
                 2088:(6,2,'residential'),2268:(7,3,'roof'),2648:(8,4,'plant0'),2705:(8,4,'plant1')}


def native_plan(audit):
    proposal = audit['native_extraction_proposal']
    if proposal['recipe_id'] != 9 or proposal['canonical_domain_count'] != 43:
        raise ValueError('Accepted slab partition changed')
    selected = proposal['selected_node_indices'] | {'Material':[2831,2832,2833], 'Assembly':[2834,2839]}
    lines = sorted(alias for domain in proposal['domains'] for alias in domain['source_aliases'])
    return {'schema':'pcg-slab-native-address-plan/v1','partition':{
        'proposed_stages':{name:{'selected_nodes':indices} for name,indices in selected.items()},
        'source_mesh_lines':lines,'domains':proposal['domains']},
        'host_final_realizes':FRONT_FINAL_REALIZES,
        'host_branches':{str(k):list(v) for k,v in HOST_BRANCHES.items()},
        'scope':'Exact accepted geometry; local semantic addresses after final repetition, before old Host Join'}


def source_output(result, plan, index):
    return result.tree.nodes[plan.nodes[index]['name']].outputs[0]


def enrich_state(result, plan):
    graph = ops(result.tree)
    state = graph.output.inputs['Resolved State'].links[0].from_socket
    clamped = False
    for field,index,label,kind in (('width',16,'Footprint Width','FLOAT'),('depth',19,'Footprint Depth','FLOAT'),
             ('floors',23,'Floors','INT'),('floor_height',21,'Floor Height','FLOAT'),
             ('roof_height',2161,'Roof Height','FLOAT'),('units',13,'Units','INT')):
        interface(result.tree,label,'INPUT','Int' if kind=='INT' else 'Float')
        actual,asked = source_output(result,plan,index),graph.input.outputs[label]
        state = graph.store(state,'pcg_core_requested_'+field,kind,asked)
        state = graph.store(state,'pcg_core_effective_'+field,kind,actual)
        clamped = graph.boolean('OR',clamped,graph.compare('NOT_EQUAL',asked,actual,kind='FLOAT'))
    for name,kind,value in (('schema_version','INT',1),('rule_version','INT',1),('assets_version','INT',1),
        ('recipe_id','INT',9),('structure_state','INT',source_output(result,plan,30)),
        ('valid','BOOLEAN',True),('error_code','INT',0),('fallback','INT',graph.switch('INT',clamped,0,1))):
        state = graph.store(state,'pcg_core_'+name,kind,value)
    graph.out('Resolved State',state)


def enrich_hosts(result, source, plan):
    graph = ops(result.tree)
    # Constants are explicit resolved inputs; positional fields are evaluated
    # on each actual final branch, not on reused single-floor host prototypes.
    for i,label in SPEC.items():
        interface(result.tree,label,'INPUT',source.nodes[i].outputs[0].bl_idname)
    p = graph.input.outputs
    position = graph.node('GeometryNodeInputPosition','Actual final Host position')
    xyz = graph.node('ShaderNodeSeparateXYZ','Actual final Host axes')
    graph.put(xyz.inputs[0],position.outputs[0])
    x,z = xyz.outputs['X'],xyz.outputs['Z']
    old_role,_ = graph.named('pcg2_host_role','INT')
    core_role = graph.switch('INT',graph.compare('EQUAL',old_role,5),old_role,8)
    nominal,_ = graph.named('pcg2_nominal_size','FLOAT_VECTOR')
    unit = graph.math('FLOOR',graph.math('DIVIDE',graph.math('ADD',x,p['Half Width']),p['Dwelling Cell Width']))
    midpoint = graph.switch('FLOAT',graph.compare('EQUAL',old_role,2),.53,.435)
    residential_floor = graph.math('ADD',1,graph.math('ROUND',graph.math('DIVIDE',
        graph.math('SUBTRACT',graph.math('SUBTRACT',z,p['Ground Height']),graph.math('MULTIPLY',p['Floor Height'],midpoint)),p['Floor Height'])))
    index = graph.node('GeometryNodeInputIndex','Local final branch slot only').outputs[0]
    # Per-row C.facade slot count can be recovered from native dimensions only;
    # the final local Index is used for semantic_slot on explicit branch rows.
    for node_index,(facade,wing,kind) in list(HOST_BRANCHES.items())+[(i,(0,0,'front')) for i in FRONT_FINAL_REALIZES]:
        terminal=result.tree.nodes[plan.nodes[node_index]['name']]
        geometry=terminal.inputs['Geometry'].links[0].from_socket
        if node_index in FRONT_FINAL_REALIZES:
            # Materialize the exact final repeated instances before addressing.
            # The old final Realize becomes an identity on this realized mesh;
            # its original output link and Join sort order remain untouched.
            realized=graph.node('GeometryNodeRealizeInstances','Final repeated semantic address domain '+str(node_index))
            for key in ('Selection','Realize All','Depth'):
                graph.put(realized.inputs[key],terminal.inputs[key].default_value)
            graph.put(realized.inputs['Geometry'],geometry)
            geometry=realized.outputs['Geometry']
            rotation=(0.,0.,0.)
        else:
            rotation=terminal.inputs['Value'].links[0].from_socket if terminal.inputs['Value'].is_linked else tuple(terminal.inputs['Value'].default_value)
        floor = 0 if kind=='ground' else p['Floors'] if kind in ('roof','plant0','plant1') else residential_floor
        actual_unit = unit if facade==0 else -1
        slot = 0 if facade==0 or kind in ('roof','plant0') else 1 if kind=='plant1' else index
        # Separate branch identity plus local Index is stable under joins and
        # makes no unsupported household assignment for service/core facades.
        opening = graph.math('ADD',graph.math('MULTIPLY',floor,p['Front Bays']),unit) if facade==0 else index
        opening = -1 if kind.startswith('plant') else opening
        family = graph.switch('INT',graph.compare('EQUAL',old_role,1),2,1)
        family = graph.switch('INT',graph.compare('EQUAL',old_role,5),family,-1)
        for name,kind_value,value in (
            ('schema_version','INT',1),('recipe_id','INT',9),('facade','INT',facade),('wing','INT',wing),
            ('unit','INT',actual_unit),('floor','INT',floor),('semantic_slot','INT',slot),
            ('role','INT',core_role),('family_id','INT',family),('support_slot','INT',-1),
            ('opening_slot','INT',opening),('roof_slot','INT',0 if kind in ('roof','plant0','plant1') else -1),
            ('anchor_kind','INT',2 if kind.startswith('plant') else 0),('address_valid','BOOLEAN',facade==0),
            ('unit_applicable','BOOLEAN',facade==0),
            ('rotation','FLOAT_VECTOR',rotation),('nominal_size','FLOAT_VECTOR',nominal),
            ('position','FLOAT_VECTOR',position.outputs[0]),
            ('clearance','FLOAT_VECTOR',graph.vector(0,0,0))):
            geometry = graph.store(geometry,'pcg_core_'+name,kind_value,value)
        graph.put(terminal.inputs['Geometry'],geometry)
    geometry = graph.output.inputs['Hosts'].links[0].from_socket
    interface(result.tree,'Opening Slots','OUTPUT','Geometry')
    split = graph.node('GeometryNodeSeparateGeometry','Actual recessed openings only',domain='POINT')
    graph.put(split.inputs['Geometry'],geometry)
    graph.put(split.inputs['Selection'],graph.boolean('OR',graph.compare('EQUAL',old_role,1),graph.compare('EQUAL',old_role,2)))
    graph.out('Opening Slots',split.outputs['Selection'])
    interface(result.tree,'Reservation Domains','OUTPUT','Geometry')
    graph.out('Reservation Domains',split.outputs['Inverted'])
    interface(result.tree,'Installation Domains','OUTPUT','Geometry')
    graph.out('Installation Domains',p['Installation Domains'])
    forward_spec(result,source,SPEC)
    result.tree['pcg_core_host_schema'] = 'hosts.v1; installed surface families1 window/2 door; native plant family-1; openings anchor_kind0 nominal center, plant anchor_kind2 bearing-base center'
    result.tree['pcg_core_reference_scope'] = json.dumps({
        'facades':{'0':'front dwelling/lobby','1':'rear residential between cores','2':'left end','3':'right end',
                   '4':'primary service core','5':'rear service entrance','6':'secondary core','7':'roof access','8':'two roof plants'},
        'wing':'0 residential block; 1 primary core; 2 secondary core; 3 roof-access hut; 4 plant reservation',
        'unit':'actual front x-cell; -1 explicit unknown household membership on all other branches',
        'address_valid':'true only front full v1 household tuple; all other unit=-1 branches false with unit_applicable=false; physical facade/floor/slot identity remains explicit',
        'semantic_slot':'front0; roof access0; plants left0/right1; other facade final-local Index (includes floors)',
        'opening_slot':'front floor*FrontBays+unit across six repeated branches; other facade-local final Index, scoped by recipe/wing/facade; plants -1',
        'support_slot':'-1: legacy Hosts never declared balcony/gallery attachments; Support Domains are separate actual member meshes',
        'roof_slot':'0 main actual roof bearing for roof access and plants, -1 elsewhere',
        'anchor_kind':'0 opening nominal center; 2 plant roof bearing-base center, original position unchanged',
        'clearance':'zero vector means unspecified, never a measured free-space certificate',
        'Reservation Domains':'only original two plant bearing points with nominal_size footprint; no extra Hosts or clearance certification'},sort_keys=True)


def enrich_boundary(result,plan):
    graph = ops(result.tree)
    roofs=[]
    for slot,index in enumerate((2331,2344,2357)):
        geometry=source_output(result,plan,index)
        geometry=graph.store(geometry,'pcg_core_roof_slot','INT',slot,domain='FACE')
        roofs.append(graph.store(geometry,'pcg_core_domain_kind','INT',1,domain='FACE'))
    interface(result.tree,'Roof Domains','OUTPUT','Geometry')
    graph.out('Roof Domains',graph.join(*roofs,label='Actual source cap meshes at main, core and access tops'))
    result.tree['pcg_core_roof_scope']='domain_kind1=actual horizontal source roof cap faces; roof_slot0 main roof,1 primary core top,2 access hut top; no canonical Host role code'


def enrich_essential(result,plan):
    graph=ops(result.tree)
    supports=[]
    # These are whole actual installed support assemblies including guards,
    # not fabricated points, planes, measured clearances or interchangeable hosts.
    for slot,index in enumerate((726,1207,1335,1336,2472,2497)):
        geometry=source_output(result,plan,index)
        geometry=graph.store(geometry,'pcg_core_support_slot','INT',slot,domain='FACE')
        supports.append(graph.store(geometry,'pcg_core_domain_kind','INT',2,domain='FACE'))
    interface(result.tree,'Support Domains','OUTPUT','Geometry')
    graph.out('Support Domains',graph.join(*supports,label='Actual installed balcony/gallery/bracket support assemblies'))
    result.tree['pcg_core_support_scope']='domain_kind2=actual complete support assembly mesh; slots0/1 paired vertical balcony packages,2 continuous balcony,3 third-floor bands,4 rear grouped access with remainder,5 rear brackets; no canonical Host role, point host or clearance certificate'


def enrich_material(result):
    import bpy
    graph=ops(result.tree)
    materials={}
    for role,key in enumerate(MATERIAL_KEYS):
        name=SOURCE_GROUP+'_'+key
        material=bpy.data.materials.get(name)
        if material is not None:materials[name]=(material,role)
    if not all(SOURCE_GROUP+'_'+key in materials for key in ('wall','roof','trim','metal','base','secondarywall')):
        raise ValueError('Registered source material roles missing')
    for stream in ('Body Shell','Essential Structure','Surface'):
        geometry=graph.output.inputs[stream].links[0].from_socket
        role=-1
        for name,(material,ordinal) in sorted(materials.items()):
            label='Material: '+name
            interface(result.tree,label,'INPUT','Material',material)
            select=graph.node('GeometryNodeMaterialSelection',stream+': explicit registered material role')
            graph.put(select.inputs['Material'],graph.input.outputs[label])
            role=graph.switch('INT',select.outputs['Selection'],role,ordinal)
        graph.out(stream,graph.store(geometry,'pcg_core_material_role','INT',role,domain='FACE'))
    return {'Material: '+name:row[0] for name,row in materials.items()}


def compile_recipe(source,capture,address_plan):
    plan=NativePlan(source,capture,address_plan,ports=PORTS)
    wanted={'Resolve':{**{(i,0):label for i,label in SPEC.items()},(2830,0):'Resolved State'},
        'Layout':{(d['canonical_source'],0):f'Domain {d["id"]:02d}' for d in plan.domains},
        'Boundary':{(2358,0):'Raw Body'},'Essential':{(2791,0):'Raw Essential'},
        'Surface':{(2792,0):'Raw Surface'},'Hosts':{(2838,0):'Hosts'},
        'Material':{(2831,0):'Body Shell',(2832,0):'Essential Structure',(2833,0):'Surface'},
        'Assembly':{(2834,0):'Details',(2839,0):'Geometry'}}
    stages,dependencies={},{}
    for name in ('Resolve','Layout','Boundary','Essential','Hosts','Surface','Material','Assembly'):
        print('Extracting native slab '+name,flush=True)
        stages[name],pointers=extract_configured_stage(source,plan,name,'PCG_Slab_'+name+'_v1',wanted[name])
        dependencies.update(pointers)
    pack_domains(stages['Layout'],source,plan,DOMAIN_TAG,spec=SPEC)
    for name in ('Boundary','Essential','Hosts','Surface'):decode_domains(stages[name],plan,DOMAIN_TAG)
    enrich_state(stages['Resolve'],plan)
    enrich_hosts(stages['Hosts'],source,plan)
    enrich_boundary(stages['Boundary'],plan)
    enrich_essential(stages['Essential'],plan)
    dependencies.update(enrich_material(stages['Material']))
    assembly=ops(stages['Assembly'].tree)
    for name,upstream in (('Shell','Body Shell'),('Body Shell','Body Shell'),('Essential Structure','Essential Structure'),
                          ('Surface','Surface'),('Hosts','Hosts'),('Resolved State','Resolved State')):
        interface(assembly.tree,upstream,'INPUT','Geometry')
        interface(assembly.tree,name,'OUTPUT','Geometry')
        assembly.out(name,assembly.input.outputs[upstream])
    specs=[(item.name,item.socket_type.removeprefix('NodeSocket'),item.default_value) for item in declared_sockets(source,'INPUT')]
    specs += [(name,'Object' if name.startswith('Object: ') else 'Material',value) for name,value in sorted(dependencies.items())]
    root=Graph(ROOT_GROUP,specs,[(name,'Geometry')for name in PUBLIC_OUTPUTS],
        description='Modernist slab: resolved specification -> deterministic installation domains -> boundary/essential/semantic hosts -> surface -> registered material roles -> original projection')
    root.tree.is_modifier=True
    private=root.tree.interface.new_panel('Private source selector',default_closed=True)
    assets=root.tree.interface.new_panel('Registered dependency bindings',default_closed=True)
    original={item.name:item for item in declared_sockets(source,'INPUT')}
    for item in declared_sockets(root.tree,'INPUT'):
        if item.name in original:
            for field in ('min_value','max_value','description'):
                if hasattr(item,field) and hasattr(original[item.name],field):setattr(item,field,getattr(original[item.name],field))
        if item.name not in DAILY:
            root.tree.interface.move_to_parent(item,assets if item.name in dependencies else private,0)
            if hasattr(item,'hide_in_modifier'):item.hide_in_modifier=True
    trees={name:result.tree for name,result in stages.items()}
    calls={name:root.group(tree,name)for name,tree in trees.items()}
    producers={label:'Resolve' for label in SPEC.values()}
    producers.update({'Raw Body':'Boundary','Raw Essential':'Essential','Raw Surface':'Surface',
        'Body Shell':'Material','Essential Structure':'Material','Surface':'Material','Hosts':'Hosts','Resolved State':'Resolve'})
    for stage,tree in trees.items():
        tree['pcg_core_stage']=stage.lower()
        for item in declared_sockets(tree,'INPUT'):
            name=item.name
            if name in SPEC.values() and stage!='Resolve':
                upstream='Resolve' if stage=='Layout' else 'Hosts' if stage=='Surface' else 'Layout'
                root.put(calls[stage].inputs[name],calls[upstream].outputs[name])
            elif name=='Installation Domains':
                root.put(calls[stage].inputs[name],calls['Hosts' if stage=='Surface' else 'Layout'].outputs[name])
            elif name in producers and stage not in ('Resolve','Layout'):
                root.put(calls[stage].inputs[name],calls[producers[name]].outputs[name])
            else:root.put(calls[stage].inputs[name],root.input.outputs[name])
    for name in PUBLIC_OUTPUTS:root.out(name,calls['Assembly'].outputs[name])
    positions={'Resolve':(0,0),'Layout':(650,0),'Boundary':(1300,700),'Essential':(1300,0),
               'Hosts':(1300,-950),'Surface':(2000,-950),'Material':(2750,200),'Assembly':(3450,200)}
    root.input.location=(-650,0);root.output.location=(4150,200)
    for name,node in calls.items():node.location,node.width=positions[name],340
    root.tree['pcg_core_recipe_id']=9;root.tree['pcg_core_source_id']=5
    root.tree['pcg_core_rule_version']=1;root.tree['pcg_core_assets_version']=1
    root.tree['pcg_core_reference_scope']=trees['Hosts']['pcg_core_reference_scope']
    root.tree['pcg_core_daily_parameters']=json.dumps(DAILY)
    return root.tree,{'recipe_id':9,'source_id':5,'domain_count':43,'source_line_count':143,
        'stages':{name:{'group':tree.name,'nodes':len(tree.nodes),'links':len(tree.links)}for name,tree in trees.items()},
        'frontiers':{name:result.boundaries for name,result in stages.items()},
        'dependencies':{name:value.name for name,value in sorted(dependencies.items())},
        'reference_scope':json.loads(trees['Hosts']['pcg_core_reference_scope']),
        'support_scope':trees['Essential']['pcg_core_support_scope']}
