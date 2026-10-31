"""Independent, read-only macro-leader checks; no generator imports.

The generator-owned schema is intentionally centralized in ``macro_map`` and
``macro_outputs``. Adapt those two readers when the worker publishes its final
metadata contract; numerical expectations come from observed source/output.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if(p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[3]))
from pcg.core.rna import parameters,interface_sockets
from pcg.core.signatures import tree_signature
from pcg_plants.experiments.validate_bezier_cone import (
    ExperimentProbe,axis_points,point_attrs,finite,arc_point,arc_value,taper_evidence,bezier_distances)
from pcg_plants.experiments.validate_fit_random import BASE as FIT_BASE,centers_equal
from pcg_plants.validate_reverse import sha

BASE_DIR=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE=BASE_DIR/'sources/accepted-experiment-macro-20261024.blend'
SOURCE_SHA='e65b99c995c8ff7717d503b05bbfd0703276ac002a9a290968381a1a46003bff'
SEEDS=(7,19,53)
LEADERS={'Mondstadt':[0,3],'Fontaine_Pine':[0],'Ginkgo':[0,3],'Chenyu_B':[0,21]}
MACRO_DEFAULTS={'Macro Family':'Auto','Macro Seed':7,'Macro Variation':0.,'Trunk Height Scale':1.,
                'Lean Limit':25.,'Bend Amount':.15,'First Branch Height':.35}
BASE=dict(FIT_BASE,**MACRO_DEFAULTS)
ZERO_CASES=(('fitted-zero',dict(FIT_BASE)),
            ('manual-combined',dict(FIT_BASE,**{'Curve Mode':'Bezier 4 Controls','Control Variation':.5,'Control Seed':19,
                                               'Surface Variation':.7,'Surface Seed':53})),
            ('fitted-combined',dict(FIT_BASE,**{'Control Variation':.5,'Control Seed':53,'Surface Variation':.8,'Surface Seed':19})))


def macro_map(meta,key):
    """Metadata reader only; no builder function is an expected-value oracle."""
    block=meta.get('macro_random',{})
    maps=block.get('recipe_maps',block.get('recipes',{}))
    if key not in maps:raise KeyError('Required macro_random.recipe_maps['+key+'] metadata missing')
    return maps[key]


def macro_outputs(meta):
    return meta.get('macro_random',{}).get('outputs',{'master_curve':'Master Curve','master_controls':'Master Control Points'})


def curve_source_identity(meta):
    result={}
    for recipe in meta['recipes'].values():
        for axis in recipe['axes']:
            obj=bpy.data.objects[axis['source_object']]
            values=[]
            for spline in obj.data.splines:
                values.extend([tuple(p.co)+tuple([p.radius])for p in spline.points])
            result[obj.name]={'coordinates_radii_sha256':hashlib.sha256(np.asarray(values,dtype=np.float32).tobytes()).hexdigest(),
                              'matrix_world':[list(row)for row in obj.matrix_world]}
    return result


def source_context(meta):
    # Loading a blend leaves matrix_world lazy for objects outside the current
    # scene. Capture observed transforms only after every saved scene has been
    # evaluated; otherwise an untouched bench can appear to change on readback.
    initial_scene=bpy.context.window.scene
    for scene in bpy.data.scenes:
        bpy.context.window.scene=scene
        bpy.context.view_layer.update()
    bpy.context.window.scene=initial_scene
    bpy.context.view_layer.update()
    return {'curves':curve_source_identity(meta),'objects':sorted(obj.name for obj in bpy.data.objects),
            'object_transforms':{obj.name:[list(row)for row in obj.matrix_world]for obj in bpy.data.objects},
            'scenes':sorted(scene.name for scene in bpy.data.scenes),
            'live_values':{key:parameters(bpy.data.objects[r['live_object']].modifiers[r['modifier']])for key,r in meta['recipes'].items()},
            'smooth_signature':tree_signature(bpy.data.node_groups[meta['smooth_normal_reference']['group']])}


def source_baselines():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False)
    meta=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());context=source_context(meta);records={}
    for key,recipe in meta['recipes'].items():
        bpy.context.window.scene=bpy.data.scenes[recipe['scene']]
        probe=ExperimentProbe(bpy.data.objects[recipe['live_object']],recipe['modifier'])
        records[key]={'saved':probe.take('source-saved','Geometry')}
        for label,changes in ZERO_CASES:
            records[key][label]=probe.take(label,'Geometry',changes)
        records[key]['small_seeds']=[probe.take('source-small-'+str(seed),'Skeleton Curves',dict(FIT_BASE,**{'Control Variation':.8,'Control Seed':seed}))for seed in SEEDS]
    return meta,context,records


def _constant(record,name,indices):
    values=point_attrs(record,name)[0][indices]
    if np.ptp(values.astype(float))>2e-5:raise ValueError(name+' must be per-axis constant')
    return float(values[0])


def hierarchy_evidence(skeleton,recipe):
    curves=axis_points(skeleton);rr=point_attrs(skeleton,'pgx_radius')[0].astype(float)
    ids=set(curves);rows=[];scale=max(float(np.ptp(skeleton['co'],axis=0).max()),1.)
    for axis in recipe['axes']:
        own=curves[int(axis['id'])];parent=int(axis['parent']);r=rr[own['index']]
        row={'axis':int(axis['id']),'parent':parent,'minimum_radius':float(r.min()),'u_monotone':bool(np.all(np.diff(own['u'])>0.))}
        if parent>=0:
            effective=_constant(skeleton,'pgx_parent_u',own['index'])
            host=curves[parent];host_r=rr[host['index']]
            expected=arc_point(host['co'],effective);actual_r=arc_value(host['co'],host_r,effective)
            row.update(effective_parent_u=effective,source_parent_u=float(axis['parent_u']),
                       gap=float(np.linalg.norm(own['co'][0]-expected)),parent_radius=actual_r,child_root_radius=float(r[0]),
                       child_parent_ratio=float(r[0]/actual_r),strict_radius=bool(r[0]<actual_r),
                       passed=bool(0.<=effective<=1. and np.linalg.norm(own['co'][0]-expected)<=scale*4e-5 and r[0]<actual_r))
        else:row['passed']=True
        rows.append(row)
    return {'rows':rows,'expected_axes':len(recipe['axes']),'observed_axes':len(ids),
            'children':sum(row['parent']>=0 for row in rows),'maximum_gap':max((row.get('gap',0.)for row in rows),default=0.),
            'maximum_child_parent_ratio':max((row.get('child_parent_ratio',0.)for row in rows),default=0.),
            'passed':ids=={int(a['id'])for a in recipe['axes']}and all(row['passed']and row['minimum_radius']>0. and row['u_monotone']for row in rows)}


def source_u_evidence(record,recipe):
    curves=axis_points(record);source_u=point_attrs(record,'pgx_source_u')[0];rows=[]
    for axis in recipe['axes']:
        curve=curves[int(axis['id'])];u=source_u[curve['index']]
        rows.append({'axis':int(axis['id']),'minimum':float(u.min()),'maximum':float(u.max()),
                     'monotone':bool(np.all(np.diff(u)>=-2e-6)),
                     'passed':bool(np.isfinite(u).all()and abs(u[0])<2e-5 and abs(u[-1]-1.)<2e-5 and np.all(np.diff(u)>=-2e-6))})
    return {'rows':rows,'passed':all(row['passed']for row in rows)}


def master_evidence(master,controls,skeleton,recipe,mapping,expected_root=None):
    index=point_attrs(controls,'pgx_control_index')[0];order=np.argsort(index,kind='stable');cp=controls['co'][order].astype(float)
    if len(cp)!=4 or list(index[order])!=[0,1,2,3]:return {'passed':False,'reason':'Master controls must contain exactly four indexed actual points'}
    scale=max(float(np.linalg.norm(cp[3]-cp[0])),1e-6)
    distances,tt=bezier_distances(master['co'].astype(float),cp)
    chord=cp[3]-cp[0];unit=chord/np.linalg.norm(chord);fractions=((cp[1:3]-cp[0])@unit)/np.linalg.norm(chord)
    curves=axis_points(skeleton);cut_rows=[];prefix_rows=[]
    source_u=point_attrs(skeleton,'pgx_source_u')[0]
    phase=point_attrs(skeleton,'pgx_master_u')[0]
    cuts=mapping.get('source_cuts',{})
    for identity in mapping['leader_ids']:
        axis=curves[int(identity)];cut=float(cuts.get(str(identity),cuts.get(identity,1.)))
        prefix=axis['index'][source_u[axis['index']]<=cut+2e-6]
        prefix_distances,_=bezier_distances(skeleton['co'][prefix].astype(float),cp)
        phases=phase[prefix]
        prefix_rows.append({'axis':int(identity),'prefix_samples':len(prefix),'maximum_master_curve_distance':float(max(prefix_distances,default=0.)),
                            'phase_range':[float(phases.min()),float(phases.max())],
                            'passed':len(prefix)>=2 and max(prefix_distances,default=0.)<=scale*1e-3
                                and np.all(np.diff(phases)>=-2e-5)and phases.min()>=-2e-5 and phases.max()<=1.+2e-5})
    for identity,next_id in zip(mapping['leader_ids'],mapping['leader_ids'][1:]):
        parent=curves[int(identity)];child=curves[int(next_id)]
        cut=_constant(skeleton,'pgx_macro_cut_u',parent['index'])
        anchor=_constant(skeleton,'pgx_parent_u',child['index'])
        point=arc_point(parent['co'],cut)
        gap=float(np.linalg.norm(point-child['co'][0]))
        # One-sided finite segments are an observation of the tessellated
        # curve, not an analytic derivative evaluated by the builder.
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(parent['co'],axis=0),axis=1))]
        seek=cut*arc[-1];seg=max(0,min(len(parent['co'])-2,int(np.searchsorted(arc,seek,side='left')-1)))
        tangent=parent['co'][seg+1]-parent['co'][seg];child_t=child['co'][1]-child['co'][0]
        cosine=float(np.dot(tangent,child_t)/(np.linalg.norm(tangent)*np.linalg.norm(child_t)))
        cut_rows.append({'parent':int(identity),'continuation':int(next_id),'cut_u':cut,'resolved_child_u':anchor,
                         'gap':gap,'one_sided_tangent_cosine':cosine,'passed':gap<=scale*5e-5 and abs(cut-anchor)<2e-5 and cosine>.95})
    root_gap=0. if expected_root is None else float(np.linalg.norm(cp[0]-expected_root))
    return {'controls':cp.tolist(),'handle_progress':fractions.tolist(),'maximum_master_cubic_distance':float(max(distances,default=0.)),
            'fixed_root_gap':root_gap,
            'master_t_monotone':bool(np.all(np.diff(tt)>=-1e-5)),'cuts':cut_rows,'prefixes':prefix_rows,
            'passed':max(distances,default=0.)<=scale*5e-4 and np.all(np.diff(tt)>=-1e-5)
                and root_gap<=scale*4e-5 and 0.<fractions[0]<fractions[1]<1. and all(row['passed']for row in cut_rows+prefix_rows)}


def fork_evidence(record,recipe,mapping,requested):
    curves=axis_points(record);root=int(mapping['leader_ids'][0]);cuts=mapping.get('source_cuts',{})
    cut=float(cuts.get(str(root),cuts.get(root,1.)))
    primary=sorted([axis for axis in recipe['axes']if int(axis['parent'])==root and axis['role']=='scaffold'and float(axis['parent_u'])<=cut+1e-6],key=lambda a:(a['parent_u'],a['id']))
    rows=[]
    for axis in primary:
        curve=curves[int(axis['id'])]
        rows.append({'axis':int(axis['id']),'source':float(axis['parent_u']),'effective':_constant(record,'pgx_parent_u',curve['index'])})
    root_curve=curves[root]
    req=_constant(record,'pgx_macro_fork_requested',root_curve['index']);eff=_constant(record,'pgx_macro_fork_effective',root_curve['index'])
    clamped=_constant(record,'pgx_macro_fork_clamped',root_curve['index'])>.5
    order_ok=all(a['effective']<=b['effective']+2e-6 for a,b in zip(rows,rows[1:]))
    capacity=mapping.get('first_branch_capacity')
    if capacity is None:raise KeyError('Required first_branch_capacity=[low,high] metadata missing')
    low,high=(float(capacity['minimum']),float(capacity['maximum']))if isinstance(capacity,dict)else map(float,capacity)
    outside=not low-2e-5<=req<=high+2e-5
    # A Variation blend may interpolate toward the limited target. Its final
    # result need not equal the unblended request, so that alone is not a clamp.
    clamp_ok=(clamped==outside)and low-2e-5<=eff<=high+2e-5
    return {'rows':rows,'requested':req,'effective':eff,'clamped':clamped,'order_preserved':order_ok,
            'capacity':[low,high],'passed':order_ok and abs(req-requested)<2e-5 and clamp_ok}


def native_evidence(root):
    visited=set();random=[];bad=[]
    def walk(tree):
        if tree.name in visited:return
        visited.add(tree.name)
        for node in tree.nodes:
            if node.bl_idname=='FunctionNodeRandomValue':
                linked=node.inputs['ID'].is_linked
                direct_index=any(link.from_node.bl_idname in{'GeometryNodeInputIndex','GeometryNodeInputID'}for link in node.inputs['ID'].links)
                random.append({'group':tree.name,'node':node.name,'explicit_id':linked,'point_index_id':direct_index})
                if not linked or direct_index:bad.append(node.name)
            if node.type=='GROUP'and node.node_tree:walk(node.node_tree)
    walk(root)
    return {'groups':sorted(visited),'random_nodes':random,'passed':not bad,'bad_ids':bad}


def spread(records,recipe):
    last=LEADERS[recipe['key']][-1]if 'key'in recipe else None
    # If recipe keys are not repeated in records, the caller supplies the final
    # leader ID. Measure endpoints to compare unequal per-axis sample counts.
    if last is None:last=int(next(a['id']for a in reversed(recipe['axes'])if a['role']=='trunk'))
    points=[axis_points(record)[last]['co'][-1]for record in records]
    return float(np.sqrt(np.mean([np.sum((a-b)**2)for i,a in enumerate(points)for b in points[i+1:]])))


def json_value(value):
    if isinstance(value,np.generic):return value.item()
    raise TypeError(type(value).__name__)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--report',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Saved candidate + --disable-autoexec required')
    candidate=Path(bpy.data.filepath).resolve();candidate_sha=sha(candidate);report=(ROOT/args.report).resolve()
    if report.exists()or not report.is_relative_to(BASE_DIR/'reports/macro-handdrawn-v1'):raise ValueError('Fresh macro report required')
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Accepted macro source identity changed')
    old_meta,source_info,old=source_baselines()
    bpy.ops.wm.open_mainfile(filepath=str(candidate),use_scripts=False)
    meta=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());candidate_info=source_context(meta);checks=[];probes={};evidence={}
    def check(name,passed,value=None):checks.append({'name':name,'passed':bool(passed),'evidence':value})
    try:
        check('source_curves_preserved',curve_source_identity(meta)==source_info['curves'])
        check('source_objects_preserved',set(source_info['objects']).issubset({o.name for o in bpy.data.objects}))
        check('source_object_transforms_preserved',all(name in candidate_info['object_transforms'] and candidate_info['object_transforms'][name]==matrix
                                                       for name,matrix in source_info['object_transforms'].items()))
        check('source_scenes_preserved',set(source_info['scenes']).issubset({s.name for s in bpy.data.scenes}))
        check('smooth_normal_preserved',tree_signature(bpy.data.node_groups[meta['smooth_normal_reference']['group']])==source_info['smooth_signature'])
        for key,recipe in meta['recipes'].items():
            bpy.context.window.scene=bpy.data.scenes[recipe['scene']]
            probe=ExperimentProbe(bpy.data.objects[recipe['live_object']],recipe['modifier']);probes[key]=probe;evidence[key]={}
            fields=interface_sockets(probe.original)
            check(key+'.macro_ports',all(name in fields for name in MACRO_DEFAULTS))
            native=native_evidence(probe.original);check(key+'.native_stable_ids',native['passed'],native)
            saved=parameters(probe.modifier);original=source_info['live_values'][key]
            check(key+'.saved_sampling',saved['Longitudinal Samples']==original['Longitudinal Samples']and saved['Radial Segments']==original['Radial Segments'])
            actual=probe.take('saved-zero','Geometry',{'Macro Variation':0.})
            check(key+'.saved_zero_exact',actual['public']['geometry_sha256']==old[key]['saved']['public']['geometry_sha256'])
            for label,state in ZERO_CASES:
                actual=probe.take(label,'Geometry',dict(state,**{'Macro Variation':0.}))
                check(key+'.zero_exact.'+label,actual['public']['geometry_sha256']==old[key][label]['public']['geometry_sha256'])
            mapping=macro_map(meta,key);check(key+'.leader_ids',list(mapping['leader_ids'])==LEADERS[key],mapping)
            seed_records=[]
            states=[('seed-'+str(seed),dict(BASE,**{'Macro Variation':.8,'Macro Seed':seed}))for seed in SEEDS]
            states += [('upright-min',dict(BASE,**{'Macro Variation':1.,'Macro Family':'Upright','Trunk Height Scale':.65,'Lean Limit':0.,'Bend Amount':0.,'First Branch Height':.02})),
                       ('swept-extreme',dict(BASE,**{'Macro Variation':1.,'Macro Family':'Swept','Trunk Height Scale':1.5,'Lean Limit':35.,'Bend Amount':.3,'First Branch Height':.95})),
                       ('s-extreme',dict(BASE,**{'Macro Variation':1.,'Macro Family':'S-Curve','Trunk Height Scale':1.5,'Lean Limit':35.,'Bend Amount':.3,'Surface Variation':1.,'Surface Scale':3.,'Control Variation':.5}))]
            for label,state in states:
                skeleton=probe.take(label,'Skeleton Curves',state);surface=probe.take(label,'Geometry',state)
                hierarchy=hierarchy_evidence(skeleton,recipe);source_u=source_u_evidence(skeleton,recipe)
                taper=taper_evidence(surface,skeleton,recipe['axes'],32)
                check(key+'.'+label+'.finite',finite(skeleton)and finite(surface))
                check(key+'.'+label+'.hierarchy_radii',hierarchy['passed'],hierarchy)
                check(key+'.'+label+'.source_u',source_u['passed'],source_u)
                check(key+'.'+label+'.actual_surface_radius',taper['passed'],taper)
                fork=fork_evidence(skeleton,recipe,mapping,state['First Branch Height']);check(key+'.'+label+'.fork',fork['passed'],fork)
                outputs=macro_outputs(meta)
                master=probe.take(label,outputs['master_curve'],state);controls=probe.take(label,outputs['master_controls'],state)
                expected_root=axis_points(old[key]['small_seeds'][0])[int(mapping['leader_ids'][0])]['co'][0]
                master_result=master_evidence(master,controls,skeleton,recipe,mapping,expected_root)
                check(key+'.'+label+'.master',master_result['passed'],master_result)
                if state['Macro Variation']==1.:
                    cp=np.asarray(master_result['controls'],float);direction=cp[-1]-cp[0]
                    lean=float(np.degrees(np.arctan2(np.linalg.norm(direction[:2]),direction[2])))
                    check(key+'.'+label+'.lean_limit',direction[2]>0. and lean<=state['Lean Limit']+.02,{'observed_degrees':lean,'limit_degrees':state['Lean Limit']})
                if label.startswith('seed-'):seed_records.append(skeleton)
                evidence[key][label]={'skeleton':skeleton['public'],'surface':surface['public']}
            large=spread(seed_records,dict(recipe,key=key));small=spread(old[key]['small_seeds'],dict(recipe,key=key))
            check(key+'.macro_seed_diversity',len({r['public']['geometry_sha256']for r in seed_records})==3)
            check(key+'.macro_spread_vs_small',large>small*1.5,{'macro_endpoint_rms':large,'old_small_endpoint_rms':small,'minimum_ratio':1.5})
            duplicate=probe.take('seed-repeat','Skeleton Curves',dict(BASE,**{'Macro Variation':.8,'Macro Seed':7}))
            check(key+'.seed_repeat',duplicate['public']['geometry_sha256']==seed_records[0]['public']['geometry_sha256'])
            surface_a=probe.take('surface-isolation-a','Skeleton Curves',dict(BASE,**{'Macro Variation':.8,'Surface Variation':1.,'Surface Seed':7}))
            surface_b=probe.take('surface-isolation-b','Skeleton Curves',dict(BASE,**{'Macro Variation':.8,'Surface Variation':1.,'Surface Seed':53}))
            check(key+'.surface_seed_preserves_centers',centers_equal(surface_a,surface_b))
            endpoint_rows=[]
            for height in(.65,1.5):
                state=dict(BASE,**{'Macro Variation':1.,'Macro Family':'Upright','Lean Limit':0.,'Bend Amount':0.,'Trunk Height Scale':height})
                control=probe.take('height-functional-'+str(height),macro_outputs(meta)['master_controls'],state)
                order=np.argsort(point_attrs(control,'pgx_control_index')[0]);cp=control['co'][order].astype(float);direction=cp[-1]-cp[0]
                lateral=np.linalg.norm(np.cross(cp-cp[0],direction),axis=1)/np.linalg.norm(direction)
                endpoint_rows.append({'scale':height,'height':float(direction[2]),'lateral_endpoint':float(np.linalg.norm(direction[:2])),
                                      'maximum_control_distance_from_chord':float(lateral.max())})
            maximum=max(row['height']for row in endpoint_rows)
            check(key+'.height_functional',endpoint_rows[1]['height']>endpoint_rows[0]['height']*1.5,endpoint_rows)
            check(key+'.zero_lean_and_bend_functional',all(row['lateral_endpoint']<=maximum*3e-5 and row['maximum_control_distance_from_chord']<=maximum*3e-5 for row in endpoint_rows),endpoint_rows)
    except Exception:
        checks.append({'name':'unexpected_exception','passed':False,'evidence':traceback.format_exc()})
    check('source_unchanged_after',sha(SOURCE)==SOURCE_SHA)
    check('candidate_unchanged_after',sha(candidate)==candidate_sha)
    result={'schema':'pcg-plants.macro-independent-validation.v1','candidate':candidate.relative_to(ROOT).as_posix(),'candidate_sha256':candidate_sha,
            'source':SOURCE.relative_to(ROOT).as_posix(),'source_sha256':SOURCE_SHA,'reader_sha256':sha(SCRIPT),
            'checks':checks,'passed':sum(c['passed']for c in checks),'total':len(checks),'failed':[c for c in checks if not c['passed']],
            'evidence':evidence,'probes':{key:probe.records for key,probe in probes.items()}}
    report.parent.mkdir(parents=True,exist_ok=True)
    with report.open('x',encoding='utf-8')as stream:json.dump(result,stream,ensure_ascii=False,indent=2,default=json_value)
    print('MACRO_QA',result['passed'],'/',result['total'],str(report),flush=True)
    if result['failed']:raise RuntimeError('Independent macro checks failed')


if __name__=='__main__':main()
