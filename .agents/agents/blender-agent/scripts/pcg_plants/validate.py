"""Read-only, independent Blender reader for the first two tree pilots.

Run with factory startup, disabled autoexec, and --python-exit-code 1.  This
reader never imports the builder or saves a blend.  Temporary group copies
route native outputs into a measurement mesh and are discarded in memory.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
import numpy as np


OPENING_SCENE = bpy.context.scene.name if bpy.context.scene else None
SCRIPT = Path(__file__).resolve()
SCRIPTS = SCRIPT.parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
from pcg.core.rna import (assign_parameters, interface_inventory,
                          interface_sockets, parameters, simple)


OUTPUTS = ('Geometry', 'Skeleton Curves', 'Stems', 'Organs', 'Hosts', 'State',
           'Organ Instances')
INPUTS = ('Height', 'Crown Width', 'Trunk Radius', 'Structure Seed', 'Organ Seed',
          'Foliage Density', 'Organ Scale', 'Show Foliage', 'Smooth Normal',
          'Normal Scale')
INT_ATTRS = ('pt_axis', 'pt_parent', 'pt_order', 'pt_whorl', 'pt_node',
             'pt_path0', 'pt_path1', 'pt_path2', 'pt_path3', 'pt_host_id',
             'pt_slot', 'pt_species', 'pt_structure_seed', 'pt_organ_seed')
VECTOR_ATTRS = ('pt_vec0', 'pt_vec1', 'pt_vec2', 'pt_vec3', 'pt_dir',
                'pt_tangent', 'Normal')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(values):
    return hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


class Audit:
    def __init__(self):
        self.checks = []

    def check(self, name, condition, evidence=None):
        self.checks.append({'name': name, 'passed': bool(condition),
                            'evidence': evidence})
        return bool(condition)


def array_attribute(mesh, name):
    attr = mesh.attributes.get(name)
    if attr is None:
        return None
    if attr.data_type == 'FLOAT_VECTOR':
        values = np.empty(len(attr.data) * 3, dtype=np.float32)
        attr.data.foreach_get('vector', values)
        return values.reshape((-1, 3))
    if attr.data_type in ('INT', 'BOOLEAN'):
        values = np.empty(len(attr.data), dtype=np.int32)
        attr.data.foreach_get('value', values)
        return values
    if attr.data_type == 'FLOAT':
        values = np.empty(len(attr.data), dtype=np.float32)
        attr.data.foreach_get('value', values)
        return values
    return None


def read_mesh(mesh):
    coordinates = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coordinates)
    coordinates = coordinates.reshape((-1, 3))
    attrs = {name: array_attribute(mesh, name)
             for name in INT_ATTRS + VECTOR_ATTRS + ('pt_radius',)}
    attrs = {name: values for name, values in attrs.items() if values is not None}
    public = {
        'vertices': len(mesh.vertices), 'edges': len(mesh.edges),
        'polygons': len(mesh.polygons), 'loops': len(mesh.loops),
        'coordinates_finite': bool(np.isfinite(coordinates).all()),
        'coordinate_sha256': digest(coordinates),
        'bbox_min': coordinates.min(axis=0).tolist() if len(coordinates) else [],
        'bbox_max': coordinates.max(axis=0).tolist() if len(coordinates) else [],
        'materials': [m.name if m else None for m in mesh.materials],
        'material_face_counts': dict(Counter(str(p.material_index)
                                             for p in mesh.polygons)),
        'attributes': {},
    }
    for name, values in attrs.items():
        attr = mesh.attributes[name]
        record = {'type': attr.data_type, 'domain': attr.domain,
                  'count': len(values), 'finite': bool(np.isfinite(values).all()),
                  'sha256': digest(values)}
        if values.ndim == 1:
            record['min'] = float(values.min()) if len(values) else None
            record['max'] = float(values.max()) if len(values) else None
            if attr.data_type == 'INT':
                record['unique_count'] = len(np.unique(values))
        else:
            lengths = np.linalg.norm(values, axis=1)
            record.update(length_min=float(lengths.min()) if len(values) else None,
                          length_max=float(lengths.max()) if len(values) else None,
                          zero_count=int(np.sum(lengths < 1e-7)))
        public['attributes'][name] = record
    return {'public': public, 'co': coordinates, 'attrs': attrs}


def route_output(tree, output, *, native=False):
    """Route a named output to the modifier's first geometry output."""
    group_output = next(n for n in tree.nodes
                        if n.bl_idname == 'NodeGroupOutput' and n.is_active_output)
    selected = group_output.inputs.get(output)
    if selected is None or len(selected.links) != 1:
        raise ValueError('Expected one connection to output: ' + output)
    upstream = selected.links[0].from_socket
    destination = group_output.inputs[0]
    for link in list(destination.links):
        tree.links.remove(link)
    if native:
        tree.links.new(upstream, destination)
        return
    realize = tree.nodes.new('GeometryNodeRealizeInstances')
    separate = tree.nodes.new('GeometryNodeSeparateComponents')
    curves = tree.nodes.new('GeometryNodeCurveToMesh')
    points = tree.nodes.new('GeometryNodePointsToVertices')
    join = tree.nodes.new('GeometryNodeJoinGeometry')
    tree.links.new(upstream, realize.inputs['Geometry'])
    tree.links.new(realize.outputs['Geometry'], separate.inputs['Geometry'])
    tree.links.new(separate.outputs['Mesh'], join.inputs['Geometry'])
    tree.links.new(separate.outputs['Curve'], curves.inputs['Curve'])
    tree.links.new(curves.outputs['Mesh'], join.inputs['Geometry'])
    tree.links.new(separate.outputs['Point Cloud'], points.inputs['Points'])
    tree.links.new(points.outputs['Mesh'], join.inputs['Geometry'])
    tree.links.new(join.outputs['Geometry'], destination)


class Probe:
    def __init__(self, obj):
        self.obj = obj
        self.modifier = obj.modifiers.get('PCG Tree')
        if self.modifier is None or self.modifier.type != 'NODES':
            raise ValueError('Missing NODES modifier PCG Tree on ' + obj.name)
        self.original = self.modifier.node_group
        self.original_parameters = parameters(self.modifier)
        self.records = []

    def take(self, label, output, values=None, *, native=False):
        tree = self.original.copy()
        tree.name = '.QA_' + self.obj.name + '_' + output
        try:
            route_output(tree, output, native=native)
            self.modifier.node_group = tree
            assign_parameters(self.modifier, self.original_parameters, defaults=False)
            if values:
                assign_parameters(self.modifier, values, defaults=False)
            actual = parameters(self.modifier)
            self.obj.update_tag()
            started = time.perf_counter()
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            evaluated = self.obj.evaluated_get(graph)
            mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
            try:
                record = read_mesh(mesh)
                record['public'].update(label=label, output=output, parameters=actual,
                                        seconds=time.perf_counter() - started)
                if native:
                    instances = [instance for instance in graph.object_instances
                                 if instance.is_instance and instance.parent
                                 and instance.parent.original == self.obj]
                    record['public']['native_instance_count'] = len(instances)
                self.records.append(record['public'])
                return record
            finally:
                evaluated.to_mesh_clear()
        finally:
            self.modifier.node_group = self.original
            assign_parameters(self.modifier, self.original_parameters, defaults=False)
            self.obj.update_tag()
            bpy.data.node_groups.remove(tree)


def geometry_signature(record):
    p = record['public']
    return (p['vertices'], p['edges'], p['polygons'], p['coordinate_sha256'])


def usable(record):
    p = record['public']
    return p['vertices'] > 0 and p['coordinates_finite']


def check_geometry(audit, prefix, record, *, faces=False):
    p = record['public']
    audit.check(prefix + '.nonempty_finite', usable(record), p)
    if faces:
        audit.check(prefix + '.has_faces', p['polygons'] > 0, p['polygons'])
    for name, attribute in p['attributes'].items():
        audit.check(prefix + '.' + name + '.finite', attribute['finite'])


def grouped_points(record, key='pt_axis'):
    attrs = record['attrs']
    if key not in attrs:
        return {}
    groups = {}
    for value in np.unique(attrs[key]):
        indexes = np.where(attrs[key] == value)[0]
        if 'pt_node' in attrs:
            indexes = indexes[np.argsort(attrs['pt_node'][indexes], kind='stable')]
        groups[int(value)] = indexes
    return groups


def distance_to_polyline(point, polyline):
    if len(polyline) < 2:
        return float(np.linalg.norm(point - polyline[0])) if len(polyline) else float('inf')
    starts, delta = polyline[:-1], np.diff(polyline, axis=0)
    denominator = np.einsum('ij,ij->i', delta, delta)
    u = np.divide(np.einsum('ij,ij->i', point - starts, delta), denominator,
                  out=np.zeros(len(delta)), where=denominator > 1e-15)
    nearest = starts + np.clip(u, 0, 1)[:, None] * delta
    return float(np.linalg.norm(nearest - point, axis=1).min())


def attachment_errors(skeleton, hosts=None):
    groups = grouped_points(skeleton)
    errors = []
    attrs, co = skeleton['attrs'], skeleton['co']
    for axis, indexes in groups.items():
        parent = int(attrs['pt_parent'][indexes[0]])
        if parent < 0:
            continue
        if parent not in groups:
            errors.append({'axis': axis, 'parent': parent, 'distance': None})
            continue
        errors.append({'axis': axis, 'parent': parent,
                       'distance': distance_to_polyline(co[indexes[0]], co[groups[parent]])})
    host_errors = []
    if hosts is not None and 'pt_axis' in hosts['attrs']:
        host_attrs = hosts['attrs']
        for i, point in enumerate(hosts['co']):
            parent = int(host_attrs['pt_axis'][i])
            host_errors.append({'host': int(host_attrs['pt_host_id'][i])
                                if 'pt_host_id' in host_attrs else i,
                                'axis': parent,
                                'distance': distance_to_polyline(point, co[groups[parent]])
                                if parent in groups else None})
    return errors, host_errors


def check_attachments(audit, prefix, skeleton, hosts, height):
    required = ('pt_axis', 'pt_parent', 'pt_node')
    if not audit.check(prefix + '.attachment_attributes',
                       all(name in skeleton['attrs'] for name in required)):
        return
    branches, organs = attachment_errors(skeleton, hosts)
    tolerance = max(2e-5, height * 2e-5)
    audit.check(prefix + '.branch_connections', all(e['distance'] is not None
                and e['distance'] <= tolerance for e in branches),
                {'tolerance': tolerance, 'count': len(branches),
                 'max_distance': max((e['distance'] for e in branches
                                      if e['distance'] is not None), default=None),
                 'failures': [e for e in branches if e['distance'] is None
                              or e['distance'] > tolerance][:30]})
    audit.check(prefix + '.host_connections', bool(organs) and all(
                e['distance'] is not None and e['distance'] <= tolerance for e in organs),
                {'tolerance': tolerance, 'count': len(organs),
                 'max_distance': max((e['distance'] for e in organs
                                      if e['distance'] is not None), default=None),
                 'failures': [e for e in organs if e['distance'] is None
                              or e['distance'] > tolerance][:30]})


def check_wood_thickness(audit, prefix, skeleton, stems, trunk_radius, height):
    """Measure tube rings against the actual evaluated centerline.

    A positive radius attribute alone says nothing about the produced surface.
    In Blender 5.2 Curve to Mesh requires its Scale field explicitly connected;
    this check also catches a constant one-metre profile on every small twig.
    """
    sa, wa = skeleton['attrs'], stems['attrs']
    required = ('pt_axis', 'pt_node', 'pt_radius')
    if not audit.check(prefix + '.wood_ring_attributes',
                       all(name in sa and name in wa for name in required)):
        return
    centers = {(int(axis), int(node)): index
               for index, (axis, node) in enumerate(zip(sa['pt_axis'], sa['pt_node']))}
    rings = {}
    for index, (axis, node) in enumerate(zip(wa['pt_axis'], wa['pt_node'])):
        rings.setdefault((int(axis), int(node)), []).append(index)
    audit.check(prefix + '.wood_ring_coverage', set(centers) == set(rings),
                {'centerline_points': len(centers), 'rings': len(rings),
                 'missing': [list(k) for k in set(centers) - set(rings)][:20],
                 'extra': [list(k) for k in set(rings) - set(centers)][:20]})
    measurements, failures = {}, []
    for key, center_index in centers.items():
        if key not in rings:
            continue
        center = skeleton['co'][center_index]
        expected = float(sa['pt_radius'][center_index]) * trunk_radius
        distances = np.linalg.norm(stems['co'][rings[key]] - center, axis=1)
        observed = float(np.mean(distances))
        tolerance = max(5e-6, expected * 2e-4, height * 2e-6)
        measurements[key] = {'expected': expected, 'observed': observed,
                             'min': float(distances.min()), 'max': float(distances.max()),
                             'vertices': len(distances), 'tolerance': tolerance}
        if len(distances) < 3 or np.max(np.abs(distances - expected)) > tolerance:
            failures.append({'axis': key[0], 'node': key[1], **measurements[key]})
    audit.check(prefix + '.wood_surface_matches_radius_field',
                bool(measurements) and not failures,
                {'measured_sections': len(measurements), 'failed_sections': len(failures),
                 'failures': failures[:25]})
    roots = [key for key, index in centers.items()
             if 'pt_order' in sa and int(sa['pt_order'][index]) == 0]
    base_key = min(roots, key=lambda key: key[1]) if roots else None
    base = measurements.get(base_key)
    audit.check(prefix + '.trunk_base_matches_public_radius', base is not None
                and abs(base['observed'] - trunk_radius) <= base['tolerance'], base)
    per_axis = {}
    for key in measurements:
        per_axis.setdefault(key[0], []).append(key)
    taper_failures = []
    for axis, keys in per_axis.items():
        ordered = sorted(keys, key=lambda key: key[1])
        base, tip = measurements[ordered[0]], measurements[ordered[-1]]
        if not (tip['observed'] < base['observed']
                and tip['expected'] < base['expected']):
            taper_failures.append({'axis': axis, 'base': base, 'tip': tip})
    audit.check(prefix + '.all_axes_taper_in_actual_surface',
                bool(per_axis) and not taper_failures,
                {'axes': len(per_axis), 'failures': taper_failures[:20]})


def check_scaffold(audit, prefix, obj, registry):
    source = read_mesh(obj.data)
    attrs = source['attrs']
    required = ('pt_axis', 'pt_parent', 'pt_order', 'pt_whorl', 'pt_node',
                'pt_radius', 'pt_path0', 'pt_path1', 'pt_path2', 'pt_path3',
                'pt_vec0', 'pt_vec1', 'pt_vec2', 'pt_vec3')
    if not audit.check(prefix + '.scaffold_attributes',
                       all(name in attrs for name in required), list(attrs)):
        return source
    audit.check(prefix + '.scaffold_nonempty_finite', usable(source))
    audit.check(prefix + '.scaffold_count_matches_registry',
                len(source['co']) == registry.get('scaffold_point_count'))
    audit.check(prefix + '.positive_radii', bool(np.all(attrs['pt_radius'] > 0)),
                {'min': float(attrs['pt_radius'].min())})
    reconstructed = sum(attrs['pt_vec' + str(i)] for i in range(4))
    error = float(np.max(np.linalg.norm(reconstructed - source['co'], axis=1)))
    audit.check(prefix + '.ancestor_vectors_reconstruct_positions', error < 2e-5, error)
    groups = grouped_points(source)
    ids = set(groups)
    for axis, indexes in groups.items():
        parent_values = set(int(v) for v in attrs['pt_parent'][indexes])
        order_values = set(int(v) for v in attrs['pt_order'][indexes])
        parent = next(iter(parent_values))
        order = next(iter(order_values))
        audit.check(prefix + '.axis_' + str(axis) + '.identity',
                    len(parent_values) == 1 and len(order_values) == 1
                    and parent != axis and (parent < 0 or parent in ids)
                    and len(set(int(v) for v in attrs['pt_node'][indexes])) == len(indexes),
                    {'parent': sorted(parent_values), 'order': sorted(order_values),
                     'points': len(indexes)})
        if parent >= 0 and parent in ids:
            parent_order = int(attrs['pt_order'][groups[parent][0]])
            audit.check(prefix + '.axis_' + str(axis) + '.order', order == parent_order + 1)
    for i in range(4):
        values = set(int(v) for v in attrs['pt_path' + str(i)])
        audit.check(prefix + '.ancestor_path_' + str(i) + '.valid',
                    values <= ids | {-1}, sorted(values - ids - {-1}))
    primary = [idx for idx in groups.values() if int(attrs['pt_order'][idx[0]]) == 1]
    if prefix == 'PSYL':
        whorls = Counter(int(attrs['pt_whorl'][idx[0]]) for idx in primary)
        audit.check('PSYL.primary_whorls', len(whorls) >= 3
                    and all(k >= 0 and v >= 3 for k, v in whorls.items()), dict(whorls))
        errors = []
        for whorl in whorls:
            starts = [source['co'][idx[0]] for idx in primary
                      if int(attrs['pt_whorl'][idx[0]]) == whorl]
            errors.append(float(np.ptp(np.asarray(starts)[:, 2])))
        audit.check('PSYL.whorl_common_height', all(e < 2e-5 for e in errors), errors)
        lengths = [(float(source['co'][idx[0], 2]),
                    float(np.linalg.norm(np.diff(source['co'][idx], axis=0), axis=1).sum()))
                   for idx in primary]
        midpoint = float(np.median([item[0] for item in lengths])) if lengths else 0
        lower = [item[1] for item in lengths if item[0] <= midpoint]
        upper = [item[1] for item in lengths if item[0] > midpoint]
        audit.check('PSYL.young_crown_branch_envelope', bool(lower and upper)
                    and float(np.mean(lower)) > float(np.mean(upper)), lengths)
    elif prefix == 'QROB':
        audit.check('QROB.multiple_major_axes', len(primary) >= 3, len(primary))
        rise_outward = []
        for idx in primary:
            delta = source['co'][idx[-1]] - source['co'][idx[0]]
            rise_outward.append({'rise': float(delta[2]),
                                 'spread': float(np.linalg.norm(delta[:2]))})
        audit.check('QROB.major_axes_rise_and_spread', bool(rise_outward)
                    and all(v['rise'] > 0 and v['spread'] > 0 for v in rise_outward),
                    rise_outward)
    return source


def host_geometry(record):
    """Per semantic host geometry detects density-induced orientation drift."""
    attrs, co = record['attrs'], record['co']
    ids = attrs.get('pt_host_id')
    if ids is None or len(ids) != len(co):
        return {}
    groups = {}
    for host in np.unique(ids):
        indexes = np.where(ids == host)[0]
        values = np.rint(co[indexes].astype(np.float64) * 1e6).astype(np.int64)
        values = values[np.lexsort((values[:, 2], values[:, 1], values[:, 0]))]
        groups[int(host)] = digest(values)
    return groups


def canonical_tree(tree):
    nodes = []
    for node in tree.nodes:
        item = {'name': node.name, 'type': node.bl_idname, 'mute': node.mute,
                'inputs': [(s.identifier, simple(s.default_value))
                           for s in node.inputs if hasattr(s, 'default_value')]}
        for field in ('operation', 'data_type', 'domain', 'mode', 'clamp',
                      'interpolation_type', 'legacy_corner_normals'):
            if hasattr(node, field):
                item[field] = simple(getattr(node, field))
        if node.bl_idname == 'GeometryNodeCaptureAttribute':
            item['capture_items'] = [(i.name, i.data_type) for i in node.capture_items]
        nodes.append(item)
    interface = [{k: v for k, v in item.items() if k not in ('description',)}
                 for item in interface_inventory(tree)]
    links = sorted((l.from_node.name, l.from_socket.identifier,
                    l.to_node.name, l.to_socket.identifier) for l in tree.links)
    return {'nodes': sorted(nodes, key=lambda item: item['name']),
            'links': links, 'interface': interface}


def check_material_surface(audit, prefix, material):
    """Inspect the active shader path, including Blender 5.2 BSDF Weight."""
    tree = material.node_tree if material is not None else None
    outputs = ([node for node in tree.nodes if node.bl_idname == 'ShaderNodeOutputMaterial'
                and node.is_active_output and node.target in ('ALL', 'EEVEE')]
               if tree is not None else [])
    pending = [link.from_node for output in outputs for link in output.inputs['Surface'].links]
    reachable, visited = [], set()
    while pending:
        node = pending.pop()
        if node.as_pointer() in visited:
            continue
        visited.add(node.as_pointer())
        reachable.append(node)
        pending.extend(link.from_node for socket in node.inputs for link in socket.links)
    bsdfs = [node for node in reachable
             if node.bl_idname == 'ShaderNodeBsdfPrincipled' and not node.mute]
    audit.check(prefix + '.active_surface_connected', bool(outputs) and bool(bsdfs),
                {'outputs': [node.name for node in outputs],
                 'principled': [node.name for node in bsdfs]})
    weights, alphas = [], []
    for node in bsdfs:
        # Iteration exposes a legacy Weight socket in 5.2 even when name lookup
        # intentionally hides it. Disabled sockets do not participate in shading.
        weight = next((socket for socket in node.inputs if socket.identifier == 'Weight'), None)
        alpha = node.inputs.get('Alpha')
        applicable = weight is not None and weight.enabled and not weight.is_unavailable
        weights.append({'node': node.name, 'applicable': applicable,
                        'linked': weight.is_linked if weight else False,
                        'value': float(weight.default_value) if weight else None,
                        'basis': 'active Weight socket' if applicable else
                                 'no active Weight socket; stored legacy value is ignored'})
        alphas.append({'node': node.name, 'linked': alpha.is_linked if alpha else False,
                       'value': float(alpha.default_value) if alpha else 1.})
    audit.check(prefix + '.active_bsdf_weight_positive', bool(weights) and all(
                not item['applicable'] or (not item['linked'] and item['value'] > 0)
                for item in weights), weights)
    audit.check(prefix + '.active_bsdf_alpha_one', bool(alphas) and all(
                not item['linked'] and abs(item['value'] - 1.) < 1e-6 for item in alphas), alphas)


def check_parameter_domains(audit, prefix, modifier):
    """RNA permits saved values outside interface limits; inspect both."""
    values = parameters(modifier)
    for name, socket in interface_sockets(modifier.node_group).items():
        if name not in INPUTS or not hasattr(socket, 'min_value'):
            continue
        actual = values[name]
        default = getattr(socket, 'default_value', None)
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            continue
        lower, upper = socket.min_value, socket.max_value
        tolerance = max(1e-7, max(abs(lower), abs(upper)) * 1e-7)
        audit.check(prefix + '.parameter_domain.' + name,
                    lower - tolerance <= actual <= upper + tolerance
                    and default is not None
                    and lower - tolerance <= default <= upper + tolerance,
                    {'saved_value': actual, 'interface_default': default,
                     'minimum': lower, 'maximum': upper})


def check_source_and_normal(audit, registry, root):
    source = registry.get('source', {})
    source_path = Path(source.get('path', ''))
    if not source_path.is_absolute():
        source_path = root / source_path
    audit.check('source.exists', source_path.is_file(), str(source_path))
    if not source_path.is_file():
        return
    actual = sha(source_path)
    audit.check('source.sha256_matches_registry', actual == source.get('sha256'), actual)
    manifest_path = root / 'Data/261018-PCG-Plants/sources/manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    preserved = next(x for x in manifest['sources'] if x['id'] == 'geotree-user-0.71')
    audit.check('source.is_preserved_personal_geotree', actual == preserved['sha256'])
    copied = bpy.data.node_groups.get('PCGT_Smooth_Normal_User')
    if not audit.check('smooth_normal.required_copy_exists', copied is not None):
        return
    with bpy.data.libraries.load(str(source_path), link=False) as (available, requested):
        if 'Smooth Normal' not in available.node_groups:
            audit.check('smooth_normal.source_group_exists', False)
            return
        requested.node_groups = ['Smooth Normal']
    original = requested.node_groups[0]
    try:
        expected, observed = canonical_tree(original), canonical_tree(copied)
        audit.check('smooth_normal.original_definition_preserved', observed == expected,
                    {'source_nodes': len(original.nodes), 'source_links': len(original.links),
                     'copy_nodes': len(copied.nodes), 'copy_links': len(copied.links),
                     'source_signature': hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest(),
                     'copy_signature': hashlib.sha256(json.dumps(observed, sort_keys=True).encode()).hexdigest()})
    finally:
        bpy.data.node_groups.remove(original)
    material_names = {'PSYL': 'PCGT_Pine_Needles', 'QROB': 'PCGT_Oak_Leaves'}
    for code in registry.get('recipes', {}):
        if code not in material_names:
            continue
        name = material_names[code]
        material = bpy.data.materials.get(name)
        matches = []
        if material is not None and material.node_tree:
            matches = [l for l in material.node_tree.links
                       if l.from_node.bl_idname == 'ShaderNodeAttribute'
                       and l.from_node.attribute_name == 'Normal'
                       and l.from_socket.name == 'Vector'
                       and l.to_node.bl_idname == 'ShaderNodeBsdfPrincipled'
                       and l.to_socket.name == 'Normal']
        audit.check('smooth_normal.shader_consumer.' + name, bool(matches))
        check_material_surface(audit, 'organ_material.' + name, material)


def validate_recipe(audit, code, recipe, snapshots):
    obj = bpy.data.objects.get(recipe.get('object', 'PCGT_' + code))
    if not audit.check(code + '.object_exists', obj is not None):
        return None
    audit.check(code + '.source_is_mesh', obj.type == 'MESH')
    probe = Probe(obj)
    sockets = interface_sockets(probe.original)
    outputs = interface_sockets(probe.original, 'OUTPUT')
    audit.check(code + '.public_inputs', set(INPUTS) <= set(sockets), list(sockets))
    audit.check(code + '.public_outputs', set(outputs) == set(OUTPUTS)
                and next(iter(outputs)) == 'Geometry', list(outputs))
    check_parameter_domains(audit, code, probe.modifier)
    audit.check(code + '.no_external_runtime_callbacks',
                not obj.animation_data or not obj.animation_data.drivers)
    check_scaffold(audit, code, obj, recipe)
    host_obj = bpy.data.objects.get(recipe.get('host_object', '.PCGT_' + code + '_Hosts'))
    audit.check(code + '.host_source_exists', host_obj is not None)
    if host_obj is not None:
        hosts_source = read_mesh(host_obj.data)
        audit.check(code + '.host_count_matches_registry',
                    len(hosts_source['co']) == recipe.get('host_count'))
        ids = hosts_source['attrs'].get('pt_host_id', np.array([], dtype=np.int32))
        audit.check(code + '.host_ids_unique', len(ids) == len(hosts_source['co'])
                    and len(np.unique(ids)) == len(ids))
        host_records = recipe.get('host_records', [])
        audit.check(code + '.host_ids_match_registry',
                    set(int(v) for v in ids) == {int(h['host_id']) for h in host_records})
        for name in ('pt_axis', 'pt_slot', 'pt_dir', 'pt_tangent') + tuple(
                'pt_' + t + str(i) for t in ('path', 'vec') for i in range(4)):
            audit.check(code + '.host_attribute.' + name, name in hosts_source['attrs'])
    defaults = {}
    for output in OUTPUTS:
        defaults[output] = probe.take('default', output,
                                      native=output == 'Organ Instances')
        if output != 'Organ Instances':
            check_geometry(audit, code + '.default.' + output, defaults[output],
                           faces=output in ('Geometry', 'Stems', 'Organs'))
    instances = defaults['Organ Instances']['public']
    audit.check(code + '.native_instances_preserved',
                instances.get('native_instance_count', 0) > 0
                and instances['vertices'] == 0, instances)
    organs = defaults['Organs']['public']
    expected_mat = 'PCGT_Pine_Needles' if code == 'PSYL' else 'PCGT_Oak_Leaves'
    audit.check(code + '.organ_material', expected_mat in organs['materials'], organs['materials'])
    audit.check(code + '.wood_material', any('bark' in (name or '').lower()
                for name in defaults['Stems']['public']['materials']),
                defaults['Stems']['public']['materials'])
    check_attachments(audit, code + '.default', defaults['Skeleton Curves'],
                      defaults['Hosts'], float(probe.original_parameters['Height']))
    check_wood_thickness(audit, code + '.default', defaults['Skeleton Curves'],
                         defaults['Stems'], float(probe.original_parameters['Trunk Radius']),
                         float(probe.original_parameters['Height']))
    state = defaults['State']['attrs']
    audit.check(code + '.state_species', 'pt_species' in state and set(state['pt_species'])
                == {1 if code == 'PSYL' else 2})
    for field, socket in (('pt_structure_seed', 'Structure Seed'),
                          ('pt_organ_seed', 'Organ Seed')):
        audit.check(code + '.state.' + field, field in state and set(state[field])
                    == {int(probe.original_parameters[socket])})
    base_values = {'Structure Seed': 7, 'Organ Seed': 7, 'Foliage Density': .4,
                   'Show Foliage': True, 'Smooth Normal': True}
    base = {output: probe.take('seed7_density04', output, base_values)
            for output in ('Skeleton Curves', 'Stems', 'Organs')}
    organ_values = dict(base_values, **{'Organ Seed': 19})
    organ_changed = {output: probe.take('organ_seed19', output, organ_values)
                     for output in ('Skeleton Curves', 'Stems', 'Organs')}
    for output in ('Skeleton Curves', 'Stems'):
        audit.check(code + '.organ_seed_keeps.' + output,
                    geometry_signature(base[output]) == geometry_signature(organ_changed[output]))
    audit.check(code + '.organ_seed_responds',
                geometry_signature(base['Organs']) != geometry_signature(organ_changed['Organs']))
    dense_values = dict(base_values, **{'Foliage Density': .9})
    dense = {output: probe.take('density09', output, dense_values)
             for output in ('Skeleton Curves', 'Stems', 'Organs')}
    for output in ('Skeleton Curves', 'Stems'):
        audit.check(code + '.density_keeps.' + output,
                    geometry_signature(base[output]) == geometry_signature(dense[output]))
    sparse_hosts, dense_hosts = host_geometry(base['Organs']), host_geometry(dense['Organs'])
    audit.check(code + '.density_monotone_host_ids', bool(sparse_hosts)
                and set(sparse_hosts) < set(dense_hosts),
                {'sparse': len(sparse_hosts), 'dense': len(dense_hosts)})
    drift = [key for key, value in sparse_hosts.items()
             if key not in dense_hosts or dense_hosts[key] != value]
    audit.check(code + '.surviving_hosts_keep_geometry_orientation', not drift, drift[:30])
    structure_values = dict(base_values, **{'Structure Seed': 19})
    changed = probe.take('structure_seed19', 'Skeleton Curves', structure_values)
    audit.check(code + '.structure_seed_responds',
                geometry_signature(base['Skeleton Curves']) != geometry_signature(changed))
    repeated = probe.take('structure_seed7_repeat', 'Skeleton Curves', base_values)
    audit.check(code + '.structure_seed_repeatable',
                geometry_signature(base['Skeleton Curves']) == geometry_signature(repeated))
    off = probe.take('smooth_normal_off', 'Organs', dict(base_values, **{'Smooth Normal': False}))
    audit.check(code + '.normal_switch_keeps_geometry',
                geometry_signature(base['Organs']) == geometry_signature(off))
    normal_on, normal_off = base['Organs']['attrs'].get('Normal'), off['attrs'].get('Normal')
    audit.check(code + '.normal_on_finite_nonzero', normal_on is not None
                and len(normal_on) > 0 and np.isfinite(normal_on).all()
                and np.all(np.linalg.norm(normal_on, axis=1) > 1e-7))
    audit.check(code + '.normal_switch_changes_vectors', normal_on is not None
                and normal_off is not None and digest(normal_on) != digest(normal_off))
    hidden = probe.take('foliage_hidden', 'Geometry', dict(base_values, **{'Show Foliage': False}))
    audit.check(code + '.show_foliage_leaves_only_stems',
                geometry_signature(hidden) == geometry_signature(base['Stems']))
    for index, (height, width, radius) in enumerate(((3., 1.5, .04),
                                                   (8., 5., .22),
                                                   (15., 12., .8))):
        values = dict(base_values, **{'Height': height, 'Crown Width': width,
                                     'Trunk Radius': radius})
        skel = probe.take('size_' + str(index), 'Skeleton Curves', values)
        hosts = probe.take('size_' + str(index), 'Hosts', values)
        wood = probe.take('size_' + str(index), 'Stems', values)
        final = probe.take('size_' + str(index), 'Geometry', values)
        check_geometry(audit, code + '.size_' + str(index), final, faces=True)
        check_attachments(audit, code + '.size_' + str(index), skel, hosts, height)
        check_wood_thickness(audit, code + '.size_' + str(index), skel, wood, radius, height)
    snapshots.extend(probe.records)
    return defaults


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report = args.report.resolve()
    if report.exists():
        raise FileExistsError('Refusing to overwrite report: ' + str(report))
    source = Path(bpy.data.filepath).resolve()
    if not source.is_file():
        raise ValueError('Expected a saved candidate blend as input')
    started = time.perf_counter()
    source_hash = sha(source)
    root = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file()
                and (p / '.agents').is_dir())
    audit, snapshots, errors = Audit(), [], []
    audit.check('saved_default_scene', OPENING_SCENE == 'PCGT_Trees', OPENING_SCENE)
    registry = None
    recipe_scope = []
    try:
        text = bpy.data.texts.get('PCGT_Registry.json')
        audit.check('registry.exists', text is not None)
        if text is None:
            raise ValueError('Missing PCGT_Registry.json')
        registry = json.loads(text.as_string())
        recipe_scope = [code for code in ('PSYL', 'QROB') if code in registry.get('recipes', {})]
        audit.check('registry.supported_recipe_scope', bool(recipe_scope)
                    and set(recipe_scope) == set(registry.get('recipes', {})))
        check_source_and_normal(audit, registry, root)
        results = {}
        for code in recipe_scope:
            try:
                recipe = registry.get('recipes', {}).get(code)
                if not audit.check(code + '.registry_recipe_exists', recipe is not None):
                    continue
                results[code] = validate_recipe(audit, code, recipe, snapshots)
            except Exception:
                errors.append({'recipe': code, 'traceback': traceback.format_exc()})
                audit.check(code + '.reader_completed', False, errors[-1])
        if results.get('PSYL') and results.get('QROB'):
            shapes = {}
            for code in ('PSYL', 'QROB'):
                bounds = results[code]['Skeleton Curves']['public']
                size = np.array(bounds['bbox_max']) - np.array(bounds['bbox_min'])
                shapes[code] = {'size': size.tolist(),
                                'width_height_ratio': float(max(size[:2]) / size[2])}
            audit.check('species.distinct_crown_proportions',
                        shapes['QROB']['width_height_ratio'] > shapes['PSYL']['width_height_ratio'], shapes)
    except Exception:
        errors.append({'traceback': traceback.format_exc()})
        audit.check('reader_completed', False, errors[-1])
    audit.check('candidate_bytes_unchanged', source_hash == sha(source))
    failed = [check for check in audit.checks if not check['passed']]
    payload = {
        'schema': 'pcg-plants.tree-pilot-validation.v1',
        'candidate': str(source), 'candidate_sha256': source_hash,
        'reader': str(SCRIPT), 'reader_sha256': sha(SCRIPT),
        'blender': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode(),
        'autoexec_disabled': not bpy.context.preferences.filepaths.use_scripts_auto_execute,
        'opened_scene': OPENING_SCENE,
        'source_saved': False, 'registry_schema': registry.get('schema') if registry else None,
        'scope': {
            'recipes': recipe_scope,
            'scope_status': 'both-recipes' if set(recipe_scope) == {'PSYL', 'QROB'}
                            else 'partial-recipe-smoke',
            'not_covered_recipes': sorted({'PSYL', 'QROB'} - set(recipe_scope)),
            'structure_seeds': [7, 19],
            'organ_seeds': [7, 19], 'density': [.4, .9],
            'sizes_height_width_radius': [[3, 1.5, .04], [8, 5, .22], [15, 12, .8]],
            'fixed_scaffold_topology': True,
            'age_or_environment_growth_simulation': False,
            'visual_approval': False,
            'limits': ['Finite parameter samples only.',
                       'Numerical structure checks do not certify species likeness or artistic quality.',
                       'Probe timings include dependency update and extraction; not an isolated production benchmark.'],
        },
        'passed': not failed and not errors,
        'summary': {'checks': len(audit.checks), 'passed': len(audit.checks) - len(failed),
                    'failed': len(failed), 'snapshots': len(snapshots),
                    'seconds': time.perf_counter() - started},
        'failures': failed, 'errors': errors, 'checks': audit.checks, 'snapshots': snapshots,
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'report': str(report), 'passed': payload['passed'],
                      'summary': payload['summary']}, ensure_ascii=True), flush=True)
    if not payload['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
