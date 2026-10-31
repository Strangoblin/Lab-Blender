"""Original reference leaf assets for the formal plant integration (draft).

Bounded module only.  It packs the four original case foliage meshes into one
prototype object per family (each vertex carries a dense coherent-group
variant id) and exposes one hidden anchor object per family whose points are
the original group pivots bound to the current wood curve.

No GN, no renderer, no file writes, no blend saves.  Source blends are opened
read-only through ``bpy.data.libraries.load``.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

from pcg_plants import restore_reference
from pcg_plants.formal import assets as formal_assets

KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')

SOURCE_SHA256 = '3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb'
NORMAL_ATTRIBUTE = '\u6cd5\u7ebf'

EXPECTED_COUNTS = {
    'Mondstadt': {'vertices': 4199, 'polygons': 3046, 'loops': 9138, 'groups': 472},
    'Fontaine_Pine': {'vertices': 2080, 'polygons': 1966, 'loops': 5898, 'groups': 226},
    'Ginkgo': {'vertices': 2457, 'polygons': 1053, 'loops': 3159, 'groups': 702},
    'Chenyu_B': {'vertices': 2643, 'polygons': 1203, 'loops': 3609, 'groups': 498},
}

_GROUP_COLUMNS = {
    'pcgp_anchor_id': 'INT',
    'pcgp_cluster_id': 'INT',
    'pcgp_axis': 'INT',
    'pcgp_spline': 'INT',
    'pcgp_variant': 'INT',
    'pcgp_reference_group': 'INT',
    'pcgp_source_u': 'FLOAT',
    'pcgp_rest_length': 'FLOAT',
    'pcgp_base_scale': 'FLOAT',
    'pcgp_extent': 'FLOAT',
    'pcgp_rest_anchor': 'FLOAT_VECTOR',
    'pcgp_rest_tangent': 'FLOAT_VECTOR',
    'pcgp_rest_rotation': 'FLOAT_VECTOR',
}


def _sha256_path(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_image(image):
    packed = image.packed_file
    if packed is None:
        return None
    return hashlib.sha256(packed.data).hexdigest()


def _matrix(value):
    if isinstance(value, Matrix):
        return value.copy()
    return Matrix(value)


def _attr_values(mesh, name, field, width):
    attribute = mesh.attributes.get(name)
    if attribute is None:
        raise ValueError('Missing source attribute ' + name)
    flat = [0.0] * (width * len(attribute.data))
    attribute.data.foreach_get(field, flat)
    return flat


def _source_point_normals(mesh):
    """Raw original proxy vectors, including their measured magnitudes."""
    attribute = mesh.attributes.get(NORMAL_ATTRIBUTE)
    if attribute is None:
        raise ValueError('Missing original normal attribute ' + NORMAL_ATTRIBUTE)
    if attribute.domain == 'POINT':
        flat = _attr_values(mesh, NORMAL_ATTRIBUTE, 'vector', 3)
        return [Vector(flat[i * 3:i * 3 + 3]) for i in range(len(mesh.vertices))]
    if attribute.domain == 'CORNER':
        flat = _attr_values(mesh, NORMAL_ATTRIBUTE, 'vector', 3)
        result = [None] * len(mesh.vertices)
        for index, loop in enumerate(mesh.loops):
            vertex = loop.vertex_index
            if result[vertex] is None:
                result[vertex] = Vector(flat[index * 3:index * 3 + 3])
        return [value if value is not None else Vector((0., 0., 0.)) for value in result]
    raise ValueError('Unsupported ' + NORMAL_ATTRIBUTE + ' domain ' + attribute.domain)


def _group_ownership(recipe):
    groups = sorted(recipe['foliage']['groups'], key=lambda row: int(row['id']))
    variant = {int(row['id']): index for index, row in enumerate(groups)}
    components = recipe['foliage']['components']
    owner = {}
    for component in components:
        group = int(component['group'])
        if group not in variant:
            raise ValueError('Component references unknown foliage group ' + str(group))
        for index in component['source_vertex_indices']:
            index = int(index)
            if index in owner:
                raise ValueError('Vertex ' + str(index) + ' has duplicate component ownership')
            owner[index] = group
    return groups, variant, owner, components


def _atlas_image(key, recipe, source_object, source_record):
    wanted = source_record['atlas']
    name = wanted.get('name')
    expected = wanted.get('sha256')
    images = list(bpy.data.images)

    def candidates_from_material(material, seen):
        if material is None or material.name in seen:
            return
        seen.add(material.name)
        if not material.use_nodes:
            return
        stack = [material.node_tree]
        while stack:
            tree = stack.pop()
            for node in tree.nodes:
                if node.type == 'TEX_IMAGE' and node.image is not None:
                    images.append(node.image)
                elif node.type == 'GROUP' and node.node_tree is not None:
                    stack.append(node.node_tree)

    seen = set()
    for slot in source_object.material_slots:
        candidates_from_material(slot.material, seen)
    for material in bpy.data.materials:
        candidates_from_material(material, seen)

    def matches(image):
        if image is None:
            return False
        if name is not None and image.name == name:
            return True
        return expected is not None and _sha256_image(image) == expected

    unique = []
    used = set()
    for image in images:
        if image is None or image.name in used:
            continue
        used.add(image.name)
        unique.append(image)

    for image in unique:
        if image.name == name:
            return image
    for image in unique:
        if expected is not None and _sha256_image(image) == expected:
            return image

    if name is not None:
        with bpy.data.libraries.load(str(recipe['_source_path']), link=False) as (available, loaded):
            if name in available.images:
                loaded.images = [name]
        if loaded.images:
            image = loaded.images[0]
            if expected is not None and _sha256_image(image) != expected:
                raise ValueError(key + ' atlas packed hash mismatch')
            return image
    raise ValueError('Could not locate original atlas for ' + key)


def _replace_attr(mesh, name, values, kind='FLOAT'):
    existing = mesh.attributes.get(name)
    if existing is not None:
        mesh.attributes.remove(existing)
    formal_assets.attr(mesh, name, values, kind)


def _new_mesh_object(name, mesh, collection):
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.matrix_world = Matrix.Identity(4)
    obj.hide_render = True
    return obj


def _domain_attr(mesh, name, count, domain):
    attribute = mesh.attributes.new(name, 'INT', domain)
    attribute.data.foreach_set('value', list(range(count)))


def _mask_coverage(mesh, image, variants, group_count):
    """Measure useful original B-mask area, not the mostly transparent carrier."""
    pixels = np.empty(int(image.size[0]) * int(image.size[1]) * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    blue = pixels.reshape((int(image.size[1]), int(image.size[0]), 4))[:, :, 2]
    uv = mesh.uv_layers['uv_0']
    weighted, total = np.zeros(group_count), np.zeros(group_count)
    barycentric = [(a / 6., b / 6., 1. - (a + b) / 6.)
                   for a in range(1, 6) for b in range(1, 6 - a)]
    for polygon in mesh.polygons:
        loops = list(polygon.loop_indices)
        for j in range(1, len(loops) - 1):
            indices = [loops[0], loops[j], loops[j + 1]]
            vertices = [mesh.loops[i].vertex_index for i in indices]
            co = [mesh.vertices[i].co for i in vertices]
            area = (co[1] - co[0]).cross(co[2] - co[0]).length * .5
            tex = np.asarray([uv.data[i].uv[:] for i in indices])
            samples = np.asarray(barycentric) @ tex
            # Match the original repeat extension; preserve the source image itself.
            x = ((samples[:, 0] % 1.) * blue.shape[1]).astype(int) % blue.shape[1]
            y = ((samples[:, 1] % 1.) * blue.shape[0]).astype(int) % blue.shape[0]
            identity = variants[vertices[0]]
            weighted[identity] += area * float(blue[y, x].mean())
            total[identity] += area
    return np.clip(weighted / np.maximum(total, 1e-12), .08, 1.)


def calibrate_native_bindings(anchors, foliage, modifier_name):
    """Capture the exact native sampler frame once, rather than approximate it.

    A numpy gradient on unequally spaced POLY points differs from Blender's
    native tangent. Matching the current real sampler guarantees an identity
    default transport of the original reference asset, including proxy normals.
    This runs only while building the file; it installs no runtime callbacks.
    """
    from pcg_plants.formal.qa_helpers import Probe
    record = Probe(foliage, modifier_name).take('native-reference-rest-frame', 'Anchors')
    fields = record['attrs']
    identities = fields['pcgp_anchor_id']
    lookup = {int(value): index for index, value in enumerate(identities)}
    data = anchors.data
    for index, identity in enumerate(data.attributes['pcgp_anchor_id'].data):
        source = lookup[int(identity.value)]
        for rest, current in (('pcgp_rest_anchor', 'pcgp_current_anchor'),
                              ('pcgp_rest_tangent', 'pcgp_current_tangent')):
            data.attributes[rest].data[index].vector = fields[current][source]
        data.attributes['pcgp_rest_length'].data[index].value = fields['pcgp_current_length'][source]
    data.update()
    anchors.update_tag(refresh={'OBJECT', 'DATA'})
    foliage.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    anchors['pcgp_rest_frame'] = 'exact native source-u sampler at build baseline'


def load_reference_library(path, recipes, collection):
    """Pack the four original foliage meshes into one prototype per family."""
    path = Path(path)
    if _sha256_path(path) != SOURCE_SHA256:
        raise ValueError('reference-foliage.blend SHA256 does not match the frozen source')

    names = [recipes[key]['source_record']['foliage'] for key in KEYS]
    with bpy.data.libraries.load(str(path), link=False) as (available, loaded):
        missing = [name for name in names if name not in available.objects]
        if missing:
            raise ValueError('Missing frozen source foliage objects: ' + ', '.join(missing))
        loaded.objects = list(names)

    loaded_by_name = {obj.name: obj for obj in loaded.objects}
    result = {}
    for key in KEYS:
        recipe = dict(recipes[key])
        recipe['_source_path'] = path
        source_object = loaded_by_name[recipe['source_record']['foliage']]
        source_record = recipe['source_record']
        source_mesh = source_object.data
        matrix = _matrix(recipe['source_leaf_to_local'])

        groups, variant, owner, components = _group_ownership(recipe)
        vertex_count = len(source_mesh.vertices)
        if sorted(owner) != list(range(vertex_count)):
            missing = [index for index in range(vertex_count) if index not in owner]
            raise ValueError(key + ' does not have complete unique group ownership; missing '
                             + str(missing[:8]))
        if len(owner) != vertex_count:
            raise ValueError(key + ' group ownership is not unique')

        pivots = {int(row['id']): Vector(row['pivot']) for row in groups}
        variants = [variant[owner[index]] for index in range(vertex_count)]

        face_owner = []
        for polygon in source_mesh.polygons:
            group_ids = {owner[index] for index in polygon.vertices}
            if len(group_ids) != 1:
                raise ValueError(key + ' polygon ' + str(polygon.index)
                                 + ' spans multiple coherent foliage groups')
            face_owner.append(group_ids.pop())

        for component in components:
            group = int(component['group'])
            for index in component['source_polygon_indices']:
                if face_owner[int(index)] != group:
                    raise ValueError(key + ' component polygon ownership mismatch at '
                                     + str(index))

        if len(groups) != EXPECTED_COUNTS[key]['groups']:
            raise ValueError(key + ' reference group count changed')

        mesh = source_mesh.copy()
        mesh.name = 'PCGP_' + key + '__ReferencePrototype'
        mesh.materials.clear()

        positions = [0.0] * (3 * vertex_count)
        source_normals = _source_point_normals(source_mesh)
        normal_matrix = matrix.to_3x3().inverted_safe().transposed()
        prototype_normals = [0.0] * (3 * vertex_count)
        for index, vertex in enumerate(source_mesh.vertices):
            local = matrix @ vertex.co - pivots[owner[index]]
            positions[index * 3:index * 3 + 3] = local[:]
            transformed = normal_matrix @ source_normals[index]
            prototype_normals[index * 3:index * 3 + 3] = transformed[:]
        mesh.vertices.foreach_set('co', positions)
        # A second, canonical instance view is used only by unbound distribution.
        # Original case coordinates/UV/raw normals remain unchanged in this pack.
        xyz = np.asarray(positions, dtype=float).reshape((-1, 3))
        normals = np.asarray(prototype_normals, dtype=float).reshape((-1, 3))
        frames = np.zeros((vertex_count, 3), dtype=float)
        spans = []
        for identity in range(len(groups)):
            indices = np.flatnonzero(np.asarray(variants) == identity)
            points = xyz[indices]
            centered = points - points.mean(axis=0)
            _, eigenvectors = np.linalg.eigh(centered.T @ centered)
            up = Vector(eigenvectors[:, -1]).normalized()
            if up.z < -1e-7 or (abs(up.z) < 1e-7 and up[max(range(3), key=lambda i: abs(up[i]))] < 0.):
                up.negate()
            front = Vector(normals[indices].mean(axis=0))
            front -= up * front.dot(up)
            if front.length < 1e-7:
                front = Vector(eigenvectors[:, 0])
                front -= up * front.dot(up)
            if front.length < 1e-7:
                front = up.cross(Vector((1., 0., 0.)))
                if front.length < 1e-7: front = up.cross(Vector((0., 1., 0.)))
            right = front.normalized().cross(up).normalized()
            front = up.cross(right).normalized()
            frame = Matrix((right, front, up)).transposed()
            frames[indices] = tuple(frame.to_euler())
            extent = np.ptp(points @ np.asarray(frame), axis=0)
            spans.append(max(.03, float(np.sqrt(max(extent[0], extent[1], .01) * max(extent[2], .01)))))
        formal_assets.attr(mesh, 'pcgp_prototype_frame', frames.tolist(), 'FLOAT_VECTOR')

        material_indices = [0] * len(mesh.polygons)
        mesh.polygons.foreach_set('material_index', material_indices)

        formal_assets.attr(mesh, 'pcgp_prototype_index', variants, 'INT')
        formal_assets.attr(mesh, 'pcgp_source_vertex', list(range(vertex_count)), 'INT')
        _domain_attr(mesh, 'pcgp_source_polygon', len(mesh.polygons), 'FACE')
        _domain_attr(mesh, 'pcgp_source_loop', len(mesh.loops), 'CORNER')
        formal_assets.attr(mesh, 'pcgp_source_normal',
                           [tuple(value) for value in source_normals], 'FLOAT_VECTOR')
        formal_assets.attr(mesh, 'pcgp_prototype_normal',
                           [prototype_normals[i * 3:i * 3 + 3]
                            for i in range(vertex_count)], 'FLOAT_VECTOR')
        mesh.update()

        child = bpy.data.collections.new('PCGP_' + key + '__ReferencePrototypes')
        collection.children.link(child)
        obj = _new_mesh_object('PCGP_' + key + '_ReferenceLeaf', mesh, child)
        obj['pcgp_role'] = 'leaf-prototype'
        obj['pcgp_family'] = key
        obj['pcgp_groups'] = len(groups)
        obj['pcgp_variants'] = len(groups)
        obj['pcgp_prototype_span'] = float(np.median(spans))
        obj['pcgp_source_object'] = source_object.name
        obj['pcgp_source_sha256'] = SOURCE_SHA256

        image = _atlas_image(key, recipe, source_object, source_record)
        atlas_sha = _sha256_image(image)
        coverage = _mask_coverage(mesh, image, variants, len(groups))
        effective_span = float(np.median(np.asarray(spans) * np.sqrt(coverage)))
        obj['pcgp_prototype_geometric_span'] = float(np.median(spans))
        obj['pcgp_prototype_mask_coverage'] = float(np.median(coverage))
        obj['pcgp_prototype_span'] = effective_span
        if atlas_sha is not None:
            obj['pcgp_atlas_sha256'] = atlas_sha
        obj['pcgp_atlas'] = image.name

        counts = {
            'vertices': len(mesh.vertices),
            'polygons': len(mesh.polygons),
            'loops': len(mesh.loops),
            'groups': len(groups),
        }
        expected = EXPECTED_COUNTS[key]
        if counts != expected:
            raise ValueError(key + ' reference counts changed: ' + repr(counts))

        result[key] = {
            'collection': child,
            'objects': [obj],
            'image': image,
            'color': restore_reference.LEAF_COLORS[key],
            'groups': groups,
            'source_counts': counts,
            'atlas_sha256': atlas_sha,
            'span': effective_span,
        }

    for obj in loaded.objects:
        bpy.data.objects.remove(obj, do_unlink=True)

    return result


def prepare_reference_anchors(key, recipe, basis, source, modifier_name, prototype,
                              collection):
    """One hidden anchor per original coherent foliage group, all retained."""
    groups = sorted(recipe['foliage']['groups'], key=lambda row: int(row['id']))
    variant = {int(row['id']): index for index, row in enumerate(groups)}
    if len(prototype['groups']) != len(groups):
        raise ValueError(key + ' prototype groups do not match the recipe')

    owned = {}
    for cluster in recipe['growth']['crown_clusters']:
        persistent = int(cluster['persistent_id'])
        for identity in cluster['members']:
            identity = int(identity)
            if identity in owned:
                raise ValueError(key + ' foliage group ' + str(identity)
                                 + ' is owned by multiple crown clusters')
            owned[identity] = (int(cluster['axis']), persistent,
                               max(float(cluster.get('extent', 0.)), .05))

    observed = formal_assets.current_axis_rows(source, modifier_name)
    columns = {name: [] for name in _GROUP_COLUMNS}
    points = []
    slot_records = []

    for row in groups:
        group = int(row['id'])
        if group not in owned:
            raise ValueError(key + ' foliage group ' + str(group) + ' has no crown cluster')
        axis, cluster_id, extent = owned[group]
        if axis not in observed or axis not in basis:
            raise ValueError(key + ' missing owned foliage axis ' + str(axis))

        original_points = [point.co[:3] for point in basis[axis].data.splines[0].points]
        pivot = np.asarray(row['pivot'], dtype=float)
        u, _, _, _ = formal_assets.nearest(original_points, pivot)
        measured = observed[axis]
        anchor = np.asarray([np.interp(u, measured['u'], measured['co'][:, i])
                             for i in range(3)])
        tangent = Vector([np.interp(u, measured['u'], measured['tangent'][:, i])
                          for i in range(3)]).normalized()
        dense_variant = variant[group]
        values = {
            'pcgp_anchor_id': formal_assets.stable_id(key + '/reference/' + str(group)),
            'pcgp_cluster_id': cluster_id,
            'pcgp_axis': axis,
            'pcgp_spline': int(measured['spline']),
            'pcgp_source_u': float(u),
            'pcgp_rest_anchor': anchor.tolist(),
            'pcgp_rest_tangent': tuple(tangent),
            'pcgp_rest_length': float(measured['length']),
            'pcgp_rest_rotation': (0., 0., 0.),
            'pcgp_base_scale': 1.,
            'pcgp_variant': dense_variant,
            'pcgp_extent': extent,
            'pcgp_reference_group': group,
        }
        for name, value in values.items():
            columns[name].append(value)
        points.append(tuple(pivot))
        slot_records.append(dict(values, original_group=group,
                                 variant=dense_variant, position=tuple(pivot)))

    mesh = bpy.data.meshes.new('PCGP_' + key + '__ReferenceAnchors')
    mesh.from_pydata(points, [], [])
    for name, kind in _GROUP_COLUMNS.items():
        formal_assets.attr(mesh, name, columns[name], kind)
    counts, ranks = [0] * len(slot_records), [0.] * len(slot_records)
    for axis in sorted({int(row['pcgp_axis']) for row in slot_records}):
        indices = [i for i, row in enumerate(slot_records) if int(row['pcgp_axis']) == axis]
        indices.sort(key=lambda i: (slot_records[i]['pcgp_source_u'], slot_records[i]['original_group']))
        for rank, index in enumerate(indices):
            counts[index], ranks[index] = len(indices), (rank + .5) / len(indices)
    formal_assets.attr(mesh, 'pcgp_distribution_rank', ranks)
    formal_assets.attr(mesh, 'pcgp_distribution_count', counts, 'INT')
    mesh.update()
    obj = _new_mesh_object('PCGP_' + key + '_ReferenceAnchors', mesh, collection)
    obj['pcgp_role'] = 'foliage-anchor-data'
    obj['pcgp_slots'] = len(points)
    obj['pcgp_crown_clusters'] = len(recipe['growth']['crown_clusters'])
    return obj, slot_records
