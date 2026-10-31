"""Read-only independent audit of saved second-batch live Geometry Nodes.

Tests each output, finite seed samples, repeatability, layer independence,
dimension/count response, protected fixed geometry, and real empty spaces.
No .blend writes or repairs; all temporary graphs/parameters remain in memory.
"""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pcg_batch2_core as C
from integrate_pcg_batch2 import accepted_signature,MASTER,PACKAGE
from build_building_pcg import set_modifier_input
from validate_architecture_references import _components

FRAME_FIELDS={0:('wing_width','return_depth','court_width','court_depth','high_height','low_height','floors'),
              1:('width','depth','height','floors','floor_height','court_width','court_depth','passage_width'),
              2:('tower_width','tower_depth','tower_center_y','spine_width','spine_depth','width','depth'),
              3:('bay_width','bay_center','bay_projection','entry_gap','floors','main_height','households'),
              4:('wing_depth','main_bays','return_bays','height','floors'),
              5:('slab_depth','core_width','core_depth','core_top','core_center_x')}


class Checks:
    def __init__(self):self.rows=[]
    def add(self,name,passed,details=None):
        row=dict(name=name,passed=bool(passed))
        if details is not None:row['details']=details
        self.rows.append(row)


def fingerprint(mesh):
    digest=hashlib.sha256()
    for coll,attr,kind,count in ((mesh.vertices,'co','f',len(mesh.vertices)*3),
            (mesh.loops,'vertex_index','i',len(mesh.loops)),
            (mesh.polygons,'loop_total','i',len(mesh.polygons)),
            (mesh.polygons,'material_index','i',len(mesh.polygons))):
        vals=array(kind,[0])*count;coll.foreach_get(attr,vals);digest.update(vals.tobytes())
    digest.update(json.dumps([m.name if m else None for m in mesh.materials]).encode())
    return digest.hexdigest()


def probe_tree(tree,output):
    result=tree.copy();result.name='Audit_'+output
    out=next(n for n in result.nodes if n.type=='GROUP_OUTPUT')
    source=out.inputs[output].links[0].from_socket
    for link in list(out.inputs['Geometry'].links):result.links.remove(link)
    result.links.new(source,out.inputs['Geometry'])
    return result


def capture(obj,mod,tree,output='Geometry',audit=False):
    original=mod.node_group;mod.node_group=tree;obj.update_tag();bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh()
    try:
        data=dict(hash=fingerprint(mesh),vertices=len(mesh.vertices),faces=len(mesh.polygons))
        if mesh.vertices:
            data['low']=[min(v.co[k] for v in mesh.vertices) for k in range(3)]
            data['high']=[max(v.co[k] for v in mesh.vertices) for k in range(3)]
        if output=='Resolved State':
            data['state']={a.name:float(a.data[0].value) for a in mesh.attributes
                           if a.name.startswith('pcg2_') and a.data_type in ('FLOAT','INT') and len(a.data)}
        if output=='Hosts':
            attrs={}
            for attr in mesh.attributes:
                if not attr.name.startswith('pcg2_'):continue
                if attr.data_type in ('INT','FLOAT'):attrs[attr.name]=[x.value for x in attr.data]
                elif attr.data_type=='FLOAT_VECTOR':attrs[attr.name]=[list(x.vector) for x in attr.data]
            data['attributes']=attrs
            data['contract_hash']=hashlib.sha256(json.dumps(attrs,sort_keys=True).encode()).hexdigest()
            ids=attrs.get('pcg2_host_id',[])
            data['unique_ids']=len(ids)==len(set(ids))==len(mesh.vertices)
            positions=attrs.get('pcg2_position',[])
            data['position_matches']=len(positions)==len(mesh.vertices) and all((Vector(p)-v.co).length<1e-5 for p,v in zip(positions,mesh.vertices))
            data['metadata_finite']=all(math.isfinite(float(x)) for key,values in attrs.items() for row in values for x in (row if isinstance(row,list) else [row]))
            data['nominal_valid']=len(attrs.get('pcg2_nominal_size',[]))==len(mesh.vertices) and all(x>0 for row in attrs.get('pcg2_nominal_size',[]) for x in row)
            data['role_valid']=len(attrs.get('pcg2_host_role',[]))==len(mesh.vertices) and set(attrs['pcg2_host_role']).issubset(set(range(7)))
        if audit and mesh.polygons:
            bm=bmesh.new();bm.from_mesh(mesh)
            try:
                comps=_components(bm)
                data.update(finite=all(math.isfinite(float(x)) for v in mesh.vertices for x in v.co),
                            nonmanifold=sum(not e.is_manifold for e in bm.edges),
                            inconsistent=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                            degenerate=sum(f.calc_area()<1e-10 for f in bm.faces),
                            loose=sum(not v.link_faces for v in bm.verts),components=len(comps),
                            nonpositive=sum(c['signed_volume_m3']<=1e-11 for c in comps),
                            volume=sum(c['signed_volume_m3'] for c in comps),
                            unused_empty_material_slots=sum(m is None and not any(p.material_index==i for p in mesh.polygons) for i,m in enumerate(mesh.materials)),
                            materials_valid=bool(mesh.materials)
                               and all(0<=p.material_index<len(mesh.materials) and mesh.materials[p.material_index] is not None for p in mesh.polygons))
            finally:bm.free()
        return data
    finally:
        ev.to_mesh_clear();mod.node_group=original


def audit_checks(checks,prefix,data,single=False):
    checks.add(prefix+' nonempty finite mesh',data['vertices']>0 and data['faces']>0 and data.get('finite'),data)
    checks.add(prefix+' closed outward nondegenerate',all(data.get(k)==0 for k in ('nonmanifold','inconsistent','degenerate','loose','nonpositive')),data)
    checks.add(prefix+' valid materials',data.get('materials_valid'))
    if single:checks.add(prefix+' single exterior envelope',data.get('components')==1,data.get('components'))


def setparams(obj,mod,values):
    sockets={s.name:s.identifier for s in mod.node_group.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    for k,v in values.items():set_modifier_input(mod,sockets[k],v)
    obj.update_tag();bpy.context.view_layer.update()


def spatial_checks(checks,obj,mod,tree,pid,params,state,body_tree=None,hostdata=None,prefix=''):
    original=mod.node_group;mod.node_group=tree;obj.update_tag();bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh();bm=bmesh.new();bm.from_mesh(mesh)
    try:
        bvh=BVHTree.FromBMesh(bm)
        w=params['Footprint Width'];d=params['Footprint Depth'];h=max(v.co.z for v in bm.verts)
        def clear(name,origin,direction,distance):
            hit=bvh.ray_cast(Vector(origin),Vector(direction),distance)
            checks.add(C.IDS[pid]+' '+prefix+name,hit[0] is None,dict(origin=origin,direction=direction,distance=distance,hit=list(hit[0]) if hit[0] else None))
        if pid==0:
            clear('L court empty upward',(w*.25,-d*.22,.7),(0,0,1),h+5)
        if pid==1:
            clear('courtyard open sky',(0,0,.3),(0,0,1),h+8)
            clear('vaulted street-to-court passage',(0,-d/2-1,1.2),(0,1,0),d/2+1)
        if pid==4:
            clear('L court open sky',(-w*.16,d*.20,.3),(0,0,1),h+8)
            thick=state['pcg2_wing_depth'];innerfront=-d/2+thick;mainlen=w-thick
            stairx=-w/2+1.6
            clear('main gallery walk lane',(-w/2+.30,innerfront+.70,1.2),(1,0,0),mainlen-1.8)
            clear('stair arrival lane',(stairx,innerfront+.70,1.2),(0,1,0),1.1)
            fh=params['Floor Height'];clear('return tread 7 overhead',(stairx+.60,innerfront+2.60,fh*(.5+7/18)+.03),(0,0,1),.45)
        if pid==2:
            pw=state['pcg2_podium_height'];clear('front podium terrace clear',(0,-d*.43,pw+.25),(0,0,1),1.9)
            checks.add('podium fully supports tower/spine '+prefix,state['pcg2_tower_width']<w and
                       state['pcg2_tower_front']>-d/2 and state['pcg2_spine_back']<d/2,state)
        if pid==5:
            checks.add('slab has fullheight service core',state['pcg2_core_top']>h-4,state)
    finally:bm.free();ev.to_mesh_clear();mod.node_group=original
    if pid in (2,5) and body_tree is not None and hostdata is not None:
        mod.node_group=body_tree;obj.update_tag();bpy.context.view_layer.update()
        ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh();bm=bmesh.new();bm.from_mesh(mesh)
        try:
            bvh=BVHTree.FromBMesh(bm);attrs=hostdata['attributes']
            for i,(role,position) in enumerate(zip(attrs['pcg2_host_role'],attrs['pcg2_position'])):
                if role not in (5,6):continue
                for dx,dy in ((0,0),(-.8,-.6),(.8,.6)):
                    origin=Vector(position)+Vector((dx,dy,.035));hit=bvh.ray_cast(origin,Vector((0,0,-1)),.085)
                    checks.add(C.IDS[pid]+' '+prefix+'equipment/planter shell support '+str(i)+' '+str((dx,dy)),hit[0] is not None,
                               dict(role=role,origin=list(origin),hit=list(hit[0]) if hit[0] else None))
        finally:bm.free();ev.to_mesh_clear();mod.node_group=original


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--catalog',required=True)
    p.add_argument('--report',default='Data/261006-PCG/reports/261011-PCG-nodes.validation.json')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);source=Path(bpy.data.filepath);before=hashlib.sha256(source.read_bytes()).hexdigest()
    catalog=json.loads((ROOT/args.catalog).read_text(encoding='utf-8'));checks=Checks();tree=bpy.data.node_groups[MASTER]
    checks.add('candidate hash matches catalog',before==catalog['candidate_sha256'])
    checks.add('accepted fixed prototype meshes preserved',accepted_signature()==catalog['accepted_mesh_signature'])
    checks.add('seven basics plus three seeds only',[s.name for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT']==[s[0] for s in C.INPUTS])
    checks.add('eight semantic outputs',[s.name for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='OUTPUT']==list(C.OUTPUTS))
    for path,digest in catalog['protected_hashes'].items():checks.add('protected '+path,hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest)
    probes={o:probe_tree(tree,o) for o in C.OUTPUTS};samples=[]
    for rec in catalog['samples']:
        pid=rec['id'];bpy.context.window.scene=bpy.data.scenes[rec['scene']];obj=bpy.data.objects[rec['object']];mod=obj.modifiers['PCG Batch2'];params=rec['parameters']
        setparams(obj,mod,params);baseline={o:capture(obj,mod,probes[o],o,audit=o in ('Geometry','Body Shell','Essential Structure','Surface')) for o in C.OUTPUTS}
        for out in ('Body Shell','Essential Structure','Surface','Geometry'):audit_checks(checks,C.IDS[pid]+' '+out,baseline[out],single=out=='Body Shell')
        checks.add(C.IDS[pid]+' meaningful semantic hosts',baseline['Hosts']['vertices']>10)
        checks.add(C.IDS[pid]+' host contract valid',all(baseline['Hosts'][key] for key in ('unique_ids','position_matches','metadata_finite','nominal_valid','role_valid')))
        spatial_checks(checks,obj,mod,probes['Geometry'],pid,params,baseline['Resolved State']['state'],probes['Body Shell'],baseline['Hosts'])
        seed_variants={}
        for layer in ('Surface Seed','Structure Seed','Frame Seed'):
            hashes=[]
            for seed in (1,19,37):
                setparams(obj,mod,dict(params,**{layer:seed}))
                value=capture(obj,mod,probes['Geometry'],audit=True);audit_checks(checks,C.IDS[pid]+' '+layer+' '+str(seed),value)
                hashes.append(value['hash'])
                if layer=='Surface Seed':
                    for stable in ('Body Shell','Essential Structure','Hosts'):
                        same=capture(obj,mod,probes[stable],stable)
                        checks.add(C.IDS[pid]+' surface preserves '+stable+' '+str(seed),same.get('contract_hash',same['hash'])==baseline[stable].get('contract_hash',baseline[stable]['hash']))
                if layer=='Structure Seed':
                    resolved=capture(obj,mod,probes['Resolved State'],'Resolved State')['state'];previous=baseline['Resolved State']['state']
                    keys=['pcg2_'+k for k in FRAME_FIELDS[pid]]
                    checks.add(C.IDS[pid]+' structure preserves frame '+str(seed),
                               all(k in resolved and k in previous and abs(resolved[k]-previous[k])<1e-5 for k in keys),
                               dict(current={k:resolved.get(k) for k in keys},baseline={k:previous.get(k) for k in keys}))
            seed_variants[layer]=len(set(hashes+[baseline['Geometry']['hash']]))
            checks.add(C.IDS[pid]+' '+layer+' changes appearance',seed_variants[layer]>=2,seed_variants[layer])
        setparams(obj,mod,params)
        restored=capture(obj,mod,probes['Geometry'])
        checks.add(C.IDS[pid]+' reproducible after seed changes',restored['hash']==baseline['Geometry']['hash'])
        varied=dict(params,**{'Footprint Width':params['Footprint Width']*1.12,'Footprint Depth':params['Footprint Depth']*1.07,'Floors':params['Floors']+1})
        setparams(obj,mod,varied);dimensioned=capture(obj,mod,probes['Geometry'],audit=True);audit_checks(checks,C.IDS[pid]+' dimension/floor variation',dimensioned)
        checks.add(C.IDS[pid]+' real count and dimension response',dimensioned['hash']!=baseline['Geometry']['hash'] and dimensioned['vertices']!=baseline['Geometry']['vertices'])
        setparams(obj,mod,params)
        samples.append(dict(id=pid,outputs=baseline,seed_unique_counts=seed_variants,dimension_response=dimensioned))
        print('__PCG2_AUDIT_TYPE__'+json.dumps(dict(id=pid,failures=sum(not x['passed'] for x in checks.rows)),ensure_ascii=False),flush=True)
    # Test the actual 18 displayed seed combinations, since independent-layer
    # success alone does not prove their combined geometry remains valid.
    scene=bpy.data.scenes['PCG_Batch2_Seed_Comparison'];bpy.context.window.scene=scene
    for obj in scene.objects:
        if 'pcg2_id' not in obj:continue
        mod=obj.modifiers['PCG Batch2'];data=capture(obj,mod,probes['Geometry'],audit=True);audit_checks(checks,obj.name+' combined displayed seeds',data)
        params=json.loads(obj['pcg2_parameters_json']);state=capture(obj,mod,probes['Resolved State'],'Resolved State')['state']
        hosts=capture(obj,mod,probes['Hosts'],'Hosts')
        spatial_checks(checks,obj,mod,probes['Geometry'],obj['pcg2_id'],params,state,probes['Body Shell'],hosts,prefix=obj.name+' ')
    checks.add('read-only source bytes unchanged',hashlib.sha256(source.read_bytes()).hexdigest()==before)
    failures=[x for x in checks.rows if not x['passed']]
    report=dict(source=source.relative_to(ROOT).as_posix(),source_sha256=before,passed=not failures,
                total=len(checks.rows),pass_count=len(checks.rows)-len(failures),fail_count=len(failures),
                coverage='Six defaults; three finite seeds per independent layer; dimensions+floor response;18 combined display samples. Not exhaustive parameters/collision certification.',
                samples=samples,checks=checks.rows,failures=failures,saved_blend=False)
    target=(ROOT/args.report).resolve();target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCG2_AUDIT__'+json.dumps(dict(total=report['total'],failures=len(failures))))
    if failures:raise RuntimeError('Second-batch saved-file audit failed; inspect report')


if __name__=='__main__':main()
