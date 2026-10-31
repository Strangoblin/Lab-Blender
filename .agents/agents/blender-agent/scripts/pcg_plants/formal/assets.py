"""Build-time leaf prototypes and explicit, stable crown anchor tables."""
from pathlib import Path
import hashlib
import json
import math

import bpy
import numpy as np
from mathutils import Vector

KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')


def stable_id(text):
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], 'little') & 0x7fffffff


def load_crowns(path):
    with bpy.data.libraries.load(str(path), link=False) as (available, loaded):
        if 'PGR_Registry.json' not in available.texts:
            raise ValueError('Missing accepted crown registry')
        loaded.texts = ['PGR_Registry.json']
    return json.loads(loaded.texts[0].as_string())['recipes']


def load_prototypes(path, collection):
    names = ['PCGL_' + key + '_Cluster_' + variant for key in KEYS for variant in 'ABCD']
    with bpy.data.libraries.load(str(path), link=False) as (available, loaded):
        if not set(names).issubset(available.meshes):
            raise ValueError('Leaf library prototype meshes do not match the accepted library')
        loaded.meshes = list(names)
    result = {}
    for key in KEYS:
        group = bpy.data.collections.new('PCGP_' + key + '__Prototypes')
        collection.children.link(group)
        objects = []
        for variant in 'ABCD':
            data = loaded.meshes[names.index('PCGL_' + key + '_Cluster_' + variant)]
            obj = bpy.data.objects.new('PCGP_' + key + '_Leaf_' + variant, data)
            group.objects.link(obj)
            obj.hide_render = True
            obj['pcgp_role'] = 'leaf-prototype'
            obj['pcgp_variant'] = len(objects)
            # Instance roots are restored below when fitting the measured slots.
            objects.append(obj)
        result[key] = {'collection': group, 'objects': objects}
    return result


def attr(mesh, name, values, kind='FLOAT'):
    field, width = ('vector', 3) if kind == 'FLOAT_VECTOR' else (('color', 4) if kind == 'FLOAT_COLOR' else ('value', 1))
    data = mesh.attributes.new(name, kind, 'POINT')
    values = [float(v) for row in values for v in row] if width > 1 else values
    data.data.foreach_set(field, values)


def nearest(points, point):
    p = np.asarray(points, dtype=float)
    q = np.asarray(point, dtype=float)
    segment = p[1:] - p[:-1]
    denominator = np.einsum('ij,ij->i', segment, segment)
    t = np.clip(np.einsum('ij,ij->i', q - p[:-1], segment) / np.maximum(denominator, 1e-20), 0., 1.)
    positions = p[:-1] + segment * t[:, None]
    index = int(np.argmin(np.linalg.norm(positions - q, axis=1)))
    return (index + float(t[index])) / (len(p) - 1), positions[index], index, float(t[index])


def select_slots(groups, count):
    """Stable farthest-point representatives preserve the measured crown extent."""
    rows = sorted(groups, key=lambda row: int(row['id']))
    chosen = [0]
    xyz = np.asarray([row['pivot'] for row in rows])
    while len(chosen) < min(count, len(rows)):
        distance = np.min(np.linalg.norm(xyz[:, None] - xyz[chosen][None], axis=2), axis=1)
        distance[chosen] = -1.
        chosen.append(int(np.argmax(distance)))
    return [rows[i] for i in chosen]


def current_axis_rows(source, modifier_name):
    # Native reader only; all distribution decisions are computed independently
    # from the sealed crown records and explicit basis coordinates.
    from pcg_plants.experiments.unified_curves.qa_helpers import Probe, attr as read_attr
    probe = Probe(source, modifier_name)
    try:
        record = probe.take('formal-rest-anchor-curve', 'Curves')
        ids, u = read_attr(record, 'pgx_axis'), read_attr(record, 'pgx_source_u')
        spline_ids = read_attr(record, 'qa_spline')
        result = {}
        for axis in sorted(set(map(int, ids))):
            indices = np.flatnonzero(ids == axis)
            indices = indices[np.argsort(u[indices], kind='stable')]
            co = record['co'][indices]
            inverse = np.asarray(source.matrix_world.inverted())
            co = co @ inverse[:3, :3].T + inverse[:3, 3]
            tangents = np.gradient(co, axis=0)
            tangents /= np.maximum(np.linalg.norm(tangents, axis=1)[:, None], 1e-20)
            result[axis] = {'co': co, 'u': u[indices], 'tangent': tangents,
                            'spline': int(spline_ids[indices[0]]), 'length': float(np.linalg.norm(np.diff(co, axis=0), axis=1).sum())}
        return result
    finally:
        del probe


def prepare_anchors(key, crown_recipe, basis, source, modifier_name, prototypes, collection):
    """One tri-card slot replaces about three indivisible measured card groups."""
    observed = current_axis_rows(source, modifier_name)
    group_rows = {int(row['id']): row for row in crown_recipe['foliage']['groups']}
    columns = {name: [] for name in ('pcgp_anchor_id', 'pcgp_cluster_id', 'pcgp_axis', 'pcgp_spline',
                                    'pcgp_source_u', 'pcgp_rest_anchor', 'pcgp_rest_tangent', 'pcgp_rest_length',
                                    'pcgp_rest_rotation', 'pcgp_base_scale', 'pcgp_variant', 'pcgp_extent')}
    points = []
    slot_records = []
    for cluster in crown_recipe['growth']['crown_clusters']:
        axis = int(cluster['axis'])
        if axis not in observed or axis not in basis:
            raise ValueError('Missing explicitly owned foliage axis ' + str(axis))
        original = [point.co[:3] for point in basis[axis].data.splines[0].points]
        count = max(1, int(round(len(cluster['members']) / 3.)))
        members = [group_rows[int(identity)] for identity in cluster['members']]
        rows = select_slots(members, count)
        scale = math.sqrt(len(members) / (3. * len(rows)))
        for row in rows:
            pivot = np.asarray(row['pivot'], dtype=float)
            u, _, _, _ = nearest(original, pivot)
            measured = observed[axis]
            anchor = np.asarray([np.interp(u, measured['u'], measured['co'][:, i]) for i in range(3)])
            tangent = Vector([np.interp(u, measured['u'], measured['tangent'][:, i]) for i in range(3)]).normalized()
            direction = Vector(pivot - anchor)
            direction = (direction.normalized() * .65 + tangent * .35) if direction.length > 1e-8 else tangent
            if direction.length < 1e-8:
                direction = Vector((0., 0., 1.))
            rotation = direction.to_track_quat('Z', 'Y')
            identity = stable_id(key + '/slot/' + str(cluster['persistent_id']) + '/' + str(row['id']))
            variant = identity % 4
            proto = prototypes[variant].data
            low = Vector(tuple(min(v.co[i] for v in proto.vertices) for i in range(3)))
            high = Vector(tuple(max(v.co[i] for v in proto.vertices) for i in range(3)))
            center = (low + high) * .5
            root = Vector(pivot) - rotation @ (center * scale)
            points.append(root)
            values = {'pcgp_anchor_id': identity, 'pcgp_cluster_id': int(cluster['persistent_id']),
                      'pcgp_axis': axis, 'pcgp_spline': measured['spline'], 'pcgp_source_u': u,
                      'pcgp_rest_anchor': anchor.tolist(), 'pcgp_rest_tangent': tuple(tangent),
                      'pcgp_rest_length': measured['length'], 'pcgp_rest_rotation': tuple(rotation.to_euler()),
                      'pcgp_base_scale': scale, 'pcgp_variant': variant,
                      'pcgp_extent': max(float(cluster['extent']), .05)}
            for name, value in values.items():
                columns[name].append(value)
            slot_records.append(dict(values, position=list(root), measured_group=int(row['id'])))
    mesh = bpy.data.meshes.new('PCGP_' + key + '__Anchors')
    mesh.from_pydata(points, [], [])
    for name, values in columns.items():
        kind = 'FLOAT_VECTOR' if name in {'pcgp_rest_anchor', 'pcgp_rest_tangent', 'pcgp_rest_rotation'} else (
            'INT' if name in {'pcgp_anchor_id', 'pcgp_cluster_id', 'pcgp_axis', 'pcgp_spline', 'pcgp_variant'} else 'FLOAT')
        attr(mesh, name, values, kind)
    obj = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(obj)
    obj.hide_render = True
    obj['pcgp_role'] = 'foliage-anchor-data'
    obj['pcgp_slots'] = len(points)
    obj['pcgp_crown_clusters'] = len(crown_recipe['growth']['crown_clusters'])
    return obj, slot_records
