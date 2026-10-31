"""Independently inspect saved, deterministic Bezier/cone experiment geometry.

Run in a fresh background Blender with --disable-autoexec.  This reader imports
no experiment builder or evaluator, changes only disposable root-group copies,
never saves a blend, and refuses to replace an existing evidence report.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
import numpy as np

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[2]))
from pcg.core.rna import interface_sockets, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.validate_growth import Probe
from pcg_plants.validate_reverse import sha

EXPERIMENT = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE_COPY = EXPERIMENT / 'sources/session-copy.blend'
SOURCE_SHA = '1c0d9d8b9766c1bcf8a11b4e2195589bf808455c610db50a8158b62a37122a70'
FLOWER = Path('D:/Blender/程序化案例/PCGFlower.blend')
FLOWER_SHA = '533864e8a7ccfa5d11ffc10948b89aa41396a01d54983881632eb19d95cea8fb'
EXPECTED_KEYS = {'Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B'}
BASE = {'Curve Mode': 'Bezier 3 Controls', 'Radius Mode': 'Linear Taper',
        'Longitudinal Samples': 65, 'Radial Segments': 32,
        'Wood Subdivision': 0, 'Root Start Offset': [0., 0., 0.],
        'Middle Control Offset': [0., 0., 0.], 'Root End Offset': [0., 0., 0.],
        'Radius Scale': 1., 'Debug View': 'Surface'}


class ExperimentProbe(Probe):
    """Keep material ID inputs live while the parent reader serializes evidence."""
    def __init__(self, obj, modifier):
        super().__init__(obj, modifier=modifier)
        collections = {'NodeSocketMaterial': bpy.data.materials, 'NodeSocketObject': bpy.data.objects,
                       'NodeSocketCollection': bpy.data.collections, 'NodeSocketImage': bpy.data.images}
        for name, socket in interface_sockets(self.original).items():
            value = self.defaults[name]
            if socket.socket_type in collections and isinstance(value, dict):
                self.defaults[name] = collections[socket.socket_type][value['datablock']]


def point_attrs(record, *names):
    """Reject a missing or wrong-domain attribute instead of silently aligning it."""
    count = len(record['co'])
    result = []
    for name in names:
        summary = record['public']['attributes'].get(name, {})
        values = record['attrs'].get(name)
        if summary.get('domain') != 'POINT' or values is None or len(values) != count:
            raise ValueError('Missing point-domain ' + name)
        result.append(values)
    return result


def axis_points(record, controls=False):
    identity, order = point_attrs(record, 'pgx_axis',
                                  'pgx_control_index' if controls else 'pgx_u')
    result = {}
    for axis in sorted(set(map(int, identity))):
        index = np.flatnonzero(identity == axis)
        index = index[np.argsort(order[index], kind='stable')]
        result[axis] = {'index': index, 'co': record['co'][index].astype(float),
                        'u': order[index].astype(float)}
    return result


def finite(record):
    return len(record['co']) > 0 and record['public']['coordinates_finite'] and all(
        row['finite'] for row in record['public']['attributes'].values())


def triangle_areas(record):
    p = record['co'][record['triangles']].astype(float)
    return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2.


def arc_point(points, fraction):
    """Interpolate the *observed* parent polygon by normalized physical length."""
    distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    if distance[-1] <= 0:
        return points[0].copy()
    target = float(np.clip(fraction, 0., 1.)) * distance[-1]
    index = min(len(points) - 2, max(0, int(np.searchsorted(distance, target, side='right') - 1)))
    span = distance[index + 1] - distance[index]
    factor = 0. if span == 0 else (target - distance[index]) / span
    return points[index] * (1. - factor) + points[index + 1] * factor


def attachment_evidence(skeleton, axes):
    points = axis_points(skeleton)
    rows = []
    for axis in axes:
        identity, parent = int(axis['id']), int(axis['parent'])
        if parent < 0:
            continue
        own, host = points[identity]['co'], points[parent]['co']
        expected = arc_point(host, axis['parent_u'])
        # Native Sample Curve operates on the pre-resample curve. The reader
        # only sees its 65-point output; its chord interpolation is approximate.
        largest_segment = float(np.linalg.norm(np.diff(host, axis=0), axis=1).max())
        rows.append({'axis': identity, 'parent': parent, 'parent_u': axis['parent_u'],
                     'gap': float(np.linalg.norm(own[0] - expected)),
                     'parent_maximum_segment': largest_segment,
                     'tolerance': max(2e-5, largest_segment * .025)})
    return {'rows': rows, 'maximum_gap': max((v['gap'] for v in rows), default=0.),
            'passed': all(v['gap'] <= v['tolerance'] for v in rows),
            'scope': 'Child starts vs observed parent arc-length interpolation; finite discretization tolerance'}


def bezier_distances(points, controls):
    """Exact quadratic closest point via independent cubic stationary roots.

    Skeleton samples are arc-length resampled. Their pgx_u is deliberately not
    substituted for the Bezier parameter t.
    """
    start, middle, end = controls
    aa, bb = start - 2. * middle + end, 2. * (middle - start)
    errors, fitted = [], []
    for point in points:
        cc = start - point
        polynomial = [2. * np.dot(aa, aa), 3. * np.dot(aa, bb),
                      np.dot(bb, bb) + 2. * np.dot(aa, cc), np.dot(bb, cc)]
        while len(polynomial) > 1 and abs(polynomial[0]) < 1e-14:
            polynomial.pop(0)
        roots = np.roots(polynomial) if len(polynomial) > 1 else []
        candidates = [0., 1.] + [float(t.real) for t in roots
                               if abs(t.imag) < 1e-8 and 0. <= t.real <= 1.]
        distances = [np.linalg.norm(aa * t * t + bb * t + cc) for t in candidates]
        which = int(np.argmin(distances))
        errors.append(float(distances[which]))
        fitted.append(candidates[which])
    return errors, fitted


def curve_evidence(skeleton, controls, axes, samples, mode):
    curves, control = axis_points(skeleton), axis_points(controls, controls=True)
    expected = {int(row['id']) for row in axes}
    scale = max(1., float(np.ptp(skeleton['co'], axis=0).max()))
    rows = []
    for identity in sorted(expected):
        p, c = curves[identity], control[identity]
        detail = {'axis': identity, 'sample_count': len(p['co']),
                  'control_indices': c['u'].tolist(),
                  'u_start': float(p['u'][0]), 'u_end': float(p['u'][-1]),
                  'u_strictly_increasing': bool(np.all(np.diff(p['u']) > 0.))}
        if mode == 'Bezier 3 Controls':
            errors, fitted = bezier_distances(p['co'], c['co'])
            detail.update(maximum_curve_error=max(errors),
                          fitted_t_monotone=bool(np.all(np.diff(fitted) >= -1e-5)))
        elif mode == 'Straight':
            direction = p['co'][-1] - p['co'][0]
            length = max(float(np.linalg.norm(direction)), 1e-12)
            detail['maximum_curve_error'] = float(np.linalg.norm(
                np.cross(p['co'] - p['co'][0], direction), axis=1).max() / length)
        rows.append(detail)
    counts_ok = set(curves) == expected and set(control) == expected and all(
        v['sample_count'] == samples and v['control_indices'] == [0., 1., 2.]
        and abs(v['u_start']) < 1e-6 and abs(v['u_end'] - 1.) < 1e-6
        and v['u_strictly_increasing'] for v in rows)
    shape_ok = all(v.get('maximum_curve_error', 0.) <= 1e-3 * scale
                   and v.get('fitted_t_monotone', True) for v in rows)
    return {'expected_axes': sorted(expected), 'observed_axes': sorted(curves),
            'tolerance': 1e-3 * scale, 'rows': rows,
            'passed': counts_ok and shape_ok}


def taper_evidence(surface, skeleton, axes, radial, radius_scale):
    identities, uu, rr = point_attrs(surface, 'pgx_axis', 'pgx_u', 'pgx_radius')
    observed = axis_points(skeleton)
    scale = max(1., float(np.ptp(skeleton['co'], axis=0).max()))
    tolerance, rows = 3e-5 * scale, []
    for axis in axes:
        identity = int(axis['id'])
        indices = np.flatnonzero(identities == identity)
        if not len(indices):
            rows.append({'axis': identity, 'missing': True})
            continue
        # The same float32 sample factor is copied to every member of a ring.
        factors = np.unique(uu[indices])
        center_error, radius_error, profile_error, count_error = [], [], [], []
        for factor in factors:
            ring = indices[uu[indices] == factor]
            center = surface['co'][ring].astype(float).mean(axis=0)
            target_index = int(np.argmin(np.abs(observed[identity]['u'] - factor)))
            target = observed[identity]['co'][target_index]
            actual_radius = np.linalg.norm(surface['co'][ring] - center, axis=1)
            expected_radius = (float(axis['root_radius']) * (1. - factor)
                               + float(axis['tip_radius']) * factor) * radius_scale
            center_error.append(float(np.linalg.norm(center - target)))
            radius_error.append(float(np.max(np.abs(actual_radius - rr[ring]))))
            profile_error.append(float(np.max(np.abs(rr[ring] - expected_radius))))
            if len(ring) != radial:
                count_error.append({'u': float(factor), 'vertices': len(ring)})
        rows.append({'axis': identity, 'rings': len(factors),
                     'skeleton_samples': len(observed[identity]['co']),
                     'incorrect_ring_counts': count_error,
                     'maximum_center_error': max(center_error),
                     'maximum_radius_error': max(radius_error),
                     'maximum_linear_profile_error': max(profile_error)})
    ok = all(not row.get('missing') and row['rings'] == row['skeleton_samples']
             and not row['incorrect_ring_counts'] and all(row[key] <= tolerance for key in (
                 'maximum_center_error', 'maximum_radius_error', 'maximum_linear_profile_error'))
             for row in rows)
    return {'tolerance': tolerance, 'rows': rows, 'passed': ok,
            'scope': 'Ring centroids and measured radii, with independent endpoint-linear taper expectation'}


def saved_controls_evidence(controls, axes):
    observed, rows = axis_points(controls, controls=True), []
    for axis in axes:
        actual = observed[int(axis['id'])]['co']
        expected = np.asarray(axis['controls'], dtype=float)
        if int(axis['parent']) < 0:
            expected += np.asarray(axis['source_origin'], dtype=float)
            error = float(np.linalg.norm(actual - expected, axis=1).max())
            scope = 'Root controls plus saved source origin'
        else:
            actual_distance = np.linalg.norm(actual[:, None] - actual[None, :], axis=2)
            expected_distance = np.linalg.norm(expected[:, None] - expected[None, :], axis=2)
            error = float(np.abs(actual_distance - expected_distance).max())
            scope = 'Three source-local controls retain all distances under native rigid attachment'
        rows.append({'axis': int(axis['id']), 'maximum_error': error, 'scope': scope})
    tolerance = max(1., float(np.ptp(controls['co'], axis=0).max())) * 2e-5
    return {'rows': rows, 'tolerance': tolerance,
            'passed': all(row['maximum_error'] <= tolerance for row in rows)}


def dependency_evidence(tree, obj):
    """Walk only nodes linked to outputs; old unused reference groups are outside scope."""
    pending, visited, nodes, groups = [tree], set(), [], []
    while pending:
        group = pending.pop()
        if group.as_pointer() in visited:
            continue
        visited.add(group.as_pointer())
        groups.append(group)
        upstream = [node for node in group.nodes if node.type == 'GROUP_OUTPUT']
        seen_nodes = set()
        while upstream:
            node = upstream.pop()
            if node.as_pointer() in seen_nodes:
                continue
            seen_nodes.add(node.as_pointer())
            nodes.append((group, node))
            if node.type == 'GROUP' and node.node_tree:
                pending.append(node.node_tree)
            upstream.extend(link.from_node for socket in node.inputs for link in socket.links)
    bad = [{'group': g.name, 'node': n.name, 'type': n.bl_idname} for g, n in nodes
           if n.bl_idname == 'FunctionNodeRandomValue' or 'Noise' in n.bl_idname]
    drivers = []
    for block in [obj, obj.data, *groups]:
        animation = getattr(block, 'animation_data', None)
        for curve in animation.drivers if animation else []:
            drivers.append({'block': block.name, 'path': curve.data_path,
                            'type': curve.driver.type, 'expression': curve.driver.expression})
    return {'groups': [g.name for g in groups], 'nodes': len(nodes),
            'random_or_noise_nodes': bad, 'drivers': drivers,
            'passed': not bad and not drivers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--safety-snapshot', default=str(EXPERIMENT / 'reports/session-snapshot.json'))
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate in background with --disable-autoexec required')
    report = (ROOT / args.report).resolve()
    if report.exists() or not report.is_relative_to(EXPERIMENT / 'reports'):
        raise ValueError('Fresh report within independent experiment required')
    candidate, candidate_sha = Path(bpy.data.filepath).resolve(), sha(bpy.data.filepath)
    if not candidate.is_relative_to(EXPERIMENT) or candidate == SOURCE_COPY:
        raise ValueError('New experiment candidate required')
    safety = json.loads(Path(args.safety_snapshot).read_text(encoding='utf-8-sig'))
    protected = {str(Path(safety['source'])): safety['source_sha256'],
                 str(SOURCE_COPY): SOURCE_SHA, str(FLOWER): FLOWER_SHA}
    checks, evidence, probes = [], {}, {}
    started = time.perf_counter()
    def check(name, value, detail=None):
        checks.append({'name': name, 'passed': bool(value), 'evidence': detail})
    for path, expected in protected.items():
        check('protected_before.' + Path(path).name, Path(path).is_file() and sha(path) == expected,
              {'path': path, 'expected_sha256': expected})
    old_smooth = None
    if SOURCE_COPY.is_file() and sha(SOURCE_COPY) == SOURCE_SHA:
        bpy.ops.wm.open_mainfile(filepath=str(SOURCE_COPY))
        registry_text = bpy.data.texts.get('PGR_Registry.json')
        if registry_text:
            registry = json.loads(registry_text.as_string())
            name = registry.get('smooth_group')
            if name in bpy.data.node_groups:
                old_smooth = name, tree_signature(bpy.data.node_groups[name])
    bpy.ops.wm.open_mainfile(filepath=str(candidate))
    meta = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    check('metadata_schema', meta['schema'] == 'pcg-plants.bezier-cone-experiment.v1')
    check('four_source_recipes', set(meta['recipes']) == EXPECTED_KEYS, sorted(meta['recipes']))
    if old_smooth:
        name, signature = old_smooth
        check('personal_smooth_normal_preserved', name in bpy.data.node_groups
              and tree_signature(bpy.data.node_groups[name]) == signature)
    else:
        check('personal_smooth_normal_preserved', False, 'Source smooth group could not be read')
    recipes = list(meta['recipes'].items())
    for key, recipe in recipes:
        try:
            scene = bpy.data.scenes[recipe['scene']]
            bpy.context.window.scene = scene
            obj = bpy.data.objects[recipe['live_object']]
            modifier = next(m for m in obj.modifiers if m.type == 'NODES'
                            and m.node_group and m.node_group.name == recipe['root_group'])
            probe = ExperimentProbe(obj, modifier=modifier.name)
            probes[key] = probe
            check(key + '.saved_scene_object', obj.name in scene.objects)
            check(key + '.input_contract', set(BASE).issubset(interface_sockets(probe.original)),
                  parameters(modifier))
            check(key + '.outputs', {'Geometry', 'Skeleton Curves', 'Control Points'}.issubset(
                interface_sockets(probe.original, direction='OUTPUT')))
            dependency = dependency_evidence(probe.original, obj)
            check(key + '.native_deterministic_dependencies', dependency['passed'], dependency)
            axes = recipe['axes']
            check(key + '.saved_three_controls', all(len(axis['controls']) == 3 and all(
                len(point) == 3 and np.isfinite(point).all() for point in axis['controls']) for axis in axes))
            check(key + '.axis_relationships', len({int(a['id']) for a in axes}) == len(axes)
                  and all(int(a['parent']) < 0 or int(a['parent']) in {int(v['id']) for v in axes} for a in axes))
            compare = bpy.data.scenes.get(recipe['comparison_scene'])
            comparisons = recipe['comparison']
            comparison_ok = compare is not None and len(comparisons) == 4 and compare.camera is not None
            for row in comparisons:
                comparison_ok = comparison_ok and row['object'] in compare.objects
                if row['kind'] == 'native-experiment':
                    comparison_object = bpy.data.objects[row['object']]
                    comparison_modifier = next(m for m in comparison_object.modifiers if m.type == 'NODES')
                    values = parameters(comparison_modifier)
                    comparison_ok = comparison_ok and values['Curve Mode'] == row['curve_mode'] and values['Radius Mode'] == row['radius_mode']
            check(key + '.saved_four_column_comparison', comparison_ok)
            skeleton = probe.take('default', 'Skeleton Curves', BASE)
            controls = probe.take('default', 'Control Points', BASE)
            surface = probe.take('default', 'Geometry', BASE)
            check(key + '.default_finite', all(finite(r) for r in (skeleton, controls, surface)))
            shape = curve_evidence(skeleton, controls, axes, 65, BASE['Curve Mode'])
            check(key + '.three_control_quadratic', shape['passed'], shape)
            saved = saved_controls_evidence(controls, axes)
            check(key + '.controls_match_saved_inputs', saved['passed'], saved)
            attached = attachment_evidence(skeleton, axes)
            check(key + '.children_attached', attached['passed'], attached)
            taper = taper_evidence(surface, skeleton, axes, 32, 1.)
            check(key + '.circular_linear_taper', taper['passed'], taper)
            repeat = probe.take('repeat', 'Geometry', BASE)
            check(key + '.repeat_exact', repeat['public']['geometry_sha256'] == surface['public']['geometry_sha256']
                  and repeat['public']['attributes'] == surface['public']['attributes'])
            debug_skeleton = probe.take('debug-skeleton', 'Geometry', dict(BASE, **{'Debug View': 'Skeleton'}))
            debug_controls = probe.take('debug-controls', 'Geometry', dict(BASE, **{'Debug View': 'Controls'}))
            check(key + '.separate_debug_modes', debug_skeleton['public']['geometry_sha256'] == skeleton['public']['geometry_sha256']
                  and finite(debug_controls) and len(debug_controls['co']) > len(controls['co']),
                  {'skeleton_vertices': len(debug_skeleton['co']), 'visible_control_geometry_vertices': len(debug_controls['co'])})
            for mode in ('Measured Polyline', 'Straight'):
                state = dict(BASE, **{'Curve Mode': mode, 'Radius Mode': 'Measured' if mode == 'Measured Polyline' else 'Linear Taper'})
                alternate = probe.take(mode, 'Skeleton Curves', state)
                mesh = probe.take(mode, 'Geometry', state)
                check(key + '.' + mode + '.finite', finite(alternate) and finite(mesh))
                attached = attachment_evidence(alternate, axes)
                check(key + '.' + mode + '.attached', attached['passed'], attached)
                if mode == 'Straight':
                    shape = curve_evidence(alternate, controls, axes, 65, mode)
                    check(key + '.straight_collinear', shape['passed'], shape)
            state = dict(BASE, **{'Longitudinal Samples': 33, 'Radial Segments': 16})
            low_curve = probe.take('lower-resolution', 'Skeleton Curves', state)
            low_surface = probe.take('lower-resolution', 'Geometry', state)
            shape = curve_evidence(low_curve, controls, axes, 33, BASE['Curve Mode'])
            taper = taper_evidence(low_surface, low_curve, axes, 16, 1.)
            check(key + '.editable_resolution', shape['passed'] and taper['passed'], {'curve': shape, 'surface': taper})
            subdivided = probe.take('subdivision', 'Geometry', dict(BASE, **{'Wood Subdivision': 1}))
            check(key + '.subdivision', finite(subdivided) and subdivided['public']['polygons'] > surface['public']['polygons'],
                  {'before': surface['public']['polygons'], 'after': subdivided['public']['polygons']})
            scale_mesh = probe.take('radius-scale', 'Geometry', dict(BASE, **{'Radius Scale': 1.4}))
            scaled = taper_evidence(scale_mesh, skeleton, axes, 32, 1.4)
            check(key + '.radius_scale_once', scaled['passed'], scaled)
            height = max(1., float(np.ptp(skeleton['co'][:, 2])))
            state = dict(BASE, **{'Middle Control Offset': [height * .06, -height * .025, 0.]})
            moved = probe.take('middle-offset', 'Skeleton Curves', state)
            moved_controls = probe.take('middle-offset', 'Control Points', state)
            shape = curve_evidence(moved, moved_controls, axes, 65, BASE['Curve Mode'])
            attached = attachment_evidence(moved, axes)
            own_id = point_attrs(skeleton, 'pgx_axis')[0]
            child_ids = {int(a['id']) for a in axes if int(a['parent']) >= 0}
            child_mask = np.isin(own_id, list(child_ids))
            motion = float(np.linalg.norm(moved['co'][child_mask] - skeleton['co'][child_mask], axis=1).max()) if np.any(child_mask) else None
            check(key + '.control_offsets_propagate', shape['passed'] and attached['passed']
                  and (motion is None or motion > height * 1e-5),
                  {'curves': shape, 'attachments': attached, 'maximum_child_motion': motion})
            evidence[key] = {'default_surface': surface['public'], 'default_skeleton': skeleton['public'],
                             'default_controls': controls['public']}
            print('QA_COMPLETE ' + key, flush=True)
        except Exception:
            check(key + '.probe_completed', False, traceback.format_exc())
            print('QA_FAILED ' + key, flush=True)
    try:
        bench = meta['bench']
        bpy.context.window.scene = bpy.data.scenes[bench['scene']]
        check('Benchmark.saved_four_objects', len(bench['objects']) == 4 and all(
            name in bpy.context.scene.objects for name in bench['objects']))
        obj = bpy.data.objects[bench['objects'][0]]
        modifier = next(m for m in obj.modifiers if m.type == 'NODES' and m.node_group.name == bench['group'])
        probe = ExperimentProbe(obj, modifier.name)
        probes['Benchmark'] = probe
        dependency = dependency_evidence(probe.original, obj)
        check('Benchmark.native_deterministic_dependencies', dependency['passed'], dependency)
        controls = bench['controls']
        baseline = dict(controls, **{'Longitudinal Samples': 65, 'Radial Segments': 32, 'Wood Subdivision': 0})
        signatures = {}
        for straight in (True, False):
            state = dict(baseline, Straight=straight)
            skeleton = probe.take('straight' if straight else 'bezier', 'Skeleton Curves', state)
            surface = probe.take('straight' if straight else 'bezier', 'Geometry', state)
            points = axis_points(skeleton)
            check('Benchmark.single_axis.' + str(straight), len(points) == 1 and len(next(iter(points.values()))['co']) == 65)
            identity = next(iter(points))
            axes = [{'id': identity, 'root_radius': controls['Root Radius'], 'tip_radius': controls['Tip Radius']}]
            taper = taper_evidence(surface, skeleton, axes, 32, 1.)
            check('Benchmark.circular_taper.' + str(straight), taper['passed'], taper)
            areas = triangle_areas(surface)
            check('Benchmark.finite_positive_faces.' + str(straight), finite(surface) and len(areas) > 0 and bool(np.all(areas > 1e-12)),
                  {'minimum_triangle_area': float(areas.min()) if len(areas) else None})
            c = np.asarray([controls['Start'], controls['Middle'], controls['End']], dtype=float)
            if straight:
                direction = c[2] - c[0]
                errors = np.linalg.norm(np.cross(skeleton['co'] - c[0], direction), axis=1) / np.linalg.norm(direction)
            else:
                errors, _ = bezier_distances(skeleton['co'], c)
            check('Benchmark.curve_shape.' + str(straight), max(errors) < 1e-3,
                  {'maximum_error': float(max(errors))})
            subdivided = probe.take('subdivision-' + str(straight), 'Geometry', dict(state, **{'Wood Subdivision': 1}))
            check('Benchmark.subdivision.' + str(straight), finite(subdivided) and subdivided['public']['polygons'] > surface['public']['polygons'],
                  {'before': surface['public']['polygons'], 'after': subdivided['public']['polygons']})
            signatures[str(straight)] = surface['public']['geometry_sha256']
        check('Benchmark.straight_and_bezier_differ', signatures['True'] != signatures['False'])
        print('QA_COMPLETE Benchmark', flush=True)
    except Exception:
        check('Benchmark.probe_completed', False, traceback.format_exc())
    for path, expected in protected.items():
        check('protected_after.' + Path(path).name, Path(path).is_file() and sha(path) == expected)
    check('candidate_unmodified_on_disk', sha(candidate) == candidate_sha)
    result = {'schema': 'pcg-plants.bezier-cone-independent-validation.v1',
              'candidate': str(candidate), 'candidate_sha256': candidate_sha,
              'reader': str(SCRIPT.relative_to(ROOT)), 'reader_sha256': sha(SCRIPT),
              'scope': 'Finite independent geometry, dependency and persistence checks; visual acceptance separate',
              'checks': checks, 'passed': sum(row['passed'] for row in checks),
              'total': len(checks), 'failed': [row for row in checks if not row['passed']],
              'evidence': evidence, 'probes': {key: probe.records for key, probe in probes.items()},
              'seconds': time.perf_counter() - started}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}, ensure_ascii=False), flush=True)
    if result['failed']:
        raise RuntimeError('Independent experiment checks failed; inspect the fresh report')


if __name__ == '__main__':
    main()
