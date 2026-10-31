"""Byte-bound first-batch concrete and curtain towers: eight native stages."""
import json
from pcg.gn.graph import Graph
from pcg.gn.native_stages_v2 import NativePlan,declared_sockets,decode_domains,extract_configured_stage,forward_spec,interface,ops,pack_domains
SOURCE_SHA='5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d'
CONFIG={'concrete':(8,4,'PCGS_Profile_04_ConcreteSlab','PCG_Recipe_BR_ConcreteSlab_v1','ConcreteSlab'), 'curtain':(10,5,'PCGS_Profile_05_RegularCurtainTower','PCG_Recipe_EA_CurtainTower_v1','RegularCurtainTower')}
PUBLIC_OUTPUTS=('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')
SPEC={3:'Width',5:'Depth',7:'Floor Height',9:'Floors',10:'Building Height',607:'Valid',722:'Candidate ID',834:'Roof',835:'Bay',836:'Balcony',837:'Wing',838:'Gables',839:'Eaves',840:'Setback',841:'Mechanical',842:'Density',900:'Error'}
HOST_BRANCHES=(1180,1246,1312,1378,1421,1667,1733,1799,1865,1908,1987)
DAILY=('Width','Depth','Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')
MATERIAL_KEYS=('wall','roof','trim','wood','metal','glass','door','base','secondarywall')
def source_output(result,plan,index):return result.tree.nodes[plan.nodes[index]['name']].outputs[0]
def enrich_state(result,plan,recipe_id):
 g=ops(result.tree);state=g.output.inputs['Resolved State'].links[0].from_socket;clamped=False
 for field,index,label,kind in [('width',3,'Width','FLOAT'),('depth',5,'Depth','FLOAT'),('floors',9,'Floors','INT'),('floor_height',7,'Floor Height','FLOAT'),('roof_height',None,'Roof Height','FLOAT'),('units',None,'Units','INT')]:
  interface(g.tree,label,'INPUT','Int' if kind=='INT' else 'Float');asked=g.input.outputs[label];actual=source_output(result,plan,index) if index is not None else 1 if field=='units' else asked
  state=g.store(state,'pcg_core_requested_'+field,kind,asked);state=g.store(state,'pcg_core_effective_'+field,kind,actual);clamped=g.boolean('OR',clamped,g.compare('NOT_EQUAL',asked,actual,kind='FLOAT'))
 for name,kind,value in [('schema_version','INT',1),('rule_version','INT',1),('assets_version','INT',1),('recipe_id','INT',recipe_id),('structure_state','INT',source_output(result,plan,722)),('valid','BOOLEAN',source_output(result,plan,607)),('error_code','INT',source_output(result,plan,900)),('fallback','INT',g.switch('INT',clamped,0,1))]:state=g.store(state,'pcg_core_'+name,kind,value)
 g.out('Resolved State',state)
def enrich_hosts(result,source,plan,recipe_id):
 g=ops(result.tree)
 from pcg.gn.extract import _ordered_links,_set_multi_order
 multi=[(s,[link.from_socket for link in _ordered_links(s)]) for n in result.tree.nodes for s in n.inputs if s.is_multi_input and s.is_linked]
 replacements={}
 # The original independent carriers already store explicit column/floor/facade
 # addresses before Cartesian assembly. Preserve and project those attributes
 # on their individual branches; never read final joined Index.
 for index in HOST_BRANCHES:
  terminal=result.tree.nodes[plan.nodes[index]['name']];old=terminal.outputs[0];links=list(old.links);geometry=old
  for new,kind,legacy in [('facade','INT','facade_id'),('unit','INT','unit_id'),('floor','INT','floor_id'),('semantic_slot','INT','semantic_slot'),('role','INT','host_role'),('rotation','FLOAT_VECTOR','orientation'),('nominal_size','FLOAT_VECTOR','nominal_size'),('family_id','INT','allowed_family'),('support_slot','INT','support_id'),('opening_slot','INT','opening_id'),('roof_slot','INT','roof_plane_id')]:
   field,_=g.named(legacy,kind);geometry=g.store(geometry,'pcg_core_'+new,kind,field)
  original_facade,_=g.named('facade_id','INT');original_role,_=g.named('host_role','INT')
  facade=g.switch('INT',g.compare('EQUAL',original_role,7),original_facade,4);facade=g.switch('INT',g.compare('EQUAL',original_role,6),facade,5);geometry=g.store(geometry,'pcg_core_facade','INT',facade)
  scalar,_=g.named('clearance','FLOAT');geometry=g.store(geometry,'pcg_core_clearance','FLOAT_VECTOR',g.vector(scalar,scalar,scalar))
  for name,kind,value in [('schema_version','INT',1),('recipe_id','INT',recipe_id),('wing','INT',0),('address_valid','BOOLEAN',True),('anchor_kind','INT',1)]:geometry=g.store(geometry,'pcg_core_'+name,kind,value)
  replacements[old.as_pointer()]=geometry
  for link in links:
   dest=link.to_socket;result.tree.links.remove(link);g.put(dest,geometry)
 for socket,ordered in multi:
  for link in list(socket.links):result.tree.links.remove(link)
  restored=[result.tree.links.new(replacements.get(old.as_pointer(),old),socket) for old in ordered]
  _set_multi_order(socket,restored)
 # Opening references denote facade cells, not boolean recesses in the curtain
 # wall. Source support IDs are semantic carrier references, no free-space claim.
 geometry=g.output.inputs['Hosts'].links[0].from_socket
 interface(g.tree,'Opening Slots','OUTPUT','Geometry');role,_=g.named('host_role','INT');node=g.node('GeometryNodeSeparateGeometry','Actual facade-cell references',domain='POINT');g.put(node.inputs['Geometry'],geometry);g.put(node.inputs['Selection'],g.compare('EQUAL',role,1));g.out('Opening Slots',node.outputs['Selection'])
 interface(g.tree,'Installation Domains','OUTPUT','Geometry');g.out('Installation Domains',g.input.outputs['Installation Domains']);forward_spec(result,source,SPEC)
 g.tree['pcg_core_reference_scope']=json.dumps({'facade':'Native facade0..3; explicit floor-band domain4 and roof-service domain5 replace legacy non-facade -1 only in Core','unit':'Original unit_id; whole tower0','floor':'Native captured floor ordinal before Cartesian realization','semantic_slot':'Native explicit column ordinal; equipment slot index in separate service line','opening_slot':'Original opening_id: facade-cell reference, no recessed-opening certification','support_slot':'Original support_id, recipe-local reference only','roof_slot':'Original roof_plane_id; source top service footprint only','anchor_kind':1,'anchor':'Original lower-edge facade-cell / equipment base center','clearance':'Isotropic projection of source scalar compatibility allowance, not measured free volume','families':[12 if recipe_id==8 else 13,14,104]},sort_keys=True)
def role_bindings(profile,source_id):
 import bpy
 result={}
 for ordinal,key in enumerate(MATERIAL_KEYS):
  name='PCGV_'+profile+'_'+key
  material=bpy.data.materials.get(name)
  if material is not None:result[name]=(material,ordinal)
 for ordinal,key in enumerate(MATERIAL_KEYS[:8]):
  name='Reference_BR_Tower_'+key;material=bpy.data.materials.get(name)
  if material is None:raise ValueError('Missing registered HVAC source material '+name)
  result[name]=(material,ordinal)
 for theme in range(3):
  for key in ('wall','trim','metal','glass'):
   name=f'PCGV_T{source_id}_Theme{theme}_{key}.001';material=bpy.data.materials.get(name)
   if material is None:raise ValueError('Missing registered role '+name)
   result[name]=(material,MATERIAL_KEYS.index(key))
 return result
def enrich_material(result,bindings):
 g=ops(result.tree)
 for stream in ('Body Shell','Essential Structure','Optional Surface'):
  geometry=g.output.inputs[stream].links[0].from_socket;role=-1
  for name,(material,ordinal) in sorted(bindings.items()):
   label='Material: '+name;interface(g.tree,label,'INPUT','Material',material);select=g.node('GeometryNodeMaterialSelection','Explicit registered '+name);g.put(select.inputs['Material'],g.input.outputs[label]);role=g.switch('INT',select.outputs['Selection'],role,ordinal)
  g.out(stream,g.store(geometry,'pcg_core_material_role','INT',role,domain='FACE'))
 g.tree['pcg_core_material_policy']='Source fixed role/palette bindings only; no RNG, geometry repair or slot-index heuristic'
def compile_recipe(key,source,capture,address_plan):
 rid,sid,_,root_name,profile=CONFIG[key];ports={(i,0):name for i,name in SPEC.items()};ports.update({(960,0):'Raw Body',(2114,0):'Raw Essential',(2117,0):'Raw Optional',(2126,0):'Body Shell',(2127,0):'Essential Structure',(2128,0):'Optional Surface',(2130,0):'Hosts'})
 ports.update({(i,0):f'Semantic Host {i}' for i in HOST_BRANCHES});plan=NativePlan(source,capture,address_plan,ports=ports,public_names={'Seed':'Surface Seed'})
 wanted={'Resolve':{**{(i,0):n for i,n in SPEC.items()},(2187,0):'Resolved State'},'Layout':{(d['canonical_source'],0):f'Domain {d["id"]:02d}' for d in plan.domains},'Boundary':{(960,0):'Raw Body'},'Essential':{(2114,0):'Raw Essential'},'Hosts':{(2130,0):'Hosts',**{(i,0):f'Semantic Host {i}' for i in HOST_BRANCHES}},'Surface':{(2117,0):'Raw Optional'},'Material':{(2126,0):'Body Shell',(2127,0):'Essential Structure',(2128,0):'Optional Surface'},'Assembly':{(2135,0):'Geometry',(2136,0):'Shell',(2137,0):'Body Shell',(2138,0):'Details',(2139,0):'Essential Structure',(2140,0):'Surface',(2141,0):'Hosts'}}
 stages={};dependencies={}
 for name in ('Resolve','Layout','Boundary','Essential','Hosts','Surface','Material','Assembly'):
  stages[name],pointers=extract_configured_stage(source,plan,name,f'PCG_Tower{sid}_{name}_v1',wanted[name]);dependencies.update(pointers)
 tag=f'pcg_tower{sid}_domain_v1';pack_domains(stages['Layout'],source,plan,tag,spec=SPEC)
 for name in ('Boundary','Essential','Hosts','Surface'):decode_domains(stages[name],plan,tag)
 enrich_state(stages['Resolve'],plan,rid);enrich_hosts(stages['Hosts'],source,plan,rid);bindings=role_bindings(profile,sid);enrich_material(stages['Material'],bindings);dependencies.update({'Material: '+n:v[0] for n,v in bindings.items()})
 assembly=ops(stages['Assembly'].tree);interface(assembly.tree,'Resolved State','INPUT','Geometry');interface(assembly.tree,'Resolved State','OUTPUT','Geometry');assembly.out('Resolved State',assembly.input.outputs['Resolved State'])
 specs=[]
 for item in declared_sockets(source,'INPUT'):
  name='Surface Seed' if item.name=='Seed' else item.name;default=True if name in ('Structure Variation','Wing') else 1 if name=='Wing Mode' else item.default_value;specs.append((name,item.socket_type.removeprefix('NodeSocket'),default))
 specs.extend((name,'Object' if name.startswith('Object: ') else 'Material',value) for name,value in sorted(dependencies.items()))
 root=Graph(root_name,specs,[(name,'Geometry') for name in PUBLIC_OUTPUTS],description='Native resolve -> clean installation domains -> boundary/essential/semantic hosts -> compatible surface -> explicit materials -> ordered projection');root.tree.is_modifier=True
 originals={('Surface Seed' if s.name=='Seed' else s.name):s for s in declared_sockets(source,'INPUT')}
 for item in declared_sockets(root.tree,'INPUT'):
  old=originals.get(item.name)
  if old:
   for prop in ('min_value','max_value','description'):
    if hasattr(old,prop) and hasattr(item,prop):setattr(item,prop,getattr(old,prop))
 private=root.tree.interface.new_panel('Private acceptance controls',default_closed=True);assets=root.tree.interface.new_panel('Registered dependency bindings',default_closed=True)
 for item in declared_sockets(root.tree,'INPUT'):
  if item.name not in DAILY:
   root.tree.interface.move_to_parent(item,assets if item.name in dependencies else private,0)
   if hasattr(item,'hide_in_modifier'):item.hide_in_modifier=True
 trees={n:r.tree for n,r in stages.items()};calls={n:root.group(t,n) for n,t in trees.items()};producers={'Raw Body':'Boundary','Raw Essential':'Essential','Raw Optional':'Surface','Body Shell':'Material','Essential Structure':'Material','Optional Surface':'Material','Hosts':'Hosts','Resolved State':'Resolve'};producers.update({f'Semantic Host {i}':'Hosts' for i in HOST_BRANCHES})
 for stage,tree in trees.items():
  tree['pcg_core_stage']=stage.lower()
  for item in declared_sockets(tree,'INPUT'):
   name=item.name
   if name in SPEC.values() and stage!='Resolve':up='Resolve' if stage=='Layout' else 'Hosts' if stage=='Surface' else 'Layout';root.put(calls[stage].inputs[name],calls[up].outputs[name])
   elif name=='Installation Domains':root.put(calls[stage].inputs[name],calls['Hosts' if stage=='Surface' else 'Layout'].outputs[name])
   elif name in producers and stage not in ('Resolve','Layout'):root.put(calls[stage].inputs[name],calls[producers[name]].outputs[name])
   else:root.put(calls[stage].inputs[name],root.input.outputs[name])
 for n in PUBLIC_OUTPUTS:root.out(n,calls['Assembly'].outputs[n])
 for n,(x,y) in {'Resolve':(0,0),'Layout':(650,0),'Boundary':(1300,700),'Essential':(1300,0),'Hosts':(1300,-950),'Surface':(2000,-950),'Material':(2750,200),'Assembly':(3450,200)}.items():calls[n].location=(x,y);calls[n].width=340
 root.input.location=(-650,0);root.output.location=(4150,200)
 for n,v in [('recipe_id',rid),('source_id',sid),('rule_version',1),('assets_version',1)]:root.tree['pcg_core_'+n]=v
 root.tree['pcg_core_reference_scope']=trees['Hosts']['pcg_core_reference_scope'];root.tree['pcg_core_daily_parameters']=json.dumps(DAILY)
 return root.tree,{'recipe_id':rid,'source_id':sid,'domain_count':len(plan.domains),'source_line_count':len(plan.lines),'stages':{n:{'group':t.name,'nodes':len(t.nodes),'links':len(t.links)} for n,t in trees.items()},'dependencies':{n:v.name for n,v in dependencies.items()},'frontiers':{n:r.boundaries for n,r in stages.items()},'reference_scope':json.loads(trees['Hosts']['pcg_core_reference_scope'])}
