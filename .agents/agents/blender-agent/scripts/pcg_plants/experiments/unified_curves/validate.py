"""Independently read back a saved unified-curve candidate; never save a blend.

Expectations come from detached source evidence, authored fixtures and measured
mesh vertices.  Production engine/surface evaluators are deliberately not used.
Only the explicit editable-export user API is invoked for the round-trip test.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import importlib
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np
from mathutils import Matrix, Vector

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
DIRECTORY = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent))
sys.path.insert(0, str(SCRIPT.parents[3]))
from qa_helpers import (Probe, arc, attr, axes, curve_copy, maximum_delta, parameters,
                        pose, raw_curve, resample, rings, set_parameters, sha,
                        sockets, state, transform, update)

TRUNK = ('Trunk Seed', 'Trunk Strength')
BRANCH = ('Branch Seed', 'Branch Strength')
SURFACE = ('Surface Seed', 'Surface Strength')
ZERO = {'Trunk Seed': 7, 'Trunk Strength': 0., 'Branch Seed': 7, 'Branch Strength': 0.}
SEEDS = (7, 19, 53)
STRENGTHS = (0., 1e-6, 1e-4, 1e-2, 1.)
LEADERS = {'Mondstadt': {0, 3}, 'Fontaine_Pine': {0}, 'Ginkgo': {0, 3}, 'Chenyu_B': {0, 21}}


def source_contract(obj):
    raw = obj.get('pgx_curve_manifest')
    if not raw:
        raise ValueError('Missing curve manifest on ' + obj.name)
    return json.loads(raw) if isinstance(raw, str) else dict(raw)


def baseline_evidence(record, baseline, matrix=None):
    observed = axes(record)
    rows = []
    for key, reference in baseline.items():
        identity = int(key)
        if identity not in observed:
            rows.append({'axis': identity, 'missing': True})
            continue
        actual = observed[identity]
        expected = np.asarray(reference['points'], dtype=float)
        if matrix is not None:
            expected = transform(expected, matrix)
        expected_radius = np.asarray(reference['radii'], dtype=float)
        expected_co, expected_r = resample(expected, 257, expected_radius)
        radius_name = 'pgx_base_radius' if 'pgx_base_radius' in record['attrs'] else 'pgx_radius'
        radius = attr(record, radius_name)[actual['index']]
        actual_co, actual_r = resample(actual['co'], 257, radius)
        radius_allowance = np.maximum(1e-6, expected_r * .001)
        rows.append({'axis': identity,
                     'centerline_error': float(np.linalg.norm(actual_co - expected_co, axis=1).max()),
                     'radius_error': float(np.abs(actual_r - expected_r).max()),
                     'radius_error_over_allowance': float(np.max(np.abs(actual_r - expected_r) / radius_allowance))})
    scale = max(float(np.linalg.norm(np.ptp(record['co'], axis=0))), 1.) if len(record['co']) else 1.
    tolerance = 1e-5 * scale
    return {'passed': set(observed) == set(map(int, baseline)) and all(
        not r.get('missing') and r['centerline_error'] <= tolerance and r['radius_error_over_allowance'] <= 1. for r in rows),
        'maximum_centerline_error': max((r.get('centerline_error', float('inf')) for r in rows), default=0.),
        'maximum_radius_error': max((r.get('radius_error', float('inf')) for r in rows), default=0.),
        'maximum_radius_error_over_allowance': max((r.get('radius_error_over_allowance', float('inf')) for r in rows), default=0.),
        'axes': len(observed), 'position_tolerance': tolerance,
        'radius_tolerance': 'max(1e-6 world-meters, local reference radius * 0.001)',
        'scope': '257 common normalized world arc-length reference locations',
        'rows': [r for r in rows if r.get('missing') or r.get('centerline_error', 0.) > tolerance or r.get('radius_error_over_allowance', 0.) > 1.]}


def relabel_by_geometry(record, reference):
    """Author exports need not keep program axis IDs or spline order.

Match whole spline endpoint/length signatures before applying arc comparisons;
this is QA correspondence only and never edits an author object or runtime ID.
"""
    observed = axes(record)
    unmatched = set(reference)
    labels = attr(record, 'pgx_axis').copy()
    mappings = []
    for actual_id, current in observed.items():
        _, actual_length = arc(current['co'])
        candidates = []
        for reference_id in unmatched:
            prior = reference[reference_id]
            _, prior_length = arc(np.asarray(prior['points']))
            cost = np.linalg.norm(current['co'][0] - prior['points'][0])
            cost += np.linalg.norm(current['co'][-1] - prior['points'][-1])
            cost += abs(actual_length - prior_length)
            candidates.append((float(cost), reference_id))
        if not candidates:
            raise ValueError('Exported curve count differs from the program')
        cost, reference_id = min(candidates)
        unmatched.remove(reference_id)
        labels[current['index']] = int(reference_id)
        mappings.append({'observed_axis': actual_id, 'reference_axis': int(reference_id), 'endpoint_length_cost': cost})
    result = dict(record)
    result['attrs'] = dict(record['attrs'])
    result['attrs']['pgx_axis'] = labels
    return result, mappings


def parent_evidence(record, radius_name='pgx_base_radius', guard=True):
    observed = axes(record)
    radii = attr(record, radius_name)
    parents = attr(record, 'pgx_parent_axis')
    fractions = attr(record, 'pgx_parent_u')
    rows = []
    for identity, child in observed.items():
        index = child['index']
        parent = int(parents[index[0]])
        if parent < 0:
            continue
        if parent not in observed:
            rows.append({'axis': identity, 'parent': parent, 'passed': False, 'reason': 'Missing parent'})
            continue
        host = observed[parent]
        u = float(fractions[index[0]])
        distance, length = arc(host['co'])
        reference = np.asarray([np.interp(u * length, distance, host['co'][:, dim]) for dim in range(3)])
        parent_radius = float(np.interp(u * length, distance, radii[host['index']]))
        own_radius = float(radii[index[0]])
        gap = float(np.linalg.norm(child['co'][0] - reference))
        scale = max(float(np.linalg.norm(np.ptp(record['co'], axis=0))), 1.)
        rows.append({'axis': identity, 'parent': parent, 'u': u, 'gap': gap,
                     'child_root_radius': own_radius, 'parent_radius': parent_radius,
                     'ratio': own_radius / parent_radius if parent_radius > 0. else float('inf'),
                     'passed': bool(0. <= u <= 1. and 0. < own_radius < parent_radius
                                    and (not guard or own_radius * 1.1 < parent_radius * .9)
                                    and gap <= scale * 1e-5)})
    return {'passed': bool(rows) and all(r['passed'] for r in rows),
            'checked_child_roots': len(rows), 'maximum_gap': max((r.get('gap', 0.) for r in rows), default=0.),
            'maximum_radius_ratio': max((r.get('ratio', float('inf')) for r in rows), default=0.),
            'failed': [r for r in rows if not r['passed']],
            'worst_surface_ratio_bound': max((r.get('ratio', float('inf')) * 1.1 / .9 for r in rows), default=0.)}


def reachable_groups(tree, visited=None):
    visited = {} if visited is None else visited
    if tree.name in visited:
        return visited
    visited[tree.name] = tree
    for node in tree.nodes:
        child = getattr(node, 'node_tree', None)
        if child is not None:
            reachable_groups(child, visited)
    return visited


def profile_evidence(record):
    multiplier = attr(record, 'pgx_native_radius')
    base_radius = attr(record, 'pgx_base_radius')
    rows = []
    for identity, row in axes(record).items():
        distance, length = arc(row['co'])
        u = distance / length
        expected = .025 * length * (.08 + .92 * (1. - u)) * multiplier[row['index']]
        actual = base_radius[row['index']]
        rows.append({'axis': identity, 'length': length,
                     'maximum_error': float(np.abs(actual - expected).max())})
    tolerance = max(float(np.max(base_radius)) if len(base_radius) else 0., 1.) * 5e-5
    return {'passed': bool(rows) and all(r['maximum_error'] <= tolerance for r in rows),
            'maximum_error': max((r['maximum_error'] for r in rows), default=0.),
            'tolerance': tolerance, 'axes': len(rows)}


def _constant_axis_delta(a, b, selected, radius=True):
    aa, bb = axes(a), axes(b)
    error = 0.
    for identity in selected:
        if identity not in aa or identity not in bb:
            return float('inf')
        ai, bi = aa[identity]['index'], bb[identity]['index']
        if len(ai) != len(bi):
            return float('inf')
        error = max(error, float(np.linalg.norm(a['co'][ai] - b['co'][bi], axis=1).max()))
        if radius:
            error = max(error, float(np.abs(attr(a, 'pgx_base_radius')[ai] - attr(b, 'pgx_base_radius')[bi]).max()))
    return error


def generator_checks(key, row, baseline, check, probes):
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    obj = bpy.data.objects[row['curve_object']]
    probe = Probe(obj, row['curve_modifier'])
    probes.append(probe)
    names = set(sockets(probe.original))
    check(key + '.four_curve_inputs_only', names == set(TRUNK + BRANCH), sorted(names))
    check(key + '.curve_strengths_bounded_zero_one', all(
        sockets(probe.original)[name].min_value == 0. and sockets(probe.original)[name].max_value == 1.
        for name in ('Trunk Strength', 'Branch Strength')))
    active = reachable_groups(probe.original)
    forbidden = {'Curve Mode', 'Radius Mode', 'First Branch Height', 'Control Variation', 'Macro Variation',
                 'Root Control Strength', 'Branch Control Strength', 'Surface Scale'}
    leaked = {name: sorted(set(sockets(tree)).intersection(forbidden)) for name, tree in active.items()
              if set(sockets(tree)).intersection(forbidden)}
    check(key + '.no_reachable_legacy_mode_groups', not leaked, {'groups': sorted(active), 'leaked_ports': leaked})
    driven = [tree.name for tree in active.values() if tree.animation_data and tree.animation_data.drivers]
    check(key + '.native_nodes_without_runtime_drivers', not driven and
          not (obj.animation_data and obj.animation_data.drivers), driven)
    base = probe.take(key + '.zero', 'Curves', ZERO)
    check(key + '.native_curve_nonempty_finite', len(base['co']) > 0 and base['finite'])
    reference = baseline['recipes'][key]
    detail = baseline_evidence(base, reference['axes'], reference.get('source_world_matrix'))
    check(key + '.accepted_source_migration', detail['passed'], detail)
    detail = profile_evidence(base)
    check(key + '.point_radius_multiplier_rule', detail['passed'], detail)
    detail = parent_evidence(base)
    check(key + '.all_child_roots_base_and_worst_surface_bounds', detail['passed'], detail)
    changed = probe.take(key + '.branch', 'Curves', dict(ZERO, **{'Branch Strength': .85, 'Branch Seed': 53}))
    error = _constant_axis_delta(base, changed, LEADERS[key])
    check(key + '.branch_seed_does_not_change_leader', error <= 2e-6, {'maximum_error': error})
    check(key + '.branch_random_is_live', maximum_delta(base, changed) > 1e-4)
    changed = probe.take(key + '.trunk', 'Curves', dict(ZERO, **{'Trunk Strength': .85, 'Trunk Seed': 19}))
    check(key + '.trunk_random_is_live', _constant_axis_delta(base, changed, LEADERS[key]) > 1e-4)
    detail = parent_evidence(changed)
    check(key + '.zero_branch_strength_follows_changed_parent', detail['passed'], detail)
    coupled_a = probe.take(key + '.coupled-trunk-7', 'Curves',
                           {'Trunk Seed': 7, 'Trunk Strength': .65, 'Branch Seed': 53, 'Branch Strength': .65})
    coupled_b = probe.take(key + '.coupled-trunk-19', 'Curves',
                           {'Trunk Seed': 19, 'Trunk Strength': .65, 'Branch Seed': 53, 'Branch Strength': .65})
    unchanged_draws = all(np.array_equal(attr(coupled_a, name), attr(coupled_b, name))
                          for name in ('pgx_attachment_source_u', 'pgx_source_u', 'pgx_parent_axis'))
    check(key + '.trunk_changes_do_not_redraw_branch_source_attachments', unchanged_draws,
          {'scope': 'Stable source-domain attachment fraction, source sample domain and parent identities'})
    for seed_name, strength_name in (TRUNK, BRANCH):
        reference_zero = None
        for seed in SEEDS:
            records = []
            for strength in STRENGTHS:
                changes = dict(ZERO, **{seed_name: seed, strength_name: strength})
                actual = probe.take(key + '.' + seed_name + '.' + str(seed) + '.' + str(strength), 'Curves', changes)
                records.append(actual)
            scale = max(float(np.ptp(records[0]['co'], axis=0).max()), 1.)
            if reference_zero is None:
                reference_zero = records[0]
            zero_error = maximum_delta(reference_zero, records[0], ('co', 'pgx_base_radius'))
            check(key + '.' + seed_name + '.' + str(seed) + '.zero_seed_invariant', zero_error <= 2e-6,
                  {'maximum_error': zero_error})
            deltas = [maximum_delta(records[0], actual, ('co', 'pgx_base_radius')) for actual in records]
            bounds = [0., scale * 1e-4, scale * .005, scale * .2, float('inf')]
            continuous = all(actual['finite'] and len(actual['co']) == len(records[0]['co']) for actual in records)
            continuous &= all(delta <= bound + 2e-6 * scale for delta, bound in zip(deltas, bounds))
            check(key + '.' + seed_name + '.' + str(seed) + '.nearzero_continuous', continuous,
                  {'strengths': list(STRENGTHS), 'maximum_deltas': deltas, 'finite_bounds': bounds[:-1],
                   'scope': 'Same topology and finite measured deltas toward the zero-strength source'})
            detail = parent_evidence(records[-1])
            check(key + '.' + seed_name + '.' + str(seed) + '.all_roots', detail['passed'], detail)
    return base


@contextmanager
def authored_fixture(scene):
    curve = bpy.data.curves.new('QA_Unified_MixedCurve', 'CURVE')
    curve.dimensions, curve.resolution_u, curve.bevel_depth = '3D', 256, 0.
    lines = [([(-.4, .1, .3), (.2, .1, 1.1), (.7, .5, 2.9)], [1., .7, .35]),
             ([(1.5, -.2, .4), (2.2, .2, 1.)], [.18, .4])]
    for points, radii in lines:
        spline = curve.splines.new('POLY')
        spline.points.add(len(points) - 1)
        for point, co, radius in zip(spline.points, points, radii):
            point.co, point.radius = (*co, 1.), radius
    spline = curve.splines.new('BEZIER')
    spline.bezier_points.add(1)
    spline.radius_interpolation = 'LINEAR'
    for point, co, left, right in zip(spline.bezier_points,
            [(-1.8, .1, .2), (-1.1, .7, 2.2)],
            [(-1.8, .1, -.4), (-2.0, .6, 1.9)],
            [(-.8, -.3, .8), (-1.1, .7, 2.8)]):
        point.co, point.radius = co, .65
        point.handle_left_type = point.handle_right_type = 'FREE'
        point.handle_left, point.handle_right = left, right
    obj = bpy.data.objects.new('QA_Unified_MixedCurve', curve)
    parent = bpy.data.objects.new('QA_Unified_Parent', None)
    scene.collection.objects.link(obj)
    scene.collection.objects.link(parent)
    update(obj)
    try:
        yield obj, parent
    finally:
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.curves.remove(curve)
        bpy.data.objects.remove(parent, do_unlink=True)


def expected_authored(source):
    result = {}
    for identity, spline in enumerate(source.data.splines):
        if spline.use_cyclic_u:
            continue
        if spline.type == 'POLY':
            co = transform([p.co[:3] for p in spline.points], source.matrix_world)
            multipliers = np.asarray([p.radius for p in spline.points], dtype=float)
        elif spline.type == 'BEZIER':
            co, multipliers = [], []
            t = np.linspace(0., 1., 8193)
            for left, right in zip(spline.bezier_points[:-1], spline.bezier_points[1:]):
                cp = np.asarray([left.co[:], left.handle_right[:], right.handle_left[:], right.co[:]], dtype=float)
                samples = ((1. - t[:, None]) ** 3 * cp[0] + 3. * (1. - t[:, None]) ** 2 * t[:, None] * cp[1]
                           + 3. * (1. - t[:, None]) * t[:, None] ** 2 * cp[2] + t[:, None] ** 3 * cp[3])
                co.extend(samples if not co else samples[1:])
                multiplier = left.radius * (1. - t) + right.radius * t
                multipliers.extend(multiplier if not multipliers else multiplier[1:])
            co, multipliers = transform(co, source.matrix_world), np.asarray(multipliers)
        else:
            raise ValueError('QA fixture only uses explicitly evaluated POLY/BEZIER')
        _, length = arc(co)
        if length > 1e-10:
            result[identity] = {'co': co, 'multiplier': multipliers, 'length': length}
    return result


def copy_spline(curve, original):
    """QA-only native author copy, independent of the export implementation."""
    spline = curve.splines.new(original.type)
    spline.use_cyclic_u = original.use_cyclic_u
    spline.resolution_u = original.resolution_u
    if original.type == 'BEZIER':
        spline.bezier_points.add(len(original.bezier_points) - 1)
        spline.radius_interpolation = original.radius_interpolation
        for own, reference in zip(spline.bezier_points, original.bezier_points):
            own.co, own.radius, own.tilt = reference.co, reference.radius, reference.tilt
            own.handle_left_type = own.handle_right_type = 'FREE'
            own.handle_left, own.handle_right = reference.handle_left, reference.handle_right
    else:
        spline.points.add(len(original.points) - 1)
        for own, reference in zip(spline.points, original.points):
            own.co, own.radius, own.tilt = reference.co, reference.radius, reference.tilt
    return spline


def noise_at_common_samples(a, b):
    observed_a, observed_b = axes(a), axes(b)
    rows = []
    for identity, before in observed_a.items():
        after = observed_b[identity]
        fa = attr(a, 'pgx_radius')[before['index']] / attr(a, 'pgx_base_radius')[before['index']]
        fb = attr(b, 'pgx_radius')[after['index']] / attr(b, 'pgx_base_radius')[after['index']]
        for index, u in enumerate(before['u']):
            other = int(np.argmin(np.abs(after['u'] - u)))
            if abs(float(after['u'][other] - u)) <= 1e-6:
                rows.append({'position_error': float(np.linalg.norm(before['co'][index] - after['co'][other])),
                             'factor_error': float(abs(fa[index] - fb[other]))})
    return {'common_samples': len(rows),
            'maximum_position_error': max((r['position_error'] for r in rows), default=float('inf')),
            'maximum_factor_error': max((r['factor_error'] for r in rows), default=float('inf')),
            'passed': len(rows) >= len(observed_a) * 3 and all(
                r['position_error'] <= 5e-5 and r['factor_error'] <= 1e-5 for r in rows)}


def authored_evidence(source, actual):
    expected, observed = expected_authored(source), axes(actual)
    rows = []
    for identity, reference in expected.items():
        if identity not in observed:
            rows.append({'axis': identity, 'missing': True})
            continue
        observed_axis = observed[identity]
        index = observed_axis['index']
        # The source curve may have unequal segment lengths; interpolate author
        # multipliers first, then apply the public reference taper exactly once.
        points, multiplier = resample(reference['co'], len(index), reference['multiplier'])
        u = np.linspace(0., 1., len(index))
        radius = .025 * reference['length'] * (.08 + .92 * (1. - u)) * multiplier
        rows.append({'axis': identity,
                     'center_error': float(np.linalg.norm(points - actual['co'][index], axis=1).max()),
                     'radius_error': float(np.abs(radius - attr(actual, 'pgx_base_radius')[index]).max())})
    scale = max(max((r['length'] for r in expected.values()), default=0.), 1.)
    tolerance = 8e-5 * scale
    return {'passed': set(expected) == set(observed) and all(not r.get('missing') and
            max(r['center_error'], r['radius_error']) <= tolerance for r in rows),
            'expected_splines': len(expected), 'observed_splines': len(observed),
            'maximum_center_error': max((r.get('center_error', float('inf')) for r in rows), default=0.),
            'maximum_radius_error': max((r.get('radius_error', float('inf')) for r in rows), default=0.),
            'tolerance': tolerance, 'rows': rows}


def surface_checks(key, row, check, probes):
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    source = bpy.data.objects[row['curve_object']]
    host = bpy.data.objects[row['surface_object']]
    probe = Probe(host, row['surface_modifier'])
    probes.append(probe)
    inputs = sockets(probe.original)
    names = set(inputs)
    check(key + '.surface_two_random_inputs', {n for n in names if 'Seed' in n or 'Strength' in n} == set(SURFACE), sorted(names))
    check(key + '.surface_one_curve_port', {n for n, p in inputs.items() if p.socket_type == 'NodeSocketObject'} == {'Curve'})
    check(key + '.surface_no_old_control_branches', not names.intersection(
        {'Curve Mode', 'Radius Mode', 'First Branch Height', 'Trunk Curve', 'Scaffold Curve', 'Branch Curve', 'Surface Scale'}))
    zero = {'Curve': source, 'Surface Strength': 0., 'Surface Seed': 7, 'Quality': 1}
    base = probe.take(key + '.surface-base', 'Base Curves', zero)
    smooth_curve = probe.take(key + '.smooth-curve', 'Surface Curves', zero)
    smooth = probe.take(key + '.smooth-mesh', 'Geometry', zero)
    detail = rings(smooth, smooth_curve)
    check(key + '.actual_circular_sweep', detail['passed'], detail)
    check(key + '.surface_nondegenerate_mesh', smooth['polygons'] > 0 and smooth['finite'])
    repeat = probe.take(key + '.repeat', 'Geometry', zero)
    check(key + '.deterministic_repeat', maximum_delta(smooth, repeat) == 0.)
    other_seed = probe.take(key + '.surface-zero-other-seed', 'Geometry', dict(zero, **{'Surface Seed': 53}))
    check(key + '.surface_zero_seed_invariant', maximum_delta(smooth, other_seed) <= 2e-6)
    for seed in SEEDS:
        noisy = probe.take(key + '.surface-random-' + str(seed), 'Surface Curves',
                           dict(zero, **{'Surface Seed': seed, 'Surface Strength': 1.}))
        noisy_base = probe.take(key + '.surface-base-seed-' + str(seed), 'Base Curves',
                               dict(zero, **{'Surface Seed': seed, 'Surface Strength': 1.}))
        base_error = maximum_delta(base, noisy_base, ('co', 'pgx_base_radius', 'pgx_native_radius'))
        check(key + '.surface-' + str(seed) + '.base_unchanged', base_error <= 2e-6, {'maximum_error': base_error})
        center_error = maximum_delta(smooth_curve, noisy)
        base_radius, final_radius = attr(noisy, 'pgx_base_radius'), attr(noisy, 'pgx_radius')
        positive = base_radius > 1e-12
        factor = final_radius[positive] / base_radius[positive]
        check(key + '.surface-' + str(seed) + '.bounded_centerline_fixed', center_error <= 2e-6 and len(factor) > 0
              and factor.min() >= .9 - 2e-6 and factor.max() <= 1.1 + 2e-6
              and np.ptp(factor) > 1e-5,
              {'maximum_center_error': center_error, 'minimum_factor': float(factor.min()), 'maximum_factor': float(factor.max())})
        if key in LEADERS:
            detail = parent_evidence(noisy, 'pgx_radius', guard=False)
            check(key + '.surface-' + str(seed) + '.actual_final_child_roots_smaller_than_parent', detail['passed'], detail)
    for strength in (1e-6, 1e-4, 1e-2):
        near = probe.take(key + '.surface-near-' + str(strength), 'Surface Curves',
                          dict(zero, **{'Surface Seed': 19, 'Surface Strength': strength}))
        delta = maximum_delta(smooth_curve, near, ('co', 'pgx_radius'))
        bound = max(float(attr(smooth_curve, 'pgx_radius').max()), 1.) * .10001 * strength + 2e-6
        check(key + '.surface-near-' + str(strength) + '.continuous', delta <= bound and near['finite'],
              {'maximum_delta': delta, 'bound': bound})
    noisy_curve = probe.take(key + '.noisy-curve', 'Surface Curves', dict(zero, **{'Surface Strength': 1., 'Surface Seed': 53}))
    noisy_mesh = probe.take(key + '.noisy-mesh', 'Geometry', dict(zero, **{'Surface Strength': 1., 'Surface Seed': 53}))
    detail = rings(noisy_mesh, noisy_curve)
    check(key + '.noisy_actual_world_circular_sweep', detail['passed'], detail)
    return probe, source, host


def fixture_checks(probe, check):
    scene, host = bpy.context.scene, probe.obj
    zero = {'Surface Strength': 0., 'Surface Seed': 19, 'Quality': 1}
    with authored_fixture(scene) as (source, parent):
        changes = dict(zero, **{'Curve': source})
        raw = raw_curve(source)
        base = probe.take('fixture-normal-base', 'Base Curves', changes)
        detail = authored_evidence(source, base)
        check('fixture.mixed_bezier_poly_world_positions_and_multiplier_radius', detail['passed'], detail)
        base_mesh = probe.take('fixture-normal-mesh', 'Geometry', changes)
        final_curve = probe.take('fixture-normal-surface-curve', 'Surface Curves', changes)
        detail = rings(base_mesh, final_curve)
        check('fixture.actual_circular_rings', detail['passed'], detail)
        with curve_copy(source) as data:
            for point in data.splines[1].points:
                point.radius *= 1.7
            update(source)
            edited = probe.take('fixture-native-radius-edit', 'Base Curves', changes)
            detail = authored_evidence(source, edited)
            check('fixture.native_radius_edit_uses_multiplier_once', detail['passed'], detail)
            unchanged = _constant_axis_delta(base, edited, {0, 2}, radius=True)
            check('fixture.native_radius_edit_isolated_to_own_spline', unchanged <= 2e-6)
        with curve_copy(source) as data:
            data.splines[2].bezier_points[0].handle_right += Vector((.4, -.2, .1))
            update(source)
            edited = probe.take('fixture-bezier-handle-edit', 'Base Curves', changes)
            detail = authored_evidence(source, edited)
            check('fixture.bezier_handle_edit_live', detail['passed'] and maximum_delta(base, edited) > 1e-3, detail)
        with curve_copy(source) as data:
            data.splines[0].use_cyclic_u = True
            zero_spline = data.splines.new('POLY')
            zero_spline.points.add(1)
            zero_spline.points[0].co = zero_spline.points[1].co = (0., 0., 0., 1.)
            update(source)
            filtered = probe.take('fixture-invalid-splines', 'Base Curves', changes)
            detail = authored_evidence(source, filtered)
            check('fixture.closed_and_zero_length_filtered_without_losing_valid_splines', detail['passed']
                  and set(axes(filtered)) == {1, 2} and filtered['finite'], detail)
        parent.location, parent.rotation_euler, parent.scale = (1.2, -.7, .6), (.18, -.25, .31), (1.6, .72, 1.25)
        source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
        source.location, source.rotation_euler, source.scale = (.3, -.13, .09), (.12, -.2, .17), (1.1, .8, 1.25)
        update(parent, source)
        with pose(host):
            host.parent, host.matrix_parent_inverse = parent, Matrix.Identity(4)
            host.location, host.rotation_euler, host.scale = (-.8, .5, -.3), (.26, -.37, .42), (.65, 1.8, 1.15)
            update(host)
            posed = probe.take('fixture-shear-base', 'Base Curves', changes)
            detail = authored_evidence(source, posed)
            check('fixture.full_source_and_host_shear_world_contract', detail['passed'], detail)
            surface = probe.take('fixture-shear-surface', 'Geometry', changes)
            center = probe.take('fixture-shear-final-curves', 'Surface Curves', changes)
            detail = rings(surface, center)
            check('fixture.shear_actual_world_circular_rings', detail['passed'], detail)
            posed_noise = probe.take('fixture-shear-noise', 'Surface Curves', dict(changes, **{'Surface Strength': 1.}))
            host.location += Vector((.5, -.3, .2))
            host.rotation_euler.z += .27
            host.scale = (-1.3, .6, 1.9)
            update(host)
            negative = probe.take('fixture-negative-host', 'Base Curves', changes)
            error = maximum_delta(posed, negative, ('co', 'pgx_base_radius'))
            check('fixture.host_only_negative_transform_does_not_move_world_curve', error <= 3e-5, {'maximum_error': error})
            surface = probe.take('fixture-negative-host-surface', 'Geometry', changes)
            center = probe.take('fixture-negative-host-final-curves', 'Surface Curves', changes)
            detail = rings(surface, center)
            check('fixture.negative_host_actual_world_circular_rings', detail['passed'], detail)
            negative_noise = probe.take('fixture-negative-host-noise', 'Surface Curves', dict(changes, **{'Surface Strength': 1.}))
            noise_error = maximum_delta(posed_noise, negative_noise, ('co', 'pgx_radius'))
            check('fixture.host_only_transform_preserves_noise', noise_error <= 3e-5,
                  {'maximum_center_or_radius_error': noise_error})
            source.scale.x *= -1.
            update(source)
            negative_source = probe.take('fixture-negative-source', 'Base Curves', changes)
            detail = authored_evidence(source, negative_source)
            check('fixture.negative_source_transform_preserves_world_contract', detail['passed'], detail)
            negative_source_mesh = probe.take('fixture-negative-source-mesh', 'Geometry', changes)
            negative_source_curve = probe.take('fixture-negative-source-surface-curves', 'Surface Curves', changes)
            detail = rings(negative_source_mesh, negative_source_curve)
            check('fixture.negative_source_actual_circular_world_rings', detail['passed'], detail)
            io = importlib.import_module('curve_io')
            objects_before_export = set(bpy.data.objects.keys())
            native_shear_copy = io.export_editable(source, name='QA_Unified_NativeShearCopy')
            try:
                update(native_shear_copy)
                matrix_error = float(np.abs(np.asarray(native_shear_copy.matrix_world) -
                                            np.asarray(source.matrix_world)).max())
                check('fixture.native_export_preserves_full_source_shear_matrix', matrix_error <= 2e-6,
                      {'maximum_matrix_element_error': matrix_error})
                native_copy_curve = probe.take('fixture-native-shear-export-base', 'Base Curves',
                                               dict(changes, **{'Curve': native_shear_copy}))
                reference_axes = {str(identity): {'points': axis['co'],
                    'radii': attr(negative_source, 'pgx_base_radius')[axis['index']]}
                    for identity, axis in axes(negative_source).items()}
                detail = baseline_evidence(native_copy_curve, reference_axes)
                check('fixture.native_shear_export_world_curve_and_radius_roundtrip', detail['passed'], detail)
                noisy_source = probe.take('fixture-native-shear-before-noise', 'Surface Curves',
                                          dict(changes, **{'Surface Strength': .8}))
                noisy_copy = probe.take('fixture-native-shear-copy-noise', 'Surface Curves',
                                        dict(changes, **{'Curve': native_shear_copy, 'Surface Strength': .8}))
                reference_axes = {str(identity): {'points': axis['co'],
                    'radii': attr(noisy_source, 'pgx_radius')[axis['index']]}
                    for identity, axis in axes(noisy_source).items()}
                copied_final = dict(noisy_copy)
                copied_final['attrs'] = dict(noisy_copy['attrs'])
                copied_final['attrs']['pgx_base_radius'] = attr(noisy_copy, 'pgx_radius')
                detail = baseline_evidence(copied_final, reference_axes)
                check('fixture.native_shear_export_preserves_noise_frame', detail['passed'], detail)
            finally:
                copied_data = native_shear_copy.data
                for created_name in set(bpy.data.objects.keys()) - objects_before_export:
                    bpy.data.objects.remove(bpy.data.objects[created_name], do_unlink=True)
                if copied_data.users == 0:
                    bpy.data.curves.remove(copied_data)
            host.scale = (0., 1., 1.)
            update(host)
            singular = probe.take('fixture-singular-host', 'Geometry', changes)
            check('fixture.singular_host_empty_finite', len(singular['co']) == 0 and singular['finite'])
        source.parent, source.matrix_parent_inverse, source.matrix_basis = None, Matrix.Identity(4), Matrix.Identity(4)
        update(source)
        check('fixture.author_data_unchanged', raw_curve(source) == raw)
        io = importlib.import_module('curve_io')
        native_copy = io.export_editable(source, name='QA_Unified_NativeCopy')
        try:
            check('fixture.native_curve_export_preserves_bezier_handles_and_radius', raw_curve(native_copy) == raw_curve(source))
        finally:
            native_data = native_copy.data
            bpy.data.objects.remove(native_copy, do_unlink=True)
            if native_data.users == 0:
                bpy.data.curves.remove(native_data)
        # Surface noise is keyed by a continuous coordinate field.  A separate
        # spline appended or reordered cannot reshuffle existing branch noise.
        noisy_changes = dict(changes, **{'Surface Strength': 1.})
        before = probe.take('fixture-topology-before', 'Surface Curves', noisy_changes)
        with pose(source):
            source.location, source.rotation_euler = (.8, -.6, .3), (.13, -.18, .37)
            update(source)
            moved = probe.take('fixture-rigid-source-noise', 'Surface Curves', noisy_changes)
            before_factor = attr(before, 'pgx_radius') / attr(before, 'pgx_base_radius')
            moved_factor = attr(moved, 'pgx_radius') / attr(moved, 'pgx_base_radius')
            error = float(np.abs(before_factor - moved_factor).max())
            check('fixture.rigid_source_motion_carries_noise', error <= 1e-5, {'maximum_factor_error': error})
        with curve_copy(source) as data:
            spline = data.splines.new('POLY')
            spline.points.add(1)
            spline.points[0].co, spline.points[1].co = (4., 0., 0., 1.), (4.2, .2, 1., 1.)
            update(source)
            added = probe.take('fixture-add-unrelated-spline', 'Surface Curves', noisy_changes)
            errors = []
            for identity in axes(before):
                a, b = axes(before)[identity]['index'], axes(added)[identity]['index']
                errors.append(float(np.abs(attr(before, 'pgx_radius')[a] - attr(added, 'pgx_radius')[b]).max()))
            check('fixture.adding_spline_does_not_reseed_existing_noise', max(errors) <= 2e-6, {'maximum_error': max(errors)})
        original_data = source.data
        reordered_data = bpy.data.curves.new('QA_Unified_Reordered', 'CURVE')
        reordered_data.dimensions, reordered_data.resolution_u = '3D', original_data.resolution_u
        for original_spline in reversed(list(original_data.splines)):
            copy_spline(reordered_data, original_spline)
        source.data = reordered_data
        update(source)
        try:
            reordered = probe.take('fixture-reordered-splines', 'Surface Curves', noisy_changes)
            before_axes, after_axes = axes(before), axes(reordered)
            errors = []
            for identity, prior in before_axes.items():
                current = after_axes[len(before_axes) - identity - 1]
                errors.append(float(np.linalg.norm(prior['co'] - current['co'], axis=1).max()))
                errors.append(float(np.abs(attr(before, 'pgx_radius')[prior['index']] -
                                           attr(reordered, 'pgx_radius')[current['index']]).max()))
            check('fixture.reordering_splines_does_not_reseed_noise', max(errors) <= 2e-6,
                  {'maximum_center_or_radius_error': max(errors)})
        finally:
            source.data = original_data
            update(source)
            bpy.data.curves.remove(reordered_data)
        for quality in (0, 2):
            changed_quality = probe.take('fixture-quality-' + str(quality), 'Surface Curves',
                                         dict(noisy_changes, **{'Quality': quality}))
            detail = noise_at_common_samples(before, changed_quality)
            check('fixture.quality-' + str(quality) + '.does_not_reseed_noise', detail['passed'], detail)
        empty = probe.take('fixture-empty-input', 'Geometry', dict(zero, **{'Curve': None}))
        check('fixture.empty_source_empty_mesh', len(empty['co']) == 0 and empty['finite'])


def stale_radius_checks(probe, check):
    """An author node can change Radius after an old cached attribute was made."""
    curve = bpy.data.curves.new('QA_StaleRadius', 'CURVE')
    curve.dimensions = '3D'
    spline = curve.splines.new('POLY')
    spline.points.add(1)
    spline.points[0].co, spline.points[1].co = (0., 0., 0., 1.), (0., 0., 2., 1.)
    source = bpy.data.objects.new('QA_StaleRadius', curve)
    bpy.context.scene.collection.objects.link(source)
    group = bpy.data.node_groups.new('QA_StaleRadius', 'GeometryNodeTree')
    group.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Curves', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    inp, out = group.nodes.new('NodeGroupInput'), group.nodes.new('NodeGroupOutput')
    stale = group.nodes.new('GeometryNodeStoreNamedAttribute')
    stale.data_type, stale.domain = 'FLOAT', 'POINT'
    stale.inputs['Name'].default_value, stale.inputs['Value'].default_value = 'pgx_native_radius', .01
    fresh = group.nodes.new('GeometryNodeSetCurveRadius')
    fresh.inputs['Radius'].default_value = .7
    group.links.new(inp.outputs['Geometry'], stale.inputs['Geometry'])
    group.links.new(stale.outputs['Geometry'], fresh.inputs['Curve'])
    group.links.new(fresh.outputs['Curve'], out.inputs['Geometry'])
    group.links.new(fresh.outputs['Curve'], out.inputs['Curves'])
    modifier = source.modifiers.new('QA_StaleRadius', 'NODES')
    modifier.node_group = group
    update(source)
    exported = None
    try:
        record = probe.take('author-node-radius-overrides-stale-cache', 'Base Curves',
                             {'Curve': source, 'Quality': 1, 'Surface Strength': 0.})
        row = next(iter(axes(record).values()))
        _, length = arc(row['co'])
        distance, _ = arc(row['co'])
        expected = .025 * 2. * (.08 + .92 * (1. - distance / length)) * .7
        error = float(np.abs(attr(record, 'pgx_base_radius')[row['index']] - expected).max())
        multiplier_error = float(np.abs(attr(record, 'pgx_native_radius') - .7).max())
        check('fixture.native_radius_field_overrides_stale_named_attribute', error <= 2e-6 and multiplier_error <= 2e-6,
              {'maximum_base_radius_error': error, 'maximum_multiplier_error': multiplier_error,
               'stale_cached_multiplier': .01, 'author_node_multiplier': .7})
        exported = importlib.import_module('curve_io').export_editable(source, name='QA_StaleRadius_Export')
        radius = np.asarray([p.radius for s in exported.data.splines for p in s.points], dtype=float)
        check('fixture.export_reads_current_native_radius_after_author_nodes', bool(len(radius))
              and float(np.abs(radius - .7).max()) <= 2e-6,
              {'point_count': len(radius), 'minimum_multiplier': float(radius.min()), 'maximum_multiplier': float(radius.max())})
    finally:
        if exported:
            exported_data = exported.data
            bpy.data.objects.remove(exported, do_unlink=True)
            if exported_data.users == 0:
                bpy.data.curves.remove(exported_data)
        bpy.data.objects.remove(source, do_unlink=True)
        bpy.data.curves.remove(curve)
        bpy.data.node_groups.remove(group)


def nurbs_checks(probe, check):
    """Exact rational quadratic quarter circle, independently known arc/radius."""
    curve = bpy.data.curves.new('QA_NurbsQuarterCircle', 'CURVE')
    curve.dimensions, curve.resolution_u = '3D', 256
    spline = curve.splines.new('NURBS')
    spline.points.add(2)
    spline.order_u, spline.use_endpoint_u = 3, True
    for point, co in zip(spline.points, [(1., 0., 0., 1.), (1., 1., 0., np.sqrt(.5)), (0., 1., 0., 1.)]):
        point.co, point.radius = co, 1.
    source = bpy.data.objects.new('QA_NurbsQuarterCircle', curve)
    bpy.context.scene.collection.objects.link(source)
    update(source)
    try:
        actual = probe.take('fixture-rational-nurbs', 'Base Curves',
                            {'Curve': source, 'Quality': 1, 'Surface Strength': 0.})
        row = next(iter(axes(actual).values()))
        u = np.linspace(0., 1., len(row['co']))
        theta = u * np.pi / 2.
        expected_co = np.column_stack((np.cos(theta), np.sin(theta), np.zeros(len(u))))
        expected_radius = .025 * (np.pi / 2.) * (.08 + .92 * (1. - u))
        center_error = float(np.linalg.norm(row['co'] - expected_co, axis=1).max())
        radius_error = float(np.abs(attr(actual, 'pgx_base_radius')[row['index']] - expected_radius).max())
        check('fixture.rational_nurbs_world_curve_and_length_profile', center_error <= 1e-5 * np.sqrt(2.)
              and radius_error <= 1e-6,
              {'maximum_center_error': center_error, 'maximum_radius_error': radius_error,
               'independent_reference': 'Rational quadratic unit quarter circle; true length pi/2'})
    finally:
        bpy.data.objects.remove(source, do_unlink=True)
        bpy.data.curves.remove(curve)


def roundtrip_checks(row, probe, source, check):
    io = importlib.import_module('curve_io')
    frozen = io.export_editable(source, name='QA_Unified_Frozen')
    host = probe.obj
    actual_source = parameters(probe.modifier)['Curve']
    try:
        original = raw_curve(frozen)
        contract = source_contract(frozen)
        check('roundtrip.manifest_surface_not_applied', contract.get('surface_applied') is False, contract)
        changes = {'Surface Seed': 53, 'Surface Strength': .8, 'Quality': 1}
        before = probe.take('roundtrip-program', 'Geometry', dict(changes, **{'Curve': source}))
        after = probe.take('roundtrip-frozen', 'Geometry', dict(changes, **{'Curve': frozen}))
        error = maximum_delta(before, after)
        original_curve = probe.take('roundtrip-program-final-curves', 'Surface Curves', dict(changes, **{'Curve': source}))
        edited_curve = probe.take('roundtrip-frozen-final-curves', 'Surface Curves', dict(changes, **{'Curve': frozen}))
        expected = {}
        for identity, axis in axes(original_curve).items():
            expected[str(identity)] = {'points': axis['co'],
                                      'radii': attr(original_curve, 'pgx_radius')[axis['index']]}
        compared = dict(edited_curve)
        compared['attrs'] = dict(edited_curve['attrs'])
        compared['attrs']['pgx_base_radius'] = attr(edited_curve, 'pgx_radius')
        compared, mappings = relabel_by_geometry(compared, expected)
        detail = baseline_evidence(compared, expected)
        detail['maximum_world_mesh_vertex_error_same_order'] = error
        detail['author_spline_correspondence'] = mappings
        check('roundtrip.no_edit_surface_and_noise_preserved', detail['passed'], detail)
        check('roundtrip.export_is_poly_snapshot', bool(frozen.data.splines) and all(s.type == 'POLY' for s in frozen.data.splines))
        modifier = source.modifiers.get(row.get('curve_modifier', ''))
        if modifier:
            with state(modifier, {'Trunk Seed': 53, 'Trunk Strength': .8}):
                check('roundtrip.export_frozen_when_program_seed_changes', raw_curve(frozen) == original)
        io.set_surface_source(host, frozen)
        check('roundtrip.use_edited_curve_selects_same_surface', parameters(probe.modifier)['Curve'] == frozen)
        baseline = probe.take('roundtrip-before-edit', 'Geometry', changes)
        spline = frozen.data.splines[0]
        spline.points[min(1, len(spline.points) - 1)].co.x += .24
        spline.points[0].radius *= 1.35
        update(frozen)
        changed = probe.take('roundtrip-after-edit', 'Geometry', changes)
        check('roundtrip.authored_position_and_radius_edit_live', maximum_delta(baseline, changed) > 1e-3)
        count = len(frozen.data.splines)
        spline = frozen.data.splines.new('POLY')
        spline.points.add(1)
        spline.points[0].co, spline.points[1].co = (0., 1., 0., 1.), (.2, 1.5, 1., 1.)
        update(frozen)
        added = probe.take('roundtrip-added-spline', 'Base Curves', {'Quality': 1})
        check('roundtrip.add_spline_is_live', len(axes(added)) == count + 1)
        io.restore_source(host)
        check('roundtrip.restore_preserves_edited_copy', parameters(probe.modifier)['Curve'] == source and frozen.name in bpy.data.objects)
    finally:
        io.set_surface_source(host, actual_source)
        data = frozen.data
        bpy.data.objects.remove(frozen, do_unlink=True)
        if data.users == 0:
            bpy.data.curves.remove(data)


def embedded_tools_checks(row, probe, source, check):
    """Exercise the delivered Text and Blender operators, not only Python APIs."""
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    host, modifier = probe.obj, probe.modifier
    namespace = {'__name__': '__main__', '__file__': 'PCGU_Tools.py'}
    created = []
    initial_source = parameters(modifier)['Curve']
    try:
        exec(compile(bpy.data.texts['PCGU_Tools.py'].as_string(), 'PCGU_Tools.py', 'exec'), namespace)
        check('embedded_tools.operator_classes_registered', all(
            getattr(cls, 'is_registered', False) for cls in namespace['CLASSES']))
        bpy.context.scene.pcgu_surface_target = host
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        host.hide_set(False)
        host.select_set(True)
        bpy.context.view_layer.objects.active = host
        before = set(bpy.data.objects.keys())
        exported = bpy.ops.pcgu.export_editable()
        created = [bpy.data.objects[name] for name in set(bpy.data.objects.keys()) - before]
        copied = bpy.context.active_object
        check('embedded_tools.export_button_creates_and_uses_independent_curve',
              exported == {'FINISHED'} and copied in created and copied.type == 'CURVE'
              and copied.data != source.data and parameters(modifier)['Curve'] == copied,
              {'operator_result': sorted(exported), 'created': [obj.name for obj in created]})
        copied_identity = raw_curve(copied)
        restored = bpy.ops.pcgu.restore_program()
        check('embedded_tools.restore_button_keeps_editable_copy', restored == {'FINISHED'}
              and parameters(modifier)['Curve'] == source and copied.name in bpy.data.objects
              and raw_curve(copied) == copied_identity, {'operator_result': sorted(restored)})
        # The active object is still the independent curve after restoration.
        used = bpy.ops.pcgu.use_curve()
        check('embedded_tools.use_active_curve_button', used == {'FINISHED'}
              and parameters(modifier)['Curve'] == copied, {'operator_result': sorted(used)})
        restored = bpy.ops.pcgu.restore_program()
        check('embedded_tools.final_restore', restored == {'FINISHED'} and parameters(modifier)['Curve'] == source)
        check('embedded_tools.auto_execution_preference_unchanged', not bpy.context.preferences.filepaths.use_scripts_auto_execute)
    finally:
        importlib.import_module('curve_io').set_surface_source(host, initial_source)
        for obj in created:
            if obj.name in bpy.data.objects:
                data = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                if data and data.users == 0 and isinstance(data, bpy.types.Curve):
                    bpy.data.curves.remove(data)
        if namespace.get('unregister'):
            namespace['unregister']()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--asset', action='append')
    parser.add_argument('--skip-random-matrix', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Fresh saved background candidate with --disable-autoexec required')
    report = (ROOT / args.report).resolve()
    if report.exists() or not report.is_relative_to(DIRECTORY / 'reports'):
        raise ValueError('Fresh unified reports path required')
    candidate = Path(bpy.data.filepath).resolve()
    candidate_sha = sha(candidate)
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    baseline_path = DIRECTORY / 'reports/source-baselines.json'
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
    checks, probes = [], []

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=str), flush=True)

    try:
        recipes = manifest['recipes']
        selected = sorted(set(recipes).intersection(args.asset or recipes))
        check('four_accepted_recipe_families', set(recipes) == set(LEADERS), sorted(recipes))
        shared_groups = {entry['surface_group'] for entry in recipes.values()}
        check('one_shared_surface_group', len(shared_groups) == 1, sorted(shared_groups))
        for key, row in recipes.items():
            contract = source_contract(bpy.data.objects[row['curve_object']])
            profile = contract.get('profile', {})
            noise_transform = contract.get('noise_transform', [])
            check(key + '.versioned_multiplier_curve_contract',
                  contract.get('contract_version') == 'pcg-unified-curves-v1'
                  and profile.get('version') == 'length-taper-v1' and profile.get('k') == .025
                  and profile.get('tip_ratio') == .08 and contract.get('surface_applied') is False
                  and contract.get('units') == 'world-meters' and len(noise_transform) == 16
                  and np.isfinite(noise_transform).all(), contract)
        for name, entry in baseline['sources'].items():
            check('protected_source_snapshot.' + name, sha(ROOT / entry['path']) == entry['sha256'])
        smooth = baseline['random_manifest'].get('smooth_normal_reference', {})
        smooth_path = ROOT / smooth['library']
        check('personal_smooth_normal_reference_file_unchanged', sha(smooth_path) == smooth['sha256'])
        from pcg.core.signatures import tree_signature
        preserved = bpy.data.node_groups.get(smooth['group'])
        with bpy.data.libraries.load(str(smooth_path), link=False) as (available, loaded):
            smooth_name = smooth['group'] if smooth['group'] in available.node_groups else available.node_groups[0]
            loaded.node_groups = [smooth_name]
        check('personal_smooth_normal_native_group_preserved', preserved is not None and
              tree_signature(preserved) == tree_signature(loaded.node_groups[0]))
        for key in selected:
            row = recipes[key]
            if not args.skip_random_matrix:
                generator_checks(key, row, baseline, check, probes)
            probe, source, host = surface_checks(key, row, check, probes)
            # A surface-only seed must not mutate the program's raw curve data.
            source_identity = raw_curve(source)
            probe.take(key + '.surface-only-change', 'Geometry', {'Surface Seed': 53, 'Surface Strength': 1.})
            check(key + '.surface_does_not_write_source_data', raw_curve(source) == source_identity)
            if key == selected[0]:
                fixture_checks(probe, check)
                stale_radius_checks(probe, check)
                nurbs_checks(probe, check)
                roundtrip_checks(row, probe, source, check)
                embedded_tools_checks(row, probe, source, check)
        handdrawn = manifest.get('handdrawn')
        check('handdrawn_single_curve_entry', isinstance(handdrawn, dict))
        if isinstance(handdrawn, dict):
            bpy.context.window.scene = bpy.data.scenes[handdrawn['scene']]
            source = bpy.data.objects[handdrawn['curve_object']]
            host = bpy.data.objects[handdrawn['surface_object']]
            probe = Probe(host, handdrawn['surface_modifier'])
            probes.append(probe)
            actual = probe.take('handdrawn-migration', 'Base Curves', {'Surface Strength': 0., 'Quality': 1})
            detail = baseline_evidence(actual, baseline['handdrawn']['axes'])
            check('handdrawn.seven_spline_migration', detail['passed'], detail)
            check('handdrawn.one_source_object_many_splines', source.type == 'CURVE' and len(source.data.splines) == 7)
            detail = profile_evidence(actual)
            check('handdrawn.point_multiplier_rule', detail['passed'], detail)
    except Exception:
        check('validation_completed', False, traceback.format_exc())
    check('candidate_disk_unchanged', sha(candidate) == candidate_sha)
    result = {'schema': 'pcg-plants.unified-curves-independent-validation.v1',
              'candidate': str(candidate), 'candidate_sha256': candidate_sha,
              'reader_sha256': sha(SCRIPT), 'helper_sha256': sha(SCRIPT.with_name('qa_helpers.py')),
              'source_baselines_sha256': sha(baseline_path),
              'checks': checks, 'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'failed': [c for c in checks if not c['passed']],
              'probes': [record for probe in probes for record in probe.records],
              'scope': 'Fresh saved native GN readback; independent numerical behavior, not visual approval; no blend save'}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                default=lambda value: value.item() if isinstance(value, np.generic) else str(value)), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Independent unified curve validation failed')


if __name__ == '__main__':
    main()
