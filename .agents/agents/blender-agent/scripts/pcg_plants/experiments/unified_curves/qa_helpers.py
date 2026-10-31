"""Independent disposable readers for the unified-curve acceptance checks.

This module never imports a production builder and never saves a blend.  The
wire reader captures the native Radius before converting curve components.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import time

import bpy
import numpy as np
from mathutils import Matrix


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sockets(tree, direction='INPUT'):
    return {s.name: s for s in tree.interface.items_tree
            if s.item_type == 'SOCKET' and s.in_out == direction}


def update(*objects):
    for obj in objects:
        if obj is not None:
            if obj.data:
                obj.data.update_tag()
            obj.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    bpy.context.evaluated_depsgraph_get().update()


def parameters(modifier):
    result = {}
    holders = getattr(getattr(modifier, 'properties', None), 'inputs', None)
    for name, socket in sockets(modifier.node_group).items():
        if socket.socket_type == 'NodeSocketGeometry':
            continue
        try:
            typed = getattr(holders, socket.identifier) if holders is not None else None
            value = typed.value if typed is not None else modifier.get(socket.identifier, socket.default_value)
            # Vector RNA arrays become invalid after swapping the modifier's
            # group. Snapshot values, while keeping real datablock references.
            result[name] = (value if value is None or isinstance(value, (str, int, float, bool, bpy.types.ID))
                            else tuple(value))
        except AttributeError:
            continue
    return result


def set_parameters(modifier, changes):
    ports = sockets(modifier.node_group)
    holders = getattr(getattr(modifier, 'properties', None), 'inputs', None)
    for name, value in changes.items():
        if name not in ports:
            raise KeyError('Unknown QA parameter: ' + name)
        typed = getattr(holders, ports[name].identifier) if holders is not None else None
        if typed is not None:
            if getattr(typed, 'type', None) == 'ATTRIBUTE':
                typed.type = 'VALUE'
            typed.value = value
        else:
            modifier[ports[name].identifier] = value
    update(modifier.id_data)


@contextmanager
def state(modifier, changes):
    defaults = parameters(modifier)
    set_parameters(modifier, changes)
    try:
        yield
    finally:
        set_parameters(modifier, {k: defaults[k] for k in changes})


def transform(points, matrix):
    values = np.asarray(points, dtype=float).reshape((-1, 3))
    full = np.asarray(matrix, dtype=float)
    return values @ full[:3, :3].T + full[:3, 3]


def record_mesh(mesh, matrix):
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', co)
    co = transform(co.reshape((-1, 3)), matrix)
    edges = np.asarray([e.vertices[:] for e in mesh.edges], dtype=np.int32).reshape((-1, 2))
    attrs, domains = {}, {}
    for attr in mesh.attributes:
        definition = {'FLOAT': (1, 'value', np.float64),
                      'INT': (1, 'value', np.int32),
                      'BOOLEAN': (1, 'value', np.int32),
                      'FLOAT_VECTOR': (3, 'vector', np.float64),
                      'FLOAT_COLOR': (4, 'color', np.float64)}.get(attr.data_type)
        if attr.name.startswith('.') or definition is None:
            continue
        width, field, dtype = definition
        values = np.empty(len(attr.data) * width, dtype=dtype)
        attr.data.foreach_get(field, values)
        attrs[attr.name] = values if width == 1 else values.reshape((-1, width))
        domains[attr.name] = attr.domain
    digest = hashlib.sha256(np.ascontiguousarray(co).tobytes() + edges.tobytes()).hexdigest()
    return {'co': co, 'edges': edges, 'attrs': attrs, 'domains': domains,
            'polygons': len(mesh.polygons), 'digest': digest,
            'finite': bool(np.isfinite(co).all() and all(np.isfinite(v).all() for v in attrs.values()))}


def _store(tree, geometry, name, field, data_type='FLOAT', domain='POINT'):
    store = tree.nodes.new('GeometryNodeStoreNamedAttribute')
    store.data_type, store.domain = data_type, domain
    store.inputs['Name'].default_value = name
    tree.links.new(geometry, store.inputs['Geometry'])
    tree.links.new(field, store.inputs['Value'])
    return store.outputs['Geometry']


def route(tree, name):
    output = next(n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput' and n.is_active_output)
    port = output.inputs.get(name)
    if port is None or len(port.links) != 1:
        raise ValueError('Expected one active saved link for output ' + name)
    upstream = port.links[0].from_socket
    main = next(s for s in output.inputs if s.type == 'GEOMETRY')
    for link in list(main.links):
        tree.links.remove(link)
    realize = tree.nodes.new('GeometryNodeRealizeInstances')
    separate = tree.nodes.new('GeometryNodeSeparateComponents')
    tree.links.new(upstream, realize.inputs['Geometry'])
    tree.links.new(realize.outputs['Geometry'], separate.inputs['Geometry'])
    index = tree.nodes.new('GeometryNodeInputIndex')
    radius = tree.nodes.new('GeometryNodeInputRadius')
    factor = tree.nodes.new('GeometryNodeSplineParameter')
    curve = _store(tree, separate.outputs['Curve'], 'qa_spline', index.outputs['Index'], 'INT', 'CURVE')
    curve = _store(tree, curve, 'qa_native_radius', radius.outputs['Radius'])
    curve = _store(tree, curve, 'qa_u', factor.outputs['Factor'])
    wire = tree.nodes.new('GeometryNodeCurveToMesh')
    points = tree.nodes.new('GeometryNodePointsToVertices')
    join = tree.nodes.new('GeometryNodeJoinGeometry')
    tree.links.new(curve, wire.inputs['Curve'])
    tree.links.new(separate.outputs['Point Cloud'], points.inputs['Points'])
    for source in (separate.outputs['Mesh'], wire.outputs['Mesh'], points.outputs['Mesh']):
        tree.links.new(source, join.inputs['Geometry'])
    tree.links.new(join.outputs['Geometry'], main)


class Probe:
    def __init__(self, obj, modifier):
        self.obj = obj
        self.modifier = obj.modifiers[modifier]
        self.original = self.modifier.node_group
        self.records = []

    def take(self, label, output='Geometry', changes=None):
        clone = self.original.copy()
        defaults = parameters(self.modifier)
        started = time.perf_counter()
        try:
            route(clone, output)
            self.modifier.node_group = clone
            set_parameters(self.modifier, defaults)
            if changes:
                set_parameters(self.modifier, changes)
            update(self.obj)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            evaluated = self.obj.evaluated_get(depsgraph)
            mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
            try:
                actual = record_mesh(mesh, self.obj.matrix_world)
            finally:
                evaluated.to_mesh_clear()
            self.records.append({'label': label, 'output': output,
                                 'vertices': len(actual['co']), 'polygons': actual['polygons'],
                                 'digest': actual['digest'], 'seconds': time.perf_counter() - started})
            return actual
        finally:
            self.modifier.node_group = self.original
            set_parameters(self.modifier, defaults)
            bpy.data.node_groups.remove(clone)


def attr(record, name):
    if record['domains'].get(name) != 'POINT' or len(record['attrs'].get(name, [])) != len(record['co']):
        raise ValueError('Missing actual POINT-domain attribute: ' + name)
    return record['attrs'][name]


def axes(record):
    identity = attr(record, 'pgx_axis' if 'pgx_axis' in record['attrs'] else 'qa_spline')
    order = attr(record, 'pgx_u' if 'pgx_u' in record['attrs'] else 'qa_u')
    result = {}
    for value in sorted(set(map(int, identity))):
        indices = np.flatnonzero(identity == value)
        indices = indices[np.argsort(order[indices], kind='stable')]
        result[value] = {'index': indices, 'co': record['co'][indices], 'u': order[indices]}
    return result


def arc(points):
    distances = np.r_[0., np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return distances, float(distances[-1])


def resample(points, count, values=None):
    distance, length = arc(points)
    if length <= 1e-12:
        raise ValueError('Positive QA curve length required')
    target = np.linspace(0., length, count)
    co = np.column_stack([np.interp(target, distance, points[:, c]) for c in range(3)])
    return (co, np.interp(target, distance, values)) if values is not None else co


def maximum_delta(a, b, names=('co',)):
    values = []
    for name in names:
        aa = a[name] if name in a else a['attrs'][name]
        bb = b[name] if name in b else b['attrs'][name]
        if aa.shape != bb.shape:
            return float('inf')
        difference = aa.astype(float) - bb.astype(float)
        values.append(float(np.linalg.norm(difference, axis=1).max()) if difference.ndim == 2 and len(difference)
                      else float(np.abs(difference).max()) if len(difference) else 0.)
    return max(values, default=0.)


def rings(surface, curve, radius_name='pgx_radius'):
    """Measure vertices themselves; attributes are not accepted as geometry."""
    identity, uu, radii = (attr(surface, n) for n in ('pgx_axis', 'pgx_u', radius_name))
    centerlines = axes(curve)
    rows = []
    for axis_id, centerline in centerlines.items():
        indices = np.flatnonzero(identity == axis_id)
        factors = np.unique(uu[indices])
        for factor in factors:
            ring = indices[uu[indices] == factor]
            center = surface['co'][ring].mean(axis=0)
            target_index = int(np.argmin(np.abs(centerline['u'] - factor)))
            target = centerline['co'][target_index]
            measured = np.linalg.norm(surface['co'][ring] - center, axis=1)
            rows.append({'axis': axis_id, 'u': float(factor), 'vertices': len(ring),
                         'center_error': float(np.linalg.norm(center - target)),
                         'radius_error': float(np.abs(measured - radii[ring]).max()),
                         'circular_spread': float(np.ptp(measured))})
    scale = max(float(np.ptp(curve['co'], axis=0).max()), 1.) if len(curve['co']) else 1.
    tolerance = 5e-5 * scale
    expected = sum(len(axis['co']) for axis in centerlines.values())
    passed = len(rows) == expected and all(row['vertices'] >= 8 and max(
        row['center_error'], row['radius_error'], row['circular_spread']) <= tolerance for row in rows)
    return {'passed': passed, 'rings': len(rows), 'expected_rings': expected,
            'minimum_radial_count': min((r['vertices'] for r in rows), default=0),
            'maximum_center_error': max((r['center_error'] for r in rows), default=0.),
            'maximum_radius_error': max((r['radius_error'] for r in rows), default=0.),
            'maximum_circular_spread': max((r['circular_spread'] for r in rows), default=0.),
            'tolerance': tolerance}


@contextmanager
def curve_copy(obj):
    original = obj.data
    obj.data = original.copy()
    try:
        yield obj.data
    finally:
        disposable = obj.data
        obj.data = original
        update(obj)
        bpy.data.curves.remove(disposable)


@contextmanager
def pose(obj):
    original = (obj.parent, obj.matrix_parent_inverse.copy(), obj.matrix_basis.copy())
    try:
        yield
    finally:
        obj.parent, obj.matrix_parent_inverse, obj.matrix_basis = original
        update(obj)


def raw_curve(obj):
    rows = []
    for spline in obj.data.splines:
        points = spline.bezier_points if spline.type == 'BEZIER' else spline.points
        row = {'type': spline.type, 'cyclic': spline.use_cyclic_u,
               'points': [{'co': list(p.co), 'radius': p.radius, 'tilt': p.tilt} for p in points]}
        if spline.type == 'BEZIER':
            for point, saved in zip(points, row['points']):
                saved.update(left=list(point.handle_left), right=list(point.handle_right),
                             left_type=point.handle_left_type, right_type=point.handle_right_type)
        rows.append(row)
    return json.dumps({'matrix': [list(row) for row in obj.matrix_world], 'splines': rows}, sort_keys=True)
