"""Compile the accepted British paired house into eight native GN stages.

The source leaf is a byte-bound input. No old builder is imported or called.
Source RNA is copied through an audited frontier compiler. Clean MeshLine
domains are shared by exact expression identity, separated before any Index
field evaluation, and stripped of transport tags. Only Surface draws surface
random choices. Boundary alone owns caps, the 20mm bay overlap, rounding,
exact Boolean and final 10um weld.
"""
from collections import defaultdict
import json

from pcg.gn.extract import InputCut, OutputCut, SocketRef, extract_stage
from pcg.gn.graph import Graph
from pcg.recipes.semi_plan import (Plan, SPEC, SINKS, ROOT_GROUP, PUBLIC_OUTPUTS,
                                  MATERIAL_KEYS, MATERIAL_NAMES)

DOMAIN_TAG = 'pcg_semi_domain_v1'


def ops(tree):
    graph = Graph.__new__(Graph)
    graph.tree, graph.count = tree, len(tree.nodes)
    graph.input = next(node for node in tree.nodes if node.type == 'GROUP_INPUT')
    graph.output = next(node for node in tree.nodes if node.type == 'GROUP_OUTPUT')
    return graph


def interface(tree, name, direction, kind, default=None):
    matches = [s for s in tree.interface.items_tree if s.item_type == 'SOCKET'
               and s.in_out == direction and s.name == name]
    if matches:
        return matches[0]
    socket = tree.interface.new_socket(name=name, in_out=direction, socket_type='NodeSocket'+kind)
    if direction == 'INPUT' and kind in ('Float', 'Int', 'Bool', 'Vector'):
        socket.force_non_field = True
    if default is not None:
        socket.default_value = default
    return socket


def remove_interface(tree, name, direction):
    for item in list(tree.interface.items_tree):
        if item.item_type == 'SOCKET' and item.in_out == direction and item.name == name:
            tree.interface.remove(item)


def ref(source, index, direction='OUTPUT', socket=0):
    return SocketRef(source.nodes[index].name, direction, socket)


def palette(source):
    import bpy
    prefix = 'PCG2V2_BR_SEMI_DETACHED_'
    result = {key: bpy.data.materials.get(prefix+key) for key in MATERIAL_KEYS}
    if any(value is None for value in result.values()):
        raise ValueError('Incomplete source palette')
    # Explicit source dependency check, never discover cap materials by scanning
    # current stages, picking the first ObjectInfo, or guessing a slot index.
    for node in source.nodes:
        if node.bl_idname == 'GeometryNodeObjectInfo':
            obj = node.inputs['Object'].default_value
            if obj is None or obj.type != 'MESH':
                raise ValueError('Expected a registered mesh template')
            if list(obj.data.materials) != [result[key] for key in MATERIAL_KEYS]:
                raise ValueError('Source template palette differs from registered roles')
    return result


def extract(source, plan, stage, materials):
    selected = plan.selected[stage]
    inputs_by_source = defaultdict(list)
    for edge in plan.links:
        if edge['to']['node'] in selected and edge['from']['node'] not in selected:
            inputs_by_source[edge['from']['node'], edge['from']['socket']].append(edge['to'])
    inputs, input_names = [], {}
    for (index, socket), targets in sorted(inputs_by_source.items()):
        original = source.nodes[index].outputs[socket]
        if index == 0:
            name = original.name
        elif index in SPEC:
            name = SPEC[index]
        elif index in plan.lines:
            name = f'Anchor {index:05d}'
        else:
            raise ValueError(f'Unexpected {stage} frontier: {index}/{socket}')
        inputs.append(InputCut(name, original.bl_idname, ref(source,index,socket=socket),
                              tuple(ref(source,t['node'],'INPUT',t['socket']) for t in targets),
                              non_field=original.bl_idname != 'NodeSocketGeometry'))
        input_names[index, socket] = name
    # Every early material constant becomes a role socket. Caps have their own
    # explicit input so a component/palette change cannot silently alter sealing.
    mat_targets = defaultdict(list)
    for index in sorted(selected):
        node = source.nodes[index]
        if node.bl_idname == 'GeometryNodeSetMaterial':
            target = node.inputs['Material']
            if target.is_linked:
                raise ValueError('Unexpected source material field')
            role = next((key for key,value in materials.items() if value == target.default_value), None)
            if role is None:
                raise ValueError('Unregistered explicit material pointer')
            name = 'Cap Material' if stage == 'Boundary' and 'cap material' in node.label else MATERIAL_NAMES[MATERIAL_KEYS.index(role)]
            mat_targets[name].append(SocketRef(node.name,'INPUT',target.identifier))
    for name, targets in sorted(mat_targets.items()):
        inputs.append(InputCut(name,'NodeSocketMaterial',None,tuple(targets)))
    wanted = {}
    if stage == 'Resolve':
        wanted.update({(index,0): name for index,name in SPEC.items()})
        wanted[7245,0] = 'Resolved State'
    elif stage == 'Layout':
        wanted.update({(index,0): f'Domain {plan.domain_ids[index]:02d}' for index in plan.canonical_lines})
    else:
        wanted[SINKS[stage],0] = {'Boundary':'Body Shell', 'Essential':'Essential Structure',
                                 'Surface':'Surface', 'Hosts':'Hosts'}[stage]
    frontier = {(edge['from']['node'],edge['from']['socket']) for edge in plan.links
                if edge['from']['node'] in selected and edge['to']['node'] not in selected}
    # All original edges are declared to the compiler. Outputs feeding source
    # expressions rebuilt in another stage are audited, then explicitly retired.
    for address in sorted(frontier - set(wanted)):
        wanted[address] = f'Audit {address[0]:05d}.{address[1]}'
    outputs = [OutputCut(name,source.nodes[index].outputs[socket].bl_idname,
                         ref(source,index,socket=socket)) for (index,socket),name in sorted(wanted.items())]
    result = extract_stage(source,'PCG_Semi_'+stage+'_v1',
                           {source.nodes[i].name for i in selected},inputs,outputs)
    result.boundaries['retired_outputs'] = [name for name in wanted.values() if name.startswith('Audit ')]
    for name in result.boundaries['retired_outputs']:
        remove_interface(result.tree,name,'OUTPUT')
    return result


def pack_layout(result, plan):
    graph = ops(result.tree)
    domains = []
    for index in plan.canonical_lines:
        name = f'Domain {plan.domain_ids[index]:02d}'
        original = result.tree.nodes[plan.nodes[index]['name']].outputs[0]
        domains.append(graph.store(original,DOMAIN_TAG,'INT',plan.domain_ids[index],
                                   label=f'Installation domain {plan.domain_ids[index]:02d}'))
        remove_interface(result.tree,name,'OUTPUT')
    interface(result.tree,'Installation Domains','OUTPUT','Geometry')
    graph.out('Installation Domains',graph.join(*domains,label='30 clean deterministic installation domains'))
    # Effective specification is published once; constants are forwarded,
    # never read as fields from a singleton on a consumer geometry domain.
    for name in SPEC.values():
        interface(result.tree,name,'INPUT','Float')
        interface(result.tree,name,'OUTPUT','Float')
        graph.out(name,graph.input.outputs[name])
    result.tree['pcg_core_descriptor_schema'] = 'semi-installation-domains.v1'
    result.tree['pcg_core_domain_count'] = 30


def decode_domains(result, plan):
    graph = ops(result.tree)
    interface(result.tree,'Installation Domains','INPUT','Geometry')
    decoded = {}
    tag, _ = graph.named(DOMAIN_TAG,'INT')
    for item in list(result.tree.interface.items_tree):
        if item.item_type != 'SOCKET' or item.in_out != 'INPUT' or not item.name.startswith('Anchor '):
            continue
        index = int(item.name.split()[1])
        domain_id = plan.domain_ids[plan.aliases[index]]
        if domain_id not in decoded:
            select = graph.node('GeometryNodeSeparateGeometry',f'Domain {domain_id:02d}: separate before local Index',domain='POINT')
            graph.put(select.inputs['Geometry'],graph.input.outputs['Installation Domains'])
            graph.put(select.inputs['Selection'],graph.compare('EQUAL',tag,domain_id))
            remove = graph.node('GeometryNodeRemoveAttribute',f'Domain {domain_id:02d}: clean transport tag')
            graph.put(remove.inputs['Geometry'],select.outputs['Selection'])
            remove.inputs['Name'].default_value = DOMAIN_TAG
            decoded[domain_id] = remove.outputs['Geometry']
        original = graph.input.outputs[item.name]
        for link in list(original.links):
            target = link.to_socket
            if target.is_multi_input:
                raise ValueError('Installation line frontier must not be a multi-input aggregate')
            result.tree.links.remove(link)
            graph.put(target,decoded[domain_id])
        remove_interface(result.tree,item.name,'INPUT')
    result.boundaries['decoded_domains'] = sorted(decoded)


def enrich_state(result):
    graph = ops(result.tree)
    original = graph.output.inputs['Resolved State'].links[0].from_socket
    requested = {'width':'Footprint Width','depth':'Footprint Depth','floors':'Floors',
                 'floor_height':'Floor Height','roof_height':'Roof Height','units':'Units'}
    effective = {'width':'Width','depth':'Depth','floors':'Floors',
                 'floor_height':'Floor Height','roof_height':'Roof Height'}
    values = {name: next(node for node in result.tree.nodes
                        if node.name.startswith(f'{index:05d} ')).outputs[0]
              for index,name in SPEC.items()}
    # Resolve may not use requested Units in the original accepted state.
    for field,name in requested.items():
        kind = 'Int' if field in ('floors','units') else 'Float'
        interface(result.tree,name,'INPUT',kind)
    clamped = False
    state = original
    for field,name in requested.items():
        kind = 'INT' if field in ('floors','units') else 'FLOAT'
        asked = graph.input.outputs[name]
        actual = 2 if field == 'units' else values[effective[field]]
        state = graph.store(state,'pcg_core_requested_'+field,kind,asked)
        state = graph.store(state,'pcg_core_effective_'+field,kind,actual)
        changed = graph.compare('NOT_EQUAL',asked,actual,kind='FLOAT')
        clamped = graph.boolean('OR',clamped,changed)
    for name,kind,value in (
        ('schema_version','INT',1),('rule_version','INT',1),('assets_version','INT',1),
        ('recipe_id','INT',2),('structure_state','INT',values['Structure State']),
        ('valid','BOOLEAN',True),('error_code','INT',0),
        ('fallback','INT',graph.switch('INT',clamped,0,1))):
        state = graph.store(state,'pcg_core_'+name,kind,value)
    graph.out('Resolved State',state)


def enrich_hosts(result, plan, address_plan):
    graph = ops(result.tree)
    # Capture each address on the block's local host point domain, before the
    # facade transform and before any state/group Join. This domain position is
    # the original bay/floor lattice coordinate, not an assembled vertex ID.
    for block in address_plan['blocks']:
        transform_index = block['outputs']['raw_hosts']['node']
        transform = result.tree.nodes[plan.nodes[transform_index]['name']]
        socket = transform.inputs['Geometry']
        original = socket.links[0].from_socket
        point = graph.node('GeometryNodeInputPosition',f'Facade {block["ordinal"]}: local lattice coordinate')
        split = graph.node('ShaderNodeSeparateXYZ',f'Facade {block["ordinal"]}: x=bay, z=storey')
        graph.put(split.inputs[0],point.outputs[0])
        width = result.tree.nodes[plan.nodes[block['start']['node']]['name']].outputs[0]
        slot = block['address']['semantic_slot']
        if isinstance(slot,int) or str(slot).isdigit():
            slot = int(slot)
        elif slot in ('bay_index','100+bay_index'):
            offset = 100 if slot == '100+bay_index' else 0
            slot = graph.math('ADD',graph.math('FLOOR',graph.math('DIVIDE',split.outputs['X'],width)),offset)
        else:
            raise ValueError('Undeclared semantic slot expression: '+str(slot))
        floor = graph.math('ADD',graph.math('FLOOR',graph.math('DIVIDE',split.outputs['Z'],graph.input.outputs['Floor Height'])),block['floor_base'])
        role,_ = graph.named('pcg2_host_role','INT')
        geometry = original
        for name,kind,value in (
            ('schema_version','INT',1),('recipe_id','INT',2),('wing','INT',0),
            ('facade','INT',block['address']['facade']),('unit','INT',block['address']['unit']),
            ('floor','INT',floor),('semantic_slot','INT',slot),('role','INT',role),
            ('address_valid','BOOLEAN',True),
            ('family_id','INT',-1 if block['blank_contact'] else role)):
            geometry = graph.store(geometry,'pcg_core_'+name,kind,value)
        result.tree.links.remove(socket.links[0])
        graph.put(socket,geometry)
    # Copy legacy transform/size by an explicit declared mapping, after the
    # original source transforms. Neither field supplies missing address data.
    output = graph.output.inputs['Hosts']
    geometry = output.links[0].from_socket
    for name,old in (('rotation','pcg2_orientation'),('nominal_size','pcg2_nominal_size')):
        value,_ = graph.named(old,'FLOAT_VECTOR')
        geometry = graph.store(geometry,'pcg_core_'+name,'FLOAT_VECTOR',value)
    graph.out('Hosts',geometry)
    interface(result.tree,'Installation Domains','OUTPUT','Geometry')
    graph.out('Installation Domains',graph.input.outputs['Installation Domains'])
    for name in SPEC.values():
        interface(result.tree,name,'INPUT','Float')
        interface(result.tree,name,'OUTPUT','Float')
        graph.out(name,graph.input.outputs[name])
    result.tree['pcg_core_host_schema'] = 'hosts.v1; window=1,entrance=2,blank=-1 family'


def build_material(materials):
    inputs = [(name,'Geometry') for name in ('Body Shell','Essential Structure','Surface')]
    inputs += [(name,'Material',materials[key]) for key,name in zip(MATERIAL_KEYS,MATERIAL_NAMES)]
    graph = Graph('PCG_Semi_Material_v1',inputs,inputs[:3],
                  description='Explicit canonical role lookup and material sockets; no palette scan, modelling or random.')
    for stream,legacy_role in (('Body Shell',1),('Essential Structure',2),('Surface',3)):
        geometry = graph.input.outputs[stream]
        role = -1
        for ordinal,(key,name) in enumerate(zip(MATERIAL_KEYS,MATERIAL_NAMES)):
            select = graph.node('GeometryNodeMaterialSelection',stream+': registered '+key+' source role')
            select.inputs['Material'].default_value = materials[key]
            replacement = graph.node('GeometryNodeMaterialSelection',stream+': explicit '+key+' replacement role')
            graph.put(replacement.inputs['Material'],graph.input.outputs[name])
            matches = graph.boolean('OR',select.outputs['Selection'],replacement.outputs['Selection'])
            role = graph.switch('INT',matches,role,ordinal)
        geometry = graph.store(geometry,'pcg_core_material_role','INT',role,domain='FACE')
        geometry = graph.store(geometry,'pcg2_role','INT',legacy_role,domain='FACE')
        field,_ = graph.named('pcg_core_material_role','INT')
        for ordinal,name in enumerate(MATERIAL_NAMES):
            selection = graph.compare('EQUAL',field,ordinal)
            assign = graph.node('GeometryNodeSetMaterial',stream+': explicit '+name)
            graph.put(assign.inputs['Geometry'],geometry)
            graph.put(assign.inputs['Selection'],selection)
            graph.put(assign.inputs['Material'],graph.input.outputs[name])
            # Set Material adds a slot even when Selection is empty. Preserve
            # the exact accepted material table by bypassing absent roles.
            presence = graph.node('GeometryNodeAttributeStatistic',stream+': actual faces for '+name,
                                  data_type='FLOAT',domain='FACE')
            graph.put(presence.inputs['Geometry'],geometry)
            graph.put(presence.inputs['Attribute'],selection)
            exists = graph.math('GREATER_THAN',presence.outputs['Sum'],0.5)
            geometry = graph.switch('GEOMETRY',exists,geometry,assign.outputs['Geometry'],
                                    label=stream+': retain material table if role absent')
        graph.out(stream,geometry)
    return graph.tree


def build_assembly():
    graph = Graph('PCG_Semi_Assembly_v1',[(name,'Geometry') for name in
                  ('Body Shell','Essential Structure','Surface','Hosts','Resolved State')],
                  [(name,'Geometry') for name in PUBLIC_OUTPUTS],
                  description='Join and public projection only; no closure repair, Boolean or weld.')
    details = graph.join(graph.input.outputs['Essential Structure'],graph.input.outputs['Surface'],label='Original Essential + Surface order')
    all_geometry = graph.join(graph.input.outputs['Body Shell'],details,label='Original Body + Details order')
    for name in PUBLIC_OUTPUTS:
        graph.out(name,all_geometry if name == 'Geometry' else details if name == 'Details'
                  else graph.input.outputs['Body Shell' if name == 'Shell' else name])
    return graph.tree


def compile_recipe(source, capture, address_plan):
    plan = Plan(capture)
    # Protect against node reordering/RNA drift despite a stale graph capture.
    if len(source.nodes) != len(plan.nodes) or len(source.links) != len(plan.links):
        raise ValueError('Source native graph size changed')
    for node,expected in zip(source.nodes,plan.nodes):
        if node.name != expected['name'] or node.bl_idname != expected['bl_idname']:
            raise ValueError('Source node address/RNA changed')
    materials = palette(source)
    stages = {}
    for name in ('Resolve','Layout','Boundary','Essential','Hosts','Surface'):
        print('Extracting native stage '+name,flush=True)
        stages[name] = extract(source,plan,name,materials)
        print('Extracted '+name,flush=True)
    pack_layout(stages['Layout'],plan)
    for name in ('Boundary','Essential','Hosts','Surface'):
        decode_domains(stages[name],plan)
    enrich_state(stages['Resolve'])
    enrich_hosts(stages['Hosts'],plan,address_plan)
    trees = {name: result.tree for name,result in stages.items()}
    trees['Material'],trees['Assembly'] = build_material(materials),build_assembly()
    # Keep the pilot's original nine public parameters and Material-typed
    # dependency sockets. The normal release UI is unchanged by this candidate.
    specs = []
    for item in source.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT':
            specs.append((item.name,item.socket_type.removeprefix('NodeSocket'),item.default_value))
    specs += [(name,'Material',materials[key]) for key,name in zip(MATERIAL_KEYS,MATERIAL_NAMES)]
    root = Graph(ROOT_GROUP,specs,[(name,'Geometry') for name in PUBLIC_OUTPUTS],
                 description='British semi-detached pilot: resolved specifications -> layout -> construction and hosts -> surface -> role materials -> join.')
    root.tree.is_modifier = True
    for original in source.interface.items_tree:
        if original.item_type == 'SOCKET' and original.in_out == 'INPUT':
            target = next(item for item in root.tree.interface.items_tree
                          if item.item_type == 'SOCKET' and item.in_out == 'INPUT'
                          and item.name == original.name)
            for field in ('min_value','max_value','description','force_non_field'):
                if hasattr(original,field) and hasattr(target,field):
                    setattr(target,field,getattr(original,field))
    for item in root.tree.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT' and item.name in MATERIAL_NAMES:
            if hasattr(item,'hide_in_modifier'):
                item.hide_in_modifier = True
    calls = {name: root.group(tree,name) for name,tree in trees.items()}
    def wire(a,b,name):
        root.put(calls[b].inputs[name],calls[a].outputs[name])
    for item in trees['Resolve'].interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT':
            root.put(calls['Resolve'].inputs[item.name],root.input.outputs[item.name])
    for name in SPEC.values():
        wire('Resolve','Layout',name)
    for stage in ('Boundary','Essential','Hosts','Surface'):
        upstream = 'Hosts' if stage == 'Surface' else 'Layout'
        for item in trees[stage].interface.items_tree:
            if item.item_type != 'SOCKET' or item.in_out != 'INPUT':
                continue
            if item.name in SPEC.values() or item.name == 'Installation Domains':
                wire(upstream,stage,item.name)
            elif item.name == 'Cap Material':
                root.put(calls[stage].inputs[item.name],root.input.outputs['Wall Material'])
            else:
                root.put(calls[stage].inputs[item.name],root.input.outputs[item.name])
    for stream,stage in (('Body Shell','Boundary'),('Essential Structure','Essential'),('Surface','Surface')):
        root.put(calls['Material'].inputs[stream],calls[stage].outputs[stream])
        root.put(calls['Assembly'].inputs[stream],calls['Material'].outputs[stream])
    for name in MATERIAL_NAMES:
        root.put(calls['Material'].inputs[name],root.input.outputs[name])
    root.put(calls['Assembly'].inputs['Hosts'],calls['Hosts'].outputs['Hosts'])
    root.put(calls['Assembly'].inputs['Resolved State'],calls['Resolve'].outputs['Resolved State'])
    for name in PUBLIC_OUTPUTS:
        root.out(name,calls['Assembly'].outputs[name])
    positions = {'Resolve':(0,0),'Layout':(380,0),'Boundary':(800,300),
                 'Essential':(800,0),'Hosts':(800,-650),'Surface':(1230,-450),
                 'Material':(1680,100),'Assembly':(2080,100)}
    root.input.location=(-380,0)
    root.output.location=(2500,100)
    for name,node in calls.items():
        node.location=positions[name]
        node.width=280
    root.tree['pcg_core_recipe_id']=2
    root.tree['pcg_core_rule_version']=1
    root.tree['pcg_core_assets_version']=1
    root.tree['pcg_core_source_id']=3
    root.tree['pcg_core_plan']=json.dumps(plan.summary(),sort_keys=True)
    return root.tree, {'plan':plan.summary(),
                       'stages':{name:{'group':tree.name,'nodes':len(tree.nodes),'links':len(tree.links)}
                                 for name,tree in trees.items()},
                       'frontiers':{name:result.boundaries for name,result in stages.items()},
                       'materials':{key:value.name for key,value in materials.items()}}
