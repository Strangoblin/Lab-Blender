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
V2 = EXPERIMENT / 'recovery/PCG-Bezier-Cone-Experiment-v2.blend'
V2_SHA = '6f5c96a500b74962d2dda7506643f7a5301407be762fcc16cdf20f83fce85a75'
ACCEPTED = EXPERIMENT / 'sources/accepted-experiment-session-20261024.blend'
ACCEPTED_SHA = 'b30797928c18cf2415296e1d2a97d221a675d33140881e02cd3b1bc2893ca1c6'
BASE = {'Curve Mode': 'Bezier 4 Controls', 'Radius Mode': 'Linear Taper',
        'Longitudinal Samples': 65, 'Radial Segments': 32,
        'Wood Subdivision': 0, 'Root Start Offset': [0., 0., 0.],
        'Control 1 Offset': [0., 0., 0.], 'Control 2 Offset': [0., 0., 0.],
        'Root End Offset': [0., 0., 0.], 'S Bend': .08,
        'Branch Radius Limit': .8, 'Radius Scale': 1., 'Debug View': 'Surface'}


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


def arc_value(points, values, fraction):
    distances = np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    if distances[-1] <= 0.:
        return float(values[0])
    return float(np.interp(float(np.clip(fraction, 0., 1.)) * distances[-1], distances, values))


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
    """Cubic closest point via independently derived quintic stationary roots.

    Skeleton samples are arc-length resampled. Their pgx_u is deliberately not
    substituted for the Bezier parameter t.
    """
    start, one, two, end = controls
    aa = -start + 3. * one - 3. * two + end
    bb = 3. * start - 6. * one + 3. * two
    cc = 3. * (one - start)
    errors, fitted = [], []
    for point in points:
        dd = start - point
        polynomial = [3. * np.dot(aa, aa), 5. * np.dot(aa, bb),
                      4. * np.dot(aa, cc) + 2. * np.dot(bb, bb),
                      3. * np.dot(aa, dd) + 3. * np.dot(bb, cc),
                      2. * np.dot(bb, dd) + np.dot(cc, cc), np.dot(cc, dd)]
        magnitude = max(map(abs, polynomial), default=0.)
        while len(polynomial) > 1 and abs(polynomial[0]) <= max(1e-18, magnitude * 1e-14):
            polynomial.pop(0)
        roots = np.roots(polynomial) if len(polynomial) > 1 else []
        candidates = [0., 1.] + [float(t.real) for t in roots
                               if abs(t.imag) < 1e-8 and 0. <= t.real <= 1.]
        distances = [np.linalg.norm(aa * t * t * t + bb * t * t + cc * t + dd) for t in candidates]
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
        if mode == 'Bezier 4 Controls':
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
        v['sample_count'] == samples and v['control_indices'] == [0., 1., 2., 3.]
        and abs(v['u_start']) < 1e-6 and abs(v['u_end'] - 1.) < 1e-6
        and v['u_strictly_increasing'] for v in rows)
    shape_ok = all(v.get('maximum_curve_error', 0.) <= 1e-3 * scale
                   and v.get('fitted_t_monotone', True) for v in rows)
    return {'expected_axes': sorted(expected), 'observed_axes': sorted(curves),
            'tolerance': 1e-3 * scale, 'rows': rows,
            'passed': counts_ok and shape_ok}


def taper_evidence(surface, skeleton, axes, radial):
    identities, uu, rr = point_attrs(surface, 'pgx_axis', 'pgx_u', 'pgx_radius')
    skeleton_radius = point_attrs(skeleton, 'pgx_radius')[0]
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
            expected_radius = skeleton_radius[observed[identity]['index'][target_index]]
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
                     'maximum_skeleton_radius_error': max(profile_error)})
    ok = all(not row.get('missing') and row['rings'] == row['skeleton_samples']
             and not row['incorrect_ring_counts'] and all(row[key] <= tolerance for key in (
                 'maximum_center_error', 'maximum_radius_error', 'maximum_skeleton_radius_error'))
             for row in rows)
    return {'tolerance': tolerance, 'rows': rows, 'passed': ok,
            'scope': 'Actual circular ring centroids/radii vs the final parent-limited skeleton radius'}


def saved_controls_evidence(controls, axes, s_bend):
    observed, rows = axis_points(controls, controls=True), []
    for axis in axes:
        actual = observed[int(axis['id'])]['co']
        expected = np.asarray(axis['controls'], dtype=float)
        direction = np.asarray(axis['s_direction'], dtype=float)
        direction /= max(float(np.linalg.norm(direction)), 1e-12)
        amplitude = s_bend * float(np.linalg.norm(expected[-1] - expected[0]))
        expected[1] += direction * amplitude
        expected[2] -= direction * amplitude
        if int(axis['parent']) < 0:
            expected += np.asarray(axis['source_origin'], dtype=float)
            error = float(np.linalg.norm(actual - expected, axis=1).max())
            scope = 'Root controls plus saved source origin'
        else:
            actual_distance = np.linalg.norm(actual[:, None] - actual[None, :], axis=2)
            expected_distance = np.linalg.norm(expected[:, None] - expected[None, :], axis=2)
            error = float(np.abs(actual_distance - expected_distance).max())
            scope = 'Four source-local controls including S offsets retain distances under native rigid attachment'
        rows.append({'axis': int(axis['id']), 'maximum_error': error, 'scope': scope})
    tolerance = max(1., float(np.ptp(controls['co'], axis=0).max())) * 2e-5
    return {'rows': rows, 'tolerance': tolerance,
            'passed': all(row['maximum_error'] <= tolerance for row in rows)}


def source_requested_radii(axis, fractions, radius_mode, radius_scale):
    """Read actual saved POLY points rather than an engine radius evaluator."""
    obj = bpy.data.objects[axis['source_object']]
    splines = obj.data.splines
    if len(splines) != 1 or splines[0].type != 'POLY':
        raise ValueError('Expected one saved source POLY spline: ' + obj.name)
    points = np.asarray([tuple(point.co[:3]) for point in splines[0].points], dtype=float)
    radius = np.asarray([point.radius for point in splines[0].points], dtype=float)
    if radius_mode == 'Measured':
        lengths = np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
        requested = np.interp(fractions * lengths[-1], lengths, radius)
    else:
        # These are request parameters. Final child radii are read from geometry,
        # never assumed equal to these source endpoint values.
        requested = float(axis['root_radius']) * (1. - fractions) + float(axis['tip_radius']) * fractions
    return np.maximum(requested, .0001) * radius_scale


def hierarchy_radius_evidence(skeleton, recipe, state):
    curves = axis_points(skeleton)
    final_radius = point_attrs(skeleton, 'pgx_radius')[0].astype(float)
    rows = []
    for axis in recipe['axes']:
        identity, parent = int(axis['id']), int(axis['parent'])
        own = curves[identity]
        actual = final_radius[own['index']]
        requested = source_requested_radii(axis, own['u'], state['Radius Mode'], state['Radius Scale'])
        ratio = actual / requested
        parent_radius = None
        strict = True
        if parent >= 0:
            host = curves[parent]
            parent_radius = arc_value(host['co'], final_radius[host['index']], axis['parent_u'])
            # Strict inequality has no additive epsilon: equality is a failure.
            strict = bool(float(actual[0]) < parent_radius)
            maximum_root = parent_radius * float(np.clip(state['Branch Radius Limit'], .05, .95))
            root_expected = min(float(requested[0]), maximum_root)
            limit_ok = float(actual[0]) <= maximum_root + max(2e-8, parent_radius * 2e-5)
        else:
            root_expected = float(requested[0])
            limit_ok = True
        tolerance = max(2e-8, root_expected * 3e-5)
        expected_ratio = root_expected / float(requested[0])
        uniform_error = float(np.max(np.abs(ratio - expected_ratio)))
        rows.append({'axis': identity, 'parent': parent, 'parent_u': axis['parent_u'],
                     'parent_actual_radius': parent_radius, 'child_actual_root_radius': float(actual[0]),
                     'requested_root_radius': float(requested[0]),
                     'expected_root_radius_from_contract': root_expected,
                     'root_radius_error': abs(float(actual[0]) - root_expected),
                     'root_radius_tolerance': tolerance,
                     'minimum_profile_radius': float(actual.min()),
                     'maximum_profile_ratio': float(ratio.max()),
                     'maximum_uniform_scale_error': uniform_error,
                     'strictly_smaller_than_parent': strict, 'within_parent_limit': limit_ok,
                     'profile_uniformly_scaled': uniform_error <= 2e-4,
                     'request_not_enlarged': bool(np.all(actual <= requested * (1. + 3e-5) + 2e-8))})
    child_rows = [row for row in rows if row['parent'] >= 0]
    return {'state': state, 'axes': len(rows), 'non_root_axes': len(child_rows), 'rows': rows,
            'strict_violation_count': sum(not row['strictly_smaller_than_parent'] for row in child_rows),
            'limited_axes': sum(row['expected_root_radius_from_contract'] < row['requested_root_radius'] for row in rows),
            'passed': bool(child_rows) and all(row['strictly_smaller_than_parent'] and row['within_parent_limit']
                and row['profile_uniformly_scaled'] and row['request_not_enlarged']
                and row['minimum_profile_radius'] > 0. and row['root_radius_error'] <= row['root_radius_tolerance']
                for row in rows),
            'scope': 'Final parent radius sampled along observed physical arc; strict child inequality plus independent source-profile uniform scale'}


def ring_radius_scale_evidence(reference, scaled, factor):
    values = []
    for record in (reference, scaled):
        axes, fractions = point_attrs(record, 'pgx_axis', 'pgx_u')
        current = {}
        for identity in set(map(int, axes)):
            for u in np.unique(fractions[axes == identity]):
                points = record['co'][(axes == identity) & (fractions == u)].astype(float)
                current[(identity, float(u))] = float(np.linalg.norm(points - points.mean(axis=0), axis=1).mean())
        values.append(current)
    aa, bb = values
    comparable = set(aa) == set(bb)
    errors = [abs(bb[key] - aa[key] * factor) for key in aa] if comparable else []
    relative = [abs(bb[key] / aa[key] - factor) for key in aa if aa[key] > 1e-8] if comparable else []
    coordinate_scale = max(1., float(np.abs(reference['co']).max()), float(np.abs(scaled['co']).max()))
    # Rings are measured after float32 positions, whose absolute quantization
    # can dominate the relative error of the smallest twig tips.
    coordinate_tolerance = float(coordinate_scale * np.finfo(np.float32).eps * 4.)
    within_precision = comparable and all(abs(bb[key] - aa[key] * factor)
        <= coordinate_tolerance + aa[key] * 2e-5 for key in aa)
    return {'rings': len(aa), 'comparable': comparable,
            'maximum_absolute_error': max(errors, default=None),
            'maximum_ratio_error': max(relative, default=None),
            'float32_coordinate_tolerance': coordinate_tolerance,
            'passed': within_precision and bool(errors),
            'scope': 'Measured circular geometry radii scale once; ignores engine diagnostic scale attributes'}


def inflection_evidence(controls):
    p = np.asarray(controls, dtype=float)
    start, one, two, end = p
    aa = -start + 3. * one - 3. * two + end
    bb = 3. * start - 6. * one + 3. * two
    cc = 3. * (one - start)
    normal = np.cross(end - start, one - start)
    magnitude = float(np.linalg.norm(normal))
    if magnitude < 1e-10:
        return {'passed': False, 'reason': 'Collinear controls have no defined bend plane'}
    normal /= magnitude
    parameters = np.linspace(.05, .95, 37)
    first = 3. * parameters[:, None] ** 2 * aa + 2. * parameters[:, None] * bb + cc
    second = 6. * parameters[:, None] * aa + 2. * bb
    signed = np.cross(first, second) @ normal
    return {'minimum_signed_curvature_numerator': float(signed.min()),
            'maximum_signed_curvature_numerator': float(signed.max()),
            'passed': bool(signed.min() < -1e-6 and signed.max() > 1e-6),
            'scope': 'Independent cubic derivative cross-products reverse sign inside the benchmark curve'}


def degree_elevation_evidence(old_controls, new_controls, axes):
    old, new, rows = axis_points(old_controls, controls=True), axis_points(new_controls, controls=True), []
    roots = {int(axis['id']) for axis in axes if int(axis['parent']) < 0}
    for identity in sorted(old):
        start, middle, end = old[identity]['co']
        expected = np.asarray([start, (start + 2. * middle) / 3.,
                               (2. * middle + end) / 3., end])
        actual = new[identity]['co']
        expected_distance = np.linalg.norm(expected[:, None] - expected[None, :], axis=2)
        actual_distance = np.linalg.norm(actual[:, None] - actual[None, :], axis=2)
        error = float(np.abs(expected_distance - actual_distance).max())
        root_error = float(np.linalg.norm(actual - expected, axis=1).max()) if identity in roots else None
        rows.append({'axis': identity, 'maximum_pair_distance_error': error,
                     'root_maximum_world_control_error': root_error})
    tolerance = max(1., float(np.ptp(old_controls['co'], axis=0).max())) * 2e-5
    return {'rows': rows, 'tolerance': tolerance,
            'passed': set(old) == set(new) and all(v['maximum_pair_distance_error'] <= tolerance
                and (v['root_maximum_world_control_error'] is None or v['root_maximum_world_control_error'] <= tolerance) for v in rows),
            'scope': 'Actual accepted three controls degree-elevated: six pair distances preserved, root coordinates mapped; child rigid transport may differ with native curve resolution'}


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
    blocks = [obj, obj.data, *groups]
    for _, node in nodes:
        for socket in node.inputs:
            value = getattr(socket, 'default_value', None)
            if isinstance(value, bpy.types.Object):
                blocks.extend([value, value.data])
    seen_blocks = set()
    for block in blocks:
        if block is None or block.as_pointer() in seen_blocks:
            continue
        seen_blocks.add(block.as_pointer())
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
                 str(SOURCE_COPY): SOURCE_SHA, str(FLOWER): FLOWER_SHA, str(V2): V2_SHA,
                 str(ACCEPTED): ACCEPTED_SHA}
    checks, evidence, probes = [], {}, {}
    started = time.perf_counter()
    def check(name, value, detail=None):
        checks.append({'name': name, 'passed': bool(value), 'evidence': detail})
    for path, expected in protected.items():
        check('protected_before.' + Path(path).name, Path(path).is_file() and sha(path) == expected,
              {'path': path, 'expected_sha256': expected})
    accepted_controls, accepted_parameters = {}, {}
    if ACCEPTED.is_file() and sha(ACCEPTED) == ACCEPTED_SHA:
        bpy.ops.wm.open_mainfile(filepath=str(ACCEPTED))
        accepted_meta = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
        for key, recipe in accepted_meta['recipes'].items():
            bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
            obj = bpy.data.objects[recipe['live_object']]
            modifier = next(m for m in obj.modifiers if m.type == 'NODES' and m.node_group.name == recipe['root_group'])
            probe = ExperimentProbe(obj, modifier.name)
            accepted_parameters[key] = parameters(modifier)
            accepted_controls[key] = probe.take('accepted-user-controls', 'Control Points',
                {'Curve Mode': 'Bezier 3 Controls', 'Debug View': 'Surface'})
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
    check('metadata_schema', meta['schema'] == 'pcg-plants.bezier-cone-experiment.v2')
    check('four_source_recipes', set(meta['recipes']) == EXPECTED_KEYS, sorted(meta['recipes']))
    check('all_117_non_root_axes_covered', sum(len(v['axes']) for v in meta['recipes'].values()) == 121
          and sum(int(a['parent']) >= 0 for v in meta['recipes'].values() for a in v['axes']) == 117)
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
            saved_values = parameters(modifier)
            check(key + '.saved_scene_object', obj.name in scene.objects)
            check(key + '.input_contract', set(BASE).issubset(interface_sockets(probe.original)),
                  parameters(modifier))
            check(key + '.outputs', {'Geometry', 'Skeleton Curves', 'Control Points'}.issubset(
                interface_sockets(probe.original, direction='OUTPUT')))
            dependency = dependency_evidence(probe.original, obj)
            check(key + '.native_deterministic_dependencies', dependency['passed'], dependency)
            axes = recipe['axes']
            preserved_names = ('Longitudinal Samples', 'Radial Segments', 'Wood Subdivision', 'Radius Scale',
                               'Root Start Offset', 'Root End Offset', 'Radius Mode', 'Debug View')
            preserved = {name: {'accepted': accepted_parameters[key][name], 'current': saved_values[name]}
                         for name in preserved_names}
            check(key + '.saved_user_parameters_preserved', all(row['accepted'] == row['current']
                  for row in preserved.values()), preserved)
            saved_state = {name: saved_values[name] for name in BASE}
            saved_curve = probe.take('actual-saved-default', 'Skeleton Curves')
            saved_surface = probe.take('actual-saved-default', 'Geometry')
            check(key + '.actual_saved_default_finite', finite(saved_curve) and finite(saved_surface),
                  {'curve': saved_curve['public'], 'surface': saved_surface['public']})
            saved_radii = hierarchy_radius_evidence(saved_curve, recipe, saved_state)
            check(key + '.strict_parent_radii.actual_saved_default', saved_radii['passed'], saved_radii)
            saved_sweep = taper_evidence(saved_surface, saved_curve, axes, int(saved_values['Radial Segments']))
            check(key + '.actual_saved_default_circular_sweep', saved_sweep['passed'], saved_sweep)
            check(key + '.saved_four_controls', all(len(axis['controls']) == 4 and all(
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
            check(key + '.four_control_cubic', shape['passed'], shape)
            saved = saved_controls_evidence(controls, axes, BASE['S Bend'])
            check(key + '.controls_match_saved_inputs', saved['passed'], saved)
            attached = attachment_evidence(skeleton, axes)
            check(key + '.children_attached', attached['passed'], attached)
            taper = taper_evidence(surface, skeleton, axes, 32)
            check(key + '.circular_final_taper', taper['passed'], taper)
            radii = hierarchy_radius_evidence(skeleton, recipe, BASE)
            check(key + '.strict_parent_radii.default', radii['passed'], radii)
            repeat = probe.take('repeat', 'Geometry', BASE)
            check(key + '.repeat_exact', repeat['public']['geometry_sha256'] == surface['public']['geometry_sha256']
                  and repeat['public']['attributes'] == surface['public']['attributes'])
            debug_skeleton = probe.take('debug-skeleton', 'Geometry', dict(BASE, **{'Debug View': 'Skeleton'}))
            debug_controls = probe.take('debug-controls', 'Geometry', dict(BASE, **{'Debug View': 'Controls'}))
            check(key + '.separate_debug_modes', debug_skeleton['public']['geometry_sha256'] == skeleton['public']['geometry_sha256']
                  and finite(debug_controls) and len(debug_controls['co']) > len(controls['co']),
                  {'skeleton_vertices': len(debug_skeleton['co']), 'visible_control_geometry_vertices': len(debug_controls['co'])})
            for mode, radius_mode in (('Bezier 4 Controls', 'Measured'), ('Measured Polyline', 'Measured'),
                                      ('Measured Polyline', 'Linear Taper'), ('Straight', 'Measured'), ('Straight', 'Linear Taper')):
                state = dict(BASE, **{'Curve Mode': mode, 'Radius Mode': radius_mode})
                label = mode + '.' + radius_mode
                alternate = probe.take(label, 'Skeleton Curves', state)
                check(key + '.' + label + '.finite', finite(alternate))
                attached = attachment_evidence(alternate, axes)
                check(key + '.' + label + '.attached', attached['passed'], attached)
                radii = hierarchy_radius_evidence(alternate, recipe, state)
                check(key + '.strict_parent_radii.' + label, radii['passed'], radii)
                if mode == 'Straight':
                    shape = curve_evidence(alternate, controls, axes, 65, mode)
                    check(key + '.straight_collinear.' + radius_mode, shape['passed'], shape)
            state = dict(BASE, **{'Longitudinal Samples': 33, 'Radial Segments': 16})
            low_curve = probe.take('lower-resolution', 'Skeleton Curves', state)
            low_controls = probe.take('lower-resolution', 'Control Points', state)
            low_surface = probe.take('lower-resolution', 'Geometry', state)
            shape = curve_evidence(low_curve, low_controls, axes, 33, BASE['Curve Mode'])
            taper = taper_evidence(low_surface, low_curve, axes, 16)
            check(key + '.editable_resolution', shape['passed'] and taper['passed'], {'curve': shape, 'surface': taper})
            subdivided = probe.take('subdivision', 'Geometry', dict(BASE, **{'Wood Subdivision': 1}))
            check(key + '.subdivision', finite(subdivided) and subdivided['public']['polygons'] > surface['public']['polygons'],
                  {'before': surface['public']['polygons'], 'after': subdivided['public']['polygons']})
            for scale in (.5, 1.4):
                state = dict(BASE, **{'Radius Scale': scale})
                scaled_curve = probe.take('radius-scale-' + str(scale), 'Skeleton Curves', state)
                scale_mesh = probe.take('radius-scale-' + str(scale), 'Geometry', state)
                scaled = taper_evidence(scale_mesh, scaled_curve, axes, 32)
                once = ring_radius_scale_evidence(surface, scale_mesh, scale)
                check(key + '.radius_scale_once.' + str(scale), scaled['passed'] and once['passed'],
                      {'ring_vs_final_skeleton': scaled, 'actual_single_scale': once})
                radii = hierarchy_radius_evidence(scaled_curve, recipe, state)
                check(key + '.strict_parent_radii.scale-' + str(scale), radii['passed'], radii)
            for limit in (.65, .95):
                state = dict(BASE, **{'Branch Radius Limit': limit})
                limit_curve = probe.take('parent-limit-' + str(limit), 'Skeleton Curves', state)
                radii = hierarchy_radius_evidence(limit_curve, recipe, state)
                check(key + '.strict_parent_radii.limit-' + str(limit), radii['passed'], radii)
            zero_state = dict(BASE, **{'S Bend': 0.})
            zero_curve = probe.take('zero-s', 'Skeleton Curves', zero_state)
            zero_controls = probe.take('zero-s', 'Control Points', zero_state)
            zero_saved = saved_controls_evidence(zero_controls, axes, 0.)
            zero_shape = curve_evidence(zero_curve, zero_controls, axes, 65, BASE['Curve Mode'])
            check(key + '.zero_s_baseline', zero_saved['passed'] and zero_shape['passed'],
                  {'controls': zero_saved, 'shape': zero_shape})
            inherited_controls = probe.take('accepted-state-zero-s', 'Control Points',
                {'S Bend': 0., 'Curve Mode': 'Bezier 4 Controls', 'Debug View': 'Surface'})
            inherited = degree_elevation_evidence(accepted_controls[key], inherited_controls, axes)
            check(key + '.accepted_user_shape_inherited', inherited['passed'], inherited)
            height = max(1., float(np.ptp(skeleton['co'][:, 2])))
            state = dict(BASE, **{'Root Start Offset': [height * .01, 0., 0.],
                                 'Control 1 Offset': [height * .06, -height * .025, 0.],
                                 'Control 2 Offset': [-height * .04, height * .015, 0.],
                                 'Root End Offset': [height * .02, 0., 0.]})
            moved = probe.take('four-offsets', 'Skeleton Curves', state)
            moved_controls = probe.take('four-offsets', 'Control Points', state)
            shape = curve_evidence(moved, moved_controls, axes, 65, BASE['Curve Mode'])
            attached = attachment_evidence(moved, axes)
            own_id = point_attrs(skeleton, 'pgx_axis')[0]
            child_ids = {int(a['id']) for a in axes if int(a['parent']) >= 0}
            child_mask = np.isin(own_id, list(child_ids))
            motion = float(np.linalg.norm(moved['co'][child_mask] - skeleton['co'][child_mask], axis=1).max()) if np.any(child_mask) else None
            check(key + '.control_offsets_propagate', shape['passed'] and attached['passed']
                  and (motion is None or motion > height * 1e-5),
                  {'curves': shape, 'attachments': attached, 'maximum_child_motion': motion})
            radii = hierarchy_radius_evidence(moved, recipe, state)
            check(key + '.strict_parent_radii.four-offsets', radii['passed'], radii)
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
        saved_pairs = set()
        saved_bench_valid = True
        for specimen in bench['specimens']:
            specimen_object = bpy.data.objects[specimen['object']]
            specimen_modifier = next(m for m in specimen_object.modifiers if m.type == 'NODES')
            values = parameters(specimen_modifier)
            saved_pairs.add((round(values['S Bend'], 3), values['Wood Subdivision']))
            saved_bench_valid = saved_bench_valid and not values['Straight'] and abs(values['S Bend'] - specimen['s_bend']) < 1e-6 and values['Wood Subdivision'] == specimen['subdivision']
        check('Benchmark.saved_s_and_subdivision_matrix', saved_bench_valid and saved_pairs == {(0., 0), (0., 1), (.08, 0), (.08, 1)}, sorted(saved_pairs))
        obj = bpy.data.objects[bench['objects'][0]]
        modifier = next(m for m in obj.modifiers if m.type == 'NODES' and m.node_group.name == bench['group'])
        probe = ExperimentProbe(obj, modifier.name)
        probes['Benchmark'] = probe
        dependency = dependency_evidence(probe.original, obj)
        check('Benchmark.native_deterministic_dependencies', dependency['passed'], dependency)
        controls = bench['controls']
        baseline = {name: value for name, value in controls.items() if name in interface_sockets(probe.original)}
        baseline.update({'Longitudinal Samples': 65, 'Radial Segments': 32, 'Wood Subdivision': 0, 'Straight': False})
        signatures = {}
        for s_bend in (0., .08):
            state = dict(baseline, **{'S Bend': s_bend})
            label = 'S-' + str(s_bend)
            skeleton = probe.take(label, 'Skeleton Curves', state)
            surface = probe.take(label, 'Geometry', state)
            control_record = probe.take(label, 'Control Points', state)
            points = axis_points(skeleton)
            check('Benchmark.single_axis.' + label, len(points) == 1 and len(next(iter(points.values()))['co']) == 65)
            identity = next(iter(points))
            axes = [{'id': identity, 'root_radius': controls['Root Radius'], 'tip_radius': controls['Tip Radius']}]
            taper = taper_evidence(surface, skeleton, axes, 32)
            check('Benchmark.circular_taper.' + label, taper['passed'], taper)
            shape = curve_evidence(skeleton, control_record, axes, 65, BASE['Curve Mode'])
            check('Benchmark.four_control_cubic.' + label, shape['passed'], shape)
            uu, actual_radius = point_attrs(skeleton, 'pgx_u', 'pgx_radius')
            expected_radius = controls['Root Radius'] * (1. - uu) + controls['Tip Radius'] * uu
            error = float(np.max(np.abs(actual_radius - expected_radius)))
            check('Benchmark.linear_radius.' + label, error < 1e-6, {'maximum_error': error})
            areas = triangle_areas(surface)
            check('Benchmark.finite_positive_faces.' + label, finite(surface) and len(areas) > 0 and bool(np.all(areas > 1e-12)),
                  {'minimum_triangle_area': float(areas.min()) if len(areas) else None})
            actual_controls = axis_points(control_record, controls=True)[identity]['co']
            if s_bend == 0.:
                direction = actual_controls[3] - actual_controls[0]
                errors = np.linalg.norm(np.cross(skeleton['co'] - actual_controls[0], direction), axis=1) / np.linalg.norm(direction)
                check('Benchmark.zero_s_collinear', max(errors) < 1e-6, {'maximum_error': float(max(errors))})
            else:
                inflection = inflection_evidence(actual_controls)
                check('Benchmark.true_s_inflection', inflection['passed'], inflection)
                # This is an observation of actual sampled positions on both
                # sides of the Start-End line, separate from control calculus.
                chord = actual_controls[-1] - actual_controls[0]
                direction = chord / np.linalg.norm(chord)
                handle = actual_controls[1] - actual_controls[0]
                transverse = handle - direction * np.dot(handle, direction)
                transverse /= np.linalg.norm(transverse)
                signed = (skeleton['co'] - actual_controls[0]) @ transverse
                check('Benchmark.sampled_s_changes_sides', signed.min() < -1e-4 and signed.max() > 1e-4,
                      {'minimum_signed_distance': float(signed.min()), 'maximum_signed_distance': float(signed.max())})
            subdivided = probe.take('subdivision-' + label, 'Geometry', dict(state, **{'Wood Subdivision': 1}))
            check('Benchmark.subdivision.' + label, finite(subdivided) and subdivided['public']['polygons'] > surface['public']['polygons'],
                  {'before': surface['public']['polygons'], 'after': subdivided['public']['polygons']})
            signatures[str(s_bend)] = surface['public']['geometry_sha256']
        check('Benchmark.zero_and_s_differ', signatures['0.0'] != signatures['0.08'])
        print('QA_COMPLETE Benchmark', flush=True)
    except Exception:
        check('Benchmark.probe_completed', False, traceback.format_exc())
    for path, expected in protected.items():
        check('protected_after.' + Path(path).name, Path(path).is_file() and sha(path) == expected)
    check('candidate_unmodified_on_disk', sha(candidate) == candidate_sha)
    result = {'schema': 'pcg-plants.bezier-cone-independent-validation.v2',
              'candidate': str(candidate), 'candidate_sha256': candidate_sha,
              'reader': str(SCRIPT.relative_to(ROOT)), 'reader_sha256': sha(SCRIPT),
              'scope': 'Finite independent geometry, dependency and persistence checks; visual acceptance separate',
              'checks': checks, 'passed': sum(row['passed'] for row in checks),
              'total': len(checks), 'failed': [row for row in checks if not row['passed']],
              'evidence': evidence, 'probes': {key: probe.records for key, probe in probes.items()},
              'seconds': time.perf_counter() - started}
    report.parent.mkdir(parents=True, exist_ok=True)
    def numpy_scalar(value):
        if isinstance(value, np.generic):
            return value.item()
        raise TypeError('Unsupported evidence type: ' + type(value).__name__)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=numpy_scalar), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}, ensure_ascii=False), flush=True)
    if result['failed']:
        raise RuntimeError('Independent experiment checks failed; inspect the fresh report')


if __name__ == '__main__':
    main()
