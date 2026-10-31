"""Read-only Blender-process structural checks for cottage/machiya development.

Loads existing assets, builds the two new grammars in memory, and never saves
the blend. Report path is optional; console output is deliberately concise.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
import pcg_structures_cottage_machiya as grammar
from build_architecture_references import SPECS, palette
from build_building_pcg import set_modifier_input
from validate_building_expansion import connected_components, component_volume
from validate_building_pcg import audit_node_trees


def geometry_hash(mesh):
    record = ([(tuple(round(c,6) for c in v.co)) for v in mesh.vertices],
              [tuple(p.vertices) for p in mesh.polygons])
    return hashlib.sha256(json.dumps(record,separators=(',',':')).encode()).hexdigest()


def audit_shell(mesh):
    bm=bmesh.new();bm.from_mesh(mesh)
    try:
        components=connected_components(bm)
        return dict(vertices=len(bm.verts),faces=len(bm.faces),
                    boundary=sum(e.is_boundary for e in bm.edges),
                    nonmanifold=sum(not e.is_manifold for e in bm.edges),
                    components=len(components),
                    degenerate=sum(f.calc_area()<1e-9 for f in bm.faces),
                    volume=[component_volume(v,f) for v,e,f in components])
    finally:bm.free()


def opening_rays(mesh, targets):
    """Hit the requested opening/frame or its sealed glass/door cap first."""
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],
                             [tuple(p.vertices) for p in mesh.polygons])
    tagged=mesh.attributes.get('pcg_host_id')
    rays=[]
    for target in targets:
        position,size,identity=target
        for x in (-.27,0.,.27):
            for z in (.20,.50,.80):
                ray=Vector((position[0]+x*size[0],position[1]-3.,position[2]+z*size[2]))
                hit,normal,index,distance=tree.ray_cast(ray,Vector((0,1,0)),4.)
                if index is None:
                    rays.append(dict(host_id=identity,passed=False,reason='opening ray missed'))
                    continue
                face=mesh.polygons[index]
                material=mesh.materials[face.material_index]
                role=grammar.expression._role(material)
                host=(tagged.data[index].value if tagged and tagged.domain=='FACE' else
                      tagged.data[face.vertices[0]].value if tagged else 0)
                passed=host==identity or role in ('glass','door')
                rays.append(dict(host_id=identity,sample=[x,z],passed=passed,
                                 first_hit_host=host,first_hit_material_role=role,
                                 distance=round(distance,6)))
    return dict(passed=all(r['passed'] for r in rays),ray_count=len(rays),rays=rays)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    scene=bpy.data.scenes.new('__PCGS_CottageMachiya_Selftest')
    bpy.context.window.scene=scene
    coll=bpy.data.collections.new('__PCGS_CottageMachiya_Source')
    scene.collection.children.link(coll)
    assets={o['pcg_part_key']:o for o in bpy.data.objects if o.type=='MESH'
            and o.name.startswith('PCGR_Part_') and 'pcg_part_key' in o}
    standardized={o['pcg_part_key']:o for o in bpy.data.objects if o.type=='MESH'
                  and 'pcgv_legacy_family' in o and 'pcg_part_key' in o}
    colors={i:palette('PCGS_Test_'+str(i),dict(SPECS[i][4],secondarywall=SPECS[i][4]['wall'])) for i in (1,2)}
    groups=grammar.build_profiles(assets,colors,{'assets':standardized},coll)
    records=[]
    for profile,tree in groups.items():
        graph_audit,errors=audit_node_trees(tree)
        assert not [e for e in errors if 'merge' not in e.lower()],(profile,errors)
        obj=bpy.data.objects.new('__PCGS_Test_'+str(profile),bpy.data.meshes.new('__PCGS_TestHolder'))
        scene.collection.objects.link(obj)
        mod=obj.modifiers.new('Test','NODES');mod.node_group=tree
        routes={}
        for output in ('Geometry','Body Shell','Essential Structure','Hosts','Resolved State','Surface'):
            copy=tree.copy()
            result=next(n for n in copy.nodes if n.bl_idname=='NodeGroupOutput' and n.is_active_output)
            source=result.inputs[output].links[0].from_socket
            copy.links.new(source,result.inputs['Geometry'])
            routes[output]=copy
        def evaluate(output,parameters):
            mod.node_group=routes[output]
            ids={s.name:s.identifier for s in mod.node_group.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
            for key,value in parameters.items():set_modifier_input(mod,ids[key],value)
            obj.update_tag();bpy.context.view_layer.update()
            deps=bpy.context.evaluated_depsgraph_get();deps.update()
            evaluated=obj.evaluated_get(deps)
            mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
            return evaluated,mesh
        candidates=grammar.COTTAGE_CANDIDATES if profile==1 else grammar.MACHIYA_CANDIDATES
        for row in candidates:
            parameters={'Profile':profile,'Structure Variation':False,'Variation':True,'Seed':1,
                        'Wing Mode':row['wing']+2,'Roof Mode':1}
            parameters['Gables Mode' if profile==1 else 'Eaves Mode']=row['gables' if profile==1 else 'eaves']+1
            ev,mesh=evaluate('Resolved State',parameters)
            valid=bool(mesh.attributes['pcg_valid'].data[0].value)
            chosen=mesh.attributes['candidate_id'].data[0].value
            ev.to_mesh_clear()
            assert valid and chosen==row['id'],(profile,row,valid,chosen)
            signatures={}
            for output in ('Body Shell','Essential Structure','Hosts'):
                ev,mesh=evaluate(output,parameters)
                signatures[output]=geometry_hash(mesh)
                if output=='Body Shell':
                    topology=audit_shell(mesh)
                    assert topology['components']==1 and topology['nonmanifold']==0 and topology['degenerate']==0 and min(topology['volume'])>0,(profile,row,topology)
                if output=='Essential Structure':
                    roof_audit=audit_shell(mesh)
                    assert roof_audit['nonmanifold']==0 and roof_audit['degenerate']==0 and min(roof_audit['volume'])>0,(profile,row,roof_audit)
                if output=='Hosts':
                    ids=[v.value for v in mesh.attributes['host_id'].data]
                    assert len(ids)==len(set(ids)),(profile,row,ids)
                    host_count=len(ids)
                ev.to_mesh_clear()
                for seed in (7,19):
                    ev,mesh=evaluate(output,dict(parameters,Seed=seed))
                    assert geometry_hash(mesh)==signatures[output],(profile,row,output,seed)
                    ev.to_mesh_clear()
            surfaces=[]
            for seed in (0,1,7,19,20,41,73,99):
                ev,mesh=evaluate('Surface',dict(parameters,Seed=seed))
                surfaces.append(geometry_hash(mesh));ev.to_mesh_clear()
            assert len(set(surfaces))>1,(profile,row,'surface variation absent')
            ev,mesh=evaluate('Hosts',parameters)
            targets=[]
            for index in range(len(mesh.vertices)):
                role=mesh.attributes['host_role'].data[index].value
                facade=mesh.attributes['facade_id'].data[index].value
                floor=mesh.attributes['floor_id'].data[index].value
                if facade==0 and (role in (2,5) or (profile==2 and role==1 and floor==1)):
                    targets.append((tuple(mesh.vertices[index].co),
                                    tuple(mesh.attributes['nominal_size'].data[index].vector),
                                    mesh.attributes['host_id'].data[index].value))
            ev.to_mesh_clear()
            clearances=[]
            for seed in (1,7,19):
                ev,mesh=evaluate('Geometry',dict(parameters,Seed=seed))
                clearance=opening_rays(mesh,targets);ev.to_mesh_clear()
                assert clearance['passed'],(profile,row,seed,clearance)
                clearances.append(dict(seed=seed,**clearance))
            records.append(dict(profile=profile,candidate=row,body=topology,host_count=host_count,
                                essential=roof_audit,signatures=signatures,
                                surface_shapes=len(set(surfaces)),opening_clearances=clearances))
            print('PCGS_SELFTEST_CANDIDATE '+str(profile)+' '+str(row['id']),flush=True)
        for bounds in (dict(Width=6.5,Depth=4.5,**{'Floor Height':2.8,'Roof Height':2.}),
                       dict(Width=13.,Depth=8.,**{'Floor Height':3.8,'Roof Height':4.})) if profile==1 else (
                       dict(Width=4.6,Depth=8.,Units=1,Floors=1,**{'Floor Height':2.5,'Roof Height':.8}),
                       dict(Width=48.,Depth=18.,Units=6,Floors=2,**{'Floor Height':3.2,'Roof Height':2.})):
            for row in candidates:
                parameters=dict(bounds,**{'Wing Mode':row['wing']+2,'Roof Mode':1,
                    'Gables Mode' if profile==1 else 'Eaves Mode':row['gables' if profile==1 else 'eaves']+1})
                ev,mesh=evaluate('Body Shell',parameters)
                topology=audit_shell(mesh);ev.to_mesh_clear()
                assert topology['components']==1 and topology['nonmanifold']==0 and topology['degenerate']==0 and min(topology['volume'])>0,(profile,row,bounds,topology)
    report=dict(passed=True,candidates=len(records),records=records)
    if args.report:Path(args.report).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('COTTAGE_MACHIYA_SELFTEST '+json.dumps(dict(passed=True,candidates=len(records))))


if __name__=='__main__':main()
