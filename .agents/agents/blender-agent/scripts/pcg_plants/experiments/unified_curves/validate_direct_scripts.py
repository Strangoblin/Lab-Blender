"""Independent disposable QA of the two delivered Run Script entry points.

Executes the actual standalone files, with repository runtime imports blocked.
Reads saved native geometry before/after. Never saves a blend or talks to GUI.
"""
from __future__ import annotations

import argparse
import builtins
from contextlib import contextmanager, redirect_stdout
import io
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
from qa_helpers import (Probe, attr, maximum_delta, parameters, raw_curve,
                        set_parameters, sha, sockets, update)


def activate(obj, additional=()):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for current in bpy.context.selected_objects:
        current.select_set(False)
    for current in ((obj,) if obj else ()) + tuple(additional):
        current.hide_set(False)
        current.select_set(True)
    bpy.context.view_layer.objects.active = obj
    update(obj)


def curve_port(host):
    matches = [(modifier, port) for modifier in host.modifiers
               if modifier.type == 'NODES' and modifier.node_group
               for name, port in sockets(modifier.node_group).items()
               if name == 'Curve' and port.socket_type == 'NodeSocketObject']
    if len(matches) != 1:
        raise ValueError('QA requires one Curve input on ' + host.name)
    modifier, _ = matches[0]
    return modifier, parameters(modifier)['Curve']


def clone_pair(row, suffix):
    original_source = bpy.data.objects[row['curve_object']]
    source = original_source.copy()
    source.data = original_source.data.copy()
    source.name = 'QAR_' + suffix + '_Source'
    bpy.context.scene.collection.objects.link(source)
    original_host = bpy.data.objects[row['surface_object']]
    host = original_host.copy()
    host.data = original_host.data.copy()
    host.name = 'QAR_' + suffix + '_Surface'
    bpy.context.scene.collection.objects.link(host)
    host['pgx_program_source'] = source
    modifier = host.modifiers[row['surface_modifier']]
    set_parameters(modifier, {'Curve': source})
    update(source, host)
    return source, host


def object_state(obj):
    modifiers = []
    for modifier in obj.modifiers:
        row = {'name': modifier.name, 'type': modifier.type, 'viewport': modifier.show_viewport,
               'render': modifier.show_render}
        if modifier.type == 'NODES' and modifier.node_group:
            row['group'] = modifier.node_group.name
            row['inputs'] = {name: value.name if isinstance(value, bpy.types.ID) else value
                             for name, value in parameters(modifier).items()}
        modifiers.append(row)
    return {'pointer': obj.as_pointer(), 'name': obj.name, 'data': obj.data.as_pointer() if obj.data else None,
            'curve': raw_curve(obj) if obj.type == 'CURVE' else None,
            'matrix': [list(row) for row in obj.matrix_world], 'modifiers': modifiers,
            'properties': {key: value.name if isinstance(value, bpy.types.ID) else str(value)
                           for key, value in obj.items()}}


def scene_state():
    return {'objects': sorted((obj.name, object_state(obj)) for obj in bpy.context.scene.objects),
            'all_objects': sorted(bpy.data.objects.keys()),
            'curves': sorted((curve.name, curve.users) for curve in bpy.data.curves)}


def pcg_registration():
    classes = list(bpy.types.Operator.__subclasses__()) + list(bpy.types.Panel.__subclasses__())
    return {'classes': sorted(cls.__name__ for cls in classes
                             if cls.__name__.startswith('PCGU') and getattr(cls, 'is_registered', False)),
            'scene_target_property': hasattr(bpy.types.Scene, 'pcgu_surface_target'),
            'driver_registry': 'pcgu.registered_tool_classes' in bpy.app.driver_namespace}


def execute_script(path):
    """Run the delivered artifact as Text Editor Run Script would execute it."""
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
            exec(compile(path.read_text(encoding='utf-8-sig'), str(path), 'exec'), namespace)
    except Exception as exc:
        error = type(exc).__name__ + ': ' + str(exc)
    finally:
        builtins.__import__ = original_import
    return {'output': output.getvalue(), 'error': error, 'namespace': namespace}


def public_execution(result):
    return {key: value for key, value in result.items() if key != 'namespace'}


@contextmanager
def disposable_objects():
    original = set(bpy.data.objects.keys())
    original_scenes = set(bpy.data.scenes.keys())
    try:
        yield
    finally:
        if bpy.context.object and bpy.context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for name in set(bpy.data.objects.keys()) - original:
            obj = bpy.data.objects.get(name)
            if obj:
                data = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                if isinstance(data, bpy.types.Curve) and data.users == 0:
                    bpy.data.curves.remove(data)
                elif isinstance(data, bpy.types.Mesh) and data.users == 0:
                    bpy.data.meshes.remove(data)
        for name in set(bpy.data.scenes.keys()) - original_scenes:
            bpy.data.scenes.remove(bpy.data.scenes[name])


def success_case(row, apply_path, restore_path, entry_kind, check, probes):
    with disposable_objects():
        source, host = clone_pair(row, entry_kind)
        peer_source, peer_host = clone_pair(row, entry_kind + '_Unrelated')
        second = host.copy()
        second.data = host.data.copy()
        second.name = 'QAR_' + entry_kind + '_SecondSurface'
        bpy.context.scene.collection.objects.link(second)
        set_parameters(second.modifiers[row['surface_modifier']], {'Curve': source})
        second['pgx_program_source'] = source
        other_scene = bpy.data.scenes.new('QAR_OtherScene_' + entry_kind)
        foreign = host.copy()
        foreign.data = host.data.copy()
        foreign.name = 'QAR_' + entry_kind + '_ForeignSurface'
        other_scene.collection.objects.link(foreign)
        set_parameters(foreign.modifiers[row['surface_modifier']], {'Curve': source})
        foreign['pgx_program_source'] = source
        source_probe = Probe(source, row['curve_modifier'])
        surface_probe = Probe(host, row['surface_modifier'])
        probes.extend((source_probe, surface_probe))
        native_before = source_probe.take('direct-before-native', 'Curves')
        expected_radii = attr(native_before, 'qa_native_radius')
        mesh_before = surface_probe.take('direct-before-mesh', 'Geometry')
        source_before, peer_before = object_state(source), object_state(peer_source)
        selected = source if entry_kind == 'curve' else host
        activate(selected, (peer_source,))
        registered_before = pcg_registration()
        selected_before = sorted(obj.name for obj in bpy.context.selected_objects)
        result = execute_script(apply_path)
        update(source, host, second)
        check(entry_kind + '.actual_apply_script_executes_without_repository_import', result['error'] is None,
              public_execution(result))
        check(entry_kind + '.active_single_source_converted_without_new_object_id', source.as_pointer() == source_before['pointer']
              and source.name == source_before['name'] and bool(source.data.splines)
              and source.get('pgx_program_backup') is not None and not source.modifiers)
        check(entry_kind + '.other_selected_program_source_untouched', object_state(peer_source) == peer_before
              and curve_port(peer_host)[1] == peer_source)
        check(entry_kind + '.existing_surface_references_preserved', curve_port(host)[1] == source
              and curve_port(second)[1] == source and curve_port(foreign)[1] == source)
        actual_radii = np.asarray([point.radius for spline in source.data.splines for point in spline.points])
        radius_error = float(np.abs(actual_radii - expected_radii).max()) if actual_radii.shape == expected_radii.shape else float('inf')
        check(entry_kind + '.raw_native_radius_preserved', radius_error <= 2e-6,
              {'before_points': len(expected_radii), 'after_points': len(actual_radii), 'maximum_multiplier_error': radius_error})
        mesh_after = surface_probe.take('direct-after-mesh', 'Geometry')
        mesh_error = maximum_delta(mesh_before, mesh_after)
        check(entry_kind + '.actual_world_surface_unchanged', mesh_error <= 5e-5,
              {'maximum_world_vertex_error': mesh_error, 'before_faces': mesh_before['polygons'], 'after_faces': mesh_after['polygons']})
        check(entry_kind + '.converted_curve_active_for_editing', bpy.context.active_object == source,
              {'selected_before': selected_before, 'selected_after': sorted(obj.name for obj in bpy.context.selected_objects),
               'active': bpy.context.active_object.name if bpy.context.active_object else None})
        check(entry_kind + '.no_panel_or_operator_registration', pcg_registration() == registered_before, pcg_registration())
        backup = source.get('pgx_program_backup')
        if not isinstance(backup, bpy.types.Object):
            raise RuntimeError('Standalone apply did not preserve the live backup')
        repeat_state = scene_state()
        repeated = execute_script(apply_path)
        check(entry_kind + '.repeat_apply_is_clear_noop', scene_state() == repeat_state
              and bool(repeated['error'] or repeated['output']), public_execution(repeated))
        source.data.splines[0].points[1].co.x += .3
        source.data.splines[0].points[0].radius *= 1.4
        update(source)
        edited_identity = object_state(source)
        edited_mesh = surface_probe.take('direct-author-edited', 'Geometry')
        check(entry_kind + '.direct_result_is_editable', maximum_delta(mesh_after, edited_mesh) > 1e-3)
        activate(source if entry_kind == 'curve' else host)
        restored = execute_script(restore_path)
        update(source, host, second)
        check(entry_kind + '.restore_script_executes_without_repository_import', restored['error'] is None,
              public_execution(restored))
        check(entry_kind + '.restore_switches_all_matching_current_scene_surfaces', curve_port(host)[1] == backup
              and curve_port(second)[1] == backup)
        check(entry_kind + '.restore_keeps_other_scene_and_unrelated_sources', curve_port(foreign)[1] == source
              and curve_port(peer_host)[1] == peer_source and object_state(peer_source) == peer_before)
        check(entry_kind + '.restore_preserves_author_edits', object_state(source) == edited_identity)
        check(entry_kind + '.restore_does_not_register_panel', pcg_registration() == registered_before)


def rejection_case(name, selected, path, check):
    activate(selected)
    before = scene_state()
    registry = pcg_registration()
    result = execute_script(path)
    update(selected)
    check('reject.' + name + '.no_mutation', scene_state() == before, public_execution(result))
    check('reject.' + name + '.clear_message', bool(result['error'] or result['output']), public_execution(result))
    check('reject.' + name + '.no_registration', registry == pcg_registration())


def failure_cases(row, apply_path, restore_path, check):
    with disposable_objects():
        source, host = clone_pair(row, 'Reject')
        rejection_case('no_active_object', None, apply_path, check)
        mesh_data = bpy.data.meshes.new('QAR_OrdinaryMesh')
        mesh_data.from_pydata([(0., 0., 0.), (1., 0., 0.), (0., 1., 0.)], [], [(0, 1, 2)])
        mesh = bpy.data.objects.new('QAR_OrdinaryMesh', mesh_data)
        bpy.context.scene.collection.objects.link(mesh)
        rejection_case('ordinary_mesh', mesh, apply_path, check)
        native_data = bpy.data.curves.new('QAR_OrdinaryCurve', 'CURVE')
        spline = native_data.splines.new('POLY')
        spline.points.add(1)
        spline.points[0].co, spline.points[1].co = (0., 0., 0., 1.), (0., 0., 1., 1.)
        native = bpy.data.objects.new('QAR_OrdinaryCurve', native_data)
        bpy.context.scene.collection.objects.link(native)
        rejection_case('already_native_curve', native, apply_path, check)
        rejection_case('restore_before_freeze', source, restore_path, check)
        modifier = host.modifiers[row['surface_modifier']]
        set_parameters(modifier, {'Curve': None})
        rejection_case('surface_missing_curve', host, apply_path, check)
        set_parameters(modifier, {'Curve': mesh})
        rejection_case('surface_curve_input_is_mesh', host, apply_path, check)
        set_parameters(modifier, {'Curve': source})
        extra = host.modifiers.new('QAR_AmbiguousSurface', 'NODES')
        extra.node_group = modifier.node_group
        set_parameters(extra, {'Curve': source})
        rejection_case('ambiguous_surface_curve_inputs', host, apply_path, check)
        host.modifiers.remove(extra)
        activate(source)
        bpy.ops.object.mode_set(mode='EDIT')
        before = scene_state()
        result = execute_script(apply_path)
        check('reject.edit_mode.no_mutation', scene_state() == before and bpy.context.object.mode == 'EDIT', public_execution(result))
        check('reject.edit_mode.clear_message', bool(result['error'] or result['output']), public_execution(result))
        bpy.ops.object.mode_set(mode='OBJECT')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply-script', required=True)
    parser.add_argument('--restore-script', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    paths = [Path(value).resolve() for value in (args.apply_script, args.restore_script, args.report)]
    apply_path, restore_path, report = paths
    if not apply_path.is_file() or not restore_path.is_file() or report.exists() or not report.is_relative_to(BASE / 'reports'):
        raise ValueError('Existing standalone scripts and a fresh unified report path required')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Fresh saved background file and --disable-autoexec required')
    candidate = Path(bpy.data.filepath).resolve()
    candidate_sha = sha(candidate)
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    row = manifest['recipes']['Mondstadt']
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    checks, probes = [], []

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=str), flush=True)

    try:
        for entry_kind in ('curve', 'surface'):
            success_case(row, apply_path, restore_path, entry_kind, check, probes)
        failure_cases(row, apply_path, restore_path, check)
    except Exception:
        check('direct_script_validation_completed', False, traceback.format_exc())
    check('candidate_disk_unchanged', sha(candidate) == candidate_sha)
    check('scripts_do_not_enable_auto_execution', not bpy.context.preferences.filepaths.use_scripts_auto_execute)
    result = {'schema': 'pcgu-direct-scripts-independent-qa.v1', 'candidate': str(candidate),
              'candidate_sha256': candidate_sha, 'reader_sha256': sha(HERE),
              'apply_script': str(apply_path), 'apply_sha256': sha(apply_path),
              'restore_script': str(restore_path), 'restore_sha256': sha(restore_path),
              'scope': 'Actual self-contained Run Script entry points only; repository runtime imports blocked; no blend save or GUI access',
              'checks': checks, 'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'failed': [c for c in checks if not c['passed']],
              'probes': [record for probe in probes for record in probe.records]}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                default=lambda value: value.item() if isinstance(value, np.generic) else str(value)), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Direct script independent checks failed')


if __name__ == '__main__':
    main()
