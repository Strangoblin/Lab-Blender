"""Read-only probes of trunk form diversity in a saved growth candidate.

The reader imports no recipe builder or deformation evaluator. Finite shape
descriptors and best affine fits are behavioral evidence; the fixed-camera
preview remains necessary for judging useful visual diversity.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg_plants.validate_growth import (Probe, attr, position_map, point_set_distance,
    uv_corner_comparison, common_point_motion, ids)
from pcg_plants.validate_reverse import sha, same, affine_residual

BASELINE = 'Data/261018-PCG-Plants/candidates/growth-v1/PCG-Growth-v2.blend'
BASELINE_SHA = '07f9608d89028d927d0f43428ec1a693f814ed3ae26c2f10c9ad76ba58933791'
FORMS = ('Auto', 'Reference', 'Upright', 'Swept', 'S-Curve', 'Low Fork', 'High Fork')
SEEDS = (7, 19, 37, 53, 71, 101, 131, 173, 211, 257, 307, 353)
BASE = {'Growth': 1., 'Height Scale': 1., 'Width Scale': 1., 'Trunk Scale': 1.,
        'Trunk Seed': 7, 'Branch Seed': 7, 'Foliage Seed': 7,
        'Trunk Variation': 0., 'Branch Variation': 0., 'Foliage Variation': 0.,
        'Branch Density': 1., 'Foliage Density': 1., 'Foliage Scale': 1.,
        'Source Profile': 1., 'Source Shape': 1., 'Smooth Normal': False,
        'Show Trunk': True, 'Show Boughs': True, 'Show Twigs': True,
        'Show Foliage': True, 'Debug View': 'Shaded', 'Structure View': 'All'}


def saved_baselines(keys):
    path = ROOT / BASELINE
    if sha(path) != BASELINE_SHA:
        raise RuntimeError('Protected growth baseline identity changed')
    if Path(bpy.data.filepath).resolve() == path.resolve():
        scenes = [bpy.data.scenes['PG_' + key] for key in keys]
    else:
        with bpy.data.libraries.load(str(path), link=False) as (_, loaded):
            loaded.scenes = ['PG_' + key for key in keys]
        scenes = loaded.scenes
    result = {}
    for key, scene in zip(keys, scenes):
        bpy.context.window.scene = scene
        obj = next(o for o in scene.objects if o.modifiers.get('Growth Tree'))
        probe = Probe(obj)
        result[key] = {name: probe.take('growth-v2', name, BASE)
                       for name in ('Skeleton Curves', 'Trunk', 'Stems', 'Foliage')}
    return result


def axis_map(record):
    axis = attr(record, 'pg_axis', 'pcr_axis')
    node = attr(record, 'pcr_node')
    if axis is None or node is None:
        return {}
    result = {}
    for identity in sorted(set(map(int, axis))):
        indices = np.flatnonzero(axis == identity)
        indices = indices[np.argsort(node[indices])]
        result[identity] = record['co'][indices].astype(float)
    return result


def root_point(record, recipe):
    axes = axis_map(record)
    roots = [int(a['id']) for a in recipe['axes'] if int(a.get('parent', -1)) < 0]
    return axes[roots[0]][0] if roots and roots[0] in axes else None


def descriptors(skeleton, trunk, recipe):
    """Report measured centerline shape and actual loft cross-section shape."""
    axes = axis_map(skeleton)
    root = root_point(skeleton, recipe)
    if root is None:
        return {'available': False, 'reason': 'Persistent root identity unavailable'}
    axis_values, role_values = attr(skeleton, 'pg_axis', 'pcr_axis'), attr(skeleton, 'pg_role')
    roles = {int(a['id']): int(a.get('role', 2)) for a in recipe['axes']}
    if axis_values is not None and role_values is not None:
        roles.update({int(identity): int(role) for identity, role in zip(axis_values, role_values)})
    leaders = [i for i in axes if roles.get(i) == 0]
    if not leaders:
        return {'available': False, 'reason': 'Semantic trunk roles unavailable'}
    points = np.concatenate([axes[i] for i in leaders])
    height = max(float(np.ptp(skeleton['co'][:, 2])), 1e-9)
    offsets = points - root
    mean = offsets.mean(axis=0)
    centerline_turn, signed_turn_xy, continuity = [], [], {}
    tips = []
    for identity in leaders:
        segments = np.diff(axes[identity], axis=0)
        tips.append((axes[identity][-1] - root) / height)
        lengths = np.linalg.norm(segments, axis=1)
        local_turn = []
        if len(segments) > 1:
            unit = segments / np.maximum(np.linalg.norm(segments, axis=1)[:, None], 1e-12)
            local_turn = np.arccos(np.clip(np.einsum('ij,ij->i', unit[:-1], unit[1:]), -1., 1.)).tolist()
            centerline_turn.extend(local_turn)
            xy = segments[:, :2]
            xy_norm = np.linalg.norm(xy, axis=1)
            good = (xy_norm[:-1] > height * 1e-5) & (xy_norm[1:] > height * 1e-5)
            cross = xy[:-1, 0] * xy[1:, 1] - xy[:-1, 1] * xy[1:, 0]
            dot = np.einsum('ij,ij->i', xy[:-1], xy[1:])
            signed_turn_xy.extend(np.arctan2(cross[good], dot[good]).tolist())
        continuity[str(identity)] = {'sample_count': len(axes[identity]),
                                     'maximum_step_over_height': float(lengths.max() / height) if len(lengths) else 0.,
                                     'median_step_over_height': float(np.median(lengths) / height) if len(lengths) else 0.,
                                     'arc_length_over_height': float(lengths.sum() / height),
                                     'maximum_adjacent_direction_change_radians': max(local_turn, default=0.),
                                     'negative_vertical_steps': int(np.sum(segments[:, 2] < -height * 1e-6)),
                                     'total_vertical_backtracking_over_height': float(-np.minimum(segments[:, 2], 0.).sum() / height)}
    bough_roots = [axes[int(a['id'])][0] for a in recipe['axes']
                   if int(a['id']) in axes and roles.get(int(a['id'])) == 1
                   and roles.get(int(a.get('parent', -1))) == 0]
    ring_eccentricity, ring_radii = [], {}
    axis, node = attr(trunk, 'pg_axis', 'pcr_axis'), attr(trunk, 'pcr_node')
    if axis is not None and node is not None and len(axis) == len(trunk['co']):
        for identity in leaders:
            ring_radii[identity] = []
            for sample in np.unique(node[axis == identity]):
                ring = trunk['co'][(axis == identity) & (node == sample)].astype(float)
                if len(ring) < 4:
                    continue
                singular = np.linalg.svd(ring - ring.mean(axis=0), compute_uv=False)
                if len(singular) > 1 and singular[1] > height * 1e-5:
                    ring_eccentricity.append(float(singular[0] / singular[1]))
                    ring_radii[identity].append((int(sample), float(np.sqrt(np.mean(np.sum((ring - ring.mean(axis=0)) ** 2, axis=1))))))
    primary = next((int(a['id']) for a in recipe['axes'] if int(a.get('parent', -1)) < 0), leaders[0])
    thickness = None
    if len(ring_radii.get(primary, [])) >= 4:
        measured = np.asarray([radius for _, radius in sorted(ring_radii[primary])])
        base, middle, upper = float(measured[0]), float(measured[len(measured)//2]), float(measured[int((len(measured)-1)*.8)])
        thickness = {'root_radius': base, 'middle_radius': middle, 'upper_radius': upper,
                     'root_to_middle': base / max(middle, 1e-12), 'middle_to_upper': middle / max(upper, 1e-12)}
    forks = [(int(a['id']), axes[int(a['id'])][0]) for a in recipe['axes']
             if int(a['id']) in axes and int(a.get('parent', -1)) >= 0
             and roles.get(int(a.get('parent', -1))) == 0]
    native_diagnostics = {}
    for name in ('pg_trunk_form_family', 'pg_trunk_anchor_u', 'pg_trunk_macro_scale', 'pg_trunk_taper'):
        values = attr(skeleton, name)
        if values is not None and len(values):
            native_diagnostics[name] = {'minimum': float(np.min(values)), 'maximum': float(np.max(values)),
                                        'unique_values': np.unique(values).astype(float).tolist()[:32]}
    return {'available': True, 'root': root.tolist(), 'leader_axes': leaders,
            'height': height, 'trunk_height': float(np.ptp(points[:, 2])),
            'mean_lateral_offset_over_height': (mean[:2] / height).tolist(),
            'lateral_extent_over_height': (np.ptp(points[:, :2], axis=0) / height).tolist(),
            'total_centerline_turn_radians': float(sum(centerline_turn)),
            'signed_xy_turn_radians': signed_turn_xy,
            'signed_xy_turn_changes': sum(1 for a, b in zip(signed_turn_xy, signed_turn_xy[1:]) if a * b < 0.),
            'leader_tip_offset_over_height': [tip.tolist() for tip in tips],
            'leader_centerline_points': {str(identity): axes[identity].tolist() for identity in leaders},
            'leader_continuity_descriptors': continuity,
            'bare_trunk_height_over_height': min((float((p[2] - root[2]) / height) for _, p in forks), default=None),
            'fork_root_height_over_height': {str(i): float((p[2] - root[2]) / height) for i, p in forks},
            'thickness_ratios': thickness,
            'primary_bough_root_z_over_height': sorted(float((p[2] - root[2]) / height) for p in bough_roots),
            'mean_bough_root_z_over_height': float(np.mean([(p[2] - root[2]) / height for p in bough_roots])) if bough_roots else None,
            'mean_profile_major_minor_ratio': float(np.mean(ring_eccentricity)) if ring_eccentricity else None,
            'native_diagnostics': native_diagnostics,
            'scope': 'Finite semantic centerline and ring descriptors; not a botanical classification or collision proof'}


def descriptor_statistics(rows):
    selected = [row['descriptors'] for row in rows if row['form'] == 'Auto' and row['descriptors'].get('available')]
    values = {'height': [row['height'] for row in selected],
              'bare_trunk_height_over_height': [row['bare_trunk_height_over_height'] for row in selected],
              'mean_primary_bough_root_z_over_height': [row['mean_bough_root_z_over_height'] for row in selected],
              'total_centerline_turn_radians': [row['total_centerline_turn_radians'] for row in selected],
              'max_leader_tip_lateral_offset_over_height': [max(np.linalg.norm(tip[:2]) for tip in row['leader_tip_offset_over_height']) for row in selected],
              'root_to_middle_radius': [row['thickness_ratios']['root_to_middle'] if row['thickness_ratios'] else None for row in selected],
              'middle_to_upper_radius': [row['thickness_ratios']['middle_to_upper'] if row['thickness_ratios'] else None for row in selected]}
    result = {}
    for name, entries in values.items():
        array = np.asarray([value for value in entries if value is not None], dtype=float)
        if len(array):
            result[name] = {'count': len(array), 'minimum': float(array.min()), 'maximum': float(array.max()),
                            'range': float(np.ptp(array)), 'mean': float(array.mean()), 'standard_deviation': float(array.std())}
    return result


def trunk_random_link_contract(tree):
    """Unlinked Random Value ID uses implicit point IDs even at default zero."""
    rows, visited = [], set()
    def visit(group):
        if group.as_pointer() in visited:
            return
        visited.add(group.as_pointer())
        for node in group.nodes:
            if node.bl_idname == 'FunctionNodeRandomValue' and node.label.startswith('Semantic random 110'):
                rows.append({'group': group.name, 'node': node.name, 'label': node.label,
                             'id_explicitly_linked': node.inputs['ID'].is_linked,
                             'id_source': node.inputs['ID'].links[0].from_node.bl_idname if node.inputs['ID'].is_linked else None})
            if node.bl_idname == 'GeometryNodeGroup' and node.node_tree:
                visit(node.node_tree)
    visit(tree)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--asset', action='append')
    parser.add_argument('--seeds', default=','.join(map(str, SEEDS)))
    parser.add_argument('--legacy', action='store_true', help='Measure the previous candidate without the new form interface')
    parser.add_argument('--compare-report', help='Prior reader report; report descriptive before/after distributions without acceptance thresholds')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report = (ROOT / args.report).resolve()
    if not report.is_relative_to(ROOT / 'Data/261018-PCG-Plants/reports') or report.exists():
        raise ValueError('Use a fresh plant report path')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Open saved candidate in background with --disable-autoexec')
    candidate = Path(bpy.data.filepath)
    protected = {str(candidate): sha(candidate), BASELINE: BASELINE_SHA}
    registry = json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    recipes = registry['recipes']
    if isinstance(recipes, list):
        recipes = {r['key']: r for r in recipes}
    keys = [key for key in recipes if not args.asset or key in args.asset]
    if not keys:
        raise ValueError('No selected recipes')
    seeds = tuple(int(value) for value in args.seeds.split(','))
    if len(seeds) < 2 or len(seeds) != len(set(seeds)):
        raise ValueError('At least two unique integer seeds required')
    for path, expected in [(registry['source'], registry['source_sha256']),
                           (registry['personal_source']['path'], registry['personal_source']['sha256'])]:
        if sha(ROOT / path) != expected:
            raise RuntimeError('Protected source identity changed: ' + path)
        protected[path] = expected
    old = saved_baselines(keys)
    comparison = None
    if args.compare_report:
        previous_report = (ROOT / args.compare_report).resolve()
        comparison = json.loads(previous_report.read_text(encoding='utf-8'))
        protected[str(previous_report)] = sha(previous_report)
    checks, evidence, snapshots = [], {}, {}
    def check(name, passed, details=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': details})
    for key in keys:
        recipe = recipes[key]
        bpy.context.window.scene = bpy.data.scenes[recipe.get('scene', 'PG_' + key)]
        probe = Probe(bpy.data.objects[recipe.get('object', 'PG_' + key)])
        inputs = {s.name for s in probe.original.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}
        has_form = 'Trunk Form' in inputs
        check(key + '.trunk_form_input_present_or_explicit_legacy', has_form or args.legacy)
        if has_form:
            random_links = trunk_random_link_contract(probe.original)
            check(key + '.new_trunk_random_fields_have_explicit_identity', bool(random_links)
                  and all(row['id_explicitly_linked'] for row in random_links), random_links)
        baseline = dict(BASE, **({'Trunk Form': 'Auto'} if has_form else {}))
        base = {name: probe.take('baseline', name, baseline) for name in ('Skeleton Curves', 'Trunk', 'Stems', 'Foliage')}
        diagonal = max(float(np.linalg.norm(np.ptp(base['Stems']['co'], axis=0))), 1.)
        tolerance = diagonal * 3e-5
        for name in base:
            match = point_set_distance(base[name], old[key][name])
            check(key + '.zero_variation_matches_growth_v2_' + name,
                  match.get('comparable') and match['maximum'] <= tolerance
                  and match['count_a'] == match['count_b'] and match['triangles_a'] == match['triangles_b'], match)
        uv = uv_corner_comparison(base['Foliage'], old[key]['Foliage'])
        check(key + '.zero_variation_preserves_uv_position_association', uv.get('comparable')
              and uv.get('maximum_position_error', float('inf')) <= tolerance, uv)
        root = root_point(base['Skeleton Curves'], recipe)
        check(key + '.root_persistent_identity_available', root is not None)
        varied = dict(baseline, **{'Trunk Variation': .8})
        rows = []
        automatic = {}
        for seed in seeds:
            state = dict(varied, **{'Trunk Seed': seed})
            skel = probe.take('auto-' + str(seed), 'Skeleton Curves', state)
            trunk = probe.take('auto-' + str(seed), 'Trunk', state)
            automatic[seed] = {'skeleton': skel, 'trunk': trunk, 'state': state}
            descriptor = descriptors(skel, trunk, recipe)
            rows.append({'form': 'Auto', 'seed': seed, 'descriptors': descriptor})
            check(key + '.auto_' + str(seed) + '_finite', skel['public']['coordinates_finite'] and trunk['public']['coordinates_finite'])
            if has_form:
                families = attr(skel, 'pg_trunk_form_family')
                unique = np.unique(families).tolist() if families is not None else []
                check(key + '.auto_' + str(seed) + '_one_coherent_tree_form', len(unique) == 1, unique)
                if key == 'Fontaine_Pine':
                    check(key + '.auto_' + str(seed) + '_pine_legal_family', bool(unique) and set(unique) <= {2, 3, 4}, unique)
                frame_arrays = [attr(skel, name) for name in ('pg_frame_x', 'pg_frame_y', 'pg_frame_z')]
                if all(frame is not None for frame in frame_arrays):
                    frames = np.stack(frame_arrays, axis=-1).astype(float)
                    error = float(np.max(np.abs(np.einsum('nki,nkj->nij', frames, frames) - np.eye(3))))
                    determinant = np.linalg.det(frames)
                    frame_evidence = {'orthonormal_max_error': error, 'determinant_min': float(determinant.min()), 'determinant_max': float(determinant.max())}
                    frame_ok = error <= 2e-4 and float(determinant.min()) > .999
                else:
                    frame_evidence, frame_ok = {'reason': 'Native frame columns unavailable'}, False
                check(key + '.auto_' + str(seed) + '_proper_rotation_frames', frame_ok, frame_evidence)
            actual_root = root_point(skel, recipe)
            drift = float(np.linalg.norm(actual_root - root)) if actual_root is not None and root is not None else None
            check(key + '.auto_' + str(seed) + '_root_fixed', drift is not None and drift <= tolerance, drift)
            residual = affine_residual(base['Skeleton Curves'], skel)
            check(key + '.auto_' + str(seed) + '_more_than_affine', residual.get('comparable')
                  and residual.get('rms_over_reference_diagonal', 0.) > 1e-4, residual)
        check(key + '.auto_seeds_unique', len({r['skeleton']['public']['geometry_sha256'] for r in automatic.values()}) == len(seeds))
        reference_seed = 19 if 19 in seeds else seeds[0]
        reference = probe.take('auto-repeat', 'Skeleton Curves', automatic[reference_seed]['state'])
        check(key + '.auto_deterministic', same(reference, automatic[reference_seed]['skeleton']))
        descriptor_rows = [row['descriptors'] for row in rows]
        d_height = float(np.ptp([d['height'] for d in descriptor_rows])) / max(d['height'] for d in descriptor_rows)
        d_center = float(np.linalg.norm(np.ptp(np.asarray([d['mean_lateral_offset_over_height'] for d in descriptor_rows]), axis=0)))
        ecc = [d['mean_profile_major_minor_ratio'] for d in descriptor_rows if d['mean_profile_major_minor_ratio'] is not None]
        distributions = {'relative_height_range': d_height, 'normalized_lateral_center_range': d_center,
                         'profile_eccentricity_values': ecc,
                         'scope': 'Descriptive distributions without an art-acceptance threshold. Source profile eccentricity may remain fixed.'}
        form_records = {}
        for form in FORMS[1:] if has_form else ():
            state = dict(varied, **{'Trunk Form': form, 'Trunk Seed': reference_seed})
            skel = probe.take('form-' + form, 'Skeleton Curves', state)
            trunk = probe.take('form-' + form, 'Trunk', state)
            form_records[form] = skel
            rows.append({'form': form, 'seed': reference_seed, 'descriptors': descriptors(skel, trunk, recipe)})
            actual_root = root_point(skel, recipe)
            check(key + '.form_' + form + '_root_fixed', root is not None and actual_root is not None
                  and np.linalg.norm(actual_root - root) <= tolerance)
            check(key + '.form_' + form + '_finite', skel['public']['coordinates_finite'] and trunk['public']['coordinates_finite'])
            if form == 'Reference':
                match = point_set_distance(trunk, base['Trunk'])
                check(key + '.reference_disables_trunk_profile_variation', match.get('comparable') and match['maximum'] <= tolerance, match)
        # Pine has a dominant leader and must not gain a broadleaf double stem.
        if key == 'Fontaine_Pine':
            for row in rows:
                check(key + '.dominant_leader_' + row['form'] + '_' + str(row['seed']),
                      len(row['descriptors'].get('leader_axes', [])) == 1, row['descriptors'].get('leader_axes'))
        elif has_form:
            check(key + '.low_and_high_fork_are_distinct', not same(form_records['Low Fork'], form_records['High Fork']))
            fork_descriptors = {r['form']: r['descriptors'] for r in rows if r['seed'] == reference_seed}
            lo = fork_descriptors['Low Fork']['mean_bough_root_z_over_height']
            hi = fork_descriptors['High Fork']['mean_bough_root_z_over_height']
            check(key + '.fork_family_changes_primary_attachment_height', lo is not None and hi is not None and abs(hi - lo) > .01,
                  {'low': lo, 'high': hi})
        if has_form:
            check(key + '.swept_and_s_curve_are_distinct', not same(form_records['Swept'], form_records['S-Curve']))
            match = point_set_distance(form_records['Reference'], base['Skeleton Curves'])
            check(key + '.reference_disables_all_trunk_variation', match.get('comparable') and match['maximum'] <= tolerance, match)
        selected = automatic[reference_seed]['state']
        changed_branch = dict(selected, **{'Branch Seed': 43, 'Branch Variation': .6})
        untouched = probe.take('branch-seed-preserves-trunk', 'Trunk', changed_branch)
        check(key + '.branch_seed_preserves_trunk_form', same(untouched, automatic[reference_seed]['trunk']))
        selected_wood = probe.take('selected-wood', 'Stems', selected)
        leaf_state = dict(selected, **{'Foliage Seed': 47, 'Foliage Variation': .7})
        untouched = probe.take('leaf-seed-preserves-wood', 'Stems', leaf_state)
        check(key + '.foliage_seed_preserves_wood', same(selected_wood, untouched))
        leaf = probe.take('selected-foliage', 'Foliage', selected)
        check(key + '.trunk_variation_moves_foliage', not same(leaf, base['Foliage']))
        check(key + '.trunk_variation_preserves_foliage_choices', ids(leaf, 'pcr_component') == ids(base['Foliage'], 'pcr_component'))
        seed_zero = dict(baseline, **{'Trunk Seed': 53}, **({'Trunk Form': 'S-Curve'} if has_form else {}))
        check(key + '.zero_variation_disables_form_and_seed', same(base['Skeleton Curves'], probe.take('zero-disabled-form', 'Skeleton Curves', seed_zero)))
        evidence[key] = {'states': rows, 'distributions': distributions, 'has_trunk_form_interface': has_form}
        evidence[key]['protected_growth_v2_descriptors'] = descriptors(old[key]['Skeleton Curves'], old[key]['Trunk'], recipe)
        evidence[key]['distribution_statistics'] = descriptor_statistics(rows)
        if comparison:
            previous_rows = comparison['shape_descriptors'][key]['states']
            evidence[key]['before_after'] = {'previous_candidate_sha256': comparison['candidate_sha256'],
                                             'previous_statistics': descriptor_statistics(previous_rows),
                                             'current_statistics': descriptor_statistics(rows),
                                             'scope': 'Same specified seed set should be used for before/after. Wider numeric variation alone does not establish useful form diversity.'}
        snapshots[key] = probe.records
        print('__PGT_VALIDATED__ ' + key, flush=True)
    for path, expected in protected.items():
        check('protected_unchanged.' + path, sha(ROOT / path) == expected)
    result = {'schema': 'pcg-plants.trunk-forms-validation.v1', 'candidate': str(candidate),
              'candidate_sha256': protected[str(candidate)], 'reader_sha256': sha(SCRIPT),
              'saved_blend': False, 'passed': all(c['passed'] for c in checks),
              'checks': checks, 'shape_descriptors': evidence, 'snapshots': snapshots,
              'scope': 'Saved native GN finite shape and channel-isolation probes; visual diversity requires fixed-camera observation.'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print('__PGT_QA__ %d/%d' % (sum(c['passed'] for c in checks), len(checks)), flush=True)
    if not result['passed']:
        raise RuntimeError('Trunk form validation failed; inspect ' + str(report))


if __name__ == '__main__':
    main()
