"""Independent incremental QA for fixed wood roots and curve crown distribution.

The earlier formal file is an interface/source-data baseline, not an unchanged
wood geometry oracle: root direction changes are intentional. All candidate
edits are temporary RAM-only probes. No builder, engine or distribution imports.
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
from mathutils import Euler, Matrix

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True
from qa_helpers import (Probe, activate, actual_mesh, arc, attr, axes, compare,
                        curve_input, execute_text, maximum_delta, parameters,
                        plain, pose, raw_curve, set_parameters, sha, sockets,
                        transform, update)
import validate as prior

BASE = ROOT / 'Data/261018-PCG-Plants'
BASELINE = BASE / 'sources/random-distribution-v2/accepted-formal.blend'
KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')
DENSITY = 'Curve Segments per Unit'


def first(record, name, indices):
    return np.asarray(attr(record, name))[indices[0]]


def ordered_axes(record):
    """Original point order, rather than a potentially stale arc cache."""
    identities = attr(record, 'pgx_axis').astype(int)
    return {identity: np.flatnonzero(identities == identity)
            for identity in sorted(set(identities))}


def attachment_values(record):
    result = {}
    for identity, indices in ordered_axes(record).items():
        result[identity] = {'parent': int(first(record, 'pgx_parent_axis', indices)),
                            'attach': float(first(record, 'pgx_attachment_source_u', indices)),
                            'source': float(first(record, 'pgx_source_parent_u', indices)),
                            'root': record['co'][indices[0]]}
    return result


def profile(record):
    """Decode authoritative native Radius against actual current world chords."""
    radii = attr(record, 'pgx_base_radius')
    multiplier = attr(record, 'qa_native_radius')
    errors, lengths = [], []
    for identity, indices in ordered_axes(record).items():
        distance, length = arc(record['co'][indices])
        if length <= 1e-12:
            return {'passed': False, 'axis': identity, 'reason': 'Collapsed curve'}
        expected = .025 * length * (1. - .92 * distance / length) * multiplier[indices]
        errors.append(float(np.max(np.abs(expected - radii[indices]))))
        lengths.append(length)
    maximum = max(errors, default=float('inf'))
    return {'passed': bool(errors) and maximum <= 2e-6,
            'maximum_physical_radius_error': maximum, 'axes': len(errors),
            'minimum_world_length': min(lengths, default=0.)}


def parent_cap(record):
    """Measure radius at the saved source-u attachment on actual parent points."""
    rows = ordered_axes(record)
    radii = attr(record, 'pgx_base_radius')
    source_u = attr(record, 'pgx_source_u')
    failures, ratios = [], []
    for identity, indices in rows.items():
        parent = int(first(record, 'pgx_parent_axis', indices))
        if parent < 0:
            continue
        host = rows[parent]
        u = float(first(record, 'pgx_attachment_source_u', indices))
        expected_radius = float(np.interp(u, source_u[host], radii[host]))
        ratio = float(radii[indices[0]] / expected_radius) if expected_radius > 0 else float('inf')
        ratios.append(ratio)
        if not 0. < ratio <= .800002:
            failures.append({'axis': identity, 'parent': parent, 'ratio': ratio})
    return {'passed': bool(ratios) and not failures, 'roots': len(ratios),
            'maximum_child_parent_ratio': max(ratios, default=float('inf')), 'failed': failures}


def wood_checks(saved, baseline_references, check, probes):
    for key in KEYS:
        row = saved['recipes'][key]
        prior.scene_for(row)
        source = bpy.data.objects[row['curve_object']]
        cm = source.modifiers[row['curve_modifier']]
        original = parameters(cm)
        reader = Probe(source, cm.name)
        try:
            # Fixed attachment coordinates are distinct from a child's world root,
            # which may move when that child's parent branch bends.
            anchor_cases = []
            for seed, strength in ((7, 0.), (7, 1.), (53, 1.), (19, .5)):
                set_parameters(cm, {'Trunk Seed': 19, 'Trunk Strength': .65,
                                    'Branch Seed': seed, 'Branch Strength': strength, DENSITY: 4})
                record = reader.take(key + '.attachment.%s.%s' % (seed, strength), 'Reference Curves')
                values = attachment_values(record)
                anchor_cases.append(values)
                constant = all(np.ptp(attr(record, 'pgx_attachment_source_u')[indices]) <= 1e-7
                               for indices in ordered_axes(record).values())
                check(key + '.attachment.domain_constant.%s.%s' % (seed, strength), constant)
                check(key + '.attachment.equals_original_parent_parameter.%s.%s' % (seed, strength),
                      all(abs(value['attach'] - value['source']) <= 1e-7 for value in values.values()
                          if value['parent'] >= 0))
                cap = parent_cap(record)
                check(key + '.attachment.physical_parent_cap.%s.%s' % (seed, strength), cap['passed'], cap)
            base = anchor_cases[0]
            unchanged = all(set(case) == set(base) and all(
                abs(case[identity]['attach'] - value['attach']) <= 1e-7
                for identity, value in base.items()) for case in anchor_cases[1:])
            check(key + '.branch_random_keeps_all_parent_source_parameters', unchanged)
            first_level = [identity for identity, value in base.items()
                           if value['parent'] >= 0 and base[value['parent']]['parent'] < 0]
            root_error = max((float(np.linalg.norm(case[identity]['root'] - base[identity]['root']))
                              for case in anchor_cases[1:] for identity in first_level), default=float('inf'))
            check(key + '.branch_random_keeps_first_level_root_world_positions', root_error <= 5e-5,
                  {'first_level_axes': first_level, 'maximum_world_error': root_error})

            set_parameters(cm, original)
            reference_default = reader.take(key + '.root.default.reference', 'Reference Curves')
            baseline = baseline_references[key]
            reference_axes = ordered_axes(reference_default)
            baseline_axes = ordered_axes(baseline)
            relative_errors = []
            for identity, indices in reference_axes.items():
                if (int(first(reference_default, 'pgx_parent_axis', indices)) >= 0
                        and int(first(reference_default, 'pgx_is_leader', indices)) == 1):
                    old = baseline_axes[identity]
                    current_relative = reference_default['co'][indices] - reference_default['co'][indices[0]]
                    old_relative = baseline['co'][old] - baseline['co'][old[0]]
                    relative_errors.append(float(np.max(np.linalg.norm(current_relative - old_relative, axis=1)))
                                           if current_relative.shape == old_relative.shape else float('inf'))
            check(key + '.root_lock_does_not_straighten_child_leaders',
                  max(relative_errors, default=0.) <= 5e-5,
                  {'child_leader_axes': len(relative_errors), 'maximum_relative_shape_error': max(relative_errors, default=0.)})
            base_root = {identity: baseline['co'][baseline_axes[identity][0]].copy()
                         for identity, indices in reference_axes.items()
                         if int(first(reference_default, 'pgx_parent_axis', indices)) < 0}
            # Three semantic strengths and multiple seeds at the strongest setting;
            # density0 exercises the explicit minimum root point budget.
            for seed, strength in ((7, 0.), (19, .5), (7, 1.), (19, 1.), (53, 1.)):
                for density in (0, 1, 4):
                    set_parameters(cm, {'Trunk Seed': seed, 'Trunk Strength': strength,
                                        'Branch Seed': 19, 'Branch Strength': .65, DENSITY: density})
                    for output in ('Reference Curves', 'Curves'):
                        label = key + '.root.%s.%s.d%s.%s' % (seed, strength, density, output)
                        record = reader.take(label, output)
                        groups = ordered_axes(record)
                        local = transform(record['co'], source.matrix_world.inverted())
                        evidence, valid = [], record['finite']
                        for identity, indices in groups.items():
                            if int(first(record, 'pgx_parent_axis', indices)) >= 0:
                                continue
                            delta = local[indices[1]] - local[indices[0]] if len(indices) >= 2 else np.full(3, np.nan)
                            lateral = float(np.linalg.norm(delta[:2]))
                            length = float(np.linalg.norm(delta))
                            root_error = float(np.linalg.norm(record['co'][indices[0]] - base_root[identity]))
                            upright = len(indices) >= 3 and np.isfinite(delta).all() and delta[2] > 0. and lateral <= 2e-6 * max(length, 1.)
                            valid &= upright and root_error <= 2e-6
                            evidence.append({'axis': identity, 'points': len(indices), 'local_first_segment': delta.tolist(),
                                             'lateral': lateral, 'root_world_error': root_error})
                        check(label + '.root_positive_local_z', bool(evidence) and valid, evidence)
                        decoded = profile(record)
                        check(label + '.native_radius_decodes_actual_chord_profile', decoded['passed'], decoded)
            with pose(source):
                parent = bpy.data.objects.new('QA_RootConstraintParent', None)
                bpy.context.scene.collection.objects.link(parent)
                try:
                    parent.location, parent.rotation_euler, parent.scale = (.6, -.2, .3), (.2, -.3, .4), (1.7, .6, 1.4)
                    source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
                    source.location, source.rotation_euler, source.scale = (.4, -.2, .3), (.15, .23, -.18), (-1.2, .8, 1.1)
                    set_parameters(cm, {'Trunk Seed': 53, 'Trunk Strength': 1., DENSITY: 4})
                    update(parent, source)
                    for output in ('Reference Curves', 'Curves'):
                        record = reader.take(key + '.root-affine.' + output, output)
                        local = transform(record['co'], source.matrix_world.inverted())
                        segments = [local[indices[1]] - local[indices[0]]
                                    for indices in ordered_axes(record).values()
                                    if int(first(record, 'pgx_parent_axis', indices)) < 0]
                        check(key + '.root_local_z_survives_source_parent_affine.' + output,
                              bool(segments) and all(delta[2] > 0. and np.linalg.norm(delta[:2]) <= 2e-6 for delta in segments),
                              {'actual_local_root_segments': [delta.tolist() for delta in segments]})
                        decoded = profile(record)
                        check(key + '.affine_native_radius_profile.' + output, decoded['passed'], decoded)
                finally:
                    bpy.data.objects.remove(parent, do_unlink=True)
            print('WOOD CONSTRAINTS', key, flush=True)
        finally:
            set_parameters(cm, original)
            probes.extend(reader.records)


def source_curve_record(source):
    """Independent native centerline reader for ordinary author curves."""
    mesh = bpy.data.meshes.new('QA_DistributionReader_Mesh')
    obj = bpy.data.objects.new('QA_DistributionReader', mesh)
    bpy.context.scene.collection.objects.link(obj)
    group = bpy.data.node_groups.new('QA_DistributionReader', 'GeometryNodeTree')
    group.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    modifier = obj.modifiers.new('Reader', 'NODES'); modifier.node_group = group
    n, l = group.nodes, group.links
    out = n.new('NodeGroupOutput')
    info = n.new('GeometryNodeObjectInfo'); info.transform_space = 'ORIGINAL'
    info.inputs['Object'].default_value = source
    info.inputs['As Instance'].default_value = False
    separate = n.new('GeometryNodeSeparateComponents'); l.new(info.outputs['Geometry'], separate.inputs['Geometry'])
    geo = separate.outputs['Curve']
    for name, kind, domain, field in (
            ('qa_spline', 'INT', 'CURVE', n.new('GeometryNodeInputIndex').outputs[0]),
            ('qa_arc', 'FLOAT', 'POINT', n.new('GeometryNodeSplineParameter').outputs['Factor']),
            ('qa_tangent', 'FLOAT_VECTOR', 'POINT', n.new('GeometryNodeInputTangent').outputs['Tangent'])):
        store = n.new('GeometryNodeStoreNamedAttribute'); store.domain, store.data_type = domain, kind
        store.inputs['Name'].default_value = name
        l.new(geo, store.inputs['Geometry']); l.new(field, store.inputs['Value']); geo = store.outputs['Geometry']
    wire = n.new('GeometryNodeCurveToMesh'); l.new(geo, wire.inputs['Curve']); l.new(wire.outputs['Mesh'], out.inputs['Geometry'])
    try:
        record = actual_mesh(obj)
        # ObjectInfo ORIGINAL returns source-local positions, while the temporary
        # reader object is identity. Apply the real source matrix explicitly.
        record['co'] = transform(record['co'], source.matrix_world)
        return record
    finally:
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.node_groups.remove(group)
        bpy.data.meshes.remove(mesh)


def nearest_distance(points, curves):
    segments_a, segments_b = [], []
    for identity in np.unique(attr(curves, 'qa_spline')):
        co = curves['co'][attr(curves, 'qa_spline') == identity]
        segments_a.extend(co[:-1]); segments_b.extend(co[1:])
    a, b = np.asarray(segments_a), np.asarray(segments_b)
    vector = b - a
    denominator = np.maximum(np.einsum('ij,ij->i', vector, vector), 1e-20)
    result = []
    for point in points:
        fraction = np.clip(np.einsum('ij,ij->i', point - a, vector) / denominator, 0., 1.)
        result.append(float(np.min(np.linalg.norm(point - (a + fraction[:, None] * vector), axis=1))))
    return np.asarray(result)


def nearest_neighbor(points):
    if len(points) < 2:
        return np.empty(0)
    difference = points[:, None] - points[None, :]
    distance = np.linalg.norm(difference, axis=2)
    np.fill_diagonal(distance, np.inf)
    return distance.min(axis=1)


def generic_metrics(key, record, source, values, check):
    required = ('pcgp_current_anchor', 'pcgp_current_center', 'pcgp_current_tangent',
                'pcgp_current_arc', 'pcgp_forward', 'pcgp_instance_euler',
                'pcgp_anchor_id', 'pcgp_random')
    present = all(record['domains'].get(name) == 'POINT' and len(record['attrs'].get(name, ())) == len(record['co'])
                  for name in required)
    check(key + '.observable_crown_and_direction_fields', present,
          {'required': required, 'actual': sorted(record['attrs'])})
    if not present:
        return {}
    count = len(record['co'])
    current_arc = attr(record, 'pcgp_current_arc')
    starts = float(values['Crown Start'])
    valid_splines = sum(not spline.use_cyclic_u and len(spline.bezier_points if spline.type == 'BEZIER' else spline.points) >= 2
                        for spline in source.data.splines)
    check(key + '.explicit_candidate_budget', 2 * valid_splines <= count <= 240 * valid_splines,
          {'anchors': count, 'valid_splines': valid_splines, 'budget_per_spline': [2, 240]})
    check(key + '.mid_to_tip_parameter_coverage', count > 0 and float(current_arc.min()) >= starts - 2e-5
          and float(current_arc.max()) <= 1. + 2e-5 and np.ptp(current_arc) >= .5 * (1. - starts),
          {'minimum': float(current_arc.min()) if count else None, 'maximum': float(current_arc.max()) if count else None,
           'crown_start': starts})
    center = attr(record, 'pcgp_current_center')
    anchor = attr(record, 'pcgp_current_anchor')
    radial = anchor - center
    radius = np.linalg.norm(radial, axis=1)
    span = max(float(values['Prototype Span']) * float(values['Scale']), .03)
    check(key + '.true_volumetric_radial_extent', count > 0 and np.quantile(radius, .75) >= .2 * span,
          {'asset_span': span, 'radial_quantiles': np.quantile(radius, (0., .25, .5, .75, 1.)).tolist() if count else []})
    neighbors = nearest_neighbor(record['co'])
    check(key + '.spacing_suppresses_coincident_points', len(neighbors) > 0 and neighbors.min() > 1e-5,
          {'nearest_quantiles': np.quantile(neighbors, (0., .1, .5, .9, 1.)).tolist() if len(neighbors) else [],
           'asset_span': span})
    # Directly compare current-anchor diagnostics with actual Anchors geometry.
    anchor_world = transform(anchor, source.matrix_world)
    check(key + '.actual_anchor_geometry_matches_current_anchor',
          anchor_world.shape == record['co'].shape and np.max(np.linalg.norm(anchor_world - record['co'], axis=1)) <= 5e-5)
    forward, tangent = (prior._unit_rows(attr(record, name)) for name in ('pcgp_forward', 'pcgp_current_tangent'))
    outward = np.zeros_like(radial)
    nonzero = radius > 1e-8
    outward[nonzero] = radial[nonzero] / radius[nonzero, None]
    target = outward * (1. - float(values['Direction Bias'])) + tangent * float(values['Direction Bias']) + (0., 0., .2)
    target = prior._unit_rows(target)
    alignment = np.einsum('ij,ij->i', forward, target)
    # Merged candidates may average neighboring frames, so direction must stay in
    # the intended outward/growth hemisphere, not match one implementation formula.
    check(key + '.forward_follows_outward_growth_hemisphere', np.quantile(alignment, .05) > .5,
          {'alignment_quantiles': np.quantile(alignment, (0., .05, .5, 1.)).tolist()})
    euler = attr(record, 'pcgp_instance_euler')
    applied = np.asarray([Euler(tuple(value), 'XYZ').to_matrix().col[2][:] for value in euler])
    applied = prior._unit_rows(applied)
    direction_error = float(np.max(np.linalg.norm(applied - forward, axis=1)))
    check(key + '.instance_euler_actually_points_forward', direction_error <= 5e-5,
          {'maximum_direction_error': direction_error})
    curves = source_curve_record(source)
    distances = nearest_distance(record['co'], curves)
    return {'anchors': count, 'radial_quantiles': np.quantile(radius, (0., .5, 1.)).tolist(),
            'nearest_curve_distance_quantiles': np.quantile(distances, (0., .5, 1.)).tolist(),
            'nearest_neighbor_quantiles': np.quantile(neighbors, (0., .5, 1.)).tolist()}


def generic_checks(saved, check, probes):
    row = saved['handdrawn']
    prior.scene_for(row)
    source, host, leaf = (bpy.data.objects[row[name]] for name in ('curve_object', 'surface_object', 'foliage_object'))
    fm, sm = leaf.modifiers[row['foliage_modifier']], host.modifiers[row['surface_modifier']]
    values, surface_values = parameters(fm), parameters(sm)
    lp = Probe(leaf, fm.name)
    metrics = {}
    original_data = source.data
    try:
        check('generic.new_common_parameters', all(name in sockets(fm.node_group)
              for name in ('Crown Start', 'Crown Width', 'Direction Bias', 'Prototype Span')))
        check('generic.handdrawn_uses_curve_distribution', values['Binding Mode'] == 2)
        set_parameters(fm, {'Foliage Strength': 0., 'Foliage Seed': 7, 'Density': 1., 'Debug View': 0})
        zero7, anchors = lp.take('generic.zero7'), lp.take('generic.anchors', 'Anchors')
        metrics['default'] = generic_metrics('generic.default', anchors, source, parameters(fm), check)
        check('generic.default_realized_mesh_nonempty_finite', zero7['finite'] and zero7['polygons'] > 0)
        ids = attr(zero7, 'pcgp_anchor_id')
        check('generic.density1_instances_cover_all_candidate_anchors',
              set(map(int, ids)) == set(map(int, attr(anchors, 'pcgp_anchor_id'))),
              {'realized_groups': len(np.unique(ids)), 'anchors': len(anchors['co'])})
        set_parameters(fm, {'Foliage Seed': 53})
        zero53 = lp.take('generic.zero53')
        check('generic.strength0_seed_invariant', maximum_delta(zero7, zero53) == 0.)
        set_parameters(fm, {'Density': .45, 'Foliage Seed': 7})
        sparse7, sparse_anchors = lp.take('generic.sparse7'), lp.take('generic.sparse-anchors', 'Anchors')
        set_parameters(fm, {'Foliage Seed': 53})
        sparse53 = lp.take('generic.sparse53')
        check('generic.partial_density_seed_invariant_at_zero_strength', maximum_delta(sparse7, sparse53) == 0.)
        check('generic.partial_density_reduces_realized_geometry', 0 < len(sparse7['co']) < len(zero7['co']))
        check('generic.density_keeps_candidate_anchors', maximum_delta(anchors, sparse_anchors) == 0.
              and np.array_equal(attr(anchors, 'pcgp_anchor_id'), attr(sparse_anchors, 'pcgp_anchor_id')))
        set_parameters(fm, {'Density': 0.})
        empty, zero_density_anchors = lp.take('generic.empty'), lp.take('generic.empty-anchors', 'Anchors')
        check('generic.density0_empty_geometry_with_all_anchors', empty['polygons'] == 0 and len(empty['co']) == 0
              and maximum_delta(anchors, zero_density_anchors) == 0.)
        set_parameters(fm, {'Density': 1., 'Foliage Strength': 1., 'Foliage Seed': 7})
        random7, random_anchor7 = lp.take('generic.random7'), lp.take('generic.random7-anchors', 'Anchors')
        set_parameters(fm, {'Foliage Seed': 53})
        random53, random_anchor53 = lp.take('generic.random53'), lp.take('generic.random53-anchors', 'Anchors')
        metrics['random53'] = generic_metrics('generic.random53', random_anchor53, source, parameters(fm), check)
        # Hausdorff-like nearest sample distance allows spacing suppression to
        # change point count without treating a shape mismatch as proof of motion.
        a, b = random_anchor7['co'], random_anchor53['co']
        nearest = np.min(np.linalg.norm(a[:, None] - b[None, :], axis=2), axis=1)
        span = max(float(values['Prototype Span']) * float(values['Scale']), .03)
        check('generic.seed_rebuilds_volumetric_distribution', random7['finite'] and random53['finite']
              and len(a) > 0 and len(b) > 0 and float(np.median(nearest)) > .05 * span,
              {'median_nearest_seed_shift': float(np.median(nearest)), 'asset_span': span})
        set_parameters(sm, {'Surface Seed': 53, 'Surface Strength': 1., 'Curve Segments': 0, 'Radial Segments': 3})
        check('generic.surface_controls_do_not_change_foliage', maximum_delta(random53, lp.take('generic.after-surface-controls')) == 0.)
        set_parameters(sm, surface_values)
        before = lp.take('generic.before-host-affine')
        with pose(leaf):
            leaf.location, leaf.rotation_euler, leaf.scale = (2., -.7, 1.), (.3, -.2, .5), (-1.2, .6, 1.4)
            update(leaf)
            after = lp.take('generic.host-affine')
            check('generic.host_affine_preserves_world_positions', maximum_delta(before, after) <= 5e-5)
        before = lp.take('generic.before-source-affine')
        old_source, old_host = source.matrix_world.copy(), leaf.matrix_world.copy()
        with pose(source), pose(leaf):
            parent = bpy.data.objects.new('QA_GenericSourceParent', None)
            bpy.context.scene.collection.objects.link(parent)
            try:
                parent.location, parent.rotation_euler, parent.scale = (.6, -.2, .3), (.2, -.3, .4), (1.7, .6, 1.4)
                source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
                source.location, source.rotation_euler, source.scale = (.4, -.2, .3), (.15, .23, -.18), (-1.2, .8, 1.1)
                leaf.location, leaf.rotation_euler, leaf.scale = (-.7, 1., .5), (.1, .3, -.2), (.8, -1.1, 1.4)
                update(parent, source, leaf)
                after = lp.take('generic.source-parent-affine')
                affine = source.matrix_world @ old_source.inverted()
                expected = transform(before['co'], affine)
                position_error = float(np.max(np.linalg.norm(after['co'] - expected, axis=1))) if after['co'].shape == expected.shape else float('inf')
                check('generic.source_parent_affine_applied_once', position_error <= 5e-5, {'maximum_world_error': position_error})
                normal_before = prior._world_leaf_normals(before, old_host)
                expected_normals = prior._unit_rows(normal_before @ np.linalg.inv(np.asarray(affine)[:3, :3]))
                actual_normals = prior._world_leaf_normals(after, leaf.matrix_world)
                normal_error = float(np.max(np.linalg.norm(actual_normals - expected_normals, axis=1))) if actual_normals.shape == expected_normals.shape else float('inf')
                check('generic.source_parent_inverse_transpose_normals', normal_error <= 5e-5, {'maximum_world_normal_error': normal_error})
            finally:
                bpy.data.objects.remove(parent, do_unlink=True)
        # A far new spline must not invalidate all previous source-local slots.
        source.data = original_data.copy()
        set_parameters(fm, {'Foliage Strength': 0., 'Foliage Seed': 7})
        base_anchor = lp.take('generic.before-new-spline', 'Anchors')
        added = source.data.splines.new('POLY'); added.points.add(2)
        for point, co in zip(added.points, ((10., 0., 0.), (10.3, 0., 1.), (10.1, 0., 2.))):
            point.co, point.radius = (*co, 1.), .5
        update(source)
        grown = lp.take('generic.after-new-spline', 'Anchors')
        old_ids, new_ids = attr(base_anchor, 'pcgp_anchor_id'), attr(grown, 'pcgp_anchor_id')
        lookup = {int(value): index for index, value in enumerate(new_ids)}
        stable = all(int(value) in lookup for value in old_ids)
        error = max((float(np.linalg.norm(base_anchor['co'][index] - grown['co'][lookup[int(value)]]))
                     for index, value in enumerate(old_ids) if int(value) in lookup), default=float('inf'))
        check('generic.new_independent_spline_adds_candidates_without_redrawing_existing',
              len(grown['co']) > len(base_anchor['co']) and stable and error <= 5e-5,
              {'before': len(base_anchor['co']), 'after': len(grown['co']), 'all_old_ids_retained': stable,
               'maximum_previous_anchor_error': error})
    finally:
        disposable = source.data
        source.data = original_data
        if disposable != original_data:
            bpy.data.curves.remove(disposable)
        set_parameters(fm, values); set_parameters(sm, surface_values)
        update(source, host, leaf)
        probes.extend(lp.records)
    return metrics


def random_apply_check(saved, check, probes):
    row = saved['recipes']['Mondstadt']
    prior.scene_for(row)
    source, host, leaf = (bpy.data.objects[row[name]] for name in ('curve_object', 'surface_object', 'foliage_object'))
    cm, fm = source.modifiers[row['curve_modifier']], leaf.modifiers[row['foliage_modifier']]
    set_parameters(cm, {'Trunk Seed': 19, 'Trunk Strength': .65, 'Branch Seed': 53, 'Branch Strength': .7})
    set_parameters(fm, {'Foliage Seed': 53, 'Foliage Strength': .7, 'Density': .7, 'Debug View': 0})
    lp, sp = Probe(leaf, fm.name), Probe(host, row['surface_modifier'])
    before_leaf, before_surface = lp.take('random-apply.before-leaf'), sp.take('random-apply.before-surface')
    before_anchors = lp.take('random-apply.before-anchors', 'Anchors')
    check('random_apply.explicit_base_binding_arc_available', 'pcgp_binding_arc' in before_anchors['attrs'])
    activate(leaf)
    apply = execute_text('Apply_Editable_Curve.py')
    update(source, host, leaf)
    after_leaf, after_surface = lp.take('random-apply.after-leaf'), sp.take('random-apply.after-surface')
    check('random_apply.actual_embedded_apply_preserves_random_foliage', apply['error'] is None
          and maximum_delta(before_leaf, after_leaf) <= 5e-5,
          {'error': apply['error'], 'maximum_world_position_error': maximum_delta(before_leaf, after_leaf)})
    check('random_apply.actual_embedded_apply_preserves_wood', maximum_delta(before_surface, after_surface) <= 5e-5)
    backup = source.get('pgx_program_backup')
    activate(leaf)
    restore = execute_text('Restore_Program_Curve.py')
    check('random_apply.restore_returns_both_hosts_to_live_program', restore['error'] is None
          and curve_input(host)[1] == curve_input(leaf)[1] == backup, {'error': restore['error']})
    check('random_apply.restore_keeps_same_random_foliage', maximum_delta(before_leaf, lp.take('random-apply.after-restore')) <= 5e-5)
    probes.extend(lp.records + sp.records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--baseline', default=str(BASELINE))
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    candidate, baseline, report = (Path(value).resolve() for value in (args.candidate, args.baseline, args.report))
    if not bpy.app.background or not candidate.is_file() or not baseline.is_file() or report.exists() or not report.is_relative_to(BASE / 'reports'):
        raise ValueError('Existing baseline/candidate in background and fresh Plants report required')
    checks, probes, observations = [], [], {}
    identities = {str(path): sha(path) for path in (candidate, baseline)}

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=plain), flush=True)

    def section(label, function):
        try:
            return function()
        except Exception:
            check(label + '.completed', False, traceback.format_exc())
            return None

    bpy.ops.wm.open_mainfile(filepath=str(baseline), use_scripts=False)
    baseline_manifest = prior.manifest()
    baseline_interfaces = prior.wood_interfaces(baseline_manifest)
    baseline_references = {}
    for key in KEYS:
        row = baseline_manifest['recipes'][key]
        prior.scene_for(row)
        baseline_references[key] = Probe(bpy.data.objects[row['curve_object']], row['curve_modifier']).take('baseline.' + key, 'Reference Curves')
    bpy.ops.wm.open_mainfile(filepath=str(candidate), use_scripts=False)
    saved = prior.manifest()
    interfaces = prior.wood_interfaces(saved)
    for key, before in baseline_interfaces.items():
        check('interface.' + key + '.current_user_state_preserved', interfaces[key] == before)
    section('structure', lambda: prior.structure_checks(saved, check))
    section('wood_constraints', lambda: wood_checks(saved, baseline_references, check, probes))
    observations['generic'] = section('generic', lambda: generic_checks(saved, check, probes))
    # Reuse established behavior readers without the intentionally obsolete
    # whole-wood equality oracle from the previous formal revision.
    default_wood = {}
    for key in KEYS:
        row = saved['recipes'][key]
        prior.scene_for(row)
        default_wood[key + '.default.surface.Geometry'] = Probe(bpy.data.objects[row['surface_object']], row['surface_modifier']).take(key + '.saved-default-wood')
    leaf_defaults = section('foliage_regressions', lambda: prior.foliage_checks(saved, check, probes))
    section('author_curve_regressions', lambda: prior.handdrawn_checks(saved, check))
    section('embedded_tool_regressions', lambda: prior.tools_checks(saved, check, probes))
    if leaf_defaults:
        section('append_regressions', lambda: prior.append_checks(candidate, saved, leaf_defaults, default_wood, check))
    bpy.ops.wm.open_mainfile(filepath=str(candidate), use_scripts=False)
    section('random_apply', lambda: random_apply_check(prior.manifest(), check, probes))
    for name, identity in identities.items():
        check('disk_unchanged.' + Path(name).name, sha(Path(name)) == identity)
    result = {'schema': 'pcgp-random-distribution-independent-qa.v2', 'candidate': str(candidate),
              'candidate_sha256': identities[str(candidate)], 'baseline': str(baseline),
              'baseline_sha256': identities[str(baseline)], 'reader_sha256': sha(HERE),
              'reused_reader_sha256': sha(HERE.parent / 'validate.py'), 'helper_sha256': sha(HERE.parent / 'qa_helpers.py'),
              'checks': checks, 'passed': sum(row['passed'] for row in checks), 'total': len(checks),
              'failed': [row for row in checks if not row['passed']], 'observations': observations, 'probes': probes,
              'scope': 'Fixed attachments/root direction, actual Radius, volumetric generic foliage and existing author/tool/append behavior; no historical geometry equivalence, no blend saves',
              'limits': ['Numerical coverage and direction metrics do not constitute artistic acceptance.',
                         'Original-source leaf mesh/UV/B atlas/proxy-normal completeness is validated separately by validate_reference.py.']}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=plain), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Independent random/distribution checks failed')


if __name__ == '__main__':
    main()
