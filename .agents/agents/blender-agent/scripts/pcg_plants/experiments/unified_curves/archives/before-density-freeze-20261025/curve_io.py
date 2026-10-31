"""Standalone editable curve snapshots and explicit surface-source switching.

This module is deliberately self-contained so it can also be embedded in a
blend Text block. It never saves files and never converts a swept tree mesh.
"""
from __future__ import annotations

import copy
import json
import math

import bpy
from mathutils import Matrix

MANIFEST_KEY = 'pgx_curve_manifest'
CONTRACT_VERSION = 'pcg-unified-curves-v1'
PROFILE = {
    'version': 'length-taper-v1',
    'k': 0.025,
    'tip_ratio': 0.08,
    'radius_semantics': 'multiplier',
}
NOISE_INPUTS = ('Noise Row 0', 'Noise Row 1', 'Noise Row 2', 'Noise Offset')


def _flat_matrix(matrix):
    return [float(value) for row in matrix for value in row]


def read_manifest(source):
    """Read optional object/Curve metadata; ordinary native curves need none."""
    raw = source.get(MANIFEST_KEY)
    if raw is None and getattr(source, 'data', None) is not None:
        raw = source.data.get(MANIFEST_KEY)
    if raw is None:
        result = {}
    elif isinstance(raw, str):
        result = json.loads(raw)
    elif hasattr(raw, 'to_dict'):
        result = raw.to_dict()
    elif isinstance(raw, dict):
        result = copy.deepcopy(raw)
    else:
        raise ValueError('Unsupported curve manifest format on ' + source.name)
    if not isinstance(result, dict):
        raise ValueError('Curve manifest must be a JSON object')
    result.setdefault('contract_version', CONTRACT_VERSION)
    result.setdefault('profile', copy.deepcopy(PROFILE))
    result.setdefault('units', 'world-meters')
    result.setdefault('surface_applied', False)
    result.setdefault('noise_transform', _flat_matrix(Matrix.Identity(4)))
    if result['contract_version'] != CONTRACT_VERSION:
        raise ValueError('Unsupported curve contract version: ' + str(result['contract_version']))
    if result['surface_applied']:
        raise ValueError('Expected a base curve source before surface randomization')
    profile = result['profile']
    if (profile.get('version') != PROFILE['version']
            or abs(float(profile.get('k', 0.0)) - PROFILE['k']) > 1e-12
            or abs(float(profile.get('tip_ratio', 0.0)) - PROFILE['tip_ratio']) > 1e-12
            or profile.get('radius_semantics') != 'multiplier'):
        raise ValueError('Incompatible curve radius profile; convert explicitly first')
    noise = result['noise_transform']
    if len(noise) != 16 or not all(math.isfinite(float(value)) for value in noise):
        raise ValueError('noise_transform must contain sixteen finite numbers')
    if any(abs(float(noise[12 + j]) - (1.0 if j == 3 else 0.0)) > 1e-9
           for j in range(4)):
        raise ValueError('noise_transform must be affine')
    return result


def _input_sockets(tree):
    return {s.name: s for s in tree.interface.items_tree
            if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}


def _typed_input(modifier, socket):
    inputs = getattr(getattr(modifier, 'properties', None), 'inputs', None)
    return getattr(inputs, socket.identifier) if inputs is not None else None


def _get_input(modifier, socket):
    typed = _typed_input(modifier, socket)
    return typed.value if typed is not None else modifier.get(socket.identifier)


def _set_input(modifier, socket, value):
    typed = _typed_input(modifier, socket)
    if typed is not None:
        if hasattr(typed, 'type') and typed.type == 'ATTRIBUTE':
            typed.type = 'VALUE'
        typed.value = value
    else:
        modifier[socket.identifier] = value


def _surface_modifier(host):
    matches = []
    for modifier in host.modifiers:
        if modifier.type != 'NODES' or modifier.node_group is None:
            continue
        sockets = _input_sockets(modifier.node_group)
        if {'Curve', 'Surface Seed', 'Surface Strength'}.issubset(sockets):
            matches.append((modifier, sockets))
    if len(matches) != 1:
        raise ValueError('Expected exactly one unified surface modifier on ' + host.name)
    return matches[0]


def set_surface_source(host, source):
    """Switch one surface source, preserving both surface controls and originals."""
    if source is None or source == host:
        raise ValueError('Surface source must be a distinct curve source object')
    manifest = read_manifest(source)
    modifier, sockets = _surface_modifier(host)
    missing = set(NOISE_INPUTS) - set(sockets)
    if missing:
        raise ValueError('Surface lacks noise-frame inputs: ' + ', '.join(sorted(missing)))
    current = _get_input(modifier, sockets['Curve'])
    if host.get('pgx_program_source') is None:
        host['pgx_program_source'] = current if current is not None else source
    matrix = manifest['noise_transform']
    values = (
        tuple(matrix[0:3]), tuple(matrix[4:7]), tuple(matrix[8:11]),
        (matrix[3], matrix[7], matrix[11]),
    )
    for name, value in zip(NOISE_INPUTS, values):
        _set_input(modifier, sockets[name], value)
    _set_input(modifier, sockets['Curve'], source)
    host.update_tag(refresh={'OBJECT', 'DATA'})
    return source


def restore_source(host):
    """Restore the first program/source object without deleting edited copies."""
    source = host.get('pgx_program_source')
    if source is None or not isinstance(source, bpy.types.Object):
        raise ValueError('No original source is recorded on ' + host.name)
    return set_surface_source(host, source)


def _evaluated_snapshot(source, name):
    """Freeze ONLY a GN source's curve component as local POLY splines."""
    tree = None
    temp_obj = None
    temp_mesh = None
    evaluated = None
    result_curve = None
    success = False
    try:
        tree = bpy.data.node_groups.new(name + '_SnapshotReader', 'GeometryNodeTree')
        tree.interface.new_socket(name='Geometry', in_out='OUTPUT',
                                  socket_type='NodeSocketGeometry')
        nodes, links = tree.nodes, tree.links
        output = nodes.new('NodeGroupOutput')
        info = nodes.new('GeometryNodeObjectInfo')
        info.transform_space = 'ORIGINAL'
        info.inputs['Object'].default_value = source
        info.inputs['As Instance'].default_value = False
        realize = nodes.new('GeometryNodeRealizeInstances')
        separate = nodes.new('GeometryNodeSeparateComponents')
        links.new(info.outputs['Geometry'], realize.inputs['Geometry'])
        links.new(realize.outputs['Geometry'], separate.inputs['Geometry'])
        resample = nodes.new('GeometryNodeResampleCurve')
        resample.inputs['Mode'].default_value = 'Evaluated'
        links.new(separate.outputs['Curve'], resample.inputs['Curve'])

        native_radius = nodes.new('GeometryNodeInputRadius')
        native_radius.label = 'Native multiplier is authoritative; no stale cache'

        multiplier = nodes.new('GeometryNodeStoreNamedAttribute')
        multiplier.data_type = 'FLOAT'
        multiplier.domain = 'POINT'
        multiplier.inputs['Name'].default_value = 'pgx_io_multiplier'
        links.new(resample.outputs['Curve'], multiplier.inputs['Geometry'])
        links.new(native_radius.outputs['Radius'], multiplier.inputs['Value'])

        spline_id = nodes.new('GeometryNodeStoreNamedAttribute')
        spline_id.data_type = 'INT'
        spline_id.domain = 'CURVE'
        spline_id.inputs['Name'].default_value = 'pgx_io_spline'
        links.new(multiplier.outputs['Geometry'], spline_id.inputs['Geometry'])
        links.new(nodes.new('GeometryNodeInputIndex').outputs['Index'],
                  spline_id.inputs['Value'])

        parameter = nodes.new('GeometryNodeStoreNamedAttribute')
        parameter.data_type = 'FLOAT'
        parameter.domain = 'POINT'
        parameter.inputs['Name'].default_value = 'pgx_io_u'
        links.new(spline_id.outputs['Geometry'], parameter.inputs['Geometry'])
        links.new(nodes.new('GeometryNodeSplineParameter').outputs['Factor'],
                  parameter.inputs['Value'])

        to_mesh = nodes.new('GeometryNodeCurveToMesh')
        links.new(parameter.outputs['Geometry'], to_mesh.inputs['Curve'])
        links.new(to_mesh.outputs['Mesh'], output.inputs['Geometry'])

        temp_mesh = bpy.data.meshes.new(name + '_SnapshotMesh')
        temp_obj = bpy.data.objects.new(name + '_SnapshotTemp', temp_mesh)
        bpy.context.scene.collection.objects.link(temp_obj)
        temp_obj.modifiers.new('SnapshotReader', 'NODES').node_group = tree
        depsgraph = bpy.context.evaluated_depsgraph_get()
        depsgraph.update()
        evaluated = temp_obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)

        vertices = mesh.vertices
        if len(vertices) == 0:
            raise ValueError('No curve components in evaluated source: ' + source.name)
        attrs = {}
        for key in ('pgx_io_multiplier', 'pgx_io_spline', 'pgx_io_u'):
            attr = mesh.attributes.get(key)
            if attr is None or len(attr.data) < len(vertices):
                raise ValueError('Evaluated source lacks POINT attribute ' + key)
            attrs[key] = attr
        grouped = {}
        for index, vertex in enumerate(vertices):
            spline_index = int(round(attrs['pgx_io_spline'].data[index].value))
            u = float(attrs['pgx_io_u'].data[index].value)
            radius = float(attrs['pgx_io_multiplier'].data[index].value)
            co = (float(vertex.co.x), float(vertex.co.y), float(vertex.co.z))
            grouped.setdefault(spline_index, []).append((u, co, radius))

        result_curve = bpy.data.curves.new(name, 'CURVE')
        result_curve.dimensions = '3D'
        result_curve.resolution_u = 1
        for spline_index in sorted(grouped):
            samples = sorted(grouped[spline_index], key=lambda item: item[0])
            if len(samples) < 2:
                continue
            spline = result_curve.splines.new('POLY')
            spline.points.add(len(samples) - 1)
            for point, (_, co, radius) in zip(spline.points, samples):
                if not all(math.isfinite(value) for value in (*co, radius)):
                    raise ValueError('Nonfinite evaluated curve data')
                point.co = (*co, 1.0)
                point.radius = max(0.0, radius)
        if len(result_curve.splines) == 0:
            raise ValueError('No usable curve components in evaluated source: ' + source.name)

        diagnostics = {}
        for key in ('pgx_axis', 'pgx_parent_axis', 'pgx_parent_u', 'pgx_base_radius'):
            attr = mesh.attributes.get(key)
            if attr is None:
                continue
            values = []
            for index in range(min(len(attr.data), 4096)):
                value = getattr(attr.data[index], 'value', None)
                if hasattr(value, '__len__') and not isinstance(value, str):
                    value = [float(component) for component in value]
                elif isinstance(value, (int, float)):
                    value = float(value)
                values.append(value)
            diagnostics[key] = values
        if diagnostics:
            result_curve['pgx_snapshot_diagnostics'] = json.dumps(diagnostics)

        success = True
        return result_curve
    finally:
        if evaluated is not None:
            try:
                evaluated.to_mesh_clear()
            except Exception:
                pass
        if temp_obj is not None:
            bpy.data.objects.remove(temp_obj, do_unlink=True)
        if temp_mesh is not None and temp_mesh.users == 0:
            bpy.data.meshes.remove(temp_mesh)
        if tree is not None and tree.users == 0:
            bpy.data.node_groups.remove(tree)
        if result_curve is not None and not success and result_curve.users == 0:
            bpy.data.curves.remove(result_curve)


def export_editable(source_obj, collection=None, name=None):
    """Create an independent editable native Curve, preserving the source frame.

    Native author curves keep their original spline types, handles and point
    data. Evaluated GN sources produce honest POLY snapshots. Neither path
    applies the length/taper profile or surface randomization a second time.
    """
    if source_obj is None:
        raise ValueError('A base curve source is required')
    manifest = read_manifest(source_obj)
    requested_name = name or (source_obj.name + '_Editable')
    native = (source_obj.type == 'CURVE'
              and not any(m.show_viewport for m in source_obj.modifiers))
    data = source_obj.data.copy() if native else _evaluated_snapshot(source_obj, requested_name)
    data.name = requested_name + '_Curve'
    data.bevel_depth = 0.0
    data.extrude = 0.0
    data.bevel_object = None
    data.dimensions = '3D'
    data.use_fake_user = False
    result = bpy.data.objects.new(requested_name, data)
    frame = None
    try:
        target_collection = collection or bpy.context.collection or bpy.context.scene.collection
        target_collection.objects.link(result)
        source_world = source_obj.matrix_world.copy()
        location, rotation, scale = source_world.decompose()
        recomposed = Matrix.LocRotScale(location, rotation, scale)
        matrix_error = max(abs(source_world[i][j] - recomposed[i][j])
                           for i in range(4) for j in range(4))
        if matrix_error > 1e-7:
            # Object.matrix_world assignment alone decomposes shear into TRS.
            # A frozen identity parent and full parent-inverse store all sixteen
            # matrix entries without depending on the original parent chain.
            frame = bpy.data.objects.new(requested_name + '_FrozenFrame', None)
            target_collection.objects.link(frame)
            frame.matrix_world = Matrix.Identity(4)
            frame.empty_display_type = 'PLAIN_AXES'
            frame.empty_display_size = 0.1
            frame.hide_render = True
            frame.hide_set(True)
            frame['pgx_snapshot_frame'] = True
            result.parent = frame
            result.matrix_parent_inverse = source_world
            result.matrix_basis = Matrix.Identity(4)
            manifest['world_frame_object'] = frame.name
        else:
            result.matrix_world = source_world
        manifest['source_object'] = source_obj.name
        manifest['snapshot_kind'] = 'native-copy' if native else 'evaluated-poly'
        manifest['surface_applied'] = False
        manifest['source_world_matrix'] = _flat_matrix(source_obj.matrix_world)
        manifest['reference_sampling'] = (
            'native-author-spline' if native else 'evaluated-source-resolution')
        manifest['topology_metadata_status'] = 'snapshot-only; invalid after topology edits'
        result[MANIFEST_KEY] = json.dumps(manifest, ensure_ascii=False, sort_keys=True)
        result['pgx_editable_curve'] = True
        return result
    except Exception:
        bpy.data.objects.remove(result, do_unlink=True)
        if frame is not None:
            bpy.data.objects.remove(frame, do_unlink=True)
        if data.users == 0:
            bpy.data.curves.remove(data)
        raise
