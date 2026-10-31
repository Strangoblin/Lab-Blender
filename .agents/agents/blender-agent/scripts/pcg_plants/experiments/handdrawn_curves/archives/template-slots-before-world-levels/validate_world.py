"""Independent, unsaved world-space QA for the three-layer handdrawn tree.

No product node builder is imported. Source fixtures, edits, transforms and
node-group output routing live only in this disposable Blender process.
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
from mathutils import Matrix, Vector

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[3]))
from pcg.core.rna import interface_sockets
from pcg_plants.experiments.validate_bezier_cone import (
    ExperimentProbe, axis_points, bezier_distances, point_attrs, taper_evidence)
from pcg_plants.experiments.diagnostics.inspect_user_delta import curve_record
from pcg_plants.validate_reverse import sha

DIRECTORY = ROOT / 'Data/261018-PCG-Plants/experiments/handdrawn-curves-v1'
BASE = {'Longitudinal Samples': 65, 'Radial Segments': 32,
        'Wood Subdivision': 0, 'Radius Scale': 1.,
        'Branch Radius Limit': .8, 'Use Curve Radius': False, 'Debug View': 'Surface'}


def update(*objects):
    for obj in objects:
        if obj.data:
            obj.data.update_tag()
        obj.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    bpy.context.evaluated_depsgraph_get().update()


def matrix_array(matrix):
    return np.asarray(matrix, dtype=float)


def transformed(points, matrix):
    p = np.asarray(points, dtype=float).reshape((-1, 3))
    return p @ matrix_array(matrix)[:3, :3].T + matrix_array(matrix)[:3, 3]


def world_record(record, host):
    result = dict(record)
    result['co'] = transformed(record['co'], host.matrix_world)
    return result


def rows_from_manifest(manifest):
    rows = []
    for entry in manifest['layers']:
        ports = entry['inputs']
        rows.append({'layer': int(entry['layerID']), 'offset': int(entry['axisOffset']),
                     'source': ports['source'], 'radius': ports['radius'],
                     'tip': ports['tip_ratio'], 'default': entry['sourceDefaultName']})
    if [r['layer'] for r in rows] != [0, 1, 2]:
        raise ValueError('Manifest must describe exactly the three ordered layers')
    return rows


def resolve_source(probe, row, changes):
    source = changes.get(row['source'], probe.defaults[row['source']])
    if isinstance(source, dict):
        source = bpy.data.objects[source['datablock']]
    return source


def spline_coordinates(source, spline):
    points = spline.bezier_points if spline.type == 'BEZIER' else spline.points
    return transformed([p.co[:3] for p in points], source.matrix_world)


def poly_resample(points, count):
    distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    if distance[-1] <= 1e-10:
        raise ValueError('QA fixture must have positive length')
    target = np.linspace(0., distance[-1], count)
    return np.column_stack([np.interp(target, distance, points[:, a]) for a in range(3)])


def expected_axes(probe, rows, changes):
    axes = {}
    for row in rows:
        source = resolve_source(probe, row, changes)
        if source is None or source.type != 'CURVE':
            continue
        for index, spline in enumerate(source.data.splines):
            if spline.use_cyclic_u:
                continue
            points = spline_coordinates(source, spline)
            if len(points) < 2 or np.linalg.norm(np.diff(points, axis=0), axis=1).sum() <= 1e-9:
                continue
            axes[row['offset'] + index] = {'row': row, 'source': source,
                                         'spline': spline, 'index': index,
                                         'points': points}
    return axes


def authored_evidence(probe, rows, record, changes):
    expected = expected_axes(probe, rows, changes)
    observed = axis_points(record)
    layers, sources = point_attrs(record, 'pgx_layer', 'pgx_source_spline')
    count = int(changes.get('Longitudinal Samples', BASE['Longitudinal Samples']))
    tolerance = 4e-5 * max(1., float(np.ptp(record['co'], axis=0).max())) if len(record['co']) else 4e-5
    details = []
    for axis, data in expected.items():
        if axis not in observed:
            details.append({'axis': axis, 'missing': True})
            continue
        obs = observed[axis]
        raw = data['points']
        endpoint_error = max(np.linalg.norm(obs['co'][0] - raw[0]),
                             np.linalg.norm(obs['co'][-1] - raw[-1]))
        shape_error = None
        shape_tolerance = tolerance
        if data['spline'].type == 'POLY':
            shape_error = float(np.max(np.linalg.norm(obs['co'] - poly_resample(raw, count), axis=1))) if len(obs['co']) == count else 1e9
        elif data['spline'].type == 'BEZIER':
            # Distance to every exact cubic segment, independent of GN and its
            # source curve evaluation resolution. Native evaluation is polygonal.
            controls = data['spline'].bezier_points
            distances = []
            for a, b in zip(controls, controls[1:]):
                cubic = transformed([a.co, a.handle_right, b.handle_left, b.co], data['source'].matrix_world)
                distances.append(bezier_distances(obs['co'], cubic)[0])
            shape_error = float(np.asarray(distances).min(axis=0).max())
            shape_tolerance = max(tolerance, float(np.ptp(raw, axis=0).max()) * .003)
        indices = obs['index']
        detail = {'axis': axis, 'layer': data['row']['layer'], 'source_spline': data['index'],
                  'count': len(obs['co']), 'endpoint_error': float(endpoint_error),
                  'shape_error': shape_error, 'shape_tolerance': shape_tolerance,
                  'correct_layer': bool(np.all(layers[indices] == data['row']['layer'])),
                  'correct_spline_index': bool(np.all(sources[indices] == data['index'])),
                  'correct_u': len(obs['u']) == count and bool(np.allclose(obs['u'], np.linspace(0., 1., count), atol=2e-6))}
        detail['passed'] = (detail['count'] == count and detail['endpoint_error'] < tolerance
                            and detail['correct_layer'] and detail['correct_spline_index']
                            and detail['correct_u'] and (shape_error is None or shape_error < shape_tolerance))
        details.append(detail)
    return {'expected_axes': sorted(expected), 'observed_axes': sorted(observed),
            'position_tolerance': tolerance, 'rows': details,
            'passed': set(expected) == set(observed) and all(r.get('passed', False) for r in details)}


def nearest_parent(point, candidates, radii):
    best = None
    for identity, parent in candidates.items():
        p = parent['co']
        delta = np.diff(p, axis=0)
        length2 = np.sum(delta * delta, axis=1)
        factor = np.clip(np.sum((point - p[:-1]) * delta, axis=1) / np.maximum(length2, 1e-20), 0., 1.)
        closest = p[:-1] + delta * factor[:, None]
        distance = np.linalg.norm(closest - point, axis=1)
        segment = int(np.argmin(distance))
        values = radii[parent['index']]
        radius = values[segment] * (1. - factor[segment]) + values[segment + 1] * factor[segment]
        distances = np.r_[0., np.cumsum(np.sqrt(length2))]
        parent_u = (distances[segment] + factor[segment] * np.sqrt(length2[segment])) / distances[-1]
        row = {'axis': identity, 'distance': float(distance[segment]), 'radius': float(radius),
               'u': float(parent_u), 'radius_resolution': float(np.max(np.abs(np.diff(values)))),
               'u_resolution': float(np.sqrt(length2).max() / distances[-1])}
        if best is None or row['distance'] < best['distance']:
            best = row
    return best


def radius_evidence(probe, rows, record, changes):
    axes = axis_points(record)
    radius, layer, parent_id, parent_u = point_attrs(
        record, 'pgx_radius', 'pgx_layer', 'pgx_parent_axis', 'pgx_parent_u')
    limit = float(changes.get('Branch Radius Limit', BASE['Branch Radius Limit']))
    global_scale = float(changes.get('Radius Scale', BASE['Radius Scale']))
    evidence = []
    for identity, axis in axes.items():
        indices = axis['index']
        current_layer = int(layer[indices[0]])
        row = rows[current_layer]
        requested_root = float(changes.get(row['radius'], probe.defaults[row['radius']])) * global_scale
        requested_tip = float(changes.get(row['tip'], probe.defaults[row['tip']]))
        expected = requested_root * ((1. - axis['u']) + axis['u'] * requested_tip)
        parents = {i: p for i, p in axes.items() if int(layer[p['index'][0]]) == current_layer - 1}
        nearest = nearest_parent(axis['co'][0], parents, radius)
        if nearest is not None:
            factor = min(1., nearest['radius'] * limit / requested_root)
            expected *= factor
        # Parent lookup may use a documented dense-point approximation. This
        # bound is derived from the coarser *observed* parent radius interval,
        # not from a builder function or its lookup index.
        tolerance = 3e-5 + (nearest['radius_resolution'] * limit if nearest else 0.)
        actual = radius[indices]
        expected_parent = nearest['axis'] if nearest else -1
        parent_ok = bool(np.all(parent_id[indices] == expected_parent))
        cap_ok = nearest is None or actual[0] < nearest['radius']
        expected_error = float(np.max(np.abs(actual - expected)))
        u_error = float(abs(parent_u[indices[0]] - nearest['u'])) if nearest else 0.
        u_ok = nearest is None or u_error < 1.5 * nearest['u_resolution'] + 3e-5
        evidence.append({'axis': identity, 'layer': current_layer, 'parent': expected_parent,
                         'nearest': nearest, 'actual_root_radius': float(actual[0]),
                         'requested_root_radius': requested_root, 'maximum_profile_error': expected_error,
                         'profile_tolerance': tolerance, 'parent_metadata_matches': parent_ok,
                         'parent_u_error': u_error if nearest else None,
                         'strictly_smaller_than_parent': bool(cap_ok),
                         'passed': parent_ok and cap_ok and u_ok and expected_error <= tolerance
                                   and bool(np.all(np.isfinite(actual))) and bool(np.all(actual > 0.))})
    return {'rows': evidence, 'passed': all(r['passed'] for r in evidence),
            'scope': 'Observed world-space nearest segment and final recursive radii; finite discretization bound'}


@contextmanager
def curve_copy(source):
    original = source.data
    copied = original.copy()
    source.data = copied
    try:
        update(source)
        yield copied
    finally:
        source.data = original
        bpy.data.curves.remove(copied)
        update(source)


@contextmanager
def temporary_pose(obj):
    parent = obj.parent
    matrix_parent_inverse = obj.matrix_parent_inverse.copy()
    matrix_basis = obj.matrix_basis.copy()
    try:
        yield
    finally:
        obj.parent = parent
        obj.matrix_parent_inverse = matrix_parent_inverse
        obj.matrix_basis = matrix_basis
        update(obj)


@contextmanager
def fixture_objects(scene):
    definitions = [
        [[(0., 0., 0.), (.1, .05, 1.), (0., 0., 2.), (.15, -.1, 3.)],
         [(4., 1., .1), (4.1, 1., 1.7), (3.9, 1.2, 3.2)]],
        [[(.03, .03, 1.05), (.8, .1, 1.3), (1.4, .2, 1.9)],
         [(4., 1., 2.5), (3.2, .7, 2.6), (2.6, .8, 3.3)]],
        [[(1., .13, 1.5), (1.3, .5, 1.9), (1.8, .5, 2.2)],
         [(3.3, .8, 2.65), (3.1, .4, 3.1), (2.7, .3, 3.4)]]]
    objects, data_blocks = [], []
    for index, splines in enumerate(definitions):
        data = bpy.data.curves.new('QA_World_Source_%d' % index, 'CURVE')
        data.dimensions = '3D'
        for points in splines:
            spline = data.splines.new('POLY')
            spline.points.add(len(points) - 1)
            for point, co in zip(spline.points, points):
                point.co = (*co, 1.)
                point.radius = 1.
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        objects.append(obj)
        data_blocks.append(data)
    parent = bpy.data.objects.new('QA_World_Parent', None)
    scene.collection.objects.link(parent)
    objects.append(parent)
    try:
        update(*objects)
        yield objects[:3], parent
    finally:
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for data in data_blocks:
            bpy.data.curves.remove(data)


def native_evidence(tree, sources):
    pending, seen, node_types, drivers = [tree], set(), [], []
    while pending:
        current = pending.pop()
        if current.as_pointer() in seen:
            continue
        seen.add(current.as_pointer())
        if current.animation_data and current.animation_data.drivers:
            drivers.append(current.name)
        for node in current.nodes:
            node_types.append(node.bl_idname)
            if node.type == 'GROUP' and node.node_tree:
                pending.append(node.node_tree)
    for source in (s for s in sources if s is not None):
        for block in (source, source.data):
            if block and block.animation_data and block.animation_data.drivers:
                drivers.append(block.name)
    required = {'GeometryNodeObjectInfo', 'GeometryNodeCurveToMesh', 'GeometryNodeCurvePrimitiveCircle'}
    return {'drivers': drivers, 'node_types': sorted(set(node_types)),
            'passed': not drivers and required.issubset(node_types)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate in fresh background Blender with --disable-autoexec required')
    report = (ROOT / args.report).resolve()
    if report.exists() or not report.is_relative_to(DIRECTORY / 'reports'):
        raise ValueError('Fresh handdrawn report path required')
    candidate = Path(bpy.data.filepath).resolve()
    candidate_sha = sha(candidate)
    manifest = json.loads(bpy.data.texts['PCH_Manifest.json'].as_string())
    rows = rows_from_manifest(manifest)
    scene = bpy.data.scenes[manifest['scene']]
    bpy.context.window.scene = scene
    host = bpy.data.objects[manifest['object']]
    probe = ExperimentProbe(host, manifest['modifier'])
    sources = [resolve_source(probe, row, {}) for row in rows]
    raw = {obj.name: curve_record(obj.data) for obj in sources if obj}
    checks = []

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})

    def take(label, changes=None, mesh=False):
        changes = dict(BASE, **(changes or {}))
        record = probe.take(label, 'Geometry' if mesh else 'Skeleton Curves', changes)
        return world_record(record, host), changes

    def authored(label, changes=None):
        record, state = take(label, changes)
        detail = authored_evidence(probe, rows, record, state)
        check(label + '.authored_world_positions', detail['passed'], detail)
        return record, state

    try:
        sockets = interface_sockets(probe.original)
        object_ports = [s.name for s in sockets.values() if s.socket_type == 'NodeSocketObject']
        check('exactly_three_curve_object_ports', set(object_ports) == {r['source'] for r in rows}, object_ports)
        check('removed_template_attach_controls', not any('Parent' in name or ' Angle' in name or ' U' in name
              or name in ('Branch Count', 'Follow Tangent') for name in sockets), list(sockets))
        deps = native_evidence(probe.original, sources + [host])
        check('native_live_source_graph', deps['passed'], deps)
        base, state = authored('demo')
        # Optional curve Radius multipliers are isolated in their own test.
        cap = radius_evidence(probe, rows, base, dict(state, **{'Use Curve Radius': False}))
        check('demo_recursive_parent_radius', cap['passed'], cap)
        mesh, _ = take('demo-surface', mesh=True)
        sweep = taper_evidence(mesh, base, [{'id': i} for i in axis_points(base)], 32)
        check('demo_actual_world_circular_rings', sweep['passed'], sweep)
        repeat, _ = take('deterministic-repeat', mesh=True)
        check('deterministic_repeat', np.array_equal(mesh['co'], repeat['co']))

        for row, source in zip(rows, sources):
            if source is None:
                continue
            with curve_copy(source) as data:
                spline = next(s for s in data.splines if not s.use_cyclic_u)
                points = spline.bezier_points if spline.type == 'BEZIER' else spline.points
                points[min(1, len(points) - 1)].co.x += .36
                update(source)
                changed, _ = authored('layer%d-point-edit' % row['layer'])
                check('layer%d-point-edit-is-live' % row['layer'], not np.array_equal(base['co'], changed['co']))
            if source.data.splines[0].type == 'BEZIER':
                with curve_copy(source) as data:
                    point = data.splines[0].bezier_points[0]
                    point.handle_right_type = 'FREE'
                    point.handle_right += Vector((.42, .18, .11))
                    update(source)
                    changed, _ = authored('layer%d-handle-edit' % row['layer'])
                    check('layer%d-handle-edit-is-live' % row['layer'], not np.array_equal(base['co'], changed['co']))

        with fixture_objects(scene) as (fixtures, parent):
            fixture_state = {row['source']: obj for row, obj in zip(rows, fixtures)}
            fixture_state.update({row['radius']: v for row, v in zip(rows, (.18, .8, .6))})
            fixture_state['Use Curve Radius'] = False
            normal, state = authored('multispline-poly-fixture', fixture_state)
            cap = radius_evidence(probe, rows, normal, state)
            check('fixture_three_layer_recursive_caps', cap['passed'], cap)
            for omitted in range(3):
                change = dict(fixture_state, **{rows[omitted]['source']: None})
                independent, state = authored('empty-layer%d' % omitted, change)
                cap = radius_evidence(probe, rows, independent, state)
                check('empty-layer%d_remaining_layers_independent' % omitted, cap['passed'], cap)
            empty, _ = take('all-layers-empty', {r['source']: None for r in rows})
            check('all_empty_no_implicit_template', len(empty['co']) == 0)

            # A nonuniformly transformed parent plus differently rotated child
            # introduces shear. World coordinates remain the authored coordinates;
            # global radius inputs remain physical world lengths.
            parent.location = (1.2, -.7, .6)
            parent.rotation_euler = (.18, -.25, .31)
            parent.scale = (1.6, .72, 1.25)
            for index, obj in enumerate(fixtures):
                obj.parent = parent
                obj.matrix_parent_inverse = Matrix.Identity(4)
                obj.location = (.3 * index, -.13 * index, .09 * index)
                obj.rotation_euler = (.12 * index, -.2 * index, .17 * index)
                obj.scale = (1. + .16 * index, .8 + .1 * index, 1.25 - .12 * index)
            with temporary_pose(host):
                host.parent = parent
                host.matrix_parent_inverse = Matrix.Identity(4)
                host.location = (-.8, .5, -.3)
                host.rotation_euler = (.26, -.37, .42)
                host.scale = (.65, 1.8, 1.15)
                update(parent, host, *fixtures)
                posed, state = authored('source-host-parent-nonuniform-TRS', fixture_state)
                posed_mesh, _ = take('world-circular-shear-fixture', fixture_state, mesh=True)
                sweep = taper_evidence(posed_mesh, posed, [{'id': i} for i in axis_points(posed)], 32)
                check('nonuniform_host_parent_actual_world_rings_circular', sweep['passed'], sweep)
                caps = radius_evidence(probe, rows, posed, state)
                check('nonuniform_TRS_world_parent_cap', caps['passed'], caps)
                # Host pose alone must never change any authored world centerline
                # or physical radius, even though local output coordinates change.
                host.location += Vector((.5, -.3, .2))
                host.rotation_euler.z += .27
                host.scale = (-1.3, .6, 1.9)
                update(host)
                repose, _ = authored('host-only-repose', fixture_state)
                error = float(np.max(np.linalg.norm(posed['co'] - repose['co'], axis=1)))
                check('host_transform_does_not_move_authored_world_tree', error < 3e-5, {'maximum_world_error': error})

            for count, radial in ((33, 16), (97, 24)):
                resolution = dict(fixture_state, **{'Longitudinal Samples': count, 'Radial Segments': radial})
                curve, state = authored('resample-%d-%d' % (count, radial), resolution)
                surface, _ = take('sweep-%d-%d' % (count, radial), resolution, mesh=True)
                sweep = taper_evidence(surface, curve, [{'id': i} for i in axis_points(curve)], radial)
                check('resolution-%d-%d-actual-rings' % (count, radial), sweep['passed'], sweep)
            for scale in (.5, 1.6):
                scaled_state = dict(fixture_state, **{'Radius Scale': scale})
                scaled, state = authored('global-radius-scale-' + str(scale), scaled_state)
                caps = radius_evidence(probe, rows, scaled, state)
                check('global_radius_scale_once.' + str(scale), caps['passed'], caps)
            with curve_copy(fixtures[0]) as data:
                for spline in data.splines:
                    for point in spline.points:
                        point.radius *= 1.5
                update(fixtures[0])
                off, _ = take('native-radius-off', fixture_state)
                on, _ = take('native-radius-on', dict(fixture_state, **{'Use Curve Radius': True}))
                off_axes, on_axes = axis_points(off), axis_points(on)
                off_radius = point_attrs(off, 'pgx_radius')[0]
                on_radius = point_attrs(on, 'pgx_radius')[0]
                ratio = on_radius[on_axes[rows[0]['offset']]['index']] / off_radius[off_axes[rows[0]['offset']]['index']]
                check('source_radius_optional_multiplier', np.allclose(ratio, 1.5, atol=3e-5), {'minimum_ratio': float(ratio.min()), 'maximum_ratio': float(ratio.max())})
    except Exception:
        check('probe_completed', False, traceback.format_exc())
    check('raw_source_coordinates_unchanged', all(curve_record(bpy.data.objects[name].data) == value for name, value in raw.items()))
    check('candidate_disk_unchanged', sha(candidate) == candidate_sha)
    result = {'schema': 'pcg-plants.handdrawn-world-independent-validation.v1',
              'candidate': str(candidate), 'candidate_sha256': candidate_sha,
              'reader_sha256': sha(SCRIPT), 'checks': checks,
              'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'failed': [c for c in checks if not c['passed']], 'probes': probe.records,
              'scope': 'Independent world-space curve, parent-cap and actual mesh behavior; no blend save'}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                 default=lambda value: value.item() if isinstance(value, np.generic) else str(value)), encoding='utf8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Independent handdrawn world checks failed')


if __name__ == '__main__':
    main()
