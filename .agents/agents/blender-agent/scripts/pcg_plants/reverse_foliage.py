"""Extract a component/prototype contract from read-only foliage reference meshes.

Connected components are defined by mesh edges, never by spatial welding.  A
prototype is shared only after topology, face-loop UVs and a numeric affine-fit
check agree.  The resulting first-stage template preserves measured placement;
it does not claim to infer botanical branching or a new stochastic distribution.

``matrix`` records are row-major 4 x 4 local-to-source transforms.  Source vertex
and polygon indices remain in each instance for independent reconstruction QA.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys


def connected_components(vertex_count, faces, edges=None):
    """Return components without welding coincident positions or UV seams."""
    adjacency = [[] for _ in range(vertex_count)]
    source_edges = edges if edges is not None else (
        (a, b) for face in faces for a, b in zip(face, face[1:] + face[:1]))
    for a, b in source_edges:
        adjacency[a].append(b)
        adjacency[b].append(a)
    visited, components = set(), []
    for start in range(vertex_count):
        if start in visited:
            continue
        visited.add(start)
        stack, component = [start], []
        while stack:
            vertex = stack.pop()
            component.append(vertex)
            for neighbor in adjacency[vertex]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)
        components.append(sorted(component))
    return components


def _quantize(values, precision=6):
    return tuple(float(value) if precision is None else round(float(value), precision)
                 for value in values)


def _uv_faces(faces, uv_per_loop):
    if uv_per_loop is None:
        return None
    # The contract accepts face-nested UV pairs or one sequential loop list.
    if len(uv_per_loop) == len(faces) and all(
            len(uv_face) == len(face) and (not uv_face or isinstance(uv_face[0], (list, tuple)))
            for face, uv_face in zip(faces, uv_per_loop)):
        return [[list(uv) for uv in uv_face] for uv_face in uv_per_loop]
    if len(uv_per_loop) != sum(map(len, faces)):
        raise ValueError('uv_per_loop must match the exact polygon loop count')
    result, offset = [], 0
    for face in faces:
        result.append([list(uv) for uv in uv_per_loop[offset:offset + len(face)]])
        offset += len(face)
    return result


def _frame(points, np):
    """Stable right-handed component frame; local +Y follows first long edge."""
    center = points.mean(axis=0)
    centered = points - center
    _, singular, right = np.linalg.svd(centered, full_matrices=True)
    # PCA axes orient ambiguous on near-symmetry; sign from source vertex order
    # makes the template deterministic rather than meaningful as branch growth.
    y = right[0]
    for value in centered @ y:
        if abs(value) > 1e-9:
            if value > 0:
                y = -y
            break
    z = right[2]
    for value in centered @ z:
        if abs(value) > 1e-9:
            if value > 0:
                z = -z
            break
    x = np.cross(y, z)
    x /= max(np.linalg.norm(x), 1e-30)
    z = np.cross(x, y)
    rotation = np.column_stack((x, y, z))
    return center, rotation, centered @ rotation, singular


def _fit(prototype_points, source_points, np, tolerance):
    """Fit an invertible 3D affine matrix; planar cards retain a normal axis."""
    x = np.asarray(prototype_points, dtype=float)
    y = np.asarray(source_points, dtype=float)
    x_center, y_center = x.mean(axis=0), y.mean(axis=0)
    a, b = x - x_center, y - y_center
    linear_t, _, rank, singular = np.linalg.lstsq(a, b, rcond=1e-10)
    if rank < 2:
        return None
    if rank == 2:
        # Least squares leaves the prototype's normal null direction zero.
        # Complete it using the image tangent frame at geometric-mean scale.
        _, _, vx = np.linalg.svd(a, full_matrices=True)
        _, _, vy = np.linalg.svd(b, full_matrices=True)
        source_normal = vx[2]
        target_normal = vy[2]
        basis_x = vx[:2]
        target_tangents = basis_x @ linear_t
        target_cross = np.cross(target_tangents[0], target_tangents[1])
        if np.dot(target_cross, target_normal) < 0:
            target_normal = -target_normal
        scale = max(np.linalg.norm(target_cross), 1e-20) ** .5
        linear_t += np.outer(source_normal, target_normal * scale)
    error = np.linalg.norm(a @ linear_t - b, axis=1)
    max_error = float(error.max())
    if max_error > tolerance or abs(float(np.linalg.det(linear_t))) < 1e-12:
        return None
    linear = linear_t.T
    translation = y_center - linear @ x_center
    matrix = np.eye(4)
    matrix[:3, :3], matrix[:3, 3] = linear, translation
    axis_lengths = np.linalg.norm(linear, axis=0)
    gram = (linear / axis_lengths).T @ (linear / axis_lengths)
    shear = float(np.max(np.abs(gram - np.eye(3))))
    return matrix, max_error, shear


def extract_foliage(vertices, faces, uv_per_loop=None, point_attributes=None,
                    corner_attributes=None, edges=None, material_indices=None,
                    tolerance=2e-5, uv_precision=None):
    """Produce measured prototypes, placement instances, provenance and metrics.

    ``vertices`` are already in the desired generator object space. Optional
    attributes are kept as source-indexed arrays for exact inspection. Shared
    prototypes do not pretend that each component's proxy normal is identical.
    Affine transforms may include shear; ``transform_shear`` makes that explicit.
    """
    import numpy as np

    positions = np.asarray(vertices, dtype=float)
    if positions.shape != (len(vertices), 3) or not np.isfinite(positions).all():
        raise ValueError('vertices must be finite Nx3 positions')
    face_uvs = _uv_faces(faces, uv_per_loop)
    components = connected_components(len(vertices), faces, edges)
    vertex_component = {}
    for component_index, component in enumerate(components):
        for vertex in component:
            vertex_component[vertex] = component_index
    component_faces = [[] for _ in components]
    for face_index, face in enumerate(faces):
        indexes = {vertex_component[vertex] for vertex in face}
        if len(indexes) != 1:
            raise ValueError('A polygon crosses explicitly disconnected edges')
        component_faces[indexes.pop()].append(face_index)
    prototypes, instances, buckets = [], [], defaultdict(list)
    families, family_instances, family_buckets = [], [], {}
    loop_starts, offset = [], 0
    for face in faces:
        loop_starts.append(offset)
        offset += len(face)
    max_error = 0.
    for component_index, source_indices in enumerate(components):
        polygon_indices = component_faces[component_index]
        remap = {vertex: index for index, vertex in enumerate(source_indices)}
        local_faces = [[remap[vertex] for vertex in faces[index]] for index in polygon_indices]
        local_uvs = [face_uvs[index] for index in polygon_indices] if face_uvs is not None else None
        local_materials = [int(material_indices[index]) for index in polygon_indices] if material_indices is not None else [0] * len(local_faces)
        topology_key = tuple(tuple(face) for face in local_faces)
        uv_key = tuple(tuple(_quantize(uv, uv_precision) for uv in uv_face) for uv_face in local_uvs) if local_uvs is not None else None
        key = len(source_indices), topology_key, uv_key, tuple(local_materials)
        points = positions[source_indices]
        # A UV/topology family is a reusable construction template. Distinct
        # hand-shaped cards remain explicit measured deformation, rather than
        # inventing hundreds of one-use "generative prototypes".
        family_index = family_buckets.get(key)
        if family_index is None:
            family_center, family_rotation, family_local, _ = _frame(points, np)
            if len(source_indices) < 3:
                family_rotation = np.eye(3)
                family_local = points - family_center
            family_index = len(families)
            family_buckets[key] = family_index
            families.append({'family_index': family_index,
                             'vertices': family_local.tolist(), 'faces': local_faces,
                             'uvs': local_uvs, 'material_indices': local_materials,
                             'source_component_index': component_index,
                             'instances': 0})
            family_matrix = np.eye(4)
            family_matrix[:3, :3], family_matrix[:3, 3] = family_rotation, family_center
            family_fit = family_matrix, 0., 0.
        else:
            family_fit = _fit(families[family_index]['vertices'], points, np, float('inf'))
            if family_fit is None:
                center, rotation, _, _ = _frame(points, np)
                matrix = np.eye(4)
                matrix[:3, :3], matrix[:3, 3] = rotation, center
                family_fit = matrix, None, 0.
        family_matrix, approximate_error, family_shear = family_fit
        inverse = np.linalg.inv(family_matrix)
        family_actual = points @ inverse[:3, :3].T + inverse[:3, 3]
        vertex_offsets = family_actual - np.asarray(families[family_index]['vertices'])
        family_instances.append({'component_index': component_index,
                                 'family_index': family_index,
                                 'matrix': family_matrix.tolist(),
                                 'vertex_offsets': vertex_offsets.tolist(),
                                 'source_vertex_indices': source_indices,
                                 'source_polygon_indices': polygon_indices,
                                 'pivot': points.mean(axis=0).tolist(),
                                 'affine_only_max_error': approximate_error,
                                 'measured_deformation_max': float(np.linalg.norm(vertex_offsets, axis=1).max()),
                                 'transform_shear': family_shear})
        families[family_index]['instances'] += 1
        best, fit = None, None
        for prototype_index in buckets[key]:
            candidate = _fit(prototypes[prototype_index]['vertices'], points, np, tolerance)
            if candidate is not None:
                best, fit = prototype_index, candidate
                break
        if best is None:
            center, rotation, local, singular = _frame(points, np)
            # Degenerate edges/unreferenced points are still retained; use their
            # own exact prototype instead of claiming a reusable card.
            if len(source_indices) < 3:
                rotation = np.eye(3)
                local = points - center
            all_uvs = [uv for face in local_uvs for uv in face] if local_uvs is not None else []
            edge_counts = Counter(tuple(sorted((a, b))) for face in local_faces for a, b in zip(face, face[1:] + face[:1]))
            triangle_count = sum(max(0, len(face) - 2) for face in local_faces)
            best = len(prototypes)
            prototypes.append({
                'prototype_index': best, 'vertices': local.tolist(), 'faces': local_faces,
                'uvs': local_uvs, 'material_indices': local_materials,
                'source_component_index': component_index,
                'vertex_count': len(local), 'polygon_count': len(local_faces),
                'triangle_count': triangle_count,
                'boundary_edges': sum(value == 1 for value in edge_counts.values()),
                'nonmanifold_edges': sum(value > 2 for value in edge_counts.values()),
                'uv_bounds': [[min(uv[a] for uv in all_uvs) for a in range(2)],
                              [max(uv[a] for uv in all_uvs) for a in range(2)]] if all_uvs else None,
                'bounds': [local.min(axis=0).tolist(), local.max(axis=0).tolist()],
                'rank': int(sum(value > max(float(singular[0]), 1.) * 1e-8 for value in singular)),
                'instances': 0,
            })
            buckets[key].append(best)
            matrix = np.eye(4)
            matrix[:3, :3], matrix[:3, 3] = rotation, center
            fit = matrix, 0., 0.
        matrix, error, shear = fit
        max_error = max(max_error, error)
        prototypes[best]['instances'] += 1
        # Pivot is the measured component centroid. Host assignment and growth
        # tangent must come from recovered wood, not this PCA display frame.
        center = points.mean(axis=0)
        loop_indices = [loop_starts[polygon] + loop for polygon in polygon_indices for loop in range(len(faces[polygon]))]
        instance = {
            'component_index': component_index, 'prototype_index': best,
            'family_index': family_index,
            'matrix': matrix.tolist(), 'pivot': center.tolist(),
            'source_vertex_indices': source_indices,
            'source_polygon_indices': polygon_indices,
            'source_loop_indices': loop_indices,
            'reconstruction_max_error': error, 'transform_shear': shear,
            'transform_determinant': float(np.linalg.det(matrix[:3, :3])),
            'size': (points.max(axis=0) - points.min(axis=0)).tolist(),
        }
        if point_attributes:
            instance['source_point_attributes'] = {
                name: [values[index] for index in source_indices]
                for name, values in point_attributes.items()}
            family_instances[-1]['source_point_attributes'] = instance['source_point_attributes']
        if corner_attributes:
            instance['source_corner_attributes'] = {
                name: [values[index] for index in loop_indices]
                for name, values in corner_attributes.items()}
            family_instances[-1]['source_corner_attributes'] = instance['source_corner_attributes']
        family_instances[-1]['source_loop_indices'] = loop_indices
        instances.append(instance)
    topology_counts = Counter((p['vertex_count'], p['polygon_count'], p['triangle_count'], p['boundary_edges']) for p in prototypes for _ in range(p['instances']))
    # Do not weld source topology. Record matching boundary+UV seams separately
    # so density and host motion may keep the two sides together. Coincidence
    # without matching UVs is deliberately insufficient (crossed cards overlap).
    seam_edges, seam_pairs = defaultdict(list), set()
    for component_index, polygon_indices in enumerate(component_faces):
        counts = Counter(tuple(sorted((a, b))) for face_index in polygon_indices
                         for a, b in zip(faces[face_index], faces[face_index][1:] + faces[face_index][:1]))
        for face_index in polygon_indices:
            face = faces[face_index]
            if face_uvs is None:
                continue
            for loop_index, (a, b) in enumerate(zip(face, face[1:] + face[:1])):
                if counts[tuple(sorted((a, b)))] != 1:
                    continue
                endpoint_a = (tuple(round(float(v), 6) for v in positions[a]),
                              tuple(face_uvs[face_index][loop_index]))
                endpoint_b = (tuple(round(float(v), 6) for v in positions[b]),
                              tuple(face_uvs[face_index][(loop_index + 1) % len(face)]))
                seam_key = tuple(sorted((endpoint_a, endpoint_b)))
                for other in seam_edges[seam_key]:
                    if other != component_index:
                        seam_pairs.add(tuple(sorted((other, component_index))))
                seam_edges[seam_key].append(component_index)
    group_components = connected_components(len(components), [], sorted(seam_pairs))
    component_groups = []
    for group_index, group in enumerate(group_components):
        group_vertices = [vertex for component in group for vertex in components[component]]
        group_pivot = positions[group_vertices].mean(axis=0).tolist()
        component_groups.append({'group_index': group_index, 'group_id': group_index,
                                 'component_indices': group,
                                 'pivot': group_pivot,
                                 'reason': 'same_boundary_positions_and_uv' if len(group) > 1 else 'isolated_component'})
        for component_index in group:
            instances[component_index]['group_index'] = group_index
            family_instances[component_index]['group_index'] = group_index
            for record in (instances[component_index], family_instances[component_index]):
                record['group_id'] = group_index
                record['group_pivot'] = group_pivot
                record['matrix_group_offset'] = [record['matrix'][axis][3] - group_pivot[axis]
                                                 for axis in range(3)]
    stats = {
        'source_vertex_count': len(vertices), 'source_polygon_count': len(faces),
        'component_count': len(components), 'prototype_count': len(prototypes),
        'uv_topology_bucket_count': len(buckets), 'tolerance': tolerance,
        'family_count': len(families),
        'seam_adjacency_count': len(seam_pairs),
        'component_group_count': len(component_groups),
        'deformed_family_instance_count': sum(
            i['affine_only_max_error'] is None or i['affine_only_max_error'] > tolerance
            for i in family_instances),
        'family_affine_only_max_error': max(
            (i['affine_only_max_error'] or 0. for i in family_instances), default=0.),
        'reconstruction_max_error': max_error,
        'reused_component_count': sum(p['instances'] for p in prototypes if p['instances'] > 1),
        'single_use_prototype_count': sum(p['instances'] == 1 for p in prototypes),
        'sheared_instance_count': sum(i['transform_shear'] > 1e-5 for i in instances),
        'reflected_instance_count': sum(i['transform_determinant'] < 0 for i in instances),
        'topologies': [{'vertices': key[0], 'polygons': key[1], 'triangles': key[2],
                        'boundary_edges': key[3], 'components': value}
                       for key, value in sorted(topology_counts.items())],
        'instance_counts': sorted((p['instances'] for p in prototypes), reverse=True),
        'distribution_status': 'measured_component_placement_not_inferred_growth',
        'pivot_status': 'component_centroid_not_branch_attachment',
    }
    return {'schema': 'pcg-plants-foliage-components/2', 'prototypes': prototypes,
            'instances': instances, 'families': families,
            'family_instances': family_instances, 'component_groups': component_groups,
            'seam_adjacency': [list(pair) for pair in sorted(seam_pairs)], 'stats': stats}


def _blender_extract(source, output):
    import bpy
    source = source.resolve()
    before_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    registry = json.loads(bpy.data.texts['PCGR_Registry.json'].as_string())
    records = []
    for asset in registry['assets']:
        obj = bpy.data.objects[asset['foliage']]
        mesh = obj.data
        # matrices are source-object-local, which allows the caller to choose
        # generator transforms without baking scene placement into the template.
        vertices = [list(vertex.co) for vertex in mesh.vertices]
        faces = [list(polygon.vertices) for polygon in mesh.polygons]
        # active is an editor selection, and Ginkgo has an empty editor-active
        # uv_1. The material/render layer is uv_0. Never silently read the former.
        uv_layer = next((layer for layer in mesh.uv_layers if layer.active_render), mesh.uv_layers.active)
        uv = [[float(value) for value in loop.uv] for loop in uv_layer.data] if uv_layer else None
        point_attributes, corner_attributes = {}, {}
        for attribute in mesh.attributes:
            if attribute.name.startswith('.') or attribute.data_type != 'FLOAT_VECTOR':
                continue
            if attribute.domain == 'POINT':
                point_attributes[attribute.name] = [list(value.vector) for value in attribute.data]
            elif attribute.domain == 'CORNER':
                corner_attributes[attribute.name] = [list(value.vector) for value in attribute.data]
        result = extract_foliage(vertices, faces, uv, point_attributes,
                                 corner_attributes,
                                 [list(edge.vertices) for edge in mesh.edges],
                                 [polygon.material_index for polygon in mesh.polygons])
        records.append({'key': asset['key'], 'object': obj.name,
                        'source_object': asset.get('source_foliage'),
                        'coordinate_space': 'source_object_local',
                        'source_object_matrix': [list(row) for row in obj.matrix_world],
                        'uv_layer': uv_layer.name if uv_layer else None,
                        'uv_layers': [{'name': layer.name, 'active_render': layer.active_render,
                                       'uvs': [list(loop.uv) for loop in layer.data]}
                                      for layer in mesh.uv_layers],
                        **result})
        print(asset['key'], json.dumps(result['stats'], ensure_ascii=False), flush=True)
    after_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    if after_hash != before_hash:
        raise RuntimeError('Read-only source changed during extraction')
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as stream:
        json.dump({'source': str(source), 'source_sha256': before_hash,
                   'extractor_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   'source_unchanged': True, 'assets': records}, stream, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    _blender_extract(Path(args.source), Path(args.output))


if __name__ == '__main__':
    main()
