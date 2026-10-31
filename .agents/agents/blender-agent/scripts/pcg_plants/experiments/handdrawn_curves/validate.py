"""Independent read-only QA of live hand-drawn source-curve geometry.

No node builder is imported. All edits affect a disposable Blender process,
are restored in memory, and never save the candidate or a source asset.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np
from mathutils import Vector

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if (p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[3]))
from pcg.core.rna import parameters,interface_sockets
from pcg.core.signatures import tree_signature
from pcg_plants.experiments.validate_bezier_cone import (
    ExperimentProbe,axis_points,point_attrs,finite,arc_value,
    taper_evidence,ring_radius_scale_evidence)
from pcg_plants.experiments.diagnostics.inspect_user_delta import curve_record
from pcg_plants.validate_reverse import sha

DIRECTORY=ROOT/'Data/261018-PCG-Plants/experiments/handdrawn-curves-v1'
PRODUCTION=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1/PCG-Bezier-Cone-Experiment-v2.blend'
PRODUCTION_SHA='e65b99c995c8ff7717d503b05bbfd0703276ac002a9a290968381a1a46003bff'
BASE={'Longitudinal Samples':65,'Radial Segments':32,'Wood Subdivision':0,
      'Radius Scale':1.,'Branch Radius Limit':.8,'Debug View':'Surface'}


def source_name(value):
    if value is None:return None
    if isinstance(value,dict):return value['datablock']
    return value.name


def config(manifest,values):
    rows=[]
    for row in manifest['axes']:
        identity=int(row['axisID']);ports=row['inputs']
        override=source_name(values[ports['source']])
        effective=override if identity==0 or override is not None else source_name(values['Branch Curve'])
        rows.append({'id':identity,'source':effective,'override':override,
            'enabled':identity==0 or identity<=int(values['Branch Count']),
            'parent':-1 if identity==0 else int(values[ports['parent']]),
            'parent_u':0. if identity==0 else float(values[ports['u']]),
            'ports':ports})
    present=set()
    for row in sorted(rows,key=lambda r:r['id']):
        if row['enabled'] and row['source'] is not None and (row['parent']<0 or row['parent'] in present):present.add(row['id'])
    return rows,present


def skeleton_evidence(record,manifest):
    rows,expected=config(manifest,record['public']['parameters'])
    if not expected:
        return {'expected_axes':[],'observed_axes':[],'passed':len(record['co'])==0,'attachments':[]}
    curves=axis_points(record);radii=point_attrs(record,'pgx_radius')[0]
    observed=set(curves);attachments=[]
    if observed!=expected:
        return {'expected_axes':sorted(expected),'observed_axes':sorted(observed),'passed':False,'attachments':[]}
    samples=int(record['public']['parameters']['Longitudinal Samples'])
    limit=float(record['public']['parameters']['Branch Radius Limit'])
    passed=finite(record) and all(len(curves[i]['co'])==samples for i in expected) and bool(np.all(radii>0.))
    for row in rows:
        identity,parent=row['id'],row['parent']
        if identity not in expected or parent<0:continue
        host,own=curves[parent],curves[identity]
        points=host['co'];distance=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
        p=np.array([np.interp(row['parent_u']*distance[-1],distance,points[:,j]) for j in range(3)])
        parent_radius=arc_value(points,radii[host['index']],row['parent_u'])
        child_radius=float(radii[own['index'][0]])
        gap=float(np.linalg.norm(own['co'][0]-p))
        # Sample Curve reads the final resampled polyline itself; remaining
        # disagreement is float32 arc interpolation at this observed scale.
        tolerance=max(1.,float(np.abs(points).max()))*5e-6
        strict=child_radius<parent_radius
        within_limit=child_radius<=parent_radius*limit+max(2e-8,parent_radius*3e-5)
        attachments.append({'axis':identity,'parent':parent,'u':row['parent_u'],'gap':gap,
            'tolerance':tolerance,'child_root_radius':child_radius,'parent_actual_radius':parent_radius,
            'ratio':child_radius/parent_radius,'strictly_smaller':strict,'within_limit':within_limit})
        passed=passed and gap<=tolerance and strict and within_limit
    return {'expected_axes':sorted(expected),'observed_axes':sorted(observed),'samples':samples,
        'attachments':attachments,'passed':bool(passed)}


def world_source_point(host,source,point):
    return np.asarray(host.matrix_world.inverted()@source.matrix_world@Vector(point),dtype=float)


def endpoint(source,first=True):
    spline=source.data.splines[0]
    if spline.type=='BEZIER':return tuple(spline.bezier_points[0 if first else -1].co)
    return tuple(spline.points[0 if first else -1].co[:3])


def update(source):
    source.data.update_tag();source.update_tag(refresh={'OBJECT','DATA'})
    bpy.context.view_layer.update();bpy.context.evaluated_depsgraph_get().update()


@contextmanager
def temporary_curve_edit(source):
    before=curve_record(source.data);matrix=source.matrix_world.copy()
    try:yield source
    finally:
        source.matrix_world=matrix
        for spline,saved in zip(source.data.splines,before['splines']):
            spline.use_cyclic_u=saved['cyclic']
            if spline.type=='BEZIER':
                for point,row in zip(spline.bezier_points,saved['points']):
                    point.handle_left_type='FREE';point.handle_right_type='FREE'
                    point.co=row['co'];point.handle_left=row['handle_left'];point.handle_right=row['handle_right']
                    point.radius=row['radius'];point.tilt=row['tilt']
                    point.handle_left_type=row['handle_left_type'];point.handle_right_type=row['handle_right_type']
            else:
                for point,row in zip(spline.points,saved['points']):
                    point.co=row['co'];point.radius=row['radius'];point.tilt=row['tilt']
        update(source)
        if curve_record(source.data)!=before:raise RuntimeError('In-memory source curve restoration failed: '+source.name)


def change_shape(source):
    spline=source.data.splines[0]
    scale=max((Vector(endpoint(source,False))-Vector(endpoint(source,True))).length,1.)
    if spline.type=='BEZIER':
        point=spline.bezier_points[0]
        point.handle_right_type='FREE';point.handle_right+=Vector((scale*.15,scale*.07,0.))
    else:
        point=spline.points[min(1,len(spline.points)-1)]
        point.co.x+=scale*.15;point.co.y+=scale*.07
    update(source)


def different_centers(a,b,identity=None):
    aa,bb=axis_points(a),axis_points(b)
    identities=set(aa)&set(bb)
    if identity is not None:identities={identity}
    return any(not np.array_equal(aa[i]['co'],bb[i]['co']) for i in identities)


def visible_axes(record,rows):
    return [r for r in rows if r['id'] in axis_points(record)]


def native_dependencies(tree,source_names):
    pending=[tree];seen=set();infos=[];drivers=[];types=[]
    while pending:
        group=pending.pop()
        if group.as_pointer() in seen:continue
        seen.add(group.as_pointer())
        if group.animation_data and group.animation_data.drivers:drivers.append(group.name)
        for node in group.nodes:
            types.append(node.bl_idname)
            if node.type=='GROUP' and node.node_tree:pending.append(node.node_tree)
            if node.bl_idname=='GeometryNodeObjectInfo':infos.append({'group':group.name,'node':node.name,'space':node.transform_space})
    for name in source_names:
        obj=bpy.data.objects[name]
        for block in (obj,obj.data):
            if block.animation_data and block.animation_data.drivers:drivers.append(block.name)
    return {'object_info_nodes':infos,'drivers':drivers,
        'passed':bool(infos) and all(i['space']=='RELATIVE' for i in infos) and not drivers
            and 'GeometryNodeCurveToMesh' in types and 'GeometryNodeCurvePrimitiveCircle' in types,
        'scope':'Native source references and circular sweep; no builder imports or Python runtime driver'}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--report',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate in background with --disable-autoexec required')
    report=(ROOT/args.report).resolve()
    if report.exists() or not report.is_relative_to(DIRECTORY/'reports'):raise ValueError('Fresh handdrawn report required')
    candidate=Path(bpy.data.filepath).resolve();initial_sha=sha(candidate)
    if sha(PRODUCTION)!=PRODUCTION_SHA:raise RuntimeError('Protected production identity changed before QA')
    bpy.ops.wm.open_mainfile(filepath=str(PRODUCTION))
    production_meta=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    smooth_name=production_meta['smooth_normal_reference']['group']
    smooth_signature=tree_signature(bpy.data.node_groups[smooth_name])
    bpy.ops.wm.open_mainfile(filepath=str(candidate))
    manifest=json.loads(bpy.data.texts['PCH_Manifest.json'].as_string())
    scene=bpy.data.scenes[manifest['scene']];bpy.context.window.scene=scene
    host=bpy.data.objects[manifest['object']];probe=ExperimentProbe(host,manifest['modifier'])
    checks=[]
    def check(name,value,evidence=None):checks.append({'name':name,'passed':bool(value),'evidence':evidence})
    check('production_protected_before',sha(PRODUCTION)==PRODUCTION_SHA)
    check('personal_smooth_normal_reference_preserved',smooth_name in bpy.data.node_groups
        and tree_signature(bpy.data.node_groups[smooth_name])==smooth_signature)
    saved=parameters(probe.modifier);rows,present=config(manifest,saved)
    sources={r['source'] for r in rows if r['source'] is not None}
    sources.add(manifest['swapSourceName'])
    raw_before={name:curve_record(bpy.data.objects[name].data) for name in sources}
    check('nine_axis_manifest',len(rows)==9 and {r['id'] for r in rows}==set(range(9)))
    check('source_curves_raw_and_open',all(bpy.data.objects[n].type=='CURVE' and not bpy.data.objects[n].modifiers
        and len(bpy.data.objects[n].data.splines)==1 and not bpy.data.objects[n].data.splines[0].use_cyclic_u for n in sources))
    check('no_coordinate_parameter_ui',not any(s.socket_type=='NodeSocketVector' for s in interface_sockets(probe.original).values()))
    panels=[item for item in probe.original.interface.items_tree if item.item_type=='PANEL']
    sockets=interface_sockets(probe.original)
    slot_panels=[sockets[row['ports']['source']].parent for row in rows if row['id']>0]
    check('interface_panel_management',len(panels)>=4 and all(panel is not None and panel.default_closed for panel in slot_panels),
          [{'name':panel.name,'default_closed':panel.default_closed} for panel in panels])
    dependencies=native_dependencies(probe.original,sources|{host.name});check('native_live_sources',dependencies['passed'],dependencies)
    for row in manifest['axes']:
        actual=next(r for r in rows if r['id']==int(row['axisID']))
        check('manifest_defaults.axis'+str(actual['id']),actual['override']==row['sourceDefaultName']
            and (actual['id']==0 or actual['parent']==int(row['parentDefault']) and abs(actual['parent_u']-row['UDefault'])<1e-6))
    try:
        base_curve=probe.take('base','Skeleton Curves',BASE);base_mesh=probe.take('base','Geometry',BASE)
        evidence=skeleton_evidence(base_curve,manifest);check('default_hierarchy',evidence['passed'],evidence)
        sweep=taper_evidence(base_mesh,base_curve,visible_axes(base_curve,rows),32);check('default_circular_surface',sweep['passed'],sweep)
        repeat=probe.take('repeat','Geometry',BASE);check('repeat_deterministic',repeat['public']['geometry_sha256']==base_mesh['public']['geometry_sha256'])
        trunk=next(r for r in rows if r['id']==0);trunk_obj=bpy.data.objects[trunk['source']]
        observed=axis_points(base_curve)[0]['co'][0]
        check('trunk_source_start_host_relative',np.linalg.norm(observed-world_source_point(host,trunk_obj,endpoint(trunk_obj)))<2e-5)
        branch=next((r for r in rows if r['id']>0 and r['source'] is not None and any(q['parent']==r['id'] and q['source'] for q in rows)),
                    next(r for r in rows if r['id']>0 and r['source'] is not None))
        branch_obj=bpy.data.objects[branch['source']]
        for label,source,identity in (('trunk',trunk_obj,0),('branch',branch_obj,branch['id'])):
            with temporary_curve_edit(source):
                change_shape(source)
                curve=probe.take('edit-'+label,'Skeleton Curves',BASE)
                evidence=skeleton_evidence(curve,manifest)
                check('live_'+label+'_point_edit',different_centers(base_curve,curve,identity) and evidence['passed'],evidence)
                if label=='branch':
                    descendants=[r for r in rows if r['parent']==identity and r['source'] is not None]
                    check('secondary_roots_follow_branch_edit',bool(descendants) and all(
                        np.linalg.norm(axis_points(curve)[r['id']]['co'][0]-axis_points(base_curve)[r['id']]['co'][0])>1e-6 for r in descendants))
        with temporary_curve_edit(trunk_obj):
            trunk_obj.location+=Vector((.7,-.35,.2));update(trunk_obj)
            curve=probe.take('source-object-transform','Skeleton Curves',BASE)
            check('live_source_object_transform',np.linalg.norm(axis_points(curve)[0]['co'][0]
                -world_source_point(host,trunk_obj,endpoint(trunk_obj)))<2e-5 and skeleton_evidence(curve,manifest)['passed'])
        with temporary_curve_edit(trunk_obj):
            trunk_obj.data.splines[0].use_cyclic_u=True;update(trunk_obj)
            closed=probe.take('invalid-closed-trunk','Geometry',BASE)
            check('closed_nonempty_source_rejected',len(closed['co'])==0)
        with temporary_curve_edit(branch_obj):
            branch_obj.rotation_euler.z+=.35
            branch_obj.scale.x*=1.25;branch_obj.scale.y*=.7;branch_obj.scale.z*=.9
            update(branch_obj)
            state=dict(BASE,**{'Follow Tangent':False,branch['ports']['angle']:0.})
            transformed=probe.take('branch-object-transform','Skeleton Curves',state)
            geometry=axis_points(transformed)[branch['id']]['co']
            expected=world_source_point(host,branch_obj,endpoint(branch_obj,False))-world_source_point(host,branch_obj,endpoint(branch_obj))
            evidence=skeleton_evidence(transformed,manifest)
            check('branch_rotation_and_scale_live',evidence['passed'] and np.linalg.norm(geometry[-1]-geometry[0]-expected)<3e-5,evidence)
        swap=bpy.data.objects[manifest['swapSourceName']]
        state=dict(BASE,**{branch['ports']['source']:swap})
        swapped=probe.take('swap-source','Skeleton Curves',state)
        check('live_source_swap',different_centers(base_curve,swapped,branch['id']) and skeleton_evidence(swapped,manifest)['passed'])
        other_template_axes=[r for r in rows if r['enabled'] and r['id']>0 and r['override'] is None and r['id']!=branch['id']]
        check('slot_override_does_not_replace_other_template_slots',all(
            not different_centers(base_curve,swapped,r['id']) for r in other_template_axes if r['parent']==0))
        template=probe.take('global-template-swap','Skeleton Curves',dict(BASE,**{'Branch Curve':swap}))
        template_evidence=skeleton_evidence(template,manifest)
        check('global_template_updates_unoverridden_slots',template_evidence['passed'] and all(
            different_centers(base_curve,template,r['id']) for r in rows if r['enabled'] and r['id']>0 and r['override'] is None),template_evidence)
        base_points,changed_points=axis_points(base_curve),axis_points(template)
        override_rows=[]
        for row in rows:
            if not row['enabled'] or row['id']==0 or row['override'] is None:continue
            old=base_points[row['id']]['co'];new=changed_points[row['id']]['co']
            old_dist=np.linalg.norm(old[::8,None,:]-old[None,::8,:],axis=2)
            new_dist=np.linalg.norm(new[::8,None,:]-new[None,::8,:],axis=2)
            override_rows.append({'axis':row['id'],'maximum_pair_distance_error':float(np.abs(old_dist-new_dist).max())})
        check('global_template_does_not_replace_override_shape',bool(override_rows) and all(r['maximum_pair_distance_error']<3e-5 for r in override_rows),override_rows)
        unused=next(r for r in rows if not r['enabled'])
        activated=probe.take('activate-empty-slot','Skeleton Curves',dict(BASE,**{unused['ports']['source']:swap,
            unused['ports']['parent']:0,unused['ports']['u']:.6,'Branch Count':unused['id']}))
        evidence=skeleton_evidence(activated,manifest)
        check('empty_slot_can_be_populated_live',unused['id'] in axis_points(activated) and evidence['passed'],evidence)
        empty=probe.take('empty-source-subtree','Skeleton Curves',dict(BASE,**{branch['ports']['source']:None,'Branch Curve':None}))
        evidence=skeleton_evidence(empty,manifest);check('empty_slot_cascades_to_descendants',evidence['passed'],evidence)
        no_trunk=probe.take('empty-trunk','Geometry',dict(BASE,**{trunk['ports']['source']:None}))
        check('empty_trunk_empty_tree',len(no_trunk['co'])==0)
        for count in (0,3,8):
            curve=probe.take('branch-count-'+str(count),'Skeleton Curves',dict(BASE,**{'Branch Count':count}))
            evidence=skeleton_evidence(curve,manifest)
            check('branch_count_live.'+str(count),evidence['passed'],evidence)
        for u in (.2,.8):
            curve=probe.take('attach-u-'+str(u),'Skeleton Curves',dict(BASE,**{branch['ports']['u']:u}))
            evidence=skeleton_evidence(curve,manifest)
            check('attachment_parameter_live.'+str(u),evidence['passed'] and different_centers(base_curve,curve,branch['id']),evidence)
        secondary=next(r for r in rows if r['parent']>0 and r['source'] is not None)
        replacement=next(r['id'] for r in rows if r['id']<secondary['id'] and r['id']!=secondary['parent'] and r['source'] is not None)
        moved=probe.take('reparent-secondary','Skeleton Curves',dict(BASE,**{secondary['ports']['parent']:replacement,secondary['ports']['u']:.7}))
        evidence=skeleton_evidence(moved,manifest);check('earlier_parent_reassignment',evidence['passed'],evidence)
        untranslated=probe.take('follow-tangent-off','Skeleton Curves',dict(BASE,**{'Follow Tangent':False,branch['ports']['angle']:0.}))
        evidence=skeleton_evidence(untranslated,manifest)
        child=axis_points(untranslated)[branch['id']]['co']
        source_vector=world_source_point(host,branch_obj,endpoint(branch_obj,False))-world_source_point(host,branch_obj,endpoint(branch_obj,True))
        check('follow_off_keeps_authored_direction_and_attach',evidence['passed'] and np.linalg.norm(child[-1]-child[0]-source_vector)<3e-5,evidence)
        angle_target=(float(saved[branch['ports']['angle']])+270.)%360.-180.
        angled=probe.take('slot-angle','Skeleton Curves',dict(BASE,**{branch['ports']['angle']:angle_target}))
        angle_evidence=skeleton_evidence(angled,manifest)
        old=axis_points(base_curve)[branch['id']]['co'];new=axis_points(angled)[branch['id']]['co']
        check('slot_angle_live',angle_evidence['passed'] and np.linalg.norm(old[0]-new[0])<3e-5
            and abs(np.linalg.norm(old[-1]-old[0])-np.linalg.norm(new[-1]-new[0]))<3e-5
            and np.linalg.norm(old[-1]-new[-1])>1e-4,angle_evidence)
        for scale in (.5,1.4):
            state=dict(BASE,**{'Radius Scale':scale});curve=probe.take('scale-'+str(scale),'Skeleton Curves',state);mesh=probe.take('scale-'+str(scale),'Geometry',state)
            once=ring_radius_scale_evidence(base_mesh,mesh,scale);radius=skeleton_evidence(curve,manifest)
            check('global_scale_once.'+str(scale),once['passed'] and radius['passed'],{'scale':once,'hierarchy':radius})
        low=dict(BASE,**{'Longitudinal Samples':33,'Radial Segments':16})
        curve=probe.take('lower-resolution','Skeleton Curves',low);mesh=probe.take('lower-resolution','Geometry',low)
        hierarchy=skeleton_evidence(curve,manifest);sweep=taper_evidence(mesh,curve,visible_axes(curve,rows),16)
        check('resolution_live',hierarchy['passed'] and sweep['passed'],{'hierarchy':hierarchy,'surface':sweep})
        sub=probe.take('subdivision','Geometry',dict(BASE,**{'Wood Subdivision':1}))
        check('subdivision_live',finite(sub) and sub['public']['polygons']>base_mesh['public']['polygons'])
        debug=probe.take('debug-skeleton','Geometry',dict(BASE,**{'Debug View':'Skeleton'}))
        check('skeleton_debug_separate',debug['public']['geometry_sha256']==base_curve['public']['geometry_sha256'])
        attachments=probe.take('debug-attachments','Geometry',dict(BASE,**{'Debug View':'Attachments'}))
        check('attachment_debug_visible',finite(attachments) and not attachments['public']['geometry_sha256']==base_mesh['public']['geometry_sha256'])
        with temporary_curve_edit(trunk_obj):
            spline=trunk_obj.data.splines[0]
            points=spline.bezier_points if spline.type=='BEZIER' else spline.points
            off_before=probe.take('curve-radius-disabled-before','Geometry',dict(BASE,**{'Use Curve Radius':False}))
            on_before=probe.take('curve-radius-enabled-before','Skeleton Curves',dict(BASE,**{'Use Curve Radius':True}))
            for p in points:p.radius*=1.5
            update(trunk_obj)
            off_after=probe.take('curve-radius-disabled-after','Geometry',dict(BASE,**{'Use Curve Radius':False}))
            on_after=probe.take('curve-radius-enabled-after','Skeleton Curves',dict(BASE,**{'Use Curve Radius':True}))
            ia=axis_points(on_before)[0]['index'][0];ib=axis_points(on_after)[0]['index'][0]
            ratio=float(point_attrs(on_after,'pgx_radius')[0][ib]/point_attrs(on_before,'pgx_radius')[0][ia])
            evidence=skeleton_evidence(on_after,manifest)
            check('source_radius_optional_multiplier',off_before['public']['geometry_sha256']==off_after['public']['geometry_sha256']
                and abs(ratio-1.5)<2e-5 and evidence['passed'],{'root_radius_ratio':ratio,'hierarchy':evidence})
        # A separate, temporary POLY source proves support independently of the
        # demo's chosen source spline types. It is never saved as an asset.
        data=bpy.data.curves.new('QA_Temporary_POLY','CURVE');data.dimensions='3D'
        spline=data.splines.new('POLY');spline.points.add(2)
        for point,co in zip(spline.points,((0.,0.,0.,1.),(.2,.15,1.,1.),(.6,-.1,2.,1.))):point.co=co;point.radius=1.
        poly=bpy.data.objects.new('QA_Temporary_POLY',data);scene.collection.objects.link(poly)
        try:
            curve=probe.take('temporary-poly-trunk','Skeleton Curves',dict(BASE,**{trunk['ports']['source']:poly}))
            evidence=skeleton_evidence(curve,manifest)
            actual=axis_points(curve)[0]['co']
            check('poly_curve_object_supported',evidence['passed'] and np.linalg.norm(actual[-1]-world_source_point(host,poly,endpoint(poly,False)))<2e-5,evidence)
        finally:bpy.data.objects.remove(poly,do_unlink=True);bpy.data.curves.remove(data)
    except Exception:
        check('probe_completed',False,traceback.format_exc())
    check('raw_source_coordinates_restored',all(curve_record(bpy.data.objects[n].data)==raw for n,raw in raw_before.items()))
    check('candidate_disk_unchanged',sha(candidate)==initial_sha)
    check('production_protected_after',sha(PRODUCTION)==PRODUCTION_SHA)
    result={'schema':'pcg-plants.handdrawn-independent-validation.v1','candidate':str(candidate),'candidate_sha256':initial_sha,
        'reader_sha256':sha(SCRIPT),'checks':checks,'passed':sum(r['passed'] for r in checks),'total':len(checks),
        'failed':[r for r in checks if not r['passed']],'probes':probe.records,
        'scope':'Native real-time source edit, subtree, attachment and actual circular surface behavior; no blend save'}
    report.parent.mkdir(parents=True,exist_ok=True)
    def scalar(value):
        if isinstance(value,np.generic):return value.item()
        raise TypeError('Unsupported evidence type: '+type(value).__name__)
    report.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=scalar),encoding='utf8')
    print(json.dumps({'report':str(report),'passed':result['passed'],'total':result['total']}),flush=True)
    if result['failed']:raise RuntimeError('Independent handdrawn checks failed')


if __name__=='__main__':main()
