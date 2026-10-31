"""Read-only in-memory tower implementation checks; never saves a blend."""
import sys
import json
import hashlib
from pathlib import Path
from collections import Counter

import bpy
import bmesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_structures_towers as towers
import pcg_tower_variation as old
import pcg_structure_core as core
import expand_building_pcg as ex
from validate_building_expansion import connected_components, component_volume


def evaluate(obj, mod, tree, values, output):
    copied = tree.copy()
    n = next(n for n in copied.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output)
    source = n.inputs[output].links[0].from_socket
    for link in list(n.inputs['Geometry'].links):copied.links.remove(link)
    copied.links.new(source, n.inputs['Geometry'])
    mod.node_group = copied
    identifiers = {s.name:s.identifier for s in copied.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}
    for k,v in values.items():base.set_modifier_input(mod,identifiers[k],v)
    obj.update_tag();bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get();dg.update();ev=obj.evaluated_get(dg)
    mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=dg)
    result=dict(vertices=len(mesh.vertices),faces=len(mesh.polygons),
        geometry_hash=hashlib.sha256(json.dumps([[round(c,6) for c in v.co] for v in mesh.vertices]).encode()).hexdigest())
    result['attrs']={a.name:[tuple(v.vector) if a.data_type=='FLOAT_VECTOR' else v.value for v in a.data]
                     for a in mesh.attributes if a.name in core.STATE_FIELDS or a.name.startswith('resolved_')
                     or a.name in ('host_id','host_role','floor_id','semantic_slot','pcg_valid','candidate_id','pcg_error','nominal_size','position')}
    if output=='Body Shell':
        bm=bmesh.new();bm.from_mesh(mesh)
        comps=connected_components(bm)
        result.update(components=len(comps),nonmanifold=sum(not e.is_manifold for e in bm.edges),
                      volume=sum(component_volume(v,f) for v,e,f in comps),degenerate=sum(f.calc_area()<1e-9 for f in bm.faces))
        bm.free()
    ev.to_mesh_clear();mod.node_group=tree;bpy.data.node_groups.remove(copied)
    return result


scene=bpy.data.scenes.new('__PCGS_Tower_Selftest');bpy.context.window.scene=scene
coll=bpy.data.collections.new('__PCGS_Tower_Selftest');scene.collection.children.link(coll)
assets={o['pcg_part_key']:o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('PCGR_Part_') and 'pcg_part_key' in o}
standard={'assets':{o['pcg_part_key']:o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('PCGS_Part_') and 'pcg_part_key' in o}}
palettes={i:{k:bpy.data.materials['PCGV_'+core.LABELS[i]+'_'+k] for k in old.ROLES} for i in (4,5)}

# Query the accepted seed-7 density using Blender's actual random evaluator.
g=base.Graph('__Old_Density_Query',[],[('Geometry','Geometry')])
geo=ex.line(g,1,(0,0,0),(0,0,0),'Single query point')
geo=core.store(g,geo,'candidate_id',old._category(g,7,3,3,'Old density'))
query=g.finish({'Geometry':geo})
obj=bpy.data.objects.new('__PCGS_Query',bpy.data.meshes.new('__PCGS_Query'));coll.objects.link(obj)
mod=obj.modifiers.new('__PCGS_Query','NODES')
print('__OLD_DENSITY__'+str(evaluate(obj,mod,query,{},'Geometry')['attrs']['candidate_id'][0]))

groups=towers.build_profiles(assets,palettes,standard,coll)
reports=[]
for profile,tree in groups.items():
    obj=bpy.data.objects.new('__PCGS_Tower_'+str(profile),bpy.data.meshes.new('__PCGS_Tower'));coll.objects.link(obj)
    mod=obj.modifiers.new('__PCGS_Tower','NODES');mod.node_group=tree
    base_values={s.name:s.default_value for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    for row in towers.candidates():
        values=dict(base_values,**{'Setback Mode':row['setback']+1,'Mechanical Mode':row['mechanical']+1,'Density Mode':row['density']+1})
        state=evaluate(obj,mod,tree,values,'Resolved State')
        assert state['attrs']['pcg_valid']==[True],state
        assert state['attrs']['candidate_id']==[row['id']],state
        b=evaluate(obj,mod,tree,values,'Body Shell')
        assert b['components']==1 and b['nonmanifold']==0 and b['degenerate']==0 and b['volume']>0,b
        h=evaluate(obj,mod,tree,values,'Hosts')
        ids=h['attrs']['host_id'];assert len(set(ids))==len(ids),Counter(ids)
        assert h['faces']==0 and h['vertices']>0,h
        by_role=Counter(h['attrs']['host_role'])
        assert by_role[towers.FACADE_ROLE]>8 and by_role[towers.SERVICE_ROLE]>0,by_role
        frozen={output:evaluate(obj,mod,tree,values,output) for output in ('Body Shell','Essential Structure','Hosts')}
        surface_hashes=set()
        for seed in (1,7,19):
            v=dict(values,Seed=seed)
            for output,reference in frozen.items():
                result=evaluate(obj,mod,tree,v,output)
                assert result['geometry_hash']==reference['geometry_hash'],(profile,row['id'],seed,output)
                if output=='Hosts':assert result['attrs']==reference['attrs'],(profile,row['id'],seed,'Host attrs')
            surface_hashes.add(evaluate(obj,mod,tree,v,'Surface')['geometry_hash'])
        assert len(surface_hashes)>1,(profile,row['id'],'unchanged Surface')
        off=dict(values,Details=False)
        assert evaluate(obj,mod,tree,off,'Essential Structure')['geometry_hash']==frozen['Essential Structure']['geometry_hash']
        reports.append(dict(profile=profile,candidate=row['id'],body=b['vertices'],hosts=len(ids),surface_states=len(surface_hashes)))
    invalid=evaluate(obj,mod,tree,dict(base_values,**{'Roof Mode':1}),'Resolved State')
    assert invalid['attrs']['pcg_valid']==[False] and invalid['attrs']['pcg_error']==[10],invalid
    for dimensions in ((8.,6.,2),(12.,10.,6),(120.,100.,100)):
        values=dict(base_values,Width=dimensions[0],Depth=dimensions[1],Floors=dimensions[2],**{'Structure Variation':True,'Wing Mode':1})
        b=evaluate(obj,mod,tree,values,'Body Shell')
        assert b['components']==1 and b['nonmanifold']==0 and b['volume']>0 and b['degenerate']==0,b
print('__PCGS_TOWER_SELFTEST__'+json.dumps(dict(passed=len(reports),cases=reports)))
