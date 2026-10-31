"""Independent saved-file verification of the structural PCG revision.

Forces every grammar row with explicit locks, probes size boundaries and
separately freezes both streams. Reads installation domains before assembly.
No .blend save, no generated runtime callbacks, no inspection of cached props.
"""
import argparse
from collections import Counter,defaultdict
from contextlib import contextmanager
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import bmesh
import bpy
from mathutils import Vector,Euler
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_structure_core as core
from integrate_modular_pcg import legacy_snapshot
from validate_building_pcg import interface_sockets,modifier_value,set_modifier_value,refresh,audit_node_trees
from validate_building_expansion import connected_components,component_volume
from validate_pcg_variation import _geometry_hash,_hash,_appearance

SEEDS=(0,1,7,19,41,73,99)


class Router:
    def __init__(self,tree):
        self.tree=tree;self.copies={'Geometry':tree}
        for name in core.OUTPUTS[1:]:
            t=tree.copy();t.name='__PCGS_VERIFY_'+name
            out=next(n for n in t.nodes if n.bl_idname=='NodeGroupOutput' and n.is_active_output)
            source=out.inputs[name].links[0].from_socket
            for link in list(out.inputs['Geometry'].links):t.links.remove(link)
            t.links.new(source,out.inputs['Geometry']);self.copies[name]=t

    @contextmanager
    def use(self,obj,mod,output,params):
        savedtree=mod.node_group;sockets=interface_sockets(savedtree)
        saved={n:modifier_value(mod,s) for n,s in sockets.items()}
        try:
            mod.node_group=self.copies[output];current=interface_sockets(mod.node_group)
            for name,value in dict(saved,**params).items():set_modifier_value(mod,current[name],value)
            refresh(obj);yield
        finally:
            mod.node_group=savedtree
            for name,value in saved.items():set_modifier_value(mod,sockets[name],value)
            refresh(obj)

    def close(self):
        for name,tree in self.copies.items():
            if name!='Geometry':bpy.data.node_groups.remove(tree)


def read_mesh(obj):
    dg=refresh(obj);ev=obj.evaluated_get(dg)
    mesh=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=dg)
    return mesh


def attr_value(attr,datum):
    if attr.data_type in ('FLOAT_VECTOR','FLOAT_COLOR','BYTE_COLOR'):
        return [round(float(c),6) for c in getattr(datum,'vector',getattr(datum,'color',[]))]
    return datum.value


def point_records(mesh):
    attrs={a.name:a for a in mesh.attributes if a.domain=='POINT' and not a.name.startswith('.')}
    return [dict(point_position=[round(float(c),6) for c in v.co],
                 **{name:attr_value(attr,attr.data[v.index]) for name,attr in attrs.items()})
            for v in mesh.vertices]


def topology(mesh,single=False):
    errors=[];bm=bmesh.new();bm.from_mesh(mesh)
    try:
        comps=connected_components(bm)
        summary=[];face_components={}
        if not mesh.polygons:errors.append('Empty geometry')
        if single and len(comps)!=1:errors.append('Body must have exactly one connected boundary')
        for i,(verts,edges,faces) in enumerate(comps):
            for f in faces:face_components[f.index]=i
            volume=component_volume(verts,faces)
            item=dict(id=i,vertices=len(verts),faces=len(faces),volume=volume,
                      nonmanifold=sum(not e.is_manifold for e in edges),
                      winding=sum(not e.is_contiguous for e in edges),
                      degenerate=sum(f.calc_area()<=1e-9 for f in faces),
                      euler=len(verts)-len(edges)+len(faces))
            if not math.isfinite(volume) or volume<=1e-9:errors.append('Nonpositive component '+str(i))
            if item['nonmanifold'] or item['winding'] or item['degenerate']:errors.append('Nonclosed/degenerate component '+str(i))
            summary.append(item)
        if any(not math.isfinite(c) for v in mesh.vertices for c in v.co):errors.append('Nonfinite coordinate')
        duplicate=defaultdict(list)
        for face in mesh.polygons:
            key=tuple(sorted(tuple(round(float(c),6) for c in mesh.vertices[i].co) for i in face.vertices))
            duplicate[key].append(face)
        # Closed independent roof sheets, sash bars and repeated trim meet at
        # opposed end caps. These are support contacts, not duplicate skin.
        # The single body may never contain such internal caps/common walls.
        contacts=0;duplicates=0
        for faces in duplicate.values():
            if len(faces)<2:continue
            opposed=(not single and len(faces)==2 and
                face_components[faces[0].index]!=face_components[faces[1].index] and
                faces[0].normal.dot(faces[1].normal)<-.99999)
            if opposed:contacts+=1
            else:duplicates+=len(faces)-1
        if duplicates:errors.append('Coordinate duplicate faces')
        return dict(vertices=len(mesh.vertices),faces=len(mesh.polygons),components=summary,
                    duplicate_faces=duplicates,opposed_closed_support_contacts=contacts,
                    geometry_sha256=_geometry_hash(mesh),errors=errors)
    finally:bm.free()


def locks(row):
    return {'Roof Mode':row['roof'],'Bay Mode':row['bay']+1,'Balcony Mode':row['balcony']+1,
            'Wing Mode':row['wing']+2,'Gables Mode':row['gables']+1,'Eaves Mode':row['eaves']+1,
            'Setback Mode':row['setback']+1,'Mechanical Mode':row['mechanical']+1,'Density Mode':row['density']+1,
            'Structure Variation':True}


def access_rays(mesh,hosts,profile):
    bvh=BVHTree.FromPolygons([v.co for v in mesh.vertices],[list(p.vertices) for p in mesh.polygons],all_triangles=False)
    failures=[];tested=0
    for host in hosts:
        if host.get('host_role') not in (2,3):continue
        orientation=Euler(host['orientation'],'XYZ').to_matrix()
        normal=orientation@Vector((0,-1,0));point=Vector(host['position']);size=host['nominal_size']
        for x in (-.24,0,.24):
            for z in (.25,.55,.85):
                sample=point+orientation@Vector((x*size[0],0,z*size[2]))
                start_distance=.30 if host['host_role']==3 else 2.
                hit,norm,index,distance=bvh.ray_cast(sample+normal*start_distance,-normal,start_distance+1.)
                tested+=1
                # Sealed glass/door may recess into the opening; large solids
                # more than .30m in front of its datum obstruct circulation.
                if hit is None or distance<start_distance-.30-1e-5:
                    failures.append(dict(host=host['host_id'],x=x,z=z,distance=distance,face=index))
    return dict(rays=tested,failures=failures,passed=bool(tested or profile>=4) and not failures)


class Checks:
    def __init__(self):self.tests=[];self.cases=[]
    def check(self,name,passed,evidence=None):
        self.tests.append(dict(name=name,passed=bool(passed),evidence=evidence))
        if not passed:print('__PCGS_FAIL__'+name,flush=True)


def verify():
    v=Checks();scene=bpy.data.scenes['PCG_Structure_Lab'];bpy.context.window.scene=scene
    tree=bpy.data.node_groups['PCG_Building_Structures'];sockets=interface_sockets(tree)
    for spec in core.INPUTS:v.check('interface/'+spec[0],spec[0] in sockets)
    _,errors=audit_node_trees(tree);v.check('graph/valid_links',not errors,errors)
    baseline=json.loads((base.PCG_ROOT/'manifests/baselines/261006-PCG.structure.legacy-baseline.json').read_text(encoding='utf-8'))
    v.check('legacy/exact_all_accepted_datablocks',legacy_snapshot(baseline['names'])==baseline,{k:len(x) for k,x in baseline['names'].items()})
    catalog=json.loads((base.PCG_ROOT/'catalogs/261006-PCG.structure.catalog.json').read_text(encoding='utf-8'))
    v.check('registry/six_types',len(catalog['profiles'])==6)
    v.check('scene/54_live_comparison_objects',len([o for o in bpy.data.scenes['PCG_Structure_Comparison'].objects if o.name.startswith('PCGS_Matrix_') and o.type=='MESH'])==54)
    router=Router(tree)
    try:
        for pid,label in enumerate(core.LABELS):
            obj=scene.objects['PCGS_'+label];mod=obj.modifiers['PCG Structures']
            defaults=catalog['profiles'][pid]['preset'];rows=catalog['profiles'][pid]['grammar']
            appearances=[];bodies=[];states=[];frames=[];host_family_coverage=set()

            def evaluate(output,params):
                with router.use(obj,mod,output,params):return read_mesh(obj)

            def points(output,params):
                m=evaluate(output,params)
                try:return point_records(m)
                finally:bpy.data.meshes.remove(m)

            for row in rows:
                params=dict(defaults,**locks(row));name=f'{pid}/grammar-{row["id"]}'
                state=points('Resolved State',params)
                v.check(name+'/legal',len(state)==1 and state[0].get('pcg_valid') and state[0].get('candidate_id')==row['id'],state)
                if not state or not state[0].get('pcg_valid'):continue
                hosts=points('Hosts',params)
                ids=[h.get('host_id') for h in hosts]
                v.check(name+'/host_unique',len(ids)==len(set(ids)) and bool(ids),dict(count=len(ids)))
                schema=json.loads(bpy.data.node_groups[catalog['profiles'][pid]['group']]['pcgs_host_contract_json'])
                v.check(name+'/host_schema',all(set(schema).issubset(h) for h in hosts))
                v.check(name+'/host_actual_position',all(h.get('position')==h['point_position'] for h in hosts))
                v.check(name+'/host_dimensions',all(all(c>0 for c in h['nominal_size']) and h['clearance']>=0 for h in hosts))
                host_family_coverage.update(h['allowed_family'] for h in hosts)
                geometries={};audits={}
                for output in ('Body Shell','Essential Structure','Surface','Geometry'):
                    m=evaluate(output,params)
                    try:
                        audit=topology(m,output=='Body Shell');audits[output]=audit
                        v.check(name+'/'+output+'/closed',not audit['errors'],audit['errors'])
                        geometries[output]=audit['geometry_sha256']
                        if output=='Geometry':
                            rays=access_rays(m,hosts,pid);v.check(name+'/entrance_clearance',rays['passed'],rays)
                    finally:bpy.data.meshes.remove(m)
                bodies.append(geometries['Body Shell'])
                v.cases.append(dict(name=name,parameters=params,resolved=state,host_count=len(hosts),outputs=audits))
                # Verify independent domains for all seeds on every certified
                # grammar, rather than only the aesthetically chosen gallery.
                invariants={k:[h] for k,h in geometries.items() if k in ('Body Shell','Essential Structure')}
                host_hash=_hash(hosts)
                surface_shapes=set()
                for seed in (1,19,73):
                    probe=dict(params,Seed=seed)
                    for output in invariants:
                        m=evaluate(output,probe)
                        try:invariants[output].append(_geometry_hash(m))
                        finally:bpy.data.meshes.remove(m)
                    v.check(name+f'/Seed{seed}/hosts_fixed',_hash(points('Hosts',probe))==host_hash)
                    with router.use(obj,mod,'Surface',probe):a=_appearance(obj)
                    surface_shapes.add(a['geometry_hash']);appearances.append(a['appearance_hash'])
                for output,hashes in invariants.items():v.check(name+'/'+output+'/surface_seed_invariant',len(set(hashes))==1)
                v.check(name+'/surface_geometry_randomizes',len(surface_shapes)>1)
                off=dict(params,Details=False)
                m=evaluate('Geometry',off)
                try:v.check(name+'/DetailsFalse/closed',not topology(m)['errors'])
                finally:bpy.data.meshes.remove(m)
                m=evaluate('Essential Structure',off)
                try:v.check(name+'/DetailsFalse/essential_preserved',_geometry_hash(m)==geometries['Essential Structure'])
                finally:bpy.data.meshes.remove(m)
                print('__PCGS_CASE__'+name,flush=True)
            # Frame invariant and structural seeds independent of appearance.
            for seed in SEEDS:
                params=dict(defaults,**{'Structure Variation':True,'Wing Mode':1,'Structure Seed':seed})
                state=points('Resolved State',params);states.append(state[0]['candidate_id'])
                frames.append({k:value for k,value in state[0].items() if k.startswith('frame_')})
                h=points('Hosts',params)
                for output in ('Body Shell','Essential Structure'):
                    m=evaluate(output,params)
                    try:geometry=_geometry_hash(m)
                    finally:bpy.data.meshes.remove(m)
                    m=evaluate(output,dict(params,Seed=seed+17))
                    try:v.check(f'{pid}/structure-seed{seed}/{output}/surface-independent',_geometry_hash(m)==geometry)
                    finally:bpy.data.meshes.remove(m)
                v.check(f'{pid}/structure-seed{seed}/host-independent',h==points('Hosts',dict(params,Seed=seed+17)))
                v.check(f'{pid}/structure-seed{seed}/reproducible',state==points('Resolved State',params))
            v.check(f'{pid}/structure_seed_distinct_states',len(set(states))>1,states)
            v.check(f'{pid}/structure_changes_body',len(set(bodies))>1,len(set(bodies)))
            v.check(f'{pid}/frame_fixed',len({_hash(f) for f in frames})==1)
            frozen=dict(defaults,**{'Structure Variation':False,'Wing Mode':1})
            v.check(f'{pid}/structure_switch_freezes',points('Resolved State',dict(frozen,**{'Structure Seed':1}))==points('Resolved State',dict(frozen,**{'Structure Seed':99})))
            recipe=bpy.data.node_groups[catalog['profiles'][pid]['group']]
            base_id=catalog['profiles'][pid]['baseline_id']
            v.check(f'{pid}/default_inherited_baseline',points('Resolved State',defaults)[0]['candidate_id']==base_id)
            if pid in (1,2,3):
                for wing in (False,True):
                    inherited=points('Resolved State',dict(defaults,Wing=wing))[0]
                    v.check(f'{pid}/WingExisting{wing}/inherited',bool(inherited['resolved_wing'])==wing)
            # Surface freeze is checked on full appearance, not only geometry.
            frozen=dict(defaults,Variation=False)
            with router.use(obj,mod,'Geometry',dict(frozen,Seed=1)):a=_appearance(obj)
            with router.use(obj,mod,'Geometry',dict(frozen,Seed=99)):b=_appearance(obj)
            v.check(f'{pid}/surface_switch_freezes',a['appearance_hash']==b['appearance_hash'])
            # Type boundary probes and coupling-specific minimum capacity.
            lowparams=({'Width':(4.3,6.5,4.6,5.4)[pid],'Depth':(6,4.5,8,5.4)[pid],
                        'Floor Height':(2.6,2.8,2.5,2.6)[pid],'Floors':1,'Units':1,
                        'Roof Height':(.9,2,.8,1.1)[pid]} if pid<4 else
                       {'Width':8.,'Depth':6.,'Floor Height':2.5,'Floors':2})
            highparams=({'Width':(56,13,48,10)[pid],'Depth':(14,8,18,10)[pid],
                         'Floor Height':(3.6,3.8,3.2,3.6)[pid],'Floors':(4,1,2,3)[pid],
                         'Units':(8,1,6,1)[pid],'Roof Height':(3,4,2,2.8)[pid]} if pid<4 else
                        {'Width':50.,'Depth':42.,'Floor Height':6.,'Floors':40})
            for kind,sizes in (('minimum',lowparams),('maximum_lowrise_or_40floor_tower',highparams)):
                params=dict(defaults,**sizes,**{'Structure Variation':True,'Wing Mode':1})
                state=points('Resolved State',params)
                v.check(f'{pid}/{kind}/auto_valid',state[0]['pcg_valid'],state)
                for output in ('Body Shell','Essential Structure','Surface'):
                    m=evaluate(output,params)
                    try:audit=topology(m,output=='Body Shell');v.check(f'{pid}/{kind}/{output}/closed',not audit['errors'],audit['errors'])
                    finally:bpy.data.meshes.remove(m)
            bad={'Roof Mode':3 if pid in (0,1,2) else 1 if pid>=4 else 0,
                 'Bay Mode':2 if pid!=0 else 0,'Balcony Mode':2 if pid!=3 else 0}
            if pid==3:bad.update(Floors=1,**{'Balcony Mode':2})
            params=dict(defaults,**bad);state=points('Resolved State',params)
            v.check(f'{pid}/manual_conflict/invalid',not state[0]['pcg_valid'] and state[0]['pcg_error']!=0,state)
            m=evaluate('Geometry',params)
            try:v.check(f'{pid}/manual_conflict/no_building',not m.vertices)
            finally:bpy.data.meshes.remove(m)
            v.check(f'{pid}/manual_conflict/locks_unchanged',all(state[0]['requested_'+k.lower().replace(' ','_')]==value for k,value in bad.items() if k.endswith('Mode')))
            v.cases.append(dict(name=f'{pid}/summary',grammars=len(rows),unique_bodies=len(set(bodies)),host_families=sorted(host_family_coverage),structure_seed_states=states))
    finally:router.close()
    return v


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source=Path(bpy.data.filepath);before=hashlib.sha256(source.read_bytes()).hexdigest()
    report=dict(source=str(source),source_sha256=before,read_only=True,checked_at_utc=datetime.now(timezone.utc).isoformat())
    try:
        v=verify();report.update(tests=v.tests,cases=v.cases)
        report['passed']=all(x['passed'] for x in v.tests)
        report['total_checks']=len(v.tests);report['passed_checks']=sum(x['passed'] for x in v.tests)
    except Exception:
        report.update(passed=False,exception=traceback.format_exc())
        print(report['exception'])
    report['file_unchanged']=before==hashlib.sha256(source.read_bytes()).hexdigest()
    report['passed']=report['passed'] and report['file_unchanged']
    target=(base.ROOT/a.report).resolve();target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCGS_VERIFY__'+json.dumps({k:v for k,v in report.items() if k not in ('tests','cases')}))
    if not report['passed']:raise RuntimeError('Structure validation failed')

if __name__=='__main__':main()
