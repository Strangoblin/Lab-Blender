"""Incremental QA of independent curve-density Run Script resampling.

Only this new reader owns the expectations. Native source curves are observed
before the operation; density and physical Radius are independently computed.
The actual standalone bundle runs with repository runtime imports blocked.
No blend or GUI state is saved or changed by this disposable background run.
"""
from __future__ import annotations

import argparse
import ast
import builtins
from contextlib import redirect_stdout
import io
import json
import math
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np
from mathutils import Matrix
from mathutils.kdtree import KDTree

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
from qa_helpers import Probe, arc, parameters, raw_curve, set_parameters, sha, transform, update
from validate_density_freeze import fixtures, native_evaluated_reference, after_modifier
from validate_direct_scripts import (activate, clone_pair, curve_port, disposable_objects,
                                     object_state, pcg_registration, scene_state)


def execute(path, density=None):
    code = path.read_text(encoding='utf-8-sig')
    module = ast.parse(code, filename=str(path))
    if density is not None:
        found = False
        for node in module.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'CURVE_SEGMENTS_PER_UNIT' for t in node.targets):
                node.value = ast.copy_location(ast.Constant(value=density), node.value)
                found = True
        if not found:
            raise ValueError('Standalone script must expose CURVE_SEGMENTS_PER_UNIT as a top-level assignment')
        ast.fix_missing_locations(module)
    namespace = {'__name__': '__main__', '__file__': str(path)}
    output = io.StringIO()
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == 'pcg' or name.startswith('pcg.') or name == 'pcg_plants' or name.startswith('pcg_plants.'):
            raise ImportError('QA blocked repository runtime import: ' + name)
        return original_import(name, *args, **kwargs)

    error = None
    try:
        builtins.__import__ = guarded_import
        with redirect_stdout(output):
            exec(compile(module, str(path), 'exec'), namespace)
    except Exception as exc:
        error = type(exc).__name__ + ': ' + str(exc)
    finally:
        builtins.__import__ = original_import
    entry = namespace.get('_pcgu_entry', {})
    for name in ('run_apply', 'run_restore'):
        if name in entry:
            namespace.setdefault(name, entry[name])
    if '_pcgu_io' in namespace:
        namespace.setdefault('_PCGU_IO', namespace['_pcgu_io'])
    return namespace, {'output': output.getvalue(), 'error': error}


def expected_density(reference, density):
    result = {}
    for identity, row in reference.items():
        length = row['length']
        count = max(2, int(math.ceil(length * density)) + 1)
        distance = np.linspace(0., length, count)
        u = np.linspace(0., 1., count)
        points = np.column_stack([np.interp(distance, row['distance'], row['co'][:, dim]) for dim in range(3)])
        multiplier = np.interp(distance, row['distance'], row['multiplier'])
        radius = .025 * length * (.08 + .92 * (1. - u)) * multiplier
        new_distance, new_length = arc(points)
        if new_length <= 1e-10:
            raise ValueError('Expected new polyline has zero length')
        v = new_distance / new_length
        new_multiplier = radius / (.025 * new_length * (.08 + .92 * (1. - v)))
        result[identity] = {'co': points, 'radius': radius, 'multiplier': new_multiplier,
                            'source_length': length, 'new_length': new_length, 'new_u': v}
    return result


def density_evidence(source, expected):
    rows = []
    actual_splines = list(source.data.splines)
    for identity, row in expected.items():
        if identity >= len(actual_splines):
            rows.append({'axis': identity, 'missing': True, 'passed': False})
            continue
        spline = actual_splines[identity]
        if spline.type != 'POLY':
            rows.append({'axis': identity, 'type': spline.type, 'passed': False})
            continue
        points = transform([p.co[:3] for p in spline.points], source.matrix_world)
        multiplier = np.asarray([p.radius for p in spline.points])
        if points.shape != row['co'].shape:
            rows.append({'axis': identity, 'actual_points': len(points), 'expected_points': len(row['co']), 'passed': False})
            continue
        distance, length = arc(points)
        physical_radius = .025 * length * (.08 + .92 * (1. - distance / length)) * multiplier
        coordinate_error = float(np.linalg.norm(points - row['co'], axis=1).max())
        radius_error = np.abs(physical_radius - row['radius'])
        allowed = np.maximum(1e-6, row['radius'] * .001)
        rows.append({'axis': identity, 'actual_points': len(points), 'expected_points': len(row['co']),
                     'old_world_length': row['source_length'], 'new_world_chord_length': length,
                     'maximum_position_error': coordinate_error, 'maximum_physical_radius_error': float(radius_error.max()),
                     'maximum_radius_error_over_allowance': float((radius_error / allowed).max()),
                     'passed': coordinate_error <= 1e-5 * max(row['source_length'], 1.) and bool(np.all(radius_error <= allowed))})
    return {'passed': len(actual_splines) == len(expected) and all(r['passed'] for r in rows),
            'expected_points': sum(len(row['co']) for row in expected.values()),
            'actual_points': sum(len(s.points) for s in actual_splines),
            'maximum_position_error': max((r.get('maximum_position_error', float('inf')) for r in rows), default=0.),
            'maximum_physical_radius_error': max((r.get('maximum_physical_radius_error', float('inf')) for r in rows), default=0.),
            'rows': rows}


def mesh_change(before, after):
    maximum = 0.
    for source, target in ((before['co'], after['co']), (after['co'], before['co'])):
        if not len(source) or not len(target):
            maximum = float('inf')
            break
        tree = KDTree(len(target))
        for index, point in enumerate(target):
            tree.insert(point, index)
        tree.balance()
        maximum = max(maximum, max(tree.find(point)[2] for point in source))
    return {'before_vertices': len(before['co']), 'after_vertices': len(after['co']),
            'before_faces': before['polygons'], 'after_faces': after['polygons'],
            'maximum_bidirectional_vertex_nearest_distance': maximum,
            'scope': 'Reported approximation only; surface re-samples the shortened coarse Curve again'}


def authored_reference_without_modifiers(source):
    states = [(modifier, modifier.show_viewport) for modifier in source.modifiers]
    try:
        for modifier, _ in states:
            modifier.show_viewport = False
        update(source)
        return native_evaluated_reference(source)
    finally:
        for modifier, visible in states:
            modifier.show_viewport = visible
        update(source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply-script', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    script, report = Path(args.apply_script).resolve(), Path(args.report).resolve()
    if not script.is_file() or report.exists() or not report.is_relative_to(BASE / 'reports'):
        raise ValueError('Existing standalone bundle and fresh report path required')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Fresh saved background candidate and --disable-autoexec required')
    candidate = Path(bpy.data.filepath).resolve()
    candidate_sha = sha(candidate)
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    checks, probes, approximations = [], [], []

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=str), flush=True)

    try:
        for key, row in manifest['recipes'].items():
            bpy.context.window.scene = bpy.data.scenes[row['scene']]
            counts = []
            for surface_quality in (1., 8.):
                with disposable_objects():
                    source, host = clone_pair(row, key + '_Density')
                    set_parameters(host.modifiers[row['surface_modifier']], {'Quality': surface_quality})
                    reference = native_evaluated_reference(source)
                    expected = expected_density(reference, 4.)
                    original_pointer, original_matrix = source.as_pointer(), [list(r) for r in source.matrix_world]
                    probe = Probe(host, row['surface_modifier'])
                    probes.append(probe)
                    before = probe.take('curve-density-before', 'Geometry')
                    activate(host)
                    registered = pcg_registration()
                    namespace, execution = execute(script)
                    update(source, host)
                    check(key + '.surfaceQ%s.actual_default_bundle' % surface_quality, execution['error'] is None,
                          execution)
                    detail = density_evidence(source, expected)
                    counts.append(detail['actual_points'])
                    check(key + '.surfaceQ%s.independent_curve_density4_and_radius' % surface_quality, detail['passed'], detail)
                    check(key + '.surfaceQ%s.same_object_transform_surface_reference' % surface_quality,
                          source.as_pointer() == original_pointer and [list(r) for r in source.matrix_world] == original_matrix
                          and curve_port(host)[1] == source and namespace.get('PCGU_DIRECT_RESULT') == source)
                    check(key + '.surfaceQ%s.no_panel_registration' % surface_quality, pcg_registration() == registered)
                    after = probe.take('curve-density-after', 'Geometry')
                    approximations.append({'tree': key, 'surface_quality': surface_quality, **mesh_change(before, after)})
            check(key + '.surface_quality_does_not_control_curve_density', len(set(counts)) == 1, {'surface_quality_1_and_8_curve_points': counts})

        row = manifest['recipes']['Mondstadt']
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        for density in (0., .5, 4., 8.):
            with fixtures(bpy.context.scene) as (source, parent):
                source['pgx_editable_curve'] = True
                reference = authored_reference_without_modifiers(source)
                expected = expected_density(reference, density)
                activate(source)
                namespace, execution = execute(script, density)
                update(source)
                detail = density_evidence(source, expected)
                check('author.constant_override%s.real_bundle' % density, execution['error'] is None and detail['passed'],
                      {'execution': execution, 'geometry': detail})
                author_backup = source.get('pgx_author_backup')
                check('author.constant_override%s.native_author_backup' % density, isinstance(author_backup, bpy.types.Object)
                      and author_backup.data != source.data and bool(author_backup.data.splines))
                if isinstance(author_backup, bpy.types.Object):
                    bpy.data.objects.remove(author_backup, do_unlink=True)

        with fixtures(bpy.context.scene) as (source, parent):
            source['pgx_editable_curve'] = True
            parent.rotation_euler, parent.scale = (.2, -.3, .4), (1.7, .6, 1.4)
            source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
            source.location, source.rotation_euler, source.scale = (.4, -.2, .3), (.15, .23, -.18), (-1.2, .8, 1.1)
            update(parent, source)
            reference = authored_reference_without_modifiers(source)
            expected = expected_density(reference, 4.)
            identity = (source.as_pointer(), source.parent, source.matrix_parent_inverse.copy(), source.matrix_basis.copy())
            activate(source)
            _, execution = execute(script)
            update(source)
            detail = density_evidence(source, expected)
            check('author.full_affine_world_density_and_radius', execution['error'] is None and detail['passed'],
                  {'execution': execution, 'geometry': detail})
            check('author.parent_shear_negative_transform_preserved', source.as_pointer() == identity[0]
                  and source.parent == identity[1] and source.matrix_parent_inverse == identity[2] and source.matrix_basis == identity[3])
            backup = source.get('pgx_author_backup')
            if isinstance(backup, bpy.types.Object):
                bpy.data.objects.remove(backup, do_unlink=True)

        with disposable_objects():
            source, host = clone_pair(row, 'RepeatDensity')
            shared = bpy.data.objects.new('QA_CurveDensity_SharedPeer', source.data)
            bpy.context.scene.collection.objects.link(shared)
            shared_state = object_state(shared)
            activate(source)
            namespace, execution = execute(script)
            original_backup = source.get('pgx_program_backup')
            backup_state = object_state(original_backup) if isinstance(original_backup, bpy.types.Object) else None
            check('repeat.first_program_backup_created', execution['error'] is None and backup_state is not None)
            unchanged = scene_state()
            _, unchanged_execution = execute(script)
            check('repeat.same_density_unedited_is_noop', unchanged_execution['error'] is None
                  and scene_state() == unchanged, unchanged_execution)
            reference = authored_reference_without_modifiers(source)
            expected = expected_density(reference, .5)
            _, repeated = execute(script, .5)
            update(source)
            detail = density_evidence(source, expected)
            check('repeat.converted_curve_can_be_resampled', repeated['error'] is None and detail['passed'],
                  {'execution': repeated, 'geometry': detail})
            check('repeat.program_backup_never_overwritten', source.get('pgx_program_backup') == original_backup
                  and object_state(original_backup) == backup_state)
            author_backup = source.get('pgx_author_backup')
            author_state = object_state(author_backup) if isinstance(author_backup, bpy.types.Object) else None
            reference = authored_reference_without_modifiers(source)
            expected = expected_density(reference, 8.)
            namespace, again = execute(script, 8.)
            update(source)
            detail = density_evidence(source, expected)
            check('repeat.second_density_change_preserves_radius', again['error'] is None and detail['passed'], detail)
            check('repeat.first_author_and_program_backups_retained', author_state is not None
                  and source.get('pgx_author_backup') == author_backup and object_state(author_backup) == author_state
                  and source.get('pgx_program_backup') == original_backup and object_state(original_backup) == backup_state)
            old_points = sum(len(s.points) for s in source.data.splines)
            source.scale *= 1.7
            update(source)
            reference = authored_reference_without_modifiers(source)
            expected = expected_density(reference, 8.)
            namespace, scaled_execution = execute(script, 8.)
            update(source)
            detail = density_evidence(source, expected)
            check('repeat.world_scale_invalidates_same_density_noop', scaled_execution['error'] is None
                  and detail['passed'] and detail['actual_points'] > old_points,
                  {'old_points': old_points, 'execution': scaled_execution, 'geometry': detail})
            check('repeat.shared_initial_datablock_untouched', object_state(shared) == shared_state)
            check('repeat.surface_reference_unchanged', curve_port(host)[1] == source)
            public_apply = namespace.get('run_apply')
            reference = authored_reference_without_modifiers(source)
            expected = expected_density(reference, 4.)
            result = public_apply(segments_per_unit=4.)
            update(source)
            detail = density_evidence(source, expected)
            check('repeat.public_function_explicit_density_keyword', result == source and detail['passed'], detail)

        with fixtures(bpy.context.scene) as (source, parent):
            source['pgx_editable_curve'] = True
            modifier = after_modifier(source)
            modifier_pointer, modifier_group = modifier.as_pointer(), modifier.node_group
            reference = authored_reference_without_modifiers(source)
            expected = expected_density(reference, .5)
            activate(source)
            _, execution = execute(script, .5)
            update(source)
            detail = density_evidence(source, expected)
            check('author.modifiers_excluded_from_data_resampling', execution['error'] is None and detail['passed'],
                  {'execution': execution, 'geometry': detail})
            check('author.modifier_stack_kept_once', source.modifiers[modifier.name].as_pointer() == modifier_pointer
                  and source.modifiers[modifier.name].node_group == modifier_group and modifier.show_viewport)
            backup = source.get('pgx_author_backup')
            if isinstance(backup, bpy.types.Object):
                bpy.data.objects.remove(backup, do_unlink=True)

        with fixtures(bpy.context.scene) as (source, parent):
            activate(source)
            original = scene_state()
            namespace, execution = execute(script)
            check('author.unmarked_curve_script_rejects_without_changes', scene_state() == original
                  and bool(execution['error'] or execution['output']), execution)
            reference = authored_reference_without_modifiers(source)
            expected = expected_density(reference, 4.)
            backend = namespace.get('_PCGU_IO')
            if backend is None:
                raise RuntimeError('Standalone bundle does not expose its embedded IO module')
            result = backend.resample_curve_in_place(source, density=4.)
            update(source)
            detail = density_evidence(source, expected)
            check('author.explicit_api_accepts_native_bezier_nurbs', result == source and detail['passed'], detail)
            backup = source.get('pgx_author_backup')
            if isinstance(backup, bpy.types.Object):
                bpy.data.objects.remove(backup, do_unlink=True)

        for invalid in (-1., float('nan'), float('inf'), 'invalid'):
            with disposable_objects():
                source, host = clone_pair(row, 'InvalidDensity')
                activate(source)
                original = scene_state()
                _, execution = execute(script, invalid)
                check('invalid_density.%s.atomic_rejection' % invalid, scene_state() == original
                      and bool(execution['error'] or execution['output']), execution)

        for invalid_geometry in ('singular_matrix', 'collapsed_new_chord'):
            with disposable_objects():
                data = bpy.data.curves.new('QA_InvalidDensityGeometry', 'CURVE')
                data.dimensions = '3D'
                spline = data.splines.new('POLY')
                spline.points.add(2)
                for point, co in zip(spline.points, [(0., 0., 0., 1.), (1., 0., 1., 1.), (0., 0., 0., 1.)]):
                    point.co = co
                source = bpy.data.objects.new('QA_InvalidDensityGeometry', data)
                source['pgx_editable_curve'] = True
                bpy.context.scene.collection.objects.link(source)
                if invalid_geometry == 'singular_matrix':
                    source.scale = (0., 1., 1.)
                activate(source)
                original = scene_state()
                _, execution = execute(script, 0.)
                check('invalid_geometry.%s.atomic_rejection' % invalid_geometry, scene_state() == original
                      and bool(execution['error'] or execution['output']), execution)

        with disposable_objects():
            source, host = clone_pair(row, 'InjectedDensityFailure')
            activate(source)
            # Load the real bundle without its main entry, then fail its own
            # snapshot hook to inspect the public function's transaction.
            namespace = {'__name__': 'qa_curve_density_library', '__file__': str(script)}
            module = ast.parse(script.read_text(encoding='utf-8-sig'), filename=str(script))
            module.body = [node for node in module.body if not (isinstance(node, ast.Assign)
                           and any(isinstance(target, ast.Name) and target.id == 'PCGU_DIRECT_RESULT'
                                   for target in node.targets))]
            exec(compile(module, str(script), 'exec'), namespace)
            backend = namespace.get('_PCGU_IO', namespace.get('_pcgu_io'))
            snapshot = backend._evaluated_snapshot

            def failed_snapshot(*unused_args, **unused_kwargs):
                raise RuntimeError('QA injected curve-density snapshot failure')

            backend._evaluated_snapshot = failed_snapshot
            original = scene_state()
            rejected = False
            try:
                namespace.get('run_apply', namespace.get('_pcgu_entry', {}).get('run_apply'))(segments_per_unit=4.)
            except RuntimeError:
                rejected = True
            finally:
                backend._evaluated_snapshot = snapshot
            check('transaction.snapshot_failure_restores_original_object_and_backup_state', rejected
                  and scene_state() == original)
    except Exception:
        check('curve_density_validation_completed', False, traceback.format_exc())
    check('candidate_disk_unchanged', sha(candidate) == candidate_sha)
    result = {'schema': 'pcgu-independent-curve-density-qa.v1', 'candidate': str(candidate),
              'candidate_sha256': candidate_sha, 'apply_script': str(script), 'apply_sha256': sha(script),
              'reader_sha256': sha(HERE), 'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'checks': checks, 'failed': [c for c in checks if not c['passed']],
              'surface_approximation_observations': approximations,
              'probes': [record for probe in probes for record in probe.records],
              'scope': 'Curve density independent of Surface Quality; actual standalone bundle; physical radius at chosen author points; no blend save'}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                default=lambda value: value.item() if isinstance(value, np.generic) else str(value)), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Independent curve density checks failed')


if __name__ == '__main__':
    main()
