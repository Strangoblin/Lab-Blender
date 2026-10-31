"""Read-only independent fit and two random-layer checks; no builder imports.

Saved curves, four actual controls, evaluated centers and circular surface rings
provide independent evidence. Data fitting is a small-sample reconstruction,
not a claim about species-wide shape probabilities.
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

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[2]))
from pcg.core.rna import parameters, interface_sockets
from pcg.core.signatures import tree_signature
from pcg_plants.experiments.validate_bezier_cone import (
    ExperimentProbe, axis_points, point_attrs, finite, attachment_evidence,
    taper_evidence, bezier_distances, arc_value, ring_radius_scale_evidence)
from pcg_plants.validate_reverse import sha,record_mesh

BASE_DIR = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE = BASE_DIR / 'sources/accepted-experiment-fit-random-20261024.blend'
SOURCE_SHA = '6446eb5ec2648b73687f3376633bf3e060d8c47aa4df31a758828965a10c9704'
SEEDS = (7, 19, 53)
BASE = {'Curve Mode': 'Fitted Bezier', 'Trunk Prototype': 'Asset Fit', 'Trunk Fit Blend': 1.,
        'Control Seed': 7, 'Control Variation': 0., 'Root Control Strength': 1.,
        'Branch Control Strength': 1., 'Surface Seed': 7, 'Surface Variation': 0.,
        'Surface Scale': 1., 'Longitudinal Samples': 65, 'Radial Segments': 32,
        'Wood Subdivision': 0, 'Radius Scale': 1., 'Branch Radius Limit': .8,
        'Radius Mode': 'Linear Taper', 'Debug View': 'Surface'}


def same_geometry(a, b):
    return a['public']['geometry_sha256'] == b['public']['geometry_sha256']


def centers_equal(a, b):
    aa, bb = axis_points(a), axis_points(b)
    return set(aa) == set(bb) and all(np.array_equal(aa[k]['co'], bb[k]['co']) for k in aa)


def strict_radii(record, recipe):
    curves = axis_points(record)
    radius = point_attrs(record, 'pgx_radius')[0].astype(float)
    rows = []
    for axis in recipe['axes']:
        identity, parent = int(axis['id']), int(axis['parent'])
        own = curves[identity]
        child = radius[own['index']]
        row = {'axis': identity, 'parent': parent, 'minimum_radius': float(child.min())}
        if parent >= 0:
            host = curves[parent]
            actual_parent = arc_value(host['co'], radius[host['index']], axis['parent_u'])
            row.update(child_root_radius=float(child[0]), parent_attachment_radius=actual_parent,
                       ratio=float(child[0] / actual_parent), strictly_smaller=bool(child[0] < actual_parent))
        rows.append(row)
    children = [row for row in rows if row['parent'] >= 0]
    return {'rows': rows, 'child_count': len(children),
            'maximum_child_parent_ratio': max((r['ratio'] for r in children), default=0.),
            'passed': all(r['minimum_radius'] > 0. and r.get('strictly_smaller', True) for r in rows),
            'scope': 'Final surface-effective curve radius sampled from actual parent physical arc; no epsilon in strict inequality'}


def roots_and_endpoints(before, after, axes, variation=0., root_strength=1., branch_strength=1.):
    aa, bb = axis_points(before, controls=True), axis_points(after, controls=True)
    rows = []
    scale = max(1., float(np.abs(before['co']).max()))
    for axis in axes:
        identity = int(axis['id'])
        x, y = aa[identity]['co'], bb[identity]['co']
        span=float(np.linalg.norm(x[-1]-x[0]))
        amount=variation*(root_strength if int(axis['parent'])<0 else branch_strength)
        displacement_bound=span*amount*np.sqrt(2.*.025**2+.015**2)
        row = {'axis': identity,
               'endpoint_span_error': abs(float(np.linalg.norm(x[-1] - x[0]) - np.linalg.norm(y[-1] - y[0]))),
               'endpoint_random_displacement_bound':float(displacement_bound)}
        if int(axis['parent']) < 0:
            row['root_start_error'] = float(np.linalg.norm(x[0] - y[0]))
            row['root_end_error'] = float(np.linalg.norm(x[-1] - y[-1]))
        rows.append(row)
    tolerance = scale * 3e-6
    return {'rows': rows, 'tolerance': tolerance,
            'passed': all(row.get('root_start_error',0.)<=tolerance
                and row['endpoint_span_error']<=row['endpoint_random_displacement_bound']+tolerance
                and row.get('root_end_error',0.)<=row['endpoint_random_displacement_bound']+tolerance for row in rows),
            'scope':'Start fixed; randomized End allowed at most two transverse .025L components and one axial .015L component, scaled by strength; zero variation preserves endpoints'}


def handle_bounds(record,axes):
    points=axis_points(record,controls=True);rows=[]
    for axis in axes:
        p=points[int(axis['id'])]['co'];d=p[-1]-p[0];length=float(np.linalg.norm(d));unit=d/length
        handles=p[1:3]-p[0];fraction=(handles@unit)/length
        lateral=np.linalg.norm(handles-(handles@unit)[:,None]*unit,axis=1)/length
        rows.append({'axis':int(axis['id']),'fractions':fraction.tolist(),'lateral_fractions':lateral.tolist(),
            'passed':bool(fraction[0]>=.05-2e-5 and fraction[0]<=.90+2e-5 and fraction[1]>=.10-2e-5
                and fraction[1]<=.95+2e-5 and fraction[1]-fraction[0]>=.04-2e-5 and lateral.max()<=.45+2e-5)})
    return {'rows':rows,'passed':all(r['passed'] for r in rows)}


def source_points(axis, count=65):
    obj = bpy.data.objects[axis['source_object']]
    spline = obj.data.splines[0]
    raw = np.asarray([tuple(p.co[:3]) for p in spline.points], dtype=float)
    distances = np.r_[0., np.cumsum(np.linalg.norm(np.diff(raw, axis=0), axis=1))]
    uu = np.linspace(0., distances[-1], count)
    return np.stack([np.interp(uu, distances, raw[:, k]) for k in range(3)], axis=1)


def cubic(points, t):
    p = np.asarray(points, dtype=float)
    t = np.asarray(t, dtype=float)[:, None]
    return (1.-t)**3*p[0] + 3.*(1.-t)**2*t*p[1] + 3.*(1.-t)*t*t*p[2] + t**3*p[3]


def fit_evidence(recipe, actual_controls, fit_rows):
    actual = axis_points(actual_controls, controls=True)
    rows = []
    for axis in recipe['axes']:
        identity = int(axis['id'])
        fit = fit_rows[str(identity)]
        expected = np.asarray(fit['controls'], dtype=float)
        observed = actual[identity]['co']
        pair_a = np.linalg.norm(expected[:, None] - expected[None, :], axis=2)
        pair_b = np.linalg.norm(observed[:, None] - observed[None, :], axis=2)
        points = np.asarray(fit['fit_points'], dtype=float)
        tt = np.asarray(fit['fit_parameters_t'], dtype=float)
        resampled = source_points(axis, len(points))
        endpoint_error = max(float(np.linalg.norm(expected[0] - resampled[0])),
                             float(np.linalg.norm(expected[-1] - resampled[-1])))
        residual = np.linalg.norm(cubic(expected, tt) - points, axis=1)
        nearest, _ = bezier_distances(resampled, expected)
        span = max(float(np.linalg.norm(resampled[-1] - resampled[0])), 1e-6)
        rms=float(np.sqrt(np.mean(residual**2)))
        metric_error=max(abs(rms-float(fit['metrics']['rms'])),abs(float(residual.max())-float(fit['metrics']['max'])))
        root_error=0.
        if int(axis['parent'])<0:
            root_error=float(np.linalg.norm(observed-(expected+np.asarray(axis['source_origin'],dtype=float)),axis=1).max())
        rows.append({'axis': identity, 'endpoint_error': endpoint_error,
                     'fit_point_source_error': float(np.linalg.norm(resampled - points, axis=1).max()),
                     'actual_control_pair_distance_error': float(np.abs(pair_a - pair_b).max()),
                     'actual_root_coordinate_error':root_error,
                     'independent_rms_at_recorded_t': rms,'reported_metric_error':metric_error,
                     'independent_closest_rms': float(np.sqrt(np.mean(np.asarray(nearest)**2))),
                     'source_span': span,
                     'parameters_monotone': bool(np.all(np.diff(tt) >= 0.) and tt[0] == 0. and tt[-1] == 1.),
                     'passed': endpoint_error < span*1e-5 and np.max(np.linalg.norm(resampled-points,axis=1)) < span*1e-5
                         and np.abs(pair_a-pair_b).max() < span*3e-5 and root_error<span*3e-5
                         and np.isfinite(residual).all() and metric_error<span*1e-7})
    return {'rows': rows, 'passed': all(row['passed'] and row['parameters_monotone'] for row in rows),
            'scope': 'Raw saved source arc samples, fixed endpoints, independently evaluated cubic and quintic closest distances; fit summary metrics are not treated as ground truth'}


def json_scalar(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate and --disable-autoexec background required')
    report = (ROOT / args.report).resolve()
    if report.exists() or not report.is_relative_to(BASE_DIR / 'reports/fit-random-v1'):
        raise ValueError('Fresh fit/random report required')
    candidate, candidate_sha = Path(bpy.data.filepath).resolve(), sha(bpy.data.filepath)
    protected = {SOURCE: SOURCE_SHA,
        BASE_DIR/'sources/session-copy.blend': '1c0d9d8b9766c1bcf8a11b4e2195589bf808455c610db50a8158b62a37122a70',
        ROOT/'Data/261018-PCG-Plants/candidates/prototype-random-v1/PCG-Trunk-Prototypes-v2.blend': '1c0d9d8b9766c1bcf8a11b4e2195589bf808455c610db50a8158b62a37122a70',
        Path('D:/Blender/程序化案例/PCGFlower.blend'): '533864e8a7ccfa5d11ffc10948b89aa41396a01d54983881632eb19d95cea8fb'}
    checks, probes = [], {}
    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
    for path, expected in protected.items():
        check('protected_before.'+path.name, path.is_file() and sha(path)==expected)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    prior_meta = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    smooth_name = prior_meta['smooth_normal_reference']['group']
    smooth_signature = tree_signature(bpy.data.node_groups[smooth_name])
    prior = {};retained_meshes={}
    for key, recipe in prior_meta['recipes'].items():
        bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
        obj = bpy.data.objects[recipe['live_object']]
        probe = ExperimentProbe(obj, recipe['modifier'])
        prior[key] = {'parameters': parameters(probe.modifier), 'geometry': probe.take('prior-saved','Geometry')}
    for obj in bpy.data.objects:
        if obj.type!='MESH':continue
        scene=next((s for s in bpy.data.scenes if obj.name in s.objects),None)
        if scene is not None:bpy.context.window.scene=scene
        mod=next((m for m in obj.modifiers if m.type=='NODES'),None)
        if mod:
            probe=ExperimentProbe(obj,mod.name)
            record=probe.take('accepted-original-object','Geometry')
            values={k:v for k,v in parameters(mod).items() if k!='Bark Material'}
        else:record=record_mesh(obj.data);values=None
        retained_meshes[obj.name]={'geometry_sha256':record['public']['geometry_sha256'],
            'matrix_world':[list(row) for row in obj.matrix_world],'parameters':values,
            'scene':scene.name if scene else None,'modifier':mod.name if mod else None}
    bpy.ops.wm.open_mainfile(filepath=str(candidate))
    meta = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    library = json.loads(bpy.data.texts['PCE_Fit_Library.json'].as_string())
    check('metadata_schema',meta['schema']=='pcg-plants.bezier-cone-experiment.v3')
    library_path=(ROOT/meta['fit_library']['path']).resolve()
    check('fit_library_identity',library_path.is_file() and sha(library_path)==meta['fit_library']['sha256'])
    data_fit=json.loads((BASE_DIR/'reports/fit-random-v1/data-fit.json').read_text(encoding='utf8'))
    check('embedded_fit_library_source_identity',library['library']==meta['fit_library'])
    check('embedded_fit_library_matches_fit_report',all(library[k]==data_fit[k] for k in library))
    original_library=json.loads((ROOT/library['library']['path']).read_text(encoding='utf8'))
    original_rows={r['id']:r for r in original_library['prototypes']}
    for entry in library['prototypes']:
        fit=entry['fit'];p=np.asarray(fit['fit_points'],dtype=float);tt=np.asarray(fit['fit_parameters_t'],dtype=float)
        residual=np.linalg.norm(cubic(fit['controls'],tt)-p,axis=1)
        source=original_rows[entry['id']]
        raw=source['quality'].get('raw_fitted_samples') or source['samples']
        raw_positions=np.asarray([r['position'] for r in raw],dtype=float)
        claimed=np.asarray(entry['fit_input']['positions'],dtype=float)
        error=max(abs(float(np.sqrt(np.mean(residual**2)))-fit['metrics']['rms']),abs(float(residual.max())-fit['metrics']['max']))
        check('library_independent_fit.'+entry['id'],np.array_equal(raw_positions,claimed) and error<1e-9,
              {'sample_count':len(raw_positions),'metric_error':error,'kind':entry['kind']})
    check('smooth_normal_preserved', tree_signature(bpy.data.node_groups[smooth_name])==smooth_signature)
    check('accepted_24_mesh_inventory',len(retained_meshes)==24,sorted(retained_meshes))
    for name,prior_object in retained_meshes.items():
        obj=bpy.data.objects.get(name)
        if obj is None:
            check('retained_manual_zero.'+name,False,'Missing accepted object');continue
        if prior_object['scene']:bpy.context.window.scene=bpy.data.scenes[prior_object['scene']]
        if prior_object['modifier']:
            probe=ExperimentProbe(obj,prior_object['modifier'])
            state=dict(prior_object['parameters'])
            for port in ('Control Variation','Surface Variation'):
                if port in interface_sockets(probe.original):state[port]=0.
            record=probe.take('retained-manual-zero','Geometry',state)
        else:record=record_mesh(obj.data)
        check('retained_manual_zero.'+name,record['public']['geometry_sha256']==prior_object['geometry_sha256']
            and [list(row) for row in obj.matrix_world]==prior_object['matrix_world'],
            {'accepted_geometry_sha256':prior_object['geometry_sha256'],'current_geometry_sha256':record['public']['geometry_sha256'],
             'scope':'Accepted original parameters restored only in a disposable reader group; new random strengths zero'})
    for key, recipe in meta['recipes'].items():
        try:
            bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
            obj = bpy.data.objects[recipe['live_object']]
            probe = ExperimentProbe(obj, recipe['modifier'])
            probes[key] = probe
            saved = parameters(probe.modifier)
            check(key+'.ports', set(BASE).issubset(interface_sockets(probe.original)))
            check(key+'.user_resolution_retained', all(saved[n]==prior[key]['parameters'][n]
                  for n in ('Longitudinal Samples','Radial Segments','Wood Subdivision')),
                  {n:saved[n] for n in ('Longitudinal Samples','Radial Segments','Wood Subdivision')})
            original = probe.take('manual-zero','Geometry',{'Curve Mode':'Bezier 4 Controls','Control Variation':0.,'Surface Variation':0.})
            check(key+'.manual_zero_restores_accepted',same_geometry(original,prior[key]['geometry']))
            base_curve=probe.take('asset-fit-zero','Skeleton Curves',BASE)
            base_controls=probe.take('asset-fit-zero','Control Points',BASE)
            base_mesh=probe.take('asset-fit-zero','Geometry',BASE)
            check(key+'.baseline_finite',all(finite(r) for r in (base_curve,base_controls,base_mesh)))
            base_ids=point_attrs(base_curve,'pgx_random_id')[0]
            base_axes=point_attrs(base_curve,'pgx_axis')[0]
            id_map={int(i):np.unique(base_ids[base_axes==i]).tolist() for i in np.unique(base_axes)}
            check(key+'.stable_per_axis_random_ids',all(len(v)==1 for v in id_map.values())
                  and len({v[0] for v in id_map.values()})==len(id_map),id_map)
            fit_rows={str(row['axis_id']):row for row in recipe['asset_fits']}
            fit=fit_evidence(recipe,base_controls,fit_rows)
            check(key+'.independent_source_fit',fit['passed'],fit)
            repeat=probe.take('asset-fit-repeat','Geometry',BASE)
            check(key+'.repeat_exact',same_geometry(base_mesh,repeat))
            seed_zero=probe.take('zero-ignores-seeds','Geometry',dict(BASE,**{'Control Seed':53,'Surface Seed':19}))
            check(key+'.zero_strength_ignores_seeds',same_geometry(base_mesh,seed_zero))
            labels=recipe['trunk_prototype_labels']
            expected_count=1 if key=='Ginkgo' else 4
            check(key+'.prototype_pool',labels[0]=='Asset Fit' and len(labels)==expected_count,
                  {'labels':labels,'scope':'Small measured sample library, not species population probabilities'})
            root_axis=next(row for row in recipe['axes'] if int(row['parent'])<0)
            root_id=int(root_axis['id'])
            base_root=axis_points(base_controls,controls=True)[root_id]['co']
            for prototype in recipe['trunk_prototypes']:
                state=dict(BASE,**{'Trunk Prototype':prototype['label']})
                control=probe.take('prototype-'+prototype['id'],'Control Points',state)
                curve=probe.take('prototype-'+prototype['id'],'Skeleton Curves',state)
                observed=axis_points(control,controls=True)[root_id]['co']
                target=np.asarray(prototype['retargeted_controls'],dtype=float)
                actual_local=observed-observed[0]
                target_local=target-target[0]
                raw=np.asarray(prototype['raw_controls'],dtype=float)
                expected_scale=np.linalg.norm(target[-1]-target[0])/np.linalg.norm(raw[-1]-raw[0])
                raw_dist=np.linalg.norm(raw[:,None]-raw[None,:],axis=2)*expected_scale
                obs_dist=np.linalg.norm(observed[:,None]-observed[None,:],axis=2)
                tolerance=max(1.,float(np.linalg.norm(target[-1]-target[0])))*3e-5
                check(key+'.prototype_geometry.'+prototype['id'],
                      np.linalg.norm(actual_local-target_local,axis=1).max()<tolerance
                      and np.abs(raw_dist-obs_dist).max()<tolerance
                      and np.linalg.norm(observed[[0,-1]]-base_root[[0,-1]],axis=1).max()<tolerance,
                      {'maximum_retarget_error':float(np.linalg.norm(actual_local-target_local,axis=1).max()),
                       'maximum_raw_scaled_pair_error':float(np.abs(raw_dist-obs_dist).max()),'scale_from_endpoints':float(expected_scale)})
                radius=strict_radii(curve,recipe);attach=attachment_evidence(curve,recipe['axes'])
                check(key+'.prototype_attachment_radius.'+prototype['id'],radius['passed'] and attach['passed'],radius)
                control_zero=probe.take('prototype-zero-'+prototype['id'],'Control Points',dict(state,**{'Trunk Fit Blend':0.}))
                check(key+'.prototype_zero_restores_asset.'+prototype['id'],same_geometry(control_zero,base_controls))
            for label,state in [('actual-saved',None),('asset-fit-zero',BASE)]:
                curve=probe.take(label+'-radius','Skeleton Curves',state)
                radius=strict_radii(curve,recipe);attach=attachment_evidence(curve,recipe['axes'])
                check(key+'.strict_radii.'+label,radius['passed'],radius)
                check(key+'.attachment.'+label,attach['passed'],attach)
                if label=='actual-saved':
                    mesh=probe.take('actual-saved-surface','Geometry')
                    ring=taper_evidence(mesh,curve,recipe['axes'],int(saved['Radial Segments']))
                    check(key+'.actual_saved_resolution_surface',finite(mesh) and ring['passed'],ring)
            for layer in ('control','surface','combined'):
                observed=[]
                for strength in (.5,1.):
                    for seed in SEEDS:
                        state=dict(BASE,**{'Control Variation':strength if layer!='surface' else 0.,
                            'Surface Variation':strength if layer!='control' else 0.,'Control Seed':seed,'Surface Seed':seed})
                        label=layer+'-'+str(strength)+'-'+str(seed)
                        curve=probe.take(label,'Skeleton Curves',state)
                        controls=probe.take(label,'Control Points',state)
                        mesh=probe.take(label,'Geometry',state)
                        radius=strict_radii(curve,recipe);attach=attachment_evidence(curve,recipe['axes'])
                        ring=taper_evidence(mesh,curve,recipe['axes'],32)
                        endpoints=roots_and_endpoints(base_controls,controls,recipe['axes'],state['Control Variation'])
                        surface_factor=point_attrs(curve,'pgx_surface_factor')[0]
                        check(key+'.axis_ids_stable.'+label,np.array_equal(point_attrs(curve,'pgx_random_id')[0],base_ids))
                        check(key+'.surface_radius_bound.'+label,bool(np.isfinite(surface_factor).all()
                              and surface_factor.min()>=.88-2e-5 and surface_factor.max()<=1.12+2e-5),
                              {'minimum':float(surface_factor.min()),'maximum':float(surface_factor.max())})
                        check(key+'.finite_geometry.'+label,finite(mesh) and finite(curve) and ring['passed'],ring)
                        check(key+'.strict_radii.'+label,radius['passed'],radius)
                        check(key+'.attached_bounded_endpoints.'+label,attach['passed'] and endpoints['passed'],
                              {'attachment':attach,'endpoints':endpoints})
                        if layer!='surface':
                            bounded=handle_bounds(controls,recipe['axes'])
                            check(key+'.control_handle_bounds.'+label,bounded['passed'],bounded)
                        if layer=='surface':
                            check(key+'.surface_keeps_centers.'+label,centers_equal(base_curve,curve))
                        if strength==.5:observed.append((curve,mesh))
                if layer=='surface':
                    changed=any(not same_geometry(observed[0][1],r[1]) for r in observed[1:])
                else:
                    changed=any(not centers_equal(observed[0][0],r[0]) for r in observed[1:])
                check(key+'.'+layer+'_seed_has_effect',changed)
                if layer=='combined':
                    repeated=probe.take('nonzero-repeat','Geometry',dict(BASE,**{'Control Variation':.5,'Surface Variation':.5,
                        'Control Seed':19,'Surface Seed':19}))
                    check(key+'.nonzero_repeat_exact',same_geometry(observed[1][1],repeated))
            state=dict(BASE,**{'Control Variation':.5,'Control Seed':19,'Surface Variation':.5,'Surface Seed':53})
            mixed=probe.take('mixed-seeds','Skeleton Curves',state)
            state['Surface Seed']=7
            alternate=probe.take('mixed-surface-seed','Skeleton Curves',state)
            check(key+'.surface_seed_isolation',centers_equal(mixed,alternate))
            disabled=probe.take('control-strengths-disabled','Geometry',dict(BASE,**{'Control Variation':1.,
                'Root Control Strength':0.,'Branch Control Strength':0.,'Control Seed':53}))
            check(key+'.control_strengths_zero_disable',same_geometry(base_mesh,disabled))
            for frequency in (.25,3.):
                state=dict(BASE,**{'Surface Variation':1.,'Surface Scale':frequency})
                curve=probe.take('surface-frequency-'+str(frequency),'Skeleton Curves',state)
                radius=strict_radii(curve,recipe)
                check(key+'.surface_frequency_safe.'+str(frequency),centers_equal(base_curve,curve) and radius['passed'],radius)
            for scale in (.5,1.4):
                state=dict(BASE,**{'Radius Scale':scale})
                mesh=probe.take('radius-scale-'+str(scale),'Geometry',state)
                once=ring_radius_scale_evidence(base_mesh,mesh,scale)
                check(key+'.global_scale_once.'+str(scale),once['passed'],once)
            combo=dict(BASE,**{'Control Variation':.5,'Surface Variation':.5,'Control Seed':19,'Surface Seed':19})
            combo_mesh=probe.take('scale-combined-reference','Geometry',combo)
            combo_scaled=probe.take('scale-combined','Geometry',dict(combo,**{'Radius Scale':1.4}))
            once=ring_radius_scale_evidence(combo_mesh,combo_scaled,1.4)
            check(key+'.global_scale_once_active_random',once['passed'],once)
            low=dict(BASE,**{'Control Variation':1.,'Surface Variation':1.,'Control Seed':53,'Surface Seed':53,
                'Longitudinal Samples':33,'Radial Segments':16})
            curve=probe.take('low-resolution-extreme','Skeleton Curves',low)
            mesh=probe.take('low-resolution-extreme','Geometry',low)
            ring=taper_evidence(mesh,curve,recipe['axes'],16);radius=strict_radii(curve,recipe)
            check(key+'.extreme_lower_resolution_safe',ring['passed'] and radius['passed'],{'ring':ring,'radius':radius})
            print('FIT_QA_COMPLETE '+key,flush=True)
        except Exception:
            check(key+'.completed',False,traceback.format_exc())
    for path,expected in protected.items():check('protected_after.'+path.name,sha(path)==expected)
    check('candidate_disk_unchanged',sha(candidate)==candidate_sha)
    result={'schema':'pcg-plants.fit-random-independent-validation.v1','candidate':str(candidate),
        'candidate_sha256':candidate_sha,'reader_sha256':sha(SCRIPT),'checks':checks,
        'passed':sum(r['passed'] for r in checks),'total':len(checks),'failed':[r for r in checks if not r['passed']],
        'probes':{key:probe.records for key,probe in probes.items()},
        'scope':'Finite fit residual, endpoint, deterministic layer separation and effective radius evidence; artistic acceptance is separate'}
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=json_scalar),encoding='utf8')
    print(json.dumps({'report':str(report),'passed':result['passed'],'total':result['total']}),flush=True)
    if result['failed']:raise RuntimeError('Independent fit/random checks failed')


if __name__=='__main__':main()
