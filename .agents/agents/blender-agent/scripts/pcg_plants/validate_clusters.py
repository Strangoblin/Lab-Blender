"""Independently inspect a saved C1/C2 oak foliage-cluster study.

Run in factory background Blender with autoexec disabled. This reader does not
import the cluster builder, write a blend, or change source assets. GN probes
copy their node group and restore the original modifier in memory. The only
durable output is an exclusively created JSON report.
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


SCRIPT = Path(__file__).resolve()
OPENING_SCENE = bpy.context.scene.name if bpy.context.scene else None
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import (assign_parameters, interface_inventory,
                          interface_sockets, parameters, simple)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(values):
    return hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


class Audit:
    def __init__(self):
        self.checks = []

    def check(self, name, passed, evidence=None):
        self.checks.append({'name': name, 'passed': bool(passed),
                            'evidence': evidence})
        return bool(passed)


def attribute_array(attribute):
    widths = {'FLOAT_VECTOR': (3, 'vector', np.float32),
              'FLOAT_COLOR': (4, 'color', np.float32),
              'BYTE_COLOR': (4, 'color', np.float32),
              'INT': (1, 'value', np.int32),
              'BOOLEAN': (1, 'value', np.int32),
              'FLOAT': (1, 'value', np.float32)}
    definition = widths.get(attribute.data_type)
    if definition is None:
        return None
    width, field, dtype = definition
    values = np.empty(len(attribute.data) * width, dtype=dtype)
    attribute.data.foreach_get(field, values)
    return values if width == 1 else values.reshape((-1, width))


def read_mesh(mesh):
    """Record actual triangles, UVs, boundaries and corner export vertices."""
    coordinates = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coordinates)
    coordinates = coordinates.reshape((-1, 3))
    mesh.calc_loop_triangles()
    areas = np.asarray([triangle.area for triangle in mesh.loop_triangles],
                       dtype=np.float64)
    edges = Counter()
    for polygon in mesh.polygons:
        vertices = list(polygon.vertices)
        for first, second in zip(vertices, vertices[1:] + vertices[:1]):
            edges[tuple(sorted((first, second)))] += 1
    attributes = {}
    summary_attributes = {}
    for attribute in mesh.attributes:
        if attribute.name.startswith('.'):
            continue
        values = attribute_array(attribute)
        if values is None:
            continue
        attributes[attribute.name] = values
        description = {'type': attribute.data_type, 'domain': attribute.domain,
                       'count': len(values), 'sha256': digest(values),
                       'finite': bool(np.isfinite(values).all())}
        if len(values):
            description.update(min=np.min(values, axis=0).tolist(),
                               max=np.max(values, axis=0).tolist())
            if values.ndim == 2 and values.shape[1] == 3:
                lengths = np.linalg.norm(values, axis=1)
                description.update(length_min=float(lengths.min()),
                                   length_max=float(lengths.max()),
                                   zero_count=int(np.sum(lengths < 1e-7)))
        summary_attributes[attribute.name] = description
    uv_layers = {}
    uv_values = {}
    for layer in mesh.uv_layers:
        values = np.empty(len(layer.data) * 2, dtype=np.float32)
        layer.data.foreach_get('uv', values)
        values = values.reshape((-1, 2))
        uv_values[layer.name] = values
        uv_layers[layer.name] = {
            'count': len(values), 'finite': bool(np.isfinite(values).all()),
            'minimum': np.min(values, axis=0).tolist() if len(values) else [],
            'maximum': np.max(values, axis=0).tolist() if len(values) else [],
            'sha256': digest(values),
        }
    # This is a Blender corner split count, not a GPU profiler measurement.
    # It deliberately includes UV, corner normal and material boundaries.
    split_keys = set()
    normals = getattr(mesh, 'corner_normals', [])
    active_uv = uv_values.get(mesh.uv_layers.active.name) if mesh.uv_layers.active else None
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            loop = mesh.loops[loop_index]
            key = [loop.vertex_index, polygon.material_index]
            if active_uv is not None:
                key.extend(round(float(value), 7) for value in active_uv[loop_index])
            if len(normals) == len(mesh.loops):
                key.extend(round(float(value), 6) for value in normals[loop_index].vector)
            split_keys.add(tuple(key))
    summary = {
        'vertices': len(mesh.vertices), 'edges': len(mesh.edges),
        'polygons': len(mesh.polygons), 'loops': len(mesh.loops),
        'triangles': len(mesh.loop_triangles),
        'blender_corner_split_vertices': len(split_keys),
        'coordinates_finite': bool(np.isfinite(coordinates).all()),
        'coordinate_sha256': digest(coordinates),
        'bbox_min': coordinates.min(axis=0).tolist() if len(coordinates) else [],
        'bbox_max': coordinates.max(axis=0).tolist() if len(coordinates) else [],
        'minimum_triangle_area': float(areas.min()) if len(areas) else None,
        'nonpositive_triangle_count': int(np.sum(areas <= 1e-12)),
        'boundary_edges': sum(value == 1 for value in edges.values()),
        'nonmanifold_edges': sum(value > 2 for value in edges.values()),
        'materials': [material.name if material else None for material in mesh.materials],
        'material_face_counts': dict(Counter(str(p.material_index) for p in mesh.polygons)),
        'attributes': summary_attributes, 'uv_layers': uv_layers,
    }
    triangles = np.asarray([tuple(triangle.vertices) for triangle in mesh.loop_triangles],
                           dtype=np.int32).reshape((-1, 3))
    return {'public': summary, 'co': coordinates, 'attrs': attributes,
            'uv': uv_values, 'triangles': triangles, 'areas': areas}


def geometry_signature(record):
    summary = record['public']
    return tuple(summary[key] for key in ('vertices', 'edges', 'polygons',
                                         'coordinate_sha256'))


def route_output(tree, output, *, realize=True):
    group_output = next(node for node in tree.nodes
                        if node.bl_idname == 'NodeGroupOutput' and node.is_active_output)
    selected = group_output.inputs.get(output)
    if selected is None or len(selected.links) != 1:
        raise ValueError('Expected one link for output ' + output)
    upstream = selected.links[0].from_socket
    destination = group_output.inputs[0]
    for link in list(destination.links):
        tree.links.remove(link)
    if realize:
        node = tree.nodes.new('GeometryNodeRealizeInstances')
        tree.links.new(upstream, node.inputs['Geometry'])
        separate = tree.nodes.new('GeometryNodeSeparateComponents')
        curves = tree.nodes.new('GeometryNodeCurveToMesh')
        points = tree.nodes.new('GeometryNodePointsToVertices')
        join = tree.nodes.new('GeometryNodeJoinGeometry')
        tree.links.new(node.outputs['Geometry'], separate.inputs['Geometry'])
        tree.links.new(separate.outputs['Mesh'], join.inputs['Geometry'])
        tree.links.new(separate.outputs['Curve'], curves.inputs['Curve'])
        tree.links.new(curves.outputs['Mesh'], join.inputs['Geometry'])
        tree.links.new(separate.outputs['Point Cloud'], points.inputs['Points'])
        tree.links.new(points.outputs['Mesh'], join.inputs['Geometry'])
        upstream = join.outputs['Geometry']
    tree.links.new(upstream, destination)


class Probe:
    def __init__(self, obj, modifier_name):
        self.obj = obj
        self.modifier = obj.modifiers.get(modifier_name)
        if self.modifier is None or self.modifier.type != 'NODES':
            raise ValueError('Missing NODES modifier ' + modifier_name)
        self.original = self.modifier.node_group
        self.saved_parameters = parameters(self.modifier)
        self.records = []

    def take(self, label, output, values=None, *, realize=True):
        tree = self.original.copy()
        tree.name = '.QA_Cluster_' + label
        try:
            route_output(tree, output, realize=realize)
            self.modifier.node_group = tree
            assign_parameters(self.modifier, self.saved_parameters, defaults=False)
            if values:
                assign_parameters(self.modifier, values, defaults=False)
            actual = parameters(self.modifier)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            started = time.perf_counter()
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            graph.update()
            evaluated = self.obj.evaluated_get(graph)
            mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
            try:
                record = read_mesh(mesh)
                record['public'].update(label=label, output=output,
                                        parameters=actual,
                                        seconds=time.perf_counter() - started)
                record['public']['native_instance_count'] = sum(
                    bool(instance.is_instance and instance.parent
                         and instance.parent.original == self.obj)
                    for instance in graph.object_instances)
                self.records.append(record['public'])
                return record
            finally:
                evaluated.to_mesh_clear()
        finally:
            self.modifier.node_group = self.original
            assign_parameters(self.modifier, self.saved_parameters, defaults=False)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            bpy.data.node_groups.remove(tree)


def canonical_tree(tree):
    """Compare required personal functionality while ignoring visual layout."""
    nodes = []
    for node in tree.nodes:
        item = {'name': node.name, 'type': node.bl_idname, 'mute': node.mute,
                'inputs': [(socket.identifier, simple(socket.default_value))
                           for socket in node.inputs if hasattr(socket, 'default_value')]}
        for field in ('operation', 'data_type', 'domain', 'mode', 'clamp',
                      'interpolation_type', 'legacy_corner_normals'):
            if hasattr(node, field):
                item[field] = simple(getattr(node, field))
        if node.bl_idname == 'GeometryNodeCaptureAttribute':
            item['capture_items'] = [(value.name, value.data_type)
                                     for value in node.capture_items]
        nodes.append(item)
    interface = [{key: value for key, value in item.items() if key != 'description'}
                 for item in interface_inventory(tree)]
    links = sorted((link.from_node.name, link.from_socket.identifier,
                    link.to_node.name, link.to_socket.identifier) for link in tree.links)
    return {'nodes': sorted(nodes, key=lambda item: item['name']),
            'links': links, 'interface': interface}


def active_surface_nodes(material):
    tree = material.node_tree if material else None
    if tree is None:
        return []
    outputs = [node for node in tree.nodes
               if node.bl_idname == 'ShaderNodeOutputMaterial'
               and node.is_active_output and node.target in ('ALL', 'EEVEE')]
    pending = [link.from_node for output in outputs for link in output.inputs['Surface'].links]
    visited, nodes = set(), []
    while pending:
        node = pending.pop()
        if node.as_pointer() in visited:
            continue
        visited.add(node.as_pointer())
        nodes.append(node)
        pending.extend(link.from_node for socket in node.inputs for link in socket.links)
    return nodes


def check_mesh(audit, prefix, record, *, uv=False, preserve_source=False):
    summary = record['public']
    audit.check(prefix + '.nonempty_finite', summary['vertices'] > 0
                and summary['coordinates_finite'], summary)
    audit.check(prefix + '.positive_triangle_areas', summary['triangles'] > 0
                and (preserve_source or summary['nonpositive_triangle_count'] == 0),
                {'triangles': summary['triangles'],
                 'minimum_triangle_area': summary['minimum_triangle_area'],
                 'source_degeneracy_checked_against_baseline_separately': preserve_source})
    for name, description in summary['attributes'].items():
        audit.check(prefix + '.finite_attribute.' + name, description['finite'])
    if uv:
        audit.check(prefix + '.uv_exists', bool(summary['uv_layers']))
        for name, values in record['uv'].items():
            audit.check(prefix + '.uv_domain.' + name, len(values) == summary['loops']
                        and np.isfinite(values).all()
                        and np.all(values >= -1e-6) and np.all(values <= 1.000001),
                        summary['uv_layers'][name])


def read_source_registry(path):
    with bpy.data.libraries.load(str(path), link=False) as (available, requested):
        if 'PCGT_Registry.json' not in available.texts:
            raise ValueError('Source has no PCGT_Registry.json')
        requested.texts = ['PCGT_Registry.json']
    text = requested.texts[0]
    try:
        return json.loads(text.as_string())
    finally:
        bpy.data.texts.remove(text)


def resolve_path(root, value):
    path = Path(value)
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def check_source(audit, registry, root):
    source = registry.get('source', {})
    path = resolve_path(root, source.get('path', ''))
    if not audit.check('source.exists', path.is_file(), str(path)):
        return None
    source_sha = sha(path)
    audit.check('source.sha256', source_sha == source.get('sha256'), source_sha)
    evidence_path = root / 'Data/261018-PCG-Plants/reports/tree-pilot-v1/evidence-v2.json'
    evidence = json.loads(evidence_path.read_text(encoding='utf-8-sig'))
    baseline = evidence['candidate']
    audit.check('source.accepted_tree_baseline', path == resolve_path(root, baseline['path'])
                and source_sha == baseline['sha256'], baseline)
    source_registry = read_source_registry(path)
    recipe = source_registry.get('recipes', {}).get('QROB', {})
    axis_id, parent_id = source.get('axis_id'), source.get('parent_axis_id')
    axes = {axis['id']: axis for axis in recipe.get('axes', [])}
    axis = axes.get(axis_id)
    if audit.check('coverage.source_axis_is_terminal_oak', axis is not None
                   and axis.get('order') == 3 and axis.get('terminal') is True, axis_id):
        audit.check('coverage.source_parent', axis['parent'] == parent_id
                    and parent_id in axes and axes[parent_id]['order'] == 2,
                    {'recorded': parent_id, 'source': axis['parent']})
    host_ids = source.get('host_ids', [])
    expected = {host['host_id'] for host in recipe.get('host_records', [])
                if host['axis_id'] == axis_id}
    audit.check('coverage.complete_source_hosts', len(expected) in (12, 13)
                and set(host_ids) == expected and len(host_ids) == len(expected),
                {'recorded': host_ids, 'expected': sorted(expected)})
    covered_axes, covered_hosts = source.get('covered_axes', []), source.get('covered_hosts', [])
    audit.check('coverage.one_visible_owner_for_axis', covered_axes == [axis_id], covered_axes)
    audit.check('coverage.one_visible_owner_for_each_host', set(covered_hosts) == expected
                and len(covered_hosts) == len(expected), covered_hosts)
    matrix = np.asarray(source.get('canonical_matrix', []), dtype=np.float64)
    root_position = np.asarray(source.get('root_world', []), dtype=np.float64)
    valid = matrix.size == 16 and root_position.size == 3
    if valid:
        matrix = matrix.reshape((4, 4))
        valid = (np.isfinite(matrix).all() and np.isfinite(root_position).all()
                 and abs(np.linalg.det(matrix[:3, :3])) > 1e-8
                 and np.allclose(matrix[3], (0, 0, 0, 1), atol=1e-6))
    audit.check('source.canonical_frame_finite_invertible', valid,
                {'canonical_matrix': source.get('canonical_matrix'),
                 'root_world': source.get('root_world')})
    return {'path': path, 'sha256': source_sha, 'axis': axis,
            'recipe': recipe, 'matrix': matrix, 'root': root_position}


def check_smooth_group(audit, registry, root):
    manifest_path = root / 'Data/261018-PCG-Plants/sources/manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    source = next(record for record in manifest['sources']
                  if record['id'] == 'geotree-user-0.71')
    source_path = resolve_path(root, source['preserved_copy'])
    audit.check('smooth_normal.personal_source_identity', source_path.is_file()
                and sha(source_path) == source['sha256'], str(source_path))
    copied = bpy.data.node_groups.get(registry.get('smooth_group', 'PCGT_Smooth_Normal_User'))
    if not audit.check('smooth_normal.copy_exists', copied is not None):
        return
    with bpy.data.libraries.load(str(source_path), link=False) as (available, requested):
        if 'Smooth Normal' not in available.node_groups:
            raise ValueError('Personal source Smooth Normal group missing')
        requested.node_groups = ['Smooth Normal']
    original = requested.node_groups[0]
    try:
        expected, observed = canonical_tree(original), canonical_tree(copied)
        audit.check('smooth_normal.original_definition_preserved', expected == observed,
                    {'source_nodes': len(original.nodes), 'source_links': len(original.links),
                     'copy_nodes': len(copied.nodes), 'copy_links': len(copied.links),
                     'source_signature': hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest(),
                     'copy_signature': hashlib.sha256(json.dumps(observed, sort_keys=True).encode()).hexdigest()})
    finally:
        bpy.data.node_groups.remove(original)


def inspect_image(image):
    values = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(values)
    channels = int(image.channels)
    values = values.reshape((int(image.size[1]), int(image.size[0]), channels))
    packed = image.packed_file
    packed_sha = hashlib.sha256(bytes(packed.data)).hexdigest() if packed is not None else None
    record = {'name': image.name, 'size': list(image.size), 'channels': channels,
              'source': image.source, 'packed': packed is not None,
              'packed_bytes_sha256': packed_sha, 'pixel_sha256': digest(values),
              'finite': bool(np.isfinite(values).all()),
              'minimum': values.min(axis=(0, 1)).tolist(),
              'maximum': values.max(axis=(0, 1)).tolist()}
    if channels == 4:
        alpha = values[:, :, 3]
        border = np.concatenate((alpha[0, :], alpha[-1, :], alpha[:, 0], alpha[:, -1]))
        record.update(alpha_occupied_fraction=float(np.mean(alpha > .5)),
                      alpha_nonzero_fraction=float(np.mean(alpha > 1e-5)),
                      opaque_border_pixels=int(np.sum(border > .5)),
                      alpha_transparent_pixels=int(np.sum(alpha < .001)),
                      alpha_opaque_pixels=int(np.sum(alpha > .999)))
    return record, values


def check_atlas(audit, registry):
    images = registry.get('atlas', {}).get('images', [])
    audit.check('atlas.images_declared', bool(images), images)
    results, loaded = [], {}
    for item in images:
        name = item.get('name', '')
        image = bpy.data.images.get(name)
        if not audit.check('atlas.' + name + '.exists', image is not None):
            continue
        record, values = inspect_image(image)
        results.append(record)
        loaded[(str(item.get('mode')), str(item.get('role')))] = (record, values)
        prefix = 'atlas.' + name
        audit.check(prefix + '.packed_finite', record['packed'] and record['finite'], record)
        audit.check(prefix + '.dimensions', list(image.size) == [item.get('width'), item.get('height')],
                    {'recorded': [item.get('width'), item.get('height')],
                     'actual': list(image.size)})
        audit.check(prefix + '.sha256', item.get('sha256') == record['packed_bytes_sha256'],
                    {'recorded': item.get('sha256'), 'actual': record['packed_bytes_sha256']})
        role = item.get('role', '').lower()
        if any(word in role for word in ('mask', 'opacity', 'alpha')):
            audit.check(prefix + '.alpha_contains_silhouette', record['channels'] == 4
                        and record.get('alpha_transparent_pixels', 0) > 0
                        and record.get('alpha_opaque_pixels', 0) > 0, record)
            rgb = values[:, :, :3]
            audit.check(prefix + '.rgb_is_repeated_wood_id',
                        np.allclose(rgb[:, :, 0], rgb[:, :, 1], atol=1e-6)
                        and np.allclose(rgb[:, :, 0], rgb[:, :, 2], atol=1e-6)
                        and np.min(rgb) >= -1e-6 and np.max(rgb) <= 1.000001,
                        {'channels': 'RGB repeated wood ID, A opacity',
                         'rgb_min': float(np.min(rgb)), 'rgb_max': float(np.max(rgb))})
    grouped = {}
    for item in images:
        grouped.setdefault(str(item.get('mode')), []).append(item)
    for mode, items in grouped.items():
        roles = {item.get('role') for item in items}
        audit.check('atlas.mode_' + mode + '.three_separate_channels',
                    len(items) == 3 and roles == {'mask', 'normal_raw', 'normal_smooth'}, roles and sorted(roles))
        raw, smooth = loaded.get((mode, 'normal_raw')), loaded.get((mode, 'normal_smooth'))
        if raw is not None and smooth is not None:
            audit.check('atlas.mode_' + mode + '.raw_smooth_normals_differ',
                        raw[0]['pixel_sha256'] != smooth[0]['pixel_sha256'],
                        {'raw': raw[0]['pixel_sha256'], 'smooth': smooth[0]['pixel_sha256']})
            for role, (record, values) in (('raw', raw), ('smooth', smooth)):
                audit.check('atlas.mode_' + mode + '.' + role + '.encoded_range',
                            values.shape[2] >= 3 and np.all(values[:, :, :3] >= -1e-6)
                            and np.all(values[:, :, :3] <= 1.000001))
    return results


def sorted_coordinates(values, decimals=5):
    rounded = np.rint(np.asarray(values, dtype=np.float64) * 10 ** decimals).astype(np.int64)
    return rounded[np.lexsort((rounded[:, 2], rounded[:, 1], rounded[:, 0]))]


def apply_matrix(coordinates, matrix):
    homogeneous = np.column_stack((coordinates, np.ones(len(coordinates))))
    return (homogeneous @ matrix.T)[:, :3]


def max_nearest_distance(first, second):
    if not len(first) or not len(second):
        return float('inf')
    maximum = 0.
    for start in range(0, len(first), 128):
        delta = first[start:start + 128, None, :] - second[None, :, :]
        squared = np.einsum('ijk,ijk->ij', delta, delta)
        maximum = max(maximum, float(np.sqrt(squared.min(axis=1)).max()))
    return maximum


def check_source_geometry(audit, registry, source_data, snapshots):
    """Re-evaluate the accepted baseline rather than trust copied metadata."""
    if source_data is None:
        return
    source = registry['source']
    matrix = source_data['matrix']
    if matrix.size != 16:
        return
    name = source_data['recipe'].get('object', 'PCGT_QROB')
    with bpy.data.libraries.load(str(source_data['path']), link=False) as (available, requested):
        if name not in available.objects:
            raise ValueError('Baseline source object missing: ' + name)
        requested.objects = [name]
    obj = requested.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    try:
        probe = Probe(obj, 'PCG Tree')
        axis_id = int(source['axis_id'])
        skel = probe.take('baseline_skeleton', 'Skeleton Curves')
        attrs = skel['attrs']
        selected = np.flatnonzero(attrs.get('pt_axis', []) == axis_id)
        if not audit.check('source.evaluated_axis_exists', len(selected) >= 2, len(selected)):
            return
        selected = selected[np.argsort(attrs['pt_node'][selected], kind='stable')]
        world_matrix = np.asarray(obj.matrix_world, dtype=np.float64)
        world = apply_matrix(skel['co'][selected], world_matrix)
        actual_root = world[0]
        audit.check('source.actual_evaluated_root_matches',
                    np.allclose(actual_root, source_data['root'], atol=3e-6),
                    {'recorded': source_data['root'].tolist(), 'actual': actual_root.tolist()})
        audit.check('source.actual_object_matrix_matches',
                    np.asarray(source.get('source_object_matrix', [])).size == 16
                    and np.allclose(np.asarray(source['source_object_matrix']).reshape((4, 4)),
                                    world_matrix, atol=1e-6), world_matrix.tolist())
        canonical = apply_matrix(world, matrix)
        direction = canonical[1] - canonical[0]
        direction /= max(float(np.linalg.norm(direction)), 1e-20)
        rotation = matrix[:3, :3]
        audit.check('source.frame_maps_actual_root_to_origin',
                    np.linalg.norm(canonical[0]) < 4e-6, canonical[0].tolist())
        audit.check('source.frame_has_positive_unit_axes',
                    np.allclose(rotation @ rotation.T, np.eye(3), atol=2e-5)
                    and np.linalg.det(rotation) > .9999, rotation.tolist())
        audit.check('source.frame_z_is_actual_growth_tangent',
                    np.allclose(direction, (0, 0, 1), atol=2e-5), direction.tolist())
        parts, triangle_count, inherited_degenerate = [], 0, 0
        for output in ('Stems', 'Organs'):
            record = probe.take('baseline_' + output.lower(), output,
                                {'Foliage Density': 1., 'Show Foliage': True,
                                 'Smooth Normal': False})
            axis_values = record['attrs'].get('pt_axis')
            if not audit.check('source.' + output + '.axis_attribute',
                               axis_values is not None and len(axis_values) == len(record['co'])):
                continue
            indexes = np.flatnonzero(axis_values == axis_id)
            parts.append(apply_matrix(apply_matrix(record['co'][indexes], world_matrix), matrix))
            mask = np.zeros(len(record['co']), dtype=bool)
            mask[indexes] = True
            triangle_mask = np.all(mask[record['triangles']], axis=1)
            triangle_count += int(np.sum(triangle_mask))
            inherited_degenerate += int(np.sum(record['areas'][triangle_mask] <= 1e-12))
            audit.check('source.' + output + '.covered_nonempty', bool(len(indexes)), len(indexes))
        detailed = bpy.data.objects.get(registry['modes'][0]['object'])
        if audit.check('source.detailed_prototype_exists', detailed is not None and detailed.type == 'MESH'):
            observed = read_mesh(detailed.data)
            expected_coordinates = np.concatenate(parts) if parts else np.empty((0, 3))
            expected_sorted = sorted_coordinates(expected_coordinates)
            observed_sorted = sorted_coordinates(observed['co'])
            distance = max(max_nearest_distance(expected_coordinates, observed['co']),
                           max_nearest_distance(observed['co'], expected_coordinates))
            matching = (expected_sorted.shape == observed_sorted.shape and distance < 5e-6)
            audit.check('source.detailed_geometry_is_exact_baseline_module', matching,
                        {'source_vertices': len(expected_coordinates),
                         'prototype_vertices': len(observed['co']),
                         'coordinate_tolerance_metres': 5e-6,
                         'symmetric_max_nearest_distance_metres': distance,
                         'source_coordinate_set_sha256': digest(expected_sorted),
                         'prototype_coordinate_set_sha256': digest(observed_sorted)})
            audit.check('source.detailed_triangles_match_baseline_module',
                        observed['public']['triangles'] == triangle_count,
                        {'source': triangle_count, 'prototype': observed['public']['triangles']})
            audit.check('source.detailed_degeneracy_is_inherited_only',
                        observed['public']['nonpositive_triangle_count'] == inherited_degenerate,
                        {'baseline_module_degenerate_triangles': inherited_degenerate,
                         'prototype_degenerate_triangles': observed['public']['nonpositive_triangle_count'],
                         'cause': 'The accepted lobed leaf source has collapsed terminal strip triangles; carriers must remain nondegenerate.'})
        snapshots.extend(probe.records)
    finally:
        bpy.data.objects.remove(obj, do_unlink=True)


def check_materials(audit, registry):
    """Allow masked shading; forbid random or textured leaf base colour."""
    records = []
    names = sorted({material.name for mode in registry.get('modes', [])
                    for obj in [bpy.data.objects.get(mode.get('object', ''))]
                    if obj is not None and obj.type == 'MESH'
                    for material in obj.data.materials if material is not None})
    audit.check('materials.prototype_materials_exist', bool(names), names)
    for name in names:
        material = bpy.data.materials[name]
        nodes = active_surface_nodes(material)
        principled = [node for node in nodes if node.bl_idname == 'ShaderNodeBsdfPrincipled']
        attrs = [node.attribute_name for node in nodes if node.bl_idname == 'ShaderNodeAttribute']
        images = [node.image.name for node in nodes
                  if node.bl_idname == 'ShaderNodeTexImage' and node.image is not None]
        record = {'name': name, 'active_nodes': [node.name for node in nodes],
                  'principled_nodes': [node.name for node in principled],
                  'attributes': attrs, 'images': images,
                  'surface_render_method': getattr(material, 'surface_render_method', None),
                  'use_backface_culling': material.use_backface_culling}
        records.append(record)
        prefix = 'material.' + name
        audit.check(prefix + '.active_principled_surface', bool(principled), record)
        audit.check(prefix + '.no_random_tone',
                    not any(node.bl_idname in ('ShaderNodeTexNoise', 'ShaderNodeTexWhiteNoise',
                                               'ShaderNodeValToRGB') for node in nodes)
                    and not any('tone' in attr.lower() or 'random' in attr.lower() for attr in attrs),
                    attrs)
        # Wood may have its own constant. All foliage materials use one named
        # colour field; mask RGB is an ID, never an illumination/albedo bake.
        if 'wood' not in name.lower() and 'bark' not in name.lower():
            audit.check(prefix + '.uniform_leaf_color_consumer', 'ptc_leaf_color' in attrs, attrs)
            audit.check(prefix + '.independent_debug_consumer', 'ptc_debug' in attrs, attrs)
        for node in principled:
            weight = next((socket for socket in node.inputs
                           if socket.identifier == 'Weight' and socket.enabled
                           and not socket.is_unavailable), None)
            audit.check(prefix + '.' + node.name + '.active_weight_positive',
                        weight is None or weight.is_linked or weight.default_value > 0,
                        {'active_weight': float(weight.default_value) if weight else None})
    return records


def validate_modes(audit, registry, snapshots):
    obj = bpy.data.objects.get('PCGC_QROB_Module')
    if not audit.check('module.object_exists', obj is not None and obj.type == 'MESH'):
        return
    probe = Probe(obj, 'PCG Leaf Cluster')
    inputs = interface_sockets(probe.original)
    outputs = interface_sockets(probe.original, 'OUTPUT')
    required_inputs = {'Geometry', 'Foliage Mode', 'Debug View', 'Leaf Color',
                       'Smooth Normal', 'Show Foliage'}
    required_outputs = {'Geometry', 'Selected Geometry', 'Source Geometry', 'Carrier Geometry'}
    audit.check('module.public_inputs', required_inputs <= set(inputs), list(inputs))
    audit.check('module.public_outputs', required_outputs == set(outputs)
                and next(iter(outputs)) == 'Geometry', list(outputs))
    audit.check('module.independent_debug_menu', inputs['Foliage Mode'].identifier
                != inputs['Debug View'].identifier
                and inputs['Foliage Mode'].socket_type == 'NodeSocketMenu'
                and inputs['Debug View'].socket_type == 'NodeSocketMenu',
                interface_inventory(probe.original))
    audit.check('module.no_object_drivers', not obj.animation_data or not obj.animation_data.drivers)
    audit.check('module.no_group_drivers', not probe.original.animation_data
                or not probe.original.animation_data.drivers)
    modes = registry.get('modes', [])
    expected_labels = ['Detailed', 'Cross 2', 'Cross 3', 'Octahedron', 'Box']
    audit.check('module.five_explicit_modes', [mode.get('index') for mode in modes] == list(range(5))
                and [mode.get('label') for mode in modes] == expected_labels, modes)
    debug_views = registry.get('debug_views', [])
    labels = [item.get('label') if isinstance(item, dict) else item for item in debug_views]
    audit.check('module.four_explicit_debug_views', labels == ['Shaded', 'Silhouette', 'Normals', 'Carrier'],
                debug_views)
    default_color = np.asarray(probe.saved_parameters['Leaf Color'], dtype=np.float64)
    references = {}
    for mode in modes:
        index = int(mode['index'])
        prefix = 'mode.' + mode['key']
        prototype = bpy.data.objects.get(mode.get('object', ''))
        if not audit.check(prefix + '.prototype_exists', prototype is not None and prototype.type == 'MESH'):
            continue
        prototype_record = read_mesh(prototype.data)
        expected_triangles = {1: 4, 2: 6, 3: 8, 4: 12}.get(index)
        declared_triangles = mode.get('triangles')
        audit.check(prefix + '.triangle_contract', prototype_record['public']['triangles'] == declared_triangles
                    and (expected_triangles is None or declared_triangles == expected_triangles),
                    {'actual': prototype_record['public']['triangles'], 'declared': declared_triangles,
                     'simple_carrier_expectation': expected_triangles})
        audit.check(prefix + '.explicit_pivot_at_root',
                    np.allclose(tuple(prototype.location), (0, 0, 0), atol=1e-6)
                    and np.allclose(tuple(prototype.rotation_euler), (0, 0, 0), atol=1e-6)
                    and np.allclose(tuple(prototype.scale), (1, 1, 1), atol=1e-6),
                    {'location': list(prototype.location), 'rotation': list(prototype.rotation_euler),
                     'scale': list(prototype.scale)})
        if index:
            check_mesh(audit, prefix + '.prototype', prototype_record, uv=True)
            closed = index in (3, 4)
            audit.check(prefix + '.carrier_boundary_contract',
                        (prototype_record['public']['boundary_edges'] == 0) if closed else
                        (prototype_record['public']['boundary_edges'] > 0),
                        {'boundary_edges': prototype_record['public']['boundary_edges'],
                         'closed': closed})
            audit.check(prefix + '.no_nonmanifold_edges',
                        prototype_record['public']['nonmanifold_edges'] == 0)
        selected = probe.take(prefix + '.shaded', 'Selected Geometry',
                              {'Foliage Mode': mode['label'], 'Debug View': 'Shaded',
                               'Smooth Normal': True, 'Show Foliage': True})
        references[index] = selected
        check_mesh(audit, prefix + '.selected', selected, uv=bool(index), preserve_source=index == 0)
        audit.check(prefix + '.selected_matches_prototype',
                    geometry_signature(selected) == geometry_signature(prototype_record),
                    {'selected': selected['public'], 'prototype': prototype_record['public']})
        for attribute, expected in (('ptc_leaf_color', default_color), ('ptc_debug', 0),
                                    ('ptc_smooth', 1)):
            values = selected['attrs'].get(attribute)
            audit.check(prefix + '.uniform_attribute.' + attribute,
                        values is not None and len(values) > 0
                        and np.allclose(values, expected, atol=1e-6),
                        selected['public']['attributes'].get(attribute))
        for debug in range(4):
            values = {'Foliage Mode': mode['label'], 'Debug View': labels[debug],
                      'Smooth Normal': True, 'Show Foliage': True}
            record = probe.take(prefix + '.debug_' + str(debug), 'Geometry', values)
            audit.check(prefix + '.debug_' + str(debug) + '.keeps_selected_geometry',
                        geometry_signature(record) == geometry_signature(selected),
                        record['public'])
            debug_attr = record['attrs'].get('ptc_debug')
            audit.check(prefix + '.debug_' + str(debug) + '.actual_named_debug_state',
                        debug_attr is not None and len(debug_attr) > 0
                        and np.all(debug_attr == debug),
                        record['public']['attributes'].get('ptc_debug'))
            audit.check(prefix + '.debug_' + str(debug) + '.menu_is_independent',
                        record['public']['parameters']['Foliage Mode'] == mode['label']
                        and record['public']['parameters']['Debug View'] == labels[debug])
        normal_off = probe.take(prefix + '.smooth_off', 'Selected Geometry',
                                {'Foliage Mode': mode['label'], 'Debug View': 'Shaded', 'Smooth Normal': False})
        audit.check(prefix + '.smooth_switch_keeps_geometry',
                    geometry_signature(normal_off) == geometry_signature(selected))
        smooth_attr = normal_off['attrs'].get('ptc_smooth')
        audit.check(prefix + '.smooth_switch_updates_shader_state',
                    smooth_attr is not None and len(smooth_attr) > 0 and np.all(smooth_attr == 0))
        alternate_color = [.17, .28, .09, 1.]
        changed = probe.take(prefix + '.leaf_color', 'Selected Geometry',
                             {'Foliage Mode': mode['label'], 'Leaf Color': alternate_color})
        audit.check(prefix + '.leaf_color_keeps_geometry',
                    geometry_signature(changed) == geometry_signature(selected))
        color_attr = changed['attrs'].get('ptc_leaf_color')
        audit.check(prefix + '.leaf_color_reaches_all_vertices', color_attr is not None
                    and len(color_attr) > 0 and np.allclose(color_attr, alternate_color, atol=1e-6),
                    changed['public']['attributes'].get('ptc_leaf_color'))
        hidden = probe.take(prefix + '.foliage_hidden', 'Geometry',
                            {'Foliage Mode': mode['label'], 'Show Foliage': False})
        audit.check(prefix + '.show_foliage_hides_module', hidden['public']['vertices'] == 0
                    and hidden['public']['native_instance_count'] == 0, hidden['public'])
    if len(references) == 5:
        audit.check('module.modes_have_distinct_geometry',
                    len({geometry_signature(value) for value in references.values()}) == 5)
        audit.check('module.detailed_retains_high_detail_control',
                    references[0]['public']['triangles'] > max(
                        record['public']['triangles'] for key, record in references.items() if key),
                    {str(key): record['public']['triangles'] for key, record in references.items()})
    source_outputs, carrier_outputs = [], []
    for index in range(5):
        values = {'Foliage Mode': expected_labels[index], 'Debug View': 'Shaded', 'Show Foliage': True}
        source_outputs.append(probe.take('source_port.mode_' + str(index), 'Source Geometry', values))
        carrier_outputs.append(probe.take('carrier_port.mode_' + str(index), 'Carrier Geometry', values))
    audit.check('module.source_debug_port_independent_of_mode',
                len({geometry_signature(record) for record in source_outputs}) == 1)
    snapshots.extend(probe.records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    root = next(path for path in SCRIPT.parents
                if (path / 'AGENTS.md').is_file() and (path / '.agents').is_dir())
    report = args.report.resolve()
    report_root = root / 'Data/261018-PCG-Plants/reports'
    if not report.is_relative_to(report_root) or report.exists():
        raise ValueError('Report must be a new path under Data/261018-PCG-Plants/reports/')
    candidate = Path(bpy.data.filepath).resolve()
    if not candidate.is_file():
        raise ValueError('Open the saved candidate before running this reader')
    candidate_sha = sha(candidate)
    started = time.perf_counter()
    audit, snapshots, errors = Audit(), [], []
    atlas_records, material_records = [], []
    registry, source_data = None, None
    audit.check('saved_default_scene', OPENING_SCENE == 'PCGC_Cluster_Lab', OPENING_SCENE)
    audit.check('reader.autoexec_disabled',
                not bpy.context.preferences.filepaths.use_scripts_auto_execute)
    try:
        text = bpy.data.texts.get('PCGC_Registry.json')
        if not audit.check('registry.exists', text is not None):
            raise ValueError('Missing PCGC_Registry.json')
        registry = json.loads(text.as_string())
        audit.check('registry.schema', registry.get('schema') == 'pcg-plants.cluster-lab.v1',
                    registry.get('schema'))
        operations = (
            ('source', lambda: check_source(audit, registry, root)),
            ('smooth_normal', lambda: check_smooth_group(audit, registry, root)),
            ('atlas', lambda: check_atlas(audit, registry)),
            ('materials', lambda: check_materials(audit, registry)),
            ('modes', lambda: validate_modes(audit, registry, snapshots)),
        )
        for name, operation in operations:
            try:
                result = operation()
                if name == 'source':
                    source_data = result
                elif name == 'atlas':
                    atlas_records = result
                elif name == 'materials':
                    material_records = result
            except Exception:
                errors.append({'operation': name, 'traceback': traceback.format_exc()})
                audit.check('reader.' + name + '.completed', False, errors[-1])
        try:
            check_source_geometry(audit, registry, source_data, snapshots)
        except Exception:
            errors.append({'operation': 'source_geometry', 'traceback': traceback.format_exc()})
            audit.check('reader.source_geometry.completed', False, errors[-1])
    except Exception:
        errors.append({'operation': 'registry', 'traceback': traceback.format_exc()})
        audit.check('reader.completed', False, errors[-1])
    audit.check('candidate.bytes_unchanged', sha(candidate) == candidate_sha)
    if source_data is not None:
        audit.check('source.bytes_unchanged', sha(source_data['path']) == source_data['sha256'])
    failures = [check for check in audit.checks if not check['passed']]
    payload = {
        'schema': 'pcg-plants.cluster-lab-validation.v1',
        'candidate': str(candidate), 'candidate_sha256': candidate_sha,
        'reader': str(SCRIPT), 'reader_sha256': sha(SCRIPT),
        'blender': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode(),
        'autoexec_disabled': not bpy.context.preferences.filepaths.use_scripts_auto_execute,
        'opened_scene': OPENING_SCENE, 'source_saved': False,
        'registry_schema': registry.get('schema') if registry else None,
        'scope': {
            'species': 'Quercus robur', 'stage': 'C1/C2 one terminal twig module',
            'mode_indices': list(range(5)), 'debug_view_indices': list(range(4)),
            'smooth_normal_states': [False, True], 'leaf_color_samples': 2,
            'whole_tree_assembly': False, 'density_or_seed_contract': False,
            'runtime_instancing_approved': False, 'game_engine_export_approved': False,
            'visual_approval': False, 'performance_measurement': False,
            'limits': ['Numerical checks do not select the artistically preferred carrier.',
                       'Mode and debug menu tests cover their explicit enumerated states.',
                       'Atlas alpha occupancy is not a renderer overdraw measurement.',
                       'Corner split vertex count is Blender data, not a target GPU benchmark.'],
        },
        'passed': not failures and not errors,
        'summary': {'checks': len(audit.checks), 'passed': len(audit.checks) - len(failures),
                    'failed': len(failures), 'snapshots': len(snapshots),
                    'seconds': time.perf_counter() - started},
        'failures': failures, 'errors': errors, 'checks': audit.checks,
        'atlas_images': atlas_records, 'materials': material_records,
        'snapshots': snapshots,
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



