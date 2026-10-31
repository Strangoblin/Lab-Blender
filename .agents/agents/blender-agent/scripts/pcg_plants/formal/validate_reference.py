"""Fresh, independent evidence for original-reference foliage in the formal file.

Read the protected reference meshes and packed images directly, then inspect the
saved candidate in a fresh background process. No builder/extractor imports,
blend saves, handlers, UI state, or historical pass rates are used as evidence.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True
from qa_helpers import parameters, plain, sha, update

BASE = ROOT / 'Data/261018-PCG-Plants'
SOURCES = BASE / 'sources/formal-integration-20261025'
REFERENCE = SOURCES / 'reference-foliage.blend'
CROWNS = SOURCES / 'accepted-crown-data.blend'
REFERENCE_SHA = '3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb'
KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')
GROUP_COUNTS = dict(zip(KEYS, (472, 226, 702, 498)))


def array(collection, field, width=1, dtype=np.float64):
    result = np.empty(len(collection) * width, dtype=dtype)
    collection.foreach_get(field, result)
    return result.reshape((-1, width)) if width != 1 else result


def capture(mesh):
    result = {'co': array(mesh.vertices, 'co', 3),
              'edges': array(mesh.edges, 'vertices', 2, np.int32),
              'loop_vertex': array(mesh.loops, 'vertex_index', dtype=np.int32),
              'poly_start': array(mesh.polygons, 'loop_start', dtype=np.int32),
              'poly_count': array(mesh.polygons, 'loop_total', dtype=np.int32),
              'material_indices': array(mesh.polygons, 'material_index', dtype=np.int32),
              'uv': {layer.name: array(layer.data, 'uv', 2) for layer in mesh.uv_layers},
              'render_uv': [layer.name for layer in mesh.uv_layers if layer.active_render],
              'attrs': {}, 'domains': {}}
    # Include the original named proxy vector even if its name is hidden.
    selected = {'法线', '.法线', 'pcgp_source_vertex', 'pcgp_source_polygon',
                'pcgp_source_loop', 'pcgp_source_normal', 'pcgp_prototype_normal',
                'pcgp_prototype_index', 'pcgp_leaf_normal', 'pcgp_leaf_color'}
    for attr in mesh.attributes:
        if attr.name not in selected:
            continue
        definition = {'FLOAT_VECTOR': ('vector', 3, np.float64),
                      'FLOAT_COLOR': ('color', 4, np.float64),
                      'INT': ('value', 1, np.int32), 'FLOAT': ('value', 1, np.float64)}.get(attr.data_type)
        if definition is not None:
            field, width, dtype = definition
            result['attrs'][attr.name] = array(attr.data, field, width, dtype)
            result['domains'][attr.name] = attr.domain
    return result


def evaluated_mesh(obj):
    update(obj)
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    if mesh is None:
        raise ValueError('No actual evaluated mesh: ' + obj.name)
    try:
        return capture(mesh)
    finally:
        evaluated.to_mesh_clear()


def attr(record, name, domain):
    if record['domains'].get(name) != domain:
        raise ValueError('Missing ' + domain + ' attribute ' + name)
    return record['attrs'][name]


def transform(points, matrix):
    full = np.asarray(matrix, dtype=float)
    return points @ full[:3, :3].T + full[:3, 3]


def unit(values):
    length = np.linalg.norm(values, axis=1)
    if not np.isfinite(values).all() or np.any(length <= 1e-12):
        raise ValueError('Finite nonzero source/consumed normal vectors required')
    return values / length[:, None]


def error(a, b):
    if a.shape != b.shape:
        return float('inf')
    return float(np.max(np.abs(a - b))) if a.size else 0.


def image_record(image):
    width, height = image.size
    rgba = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(rgba)
    blue = rgba.reshape((-1, 4))[:, 2].copy()
    packed = image.packed_file
    return {'name': image.name, 'size': [width, height],
            'colorspace': image.colorspace_settings.name,
            'B_pixels_sha256': hashlib.sha256(blue.tobytes()).hexdigest(),
            'B_range': [float(blue.min()), float(blue.max())] if len(blue) else None,
            'packed_sha256': hashlib.sha256(bytes(packed.data)).hexdigest() if packed else None}


def image_nodes(tree, visited=None):
    visited = set() if visited is None else visited
    if tree.as_pointer() in visited:
        return []
    visited.add(tree.as_pointer())
    found = []
    for node in tree.nodes:
        if node.type == 'TEX_IMAGE' and node.image:
            found.append(node)
        if node.type == 'GROUP' and node.node_tree:
            found.extend(image_nodes(node.node_tree, visited))
    return found


def source_groups(source, uv_name):
    """Independent edge components, then matching boundary-position/UV unions."""
    count = len(source['co'])
    parent = list(range(count))

    def find(table, value):
        while table[value] != value:
            table[value] = table[table[value]]
            value = table[value]
        return value

    def merge(table, a, b):
        ra, rb = find(table, int(a)), find(table, int(b))
        if ra != rb:
            table[max(ra, rb)] = min(ra, rb)

    for a, b in source['edges']:
        merge(parent, a, b)
    component_vertices = defaultdict(list)
    for index in range(count):
        component_vertices[find(parent, index)].append(index)
    components = sorted(component_vertices.values(), key=lambda indices: indices[0])
    vertex_component = {}
    for index, vertices in enumerate(components):
        for vertex in vertices:
            vertex_component[vertex] = index
    boundaries, face_rows = Counter(), []
    for start, size in zip(source['poly_start'], source['poly_count']):
        loops = list(range(int(start), int(start + size)))
        vertices = source['loop_vertex'][loops].tolist()
        component = vertex_component[vertices[0]]
        if any(vertex_component[v] != component for v in vertices):
            raise ValueError('Source polygon crosses independent edge components')
        face_rows.append((component, vertices, loops))
        for a, b in zip(vertices, vertices[1:] + vertices[:1]):
            boundaries[(component, *sorted((a, b)))] += 1
    group_parent, seen = list(range(len(components))), {}
    uv = source['uv'][uv_name]
    for component, vertices, loops in face_rows:
        for index, (a, b) in enumerate(zip(vertices, vertices[1:] + vertices[:1])):
            if boundaries[(component, *sorted((a, b)))] != 1:
                continue
            endpoint_a = (tuple(round(float(v), 6) for v in source['co'][a]), tuple(uv[loops[index]]))
            endpoint_b = (tuple(round(float(v), 6) for v in source['co'][b]), tuple(uv[loops[(index + 1) % len(loops)]]))
            token = tuple(sorted((endpoint_a, endpoint_b)))
            if token in seen:
                merge(group_parent, component, seen[token])
            else:
                seen[token] = component
    groups = defaultdict(list)
    for index, vertices in enumerate(components):
        groups[find(group_parent, index)].extend(vertices)
    return [sorted(vertices) for _, vertices in sorted(groups.items())]


def source_records():
    with bpy.data.libraries.load(str(CROWNS), link=False) as (available, loaded):
        if 'PGR_Registry.json' not in available.texts:
            raise ValueError('Protected crown data lacks its saved registry')
        loaded.texts = ['PGR_Registry.json']
    recipes = json.loads(loaded.texts[0].as_string())['recipes']
    bpy.ops.wm.open_mainfile(filepath=str(REFERENCE), use_scripts=False)
    registry = json.loads(bpy.data.texts['PCGR_Registry.json'].as_string())
    rows = {row['key']: row for row in registry['assets']}
    records = {}
    for key in KEYS:
        row = rows[key]
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        obj = bpy.data.objects[row['foliage']]
        update(obj)
        record = capture(obj.data)
        normal_name = next((name for name in ('法线', '.法线') if name in record['attrs']), None)
        if normal_name is None or record['domains'][normal_name] != 'POINT':
            raise ValueError('Reference requires the original POINT proxy normal: ' + key)
        image_name = row['atlas']['name']
        textures = [node for mat in obj.data.materials if mat and mat.use_nodes
                    for node in image_nodes(mat.node_tree)
                    if node.image.name == image_name or node.image.name.split('.')[0] == image_name.split('.')[0]]
        if not textures:
            raise ValueError('Cannot identify actual reference atlas for ' + key)
        images = {image_record(node.image)['B_pixels_sha256']: node.image for node in textures}
        if len(images) != 1:
            raise ValueError('Ambiguous reference atlas pixels for ' + key)
        image = next(iter(images.values()))
        groups = source_groups(record, 'uv_0')
        records[key] = {'mesh': record, 'normal_name': normal_name,
                        'image': image_record(image), 'groups': groups,
                        'leaf_to_local': recipes[key]['source_leaf_to_local'],
                        'source_object': obj.name,
                        'source_object_matrix': [list(row) for row in obj.matrix_world]}
    return records


def packed_object(row, modifier):
    found = []
    if row.get('prototype_object'):
        found.append(bpy.data.objects[row['prototype_object']])
    for value in parameters(modifier).values():
        if isinstance(value, bpy.types.Object):
            found.append(value)
        elif isinstance(value, bpy.types.Collection):
            found.extend(value.all_objects)
    candidates = {obj.as_pointer(): obj for obj in found
                  if obj.type == 'MESH' and 'pcgp_source_vertex' in obj.data.attributes
                  and 'pcgp_prototype_index' in obj.data.attributes}
    if len(candidates) != 1:
        raise ValueError('One packed, source-indexed original prototype mesh required')
    return next(iter(candidates.values()))


def reaches(start, target):
    pending, visited = [start], set()
    while pending:
        port = pending.pop()
        if port.as_pointer() in visited:
            continue
        visited.add(port.as_pointer())
        for link in port.links:
            if link.to_socket == target:
                return True
            pending.extend(link.to_node.outputs)
    return False


def material_paths(material):
    if material is None or not material.use_nodes:
        raise ValueError('A saved material with nodes is required')
    tree = material.node_tree
    outputs = [n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output]
    groups = [n for n in tree.nodes if n.type == 'GROUP' and n.node_tree
              and n.node_tree.name.startswith('PCGP_LeafShader')]
    mask_paths, normal_paths, color_paths = [], [], []
    for group in groups:
        if not all(name in group.inputs for name in ('Mask', 'Normal', 'Color')):
            continue
        if not any(reaches(port, out.inputs['Surface']) for port in group.outputs for out in outputs):
            continue
        inner_inputs = [n for n in group.node_tree.nodes if n.type == 'GROUP_INPUT']
        inner_outputs = [n for n in group.node_tree.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output]
        for role in ('Mask', 'Normal', 'Color'):
            if not any(role in inp.outputs and 'Shader' in out.inputs
                       and reaches(inp.outputs[role], out.inputs['Shader'])
                       for inp in inner_inputs for out in inner_outputs):
                raise ValueError('Shared shader does not consume ' + role)
        for split in [n for n in tree.nodes if n.bl_idname == 'ShaderNodeSeparateColor' and n.mode == 'RGB']:
            if not reaches(split.outputs['Blue'], group.inputs['Mask']):
                continue
            for tex in [n for n in tree.nodes if n.type == 'TEX_IMAGE' and n.image]:
                if not any(link.from_socket == tex.outputs['Color'] for link in split.inputs['Color'].links):
                    continue
                uv = [link.from_node for link in tex.inputs['Vector'].links
                      if link.from_node.bl_idname == 'ShaderNodeUVMap' and link.from_node.uv_map == 'uv_0']
                if uv:
                    mask_paths.append({'uv': uv[0].name, 'image_node': tex.name,
                                       'interpolation': tex.interpolation, 'extension': tex.extension,
                                       'separate': split.name, 'shader': group.name,
                                       'image': image_record(tex.image)})
        for node in [n for n in tree.nodes if n.bl_idname == 'ShaderNodeAttribute']:
            if node.attribute_name == 'pcgp_leaf_color' and reaches(node.outputs['Color'], group.inputs['Color']):
                color_paths.append((node.name, group.name))
            if node.attribute_name != 'pcgp_leaf_normal':
                continue
            for normal in [n for n in tree.nodes if n.bl_idname == 'ShaderNodeVectorTransform'
                           and n.vector_type == 'NORMAL' and n.convert_from == 'OBJECT' and n.convert_to == 'WORLD']:
                if reaches(node.outputs['Vector'], normal.inputs['Vector']) and reaches(normal.outputs['Vector'], group.inputs['Normal']):
                    normal_paths.append((node.name, normal.name, group.name))
    return {'mask': mask_paths, 'normal': normal_paths, 'uniform_color': color_paths}


def coverage_and_topology(key, label, observed, source, check):
    """Return source IDs after checking a bijection on every mesh domain."""
    ids = {}
    for name, domain, size in (('pcgp_source_vertex', 'POINT', len(source['co'])),
                               ('pcgp_source_polygon', 'FACE', len(source['poly_start'])),
                               ('pcgp_source_loop', 'CORNER', len(source['loop_vertex']))):
        values = attr(observed, name, domain)
        valid = len(values) == size and np.array_equal(np.sort(values), np.arange(size))
        check(key + '.' + label + '.' + name + '_bijection', valid,
              {'source_count': size, 'actual_count': len(values), 'unique_count': len(np.unique(values))})
        if not valid:
            raise ValueError('Cannot map non-bijective source IDs: ' + key + '.' + label + '.' + name)
        ids[name] = values
    vi, pi, li = (ids[name] for name in ('pcgp_source_vertex', 'pcgp_source_polygon', 'pcgp_source_loop'))
    winding, loop_order = True, True
    for actual_poly, source_poly in enumerate(pi):
        a, n = int(observed['poly_start'][actual_poly]), int(observed['poly_count'][actual_poly])
        b, m = int(source['poly_start'][source_poly]), int(source['poly_count'][source_poly])
        winding &= n == m and np.array_equal(vi[observed['loop_vertex'][a:a + n]], source['loop_vertex'][b:b + m])
        loop_order &= n == m and np.array_equal(li[a:a + n], np.arange(b, b + m))
    check(key + '.' + label + '.complete_face_vertex_order_and_winding', winding)
    check(key + '.' + label + '.source_loop_face_order', loop_order)
    check(key + '.' + label + '.all_uv_layers_preserved', set(observed['uv']) == set(source['uv']),
          {'source': sorted(source['uv']), 'actual': sorted(observed['uv'])})
    for name, values in source['uv'].items():
        delta = error(observed['uv'][name], values[li]) if name in observed['uv'] else float('inf')
        check(key + '.' + label + '.uv.' + name, delta <= 1e-7, {'maximum_uv_error': delta})
    check(key + '.' + label + '.render_uv_0_preserved', observed['render_uv'] == source['render_uv'] == ['uv_0'],
          {'source': source['render_uv'], 'actual': observed['render_uv']})
    return ids


def validate_asset(key, row, reference, check):
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    foliage = bpy.data.objects[row['foliage_object']]
    fm = foliage.modifiers[row['foliage_modifier']]
    values = parameters(fm)
    check(key + '.saved_default_parameters', values.get('Foliage Strength') == 0.
          and values.get('Density') == 1. and values.get('Scale') == 1.
          and values.get('Smooth Normal') is False and values.get('Debug View') == 0,
          {name: values.get(name) for name in ('Foliage Strength', 'Density', 'Scale', 'Smooth Normal', 'Debug View')})
    packed = packed_object(row, fm)
    source, normal_name = reference['mesh'], reference['normal_name']
    packed_record, output = capture(packed.data), evaluated_mesh(foliage)
    source_frame = np.asarray(reference['leaf_to_local'], dtype=float)
    local = transform(source['co'], source_frame)
    raw_normal = attr(source, normal_name, 'POINT')
    prototype_normal = raw_normal @ np.linalg.inv(source_frame[:3, :3])
    check(key + '.source_independent_group_count', len(reference['groups']) == GROUP_COUNTS[key],
          {'derived_from_source': len(reference['groups']), 'expected': GROUP_COUNTS[key]})
    packed_ids = coverage_and_topology(key, 'packed', packed_record, source, check)
    output_ids = coverage_and_topology(key, 'output', output, source, check)
    packed_vi, output_vi = packed_ids['pcgp_source_vertex'], output_ids['pcgp_source_vertex']
    prototype_ids = attr(packed_record, 'pcgp_prototype_index', 'POINT')
    unique = np.unique(prototype_ids)
    groups = [packed_vi[prototype_ids == identity].tolist() for identity in unique]
    same_groups = {tuple(sorted(vertices)) for vertices in groups} == {tuple(vertices) for vertices in reference['groups']}
    check(key + '.packed_original_group_partition', same_groups
          and np.array_equal(unique, np.arange(GROUP_COUNTS[key])),
          {'actual_prototypes': len(unique), 'expected_prototypes': GROUP_COUNTS[key]})
    expected_packed = local[packed_vi].copy()
    for identity in unique:
        mask = prototype_ids == identity
        expected_packed[mask] -= local[packed_vi[mask]].mean(axis=0)
    delta = error(packed_record['co'], expected_packed)
    check(key + '.packed_group_pivot_centering', delta <= 5e-5, {'maximum_position_error': delta})
    curve = values.get('Curve')
    if not isinstance(curve, bpy.types.Object) or curve.type != 'CURVE':
        raise ValueError('Actual Foliage Curve reference required')
    expected_world = transform(local[output_vi], curve.matrix_world)
    actual_world = transform(output['co'], foliage.matrix_world)
    delta = error(actual_world, expected_world)
    check(key + '.output_original_reference_positions', delta <= 5e-5, {'maximum_world_position_error': delta})
    for label, record, vi in (('packed', packed_record, packed_vi), ('output', output, output_vi)):
        for name in ('pcgp_source_normal', normal_name):
            delta = error(attr(record, name, 'POINT'), raw_normal[vi])
            check(key + '.' + label + '.raw_proxy_normal.' + name, delta <= 1e-7,
                  {'maximum_component_error': delta, 'source_magnitude_range': [float(np.linalg.norm(raw_normal, axis=1).min()), float(np.linalg.norm(raw_normal, axis=1).max())]})
        delta = error(attr(record, 'pcgp_prototype_normal', 'POINT'), prototype_normal[vi])
        check(key + '.' + label + '.unnormalized_prototype_normal_inverse_transpose', delta <= 1e-6,
              {'maximum_component_error': delta})
    consumed = attr(output, 'pcgp_leaf_normal', 'POINT')
    world_normal = unit(consumed @ np.linalg.inv(np.asarray(foliage.matrix_world, dtype=float)[:3, :3]))
    expected_normal = unit(prototype_normal[output_vi] @ np.linalg.inv(np.asarray(curve.matrix_world, dtype=float)[:3, :3]))
    delta = error(world_normal, expected_normal)
    check(key + '.output_consumes_transformed_source_proxy_normal', delta <= 5e-5,
          {'maximum_world_normal_component_error': delta})
    colors = attr(output, 'pcgp_leaf_color', 'POINT')
    color_error = error(colors, np.broadcast_to(np.asarray(values['Leaf Color']), colors.shape))
    check(key + '.output_uniform_user_leaf_color', color_error <= 1e-6, {'maximum_color_error': color_error})
    paths = material_paths(values.get('Material'))
    check(key + '.material_uses_source_B_not_image_alpha', bool(paths['mask']), paths['mask'])
    check(key + '.material_consumes_proxy_normal', bool(paths['normal']), paths['normal'])
    check(key + '.material_consumes_uniform_leaf_color', bool(paths['uniform_color']), paths['uniform_color'])
    for index, path in enumerate(paths['mask']):
        image, original_image = path['image'], reference['image']
        for field in ('size', 'colorspace', 'B_pixels_sha256', 'packed_sha256'):
            check(key + '.material.mask%s.' % index + field,
                  image[field] == original_image[field] and (image[field] is not None),
                  {'source': original_image[field], 'actual': image[field]})
    return {'source_object': reference['source_object'], 'prototype_object': packed.name,
            'source_vertices': len(source['co']), 'source_faces': len(source['poly_start']),
            'source_loops': len(source['loop_vertex']), 'source_groups': len(reference['groups']),
            'actual_vertices': len(output['co']), 'actual_faces': len(output['poly_start']),
            'leaf_to_local': reference['leaf_to_local'], 'source_image': reference['image'],
            'material_paths': paths}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    candidate, report = Path(args.candidate).resolve(), Path(args.report).resolve()
    if not bpy.app.background or not candidate.is_file() or not REFERENCE.is_file() or not CROWNS.is_file():
        raise ValueError('Saved candidate and frozen references in background required')
    if report.exists() or not report.is_relative_to(BASE / 'reports'):
        raise ValueError('Fresh report under plant reports required')
    identities = {str(path): sha(path) for path in (candidate, REFERENCE, CROWNS)}
    checks, records = [], {}

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=plain), flush=True)

    try:
        check('protected_reference_identity', identities[str(REFERENCE)] == REFERENCE_SHA)
        sources = source_records()
        bpy.ops.wm.open_mainfile(filepath=str(candidate), use_scripts=False)
        saved = json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string())
        for key in KEYS:
            try:
                records[key] = validate_asset(key, saved['recipes'][key], sources[key], check)
                print('REFERENCE', key, 'complete', flush=True)
            except Exception:
                check(key + '.reference_validation_completed', False, traceback.format_exc())
    except Exception:
        check('reference_validation_completed', False, traceback.format_exc())
    for path, identity in identities.items():
        check('disk_unchanged.' + Path(path).name, sha(Path(path)) == identity)
    result = {'schema': 'pcgp-original-reference-independent-qa.v1',
              'candidate': str(candidate), 'candidate_sha256': identities[str(candidate)],
              'reader_sha256': sha(HERE), 'helper_sha256': sha(HERE.parent / 'qa_helpers.py'),
              'inputs': identities, 'checks': checks, 'records': records,
              'passed': sum(row['passed'] for row in checks), 'total': len(checks),
              'failed': [row for row in checks if not row['passed']],
              'scope': 'Fresh direct source mesh, groups, topology, all UVs, raw proxy normals, actual output and consumed packed B atlas; no blend saves'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, default=plain)
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Independent original-reference foliage checks failed')


if __name__ == '__main__':
    main()
