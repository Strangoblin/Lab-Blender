"""Saved-file host/component compatibility gate; never saves the blend.

Forces complete surface-family choices on a minimal structural host cover,
checks stable surviving identities, and ray-tests actual openings and frames.
Material changes do not count as geometric family coverage. Blender Python.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import traceback

import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_structure_core as core
import pcg_lowrise_variation as surface
from validate_pcg_structures import Router, locks, read_mesh, point_records, topology
from validate_building_pcg import interface_sockets

FAMILIES = {
    0:{1:(1,3),2:(2,3),105:(105,1)},
    1:{3:(1,2),4:(2,2)},
    2:{6:(1,3),7:(2,2),8:(3,2)},
    3:{9:(9,3),10:(10,2),11:(11,3)},
    4:{12:(41,3),14:(43,1)},5:{13:(41,3),14:(43,1)},
}
ROLE_FAMILIES = {1:{1,3,6,7,9,12,13},2:{2,4,8,10},3:{10},4:{11},
                 5:{1,3},6:{14,101,102,105},7:{5,103,104},8:set()}


class Checks:
    def __init__(self):self.tests=[];self.cases=[]
    def check(self,name,passed,evidence=None):
        self.tests.append(dict(name=name,passed=bool(passed),evidence=evidence))
        if not passed:print('__PCGS_HOST_FAIL__'+name,flush=True)


def _value(mesh,names,face,default=None):
    for name in names:
        attr=mesh.attributes.get(name)
        if attr:
            if attr.domain=='FACE':return attr.data[face.index].value
            if attr.domain=='POINT':return attr.data[face.vertices[0]].value
    return default


def _surface_records(mesh,hosts,profile):
    records={};missing=[];untagged_openings=[];incompatible=[]
    byid={h['host_id']:h for h in hosts}
    for face in mesh.polygons:
        ident=_value(mesh,('pcg_host_id','host_id'),face,0)
        mat=mesh.materials[face.material_index] if face.material_index<len(mesh.materials) else None
        role=surface._role(mat) if mat else None
        if ident in (0,-1):
            if role in ('glass','door'):
                untagged_openings.append(dict(face=face.index,material_role=role))
            continue
        if ident not in byid:
            missing.append(dict(face=face.index,host_id=ident));continue
        host=byid[ident];family=host['allowed_family'];hostrole=host['host_role']
        if family not in ROLE_FAMILIES.get(hostrole,set()):
            incompatible.append(dict(host_id=ident,role=hostrole,family=family))
        declared_family=_value(mesh,('allowed_family',),face)
        if declared_family not in (None,0,family):
            incompatible.append(dict(host_id=ident,declared_family=declared_family,host_family=family))
        variant=_value(mesh,('pcg_variant_id','pcgv_variant'),face,0)
        channel=_value(mesh,('pcg_channel_id','pcgv_channel'),face)
        count=FAMILIES[profile].get(family,(0,1))[1]
        if variant not in range(count):
            incompatible.append(dict(host_id=ident,variant=variant,certified_count=count))
        item=records.setdefault(ident,dict(host_id=ident,role=hostrole,family=family,
             variants=set(),channels=set(),observed_channel=channel is not None,faces=0))
        item['variants'].add(int(variant))
        # Legacy declarations are reported explicitly, never confused with an
        # observed field. New 0/3 revisions now also publish that field.
        item['channels'].add(int(channel) if channel is not None else FAMILIES[profile].get(family,(0,1))[0])
        item['faces']+=1
    for item in records.values():
        item['variants']=sorted(item['variants']);item['channels']=sorted(item['channels'])
    return records,dict(missing_hosts=missing[:30],untagged_opening_faces=untagged_openings[:30],
                        incompatible=incompatible[:30])


def _bvh(mesh,faces=None):
    return BVHTree.FromPolygons([v.co for v in mesh.vertices],
        [tuple(f.vertices) for f in (faces if faces is not None else mesh.polygons)],all_triangles=False)


def _opening_rays(mesh,hosts,profile):
    bvh=_bvh(mesh);rays=[]
    for h in hosts:
        wanted=h['host_role'] in (2,3,5)
        wanted|=profile==2 and h['host_role']==1 and h['floor_id']==1
        if not wanted:continue
        rot=Euler(h['orientation'],'XYZ').to_matrix();normal=rot@Vector((0,-1,0))
        origin=Vector(h['position']);size=h['nominal_size']
        # The higher entrance sample specifically probes the glazed overlight.
        for x in (-.24,0.,.24):
            for z in (.20,.55,.85):
                point=origin+rot@Vector((x*size[0],0,z*size[2]))
                # Access doors are approached from their actual platform, not
                # from outside its safety railing. The outer rail is audited
                # independently and is allowed to screen the lower door view.
                reach=.30 if h['host_role']==3 else 2.
                hit,norm,index,distance=bvh.ray_cast(point+normal*reach,-normal,reach+1.)
                if index is None:
                    rays.append(dict(host_id=h['host_id'],passed=False,reason='miss'));continue
                face=mesh.polygons[index];mat=mesh.materials[face.material_index]
                role=surface._role(mat);ident=_value(mesh,('pcg_host_id','host_id'),face,0)
                passed=ident==h['host_id'] or role in ('glass','door')
                # The top part of the terrace entrance is a separate overlight
                # host, but remains the same entrance opening responsibility.
                if profile==0 and h['host_role']==2 and z==.85:
                    siblings=[p for p in hosts if p['host_role']==1 and p['unit_id']==h['unit_id']
                              and p['floor_id']==h['floor_id'] and p['facade_id']==h['facade_id']
                              and abs(p['position'][0]-h['position'][0])<.03]
                    passed|=ident in {p['host_id'] for p in siblings}
                    # A door cap behind an actual glass overlight is an error.
                    if role=='door':passed=False
                    if ident==0:passed=role=='glass'
                rays.append(dict(host_id=h['host_id'],sample=[x,z],passed=bool(passed),
                     first_hit_host=ident,first_hit_material_role=role,distance=round(distance,6)))
    return dict(passed=all(x['passed'] for x in rays),count=len(rays),
                failures=[x for x in rays if not x['passed']][:30])


def _attic_roof_clearance(parts,roof,hosts):
    """Real frame polygons against roof slabs, plus underside at outer corners."""
    roofbvh=_bvh(roof);roof_lo=min(v.co.z for v in roof.vertices) if roof.vertices else 0.
    records=[]
    for h in hosts:
        if h['host_role']!=5:continue
        faces=[f for f in parts.polygons if _value(parts,('pcg_host_id','host_id'),f,0)==h['host_id']]
        if not faces:continue
        overlaps=_bvh(parts,faces).overlap(roofbvh)
        verts={i for f in faces for i in f.vertices}
        upper=max(parts.vertices[i].co.z for i in verts)
        # Probe both complete-frame upper corners at its head/reveal mid-depth.
        xs=[min(parts.vertices[i].co.x for i in verts),max(parts.vertices[i].co.x for i in verts)]
        y=h['position'][1]-.09;distances=[]
        for x in xs:
            start=Vector((x,y,roof_lo-1.))
            hit,norm,index,distance=roofbvh.ray_cast(start,Vector((0,0,1)),100.)
            distances.append(None if hit is None else round(hit.z-upper,6))
        passed=not overlaps and all(d is None or d>=.02 for d in distances)
        records.append(dict(host_id=h['host_id'],passed=passed,actual_overlap_pairs=len(overlaps),
                            roof_underside_clearances=distances,frame_upper=round(upper,6)))
    return dict(passed=all(x['passed'] for x in records),records=records)


def _duplicates(mesh):
    groups=defaultdict(list)
    for face in mesh.polygons:
        key=tuple(sorted(tuple(round(float(c),6) for c in mesh.vertices[i].co) for i in face.vertices))
        groups[key].append(face)
    result=[]
    for points,faces in groups.items():
        if len(faces)>1:
            result.append(dict(points=points,faces=[dict(index=f.index,
                host_id=_value(mesh,('pcg_host_id','host_id'),f,0),
                channel=_value(mesh,('pcg_channel_id','pcgv_channel'),f,0),
                material=mesh.materials[f.material_index].name) for f in faces]))
    return result[:20]


def _balcony_checks(v,name,hosts,essential,surface_mesh,details_off):
    doors=[h for h in hosts if h['host_role']==3]
    rails=[h for h in hosts if h['host_role']==4]
    if not doors:
        v.check(name+'/no_orphan_balcony_rail',not rails);return
    v.check(name+'/balcony_real_door_family',all(h['allowed_family']==10 for h in doors))
    v.check(name+'/balcony_has_support_and_rail',bool(rails) and all(h['support_id']>=0 for h in doors))
    # Platform is in the fixed stream, while railing is in required Surface.
    for door in doors:
        matches=[h for h in rails if h['floor_id']==door['floor_id']]
        v.check(name+f'/door{door["host_id"]}/platform_datum',bool(matches)
            and min(abs(h['position'][2]-door['position'][2]) for h in matches)<1e-5)
    byid={h['host_id']:h for h in hosts}
    on,_=_surface_records(surface_mesh,hosts,3);off,_=_surface_records(details_off,hosts,3)
    ids={h['host_id'] for h in rails}
    v.check(name+'/DetailsFalse/required_rails_present',ids.issubset(off)
            and all(on[i]['faces']==off[i]['faces'] and on[i]['variants']==off[i]['variants'] for i in ids))
    # At a quarter of the platform span, a downward ray must meet the actual
    # deck top at the resolved door bottom, not just matching metadata.
    bvh=_bvh(essential);evidence=[]
    for rail in rails:
        pos=Vector(rail['position']);size=rail['nominal_size']
        for x in (-.20,.20):
            sample=pos+Vector((size[0]*x,-.6,.05))
            hit,norm,index,distance=bvh.ray_cast(sample,Vector((0,0,-1)),.15)
            passed=hit is not None and abs(hit.z-pos.z)<1e-4
            evidence.append(dict(rail=rail['host_id'],x=x,passed=passed,
                                 deck_z=None if hit is None else round(hit.z,6),door_bottom=pos.z))
    v.check(name+'/actual_platform_top_matches_access',all(x['passed'] for x in evidence),evidence)


def _forced_router(master,profile_tree,profile):
    """Clone only the relevant editable recipe; all writes stay in this process."""
    recipe=profile_tree.copy();recipe.name='__PCGS_FORCE_PROFILE_'+str(profile)
    replacement={}
    for n in list(recipe.nodes):
        if n.bl_idname=='FunctionNodeRandomValue' and n.data_type=='INT' and n.label.startswith('Surface decision '):
            channel=int(n.label.rsplit(' ',1)[1]);constant=recipe.nodes.new('FunctionNodeInputInt')
            constant.name='__PCGS_FORCE_CHANNEL_'+str(channel);constant.integer=0
            for link in list(n.outputs['Value'].links):recipe.links.new(constant.outputs[0],link.to_socket)
            replacement[channel]=constant
    wrapper=master.copy();wrapper.name='__PCGS_FORCE_MASTER_'+str(profile)
    for n in wrapper.nodes:
        if n.bl_idname=='GeometryNodeGroup' and n.node_tree==profile_tree:n.node_tree=recipe
    return Router(wrapper),recipe,wrapper,replacement


def verify():
    v=Checks();scene=bpy.data.scenes['PCG_Structure_Lab'];bpy.context.window.scene=scene
    master=bpy.data.node_groups['PCG_Building_Structures'];router=Router(master)
    coverage=[]
    try:
        for pid,label in enumerate(core.LABELS):
            obj=scene.objects['PCGS_'+label];mod=obj.modifiers['PCG Structures']
            recipe=bpy.data.node_groups['PCGS_Profile_0'+str(pid)+'_'+label]
            rows=json.loads(recipe['pcgs_grammar_json'])
            defaults={n:s.default_value for n,s in interface_sockets(recipe).items()}
            defaults.update(Profile=pid,Seed=1,Variation=True,Details=True)
            cases=[];survival={};unique_hosts=set()
            def mesh(output,params,use_router=router):
                with use_router.use(obj,mod,output,params):return read_mesh(obj)
            def hosts_for(params,use_router=router):
                m=mesh('Hosts',params,use_router)
                try:return point_records(m)
                finally:bpy.data.meshes.remove(m)
            for row in rows:
                params=dict(defaults,**locks(row));name=f'{pid}/grammar-{row["id"]}'
                hosts=hosts_for(params);byid={h['host_id']:h for h in hosts}
                m=mesh('Surface',params)
                try:
                    records,errors=_surface_records(m,hosts,pid)
                    v.check(name+'/surface_hosts_exist',not errors['missing_hosts'],errors['missing_hosts'])
                    v.check(name+'/door_window_tagged',not errors['untagged_opening_faces'],errors['untagged_opening_faces'])
                    v.check(name+'/role_family_compatible',not errors['incompatible'],errors['incompatible'])
                    observed=all(r['observed_channel'] for r in records.values() if r['family'] in FAMILIES[pid])
                    v.check(name+'/component_channels_observed',observed)
                    if pid==1:
                        roof=mesh('Essential Structure',params)
                        try:
                            clearance=_attic_roof_clearance(m,roof,hosts)
                            v.check(name+'/actual_attic_frame_clears_roof_undersides',clearance['passed'],clearance)
                        finally:bpy.data.meshes.remove(roof)
                    if pid==3:
                        essential=mesh('Essential Structure',params);off=mesh('Surface',dict(params,Details=False))
                        try:_balcony_checks(v,name,hosts,essential,m,off)
                        finally:
                            bpy.data.meshes.remove(essential);bpy.data.meshes.remove(off)
                finally:bpy.data.meshes.remove(m)
                for ident,record in records.items():
                    key=(ident,record['role'],record['family'])
                    choice=(tuple(record['variants']),tuple(record['channels']))
                    if key in survival:
                        v.check(name+f'/surviving-host-{ident}/choice-stable',survival[key]==choice,
                                dict(before=survival[key],after=choice))
                    else:survival[key]=choice
                whole=mesh('Geometry',params)
                try:
                    rays=_opening_rays(whole,hosts,pid)
                    v.check(name+'/opening_9point_rays',rays['passed'],rays)
                finally:bpy.data.meshes.remove(whole)
                present={(h['host_id'],h['host_role'],h['allowed_family']) for h in hosts if h['allowed_family'] in FAMILIES[pid]}
                unique_hosts|=present;cases.append(dict(row=row,params=params,hosts=hosts,present=present))
                v.cases.append(dict(name=name,host_count=len(hosts),tagged_surface_hosts=len(records)))
                print('__PCGS_HOST_CASE__'+name,flush=True)
            # Repetition adds real semantic addresses even though its component
            # family is unchanged. Cover those addresses too, keeping each
            # dwelling's dimensions equal to its accepted default unit span.
            if pid in (0,2,3):
                row=(next(r for r in rows if r['bay']==1) if pid==0 else
                     rows[0] if pid==2 else
                     next(r for r in rows if r['roof']==2 and r['wing']==1 and r['balcony']==1))
                params=dict(defaults,**locks(row))
                if pid in (0,2):
                    count=8 if pid==0 else 6
                    params.update(Units=count,Width=defaults['Width']/defaults['Units']*count)
                else:params.update(Floors=3)
                hosts=hosts_for(params)
                present={(h['host_id'],h['host_role'],h['allowed_family']) for h in hosts
                         if h['allowed_family'] in FAMILIES[pid]}
                unique_hosts|=present
                cases.append(dict(row=row,params=params,hosts=hosts,present=present))
                v.cases.append(dict(name=f'{pid}/maximum_repetition_host_cover',
                                     host_count=len(hosts),parameters=params))
            # Greedy finite set cover avoids ornamental Cartesian products but
            # still visits every semantic new host with every registered member.
            selected=[];remaining=set(unique_hosts)
            while remaining:
                best=max(cases,key=lambda c:len(c['present']&remaining))
                gained=best['present']&remaining
                if not gained:raise AssertionError('Host cover cannot complete')
                selected.append(best);remaining-=gained
            forced,copy,wrapper,nodes=_forced_router(master,recipe,pid)
            installed=defaultdict(set)
            try:
                rounds=max((count for channel,count in FAMILIES[pid].values()),default=1)
                for alternative in range(rounds):
                    counts={channel:count for channel,count in FAMILIES[pid].values()}
                    for channel,node in nodes.items():node.integer=alternative%counts.get(channel,3)
                    copy.update_tag()
                    for case in selected:
                        params=case['params'];name=f'{pid}/forced-variant{alternative}/grammar-{case["row"]["id"]}'
                        m=mesh('Surface',params,forced)
                        try:
                            records,errors=_surface_records(m,case['hosts'],pid)
                            audit=topology(m)
                            evidence=dict(errors=audit['errors'],duplicate_faces=_duplicates(m)) if audit['errors'] else None
                            v.check(name+'/closed_complete_modules',not audit['errors'],evidence)
                            v.check(name+'/correct_independent_host_installation',not any(errors.values()),errors)
                            if pid==1:
                                roof=mesh('Essential Structure',params,forced)
                                try:
                                    clear=_attic_roof_clearance(m,roof,case['hosts'])
                                    v.check(name+'/frame_roof_clearance',clear['passed'],clear)
                                finally:bpy.data.meshes.remove(roof)
                            for ident,record in records.items():
                                key=(ident,record['role'],record['family'])
                                if key in unique_hosts:installed[key].update(record['variants'])
                        finally:bpy.data.meshes.remove(m)
                        whole=mesh('Geometry',params,forced)
                        try:
                            rays=_opening_rays(whole,case['hosts'],pid)
                            v.check(name+'/opening_clearances',rays['passed'],rays)
                        finally:bpy.data.meshes.remove(whole)
                missing=[]
                for key in unique_hosts:
                    expected=set(range(FAMILIES[pid][key[2]][1]))
                    if installed[key]!=expected:missing.append(dict(host=key,expected=sorted(expected),actual=sorted(installed[key])))
                v.check(f'{pid}/all_new_host_x_each_registered_member',not missing,missing[:30])
                coverage.append(dict(profile=pid,unique_host_role_family_count=len(unique_hosts),
                     forced_structural_rows=[c['row']['id'] for c in selected],rounds=rounds,
                     forced_parameters=[c['params'] for c in selected],
                     complete_pairs=sum(len(x) for x in installed.values()),missing=missing))
            finally:
                forced.close();bpy.data.node_groups.remove(wrapper);bpy.data.node_groups.remove(copy)
    finally:router.close()
    return v,coverage


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source=Path(bpy.data.filepath);before=hashlib.sha256(source.read_bytes()).hexdigest()
    report=dict(source=str(source),source_sha256=before,read_only=True,
                checked_at_utc=datetime.now(timezone.utc).isoformat())
    try:
        v,coverage=verify();report.update(tests=v.tests,cases=v.cases,forced_family_coverage=coverage)
        report.update(passed=all(x['passed'] for x in v.tests),total_checks=len(v.tests),
                      passed_checks=sum(x['passed'] for x in v.tests),
                      coverage_scope='All six profile semantic opening/rail/facade host identities, every registered compatible member; optional untagged chimneys, vents, hoods and bands excluded from member coverage but not from opening collision rays.')
    except Exception:
        report.update(passed=False,exception=traceback.format_exc());print(report['exception'],flush=True)
    report['file_unchanged']=before==hashlib.sha256(source.read_bytes()).hexdigest()
    report['passed']=report['passed'] and report['file_unchanged']
    target=(base.ROOT/a.report).resolve();target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCGS_HOST_VERIFY__'+json.dumps({k:v for k,v in report.items() if k not in ('tests','cases','forced_family_coverage')}),flush=True)
    if not report['passed']:raise RuntimeError('Structure host compatibility validation failed')


if __name__=='__main__':main()
