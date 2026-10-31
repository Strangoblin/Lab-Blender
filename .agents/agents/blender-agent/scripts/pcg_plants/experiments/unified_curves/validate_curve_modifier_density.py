"""Independent, bounded QA of native modifier curve density and plain Apply.

The original 65-point reference is inspected directly. Expectations never
import the sampler/engine. The delivered Apply script executes as a file with
repository runtime imports blocked. No blend or GUI state is saved.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
PORT = 'Curve Segments per Unit'
REFERENCE = 'Reference Curves'
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[3]))
from qa_helpers import (Probe, arc, attr, axes, maximum_delta, parameters, pose,
                        raw_curve, set_parameters, sha, sockets, transform, update)
from validate_curve_density import expected_density
from validate_density_freeze import after_modifier
from validate_direct_scripts import (activate, clone_pair, curve_port, disposable_objects,
                                     execute_script, object_state, pcg_registration, scene_state)
from pcg.core.signatures import tree_signature

LEADERS = {'Mondstadt': {0, 3}, 'Fontaine_Pine': {0}, 'Ginkgo': {0, 3}, 'Chenyu_B': {0, 21}}
ZERO = {'Trunk Seed': 7, 'Trunk Strength': 0., 'Branch Seed': 7, 'Branch Strength': 0.}


def curve_rows(record):
    identity, order, multiplier = (attr(record, name) for name in ('qa_spline', 'qa_u', 'qa_native_radius'))
    rows = {}
    for value in sorted(set(map(int, identity))):
        index = np.flatnonzero(identity == value)
        index = index[np.argsort(order[index], kind='stable')]
        points = record['co'][index]
        distance, length = arc(points)
        rows[value] = {'co': points, 'distance': distance, 'length': length,
                       'multiplier': multiplier[index], 'index': index}
    return rows


def sampled_evidence(record, expected):
    observed, rows = curve_rows(record), []
    for identity, reference in expected.items():
        actual = observed.get(identity)
        if actual is None or len(actual['co']) != len(reference['co']):
            rows.append({'axis': identity, 'expected_points': len(reference['co']),
                         'actual_points': len(actual['co']) if actual else 0, 'passed': False})
            continue
        distance, length = arc(actual['co'])
        decoded = .025 * length * (.08 + .92 * (1. - distance / length)) * actual['multiplier']
        radius_error = np.abs(decoded - reference['radius'])
        allowance = np.maximum(1e-6, reference['radius'] * .001)
        coordinate_error = float(np.linalg.norm(actual['co'] - reference['co'], axis=1).max())
        rows.append({'axis': identity, 'expected_points': len(reference['co']), 'actual_points': len(actual['co']),
                     'maximum_world_position_error': coordinate_error,
                     'maximum_physical_radius_error': float(radius_error.max()),
                     'maximum_radius_error_over_allowance': float((radius_error / allowance).max()),
                     'old_world_length': reference['source_length'], 'new_world_chord_length': length,
                     'passed': coordinate_error <= 1e-5 * max(reference['source_length'], 1.)
                               and bool(np.all(radius_error <= allowance))})
    return {'passed': set(observed) == set(expected) and all(row['passed'] for row in rows),
            'expected_points': sum(len(row['co']) for row in expected.values()),
            'actual_points': sum(len(row['co']) for row in observed.values()),
            'maximum_world_position_error': max((r.get('maximum_world_position_error', float('inf')) for r in rows), default=0.),
            'maximum_physical_radius_error': max((r.get('maximum_physical_radius_error', float('inf')) for r in rows), default=0.),
            'failed_rows': [row for row in rows if not row['passed']]}


def reference_stable(before, after):
    names = ('co', 'qa_native_radius', 'pgx_base_radius')
    return maximum_delta(before, after, names)


def selected_axis_error(before, after, selected):
    aa, bb = axes(before), axes(after)
    errors = []
    for identity in selected:
        ai, bi = aa[identity]['index'], bb[identity]['index']
        errors.append(float(np.linalg.norm(before['co'][ai] - after['co'][bi], axis=1).max()))
        errors.append(float(np.abs(attr(before, 'qa_native_radius')[ai] - attr(after, 'qa_native_radius')[bi]).max()))
    return max(errors, default=0.)


def modifier_checks(key, row, check, probes):
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    source, host = bpy.data.objects[row['curve_object']], bpy.data.objects[row['surface_object']]
    probe = Probe(source, row['curve_modifier'])
    probes.append(probe)
    ports = sockets(probe.original)
    expected_ports = {'Trunk Seed', 'Trunk Strength', 'Branch Seed', 'Branch Strength', PORT}
    check(key + '.five_curve_modifier_inputs', set(ports) == expected_ports, sorted(ports))
    check(key + '.curve_density_native_float_default4', ports[PORT].socket_type == 'NodeSocketFloat'
          and ports[PORT].default_value == 4. and ports[PORT].min_value == 0.)
    base = probe.take(key + '.internal-reference', REFERENCE, dict(ZERO, **{PORT: 4.}))
    check(key + '.internal_reference_fixed65_per_axis', all(len(row['co']) == 65 for row in curve_rows(base).values())
          and len(curve_rows(base)) == len(row['axes']))
    original_group = bpy.data.node_groups[row['reference_engine_group']]
    current_values = parameters(probe.modifier)
    try:
        probe.modifier.node_group = original_group
        set_parameters(probe.modifier, {name: current_values[name] for name in ZERO})
        original_probe = Probe(source, row['curve_modifier'])
        probes.append(original_probe)
        original_reference = original_probe.take(key + '.accepted-original-reference', 'Curves', ZERO)
    finally:
        probe.modifier.node_group = probe.original
        set_parameters(probe.modifier, current_values)
    original_error = reference_stable(base, original_reference)
    check(key + '.internal_reference_matches_original_accepted_engine', original_error <= 2e-6,
          {'maximum_world_position_or_radius_error': original_error, 'reference_engine_group': original_group.name})
    reference = curve_rows(base)
    for density in (0., .5, 4., 8.):
        changes = dict(ZERO, **{PORT: density})
        internal = probe.take(key + '.reference-density-' + str(density), REFERENCE, changes)
        error = reference_stable(base, internal)
        check(key + '.density%s.reference_unchanged' % density, error <= 2e-6, {'maximum_error': error})
        output = probe.take(key + '.output-density-' + str(density), 'Curves', changes)
        expected = expected_density(reference, density)
        detail = sampled_evidence(output, expected)
        check(key + '.density%s.output_count_and_physical_radius' % density, detail['passed'], detail)
    surface_modifier = host.modifiers[row['surface_modifier']]
    original_surface = parameters(surface_modifier)
    try:
        set_parameters(surface_modifier, {'Quality': 1.})
        one = probe.take(key + '.surfaceQ1', 'Curves', dict(ZERO, **{PORT: 4.}))
        set_parameters(surface_modifier, {'Quality': 8.})
        eight = probe.take(key + '.surfaceQ8', 'Curves', dict(ZERO, **{PORT: 4.}))
        error = maximum_delta(one, eight, ('co', 'qa_native_radius'))
        check(key + '.surface_quality_does_not_control_native_curve_density', error == 0., {'maximum_error': error})
    finally:
        set_parameters(surface_modifier, {'Quality': original_surface['Quality']})

    active = {'Trunk Seed': 7, 'Trunk Strength': .6, 'Branch Seed': 19, 'Branch Strength': .5, PORT: 4.}
    reference_a = probe.take(key + '.random-reference-a', REFERENCE, active)
    branch = probe.take(key + '.random-branch-seed', REFERENCE, dict(active, **{'Branch Seed': 53}))
    trunk = probe.take(key + '.random-trunk-seed', REFERENCE, dict(active, **{'Trunk Seed': 53}))
    leader_error = selected_axis_error(reference_a, branch, LEADERS[key])
    check(key + '.branch_seed_keeps_internal_trunk_unchanged', leader_error <= 2e-6, {'maximum_error': leader_error})
    check(key + '.branch_seed_still_changes_branch_structure', maximum_delta(reference_a, branch) > 1e-4)
    check(key + '.trunk_seed_still_changes_internal_trunk', selected_axis_error(reference_a, trunk, LEADERS[key]) > 1e-4)
    attachment_error = float(np.abs(attr(reference_a, 'pgx_attachment_source_u') - attr(trunk, 'pgx_attachment_source_u')).max())
    check(key + '.trunk_seed_does_not_redraw_branch_local_random', attachment_error <= 2e-6)
    for seed_name, strength_name in (('Trunk Seed', 'Trunk Strength'), ('Branch Seed', 'Branch Strength')):
        a = probe.take(key + '.zero-' + seed_name + '-7', REFERENCE, dict(ZERO, **{PORT: 4., seed_name: 7, strength_name: 0.}))
        b = probe.take(key + '.zero-' + seed_name + '-53', REFERENCE, dict(ZERO, **{PORT: 4., seed_name: 53, strength_name: 0.}))
        check(key + '.' + seed_name + '.zero_strength_seed_invariant', reference_stable(a, b) <= 2e-6)
    random_output = probe.take(key + '.random-output-density4', 'Curves', active)
    detail = sampled_evidence(random_output, expected_density(curve_rows(reference_a), 4.))
    check(key + '.random_reference_remains_sampler_source', detail['passed'], detail)
    return probe


def affine_checks(row, check, probes):
    with disposable_objects():
        source, host = clone_pair(row, 'ModifierAffine')
        parent = bpy.data.objects.new('QA_ModifierDensity_Parent', None)
        bpy.context.scene.collection.objects.link(parent)
        parent.location, parent.rotation_euler, parent.scale = (1.1, -.7, .3), (.2, -.3, .4), (1.7, .6, 1.4)
        source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
        source.location, source.rotation_euler, source.scale = (.4, -.2, .3), (.15, .23, -.18), (-1.2, .8, 1.1)
        update(parent, source)
        probe = Probe(source, row['curve_modifier'])
        probes.append(probe)
        original = probe.take('modifier-affine-reference', REFERENCE, {PORT: 4.})
        for density in (0., .5, 4., 8.):
            output = probe.take('modifier-affine-output-' + str(density), 'Curves', {PORT: density})
            detail = sampled_evidence(output, expected_density(curve_rows(original), density))
            check('affine.density%s.full_world_matrix_and_radius' % density, detail['passed'], detail)


def raw_native_flat(source):
    co, radius = [], []
    for spline in source.data.splines:
        if spline.type != 'POLY':
            raise ValueError('Applied native snapshot must be an honest POLY curve')
        co.extend(point.co[:3] for point in spline.points)
        radius.extend(point.radius for point in spline.points)
    return transform(co, source.matrix_world), np.asarray(radius)


def apply_checks(row, script, restore_script, check, probes):
    for density, active_kind in ((.5, 'curve'), (8., 'surface')):
        with disposable_objects():
            source, host = clone_pair(row, 'ModifierApply' + active_kind)
            modifier = source.modifiers[row['curve_modifier']]
            set_parameters(modifier, {PORT: density})
            curve_probe, surface_probe = Probe(source, row['curve_modifier']), Probe(host, row['surface_modifier'])
            probes.extend((curve_probe, surface_probe))
            native_before = curve_probe.take('modifier-apply-native-before', 'Curves')
            mesh_before = surface_probe.take('modifier-apply-surface-before', 'Geometry')
            state_before = object_state(source)
            activate(source if active_kind == 'curve' else host)
            registry = pcg_registration()
            result = execute_script(script)
            update(source, host)
            co, radius = raw_native_flat(source)
            error = float(np.linalg.norm(co - native_before['co'], axis=1).max()) if co.shape == native_before['co'].shape else float('inf')
            old_radius = attr(native_before, 'qa_native_radius')
            radius_error = float(np.abs(radius - old_radius).max()) if radius.shape == old_radius.shape else float('inf')
            check('apply.density%s.%s.actual_script_freezes_current_native_output_only' % (density, active_kind),
                  result['error'] is None and error <= 2e-6 and radius_error <= 2e-6,
                  {'execution': {k: v for k, v in result.items() if k != 'namespace'},
                   'expected_points': len(native_before['co']), 'actual_points': len(co),
                   'maximum_world_point_error': error, 'maximum_native_multiplier_error': radius_error})
            check('apply.density%s.same_source_reference_and_transform' % density,
                  source.as_pointer() == state_before['pointer'] and source.name == state_before['name']
                  and [list(r) for r in source.matrix_world] == state_before['matrix'] and curve_port(host)[1] == source)
            mesh_after = surface_probe.take('modifier-apply-surface-after', 'Geometry')
            mesh_error = maximum_delta(mesh_before, mesh_after)
            check('apply.density%s.actual_surface_unchanged' % density, mesh_error <= 5e-5,
                  {'maximum_world_vertex_error': mesh_error, 'before_faces': mesh_before['polygons'], 'after_faces': mesh_after['polygons']})
            check('apply.density%s.no_panel_registration' % density, pcg_registration() == registry)
            backup = source.get('pgx_program_backup')
            before_repeat = scene_state()
            repeated = execute_script(script)
            check('apply.density%s.repeated_apply_does_not_resample_or_replace_backup' % density,
                  scene_state() == before_repeat and source.get('pgx_program_backup') == backup,
                  {k: v for k, v in repeated.items() if k != 'namespace'})
            source.data.splines[0].points[0].radius *= 1.4
            update(source)
            author_state = object_state(source)
            activate(host)
            restored = execute_script(restore_script)
            update(host)
            check('apply.density%s.restore_keeps_author_edits_and_live_backup' % density,
                  restored['error'] is None and curve_port(host)[1] == backup and object_state(source) == author_state)

    with disposable_objects():
        source, host = clone_pair(row, 'ModifierApplyStack')
        set_parameters(source.modifiers[row['curve_modifier']], {PORT: 4.})
        downstream = after_modifier(source)
        pointer = downstream.as_pointer()
        update(source)
        probe = Probe(host, row['surface_modifier'])
        probes.append(probe)
        before = probe.take('modifier-apply-stack-before', 'Geometry')
        activate(source)
        execution = execute_script(script)
        update(source, host)
        after = probe.take('modifier-apply-stack-after', 'Geometry')
        error = maximum_delta(before, after)
        check('apply.downstream_modifier_not_baked_twice', execution['error'] is None
              and source.modifiers[downstream.name].as_pointer() == pointer and error <= 5e-5,
              {'maximum_world_mesh_error': error, 'remaining_modifiers': [m.name for m in source.modifiers]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply-script', required=True)
    parser.add_argument('--restore-script', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--expected-apply-sha', default='16e0ee012c08759f8e9c01d0a0ceee7d6aa0b97443c00ce71307f8af67387e27')
    parser.add_argument('--expected-restore-sha', default='d9e3b8bc3542962b7c70d6de72c3b359ad73dfd74d8e9419e8e2ae269ce5d48d')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    script, restore_script, report = (Path(value).resolve() for value in (args.apply_script, args.restore_script, args.report))
    if not script.is_file() or not restore_script.is_file() or report.exists() or not report.is_relative_to(BASE / 'reports'):
        raise ValueError('Existing direct scripts and a fresh unified report path required')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Fresh saved background candidate with --disable-autoexec required')
    candidate = Path(bpy.data.filepath).resolve()
    candidate_sha = sha(candidate)
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    checks, probes = [], []

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=str), flush=True)

    try:
        apply_identity, restore_identity = sha(script), sha(restore_script)
        check('apply.current_bundle_identity', apply_identity == args.expected_apply_sha,
              {'actual': apply_identity, 'expected': args.expected_apply_sha})
        check('restore.current_bundle_identity', restore_identity == args.expected_restore_sha,
              {'actual': restore_identity, 'expected': args.expected_restore_sha})
        if apply_identity != args.expected_apply_sha or restore_identity != args.expected_restore_sha:
            raise RuntimeError('Direct script identity differs from the current authorized candidate')
        upgrade_source = manifest['curve_modifier_upgrade_source']
        check('source.accepted_snapshot_unchanged', sha(ROOT / upgrade_source['path']) == upgrade_source['sha256'])
        signatures = upgrade_source['original_group_signatures']
        for key, row in manifest['recipes'].items():
            name = row['reference_engine_group']
            check(key + '.accepted_original_group_signature_unchanged',
                  tree_signature(bpy.data.node_groups[name]) == signatures[name])
        script_ast = ast.parse(script.read_text(encoding='utf-8-sig'))
        constants = {target.id for node in script_ast.body if isinstance(node, ast.Assign)
                     for target in node.targets if isinstance(target, ast.Name)}
        check('apply.script_has_no_density_configuration', 'CURVE_SEGMENTS_PER_UNIT' not in constants)
        for key, row in manifest['recipes'].items():
            modifier_checks(key, row, check, probes)
        row = manifest['recipes']['Mondstadt']
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        affine_checks(row, check, probes)
        apply_checks(row, script, restore_script, check, probes)
    except Exception:
        check('curve_modifier_density_validation_completed', False, traceback.format_exc())
    check('candidate_disk_unchanged', sha(candidate) == candidate_sha)
    result = {'schema': 'pcgu-curve-modifier-density-independent-qa.v1', 'candidate': str(candidate),
              'candidate_sha256': candidate_sha, 'reader_sha256': sha(HERE),
              'apply_script': str(script), 'apply_sha256': sha(script), 'restore_sha256': sha(restore_script),
              'checks': checks, 'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'failed': [c for c in checks if not c['passed']],
              'probes': [record for probe in probes for record in probe.records],
              'scope': 'Native modifier output density, fixed internal65 reference/random isolation and plain Apply; no historical full matrix or blend save'}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                default=lambda value: value.item() if isinstance(value, np.generic) else str(value)), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Curve modifier density independent checks failed')


if __name__ == '__main__':
    main()
