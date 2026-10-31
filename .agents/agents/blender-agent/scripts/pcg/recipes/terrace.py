"""Accepted first-batch terrace compiled into eight native, explicit stages."""
import json

from pcg.gn.graph import Graph
from pcg.gn.native_stages_v2 import (NativePlan, declared_sockets, decode_domains,
    extract_configured_stage, forward_spec, interface, ops, pack_domains)

SOURCE_GROUP = 'PCGS_Profile_00_VictorianTerrace'
SOURCE_SHA = '5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d'
CAPTURE_SHA = 'c29bc657edf3b23e757a9c1d1d57a7ecdbdbd1928d9e0fdd28f89155469fc253'
ADDRESS_SHA = 'b52817c3aff32cd28a9d8779b70a095410edd808e85c00a5b7831c1f9c0405b0'
ROOT_GROUP = 'PCG_Recipe_BR_Terrace_v1'
PUBLIC_OUTPUTS = ('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')
SPEC = {3:'Units',5:'Floors',9:'Width',11:'Depth',13:'Floor Height',15:'Roof Height',16:'Unit Width',
        103:'Valid',128:'Candidate ID',140:'Roof',141:'Bay',142:'Balcony',143:'Wing',144:'Gables',145:'Eaves',
        146:'Setback',147:'Mechanical',148:'Density',166:'Error'}
DOMAIN_TAG = 'pcg_terrace_domain_v1'
PORTS = {(index,0):name for index,name in SPEC.items()}
PORTS.update({(389,0):'Raw Body', (422,0):'Raw Essential', (3446,0):'Raw Required',
              (3447,0):'Raw Optional', (3451,0):'Palette Choice',
              (3648,0):'Body Shell',(3649,0):'Essential Structure',
              (3650,0):'Required Surface',(3651,0):'Optional Surface',(3653,0):'Hosts'})
KEYS = ('wall','roof','trim','wood','metal','glass','door','base','secondarywall')
DAILY = ('Width','Depth','Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')


def source_output(result, plan, index):
    return result.tree.nodes[plan.nodes[index]['name']].outputs[0]


def enrich_state(result, plan):
    graph = ops(result.tree)
    state = graph.output.inputs['Resolved State'].links[0].from_socket
    fields = {'width':(9,'Width','FLOAT'), 'depth':(11,'Depth','FLOAT'),
              'floors':(5,'Floors','INT'), 'floor_height':(13,'Floor Height','FLOAT'),
              'roof_height':(15,'Roof Height','FLOAT'), 'units':(3,'Units','INT')}
    clamped = False
    for field,(index,label,kind) in fields.items():
        interface(result.tree,label,'INPUT','Int' if kind == 'INT' else 'Float')
        actual = source_output(result,plan,index)
        asked = graph.input.outputs[label]
        state = graph.store(state,'pcg_core_requested_'+field,kind,asked)
        state = graph.store(state,'pcg_core_effective_'+field,kind,actual)
        clamped = graph.boolean('OR',clamped,graph.compare('NOT_EQUAL',asked,actual,kind='FLOAT'))
    for name,kind,value in (
        ('schema_version','INT',1),('rule_version','INT',1),('assets_version','INT',1),
        ('recipe_id','INT',0),('structure_state','INT',source_output(result,plan,128)),
        ('valid','BOOLEAN',source_output(result,plan,103)),('error_code','INT',source_output(result,plan,166)),
        ('fallback','INT',graph.switch('INT',clamped,0,1))):
        state = graph.store(state,'pcg_core_'+name,kind,value)
    graph.out('Resolved State',state)


def enrich_hosts(result, source, plan):
    graph = ops(result.tree)
    geometry = graph.output.inputs['Hosts'].links[0].from_socket
    # Existing source fields are already captured on 36 separate local unit
    # domains before floor gates, state choice or Join. Copy those addresses;
    # never decode the final Index or infer zero from a missing attribute.
    for name,kind,old in (
        ('facade','INT','facade_id'),('unit','INT','unit_id'),('floor','INT','floor_id'),
        ('semantic_slot','INT','semantic_slot'),('role','INT','host_role'),
        ('rotation','FLOAT_VECTOR','orientation'),('nominal_size','FLOAT_VECTOR','nominal_size'),
        ('family_id','INT','allowed_family'),('support_slot','INT','support_id'),
        ('opening_slot','INT','opening_id'),('roof_slot','INT','roof_plane_id')):
        value,_ = graph.named(old,kind,label='Explicit source '+old+' projection')
        geometry = graph.store(geometry,'pcg_core_'+name,kind,value)
    scalar,_ = graph.named('clearance','FLOAT')
    geometry = graph.store(geometry,'pcg_core_clearance','FLOAT_VECTOR',graph.vector(scalar,scalar,scalar))
    for name,kind,value in (('schema_version','INT',1),('recipe_id','INT',0),('wing','INT',0),
                            ('address_valid','BOOLEAN',True),('anchor_kind','INT',1)):
        geometry = graph.store(geometry,'pcg_core_'+name,kind,value)
    graph.out('Hosts',geometry)
    interface(result.tree,'Opening Slots','OUTPUT','Geometry')
    roles,_ = graph.named('host_role','INT')
    opening = graph.node('GeometryNodeSeparateGeometry','Real recessed window and entrance references',domain='POINT')
    graph.put(opening.inputs['Geometry'],geometry)
    graph.put(opening.inputs['Selection'],graph.boolean('OR',graph.compare('EQUAL',roles,1),graph.compare('EQUAL',roles,2)))
    graph.out('Opening Slots',opening.outputs['Selection'])
    interface(result.tree,'Installation Domains','OUTPUT','Geometry')
    graph.out('Installation Domains',graph.input.outputs['Installation Domains'])
    forward_spec(result,source,SPEC)
    result.tree['pcg_core_host_schema'] = 'hosts.v1 + anchor_kind1=nominal lower edge/base center; recipe0 family1 sash/2 entrance/105 chimney'
    result.tree['pcg_core_host_anchor_schema'] = json.dumps({'attribute':'pcg_core_anchor_kind','kind':1,
        'position':'original lower opening center / roof attachment base, never shifted',
        'axes':{'X':'local facade tangent','Y':'inward','Z':'up'},
        'source_catalog':'pcg.facade-opening.bottom-centre.v2 / chimney base Z=0',
        'center_installer':'requires explicit local +nominal_size.z/2 conversion; public Hosts stay legacy'},sort_keys=True)
    result.tree['pcg_core_reference_scope'] = json.dumps({'support_slot':'original support_id; all -1',
        'opening_slot':'original encoded opening_id; Opening Slots output carries the actual recessed window/entry identities',
        'roof_slot':'recipe0 roof_plane_id0=continuous gable; -1 elsewhere; no generic Roof Domain certification',
        'clearance':'explicit isotropic compatibility projection of original scalar; not a measured clearance volume',
        'unit':'front/rear dwelling index; facade4 slot50 party-boundary index0..Units'},sort_keys=True)


def registered_material_roles(source):
    """Read only explicit byte-bound palette names; never infer slots by order."""
    import bpy
    by_name = {}
    for prefix,keys in (('PCGV_VictorianTerrace_',KEYS),('Reference_BR_Terrace_',KEYS[:8])):
        for ordinal,key in enumerate(keys):
            name = prefix+key
            value = bpy.data.materials.get(name)
            if value is None:
                raise ValueError('Missing registered original role '+name)
            by_name[name] = (value,ordinal)
    # The source's three coordinated palette families tint wall/roof/trim/door
    # only; exact names are tied to SOURCE_SHA, no string heuristic at runtime.
    for prefix in ('PCGV_VictorianTerrace_','Reference_BR_Terrace_'):
        for key in ('wall','roof','trim','door'):
            for variant in range(3):
                name = f'PCGV_Palette_0_{variant}_{prefix}{key}.001'
                value = bpy.data.materials.get(name)
                if value is None:
                    raise ValueError('Missing registered palette role '+name)
                by_name[name] = value,KEYS.index(key)
    # Catalogues certify the lower-edge/base datum independently of host math.
    chimney = source.nodes[3072].inputs['Object'].default_value
    catalog = json.loads(chimney['pcg_part_catalog_json'])
    if catalog['origin'] != 'host plane Y=0 and nominal lower edge/base Z=0':
        raise ValueError('Chimney asset datum differs from registered anchor_kind1')
    return by_name


def enrich_material(result, role_materials):
    graph = ops(result.tree)
    for stream in ('Body Shell','Essential Structure','Required Surface','Optional Surface'):
        geometry = graph.output.inputs[stream].links[0].from_socket
        role = -1
        for name,(material,ordinal) in sorted(role_materials.items()):
            label = 'Material: '+name
            interface(result.tree,label,'INPUT','Material',material)
            select = graph.node('GeometryNodeMaterialSelection',stream+': registered role '+str(ordinal))
            graph.put(select.inputs['Material'],graph.input.outputs[label])
            role = graph.switch('INT',select.outputs['Selection'],role,ordinal)
        graph.out(stream,graph.store(geometry,'pcg_core_material_role','INT',role,domain='FACE'))
    result.tree['pcg_core_material_policy'] = 'Exact original palette replacement order plus explicit registered role lookup; no random draw or geometry repair'


def compile_recipe(source, capture, address_plan):
    plan = NativePlan(source,capture,address_plan,ports=PORTS,public_names={'Seed':'Surface Seed'})
    wanted = {'Resolve':{**{(index,0):label for index,label in SPEC.items()},(3710,0):'Resolved State'},
              'Layout':{(domain['canonical_source'],0):f'Domain {domain["id"]:02d}' for domain in plan.domains},
              'Boundary':{(389,0):'Raw Body'}, 'Essential':{(422,0):'Raw Essential'},
              'Surface':{(3446,0):'Raw Required',(3447,0):'Raw Optional',(3451,0):'Palette Choice'},
              'Hosts':{(3653,0):'Hosts'},
              'Material':{(3648,0):'Body Shell',(3649,0):'Essential Structure',
                          (3650,0):'Required Surface',(3651,0):'Optional Surface'},
              'Assembly':{(3658,0):'Geometry',(3659,0):'Shell',(3660,0):'Body Shell',
                          (3661,0):'Details',(3662,0):'Essential Structure',(3663,0):'Surface',(3664,0):'Hosts'}}
    stages, dependencies = {}, {}
    for name in ('Resolve','Layout','Boundary','Essential','Hosts','Surface','Material','Assembly'):
        print('Extracting native terrace stage '+name,flush=True)
        stages[name], pointers = extract_configured_stage(source,plan,name,'PCG_Terrace_'+name+'_v1',wanted[name])
        dependencies.update(pointers)
    pack_domains(stages['Layout'],source,plan,DOMAIN_TAG,spec=SPEC)
    for name in ('Boundary','Essential','Hosts','Surface'):
        decode_domains(stages[name],plan,DOMAIN_TAG)
    enrich_state(stages['Resolve'],plan)
    enrich_hosts(stages['Hosts'],source,plan)
    materials = registered_material_roles(source)
    enrich_material(stages['Material'],materials)
    dependencies.update({'Material: '+name:value[0] for name,value in materials.items()})
    assembly = ops(stages['Assembly'].tree)
    interface(assembly.tree,'Resolved State','INPUT','Geometry')
    interface(assembly.tree,'Resolved State','OUTPUT','Geometry')
    assembly.out('Resolved State',assembly.input.outputs['Resolved State'])
    specs = []
    for item in declared_sockets(source,'INPUT'):
        name = 'Surface Seed' if item.name == 'Seed' else item.name
        default = True if name == 'Structure Variation' else 1 if name == 'Wing Mode' else item.default_value
        specs.append((name,item.socket_type.removeprefix('NodeSocket'),default))
    specs += [(name,'Object' if name.startswith('Object: ') else 'Material',value)
              for name,value in sorted(dependencies.items())]
    root = Graph(ROOT_GROUP,specs,[(name,'Geometry') for name in PUBLIC_OUTPUTS],
                 description='Victorian terrace: resolve -> clean domains -> boundary/essential/semantic hosts -> compatible surface and palette choice -> materials -> projection')
    root.tree.is_modifier = True
    original_inputs = {('Surface Seed' if item.name == 'Seed' else item.name):item
                       for item in declared_sockets(source,'INPUT')}
    for item in declared_sockets(root.tree,'INPUT'):
        original = original_inputs.get(item.name)
        if original is not None:
            for field in ('min_value','max_value','description'):
                if hasattr(original,field) and hasattr(item,field):
                    setattr(item,field,getattr(original,field))
    private = root.tree.interface.new_panel('Private acceptance controls',default_closed=True)
    assets = root.tree.interface.new_panel('Registered dependency bindings',default_closed=True)
    for item in declared_sockets(root.tree,'INPUT'):
        if item.name not in DAILY:
            root.tree.interface.move_to_parent(item,assets if item.name in dependencies else private,0)
            if hasattr(item,'hide_in_modifier'):
                item.hide_in_modifier = True
    trees = {name:result.tree for name,result in stages.items()}
    for name,tree in trees.items():
        tree['pcg_core_stage'] = name.lower()
    calls = {name:root.group(tree,name) for name,tree in trees.items()}
    producers = {label:'Resolve' for label in SPEC.values()}
    producers.update({'Raw Body':'Boundary','Raw Essential':'Essential','Raw Required':'Surface',
                     'Raw Optional':'Surface','Palette Choice':'Surface','Body Shell':'Material',
                     'Essential Structure':'Material','Required Surface':'Material','Optional Surface':'Material',
                     'Hosts':'Hosts','Resolved State':'Resolve'})
    for stage,tree in trees.items():
        for item in declared_sockets(tree,'INPUT'):
            name = item.name
            if name in SPEC.values() and stage != 'Resolve':
                upstream = 'Resolve' if stage == 'Layout' else 'Hosts' if stage == 'Surface' else 'Layout'
                root.put(calls[stage].inputs[name],calls[upstream].outputs[name])
            elif name == 'Installation Domains':
                root.put(calls[stage].inputs[name],calls['Hosts' if stage == 'Surface' else 'Layout'].outputs[name])
            elif name in producers and stage not in ('Resolve','Layout'):
                root.put(calls[stage].inputs[name],calls[producers[name]].outputs[name])
            else:
                root.put(calls[stage].inputs[name],root.input.outputs[name])
    root.put(calls['Assembly'].inputs['Resolved State'],calls['Resolve'].outputs['Resolved State'])
    for name in PUBLIC_OUTPUTS:
        root.out(name,calls['Assembly'].outputs[name])
    positions = {'Resolve':(0,0),'Layout':(650,0),'Boundary':(1300,700),
                 'Essential':(1300,0),'Hosts':(1300,-950),'Surface':(2000,-950),
                 'Material':(2750,200),'Assembly':(3450,200)}
    root.input.location=(-650,0)
    root.output.location=(4150,200)
    for name,node in calls.items():
        node.location, node.width = positions[name],340
    root.tree['pcg_core_recipe_id'] = 0
    root.tree['pcg_core_source_id'] = 0
    root.tree['pcg_core_rule_version'] = 1
    root.tree['pcg_core_assets_version'] = 1
    root.tree['pcg_core_host_origin'] = 'anchor_kind1: source nominal lower edge/base center; recipe-scoped family IDs'
    root.tree['pcg_core_reference_scope'] = trees['Hosts']['pcg_core_reference_scope']
    root.tree['pcg_core_daily_parameters'] = json.dumps(DAILY)
    return root.tree, {'recipe_id':0,'source_id':0,'domain_count':37,'source_line_count':91,
        'stages':{name:{'group':tree.name,'nodes':len(tree.nodes),'links':len(tree.links)} for name,tree in trees.items()},
        'frontiers':{name:result.boundaries for name,result in stages.items()},
        'dependencies':{name:value.name for name,value in sorted(dependencies.items())},
        'reference_scope':json.loads(trees['Hosts']['pcg_core_reference_scope'])}
