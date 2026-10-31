"""Standalone editable curve snapshots and explicit surface-source switching.

This module is deliberately self-contained so it can also be embedded in a
blend Text block. It never saves files and never converts a swept tree mesh.
"""
from __future__ import annotations

import copy
import hashlib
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
    """Restore the program source, retaining any in-place frozen author edits."""
    source = host.get('pgx_program_source')
    if source is None or not isinstance(source, bpy.types.Object):
        raise ValueError('No original source is recorded on ' + host.name)
    backup = source.get('pgx_program_backup')
    if backup is not None:
        if not isinstance(backup, bpy.types.Object):
            raise ValueError('Recorded program backup is not an object on ' + source.name)
        source = backup
    return set_surface_source(host, source)


def _is_program_generator(modifier):
    if modifier.type != 'NODES' or modifier.node_group is None:
        return False
    group = modifier.node_group
    return (modifier.name == 'PCG Curve Generator'
            or (group.get('pcgu_stage') == 'unified-curve-engine.v1'
                and group.get('pcgu_recipe') is not None))


def _copy_curve_metadata(original, target):
    """Preserve source data properties and material slots without editing it."""
    for key, value in original.items():
        if key in {'pgx_snapshot_diagnostics', 'pgx_snapshot_sampling'}:
            continue
        if hasattr(value, 'to_dict'):
            value = value.to_dict()
        elif hasattr(value, 'to_list'):
            value = value.to_list()
        target[key] = value
    for material in original.materials:
        target.materials.append(material)


def _restore_modifier_stack(source, backup):
    """Exceptional rollback through Blender's complete modifier-stack copier."""
    # This also copies typed Geometry Nodes inputs on Blender 5.2; assigning
    # legacy modifier ID properties would silently omit those live values.
    with bpy.context.temp_override(
            object=backup, active_object=backup,
            selected_objects=[backup, source],
            selected_editable_objects=[backup, source]):
        result = bpy.ops.object.make_links_data(type='MODIFIERS')
    if 'FINISHED' not in result:
        raise RuntimeError('Blender could not restore the original modifier stack')


def freeze_curve_in_place(source_obj, modifier_name=None, *, density=None):
    """Freeze a program prefix onto the same Curve object, preserving Radius.

    Returns ``source_obj``. Its ``pgx_program_backup`` property points to a
    hidden, independently linked object holding the original data, complete
    modifier stack, parent frame and program inputs. Existing surface sources
    keep their object reference. ``restore_source(surface_host)`` switches to
    that backup while leaving the frozen object and its subsequent edits intact.

    The target is the unique PCG curve generator, or the explicitly named PCG
    generator. Every preceding modifier must be enabled in the viewport. Only
    that visible prefix is baked and removed. Later modifiers are temporarily
    disabled for the snapshot, then kept with their original visibility states,
    so their effect is applied once after the freeze. This operation does not
    call Blender's unsupported constructive-modifier Apply on legacy Curves.
    ``density=None`` retains evaluated source sampling. A numeric density is
    an independent segment count per world unit, unrelated to any surface.
    """
    if source_obj is None or not isinstance(source_obj, bpy.types.Object):
        raise ValueError('A program Curve source object is required')
    if source_obj.type != 'CURVE':
        raise ValueError('In-place freeze requires a CURVE source object')
    if source_obj.mode != 'OBJECT':
        raise ValueError('Leave Edit Mode before freezing program curves')
    if not source_obj.is_editable or source_obj.library or source_obj.override_library:
        raise ValueError('In-place freeze requires a local editable object')
    bpy.context.view_layer.update()
    if source_obj.name not in bpy.context.view_layer.objects:
        raise ValueError('The program source must belong to the current view layer')
    read_manifest(source_obj)
    stack = list(source_obj.modifiers)
    if modifier_name is None:
        candidates = [m for m in stack if _is_program_generator(m)]
        if len(candidates) == 0:
            raise ValueError('No PCG curve generator to freeze; the source is already editable')
        if len(candidates) != 1:
            raise ValueError('Multiple PCG generators; specify modifier_name explicitly')
        target = candidates[0]
    else:
        if not isinstance(modifier_name, str):
            raise ValueError('modifier_name must name a PCG curve generator')
        target = source_obj.modifiers.get(modifier_name)
        if target is None or not _is_program_generator(target):
            raise ValueError('The selected modifier is not a PCG curve generator')
    target_index = stack.index(target)
    prefix, suffix = stack[:target_index + 1], stack[target_index + 1:]
    disabled = [m.name for m in prefix if not m.show_viewport]
    if disabled:
        raise ValueError('Cannot freeze a prefix containing disabled modifiers: '
                         + ', '.join(disabled))

    old_data = source_obj.data
    old_properties = {key: source_obj.get(key) for key in
                      ('pgx_program_backup', 'pgx_editable_curve', 'pgx_density_state')}
    old_property_keys = set(source_obj.keys())
    backup = None
    frozen = None
    changed_data = False
    removed_modifiers = False
    suffix_states = [(m, bool(m.show_viewport)) for m in suffix]
    try:
        # Object.copy keeps the full parent / parent-inverse / basis and all
        # modifier RNA. Do not assign a detached matrix_world: that loses shear.
        backup = source_obj.copy()
        backup.name = source_obj.name + '_ProgramBackup'
        collection = (source_obj.users_collection[0] if source_obj.users_collection
                      else bpy.context.scene.collection)
        collection.objects.link(backup)
        backup.hide_render = True
        backup.hide_set(True)
        backup['pgx_curve_program_backup'] = True
        backup['pgx_backup_source_name'] = source_obj.name

        try:
            for modifier, _ in suffix_states:
                modifier.show_viewport = False
            source_obj.update_tag(refresh={'OBJECT', 'DATA'})
            frozen = _evaluated_snapshot(source_obj, source_obj.name + '_FrozenCurve',
                                         density=density)
        finally:
            for modifier, state in suffix_states:
                modifier.show_viewport = state
            source_obj.update_tag(refresh={'OBJECT', 'DATA'})

        _copy_curve_metadata(old_data, frozen)
        frozen.dimensions = '3D'
        frozen.bevel_depth = 0.0
        frozen.bevel_object = None
        frozen.extrude = 0.0
        frozen.use_fake_user = False
        # Validate property writes before the modifier prefix is removed.
        source_obj['pgx_program_backup'] = backup
        source_obj['pgx_editable_curve'] = True
        source_obj.data = frozen
        changed_data = True
        for modifier in prefix:
            source_obj.modifiers.remove(modifier)
            removed_modifiers = True
        source_obj.update_tag(refresh={'OBJECT', 'DATA'})
        if density is not None:
            _record_density_state(source_obj, _density_value(density))
        return source_obj
    except Exception:
        # All fallible snapshot and metadata work occurs before the commit.
        # Keep a complete backup available even for an unexpected RNA failure
        # during prefix removal, and restore the stack through Blender itself.
        rollback_error = None
        try:
            if changed_data:
                source_obj.data = old_data
            if removed_modifiers and backup is not None:
                _restore_modifier_stack(source_obj, backup)
            for key, value in old_properties.items():
                if key in old_property_keys:
                    source_obj[key] = value
                elif key in source_obj:
                    del source_obj[key]
            source_obj.update_tag(refresh={'OBJECT', 'DATA'})
        except Exception as error:
            rollback_error = error
        if frozen is not None and frozen.users == 0:
            bpy.data.curves.remove(frozen)
        if rollback_error is None:
            if backup is not None:
                bpy.data.objects.remove(backup, do_unlink=True)
        elif backup is not None:
            source_obj['pgx_program_backup'] = backup
            raise RuntimeError('Freeze failed and rollback needs recovery from '
                               + backup.name + ': ' + str(rollback_error)) from rollback_error
        raise


def _author_curve_fingerprint(source):
    """Hash native author inputs and full WORLD frame, never evaluated mods."""
    bpy.context.view_layer.update()
    data = source.data
    payload = {'matrix': _flat_matrix(source.matrix_world), 'splines': [],
               'resolution_u': int(data.resolution_u), 'dimensions': data.dimensions,
               'use_radius': bool(data.use_radius),
               'shape_keys_present': data.shape_keys is not None}
    for spline in data.splines:
        row = {'type': spline.type, 'points': []}
        for name in ('use_cyclic_u', 'use_endpoint_u', 'use_bezier_u', 'order_u',
                     'resolution_u', 'radius_interpolation', 'tilt_interpolation'):
            if hasattr(spline, name):
                row[name] = getattr(spline, name)
        if spline.type == 'BEZIER':
            for point in spline.bezier_points:
                row['points'].append([list(point.co), list(point.handle_left),
                                      list(point.handle_right), float(point.radius),
                                      float(point.tilt), point.handle_left_type,
                                      point.handle_right_type])
        else:
            for point in spline.points:
                row['points'].append([list(point.co), float(point.radius), float(point.tilt)])
        payload['splines'].append(row)
    return hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def _record_density_state(source, density):
    source['pgx_density_state'] = json.dumps({
        'schema': 'pcg-author-density-state.v1', 'density': density,
        'fingerprint': _author_curve_fingerprint(source),
    }, sort_keys=True)


def _same_density_state(source, density):
    raw = source.get('pgx_density_state')
    try:
        state = json.loads(raw) if isinstance(raw, str) else raw.to_dict()
        return (state.get('schema') == 'pcg-author-density-state.v1'
                and float(state['density']) == density
                and state['fingerprint'] == _author_curve_fingerprint(source))
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def resample_curve_in_place(source_obj, *, density):
    """Resample native author data at independent world density in place.

    All modifiers are temporarily disabled and then preserved unchanged. The
    first author state remains in ``pgx_author_backup``. Later nontrivial
    resamples create ``pgx_author_previous_backup`` history objects, whose
    copied properties retain the preceding history chain. Program recovery in
    ``pgx_program_backup`` is never replaced. Repeating the same density with
    identical native data and full world matrix is a no-op, not another fit.
    """
    density = _density_value(density)
    if density is None:
        raise ValueError('Native curve resampling requires a numeric density')
    if source_obj is None or not isinstance(source_obj, bpy.types.Object) or source_obj.type != 'CURVE':
        raise ValueError('Native curve resampling requires a CURVE object')
    if source_obj.mode != 'OBJECT':
        raise ValueError('Leave Edit Mode before resampling author curves')
    if not source_obj.is_editable or source_obj.library or source_obj.override_library:
        raise ValueError('Native curve resampling requires a local editable object')
    bpy.context.view_layer.update()
    if source_obj.name not in bpy.context.view_layer.objects:
        raise ValueError('The author curve must belong to the current view layer')
    if any(_is_program_generator(m) for m in source_obj.modifiers):
        raise ValueError('Freeze the PCG generator before resampling native author data')
    read_manifest(source_obj)
    first_backup = source_obj.get('pgx_author_backup')
    if first_backup is not None and not isinstance(first_backup, bpy.types.Object):
        raise ValueError('Recorded author backup is not an object')
    if _same_density_state(source_obj, density):
        return source_obj

    old_data = source_obj.data
    keys = ('pgx_author_backup', 'pgx_author_previous_backup',
            'pgx_editable_curve', 'pgx_density_state')
    old_properties = {key: source_obj.get(key) for key in keys}
    old_property_keys = set(source_obj.keys())
    modifier_states = [(m, bool(m.show_viewport)) for m in source_obj.modifiers]
    backup = None
    sampled = None
    changed_data = False
    try:
        backup = source_obj.copy()
        backup.name = source_obj.name + ('_AuthorBackup' if first_backup is None else '_AuthorHistory')
        collection = (source_obj.users_collection[0] if source_obj.users_collection
                      else bpy.context.scene.collection)
        collection.objects.link(backup)
        backup.hide_render = True
        backup.hide_set(True)
        backup['pgx_curve_author_backup'] = True
        backup['pgx_backup_source_name'] = source_obj.name
        try:
            for modifier, _ in modifier_states:
                modifier.show_viewport = False
            source_obj.update_tag(refresh={'OBJECT', 'DATA'})
            sampled = _evaluated_snapshot(source_obj, source_obj.name + '_ResampledCurve', density=density)
        finally:
            for modifier, enabled in modifier_states:
                modifier.show_viewport = enabled
            source_obj.update_tag(refresh={'OBJECT', 'DATA'})
        _copy_curve_metadata(old_data, sampled)
        sampled.dimensions = '3D'
        sampled.bevel_depth = 0.
        sampled.bevel_object = None
        sampled.extrude = 0.
        sampled.use_fake_user = False
        source_obj['pgx_author_backup' if first_backup is None else 'pgx_author_previous_backup'] = backup
        source_obj['pgx_editable_curve'] = True
        source_obj.data = sampled
        changed_data = True
        source_obj.update_tag(refresh={'OBJECT', 'DATA'})
        _record_density_state(source_obj, density)
        return source_obj
    except Exception:
        if changed_data:
            source_obj.data = old_data
        for key, value in old_properties.items():
            if key in old_property_keys:
                source_obj[key] = value
            elif key in source_obj:
                del source_obj[key]
        source_obj.update_tag(refresh={'OBJECT', 'DATA'})
        if sampled is not None and sampled.users == 0:
            bpy.data.curves.remove(sampled)
        if backup is not None:
            bpy.data.objects.remove(backup, do_unlink=True)
        raise


def _density_value(density):
    if density is None:
        return None
    if isinstance(density, bool):
        raise ValueError('Curve density must be a finite nonnegative number')
    try:
        value = float(density)
    except (TypeError, ValueError):
        raise ValueError('Curve density must be a finite nonnegative number') from None
    if not math.isfinite(value) or value < 0.:
        raise ValueError('Curve density must be a finite nonnegative number')
    return value


def _density_snapshot_geometry(nodes, links, info, geometry, density):
    """Sample in WORLD and encode physical radius against the new polyline."""
    def math_node(operation, a, b=0.):
        node = nodes.new('ShaderNodeMath')
        node.operation = operation
        for socket, value in zip(node.inputs, (a, b)):
            if isinstance(value, bpy.types.NodeSocket):
                links.new(value, socket)
            else:
                socket.default_value = value
        return node.outputs[0]

    def store(geo, name, value, domain='POINT', kind='FLOAT'):
        node = nodes.new('GeometryNodeStoreNamedAttribute')
        node.domain = domain
        node.data_type = kind
        node.inputs['Name'].default_value = name
        links.new(geo, node.inputs['Geometry'])
        links.new(value, node.inputs['Value'])
        return node.outputs['Geometry']

    def attribute(name, kind='FLOAT'):
        node = nodes.new('GeometryNodeInputNamedAttribute')
        node.data_type = kind
        node.inputs['Name'].default_value = name
        return node.outputs['Attribute']

    native = nodes.new('GeometryNodeInputRadius')
    geometry = store(geometry, 'pgx_io_source_multiplier', native.outputs['Radius'])
    world = nodes.new('GeometryNodeTransform')
    world.inputs['Mode'].default_value = 'Matrix'
    links.new(geometry, world.inputs['Geometry'])
    links.new(info.outputs['Transform'], world.inputs['Transform'])
    restore = nodes.new('GeometryNodeSetCurveRadius')
    links.new(world.outputs['Geometry'], restore.inputs['Curve'])
    links.new(attribute('pgx_io_source_multiplier'), restore.inputs['Radius'])
    length = nodes.new('GeometryNodeSplineLength').outputs['Length']
    geometry = store(restore.outputs['Curve'], 'pgx_io_old_length', length, 'CURVE')
    geometry = store(geometry, 'pgx_io_closed',
                     nodes.new('GeometryNodeInputSplineCyclic').outputs['Cyclic'], 'CURVE', 'BOOLEAN')
    count = math_node('ADD', math_node('CEIL', math_node('MULTIPLY', length, density)), 1.)
    count = math_node('MINIMUM', math_node('MAXIMUM', count, 2.), 65537.)
    geometry = store(geometry, 'pgx_io_count', count, 'CURVE', 'INT')
    resample = nodes.new('GeometryNodeResampleCurve')
    resample.inputs['Mode'].default_value = 'Count'
    links.new(geometry, resample.inputs['Curve'])
    links.new(attribute('pgx_io_count', 'INT'), resample.inputs['Count'])
    # Count samples the old WORLD arc uniformly. This original arc coordinate
    # must not be replaced by the shorter sampled polyline's arc coordinate.
    point_index = nodes.new('GeometryNodeInputIndex')
    curve_of_point = nodes.new('GeometryNodeCurveOfPoint')
    links.new(point_index.outputs['Index'], curve_of_point.inputs['Point Index'])
    original_u = math_node('DIVIDE', curve_of_point.outputs['Index in Curve'],
                           math_node('SUBTRACT', attribute('pgx_io_count', 'INT'), 1.))
    old_reference = math_node('MULTIPLY', PROFILE['k'], attribute('pgx_io_old_length'))
    old_reference = math_node('MULTIPLY', old_reference,
                              math_node('SUBTRACT', 1., math_node('MULTIPLY', 1. - PROFILE['tip_ratio'], original_u)))
    sampled_multiplier = nodes.new('GeometryNodeInputRadius').outputs['Radius']
    sampled_radius = math_node('MULTIPLY', old_reference, sampled_multiplier)
    geometry = store(resample.outputs['Curve'], 'pgx_io_sample_radius', sampled_radius)
    geometry = store(geometry, 'pgx_io_original_u', original_u)
    new_length = nodes.new('GeometryNodeSplineLength').outputs['Length']
    new_u = nodes.new('GeometryNodeSplineParameter').outputs['Factor']
    geometry = store(geometry, 'pgx_io_new_length', new_length, 'CURVE')
    geometry = store(geometry, 'pgx_io_new_u', new_u)
    new_reference = math_node('MULTIPLY', PROFILE['k'], attribute('pgx_io_new_length'))
    new_reference = math_node('MULTIPLY', new_reference,
                              math_node('SUBTRACT', 1., math_node('MULTIPLY', 1. - PROFILE['tip_ratio'], attribute('pgx_io_new_u'))))
    encoded = math_node('DIVIDE', attribute('pgx_io_sample_radius'), new_reference)
    geometry = store(geometry, 'pgx_io_encoded_multiplier', encoded)
    inverse = nodes.new('FunctionNodeInvertMatrix')
    links.new(info.outputs['Transform'], inverse.inputs['Matrix'])
    local = nodes.new('GeometryNodeTransform')
    local.inputs['Mode'].default_value = 'Matrix'
    links.new(geometry, local.inputs['Geometry'])
    links.new(inverse.outputs['Matrix'], local.inputs['Transform'])
    return local.outputs['Geometry'], attribute('pgx_io_encoded_multiplier')


def _evaluated_snapshot(source, name, *, density=None):
    """Freeze ONLY a GN source's curve component as local POLY splines."""
    density = _density_value(density)
    if density is not None:
        bpy.context.view_layer.update()
        matrix = source.matrix_world
        if not all(math.isfinite(value) for row in matrix for value in row):
            raise ValueError('Curve source has a nonfinite world matrix')
        try:
            matrix.inverted()
        except (ValueError, ZeroDivisionError):
            raise ValueError('Curve density sampling requires an invertible source matrix') from None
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
        if density is None:
            resample = nodes.new('GeometryNodeResampleCurve')
            resample.inputs['Mode'].default_value = 'Evaluated'
            links.new(separate.outputs['Curve'], resample.inputs['Curve'])
            snapshot_geometry = resample.outputs['Curve']
            native_radius = nodes.new('GeometryNodeInputRadius')
            native_radius.label = 'Native multiplier is authoritative; no stale cache'
            snapshot_multiplier = native_radius.outputs['Radius']
        else:
            snapshot_geometry, snapshot_multiplier = _density_snapshot_geometry(
                nodes, links, info, separate.outputs['Curve'], density)

        multiplier = nodes.new('GeometryNodeStoreNamedAttribute')
        multiplier.data_type = 'FLOAT'
        multiplier.domain = 'POINT'
        multiplier.inputs['Name'].default_value = 'pgx_io_multiplier'
        links.new(snapshot_geometry, multiplier.inputs['Geometry'])
        links.new(snapshot_multiplier, multiplier.inputs['Value'])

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
        if density is not None:
            for key in ('pgx_io_old_length', 'pgx_io_new_length', 'pgx_io_count',
                        'pgx_io_sample_radius', 'pgx_io_new_u', 'pgx_io_closed'):
                attr = mesh.attributes.get(key)
                if attr is None or len(attr.data) < len(vertices):
                    raise ValueError('Density snapshot lacks POINT attribute ' + key)
                attrs[key] = attr
        grouped = {}
        sampling = {}
        for index, vertex in enumerate(vertices):
            spline_index = int(round(attrs['pgx_io_spline'].data[index].value))
            u = float(attrs['pgx_io_u'].data[index].value)
            radius = float(attrs['pgx_io_multiplier'].data[index].value)
            co = (float(vertex.co.x), float(vertex.co.y), float(vertex.co.z))
            grouped.setdefault(spline_index, []).append((u, co, radius))
            if density is not None:
                if attrs['pgx_io_closed'].data[index].value:
                    raise ValueError('Density snapshots require open curve splines')
                old_length = float(attrs['pgx_io_old_length'].data[index].value)
                new_length = float(attrs['pgx_io_new_length'].data[index].value)
                sampled_radius = float(attrs['pgx_io_sample_radius'].data[index].value)
                new_u = float(attrs['pgx_io_new_u'].data[index].value)
                if (not all(math.isfinite(v) for v in (old_length, new_length, sampled_radius, radius, new_u))
                        or min(old_length, new_length) <= 1e-12 or sampled_radius < 0. or radius < 0.):
                    raise ValueError('Density snapshot requires positive spline lengths and finite nonnegative radii')
                decoded = PROFILE['k'] * new_length * (1. - (1. - PROFILE['tip_ratio']) * new_u) * radius
                observed = sampling.setdefault(spline_index, {
                    'spline': spline_index, 'old_world_length': old_length,
                    'new_world_length': new_length,
                    'points': int(attrs['pgx_io_count'].data[index].value),
                    'max_sample_radius_decode_error': 0.,
                })
                observed['max_sample_radius_decode_error'] = max(
                    observed['max_sample_radius_decode_error'], abs(decoded - sampled_radius))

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
        if density is not None:
            result_curve['pgx_snapshot_sampling'] = json.dumps({
                'mode': 'independent-world-segment-density', 'density': density,
                'count_rule': 'min(65537,max(2,ceil(old_world_length*density)+1))',
                'radius_policy': 'Preserve physical radius at new samples; normalize against new world polyline length and arc.',
                'splines': [sampling[key] for key in sorted(sampling)],
            })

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
