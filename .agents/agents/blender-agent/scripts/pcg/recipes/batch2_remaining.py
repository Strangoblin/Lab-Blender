"""Remaining second-batch recipes: exact native eight-stage source cuts.

The JSON plans carry accepted RNA addresses; no historical builder is imported.
"""
import hashlib,json
from pcg.gn.graph import Graph
from pcg.gn.native_stages_v2 import (NativePlan,declared_sockets,extract_configured_stage,
    forward_spec,interface,ops,pack_domains,decode_domains)
OUTPUTS=('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')
DAILY=('Footprint Width','Footprint Depth','Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')
KEYS=('wall','roof','trim','wood','metal','glass','door','base','secondarywall')
def replace_output(tree,socket,enriched):
    targets={link.to_socket for link in list(socket.links)}
    for target in targets:
        links=sorted(target.links,key=lambda l:l.multi_input_sort_id) if target.is_multi_input else list(target.links)
        sources=[enriched if l.from_socket==socket else l.from_socket for l in links]
        for l in list(target.links):tree.links.remove(l)
        for value in sources:tree.links.new(value,target)
def enrich_state(result,plan,cfg):
    g=ops(result.tree);state=g.output.inputs['Resolved State'].links[0].from_socket;clamped=False
    fields=('width','depth','floors','floor_height','roof_height','units')
    for field,label,index in zip(fields,DAILY,cfg['effective']):
        kind='INT' if field in ('floors','units') else 'FLOAT';interface(g.tree,label,'INPUT','Int' if kind=='INT' else 'Float')
        asked=g.input.outputs[label];actual=g.tree.nodes[plan.nodes[index]['name']].outputs[0]
        state=g.store(state,'pcg_core_requested_'+field,kind,asked);state=g.store(state,'pcg_core_effective_'+field,kind,actual)
        clamped=g.boolean('OR',clamped,g.compare('NOT_EQUAL',asked,actual,kind='FLOAT'))
    structure,_=g.named('pcg2_structure_variant','FLOAT')
    for name,kind,value in (('schema_version','INT',1),('rule_version','INT',1),('assets_version','INT',1),('recipe_id','INT',cfg['id']),
            ('structure_state','INT',structure),('valid','BOOLEAN',True),('error_code','INT',0),('fallback','INT',g.switch('INT',clamped,0,1))):
        state=g.store(state,'pcg_core_'+name,kind,value)
    # These are actual source descriptors; they describe scope, not an invented
    # interchangeable roof/support API or a measured empty-space guarantee.
    descriptors={5:('roof','wing_width','return_depth','high_height','low_height','court_width','court_depth','engawa_top'),
        6:('court_width','court_depth','passage_width','roof_rise'),
        11:('podium_height','tower_top','tower_floors','terrace_y','terrace_furnished','occupied_roof_level','plant_roof_level','crown_roof_level','grouped_sunbreaks')}
    for name in descriptors[cfg['id']]:
        value,_=g.named('pcg2_'+name,'FLOAT');state=g.store(state,'pcg_core_'+name,'FLOAT',value)
    g.out('Resolved State',state)
    g.tree['pcg_core_units_scope']='Source Units is a clamped bay-density/group hint; per-facade local bay identities do not assert household count.'
def enrich_hosts(result,source,plan,audit,spec):
    g=ops(result.tree);cfg=audit['config'];rid=cfg['id'];forward_spec(result,source,spec)
    effective_floors=g.input.outputs[spec[cfg['effective'][2]]]
    def address(geo,wing,facade,unit,floor,slot,*,roof=-1,support=-1,anchor=0):
        native,_=g.named('pcg2_host_role','INT');role=-1
        mapping=((0,0),(1,1),(2,2),(3,6)) if rid==6 else ((0,0),(1,1),(2,2),(5,8),(6,10)) if rid==11 else ((0,0),(1,1),(2,2))
        for old,new in mapping:role=g.switch('INT',g.compare('EQUAL',native,old),role,new)
        opening=g.boolean('OR',g.compare('EQUAL',role,1),g.compare('EQUAL',role,2))
        encoded=g.math('ADD',g.math('MULTIPLY',g.math('ADD',g.math('MULTIPLY',g.math('ADD',g.math('MULTIPLY',facade,64),g.math('ADD',unit,1)),64),floor),16),slot)
        valid=g.boolean('AND',g.compare('GREATER_EQUAL',unit,0),g.compare('GREATER_EQUAL',floor,0))
        for name,kind,value in (('schema_version','INT',1),('recipe_id','INT',rid),('wing','INT',wing),('facade','INT',facade),
                ('unit','INT',unit),('floor','INT',floor),('semantic_slot','INT',slot),('role','INT',role),
                ('family_id','INT',g.switch('INT',opening,-1,role)),('address_valid','BOOLEAN',valid),
                ('unit_applicable','BOOLEAN',g.compare('GREATER_EQUAL',unit,0)),('semantic_address_valid','BOOLEAN',True),
                ('anchor_kind','INT',anchor),('opening_slot','INT',g.switch('INT',opening,-1,encoded)),
                ('roof_slot','INT',roof),('support_slot','INT',support),('support_valid','BOOLEAN',support>=0),
                ('clearance_valid','BOOLEAN',False),('clearance','FLOAT_VECTOR',(0.,0.,0.))):geo=g.store(geo,'pcg_core_'+name,kind,value)
        return geo
    offsets={5:(0,0,0,0,1,0,1,1,2,0,0,0,0),6:(0,0,1,0,0,1,0,0,0,0,0,0),11:(0,0,0,0,2,2,2,2,2,2,None,None,None,None,None)}[rid]
    for ordinal,block in enumerate(audit['blocks']):
        transform=g.tree.nodes[plan.nodes[block['transform']]['name']];socket=transform.inputs['Geometry'];original=socket.links[0].from_socket
        position=g.node('GeometryNodeInputPosition',block['label']+': native local lattice')
        split=g.node('ShaderNodeSeparateXYZ',block['label']+': local x z');g.put(split.inputs[0],position.outputs[0])
        width=g.tree.nodes[plan.nodes[block['start']]['name']].outputs[0]
        unit=g.math('FLOOR',g.math('DIVIDE',split.outputs['X'],width))
        fh=g.input.outputs[spec[block['fh']]] if block['fh'] in spec else g.tree.nodes[plan.nodes[block['fh']]['name']].outputs[0]
        floor=g.math('FLOOR',g.math('DIVIDE',split.outputs['Z'],fh))
        wing=0;facade=ordinal;roof=-1
        if rid==5:
            wing=1 if ordinal>=9 else 0;facade=(0,1,2,3,3,4,4,4,4,5,6,7,8)[ordinal]
        elif rid==6:wing=(0,0,0,0,0,0,2,3,1,2,3,1)[ordinal]
        else:
            wing=0 if ordinal<4 else 1 if ordinal<10 else 2
            if ordinal>=10:
                floor=g.math('ADD',g.input.outputs[spec[29]],floor);roof=0
                if ordinal==10:unit=-1;floor=effective_floors
        if offsets[ordinal] is not None:floor=g.math('ADD',floor,offsets[ordinal])
        enriched=address(original,wing,facade,unit,floor,0,roof=roof)
        g.tree.links.remove(socket.links[0]);g.put(socket,enriched)
    # Terminal attachments are annotated after their actual per-instance
    # transform; repeated prototypes never receive a final-Join Index address.
    extras=[]
    if rid==6:
        extras += [(i,4,12,-1,effective_floors,j,0,-1,0) for j,i in enumerate((2041,2050,2059,2071,2080,2089))]
        extras += [(i,4,13,-1,effective_floors,j,1,-1,0) for j,i in enumerate((2308,2322,2336,2350))]
        extras += [(2373,4,14,-1,effective_floors,0,0,-1,0),(2600,0,15,-1,0,0,-1,-1,0)]
    if rid==11:
        extras += [(i,3,15,-1,effective_floors,j,2,2,1) for j,i in enumerate((2630,2641,2654,2665))]
        extras += [(i,0,16,-1,2,j,1,1,1) for j,i in enumerate((2861,2886))]
    for index,wing,facade,unit,floor,slot,roof,support,anchor in extras:
        original=g.tree.nodes[plan.nodes[index]['name']].outputs[0]
        outgoing=list(original.links);enriched=address(original,wing,facade,unit,floor,slot,roof=roof,support=support,anchor=anchor)
        # Capture original targets before enrichment nodes become consumers.
        for target in {link.to_socket for link in outgoing}:
            links=sorted(target.links,key=lambda l:l.multi_input_sort_id) if target.is_multi_input else list(target.links)
            sources=[enriched if l.from_socket==original else l.from_socket for l in links]
            for link in list(target.links):g.tree.links.remove(link)
            for value in sources:g.put(target,value)
    geometry=g.output.inputs['Hosts'].links[0].from_socket
    for name,old in (('rotation','pcg2_orientation'),('nominal_size','pcg2_nominal_size')):
        value,_=g.named(old,'FLOAT_VECTOR');geometry=g.store(geometry,'pcg_core_'+name,'FLOAT_VECTOR',value)
    g.out('Hosts',geometry);role,_=g.named('pcg_core_role','INT');roof,_=g.named('pcg_core_roof_slot','INT');support,_=g.named('pcg_core_support_valid','BOOLEAN')
    subsets={'Opening Slots':g.boolean('OR',g.compare('EQUAL',role,1),g.compare('EQUAL',role,2)),
        'Roof Slots':g.compare('GREATER_EQUAL',roof,0),'Support Slots':support}
    for label,selection in subsets.items():
        interface(g.tree,label,'OUTPUT','Geometry');separate=g.node('GeometryNodeSeparateGeometry',label+': actual native host subset',domain='POINT')
        g.put(separate.inputs['Geometry'],geometry);g.put(separate.inputs['Selection'],selection);g.out(label,separate.outputs['Selection'])
    interface(g.tree,'Installation Domains','OUTPUT','Geometry');g.out('Installation Domains',g.input.outputs['Installation Domains'])
    scope={'unit':'per-facade physical bay, not inferred household; -1 means not applicable',
        'address_valid':'strict nonnegative complete tuple; explicit n/a unit sets false, scoped semantic_address_valid true',
        'anchor_kind':'0 source nominal center; 1 actual plant/furnished terrace bearing base',
        'family_id':'recipe scoped opening roles 1/2; required native roof/plant/terrace members -1',
        'clearance':'unknown: zero vector and clearance_valid false',
        'support':'Podium plant and furnished terrace source bearing planes only; other recipes explicitly unknown',
        'openings':'actual role 1/2 source apertures; encoded semantic tuple, no final assembled Index decoding',
        'roof':'recipe scoped host references; no universal roof geometry or free-space capability claim'}
    g.tree['pcg_core_reference_scope']=json.dumps(scope,sort_keys=True);return scope
def material_roles(result,source):
    import bpy
    g=ops(result.tree);bindings={}
    for ordinal,key in enumerate(KEYS):
        material=bpy.data.materials.get(source.name+'_'+key)
        if material is None:raise ValueError('Missing explicit source material '+source.name+'_'+key)
        label='Material: '+material.name;interface(g.tree,label,'INPUT','Material',material);bindings[label]=material
    for stream in ('Body Shell','Essential Structure','Surface'):
        geometry=g.output.inputs[stream].links[0].from_socket;role=-1
        for ordinal,key in enumerate(KEYS):
            select=g.node('GeometryNodeMaterialSelection',stream+': registered '+key)
            g.put(select.inputs['Material'],g.input.outputs['Material: '+source.name+'_'+key]);role=g.switch('INT',select.outputs['Selection'],role,ordinal)
        g.out(stream,g.store(geometry,'pcg_core_material_role','INT',role,domain='FACE'))
    return bindings
def compile_recipe(source,capture,audit):
    cfg=audit['config'];spec={int(i):name for i,name in audit['spec'].items()};ports={(i,0):name for i,name in spec.items()}
    ports.update({(i,0):name for i,name in zip(cfg['raw'],('Raw Body','Raw Essential','Raw Surface'))})
    ports.update({(i,0):name for i,name in zip(cfg['roles'],('Body Shell','Essential Structure','Surface'))})
    plan=NativePlan(source,capture,audit,ports=ports)
    wanted={'Resolve':{**{(i,0):name for i,name in spec.items()},(cfg['state'],0):'Resolved State'},
        'Layout':{(d['canonical_source'],0):f'Domain {d["id"]:02d}' for d in plan.domains},
        **{stage:{(i,0):name} for stage,i,name in zip(('Boundary','Essential','Surface'),cfg['raw'],('Raw Body','Raw Essential','Raw Surface'))},
        'Hosts':{(cfg['hosts'],0):'Hosts'},'Material':{(i,0):name for i,name in zip(cfg['roles'],('Body Shell','Essential Structure','Surface'))},
        'Assembly':{(cfg['assembly'][0],0):'Details',(cfg['assembly'][1],0):'Geometry'}}
    stages={};dependencies={}
    for name in ('Resolve','Layout','Boundary','Essential','Hosts','Surface','Material','Assembly'):
        print('Extracting',cfg['tag'],name,flush=True)
        stages[name],pointers=extract_configured_stage(source,plan,name,'PCG_'+cfg['tag']+'_'+name+'_v1',wanted[name]);dependencies.update(pointers)
    # Blender limits interface socket display names to 63 UTF-8 bytes. Some
    # legacy assets already occupy 61 characters, so a typed prefix requires
    # a stable compact binding name rather than accidental truncation aliases.
    aliases={label:label if len(label.encode('utf8'))<=63 else label[:43]+' #'+hashlib.sha256(label.encode()).hexdigest()[:12] for label in dependencies}
    for result in stages.values():
        for item in declared_sockets(result.tree,'INPUT'):
            if item.socket_type not in ('NodeSocketObject','NodeSocketMaterial'):continue
            pointer=item.default_value
            match=next((label for label,value in dependencies.items() if value==pointer),None)
            if match is not None:item.name=aliases[match]
    dependencies={aliases[label]:value for label,value in dependencies.items()}
    tag='pcg_'+cfg['tag'].lower()+'_domain_v1';pack_domains(stages['Layout'],source,plan,tag,spec=spec)
    for name in ('Boundary','Essential','Hosts','Surface'):decode_domains(stages[name],plan,tag)
    enrich_state(stages['Resolve'],plan,cfg);scope=enrich_hosts(stages['Hosts'],source,plan,audit,spec)
    dependencies.update(material_roles(stages['Material'],source))
    assembly=ops(stages['Assembly'].tree)
    for name in ('Body Shell','Essential Structure','Surface','Hosts','Resolved State'):
        interface(assembly.tree,name,'INPUT','Geometry');interface(assembly.tree,name,'OUTPUT','Geometry');assembly.out(name,assembly.input.outputs[name])
    interface(assembly.tree,'Shell','OUTPUT','Geometry');assembly.out('Shell',assembly.input.outputs['Body Shell'])
    sockets=[(item.name,item.socket_type.removeprefix('NodeSocket'),item.default_value) for item in declared_sockets(source,'INPUT')]
    sockets += [(name,'Object' if name.startswith('Object: ') else 'Material',value) for name,value in sorted(dependencies.items())]
    root=Graph(cfg['root'],sockets,[(name,'Geometry') for name in OUTPUTS],description='Native resolve -> deterministic layout -> boundary/essential/addressed hosts -> surface -> explicit material roles -> ordered assembly')
    root.tree.is_modifier=True;originals={item.name:item for item in declared_sockets(source,'INPUT')}
    private=root.tree.interface.new_panel('Private source controls',default_closed=True);assets=root.tree.interface.new_panel('Registered dependency bindings',default_closed=True)
    for item in declared_sockets(root.tree,'INPUT'):
        if item.name in originals:
            for field in ('min_value','max_value','description'):
                if hasattr(item,field) and hasattr(originals[item.name],field):setattr(item,field,getattr(originals[item.name],field))
        if item.name not in DAILY:root.tree.interface.move_to_parent(item,assets if item.name in dependencies else private,0);item.hide_in_modifier=True
    calls={name:root.group(result.tree,name) for name,result in stages.items()}
    producers={name:'Resolve' for name in spec.values()};producers.update({'Raw Body':'Boundary','Raw Essential':'Essential','Raw Surface':'Surface',
        'Body Shell':'Material','Essential Structure':'Material','Surface':'Material','Hosts':'Hosts','Resolved State':'Resolve'})
    for name,result in stages.items():
        result.tree['pcg_core_stage']=name.lower()
        for item in declared_sockets(result.tree,'INPUT'):
            label=item.name
            if label in spec.values() and name!='Resolve':upstream='Resolve' if name=='Layout' else 'Hosts' if name=='Surface' else 'Layout';value=calls[upstream].outputs[label]
            elif label=='Installation Domains':value=calls['Hosts' if name=='Surface' else 'Layout'].outputs[label]
            elif label in producers and name not in ('Resolve','Layout'):value=calls[producers[label]].outputs[label]
            else:value=root.input.outputs[label]
            root.put(calls[name].inputs[label],value)
    for name in OUTPUTS:root.out(name,calls['Assembly'].outputs[name])
    for ordinal,(name,node) in enumerate(calls.items()):node.location=(ordinal*600,0);node.width=320
    root.input.location=(-600,0);root.output.location=(4800,0)
    for name,value in (('recipe_id',cfg['id']),('source_id',cfg['source_id']),('rule_version',1),('assets_version',1)):root.tree['pcg_core_'+name]=value
    root.tree['pcg_core_daily_parameters']=json.dumps(DAILY);root.tree['pcg_core_reference_scope']=json.dumps(scope,sort_keys=True)
    return root.tree,{'recipe_id':cfg['id'],'source_id':cfg['source_id'],'root':root.tree.name,'source':source.name,
        'stages':{name:{'group':r.tree.name,'nodes':len(r.tree.nodes),'links':len(r.tree.links)} for name,r in stages.items()},
        'domain_count':len(plan.domains),'source_line_count':len(plan.lines),'frontiers':{name:r.boundaries for name,r in stages.items()},
        'dependencies':{name:value.name for name,value in sorted(dependencies.items())},'dependency_aliases':aliases,'reference_scope':scope}
