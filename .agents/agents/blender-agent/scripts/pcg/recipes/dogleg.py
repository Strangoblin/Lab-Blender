"""Byte-bound L apartment compiled into native stages; no legacy generator import."""
import json

from pcg.gn.graph import Graph
from pcg.gn.native_stages_v2 import (NativePlan, declared_sockets, decode_domains,
    extract_configured_stage, forward_spec, interface, ops, pack_domains)

SOURCE_GROUP = 'PCG2V2_EA_JP_DOGLEG_APARTMENT'
SOURCE_SHA = '5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d'
CAPTURE_SHA = 'ba1b43829e0942af08a9f1d1c816f2cc756d1cb9ee70aa5c145989fb71dd3dd8'
ADDRESS_SHA = 'd990276a1e301f3940e3ae9666133eadb8529cc40b26527126c36021a16c52ed'
ROOT_GROUP = 'PCG_Recipe_EA_Dogleg_v1'
PUBLIC_OUTPUTS = ('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')
DAILY = ('Footprint Width','Footprint Depth','Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')
DOMAIN_TAG = 'pcg_dogleg_domain_v1'
KEYS = ('wall','roof','trim','wood','metal','glass','door','base','secondarywall')


def native_partition(audit):
    """Adapt the frozen read-only audit's explicit sets to the generic SDK."""
    original = audit['compiler_plan']
    stages = {name:{'selected_nodes':indices} for name,indices in original['selected_nodes'].items()}
    stages['Material'] = {'selected_nodes':[1697,1698,1699]}
    stages['Assembly'] = {'selected_nodes':[1700,1705]}
    return {'partition':{'proposed_stages':stages,
            'source_mesh_lines':sorted(i for d in original['domains'] for i in d['aliases']),
            'domains':[{'id':d['domain_id'],'canonical_source':d['canonical_source'],
                        'source_aliases':d['aliases']} for d in original['domains']]}}


def enrich_state(result, plan):
    graph = ops(result.tree)
    state = graph.output.inputs['Resolved State'].links[0].from_socket
    clamped = False
    for field,label,index,kind in (('width','Footprint Width',3,'FLOAT'),('depth','Footprint Depth',5,'FLOAT'),
            ('floors','Floors',7,'INT'),('floor_height','Floor Height',9,'FLOAT'),
            ('roof_height','Roof Height',11,'FLOAT'),('units','Units',13,'INT')):
        interface(result.tree,label,'INPUT','Int' if kind=='INT' else 'Float')
        asked = graph.input.outputs[label]
        actual = result.tree.nodes[plan.nodes[index]['name']].outputs[0]
        state = graph.store(state,'pcg_core_requested_'+field,kind,asked)
        state = graph.store(state,'pcg_core_effective_'+field,kind,actual)
        clamped = graph.boolean('OR',clamped,graph.compare('NOT_EQUAL',asked,actual,kind='FLOAT'))
    structure = result.tree.nodes[plan.nodes[21]['name']].outputs[0]
    for name,kind,value in (('schema_version','INT',1),('rule_version','INT',1),('assets_version','INT',1),
            ('recipe_id','INT',7),('structure_state','INT',structure),('valid','BOOLEAN',True),
            ('error_code','INT',0),('fallback','INT',graph.switch('INT',clamped,0,1))):
        state = graph.store(state,'pcg_core_'+name,kind,value)
    graph.out('Resolved State',state)
    result.tree['pcg_core_units_scope'] = 'Effective Units is the source clamped density hint 1..12; Main Bays and Return Bays determine household count.'


def enrich_hosts(result, source, plan, audit, spec):
    graph = ops(result.tree)
    forward_spec(result,source,spec)
    def address(geometry, wing, facade, unit, floor, slot, *, roof=-1):
        legacy_role,_ = graph.named('pcg2_host_role','INT')
        role = -1
        # Frozen contracts.v1 legacy_adapters.recipe7, not source enum reuse.
        for old,canonical in ((0,0),(1,1),(2,2),(3,6),(4,9)):
            role = graph.switch('INT',graph.compare('EQUAL',legacy_role,old),role,canonical)
        # Full tuple is authoritative; encoded opening reference is also unique
        # within accepted bounds (bay<=18, floor<=7, semantic slot<=1).
        opening = graph.math('ADD',graph.math('MULTIPLY',graph.math('ADD',
            graph.math('MULTIPLY',graph.math('ADD',graph.math('MULTIPLY',facade,32),
            graph.math('ADD',unit,1)),16),floor),4),slot)
        opening_role = graph.boolean('OR',graph.compare('EQUAL',role,1),graph.compare('EQUAL',role,2))
        dwelling = graph.compare('GREATER_EQUAL',unit,0)
        for name,kind,value in (('schema_version','INT',1),('recipe_id','INT',7),('wing','INT',wing),
                ('facade','INT',facade),('unit','INT',unit),('floor','INT',floor),('semantic_slot','INT',slot),
                ('role','INT',role),('family_id','INT',graph.switch('INT',opening_role,-1,role)),
                ('address_valid','BOOLEAN',dwelling),('unit_applicable','BOOLEAN',dwelling),
                ('semantic_address_valid','BOOLEAN',True),
                ('anchor_kind','INT',0),('opening_slot','INT',graph.switch('INT',opening_role,-1,opening)),
                ('roof_slot','INT',roof),('support_slot','INT',-1),('support_valid','BOOLEAN',False),
                ('clearance_valid','BOOLEAN',False),('clearance','FLOAT_VECTOR',(0.,0.,0.))):
            geometry = graph.store(geometry,'pcg_core_'+name,kind,value)
        return geometry
    def put_local(transform_index,wing,facade,mid_x,mid_z,slot,width,bays=None):
        transform = result.tree.nodes[plan.nodes[transform_index]['name']]
        socket = transform.inputs['Geometry']
        original = socket.links[0].from_socket
        position = graph.node('GeometryNodeInputPosition',f'Facade {facade} slot {slot}: source local host lattice')
        split = graph.node('ShaderNodeSeparateXYZ',f'Facade {facade}: native local x,z')
        graph.put(split.inputs[0],position.outputs[0])
        local_bay = graph.math('ROUND',graph.math('SUBTRACT',graph.math('DIVIDE',split.outputs['X'],width),mid_x))
        floor = graph.math('ROUND',graph.math('SUBTRACT',graph.math('DIVIDE',split.outputs['Z'],graph.input.outputs['Floor Height']),mid_z))
        unit = -1 if facade>=4 else graph.math('SUBTRACT',graph.math('SUBTRACT',bays,1),local_bay) if facade in (2,3) else local_bay
        enriched = address(original,wing,facade,unit,floor,slot)
        result.tree.links.remove(socket.links[0])
        graph.put(socket,enriched)
    for block in audit['host_addresses']['blocks']:
        width = result.tree.nodes[plan.nodes[block['start']]['name']].outputs[0]
        bays = graph.input.outputs['Main Bays' if block['wing']==0 else 'Return Bays']
        put_local(block['raw_hosts_output'],block['wing'],block['facade'],block['opening_mid_x'],
                  block['opening_mid_z'],0,width,bays)
    for block in audit['host_addresses']['service_windows']:
        width = graph.math('DIVIDE',graph.input.outputs['Main Length' if block['wing']==0 else 'Return Length'],
                           graph.input.outputs['Main Bays' if block['wing']==0 else 'Return Bays'])
        put_local(block['transform_output'],block['wing'],block['facade'],block['opening_mid_x'],
                  block['opening_mid_z'],1,width,graph.input.outputs['Main Bays' if block['wing']==0 else 'Return Bays'])
    # Annotate each single roof/stair stream before state selection and Join.
    for branch in audit['host_addresses']['roof_hosts']['branches']:
        node = result.tree.nodes[plan.nodes[branch['terminal']]['name']]
        outgoing = list(node.outputs[0].links)
        enriched = address(node.outputs[0],0,8,-1,graph.input.outputs['Floors'],0,roof=branch['state'])
        for link in outgoing:
            target = link.to_socket
            result.tree.links.remove(link)
            graph.put(target,enriched)
    node = result.tree.nodes[plan.nodes[1674]['name']]
    outgoing = list(node.outputs[0].links)
    enriched = address(node.outputs[0],0,9,-1,0,0)
    for link in outgoing:
        target = link.to_socket
        if target.is_multi_input:
            # Replacing one link directly changes Join order. Rebuild all
            # original inputs in their Blender multi_input_sort_id order.
            links = sorted(target.links,key=lambda item:item.multi_input_sort_id)
            sources = [enriched if item==link else item.from_socket for item in links]
            for item in list(target.links):
                result.tree.links.remove(item)
            for value in sources:
                graph.put(target,value)
        else:
            result.tree.links.remove(link)
            graph.put(target,enriched)
    geometry = graph.output.inputs['Hosts'].links[0].from_socket
    for name,old in (('rotation','pcg2_orientation'),('nominal_size','pcg2_nominal_size')):
        value,_ = graph.named(old,'FLOAT_VECTOR')
        geometry = graph.store(geometry,'pcg_core_'+name,'FLOAT_VECTOR',value)
    graph.out('Hosts',geometry)
    role,_ = graph.named('pcg_core_role','INT')
    for label,selection in (('Opening Slots',graph.boolean('OR',graph.compare('EQUAL',role,1),graph.compare('EQUAL',role,2))),
                            ('Roof Slots',graph.compare('EQUAL',role,6)),('Access Reservations',graph.compare('EQUAL',role,9))):
        interface(result.tree,label,'OUTPUT','Geometry')
        separate = graph.node('GeometryNodeSeparateGeometry',label+': actual native host subset',domain='POINT')
        graph.put(separate.inputs['Geometry'],geometry)
        graph.put(separate.inputs['Selection'],selection)
        graph.out(label,separate.outputs['Selection'])
    interface(result.tree,'Installation Domains','OUTPUT','Geometry')
    graph.out('Installation Domains',graph.input.outputs['Installation Domains'])
    scope = {'anchor':'0 = original nominal center, unchanged legacy positions',
        'family_id':'recipe scoped opening role1/2 only; required native roof/stair -1 because no surface catalogue family',
        'role_map':'contracts.v1 recipe7 explicit source0->0,1->1,2->2,3->6 roof_service,4->9 stair_domain; unknown -1',
        'unit':'living forward; access+service reversed; end/core/roof/stair unit -1',
        'address_valid':'v1 household address valid iff unit>=0; unit_applicable false for deliberate non-household unit -1; semantic_address_valid certifies the complete scoped tuple including that explicit n/a membership',
        'opening_slot':'unique encoded tuple of real window/door; Opening Slots subset contains actual source holes',
        'roof_slot':'state0/1/2 identifies one original main-roof host; Roof Slots is a host reference, not full roof plane geometry',
        'support_slot':'-1 with support_valid false; no attachment support certification',
        'clearance':'zero vector with clearance_valid false, explicitly unknown',
        'Access Reservations':'one actual stair host center + nominal_size; native occupied access envelope, no Boolean or free-volume claim'}
    result.tree['pcg_core_reference_scope'] = json.dumps(scope,sort_keys=True)
    result.tree['pcg_core_host_schema'] = 'hosts.v1; anchor_kind0 nominal center; local semantic addresses before Transform/Join'


def material_roles(result):
    import bpy
    graph = ops(result.tree)
    materials = {}
    for ordinal,key in enumerate(KEYS):
        name = SOURCE_GROUP+'_'+key
        material = bpy.data.materials.get(name)
        if material is not None:
            materials['Material: '+name] = material,ordinal
    if not materials:
        raise ValueError('No registered source materials')
    for stream in ('Body Shell','Essential Structure','Surface'):
        geometry = graph.output.inputs[stream].links[0].from_socket
        role = -1
        for label,(material,ordinal) in sorted(materials.items()):
            interface(result.tree,label,'INPUT','Material',material)
            select = graph.node('GeometryNodeMaterialSelection',stream+': explicit '+KEYS[ordinal])
            graph.put(select.inputs['Material'],graph.input.outputs[label])
            role = graph.switch('INT',select.outputs['Selection'],role,ordinal)
        graph.out(stream,graph.store(geometry,'pcg_core_material_role','INT',role,domain='FACE'))
    result.tree['pcg_core_material_policy'] = 'Preserve original upstream explicit material sockets and pcg2_role; add registered material roles without changing mesh or native material table'
    return {name:value[0] for name,value in materials.items()}


def compile_recipe(source,capture,audit):
    spec = {int(index):name for index,name in audit['compiler_plan']['spec'].items()}
    ports = {(index,0):name for index,name in spec.items()}
    ports.update({(970,0):'Raw Body',(1675,0):'Raw Essential',(1676,0):'Raw Surface',
        (1697,0):'Body Shell',(1698,0):'Essential Structure',(1699,0):'Surface'})
    plan = NativePlan(source,capture,native_partition(audit),ports=ports)
    wanted = {'Resolve':{**{(index,0):label for index,label in spec.items()},(1696,0):'Resolved State'},
        'Layout':{(domain['canonical_source'],0):f'Domain {domain["id"]:02d}' for domain in plan.domains},
        'Boundary':{(970,0):'Raw Body'},'Essential':{(1675,0):'Raw Essential'},
        'Hosts':{(1704,0):'Hosts'},'Surface':{(1676,0):'Raw Surface'},
        'Material':{(1697,0):'Body Shell',(1698,0):'Essential Structure',(1699,0):'Surface'},
        'Assembly':{(1700,0):'Details',(1705,0):'Geometry'}}
    stages,dependencies = {},{}
    for name in ('Resolve','Layout','Boundary','Essential','Hosts','Surface','Material','Assembly'):
        print('Extracting native dogleg stage '+name,flush=True)
        stages[name],pointers = extract_configured_stage(source,plan,name,'PCG_Dogleg_'+name+'_v1',wanted[name])
        dependencies.update(pointers)
    pack_domains(stages['Layout'],source,plan,DOMAIN_TAG,spec=spec)
    for name in ('Boundary','Essential','Hosts','Surface'):
        decode_domains(stages[name],plan,DOMAIN_TAG)
    enrich_state(stages['Resolve'],plan)
    enrich_hosts(stages['Hosts'],source,plan,audit,spec)
    dependencies.update(material_roles(stages['Material']))
    assembly = ops(stages['Assembly'].tree)
    for name in ('Body Shell','Essential Structure','Surface','Hosts','Resolved State'):
        interface(assembly.tree,name,'INPUT','Geometry')
        interface(assembly.tree,name,'OUTPUT','Geometry')
        assembly.out(name,assembly.input.outputs[name])
    interface(assembly.tree,'Shell','OUTPUT','Geometry')
    assembly.out('Shell',assembly.input.outputs['Body Shell'])
    specs = [(item.name,item.socket_type.removeprefix('NodeSocket'),item.default_value) for item in declared_sockets(source,'INPUT')]
    specs += [(name,'Object' if name.startswith('Object: ') else 'Material',value) for name,value in sorted(dependencies.items())]
    root = Graph(ROOT_GROUP,specs,[(name,'Geometry') for name in PUBLIC_OUTPUTS],
        description='Dogleg apartment: resolve -> clean installation domains -> boundary/essential/local addressed hosts -> surface -> explicit materials -> original ordered assembly')
    root.tree.is_modifier = True
    originals = {item.name:item for item in declared_sockets(source,'INPUT')}
    private = root.tree.interface.new_panel('Private source controls',default_closed=True)
    assets = root.tree.interface.new_panel('Registered dependency bindings',default_closed=True)
    for item in declared_sockets(root.tree,'INPUT'):
        if item.name in originals:
            original = originals[item.name]
            for field in ('min_value','max_value','description'):
                if hasattr(original,field) and hasattr(item,field):
                    setattr(item,field,getattr(original,field))
        if item.name not in DAILY:
            root.tree.interface.move_to_parent(item,assets if item.name in dependencies else private,0)
            item.hide_in_modifier = True
    trees = {name:result.tree for name,result in stages.items()}
    calls = {name:root.group(tree,name) for name,tree in trees.items()}
    producers = {label:'Resolve' for label in spec.values()}
    producers.update({'Raw Body':'Boundary','Raw Essential':'Essential','Raw Surface':'Surface',
        'Body Shell':'Material','Essential Structure':'Material','Surface':'Material','Hosts':'Hosts','Resolved State':'Resolve'})
    for stage,tree in trees.items():
        tree['pcg_core_stage'] = stage.lower()
        for item in declared_sockets(tree,'INPUT'):
            name = item.name
            if name in spec.values() and stage!='Resolve':
                upstream = 'Resolve' if stage=='Layout' else 'Hosts' if stage=='Surface' else 'Layout'
                root.put(calls[stage].inputs[name],calls[upstream].outputs[name])
            elif name=='Installation Domains':
                root.put(calls[stage].inputs[name],calls['Hosts' if stage=='Surface' else 'Layout'].outputs[name])
            elif name in producers and stage not in ('Resolve','Layout'):
                root.put(calls[stage].inputs[name],calls[producers[name]].outputs[name])
            else:
                root.put(calls[stage].inputs[name],root.input.outputs[name])
    for name in PUBLIC_OUTPUTS:
        root.out(name,calls['Assembly'].outputs[name])
    positions = {'Resolve':(0,0),'Layout':(650,0),'Boundary':(1300,700),'Essential':(1300,0),
                 'Hosts':(1300,-950),'Surface':(2000,-950),'Material':(2750,200),'Assembly':(3450,200)}
    root.input.location=(-650,0)
    root.output.location=(4150,200)
    for name,node in calls.items():
        node.location,node.width = positions[name],340
    for name,value in (('recipe_id',7),('source_id',4),('rule_version',1),('assets_version',1)):
        root.tree['pcg_core_'+name] = value
    root.tree['pcg_core_daily_parameters'] = json.dumps(DAILY)
    root.tree['pcg_core_reference_scope'] = trees['Hosts']['pcg_core_reference_scope']
    return root.tree,{'recipe_id':7,'source_id':4,'domain_count':21,'source_line_count':84,
        'stages':{name:{'group':tree.name,'nodes':len(tree.nodes),'links':len(tree.links)} for name,tree in trees.items()},
        'frontiers':{name:result.boundaries for name,result in stages.items()},
        'dependencies':{name:value.name for name,value in sorted(dependencies.items())},
        'reference_scope':json.loads(trees['Hosts']['pcg_core_reference_scope']),
        'contact_debt':audit['contact_debt']}
