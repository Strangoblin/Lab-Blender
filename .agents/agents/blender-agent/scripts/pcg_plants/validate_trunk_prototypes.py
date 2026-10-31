"""Independent read-only probes of saved native trunk-prototype geometry.

No prototype evaluator, fitting tool or builder is imported. Previous saved
modules supply the exact zero-strength/reference/legacy geometry baseline.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import interface_sockets
from pcg_plants.validate_growth import Probe, attr, ids, topology_parent_evidence
from pcg_plants.validate_reverse import sha, same, seam_pairs, seam_error
from pcg_plants.validate_trunk_forms import BASE, root_point, descriptors
from pcg_plants.verify_camera_revision import tree_signature

KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')
PREVIOUS = 'Data/261018-PCG-Plants/candidates/module-refactor-v1/PCG-Plants-Modules-v1.blend'
PREVIOUS_SHA = 'ce65ec112a369f2d499a1424f4df0a65623834f47dd0cbb5b236ac187244fdce'
SEEDS = (7, 19, 37, 53, 71, 101)
LEGACY = ('Upright', 'Swept', 'S-Curve', 'Low Fork', 'High Fork')


def frames(record):
    columns = [attr(record, 'pg_frame_' + axis) for axis in ('x', 'y', 'z')]
    if any(c is None for c in columns):
        return {'available': False}
    matrix = np.stack(columns, axis=2).astype(float)
    if not len(matrix):
        return {'available': False}
    orthogonal = np.einsum('nki,nkj->nij', matrix, matrix)
    return {'available': True, 'maximum_orthogonality_error': float(np.max(np.abs(orthogonal - np.eye(3)))),
            'minimum_determinant': float(np.linalg.det(matrix).min())}


def uniform(record, name):
    values = attr(record, name)
    return None if values is None or not len(values) else np.unique(values).tolist()


def primary_anchors(record, recipe):
    """Read captured native path fields; do not reproduce the anchor mapping."""
    own = attr(record, 'pg_axis', 'pcr_axis', 'pgr_axis')
    axes = {int(a['id']): a for a in recipe['axes']}
    rows, unavailable, ahead = [], [], []
    for identity, axis in axes.items():
        parent = int(axis['parent'])
        if parent < 0 or axes[parent]['growth']['role'] != 0:
            continue
        if own is None or not np.any(own == identity):
            continue
        mask = own == identity
        found = False
        for level in range(int(recipe['max_depth'])):
            path_id = attr(record, 'pg_axis' + str(level))
            if path_id is None or not np.all(path_id[mask] == parent):
                continue
            mapped = attr(record, 'pg_path_anchor_u' + str(level))
            fronts = attr(record, 'pg_path_front' + str(level))
            if mapped is None or fronts is None:
                break
            values = mapped[mask].astype(float)
            current_front = fronts[mask].astype(float)
            if np.max(values - current_front) > 2e-5:
                ahead.append(identity)
            rows.append({'axis': identity, 'parent': parent, 'role': axis['growth']['role'], 'source_u': float(axis['parent_u']),
                         'mapped_u': float(np.median(values)), 'spread': float(np.ptp(values))})
            found = True
            break
        if not found:
            unavailable.append(identity)
    merged, separated, moved_fixed = [], [], []
    for parent in sorted({row['parent'] for row in rows}):
        siblings = sorted((r for r in rows if r['parent'] == parent and r['role'] == 1), key=lambda r: r['source_u'])
        for a, b in zip(siblings, siblings[1:]):
            if b['source_u'] - a['source_u'] > 2e-5 and b['mapped_u'] - a['mapped_u'] <= 2e-6:
                merged.append([a['axis'], b['axis']])
            if abs(b['source_u'] - a['source_u']) < 1e-7 and abs(b['mapped_u'] - a['mapped_u']) > 2e-5:
                separated.append([a['axis'], b['axis']])
    for row in rows:
        cut = float(axes[row['parent']]['growth'].get('leader_until_u', 1.))
        if row['role'] == 0 or row['source_u'] >= cut - 1e-7:
            if abs(row['mapped_u'] - row['source_u']) > 2e-5:
                moved_fixed.append(row['axis'])
    expected = sorted(int(a['id']) for a in axes.values() if int(a['parent']) >= 0
                      and axes[int(a['parent'])]['growth']['role'] == 0)
    return {'available': own is not None and not unavailable, 'missing_diagnostics': unavailable,
            'expected_mature_children': expected, 'captured_children': sorted(r['axis'] for r in rows),
            'rows': rows, 'newly_merged_or_reversed_pairs': merged,
            'source_coincident_anchors_separated': separated,
            'tail_endpoint_or_continuation_moved': moved_fixed,
            'ahead_of_parent_front': ahead,
            'constant_on_child': all(r['spread'] < 2e-5 for r in rows)}


def valid_anchors(evidence):
    return evidence['available'] and evidence['constant_on_child'] \
        and evidence['captured_children'] == evidence['expected_mature_children'] and not any(evidence[name] for name in
        ('newly_merged_or_reversed_pairs', 'source_coincident_anchors_separated',
         'tail_endpoint_or_continuation_moved', 'ahead_of_parent_front'))


def trees(tree):
    pending, result, seen = [tree], [], set()
    while pending:
        current = pending.pop()
        if current.as_pointer() in seen:
            continue
        seen.add(current.as_pointer())
        result.append(current)
        pending.extend(n.node_tree for n in current.nodes if n.type == 'GROUP' and n.node_tree)
    return result


def object_drivers():
    return {obj.name: [{'path':curve.data_path, 'index':curve.array_index,
                       'type':curve.driver.type, 'expression':curve.driver.expression,
                       'variables':[{'name':var.name,'type':var.type,
                           'targets':[{'id':target.id.name_full if target.id else None,
                                       'path':target.data_path,'bone':target.bone_target,
                                       'transform':target.transform_type,'space':target.transform_space}
                                      for target in var.targets]} for var in curve.driver.variables]}
                      for curve in obj.animation_data.drivers]
            for obj in bpy.data.objects if obj.animation_data and obj.animation_data.drivers}


def baselines():
    path = ROOT / PREVIOUS
    if sha(path) != PREVIOUS_SHA:
        raise RuntimeError('Accepted module baseline changed')
    bpy.ops.wm.open_mainfile(filepath=str(path))
    registry = json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    result = {}
    for key in KEYS:
        recipe = registry['recipes'][key]
        bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
        probe = Probe(bpy.data.objects[recipe['object']])
        state = dict(BASE, **{'Trunk Form': 'Auto'})
        result[key] = {'parameters': probe.defaults, 'base': {out: probe.take('reference-baseline', out, state)
                              for out in ('Skeleton Curves', 'Stems', 'Foliage', 'Trunk')},
                       'legacy': {form: probe.take('legacy-' + form, 'Stems',
                            dict(state, **{'Trunk Form': form, 'Trunk Variation': .6, 'Trunk Seed': 53}))
                                  for form in LEGACY}}
    return registry, result, tree_signature(bpy.data.node_groups[registry['smooth_group']]), object_drivers()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate in background with --disable-autoexec required')
    report = (ROOT / args.report).resolve()
    if report.exists() or not report.is_relative_to(ROOT / 'Data/261018-PCG-Plants/reports'):
        raise ValueError('Fresh plant report required')
    candidate, initial_sha = Path(bpy.data.filepath).resolve(), sha(bpy.data.filepath)
    old_registry, old, old_smooth, old_drivers = baselines()
    bpy.ops.wm.open_mainfile(filepath=str(candidate))
    registry = json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    prototypes = json.loads(bpy.data.texts['PGP_Prototypes.json'].as_string())
    checks, evidence, snapshots = [], {}, {}
    def check(name, value, details=None):
        checks.append({'name': name, 'passed': bool(value), 'evidence': details})
    check('old_registry_preserved', registry == old_registry)
    check('personal_smooth_preserved', tree_signature(bpy.data.node_groups[registry['smooth_group']]) == old_smooth)
    library = (ROOT / prototypes['library']['path']).resolve()
    check('library_bound_to_saved_candidate', sha(library) == prototypes['library']['sha256'])
    roots={recipe['group'] for recipe in registry['recipes'].values()}
    generated=[obj for obj in bpy.data.objects if any(mod.type=='NODES' and mod.node_group
                and mod.node_group.name in roots for mod in obj.modifiers)]
    check('generator_objects_have_no_drivers', not any(obj.animation_data and obj.animation_data.drivers for obj in generated))
    check('preexisting_object_drivers_preserved', object_drivers() == old_drivers, object_drivers())
    for key in KEYS:
        config=prototypes['inspection_labs'][key]['fixed_prototype_lab']
        scene=bpy.data.scenes.get(config['scene'])
        check(key + '.saved_prototype_lab_exists', scene is not None)
        if scene is not None:
            expected={row['object'] for row in config['specimens']}
            actual={obj.name for obj in scene.objects if obj.type == 'MESH' and obj.modifiers.get('Growth Tree')}
            check(key + '.saved_prototype_lab_complete', expected == actual and scene.camera is not None)
            check(key + '.saved_prototype_lab_retained', scene.use_fake_user
                  and all(name + '_Label' in scene.objects for name in expected)
                  and scene.camera is not None and scene.camera.name in scene.objects)
    measurements = {}
    for path in registry.get('measurements', {}):
        data = json.loads((ROOT / path).read_text(encoding='utf-8'))
        for asset in data.get('assets', []):
            if 'families' in asset and 'family_instances' in asset:
                measurements[asset['key']] = asset
    for key in KEYS:
        recipe, config = registry['recipes'][key], prototypes['recipes'][key]
        labels, identities = config['menu_labels'], config['prototype_ids']
        check(key + '.menu_pool_consistent', labels[0] == 'Auto' and len(labels) == len(identities) + 1 and len(set(identities)) == len(identities))
        bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
        obj = bpy.data.objects[recipe['object']]
        probe = Probe(obj)
        preserved = {name: value for name, value in probe.defaults.items() if name != 'Trunk Prototype'}
        check(key + '.saved_main_parameters_preserved', preserved == old[key]['parameters'])
        saved_state = probe.take('saved-user-state', 'Geometry')
        check(key + '.saved_user_state_finite', saved_state['public']['vertices'] > 0
              and saved_state['public']['coordinates_finite']
              and all(a['finite'] for a in saved_state['public']['attributes'].values()))
        check(key + '.prototype_control_exists', 'Trunk Prototype' in interface_sockets(probe.original))
        check(key + '.managed_root', len(probe.original.nodes) <= 15)
        groups = trees(probe.original)
        stages = [g for g in groups if g.get('pg_module_stage') == 'Deform']
        check(key + '.one_shared_deformer', len(stages) == 1 and sum(n.type == 'GROUP' and n.node_tree == stages[0] for g in groups for n in g.nodes) >= 2)
        random_nodes = [n for g in groups for n in g.nodes if n.bl_idname == 'FunctionNodeRandomValue']
        check(key + '.random_ids_are_explicit', all(n.inputs['ID'].is_linked for n in random_nodes), [n.label for n in random_nodes if not n.inputs['ID'].is_linked])
        base = dict(BASE, **{'Trunk Form': 'Auto', 'Trunk Prototype': 'Auto'})
        baseline = {out: probe.take('zero-strength', out, base) for out in old[key]['base']}
        for out in baseline:
            check(key + '.zero_strength_preserves_' + out, same(baseline[out], old[key]['base'][out]))
            ref = probe.take('Reference', out, dict(base, **{'Trunk Form': 'Reference', 'Trunk Variation': 1.}))
            check(key + '.reference_preserves_' + out, same(ref, old[key]['base'][out]))
        for form in LEGACY:
            state = dict(base, **{'Trunk Form': form, 'Trunk Variation': .6, 'Trunk Seed': 53})
            result = probe.take('legacy-' + form, 'Stems', state)
            check(key + '.legacy_preserved_' + form, same(result, old[key]['legacy'][form]))
            check(key + '.legacy_ignores_prototype_' + form, same(result, probe.take('legacy-pinned-' + form, 'Stems', dict(state, **{'Trunk Prototype': labels[-1]}))))
        root = root_point(baseline['Skeleton Curves'], recipe)
        tolerance = max(float(np.linalg.norm(np.ptp(baseline['Stems']['co'], axis=0))), 1.) * 2e-5
        pairs = seam_pairs(measurements[key]) if key in measurements else None
        auto, auto_choices, description_rows = {}, [], []
        for seed in SEEDS:
            state = dict(base, **{'Trunk Seed': seed, 'Trunk Variation': .8})
            record = {out: probe.take('auto-' + str(seed), out, state)
                      for out in ('Skeleton Curves', 'Stems', 'Trunk', 'Foliage')}
            skel = record['Skeleton Curves']
            chosen = uniform(skel, 'pg_trunk_prototype')
            check(key + '.auto_one_legal_id_' + str(seed), chosen is not None and len(chosen) == 1 and 1 <= chosen[0] <= len(identities), chosen)
            auto_choices.extend(chosen or [])
            for name in ('pg_trunk_prototype_mix', 'pg_trunk_vigor', 'pg_trunk_balance', 'pg_trunk_lean'):
                values = uniform(skel, name)
                check(key + '.constant_' + name + '_' + str(seed), values is not None and len(values) == 1, values)
            check(key + '.auto_changed_' + str(seed), not same(skel, baseline['Skeleton Curves']))
            actual_root = root_point(skel, recipe)
            check(key + '.root_fixed_' + str(seed), actual_root is not None and root is not None and np.linalg.norm(actual_root-root) <= tolerance)
            f = frames(skel)
            check(key + '.proper_frame_' + str(seed), f.get('available') and f['maximum_orthogonality_error'] < 2e-4 and f['minimum_determinant'] > .999, f)
            check(key + '.finite_' + str(seed), all(row['public']['coordinates_finite'] and all(a['finite'] for a in row['public']['attributes'].values()) for row in record.values()))
            parent = topology_parent_evidence(skel, recipe)
            check(key + '.parents_visible_' + str(seed), parent['comparable'] and not parent['missing_parents'])
            anchors = primary_anchors(skel, recipe)
            check(key + '.primary_anchors_' + str(seed), valid_anchors(anchors), anchors)
            check(key + '.foliage_choices_preserved_' + str(seed), ids(record['Foliage'], 'pcr_component') == ids(baseline['Foliage'], 'pcr_component'))
            if pairs is not None:
                seam = seam_error(record['Foliage'], pairs)
                check(key + '.foliage_seams_' + str(seed), seam['comparable'] and not seam['partially_deleted_pairs'] and seam['maximum_gap'] <= tolerance, seam)
            description = descriptors(skel, record['Trunk'], recipe)
            description_rows.append({'seed': seed, 'prototype': chosen, 'shape': description})
            auto[seed] = {'state': state, 'records': record}
        if len(identities) > 1:
            check(key + '.auto_uses_multiple_prototypes', len(set(auto_choices)) > 1, auto_choices)
        selected = auto[SEEDS[0]]
        check(key + '.seed_deterministic', same(selected['records']['Stems'], probe.take('repeat-auto', 'Stems', selected['state'])))
        for index, label in enumerate(labels[1:], 1):
            signatures = set()
            for seed in (7, 19, 53):
                state = dict(base, **{'Trunk Prototype': label, 'Trunk Seed': seed, 'Trunk Variation': 1.})
                skel = probe.take('fixed-' + str(index) + '-' + str(seed), 'Skeleton Curves', state)
                check(key + '.pinned_id_' + str(index) + '_' + str(seed), uniform(skel, 'pg_trunk_prototype') == [index])
                anchors = primary_anchors(skel, recipe)
                check(key + '.pinned_anchors_' + str(index) + '_' + str(seed), valid_anchors(anchors), anchors)
                signatures.add(skel['public']['geometry_sha256'])
                high = probe.take('zero-fixed-' + str(index) + '-' + str(seed), 'Skeleton Curves', dict(state, **{'Trunk Variation': 0.}))
                check(key + '.zero_pinned_preserves_reference_' + str(index) + '_' + str(seed), same(high, baseline['Skeleton Curves']))
            check(key + '.pinned_has_within_prototype_variation_' + str(index), len(signatures) > 1)
        branch = probe.take('branch-channel', 'Trunk', dict(selected['state'], **{'Branch Seed': 43, 'Branch Variation': .6}))
        check(key + '.branch_channel_preserves_trunk', same(branch, selected['records']['Trunk']))
        foliage = probe.take('foliage-channel', 'Stems', dict(selected['state'], **{'Foliage Seed': 47, 'Foliage Variation': .7}))
        check(key + '.foliage_channel_preserves_wood', same(foliage, selected['records']['Stems']))
        for age in (.2, .45, .7, 1.):
            state = dict(selected['state'], **{'Growth': age})
            skel = probe.take('age-' + str(age), 'Skeleton Curves', state)
            check(key + '.age_preserves_prototype_' + str(age), uniform(skel, 'pg_trunk_prototype') == uniform(selected['records']['Skeleton Curves'], 'pg_trunk_prototype'))
            parent = topology_parent_evidence(skel, recipe)
            check(key + '.age_parent_fronts_' + str(age), parent['comparable'] and not parent['missing_parents'] and not parent['samples_ahead_of_growth_front'], parent)
            anchors = primary_anchors(skel, recipe)
            check(key + '.age_actual_anchor_fronts_' + str(age), anchors['available']
                  and anchors['constant_on_child'] and not anchors['ahead_of_parent_front'], anchors)
            leaf = probe.take('age-leaf-' + str(age), 'Foliage', state)
            if pairs is not None:
                seam = seam_error(leaf, pairs)
                check(key + '.age_leaf_seams_' + str(age), seam['comparable'] and not seam['partially_deleted_pairs'] and seam['maximum_gap'] <= tolerance, seam)
        empty = probe.take('growth-zero', 'Geometry', dict(selected['state'], **{'Growth': 0.}))
        check(key + '.growth_zero_empty', empty['public']['vertices'] == 0)
        evidence[key] = {'pool_ids': identities, 'menu_labels': labels, 'auto_descriptors': description_rows}
        snapshots[key] = probe.records
        print('__PROTOTYPE_QA_TREE__ ' + key, flush=True)
    check('accepted_modules_unchanged', sha(ROOT / PREVIOUS) == PREVIOUS_SHA)
    check('candidate_unchanged_on_disk', sha(candidate) == initial_sha)
    passed = all(row['passed'] for row in checks)
    result = {'schema': 'pcg-plants.trunk-prototype-validation.v1', 'candidate': str(candidate),
              'candidate_sha256': initial_sha, 'previous_sha256': PREVIOUS_SHA,
              'reader_sha256': sha(SCRIPT), 'saved_blend': False, 'passed': passed,
              'checks': checks, 'prototype_registry': prototypes, 'evidence': evidence, 'snapshots': snapshots,
              'scope': 'Finite native geometry, identity, frame, source preservation, growth/attachment and UV probes. Appearance is assessed separately from fixed-camera actual images.'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print('__PROTOTYPE_QA__ %d/%d' % (sum(row['passed'] for row in checks), len(checks)), flush=True)
    if not passed:
        raise RuntimeError('Trunk prototype checks failed: ' + str(report))


if __name__ == '__main__':
    main()
