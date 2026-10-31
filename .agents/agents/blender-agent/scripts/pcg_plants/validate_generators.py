"""Independent reader for the species tree and leaf-atlas generator study.

Run on a saved candidate in a fresh factory background Blender, with autoexec
disabled.  This reader never imports a tree/leaf builder or saves a blend.  It
copies node groups for finite live-parameter probes and writes one new report.
Public leaf-generator CLI probes create new, small evidence atlases as well.
Numerical success does not replace the artist's multi-view inspection.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

import bpy
import numpy as np
from mathutils import Vector


SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file()
            and (p / '.agents').is_dir())
OPENING_SCENE = bpy.context.scene.name if bpy.context.scene else None
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import (assign_parameters, interface_inventory,
                          interface_sockets, parameters, simple)


INPUTS = ('Height', 'Crown Width', 'Trunk Radius', 'Structure Seed',
          'Branch Density', 'Cluster Seed', 'Cluster Density', 'Cluster Scale',
          'Foliage Mode', 'Debug View', 'Leaf Color', 'Smooth Normal',
          'Normal Scale', 'Show Foliage')
OUTPUTS = ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts',
           'Foliage Instances')
MODIFIER = 'PCG Tree Generator'
MODES = ('Folded', 'Crossed')
DEBUG = ('Shaded', 'Flat Color', 'Silhouette', 'Normals', 'Carrier')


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


def attribute_array(attribute):
    definition = {
        'FLOAT_VECTOR': (3, 'vector', np.float32),
        'FLOAT_COLOR': (4, 'color', np.float32),
        'BYTE_COLOR': (4, 'color', np.float32),
        'FLOAT2': (2, 'vector', np.float32),
        'INT': (1, 'value', np.int32), 'BOOLEAN': (1, 'value', np.int32),
        'FLOAT': (1, 'value', np.float32),
    }.get(attribute.data_type)
    if definition is None:
        return None
    width, field, dtype = definition
    values = np.empty(len(attribute.data) * width, dtype=dtype)
    attribute.data.foreach_get(field, values)
    return values if width == 1 else values.reshape((-1, width))


def mesh_record(mesh):
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', co)
    co = co.reshape((-1, 3))
    attrs, summaries, uv = {}, {}, {}
    for attribute in mesh.attributes:
        if attribute.name.startswith('.'):
            continue
        values = attribute_array(attribute)
        if values is None:
            continue
        attrs[attribute.name] = values
        summaries[attribute.name] = {
            'type': attribute.data_type, 'domain': attribute.domain,
            'count': len(values), 'finite': bool(np.isfinite(values).all()),
            'sha256': digest(values),
        }
        if values.ndim == 2 and values.shape[1] == 3 and len(values):
            lengths = np.linalg.norm(values, axis=1)
            summaries[attribute.name].update(length_min=float(lengths.min()),
                                              length_max=float(lengths.max()))
    for layer in mesh.uv_layers:
        values = np.empty(len(layer.data) * 2, dtype=np.float32)
        layer.data.foreach_get('uv', values)
        uv[layer.name] = values.reshape((-1, 2))
    mesh.calc_loop_triangles()
    areas = np.asarray([t.area for t in mesh.loop_triangles])
    normals = np.asarray([tuple(n.vector) for n in mesh.corner_normals], dtype=np.float32)
    return {
        'co': co, 'attrs': attrs, 'uv': uv, 'normals': normals,
        'public': {
            'vertices': len(co), 'edges': len(mesh.edges),
            'polygons': len(mesh.polygons), 'loops': len(mesh.loops),
            'triangles': len(mesh.loop_triangles),
            'coordinate_sha256': digest(co),
            'coordinates_finite': bool(np.isfinite(co).all()),
            'bbox_min': co.min(axis=0).tolist() if len(co) else [],
            'bbox_max': co.max(axis=0).tolist() if len(co) else [],
            'nonpositive_triangles': int(np.sum(areas <= 1e-12)),
            'corner_normal_sha256': digest(normals),
            'materials': [m.name if m else None for m in mesh.materials],
            'material_faces': dict(Counter(str(p.material_index) for p in mesh.polygons)),
            'attributes': summaries,
            'uv_layers': {name: {'count': len(values), 'finite': bool(np.isfinite(values).all()),
                                 'minimum': values.min(axis=0).tolist() if len(values) else [],
                                 'maximum': values.max(axis=0).tolist() if len(values) else [],
                                 'sha256': digest(values)} for name, values in uv.items()},
        },
    }


def route(tree, output, realize):
    group_output = next(n for n in tree.nodes
                        if n.bl_idname == 'NodeGroupOutput' and n.is_active_output)
    selected = group_output.inputs.get(output)
    if selected is None or len(selected.links) != 1:
        raise ValueError('Expected exactly one link to output ' + output)
    upstream = selected.links[0].from_socket
    destination = group_output.inputs[0]
    for link in list(destination.links):
        tree.links.remove(link)
    if realize:
        realize_node = tree.nodes.new('GeometryNodeRealizeInstances')
        separate = tree.nodes.new('GeometryNodeSeparateComponents')
        curves = tree.nodes.new('GeometryNodeCurveToMesh')
        points = tree.nodes.new('GeometryNodePointsToVertices')
        join = tree.nodes.new('GeometryNodeJoinGeometry')
        tree.links.new(upstream, realize_node.inputs['Geometry'])
        tree.links.new(realize_node.outputs['Geometry'], separate.inputs['Geometry'])
        tree.links.new(separate.outputs['Mesh'], join.inputs['Geometry'])
        tree.links.new(separate.outputs['Curve'], curves.inputs['Curve'])
        tree.links.new(curves.outputs['Mesh'], join.inputs['Geometry'])
        tree.links.new(separate.outputs['Point Cloud'], points.inputs['Points'])
        tree.links.new(points.outputs['Mesh'], join.inputs['Geometry'])
        upstream = join.outputs['Geometry']
    tree.links.new(upstream, destination)


class Probe:
    def __init__(self, obj):
        self.obj = obj
        self.modifier = obj.modifiers.get(MODIFIER)
        if self.modifier is None or self.modifier.type != 'NODES':
            raise ValueError('Missing ' + MODIFIER + ' on ' + obj.name)
        self.original = self.modifier.node_group
        self.defaults = parameters(self.modifier)
        self.records = []

    def take(self, label, output, changes=None, *, realize=True):
        tree = self.original.copy()
        try:
            route(tree, output, realize)
            self.modifier.node_group = tree
            assign_parameters(self.modifier, self.defaults, defaults=False)
            if changes:
                assign_parameters(self.modifier, changes, defaults=False)
            actual = parameters(self.modifier)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            started = time.perf_counter()
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            graph.update()
            instances = []
            for inst in graph.object_instances:
                if inst.is_instance and inst.parent and inst.parent.original == self.obj:
                    instances.append({'object': inst.object.original.name,
                                      'matrix': [list(row) for row in inst.matrix_world],
                                      'persistent_id': list(inst.persistent_id)})
            evaluated = self.obj.evaluated_get(graph)
            mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
            try:
                record = mesh_record(mesh)
            finally:
                evaluated.to_mesh_clear()
            record['instances'] = instances
            record['public'].update(label=label, output=output, parameters=actual,
                                    native_instance_count=len(instances),
                                    instance_matrix_sha256=hashlib.sha256(json.dumps(
                                        instances, sort_keys=True).encode()).hexdigest(),
                                    seconds=time.perf_counter() - started)
            self.records.append(record['public'])
            return record
        finally:
            self.modifier.node_group = self.original
            assign_parameters(self.modifier, self.defaults, defaults=False)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            bpy.data.node_groups.remove(tree)


def geometry(record):
    return tuple(record['public'][k] for k in ('vertices', 'edges', 'polygons',
                                              'coordinate_sha256'))


def ids(record, name='pt_host_id'):
    values = record['attrs'].get(name)
    return set(map(int, values)) if values is not None else set()


def axis_points(record):
    attrs = record['attrs']
    if not all(k in attrs for k in ('pt_axis', 'pt_node')):
        return {}
    return {int(axis): np.where(attrs['pt_axis'] == axis)[0][np.argsort(
        attrs['pt_node'][attrs['pt_axis'] == axis], kind='stable')]
            for axis in np.unique(attrs['pt_axis'])}


def distance(point, line):
    if len(line) < 2:
        return float('inf')
    delta = np.diff(line, axis=0)
    denom = np.einsum('ij,ij->i', delta, delta)
    u = np.divide(np.einsum('ij,ij->i', point - line[:-1], delta), denom,
                  out=np.zeros(len(delta)), where=denom > 1e-16)
    return float(np.linalg.norm(line[:-1] + np.clip(u, 0, 1)[:, None] * delta
                                - point, axis=1).min())


def source_segment(points, u):
    co = np.asarray(points, dtype=np.float64)[:, :3]
    lengths = np.linalg.norm(np.diff(co, axis=0), axis=1)
    seek = float(u) * lengths.sum()
    walked = 0.
    for index, length in enumerate(lengths):
        if seek <= walked + length or index == len(lengths) - 1:
            return index, float(np.clip((seek - walked) / max(float(length), 1e-15), 0., 1.))
        walked += length
    raise ValueError('No positive source polyline')


def connections(audit, prefix, skeleton, hosts, *, recipe=None, allow_no_hosts=False):
    groups = axis_points(skeleton)
    audit.check(prefix + '.curve_identity_attributes', bool(groups)
                and 'pt_parent' in skeleton['attrs'])
    tolerance = float(max(3e-5, np.ptp(skeleton['co'], axis=0).max() * 3e-5))
    branch_errors, host_errors = [], []
    if groups and 'pt_parent' in skeleton['attrs']:
        for axis, indices in groups.items():
            parent = int(skeleton['attrs']['pt_parent'][indices[0]])
            if parent < 0:
                continue
            error = distance(skeleton['co'][indices[0]], skeleton['co'][groups[parent]]) \
                if parent in groups else None
            if error is None or error > tolerance:
                branch_errors.append({'axis': axis, 'parent': parent, 'distance': error})
        for index, axis in enumerate(hosts['attrs'].get('pt_axis', [])):
            axis = int(axis)
            error = distance(hosts['co'][index], skeleton['co'][groups[axis]]) \
                if axis in groups else None
            if error is None or error > tolerance:
                host_errors.append({'host_index': index, 'axis': axis, 'distance': error})
    audit.check(prefix + '.branches_join_live_parent', bool(groups) and not branch_errors,
                {'tolerance': tolerance, 'failures': branch_errors[:20]})
    audit.check(prefix + '.hosts_join_live_axes',
                (allow_no_hosts or hosts['public']['vertices'] > 0)
                and ('pt_axis' in hosts['attrs'] or hosts['public']['vertices'] == 0)
                and not host_errors, {'tolerance': tolerance, 'failures': host_errors[:20]})
    if recipe and groups:
        # Use normalized SOURCE arc length to find segment/t, then interpolate
        # that segment on the actual deformed curve.  Re-evaluating u against
        # the anisotropically scaled curve would test a different contract.
        logical = {int(axis['id']): axis for axis in recipe['axes']}
        exact_errors = []
        for axis, indices in groups.items():
            record = logical[axis]
            parent = int(record['parent'])
            if parent < 0 or parent not in groups:
                continue
            segment, u = source_segment(logical[parent]['points'], record['parent_u'])
            parent_co = skeleton['co'][groups[parent]]
            expected = parent_co[segment] * (1. - u) + parent_co[segment + 1] * u
            error = float(np.linalg.norm(expected - skeleton['co'][indices[0]]))
            if error > tolerance:
                exact_errors.append({'axis': axis, 'parent': parent, 'distance': error})
        host_lookup = {int(h['host_id']): h for h in recipe.get('host_records', [])}
        host_ids = hosts['attrs'].get('pt_host_id', [])
        for index, host_id in enumerate(host_ids):
            record = host_lookup.get(int(host_id))
            if not record:
                exact_errors.append({'host': int(host_id), 'missing_registry': True})
                continue
            axis = int(record['axis_id'])
            if axis not in groups:
                continue
            segment, u = source_segment(logical[axis]['points'], record['u'])
            line = skeleton['co'][groups[axis]]
            expected = line[segment] * (1. - u) + line[segment + 1] * u
            error = float(np.linalg.norm(expected - hosts['co'][index]))
            if error > tolerance:
                exact_errors.append({'host': int(host_id), 'axis': axis, 'distance': error})
        audit.check(prefix + '.source_arc_attachment_contract', not exact_errors,
                    {'tolerance': tolerance, 'failures': exact_errors[:20]})


def check_mesh(audit, prefix, record, *, faces=False, uv=False):
    p = record['public']
    audit.check(prefix + '.nonempty_finite', p['vertices'] > 0 and p['coordinates_finite'])
    if faces:
        audit.check(prefix + '.positive_faces', p['triangles'] > 0
                    and p['nonpositive_triangles'] == 0,
                    {'triangles': p['triangles'], 'nonpositive': p['nonpositive_triangles']})
    bad = [k for k, v in p['attributes'].items() if not v['finite']]
    audit.check(prefix + '.finite_attributes', not bad, bad)
    if uv:
        audit.check(prefix + '.uv_in_atlas', bool(record['uv']) and all(
            len(v) == p['loops'] and np.isfinite(v).all()
            and np.all(v >= -1e-6) and np.all(v <= 1.000001)
            for v in record['uv'].values()), p['uv_layers'])


def canonical_tree(tree):
    nodes = []
    for node in tree.nodes:
        entry = {'name': node.name, 'type': node.bl_idname, 'mute': node.mute,
                 'inputs': [(s.identifier, simple(s.default_value)) for s in node.inputs
                            if hasattr(s, 'default_value')]}
        for prop in ('operation', 'data_type', 'domain', 'mode', 'clamp',
                     'interpolation_type', 'legacy_corner_normals'):
            if hasattr(node, prop):
                entry[prop] = simple(getattr(node, prop))
        if node.bl_idname == 'GeometryNodeCaptureAttribute':
            entry['capture_items'] = [(i.name, i.data_type) for i in node.capture_items]
        nodes.append(entry)
    interface = [{k: v for k, v in s.items() if k != 'description'}
                 for s in interface_inventory(tree)]
    return {'nodes': sorted(nodes, key=lambda n: n['name']), 'interface': interface,
            'links': sorted((l.from_node.name, l.from_socket.identifier,
                             l.to_node.name, l.to_socket.identifier) for l in tree.links)}


def check_personal_normal(audit, registry):
    manifest = json.loads((ROOT / 'Data/261018-PCG-Plants/sources/manifest.json')
                          .read_text(encoding='utf-8-sig'))
    entry = next(x for x in manifest['sources'] if x['id'] == 'geotree-user-0.71')
    source = (ROOT / entry['preserved_copy']).resolve()
    audit.check('smooth_normal.personal_source_identity', source.is_file()
                and sha(source) == entry['sha256'], str(source))
    observed = bpy.data.node_groups.get(registry.get('smooth_group', 'PCGT_Smooth_Normal_User'))
    if not audit.check('smooth_normal.preserved_group_exists', observed is not None):
        return
    with bpy.data.libraries.load(str(source), link=False) as (available, requested):
        if 'Smooth Normal' not in available.node_groups:
            raise ValueError('Source personal Smooth Normal group absent')
        requested.node_groups = ['Smooth Normal']
    expected = requested.node_groups[0]
    try:
        audit.check('smooth_normal.original_definition_unchanged',
                    canonical_tree(expected) == canonical_tree(observed),
                    {'expected_nodes': len(expected.nodes), 'observed_nodes': len(observed.nodes),
                     'expected_links': len(expected.links), 'observed_links': len(observed.links)})
    finally:
        bpy.data.node_groups.remove(expected)
    audit.check('smooth_normal.source_bytes_unchanged', sha(source) == entry['sha256'])


def check_registry(audit, registry):
    audit.check('registry.schema', registry.get('schema') == 'pcg-plants.generators.v1')
    recipes = registry.get('recipes', {})
    audit.check('registry.species_scope', set(recipes) == {'QROB', 'PABI'}, sorted(recipes))
    for code, recipe in recipes.items():
        axes = recipe.get('axes', [])
        hosts = recipe.get('host_records', [])
        axis_ids = [a['id'] for a in axes]
        host_ids = [h['host_id'] for h in hosts]
        lookup = {a['id']: a for a in axes}
        audit.check(code + '.unique_axis_ids', len(axis_ids) == len(set(axis_ids)) and bool(axes))
        audit.check(code + '.unique_cluster_ids', len(host_ids) == len(set(host_ids)) and bool(hosts))
        bad_parent = [a['id'] for a in axes if a['parent'] >= 0 and (
            a['parent'] not in lookup or lookup[a['parent']]['order'] != a['order'] - 1)]
        audit.check(code + '.logical_parent_orders', not bad_parent, bad_parent)
        audit.check(code + '.one_trunk', sum(a['parent'] < 0 and a['order'] == 0
                                            for a in axes) == 1)
        audit.check(code + '.hosts_have_axis_owners', all(h['axis_id'] in lookup for h in hosts))
        audit.check(code + '.no_age_parameter', 'Age' not in recipe.get('defaults', {}))


def upstream_nodes(node, socket_name=None):
    pending = [l.from_node for s in node.inputs if socket_name is None or s.name == socket_name
               for l in s.links]
    result, visited = [], set()
    while pending:
        current = pending.pop()
        if current.as_pointer() in visited:
            continue
        visited.add(current.as_pointer())
        result.append(current)
        pending.extend(l.from_node for s in current.inputs for l in s.links)
    return result


def check_leaf_materials(audit, record, code):
    materials = [bpy.data.materials.get(name) for name in record['public']['materials'] if name]
    results = []
    for mat in materials:
        if mat is None or not mat.use_nodes:
            audit.check(code + '.leaf_material.node_shader', False)
            continue
        tree = mat.node_tree
        surface = next((n for n in tree.nodes if n.bl_idname == 'ShaderNodeOutputMaterial'
                        and n.is_active_output), None)
        active = upstream_nodes(surface, 'Surface') if surface else []
        shaders = [n for n in active if n.bl_idname in ('ShaderNodeBsdfPrincipled',
                                                       'ShaderNodeBsdfDiffuse')]
        base_paths = []
        for shader in shaders:
            socket = shader.inputs.get('Base Color') or shader.inputs.get('Color')
            path = upstream_nodes(shader, socket.name)
            base_paths.append(path)
        # The only permitted texture use in albedo is the wood-ID selector:
        # constant leaf attribute -> MIX.Color1, constant brown -> MIX.Color2,
        # mask.Red -> MIX.Fac. The image itself never supplies a leaf color.
        safe_albedo, bad = bool(shaders), []
        for shader in shaders:
            color_socket = shader.inputs.get('Base Color') or shader.inputs.get('Color')
            source = color_socket.links[0].from_node if len(color_socket.links) == 1 else None
            if source is not None and source.bl_idname == 'ShaderNodeAttribute':
                safe = source.attribute_name == 'ptg_leaf_color'
            elif source is not None and source.bl_idname == 'ShaderNodeMixRGB':
                leaf = source.inputs[1]
                wood = source.inputs[2]
                fac = source.inputs[0]
                separator = fac.links[0].from_node if len(fac.links) == 1 else None
                image_node = separator.inputs['Color'].links[0].from_node if (
                    separator and separator.bl_idname == 'ShaderNodeSeparateColor'
                    and len(separator.inputs['Color'].links) == 1) else None
                safe = (source.blend_type == 'MIX' and len(leaf.links) == 1
                        and leaf.links[0].from_node.bl_idname == 'ShaderNodeAttribute'
                        and leaf.links[0].from_node.attribute_name == 'ptg_leaf_color'
                        and not wood.is_linked and len(fac.links) == 1
                        and fac.links[0].from_socket.name == 'Red'
                        and image_node is not None and image_node.bl_idname == 'ShaderNodeTexImage'
                        and image_node.image is not None and image_node.image.name.endswith('_mask'))
            else:
                safe = False
            safe_albedo &= safe
            if not safe:
                bad.append(shader.name)
        audit.check(code + '.' + mat.name + '.uniform_albedo_path', safe_albedo, bad)
        transforms = [n for n in active if n.bl_idname == 'ShaderNodeVectorTransform'
                      and n.vector_type == 'NORMAL'
                      and n.convert_from == 'OBJECT' and n.convert_to == 'WORLD']
        audit.check(code + '.' + mat.name + '.proxy_normal_object_to_world', bool(transforms))
        normal_maps = [n for n in active if n.bl_idname == 'ShaderNodeNormalMap']
        audit.check(code + '.' + mat.name + '.normal_texture_space_explicit',
                    all(n.space == 'TANGENT' for n in normal_maps),
                    [{'name': n.name, 'space': n.space, 'uv_map': n.uv_map} for n in normal_maps])
        normal_attrs = {n.attribute_name for n in active if n.bl_idname == 'ShaderNodeAttribute'}
        transform_attrs = {'ptg_scale'} | {'ptg_' + frame + axis for frame in ('card_', 'frame_')
                                          for axis in 'xyz'}
        divide_scale = [n for n in active if n.bl_idname == 'ShaderNodeVectorMath'
                        and n.operation == 'DIVIDE' and len(n.inputs[1].links) == 1
                        and n.inputs[1].links[0].from_node.bl_idname == 'ShaderNodeAttribute'
                        and n.inputs[1].links[0].from_node.attribute_name == 'ptg_scale']
        audit.check(code + '.' + mat.name + '.normal_basis_and_inverse_scale_active',
                    transform_attrs.issubset(normal_attrs) and bool(divide_scale),
                    {'active_attributes': sorted(normal_attrs), 'scale_divides': len(divide_scale)})
        images = [n.image for n in active if n.bl_idname == 'ShaderNodeTexImage' and n.image]
        audit.check(code + '.' + mat.name + '.textures_packed', bool(images)
                    and all(image.packed_file is not None for image in images))
        results.append({'name': mat.name, 'albedo_image_paths': bad,
                        'proxy_transforms': [n.name for n in transforms],
                        'normal_maps': [{'name': n.name, 'space': n.space} for n in normal_maps],
                        'images': [image.name for image in images]})
    return results


def leaf_color_values(record):
    candidates = [name for name in record['attrs'] if 'color' in name.lower()
                  and record['attrs'][name].ndim == 2
                  and record['attrs'][name].shape[1] == 4]
    return {name: record['attrs'][name] for name in candidates}


def check_normal_frames(audit, prefix, record):
    attrs = record['attrs']
    frame_names = tuple('ptg_frame_' + axis for axis in 'xyz')
    card_names = tuple('ptg_card_' + axis for axis in 'xyz')
    required = frame_names + card_names + ('ptg_scale',)
    if not audit.check(prefix + '.explicit_normal_transform_attributes',
                       all(name in attrs for name in required),
                       {'required': list(required), 'present': sorted(attrs)}):
        return
    frames = np.stack([attrs[name] for name in frame_names], axis=2)
    cards = np.stack([attrs[name] for name in card_names], axis=2)
    scale = attrs['ptg_scale']
    count = len(record['co'])
    compatible = (frames.shape == (count, 3, 3) and cards.shape == (count, 3, 3)
                  and scale.shape == (count, 3))
    audit.check(prefix + '.normal_frames_follow_realized_vertices', compatible,
                {'vertices': count, 'frame_shape': list(frames.shape),
                 'card_shape': list(cards.shape), 'scale_shape': list(scale.shape)})
    if not compatible:
        return
    gram = np.einsum('nki,nkj->nij', frames, frames)
    card_gram = np.einsum('nki,nkj->nij', cards, cards)
    audit.check(prefix + '.orthonormal_right_handed_normal_frames',
                np.allclose(gram, np.eye(3), atol=2e-5)
                and np.allclose(card_gram, np.eye(3), atol=2e-5)
                and np.allclose(np.linalg.det(frames), 1., atol=2e-5)
                and np.allclose(np.linalg.det(cards), 1., atol=2e-5))
    audit.check(prefix + '.inverse_transpose_scale_finite_positive',
                np.isfinite(scale).all() and np.all(scale > 1e-7))
    # Independent M^-T reconstruction for a non-axis-aligned test normal. The
    # atlas is source-local, so card basis, inverse scale and host basis are
    # all required before the material converts tree OBJECT to WORLD.
    normal = np.array([.22, .31, .925], dtype=np.float64)
    normal /= np.linalg.norm(normal)
    transformed = np.einsum('nij,j->ni', cards, normal)
    transformed = np.divide(transformed, scale)
    transformed = np.einsum('nij,nj->ni', frames, transformed)
    lengths = np.linalg.norm(transformed, axis=1)
    normalized = transformed / lengths[:, None]
    audit.check(prefix + '.reconstructed_normals_finite_unit',
                np.isfinite(normalized).all() and np.all(lengths > 1e-7)
                and np.allclose(np.linalg.norm(normalized, axis=1), 1., atol=1e-6))
    distinct = len(np.unique(np.round(frames.reshape((count, 9)), 4), axis=0))
    audit.check(prefix + '.instance_rotation_is_not_constant', distinct > 4,
                {'unique_rounded_host_frames': distinct})


def validate_recipe(audit, code, recipe, snapshots):
    scene = bpy.data.scenes.get('PCGP_Trees')
    if scene is None:
        raise ValueError('Missing PCGP_Trees scene')
    bpy.context.window.scene = scene
    obj = scene.objects.get(recipe.get('object', 'PCGP_' + code))
    if obj is None:
        raise ValueError('Missing generated tree object ' + code)
    probe = Probe(obj)
    audit.check(code + '.input_contract', set(INPUTS).issubset(interface_sockets(probe.original)),
                interface_inventory(probe.original))
    audit.check(code + '.output_contract', set(OUTPUTS).issubset(
        interface_sockets(probe.original, 'OUTPUT')))
    defaults = probe.defaults
    audit.check(code + '.saved_defaults_match_registry', defaults == recipe.get('defaults'), defaults)
    saved_default_geometry = probe.take('saved_defaults.Geometry', 'Geometry')
    check_mesh(audit, code + '.saved_defaults', saved_default_geometry, faces=True)
    baseline = {'Branch Density': 1., 'Cluster Density': 1., 'Show Foliage': True,
                'Foliage Mode': 'Folded', 'Debug View': 'Shaded'}
    base = {output: probe.take('baseline.' + output, output, baseline,
                              realize=output != 'Foliage Instances')
            for output in OUTPUTS}
    for output in ('Skeleton Curves', 'Stems', 'Foliage', 'Hosts'):
        check_mesh(audit, code + '.baseline.' + output, base[output],
                   faces=output in ('Stems', 'Foliage'), uv=output == 'Foliage')
    check_normal_frames(audit, code + '.baseline', base['Foliage'])
    connections(audit, code + '.baseline', base['Skeleton Curves'], base['Hosts'], recipe=recipe)
    expected_hosts = {int(h['host_id']) for h in recipe.get('host_records', [])}
    expected_axes = {int(a['id']) for a in recipe.get('axes', [])}
    audit.check(code + '.full_density_axis_coverage', set(axis_points(base['Skeleton Curves']))
                == expected_axes, {'actual': len(axis_points(base['Skeleton Curves'])),
                                   'expected': len(expected_axes)})
    audit.check(code + '.full_density_cluster_coverage', ids(base['Hosts']) == expected_hosts,
                {'actual': len(ids(base['Hosts'])), 'expected': len(expected_hosts)})
    count = base['Foliage Instances']['public']['native_instance_count']
    audit.check(code + '.native_instances_match_hosts', count == len(expected_hosts),
                {'instances': count, 'hosts': len(expected_hosts)})
    if count:
        actual_translations = np.asarray([item['matrix'] for item in
                                         base['Foliage Instances']['instances']])[:, :3, 3]
        world_hosts = np.asarray([tuple(obj.matrix_world @ Vector(co))
                                 for co in base['Hosts']['co']])
        distances = np.linalg.norm(actual_translations[:, None, :] - world_hosts[None, :, :], axis=2)
        audit.check(code + '.native_instance_roots_match_hosts', count == len(world_hosts)
                    and np.all(distances.min(axis=0) < 3e-5)
                    and np.all(distances.min(axis=1) < 3e-5),
                    {'maximum_nearest_distance': float(distances.min(axis=1).max())})
        host_attrs = base['Hosts']['attrs']
        frame_fields = tuple('ptg_frame_' + axis for axis in 'xyz')
        matrix_errors, normal_errors = [], []
        if all(name in host_attrs for name in frame_fields + ('ptg_scale',)):
            world_to_tree = np.asarray(obj.matrix_world.inverted(), dtype=np.float64)
            test_normal = np.array([.22, .31, .925])
            test_normal /= np.linalg.norm(test_normal)
            for index, instance in enumerate(base['Foliage Instances']['instances']):
                host_index = int(np.argmin(distances[index]))
                frame = np.stack([host_attrs[name][host_index] for name in frame_fields], axis=1)
                scale = host_attrs['ptg_scale'][host_index]
                expected = frame @ np.diag(scale)
                actual = (world_to_tree @ np.asarray(instance['matrix']))[:3, :3]
                matrix_errors.append(float(np.max(np.abs(actual - expected))))
                native_normal = np.linalg.inv(actual).T @ test_normal
                contract_normal = frame @ (test_normal / scale)
                native_normal /= np.linalg.norm(native_normal)
                contract_normal /= np.linalg.norm(contract_normal)
                normal_errors.append(float(np.linalg.norm(native_normal - contract_normal)))
        audit.check(code + '.shader_frames_match_actual_instance_matrices', bool(matrix_errors)
                    and max(matrix_errors) < 2e-5,
                    {'tested_instances': len(matrix_errors),
                     'maximum_matrix_component_error': max(matrix_errors, default=None)})
        audit.check(code + '.shader_inverse_transpose_matches_instance_normal_space', bool(normal_errors)
                    and max(normal_errors) < 2e-5,
                    {'tested_instances': len(normal_errors),
                     'maximum_normal_vector_error': max(normal_errors, default=None)})
    audit.check(code + '.final_realizes_at_normal_boundary',
                base['Geometry']['public']['native_instance_count'] == 0,
                {'final_instances': base['Geometry']['public']['native_instance_count'],
                 'explicit_instance_port': count})
    repeat = probe.take('repeat', 'Skeleton Curves', baseline)
    audit.check(code + '.repeat_reproduces_skeleton',
                geometry(repeat) == geometry(base['Skeleton Curves']))
    structure_seed = int(defaults['Structure Seed']) + 12
    seed_values = dict(baseline, **{'Structure Seed': structure_seed})
    seed_curve = probe.take('structure_seed', 'Skeleton Curves', seed_values)
    seed_hosts = probe.take('structure_seed.hosts', 'Hosts', seed_values)
    audit.check(code + '.structure_seed_changes_shape',
                geometry(seed_curve) != geometry(base['Skeleton Curves']))
    audit.check(code + '.structure_seed_preserves_identity',
                set(axis_points(seed_curve)) == expected_axes and ids(seed_hosts) == expected_hosts)
    connections(audit, code + '.structure_seed', seed_curve, seed_hosts, recipe=recipe)
    cluster_seed = dict(baseline, **{'Cluster Seed': int(defaults['Cluster Seed']) + 12})
    seed_wood = probe.take('cluster_seed.stems', 'Stems', cluster_seed)
    seed_cluster = probe.take('cluster_seed.instances', 'Foliage Instances', cluster_seed, realize=False)
    audit.check(code + '.cluster_seed_does_not_change_wood',
                geometry(seed_wood) == geometry(base['Stems']))
    audit.check(code + '.cluster_seed_changes_instances',
                seed_cluster['public']['instance_matrix_sha256']
                != base['Foliage Instances']['public']['instance_matrix_sha256'])
    changed_foliage = probe.take('cluster_seed.realized', 'Foliage', cluster_seed)
    changed_colors = leaf_color_values(changed_foliage)
    audit.check(code + '.cluster_seed_keeps_uniform_albedo', bool(changed_colors) and all(
        np.allclose(values, defaults['Leaf Color'], atol=1e-6) for values in changed_colors.values()))
    check_normal_frames(audit, code + '.cluster_seed', changed_foliage)
    colors = leaf_color_values(base['Foliage'])
    audit.check(code + '.leaf_color_constant_attribute', bool(colors) and all(
        np.allclose(values, defaults['Leaf Color'], atol=1e-6) for values in colors.values()),
        {'attributes': list(colors), 'expected': defaults['Leaf Color']})
    alternate_color = [.16, .31, .075, 1.]
    recolor = probe.take('leaf_color', 'Foliage', dict(baseline, **{'Leaf Color': alternate_color}))
    recolor_attrs = leaf_color_values(recolor)
    audit.check(code + '.leaf_color_live_uniform', bool(recolor_attrs) and all(
        np.allclose(values, alternate_color, atol=1e-6) for values in recolor_attrs.values()))
    audit.check(code + '.leaf_color_keeps_geometry', geometry(recolor) == geometry(base['Foliage']))
    # Stable host occupancy is measured from realized instance attributes, not
    # inferred from a count or accepted from the builder's registry.
    dense = probe.take('cluster_density.full', 'Foliage Instances', baseline)
    partial = probe.take('cluster_density.partial', 'Foliage Instances',
                         dict(baseline, **{'Cluster Density': .47}))
    empty = probe.take('cluster_density.zero', 'Foliage Instances',
                       dict(baseline, **{'Cluster Density': 0.}), realize=False)
    audit.check(code + '.cluster_density_zero', empty['public']['vertices'] == 0
                and empty['public']['native_instance_count'] == 0)
    audit.check(code + '.cluster_density_subset', bool(ids(partial))
                and ids(partial) < ids(dense) and ids(dense) == expected_hosts,
                {'partial': len(ids(partial)), 'full': len(ids(dense))})
    attr_keys = ('ptg_cluster_length', 'ptg_cluster_width')
    shared = ids(partial)
    stable = True
    for host_id in shared:
        a = np.flatnonzero(dense['attrs']['pt_host_id'] == host_id)
        b = np.flatnonzero(partial['attrs']['pt_host_id'] == host_id)
        if len(a) != len(b) or not np.allclose(dense['co'][a], partial['co'][b], atol=2e-6):
            stable = False
            break
        for key in attr_keys:
            if key in dense['attrs'] and key in partial['attrs']:
                stable &= bool(np.allclose(dense['attrs'][key][a], partial['attrs'][key][b]))
    audit.check(code + '.density_survivors_keep_shape', stable and bool(shared))
    branches = dict(baseline, **{'Branch Density': .5})
    prune_curve = probe.take('branch_density.partial', 'Skeleton Curves', branches)
    prune_hosts = probe.take('branch_density.hosts', 'Hosts', branches)
    audit.check(code + '.branch_density_live_pruning',
                set(axis_points(prune_curve)) < expected_axes)
    audit.check(code + '.branch_density_prunes_hosts', ids(prune_hosts) < expected_hosts)
    connections(audit, code + '.branch_density', prune_curve, prune_hosts,
                recipe=recipe, allow_no_hosts=True)
    trunk_only = probe.take('branch_density.zero', 'Skeleton Curves',
                            dict(baseline, **{'Branch Density': 0.}))
    roots = {int(a['id']) for a in recipe['axes'] if a['parent'] < 0}
    audit.check(code + '.branch_density_zero_keeps_trunk', set(axis_points(trunk_only)) == roots)
    dims = dict(baseline, **{'Height': float(defaults['Height']) * 1.25,
                             'Crown Width': float(defaults['Crown Width']) * .75})
    dim_curve = probe.take('dimensions', 'Skeleton Curves', dims)
    dim_hosts = probe.take('dimensions.hosts', 'Hosts', dims)
    audit.check(code + '.dimensions_change_shape', geometry(dim_curve) != geometry(base['Skeleton Curves']))
    connections(audit, code + '.dimensions', dim_curve, dim_hosts, recipe=recipe)
    base_co, dim_co = base['Skeleton Curves']['co'], dim_curve['co']
    audit.check(code + '.independent_height_width_dimensions', base_co.shape == dim_co.shape
                and np.allclose(dim_co, base_co * [.75, .75, 1.25], atol=1e-5))
    thickness = probe.take('trunk_radius', 'Stems',
                           dict(baseline, **{'Trunk Radius': float(defaults['Trunk Radius']) * 1.5}))
    audit.check(code + '.trunk_radius_changes_surface', geometry(thickness) != geometry(base['Stems'])
                and thickness['public']['vertices'] == base['Stems']['public']['vertices'])
    scaled = probe.take('cluster_scale', 'Foliage Instances',
                        dict(baseline, **{'Cluster Scale': float(defaults['Cluster Scale']) * 1.3}))
    audit.check(code + '.cluster_scale_changes_carriers', geometry(scaled) != geometry(dense)
                and ids(scaled) == ids(dense))
    off = probe.take('smooth_off', 'Foliage', dict(baseline, **{'Smooth Normal': False}))
    audit.check(code + '.smooth_switch_keeps_geometry', geometry(off) == geometry(base['Foliage']))
    normal = base['Foliage']['attrs'].get('Normal')
    audit.check(code + '.proxy_normals_finite_nonzero', normal is not None and len(normal) > 0
                and np.isfinite(normal).all() and np.all(np.linalg.norm(normal, axis=1) > 1e-7))
    off_normal = off['attrs'].get('Normal')
    audit.check(code + '.smooth_switch_changes_normal_payload', normal is not None
                and (off_normal is None or digest(normal) != digest(off_normal)))
    normal_scaled = probe.take('normal_scale', 'Foliage', dict(baseline, **{
        'Normal Scale': float(defaults['Normal Scale']) * 1.35}))
    audit.check(code + '.normal_scale_keeps_geometry',
                geometry(normal_scaled) == geometry(base['Foliage']))
    scale_normal = normal_scaled['attrs'].get('Normal')
    audit.check(code + '.normal_scale_reaches_proxy_vectors', normal is not None
                and scale_normal is not None and digest(normal) != digest(scale_normal))
    hidden = probe.take('foliage_hidden', 'Geometry', dict(baseline, **{'Show Foliage': False}))
    audit.check(code + '.show_foliage_keeps_only_stems', geometry(hidden) == geometry(base['Stems']))
    crossed = probe.take('mode.crossed', 'Foliage', dict(baseline, **{'Foliage Mode': 'Crossed'}))
    audit.check(code + '.carrier_modes_distinct', geometry(crossed) != geometry(base['Foliage']))
    check_mesh(audit, code + '.crossed', crossed, faces=True, uv=True)
    check_normal_frames(audit, code + '.crossed', crossed)
    for debug in DEBUG:
        if debug == 'Shaded':
            continue
        view = probe.take('debug.' + debug, 'Foliage', dict(baseline, **{'Debug View': debug}))
        audit.check(code + '.debug_geometry_stable.' + debug, geometry(view) == geometry(base['Foliage']))
    snapshots.extend(probe.records)
    return {'base': base, 'materials': check_leaf_materials(audit, base['Foliage'], code)}


def check_images(audit, recipes):
    names = set()
    for recipe in recipes.values():
        obj = bpy.data.objects.get(recipe.get('object', ''))
        if not obj:
            continue
        # Only generated PCGP images are in scope; preserved external references
        # remain independently identified sources, not generator deliverables.
        for material in bpy.data.materials:
            if material.name.startswith('PCGP_') and material.node_tree:
                names.update(node.image.name for node in material.node_tree.nodes
                             if node.bl_idname == 'ShaderNodeTexImage' and node.image)
    records, arrays = [], {}
    expected = {item['name']: item for recipe in recipes.values()
                for item in recipe.get('textures', [])}
    audit.check('atlas.generated_images_exist', bool(names))
    audit.check('atlas.images_match_registered_deliverables', set(expected) == names,
                {'registered': sorted(expected), 'shader_images': sorted(names)})
    for name in sorted(names):
        image = bpy.data.images[name]
        packed = image.packed_file
        values = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(values)
        width, height, channels = int(image.size[0]), int(image.size[1]), image.channels
        values = values.reshape((height, width, channels))
        arrays[name] = values
        record = {'name': name, 'size': [width, height], 'channels': channels,
                  'packed': packed is not None,
                  'packed_sha256': hashlib.sha256(bytes(packed.data)).hexdigest() if packed else None,
                  'pixel_sha256': digest(values), 'finite': bool(np.isfinite(values).all()),
                  'colorspace': image.colorspace_settings.name}
        audit.check('atlas.' + name + '.packed_finite', packed is not None
                    and width > 0 and height > 0 and np.isfinite(values).all(), record)
        registered = expected.get(name, {})
        path = (ROOT / registered.get('path', '')).resolve()
        audit.check('atlas.' + name + '.registered_packed_file_identity', path.is_file()
                    and record['packed_sha256'] == registered.get('sha256') == sha(path),
                    {'path': str(path), 'packed_sha256': record['packed_sha256'],
                     'registered_sha256': registered.get('sha256')})
        audit.check('atlas.' + name + '.registered_dimensions',
                    [width, height] == [registered.get('width'), registered.get('height')]
                    and image.colorspace_settings.name == 'Non-Color')
        records.append(record)
    for code, recipe in recipes.items():
        role_names = {item['role']: item['name'] for item in recipe.get('textures', [])}
        mask = arrays.get(role_names.get('mask'))
        normal = arrays.get(role_names.get('normal'))
        metadata = recipe.get('texture_metadata', {})
        if mask is None or normal is None:
            audit.check(code + '.atlas_pair_available', False)
            continue
        alpha = mask[..., 3]
        audit.check(code + '.atlas_mask_normal_alpha_agree', np.array_equal(alpha, normal[..., 3]))
        audit.check(code + '.atlas_opacity_matches_generated_metadata',
                    abs(float(alpha.mean()) - float(metadata.get('opacity_mean', -1))) < 1. / 255.,
                    {'packed_opacity_mean': float(alpha.mean()),
                     'metadata_opacity_mean': metadata.get('opacity_mean')})
        audit.check(code + '.atlas_source_local_normal_contract',
                    'source-object-local' in metadata.get('normal_space', '')
                    and metadata.get('tile_layout') == [2, 2]
                    and len(metadata.get('tiles', [])) == 4)
    return records


def read_png(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = 'Non-Color'
        values = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(values)
        return values.reshape((int(image.size[1]), int(image.size[0]), image.channels))
    finally:
        bpy.data.images.remove(image)


def inspect_leaf_files(audit, prefix, folder):
    metadata_path = folder / 'metadata.json'
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    paths = {role: folder / item['path'] for role, item in metadata['files'].items()}
    for role, path in paths.items():
        audit.check(prefix + '.' + role + '.identity', path.is_file()
                    and sha(path) == metadata['files'][role]['sha256'])
    mask, normal = read_png(paths['mask']), read_png(paths['normal'])
    audit.check(prefix + '.data_shape_finite', mask.shape == normal.shape
                and mask.ndim == 3 and mask.shape[2] == 4
                and np.isfinite(mask).all() and np.isfinite(normal).all())
    alpha = mask[..., 3]
    audit.check(prefix + '.mask_explicit_alpha', alpha.max() > .99
                and alpha.min() == 0 and 0.01 < alpha.mean() < .75,
                {'alpha_mean': float(alpha.mean())})
    audit.check(prefix + '.rgb_is_wood_id', np.array_equal(mask[..., 0], mask[..., 1])
                and np.array_equal(mask[..., 0], mask[..., 2])
                and np.any((alpha > .9) & (mask[..., 0] < .1))
                and np.any((alpha > .9) & (mask[..., 0] > .9)))
    audit.check(prefix + '.normal_opacity_matches', np.array_equal(alpha, normal[..., 3]))
    decoded = normal[..., :3] * 2. - 1.
    covered = alpha > .9
    lengths = np.linalg.norm(decoded[covered], axis=1)
    audit.check(prefix + '.covered_normals_unit_positive_z', len(lengths) > 0
                and np.max(np.abs(lengths - 1.)) < .018
                and np.all(decoded[..., 2][covered] > 0),
                {'normal_length_min': float(lengths.min()),
                 'normal_length_max': float(lengths.max())})
    tile_hashes, tile_occupancy, borders = [], [], []
    pad = int(metadata['padding_pixels'])
    size = int(metadata['tile_size'])
    for tile in metadata['tiles']:
        index = int(tile['index'])
        x, y = index % 2 * size, index // 2 * size
        tile_a = alpha[y:y + size, x:x + size]
        border = np.concatenate((tile_a[:pad, :].ravel(), tile_a[-pad:, :].ravel(),
                                 tile_a[:, :pad].ravel(), tile_a[:, -pad:].ravel()))
        borders.append(float(border.max()))
        tile_hashes.append(digest(tile_a))
        tile_occupancy.append(float(tile_a.mean()))
    audit.check(prefix + '.four_distinct_nonempty_tiles', len(tile_hashes) == 4
                and len(set(tile_hashes)) == 4 and all(value > .01 for value in tile_occupancy),
                tile_occupancy)
    audit.check(prefix + '.transparent_padding', pad >= 4 and max(borders) == 0.,
                {'padding': pad, 'max_alpha_per_tile_border': borders})
    audit.check(prefix + '.runtime_albedo_contract', metadata.get('leaf_albedo', '')
                .startswith('runtime constant'))
    audit.check(prefix + '.source_normal_space_recorded',
                'source-object-local' in metadata.get('normal_space', ''))
    return {'folder': str(folder.relative_to(ROOT)), 'metadata_sha256': sha(metadata_path),
            'mask_sha256': sha(paths['mask']), 'normal_sha256': sha(paths['normal']),
            'opacity_mean': float(alpha.mean()), 'tile_opacity': tile_occupancy,
            'parameters': metadata['parameters'], 'seed': metadata['seed']}


def probe_leaf_cli(audit, report, reuse_dir=None):
    """Exercise the public CLI without importing the generator implementation.

    Small, fresh 256px artifacts are retained as inspectable evidence.  The
    default candidate remains packed and is not re-authored by this reader.
    """
    source = SCRIPT.parent / 'leaf_texture_generator.py'
    binary_dir = Path(bpy.app.binary_path).resolve().parent
    python = binary_dir / (str(bpy.app.version[0]) + '.' + str(bpy.app.version[1])) \
        / 'python/bin/python.exe'
    if not python.is_file():
        raise FileNotFoundError('Bundled Blender Python not found: ' + str(python))
    boundary = ROOT / 'Data/261018-PCG-Plants/generated-textures/qa'
    output_root = reuse_dir.resolve() if reuse_dir else boundary / report.stem
    if not output_root.is_relative_to(boundary):
        raise ValueError('Leaf CLI evidence must stay under generated-textures/qa/')
    if output_root.exists() and reuse_dir is None:
        raise FileExistsError('Leaf QA output root exists; choose a new report name')
    records = {}
    generator_sha = sha(source)
    for kind in ('oak', 'spruce'):
        runs = {}
        for label, seed in (('base', 7), ('repeat', 7), ('seed', 19), ('width', 7)):
            leaf_width = runs['base']['parameters']['leaf_width'] * .65 if label == 'width' else None
            folder = output_root / (kind + '-' + label)
            command = [str(python), '-X', 'utf8', str(source), '--kind', kind,
                       '--seed', str(seed), '--resolution', '256', '--output', str(folder)]
            if leaf_width is not None:
                command.extend(('--leaf-width', str(leaf_width)))
            if reuse_dir is None:
                result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                        errors='replace', timeout=120, check=False)
                if result.returncode:
                    raise RuntimeError('Leaf CLI failed: ' + result.stdout[-2000:] + result.stderr[-2000:])
            runs[label] = inspect_leaf_files(audit, 'leaf_cli.' + kind + '.' + label, folder)
            metadata = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))
            audit.check('leaf_cli.' + kind + '.' + label + '.implementation_identity',
                        metadata.get('source_sha256') == generator_sha)
            audit.check('leaf_cli.' + kind + '.' + label + '.requested_arguments',
                        metadata['kind'] == kind and metadata['seed'] == seed
                        and metadata['resolution'] == 256 and (leaf_width is None or
                            abs(metadata['parameters']['leaf_width'] - leaf_width) < 1e-10))
        audit.check('leaf_cli.' + kind + '.seed_repeatable',
                    runs['base']['mask_sha256'] == runs['repeat']['mask_sha256']
                    and runs['base']['normal_sha256'] == runs['repeat']['normal_sha256'])
        audit.check('leaf_cli.' + kind + '.seed_changes_pattern',
                    runs['base']['mask_sha256'] != runs['seed']['mask_sha256'])
        audit.check('leaf_cli.' + kind + '.width_parameter_changes_contour',
                    runs['width']['mask_sha256'] != runs['base']['mask_sha256']
                    and runs['width']['opacity_mean'] < runs['base']['opacity_mean'],
                    {'base_coverage': runs['base']['opacity_mean'],
                     'narrow_coverage': runs['width']['opacity_mean']})
        records[kind] = runs
    audit.check('leaf_cli.source_unchanged', sha(source) == generator_sha)
    return {'generator': str(source.relative_to(ROOT)), 'generator_sha256': generator_sha,
            'resolution': 256, 'artifact_root': str(output_root.relative_to(ROOT)),
            'execution': 'reinspected prior CLI artifacts' if reuse_dir else 'fresh public CLI subprocesses',
            'runs': records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--skip-leaf-cli', action='store_true',
                        help='Narrow diagnosis only; a complete report requires CLI probes')
    parser.add_argument('--leaf-probe-dir', type=Path,
                        help='Reinspect identified prior CLI artifacts instead of regenerating them')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report = args.report.resolve()
    if not report.is_relative_to(ROOT / 'Data/261018-PCG-Plants/reports') or report.exists():
        raise ValueError('Report must be a NEW path under plant reports/')
    candidate = Path(bpy.data.filepath).resolve()
    if not candidate.is_file():
        raise ValueError('Open a saved candidate before running the reader')
    candidate_sha = sha(candidate)
    started = time.perf_counter()
    audit, snapshots, errors = Audit(), [], []
    registry, results, images, leaf_probes = None, {}, [], None
    audit.check('candidate.saved_scene', OPENING_SCENE == 'PCGP_Trees', OPENING_SCENE)
    audit.check('reader.autoexec_disabled', not bpy.context.preferences.filepaths.use_scripts_auto_execute)
    try:
        text = bpy.data.texts.get('PCGP_Registry.json')
        if text is None:
            raise ValueError('Missing PCGP_Registry.json')
        registry = json.loads(text.as_string())
        for name, operation in (
            ('registry', lambda: check_registry(audit, registry)),
            ('smooth_normal', lambda: check_personal_normal(audit, registry)),
        ):
            try:
                operation()
            except Exception:
                errors.append({'operation': name, 'traceback': traceback.format_exc()})
                audit.check(name + '.reader_completed', False, errors[-1])
        for code, recipe in registry.get('recipes', {}).items():
            try:
                results[code] = validate_recipe(audit, code, recipe, snapshots)
            except Exception:
                errors.append({'operation': code, 'traceback': traceback.format_exc()})
                audit.check(code + '.reader_completed', False, errors[-1])
        images = check_images(audit, registry.get('recipes', {}))
        if not args.skip_leaf_cli:
            try:
                leaf_probes = probe_leaf_cli(audit, report, args.leaf_probe_dir)
            except Exception:
                errors.append({'operation': 'leaf_cli', 'traceback': traceback.format_exc()})
                audit.check('leaf_cli.reader_completed', False, errors[-1])
    except Exception:
        errors.append({'operation': 'main', 'traceback': traceback.format_exc()})
        audit.check('reader.completed', False, errors[-1])
    audit.check('candidate.bytes_unchanged', sha(candidate) == candidate_sha)
    failures = [c for c in audit.checks if not c['passed']]
    payload = {
        'schema': 'pcg-plants.generators-validation.v1',
        'candidate': str(candidate), 'candidate_sha256': candidate_sha,
        'reader': str(SCRIPT), 'reader_sha256': sha(SCRIPT),
        'blender': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode(),
        'opened_scene': OPENING_SCENE, 'source_saved': False,
        'registry_schema': registry.get('schema') if registry else None,
        'passed': not failures and not errors,
        'summary': {'checks': len(audit.checks), 'passed': len(audit.checks) - len(failures),
                    'failed': len(failures), 'snapshots': len(snapshots),
                    'seconds': time.perf_counter() - started},
        'scope': {'species': list(results), 'age_parameters': False,
                  'finite_parameter_samples_only': True,
                  'native_instance_port_required': True,
                  'final_foliage_realized_at_personal_normal_boundary': True,
                  'game_engine_export_approved': False, 'visual_approval': False,
                  'performance_measurement': False,
                  'leaf_cli_seed_and_parameter_probes': not args.skip_leaf_cli,
                  'complete_generator_scope': not args.skip_leaf_cli},
        'failures': failures, 'errors': errors, 'checks': audit.checks,
        'atlas_images': images, 'snapshots': snapshots,
        'leaf_generator_probes': leaf_probes,
        'materials': {code: result['materials'] for code, result in results.items()},
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    # Serialize completely before exclusively opening the durable result, so
    # a reader serialization error cannot leave a plausible partial report.
    encoded = json.dumps(payload, ensure_ascii=False, indent=2,
                         default=lambda value: value.item() if isinstance(value, np.generic)
                         else (_ for _ in ()).throw(TypeError(type(value).__name__)))
    with report.open('x', encoding='utf-8') as stream:
        stream.write(encoded)
    print(json.dumps({'report': str(report), 'passed': payload['passed'],
                      'summary': payload['summary']}, ensure_ascii=True), flush=True)
    if not payload['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
