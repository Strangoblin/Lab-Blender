"""Independent read-only BVH measurements of stone attic-frame roof clearance."""
import sys
import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pcg_structure_core as core
import pcg_structures_cottage_machiya as cm
import integrate_pcg_structures as integration
import build_building_pcg as base


def output(obj,mod,tree,params,name):
    t=tree.copy()
    out=next(n for n in t.nodes if n.type=='GROUP_OUTPUT' and n.is_active_output)
    src=out.inputs[name].links[0].from_socket
    for link in list(out.inputs['Geometry'].links):t.links.remove(link)
    t.links.new(src,out.inputs['Geometry']);mod.node_group=t
    ids={s.name:s.identifier for s in t.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    for key,value in params.items():base.set_modifier_input(mod,ids[key],value)
    obj.update_tag();bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();dg.update()
    mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
    mod.node_group=tree;bpy.data.node_groups.remove(t)
    return mesh


scene=bpy.data.scenes.new('__Cottage_Roof_Audit');bpy.context.window.scene=scene
coll=bpy.data.collections.new('__Cottage_Roof_Audit');scene.collection.children.link(coll)
assets,palettes,standard=integration.inventory()
families=cm.expression._families(standard)
tree=cm._cottage(assets,palettes[1],coll,families)
obj=bpy.data.objects.new('__Cottage_Roof_Audit',bpy.data.meshes.new('__Cottage_Roof_Audit'));coll.objects.link(obj)
mod=obj.modifiers.new('__Cottage_Roof_Audit','NODES');mod.node_group=tree
defaults={s.name:s.default_value for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
results=[]
source=Path(bpy.data.filepath)
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
for dimensions in ((9.,5.5,3.25,2.93),(6.5,4.5,2.8,2.),(13.,8.,3.8,4.)):
    for seed in (1,7,19):
        params=dict(defaults,Width=dimensions[0],Depth=dimensions[1],Seed=seed,**{'Floor Height':dimensions[2],'Roof Height':dimensions[3]})
        roof=output(obj,mod,tree,params,'Essential Structure')
        surface=output(obj,mod,tree,params,'Surface')
        hosts=output(obj,mod,tree,params,'Hosts')
        roofbvh=BVHTree.FromPolygons([v.co for v in roof.vertices],[list(p.vertices) for p in roof.polygons],all_triangles=False)
        attr=surface.attributes.get('pcg_host_id')
        for hid in (110003,110004):
            coords=[surface.vertices[vi].co.copy() for f in surface.polygons if attr and attr.data[f.index].value==hid for vi in f.vertices]
            if not coords:continue
            lo=Vector([min(v[k] for v in coords) for k in range(3)]);hi=Vector([max(v[k] for v in coords) for k in range(3)])
            hostpoints=[v.co for v in hosts.vertices if hosts.attributes['host_id'].data[v.index].value==hid]
            point=hostpoints[0]
            probes=[]
            for x in (lo.x+.005,hi.x-.005):
                y=point.y-.09
                origin=Vector((x,y,20));hits=[]
                for crossing in range(8):
                    hit,normal,face,distance=roofbvh.ray_cast(origin,Vector((0,0,-1)),30)
                    if hit is None:break
                    hits.append(dict(z=float(hit.z),normal=list(normal),face=int(face)))
                    origin=hit-Vector((0,0,.0001))
                roof_top=hits[0]['z'] if hits else None
                roof_bottom=hits[1]['z'] if len(hits)>1 else None
                clearance=roof_bottom-float(hi.z) if roof_bottom is not None else None
                probes.append(dict(x=float(x),y=float(y),roof_top=roof_top,roof_bottom=roof_bottom,
                                   real_vertical_roof_thickness=roof_top-roof_bottom if roof_bottom is not None else None,
                                   frame_top=float(hi.z),underside_clearance=clearance,
                                   passed=clearance is not None and clearance>=.02,hits=hits))
            results.append(dict(dimensions=dimensions,seed=seed,host=hid,bounds_min=list(lo),bounds_max=list(hi),probes=probes))
        for m in (roof,surface,hosts):bpy.data.meshes.remove(m)
print('__COTTAGE_ROOF_AUDIT__'+json.dumps(results),flush=True)
report=dict(schema=1,read_only=True,checked_at_utc=datetime.now(timezone.utc).isoformat(),
            source=str(source),source_sha256=source_hash,blend_unchanged=source_hash==hashlib.sha256(source.read_bytes()).hexdigest(),
            method='Actual evaluated frame bounds plus sequential downward BVH intersections through roof top and bottom at both outer-frame corners; 0.02m minimum underside clearance.',
            seed_cases=[1,7,19],dimension_cases=['default','minimum','maximum'],
            measured_hosts=18,probe_count=sum(len(r['probes']) for r in results),
            passed=bool(results) and all(p['passed'] for r in results for p in r['probes']),
            minimum_underside_clearance=min((p['underside_clearance'] for r in results for p in r['probes'] if p['underside_clearance'] is not None),default=None),
            measurements=results)
target=base.PCG_ROOT/'reports/261006-PCG.structure.attic-clearance.json'
target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('__ATTIC_CLEARANCE__'+json.dumps({k:v for k,v in report.items() if k!='measurements'}),flush=True)
if not report['passed'] or not report['blend_unchanged']:raise RuntimeError('Attic frame roof clearance audit failed')
