"""Incremental saved-candidate QA: world density and in-place curve freezing.

Run in fresh background Blender with --disable-autoexec. No blend is saved.
The original 265 checks are intentionally not rerun. Geometry expectations use
authored mathematical fixtures or independently observed pre-operation output.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import importlib
import json
import math
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[3]))
from qa_helpers import (Probe, arc, attr, axes, maximum_delta, parameters, pose,
                        raw_curve, resample, set_parameters, sha, sockets,
                        transform, update)
from pcg.core.signatures import tree_signature

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'


@contextmanager
def fixtures(scene):
    data = bpy.data.curves.new('QAD_DensitySources', 'CURVE')
    data.dimensions, data.resolution_u = '3D', 512
    for offset, length in enumerate((.35, 1.7, 3.35)):
        spline = data.splines.new('POLY')
        spline.points.add(1)
        spline.points[0].co, spline.points[1].co = (offset, 0., 0., 1.), (offset, 0., length, 1.)
        spline.points[0].radius, spline.points[1].radius = 1.25, .4
    spline = data.splines.new('POLY')
    spline.points.add(3)
    for point, co, radius in zip(spline.points,
            [(4., 0., 0.), (4.8, .4, .2), (4.2, -.2, 1.), (4.6, .5, 1.8)], [1., .3, 1.5, .2]):
        point.co, point.radius = (*co, 1.), radius
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(1)
    spline.resolution_u, spline.radius_interpolation = 512, 'LINEAR'
    for point, co in zip(spline.bezier_points, [(6., 0., 0.), (6.2, .5, 2.)]):
        point.co, point.radius = co, .65
        point.handle_left_type = point.handle_right_type = 'FREE'
    spline.bezier_points[0].handle_right = (7.1, -.4, .6)
    spline.bezier_points[1].handle_left = (5.1, .8, 1.5)
    spline.bezier_points[0].handle_left = (6., 0., -.5)
    spline.bezier_points[1].handle_right = (6.2, .5, 2.5)
    spline = data.splines.new('NURBS')
    spline.points.add(2)
    spline.order_u, spline.use_endpoint_u, spline.resolution_u = 3, True, 512
    for point, co in zip(spline.points, [(9., 0., 0., 1.), (9., 1., 0., math.sqrt(.5)), (8., 1., 0., 1.)]):
        point.co, point.radius = co, 1.
    source = bpy.data.objects.new('QAD_DensitySources', data)
    parent = bpy.data.objects.new('QAD_Parent', None)
    scene.collection.objects.link(source)
    scene.collection.objects.link(parent)
    update(source)
    try:
        yield source, parent
    finally:
        bpy.data.objects.remove(source, do_unlink=True)
        bpy.data.curves.remove(data)
        bpy.data.objects.remove(parent, do_unlink=True)


def native_evaluated_reference(source):
    """Independent native evaluation, before the density/surface product graph.

    Blender clamps native Bezier resolution. The density contract resamples
    that evaluated polygon, so an ideal infinitely sampled cubic would be a
    different reference. This reader contains no profile or density operation.
    """
    tree = bpy.data.node_groups.new('QAD_NativeEvaluation', 'GeometryNodeTree')
    tree.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    output = tree.nodes.new('NodeGroupOutput')
    info = tree.nodes.new('GeometryNodeObjectInfo')
    info.transform_space = 'ORIGINAL'
    info.inputs['Object'].default_value = source
    info.inputs['As Instance'].default_value = False

    def stored(geometry, name, field, kind='FLOAT', domain='POINT'):
        node = tree.nodes.new('GeometryNodeStoreNamedAttribute')
        node.data_type, node.domain = kind, domain
        node.inputs['Name'].default_value = name
        tree.links.new(geometry, node.inputs['Geometry'])
        tree.links.new(field, node.inputs['Value'])
        return node.outputs['Geometry']

    radius = tree.nodes.new('GeometryNodeInputRadius')
    geometry = stored(info.outputs['Geometry'], 'qad_native_control_m', radius.outputs['Radius'])
    transform_node = tree.nodes.new('GeometryNodeTransform')
    transform_node.inputs['Mode'].default_value = 'Matrix'
    tree.links.new(geometry, transform_node.inputs['Geometry'])
    tree.links.new(info.outputs['Transform'], transform_node.inputs['Transform'])
    own_radius = tree.nodes.new('GeometryNodeInputNamedAttribute')
    own_radius.data_type = 'FLOAT'
    own_radius.inputs['Name'].default_value = 'qad_native_control_m'
    restore = tree.nodes.new('GeometryNodeSetCurveRadius')
    tree.links.new(transform_node.outputs['Geometry'], restore.inputs['Curve'])
    tree.links.new(own_radius.outputs['Attribute'], restore.inputs['Radius'])
    evaluate = tree.nodes.new('GeometryNodeResampleCurve')
    evaluate.inputs['Mode'].default_value = 'Evaluated'
    tree.links.new(restore.outputs['Curve'], evaluate.inputs['Curve'])
    geometry = stored(evaluate.outputs['Curve'], 'qad_m', radius.outputs['Radius'])
    geometry = stored(geometry, 'qad_axis', tree.nodes.new('GeometryNodeInputIndex').outputs['Index'], 'INT', 'CURVE')
    geometry = stored(geometry, 'qad_u', tree.nodes.new('GeometryNodeSplineParameter').outputs['Factor'])
    wire = tree.nodes.new('GeometryNodeCurveToMesh')
    tree.links.new(geometry, wire.inputs['Curve'])
    tree.links.new(wire.outputs['Mesh'], output.inputs['Geometry'])
    data = bpy.data.meshes.new('QAD_NativeEvaluation')
    host = bpy.data.objects.new('QAD_NativeEvaluation', data)
    bpy.context.scene.collection.objects.link(host)
    host.modifiers.new('QAD_NativeEvaluation', 'NODES').node_group = tree
    try:
        record = Probe(host, 'QAD_NativeEvaluation').take('independent-native-evaluation', 'Geometry')
        identity, order, multiplier = (attr(record, n) for n in ('qad_axis', 'qad_u', 'qad_m'))
        result = {}
        for value in set(map(int, identity)):
            indices = np.flatnonzero(identity == value)
            indices = indices[np.argsort(order[indices], kind='stable')]
            points = record['co'][indices]
            distance, length = arc(points)
            result[value] = {'co': points, 'multiplier': multiplier[indices], 'distance': distance, 'length': length}
        return result
    finally:
        bpy.data.objects.remove(host, do_unlink=True)
        bpy.data.meshes.remove(data)
        bpy.data.node_groups.remove(tree)


def authored_reference(source):
    evaluated = native_evaluated_reference(source)
    rows = {}
    for identity, spline in enumerate(source.data.splines):
        if spline.type == 'POLY':
            points = np.asarray([p.co[:3] for p in spline.points], dtype=float)
            multiplier = np.asarray([p.radius for p in spline.points], dtype=float)
        else:
            rows[identity] = evaluated[identity]
            continue
        world = transform(points, source.matrix_world)
        distance, length = arc(world)
        rows[identity] = {'co': world, 'multiplier': multiplier, 'distance': distance, 'length': length}
    return rows


def density_detail(source, curve, mesh, quality, radial):
    references, observed = authored_reference(source), axes(curve)
    rows = []
    expected_faces, expected_vertices = 0, 0
    for identity, reference in references.items():
        count = max(2, int(math.ceil(reference['length'] * quality)) + 1)
        expected_faces += (count - 1) * radial + 2
        expected_vertices += count * radial
        if identity not in observed:
            rows.append({'axis': identity, 'missing': True, 'passed': False})
            continue
        current = observed[identity]
        target = np.linspace(0., reference['length'], count)
        target_u = np.linspace(0., 1., count)
        expected_co = np.column_stack([np.interp(target, reference['distance'], reference['co'][:, dim]) for dim in range(3)])
        expected_m = np.interp(target, reference['distance'], reference['multiplier'])
        expected_r = .025 * reference['length'] * (.08 + .92 * (1. - target_u)) * expected_m
        if len(current['co']) != count:
            rows.append({'axis': identity, 'expected_points': count, 'actual_points': len(current['co']), 'passed': False})
            continue
        index = current['index']
        position_error = float(np.linalg.norm(current['co'] - expected_co, axis=1).max())
        radius_error = np.abs(attr(curve, 'pgx_base_radius')[index] - expected_r)
        radius_allowance = np.maximum(1e-6, expected_r * .001)
        u_error = float(np.abs(attr(curve, 'pgx_u')[index] - target_u).max())
        tolerance = max(reference['length'], 1.) * 1e-5
        rows.append({'axis': identity, 'kind': source.data.splines[identity].type,
                     'source_world_length': reference['length'], 'expected_points': count, 'actual_points': len(index),
                     'maximum_position_error': position_error, 'maximum_radius_error': float(radius_error.max()),
                     'maximum_radius_error_over_allowance': float((radius_error / radius_allowance).max()),
                     'maximum_reference_u_error': u_error,
                     'passed': position_error <= tolerance and bool(np.all(radius_error <= radius_allowance)) and u_error <= 2e-6})
    return {'passed': set(references) == set(observed) and all(r['passed'] for r in rows)
            and mesh['polygons'] == expected_faces and len(mesh['co']) == expected_vertices,
            'quality_segments_per_world_unit': quality, 'radial': radial,
            'expected_faces': expected_faces, 'actual_faces': mesh['polygons'],
            'expected_vertices': expected_vertices, 'actual_vertices': len(mesh['co']), 'rows': rows}


def circle_detail(mesh, center, radial):
    identity, factor, radius = (attr(mesh, n) for n in ('pgx_axis', 'pgx_u', 'pgx_radius'))
    rows = []
    for value, axis in axes(center).items():
        for index, u in zip(axis['index'], axis['u']):
            ring = np.flatnonzero((identity == value) & (np.abs(factor - u) < 1e-7))
            if len(ring) != radial:
                rows.append({'passed': False, 'axis': value, 'radial_count': len(ring)})
                continue
            centroid = mesh['co'][ring].mean(axis=0)
            measured = np.linalg.norm(mesh['co'][ring] - centroid, axis=1)
            error = max(float(np.linalg.norm(centroid - center['co'][index])), float(np.abs(measured - radius[ring]).max()))
            rows.append({'passed': error <= 5e-5, 'error': error})
    return {'passed': bool(rows) and all(r['passed'] for r in rows), 'rings': len(rows),
            'maximum_error': max((r.get('error', float('inf')) for r in rows), default=0.)}


def fixture_checks(probe, check):
    with fixtures(bpy.context.scene) as (source, parent):
        original = raw_curve(source)
        for quality in (0., .5, 2.25, 7.3):
            for radial in (3, 8, 16):
                changes = {'Curve': source, 'Quality': quality, 'Radial Segments': radial, 'Surface Strength': 0.}
                curve = probe.take('density-fixture-curves', 'Base Curves', changes)
                surface = probe.take('density-fixture-mesh', 'Geometry', changes)
                detail = density_detail(source, curve, surface, quality, radial)
                check('density.fixture.q%s.r%d.count_position_radius_budget' % (quality, radial), detail['passed'], detail)
                if radial in (3, 8) and quality in (0., 2.25):
                    detail = circle_detail(surface, curve, radial)
                    check('density.fixture.q%s.r%d.actual_rings' % (quality, radial), detail['passed'], detail)
        source.scale = (1.73, 1.73, 1.73)
        update(source)
        changes = {'Curve': source, 'Quality': 2.25, 'Radial Segments': 8, 'Surface Strength': 0.}
        scaled = probe.take('density-uniform-source-scale', 'Base Curves', changes)
        mesh = probe.take('density-uniform-source-scale-mesh', 'Geometry', changes)
        detail = density_detail(source, scaled, mesh, 2.25, 8)
        check('density.source_scale_changes_world_segment_counts', detail['passed'], detail)
        parent.location, parent.rotation_euler, parent.scale = (1., -.6, .4), (.2, -.3, .4), (1.6, .7, 1.3)
        source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
        source.rotation_euler, source.scale = (.23, -.12, .31), (-1.1, .8, 1.2)
        update(parent, source)
        with pose(probe.obj):
            transformed = probe.take('density-source-affine', 'Base Curves', changes)
            mesh = probe.take('density-source-affine-mesh', 'Geometry', changes)
            detail = density_detail(source, transformed, mesh, 2.25, 8)
            check('density.full_source_matrix_controls_counts_and_radius', detail['passed'], detail)
            probe.obj.parent, probe.obj.matrix_parent_inverse = parent, Matrix.Identity(4)
            probe.obj.rotation_euler, probe.obj.scale = (.3, -.2, .1), (-.6, 1.9, 1.2)
            update(probe.obj)
            hosted = probe.take('density-host-affine', 'Base Curves', changes)
            error = maximum_delta(transformed, hosted, ('co', 'pgx_base_radius'))
            check('density.host_pose_does_not_change_world_sampling', error <= 5e-5,
                  {'maximum_world_position_or_radius_error': error, 'before_count': len(transformed['co']), 'after_count': len(hosted['co'])})
        source.parent, source.matrix_parent_inverse, source.matrix_basis = None, Matrix.Identity(4), Matrix.Identity(4)
        update(source)
        check('density.author_data_unchanged', raw_curve(source) == original)


def sampled_parent_detail(curve):
    observed = axes(curve)
    radii, parents, parent_u = (attr(curve, n) for n in ('pgx_radius', 'pgx_parent_axis', 'pgx_parent_u'))
    rows = []
    for identity, child in observed.items():
        index = child['index'][0]
        parent = int(parents[index])
        if parent < 0:
            continue
        if parent not in observed:
            rows.append({'axis': identity, 'parent': parent, 'passed': False, 'reason': 'parent missing'})
            continue
        host = observed[parent]
        # This is the source normalized arc domain, deliberately not the
        # polygonal length of the coarse rendered parent centerline.
        value = float(np.interp(parent_u[index], host['u'], radii[host['index']]))
        own = float(radii[index])
        rows.append({'axis': identity, 'parent': parent, 'parent_source_u': float(parent_u[index]),
                     'child_root_radius': own, 'sampled_parent_radius': value,
                     'ratio': own / value if value > 0. else float('inf'), 'passed': 0. < own < value})
    return {'passed': bool(rows) and all(r['passed'] for r in rows), 'child_roots': len(rows),
            'maximum_ratio': max((r.get('ratio', float('inf')) for r in rows), default=0.),
            'failed': [r for r in rows if not r['passed']]}


def author_state(obj):
    return {'pointer': obj.as_pointer(), 'name': obj.name, 'data_pointer': obj.data.as_pointer(),
            'raw': raw_curve(obj), 'parent': obj.parent.name if obj.parent else None,
            'matrix_basis': [list(r) for r in obj.matrix_basis],
            'parent_inverse': [list(r) for r in obj.matrix_parent_inverse],
            'modifiers': [(m.name, m.type, m.show_viewport, m.show_render,
                           m.node_group.name if m.type == 'NODES' and m.node_group else None) for m in obj.modifiers]}


def raw_surface(host):
    modifier = next(m for m in host.modifiers if m.type == 'NODES' and 'Curve' in sockets(m.node_group))
    return modifier, parameters(modifier)['Curve']


def detached_value(value):
    if isinstance(value, bpy.types.ID):
        return {'name': value.name, 'type': value.bl_rna.identifier}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return [detached_value(v) for v in value]


def saved_contracts(manifest):
    result = {}
    for key, row in manifest['recipes'].items():
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        bpy.context.view_layer.update()
        source, host = bpy.data.objects[row['curve_object']], bpy.data.objects[row['surface_object']]
        modifier, _ = raw_surface(host)
        result[key] = {'source': raw_curve(source), 'source_name': source.name,
                       'source_modifier_values': {m.name: {name: detached_value(value) for name, value in parameters(m).items()}
                           for m in source.modifiers if m.type == 'NODES'},
                       'source_signatures': {m.name: tree_signature(m.node_group) for m in source.modifiers
                                             if m.type == 'NODES' and m.node_group},
                       'surface_values': {name: detached_value(value) for name, value in parameters(modifier).items()}}
    return result


def preservation_checks(candidate, manifest, check):
    """Read both saved identities in this process; no builder receipt oracle."""
    source = ROOT / manifest['density_upgrade_source']['path']
    expected_sha = manifest['density_upgrade_source']['sha256']
    check('preservation.accepted_snapshot_identity', sha(source) == expected_sha)
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    original_manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    before = saved_contracts(original_manifest)
    bpy.ops.wm.open_mainfile(filepath=str(candidate), use_scripts=False)
    after = saved_contracts(manifest)
    for key, original in before.items():
        current = after[key]
        check(key + '.program_curve_author_state_and_nodes_preserved', original['source'] == current['source']
              and original['source_signatures'] == current['source_signatures']
              and original['source_modifier_values'] == current['source_modifier_values'])
        ignored = {'Quality', 'Radial Segments'}
        old = {n: v for n, v in original['surface_values'].items() if n not in ignored}
        new = {n: v for n, v in current['surface_values'].items() if n not in ignored}
        check(key + '.other_surface_settings_and_source_reference_preserved', old == new)


def cleanup_created(names):
    for name in set(bpy.data.objects.keys()) - names:
        obj = bpy.data.objects.get(name)
        if obj:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if isinstance(data, bpy.types.Curve) and data.users == 0:
                bpy.data.curves.remove(data)


def clone_pair(row, suffix):
    original = bpy.data.objects[row['curve_object']]
    source = original.copy()
    source.data = original.data.copy()
    source.name = 'QAD_' + suffix + '_Source'
    bpy.context.scene.collection.objects.link(source)
    original_host = bpy.data.objects[row['surface_object']]
    host = original_host.copy()
    host.data = original_host.data.copy()
    host.name = 'QAD_' + suffix + '_Surface'
    bpy.context.scene.collection.objects.link(host)
    host['pgx_program_source'] = source
    importlib.import_module('curve_io').set_surface_source(host, source)
    update(source, host)
    return source, host


def after_modifier(source):
    tree = bpy.data.node_groups.new('QAD_Downstream', 'GeometryNodeTree')
    tree.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    inp, out = tree.nodes.new('NodeGroupInput'), tree.nodes.new('NodeGroupOutput')
    move, radius, scale = tree.nodes.new('GeometryNodeSetPosition'), tree.nodes.new('GeometryNodeInputRadius'), tree.nodes.new('ShaderNodeMath')
    move.inputs['Offset'].default_value = (.23, -.11, .17)
    scale.operation, scale.inputs[1].default_value = 'MULTIPLY', 1.3
    set_radius = tree.nodes.new('GeometryNodeSetCurveRadius')
    tree.links.new(inp.outputs['Geometry'], move.inputs['Geometry'])
    tree.links.new(move.outputs['Geometry'], set_radius.inputs['Curve'])
    tree.links.new(radius.outputs['Radius'], scale.inputs[0])
    tree.links.new(scale.outputs[0], set_radius.inputs['Radius'])
    tree.links.new(set_radius.outputs['Curve'], out.inputs['Geometry'])
    modifier = source.modifiers.new('QAD_Downstream', 'NODES')
    modifier.node_group = tree
    return modifier


def freeze_checks(row, check, probes):
    io = importlib.import_module('curve_io')
    before_names = set(bpy.data.objects.keys())
    source, host = clone_pair(row, 'Freeze')
    try:
        # A second object shares the original data; freezing must use a new
        # datablock rather than clear/overwrite this shared author data.
        shared = bpy.data.objects.new('QAD_SharedDataPeer', source.data)
        bpy.context.scene.collection.objects.link(shared)
        shared_record = raw_curve(shared)
        shared_pointer = shared.data.as_pointer()
        second_host = host.copy()
        second_host.data = host.data.copy()
        bpy.context.scene.collection.objects.link(second_host)
        second_host['pgx_program_source'] = source
        io.set_surface_source(second_host, source)
        probe = Probe(host, row['surface_modifier'])
        probes.append(probe)
        current = {'Quality': 4., 'Radial Segments': 8, 'Surface Seed': 19, 'Surface Strength': .7}
        before = probe.take('freeze-pre-surface', 'Geometry', current)
        before_curves = probe.take('freeze-pre-base', 'Base Curves', current)
        snapshot = io.export_editable(source, name='QAD_IndependentPreFreeze')
        expected_points = sum(len(s.points) for s in snapshot.data.splines)
        expected_radii = [p.radius for s in snapshot.data.splines for p in s.points]
        state_before = author_state(source)
        result = io.freeze_curve_in_place(source, modifier_name=row['curve_modifier'])
        update(source, host, second_host)
        check('freeze.same_object_name_parent_transform', result is source and source.as_pointer() == state_before['pointer']
              and source.name == state_before['name'] and (source.parent.name if source.parent else None) == state_before['parent']
              and [list(r) for r in source.matrix_basis] == state_before['matrix_basis']
              and [list(r) for r in source.matrix_parent_inverse] == state_before['parent_inverse'])
        check('freeze.all_surface_object_references_preserved', raw_surface(host)[1] == source and raw_surface(second_host)[1] == source)
        actual_radii = [p.radius for s in source.data.splines for p in s.points]
        radius_error = float(np.abs(np.asarray(expected_radii) - np.asarray(actual_radii)).max()) if len(expected_radii) == len(actual_radii) else float('inf')
        check('freeze.native_curve_point_count_and_radius_preserved', source.type == 'CURVE'
              and sum(len(s.points) for s in source.data.splines) == expected_points and radius_error <= 2e-6,
              {'expected_points': expected_points, 'actual_points': sum(len(s.points) for s in source.data.splines), 'maximum_multiplier_error': radius_error})
        check('freeze.shared_old_datablock_untouched', shared.data.as_pointer() == shared_pointer and raw_curve(shared) == shared_record
              and source.data != shared.data)
        backup = source.get('pgx_program_backup')
        check('freeze.hidden_independent_live_backup', isinstance(backup, bpy.types.Object) and backup is not source
              and backup.data != source.data and bool(backup.modifiers) and backup.hide_render and backup.hide_get())
        after = probe.take('freeze-post-surface', 'Geometry', current)
        after_curves = probe.take('freeze-post-base', 'Base Curves', current)
        position_error = maximum_delta(before, after)
        check('freeze.actual_surface_unchanged', position_error <= 5e-5,
              {'maximum_world_vertex_error': position_error, 'before_faces': before['polygons'], 'after_faces': after['polygons']})
        check('freeze.sampled_centerline_and_radii_unchanged', maximum_delta(before_curves, after_curves, ('co', 'pgx_base_radius')) <= 5e-5)
        source.data.splines[0].points[1].co.x += .3
        source.data.splines[0].points[0].radius *= 1.5
        update(source)
        edited = probe.take('freeze-point-radius-edit', 'Geometry', current)
        check('freeze.native_points_and_radius_edit_live', maximum_delta(after, edited) > 1e-3)
        frozen_identity = raw_curve(source)
        io.restore_source(host)
        check('freeze.restore_selects_backup_without_deleting_edits', raw_surface(host)[1] == backup
              and source.name in bpy.data.objects and raw_curve(source) == frozen_identity)
        # Only the second host still consumes the frozen author object.
        check('freeze.restore_is_per_surface_reference', raw_surface(second_host)[1] == source)
    finally:
        cleanup_created(before_names)

    before_names = set(bpy.data.objects.keys())
    source, host = clone_pair(row, 'Stack')
    try:
        downstream = after_modifier(source)
        update(source)
        probe = Probe(host, row['surface_modifier'])
        probes.append(probe)
        downstream_pointer = downstream.as_pointer()
        downstream_group = downstream.node_group
        before = probe.take('freeze-stack-before', 'Geometry', {'Quality': 4., 'Radial Segments': 8, 'Surface Strength': .5})
        io.freeze_curve_in_place(source, modifier_name=row['curve_modifier'])
        update(source)
        after = probe.take('freeze-stack-after', 'Geometry', {'Quality': 4., 'Radial Segments': 8, 'Surface Strength': .5})
        check('freeze.downstream_modifier_preserved_once', downstream.name in source.modifiers
              and source.modifiers[downstream.name].as_pointer() == downstream_pointer
              and source.modifiers[downstream.name].node_group == downstream_group
              and maximum_delta(before, after) <= 5e-5,
              {'maximum_actual_surface_vertex_error': maximum_delta(before, after), 'remaining_modifiers': [m.name for m in source.modifiers]})
    finally:
        cleanup_created(before_names)

    before_names = set(bpy.data.objects.keys())
    source, host = clone_pair(row, 'Failure')
    try:
        before_state = author_state(source)
        before_objects = set(bpy.data.objects.keys())
        rejected = False
        try:
            io.freeze_curve_in_place(source, modifier_name='QAD_MissingModifier')
        except (ValueError, RuntimeError):
            rejected = True
        check('freeze.invalid_target_rolls_back_without_side_effect', rejected and author_state(source) == before_state
              and set(bpy.data.objects.keys()) == before_objects and raw_surface(host)[1] == source)
        snapshot_function = io._evaluated_snapshot
        forced_failure = False

        def fail_snapshot(*unused_args, **unused_kwargs):
            raise RuntimeError('QAD injected snapshot failure')

        io._evaluated_snapshot = fail_snapshot
        try:
            io.freeze_curve_in_place(source, modifier_name=row['curve_modifier'])
        except RuntimeError:
            forced_failure = True
        finally:
            io._evaluated_snapshot = snapshot_function
        check('freeze.snapshot_failure_restores_data_modifiers_and_objects', forced_failure
              and author_state(source) == before_state and set(bpy.data.objects.keys()) == before_objects
              and raw_surface(host)[1] == source)
    finally:
        cleanup_created(before_names)


def operator_checks(row, check):
    namespace = {'__name__': '__main__', '__file__': 'PCGU_Tools.py'}
    before_names = set(bpy.data.objects.keys())
    source, host = clone_pair(row, 'Operator')
    try:
        script = bpy.data.texts['PCGU_Tools.py'].as_string()
        exec(compile(script, 'PCGU_Tools.py', 'exec'), namespace)
        # Re-running Text is a supported user action, so registration must be
        # repeatable in the same interpreter as well as on first load.
        exec(compile(script, 'PCGU_Tools.py', 'exec'), namespace)
        check('operator.embedded_tools_rerunnable', all(cls.is_registered for cls in namespace['CLASSES']))
        bpy.context.scene.pcgu_surface_target = host
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        source.hide_set(False)
        source.select_set(True)
        bpy.context.view_layer.objects.active = source
        native_state = author_state(source)
        try:
            native_result = bpy.ops.object.modifier_apply(modifier=row['curve_modifier'])
        except RuntimeError as exc:
            native_result = {'ERROR'}
            native_error = str(exc)
        else:
            native_error = ''
        check('operator.native_curve_apply_limitation_remains_explicit', native_result != {'FINISHED'}
              and author_state(source) == native_state, {'result': sorted(native_result), 'error': native_error})
        pointer = source.as_pointer()
        result = bpy.ops.pcgu.apply_curve()
        update(source, host)
        check('operator.actual_apply_as_curve_button', result == {'FINISHED'} and source.as_pointer() == pointer
              and raw_surface(host)[1] == source and bool(source.data.splines) and bool(source.get('pgx_program_backup')),
              {'result': sorted(result), 'remaining_modifiers': [m.name for m in source.modifiers]})
        restore = bpy.ops.pcgu.restore_program()
        check('operator.restore_button_uses_live_backup', restore == {'FINISHED'}
              and raw_surface(host)[1] == source.get('pgx_program_backup') and source.name in bpy.data.objects,
              {'result': sorted(restore)})
    finally:
        if namespace.get('unregister'):
            namespace['unregister']()
        cleanup_created(before_names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report = Path(args.report).resolve()
    if not report.is_absolute() or report.exists() or not report.is_relative_to(BASE / 'reports'):
        raise ValueError('Fresh absolute report path under unified reports required')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate, fresh background and --disable-autoexec required')
    candidate = Path(bpy.data.filepath).resolve()
    candidate_sha = sha(candidate)
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    checks, probes = [], []

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=str), flush=True)

    try:
        preservation_checks(candidate, manifest, check)
        first_row = manifest['recipes']['Mondstadt']
        bpy.context.window.scene = bpy.data.scenes[first_row['scene']]
        host = bpy.data.objects[first_row['surface_object']]
        probe = Probe(host, first_row['surface_modifier'])
        probes.append(probe)
        ports = sockets(probe.original)
        check('interface.quality_float_world_density', ports['Quality'].socket_type == 'NodeSocketFloat'
              and ports['Quality'].min_value == 0. and ports['Quality'].max_value == 128.)
        check('interface.independent_radial_resolution', ports['Radial Segments'].socket_type == 'NodeSocketInt'
              and ports['Radial Segments'].default_value == 8 and ports['Radial Segments'].min_value == 3)
        fixture_checks(probe, check)
        for key, row in manifest['recipes'].items():
            bpy.context.window.scene = bpy.data.scenes[row['scene']]
            current = Probe(bpy.data.objects[row['surface_object']], row['surface_modifier'])
            probes.append(current)
            for quality in (0., 4.):
                changes = {'Quality': quality, 'Radial Segments': 8, 'Surface Seed': 19, 'Surface Strength': 1.}
                curve = current.take(key + '.sampled-parent', 'Surface Curves', changes)
                detail = sampled_parent_detail(curve)
                check(key + '.q%s.actual_sampled_parent_radius' % quality, detail['passed'], detail)
            mesh = current.take(key + '.default-face-budget', 'Geometry', {'Quality': 4., 'Radial Segments': 8})
            low = current.take(key + '.minimum-face-budget', 'Geometry', {'Quality': 0., 'Radial Segments': 8})
            expected_minimum = len(row['axes']) * (8 + 2)
            check(key + '.quality_zero_minimum_mesh_budget', low['polygons'] == expected_minimum,
                  {'minimum_faces': low['polygons'], 'expected_minimum_faces': expected_minimum, 'default_faces': mesh['polygons']})
        bpy.context.window.scene = bpy.data.scenes[first_row['scene']]
        freeze_checks(first_row, check, probes)
        operator_checks(first_row, check)
    except Exception:
        check('incremental_validation_completed', False, traceback.format_exc())
    check('candidate_disk_unchanged', sha(candidate) == candidate_sha)
    result = {'schema': 'pcgu-density-freeze-independent-qa.v1', 'candidate': str(candidate),
              'candidate_sha256': candidate_sha, 'reader_sha256': sha(HERE),
              'scope': 'Changed density, low-sample radius, freeze/reference/backup and embedded operators only; no blend save; original 265 checks not rerun',
              'checks': checks, 'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'failed': [c for c in checks if not c['passed']],
              'probes': [record for probe in probes for record in probe.records]}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                default=lambda v: v.item() if isinstance(v, np.generic) else str(v)), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Incremental density/freeze validation failed')


if __name__ == '__main__':
    main()
