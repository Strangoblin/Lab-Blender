"""Independent structural comparison for reverse-engineered tree candidates.

The numeric API consumes evaluated triangle meshes, never a builder's claimed
metrics. Orthographic masks use the reference framing for both objects and the
reference image's B opacity channel. They measure geometry and alpha silhouette,
not Blender 4.1/5.2 shading parity or artist approval. No blend is ever saved.
"""
from __future__ import annotations

import hashlib
import argparse
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import numpy as np


ACCEPTED_SOURCE_SHA256 = '3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb'


def mesh_data(vertices, triangles, uv_triangles=None):
    vertices = np.asarray(vertices, dtype=np.float64).reshape((-1, 3))
    triangles = np.asarray(triangles, dtype=np.int64).reshape((-1, 3))
    if not np.isfinite(vertices).all():
        raise ValueError('Mesh coordinates must be finite')
    if len(triangles) and (triangles.min() < 0 or triangles.max() >= len(vertices)):
        raise ValueError('Mesh triangle index out of range')
    uvs = None if uv_triangles is None else np.asarray(uv_triangles, dtype=np.float64).reshape((-1, 3, 2))
    if uvs is not None and (len(uvs) != len(triangles) or not np.isfinite(uvs).all()):
        raise ValueError('Triangle UVs must be finite and match triangle count')
    return {'vertices': vertices, 'triangles': triangles, 'uv_triangles': uvs}


def evaluated_mesh(obj, matrix=None):
    """Read a Blender object into a detached, triangulated numeric record."""
    import bpy
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    try:
        coordinates = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
        mesh.vertices.foreach_get('co', coordinates)
        coordinates = coordinates.reshape((-1, 3))
        if matrix is not None:
            transform = np.asarray(matrix, dtype=np.float64)
            coordinates = coordinates @ transform[:3, :3].T + transform[:3, 3]
        mesh.calc_loop_triangles()
        triangles = np.asarray([t.vertices[:] for t in mesh.loop_triangles], dtype=np.int64).reshape((-1, 3))
        # Ginkgo's editor-active uv_1 is intentionally empty.  The accepted
        # material reads uv_0; never silently raster the editor's active layer.
        uv_layer = (mesh.uv_layers.get('uv_0')
                    or next((layer for layer in mesh.uv_layers if layer.active_render), None)
                    or mesh.uv_layers.active)
        uv_triangles = None
        if uv_layer:
            uv = np.empty(len(uv_layer.data) * 2, dtype=np.float64)
            uv_layer.data.foreach_get('uv', uv)
            uv = uv.reshape((-1, 2))
            uv_triangles = np.asarray([[uv[i] for i in t.loops] for t in mesh.loop_triangles], dtype=np.float64).reshape((-1, 3, 2))
        record = mesh_data(coordinates, triangles, uv_triangles)
        record['material_images'] = material_image_evidence(mesh.materials)
        return record
    finally:
        evaluated.to_mesh_clear()


def opacity_image(image):
    """Read bottom-origin Blender image pixels; B is the audited RARA mask."""
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape((height, width, 4))[:, :, 2].copy()


def material_image_evidence(materials):
    """Record evaluated material image identity, without claiming shader parity."""
    result = []
    for material in materials:
        if material is None or material.node_tree is None:
            continue
        seen = set()
        def visit(tree, path):
            if tree in seen:
                return
            seen.add(tree)
            for node in tree.nodes:
                if node.type == 'TEX_IMAGE' and node.image:
                    image = node.image
                    mask = opacity_image(image)
                    result.append({'material': material.name, 'node_path': path + [node.name],
                                   'image': image.name, 'size': list(image.size),
                                   'colorspace': image.colorspace_settings.name,
                                   'B_pixels_sha256': hashlib.sha256(mask.tobytes()).hexdigest(),
                                   'outputs_connected': sorted({link.from_socket.name for output in node.outputs for link in output.links})})
                if node.type == 'GROUP' and node.node_tree:
                    visit(node.node_tree, path + [node.name])
        visit(material.node_tree, [])
    return result


def _sample_mask(mask, uv):
    """Bilinear image lookup with repeating UVs, at texel-center coordinates."""
    height, width = mask.shape
    xy = np.mod(uv, 1.) * np.asarray((width, height)) - .5
    xy0 = np.floor(xy).astype(np.int64)
    fraction = xy - xy0
    x0, y0 = xy0[..., 0] % width, xy0[..., 1] % height
    x1, y1 = (x0 + 1) % width, (y0 + 1) % height
    fx, fy = fraction[..., 0], fraction[..., 1]
    return ((mask[y0, x0] * (1. - fx) + mask[y0, x1] * fx) * (1. - fy)
            + (mask[y1, x0] * (1. - fx) + mask[y1, x1] * fx) * fy)


def _frame(reference_points, azimuth, top=False):
    angle = math.radians(azimuth)
    right = np.asarray((1., 0., 0.)) if top else np.asarray((math.cos(angle), math.sin(angle), 0.))
    up = np.asarray((0., 1., 0.)) if top else np.asarray((0., 0., 1.))
    projected = np.column_stack((reference_points @ right, reference_points @ up))
    low, high = projected.min(axis=0), projected.max(axis=0)
    center = (low + high) * .5
    extent = max(float((high - low).max()), 1e-9) * 1.10
    return {'right': right, 'up': up, 'low': center - extent * .5,
            'extent': extent, 'reference_projected_bounds': [low.tolist(), high.tolist()]}


def raster(mesh, frame, size=384, opacity=None, cutoff=.5):
    """Union of two-sided triangle coverage, optionally clipped by UV opacity."""
    coordinates = mesh['vertices']
    projected = np.column_stack((coordinates @ frame['right'], coordinates @ frame['up']))
    projected = (projected - frame['low']) / frame['extent'] * size
    result = np.zeros((size, size), dtype=np.bool_)
    uv_triangles = mesh['uv_triangles']
    if opacity is not None and uv_triangles is None:
        raise ValueError('Masked foliage comparison requires evaluated UVs')
    for index, triangle in enumerate(mesh['triangles']):
        points = projected[triangle]
        low = np.maximum(np.ceil(points.min(axis=0) - .5).astype(int), 0)
        high = np.minimum(np.floor(points.max(axis=0) - .5).astype(int), size - 1)
        if np.any(low > high):
            continue
        a, b, c = points
        denominator = float((b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]))
        if abs(denominator) < 1e-12:
            continue
        xs, ys = np.meshgrid(np.arange(low[0], high[0] + 1) + .5,
                             np.arange(low[1], high[1] + 1) + .5)
        wa = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / denominator
        wb = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / denominator
        wc = 1. - wa - wb
        inside = (wa >= -1e-9) & (wb >= -1e-9) & (wc >= -1e-9)
        if opacity is not None and inside.any():
            uv = (wa[..., None] * uv_triangles[index, 0]
                  + wb[..., None] * uv_triangles[index, 1]
                  + wc[..., None] * uv_triangles[index, 2])
            inside &= _sample_mask(opacity, uv) >= cutoff
        result[low[1]:high[1] + 1, low[0]:high[0] + 1] |= inside
    return result


def _mask_record(reference, generated):
    intersection = int(np.sum(reference & generated))
    union = int(np.sum(reference | generated))
    ref_count, gen_count = int(reference.sum()), int(generated.sum())
    return {'intersection_pixels': intersection, 'union_pixels': union,
            'reference_pixels': ref_count, 'generated_pixels': gen_count,
            'iou': intersection / union if union else 1.,
            'generated_to_reference_area': gen_count / ref_count if ref_count else None,
            'missing_reference_fraction': float(np.sum(reference & ~generated)) / ref_count if ref_count else 0.,
            'extra_generated_fraction': float(np.sum(generated & ~reference)) / max(gen_count, 1)}


def _bands(reference, generated, frame, z_bounds, count=8):
    result = []
    size = len(reference)
    for index in range(count):
        bottom = z_bounds[0] + (z_bounds[1] - z_bounds[0]) * index / count
        top = z_bounds[0] + (z_bounds[1] - z_bounds[0]) * (index + 1) / count
        y0 = int(np.clip(math.ceil((bottom - frame['low'][1]) / frame['extent'] * size - .5), 0, size))
        y1 = int(np.clip(math.ceil((top - frame['low'][1]) / frame['extent'] * size - .5), 0, size))
        ref, gen = reference[y0:y1], generated[y0:y1]
        record = _mask_record(ref, gen)
        record.update(index=index, z_normalized=[index / count, (index + 1) / count],
                      reference_occupancy=float(ref.mean()) if ref.size else 0.,
                      generated_occupancy=float(gen.mean()) if gen.size else 0.)
        for prefix, mask in [('reference', ref), ('generated', gen)]:
            occupied = np.where(mask.any(axis=0))[0]
            record[prefix + '_horizontal_extent'] = ([float(occupied[0] / size), float((occupied[-1] + 1) / size)]
                                                      if len(occupied) else None)
        result.append(record)
    return result


def write_png(path, pixels):
    """Write a fresh RGB PNG using only the standard library; input is bottom-up."""
    target = Path(path)
    if target.exists():
        raise FileExistsError(target)
    values = np.asarray(pixels, dtype=np.uint8)
    height, width, channels = values.shape
    if channels != 3:
        raise ValueError('Expected RGB')
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    payload = b''.join(b'\0' + row.tobytes() for row in values[::-1])
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', width, height, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(payload, 6)) + chunk(b'IEND', b''))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as stream:
        stream.write(png)
    return hashlib.sha256(png).hexdigest()


def silhouette_metrics(reference_wood, reference_leaf, generated_wood, generated_leaf,
                       opacity, size=384, output_dir=None):
    """Return 8 fixed-reference azimuth comparisons plus a top view and PNGs."""
    reference = np.concatenate((reference_wood['vertices'], reference_leaf['vertices']))
    if not len(reference):
        raise ValueError('Empty reference')
    z_bounds = [float(reference[:, 2].min()), float(reference[:, 2].max())]
    views, overlays = [], []
    for name, azimuth, top in [('azimuth-%03d' % a, a, False) for a in range(0, 360, 45)] + [('top', 0, True)]:
        frame = _frame(reference, azimuth, top)
        source_wood = raster(reference_wood, frame, size)
        source_leaf = raster(reference_leaf, frame, size, opacity)
        new_wood = raster(generated_wood, frame, size)
        new_leaf = raster(generated_leaf, frame, size, opacity)
        source_all, new_all = source_wood | source_leaf, new_wood | new_leaf
        record = {'name': name, 'azimuth_degrees': azimuth, 'top': top,
                  'frame': {'low': frame['low'].tolist(), 'extent': frame['extent'],
                            'right': frame['right'].tolist(), 'up': frame['up'].tolist()},
                  'combined': _mask_record(source_all, new_all),
                  'foliage': _mask_record(source_leaf, new_leaf),
                  'wood': _mask_record(source_wood, new_wood)}
        if not top:
            record['height_bands'] = _bands(source_all, new_all, frame, z_bounds)
            record['foliage_height_bands'] = _bands(source_leaf, new_leaf, frame, z_bounds)
        # Source-only magenta, generated-only cyan, shared white, empty black.
        overlay = np.zeros((size, size, 3), dtype=np.uint8)
        overlay[source_all] = (235, 70, 200)
        overlay[new_all] = (60, 210, 235)
        overlay[source_all & new_all] = (235, 235, 235)
        overlays.append(overlay)
        if output_dir is not None:
            path = Path(output_dir) / (name + '.png')
            record['overlay'] = {'path': str(path), 'sha256': write_png(path, overlay)}
        views.append(record)
    contact = np.zeros((size * 3, size * 3, 3), dtype=np.uint8)
    for index, overlay in enumerate(overlays):
        row, column = 2 - index // 3, index % 3
        contact[row * size:(row + 1) * size, column * size:(column + 1) * size] = overlay
    overview = None
    if output_dir is not None:
        path = Path(output_dir) / 'silhouette-overlays.png'
        overview = {'path': str(path), 'sha256': write_png(path, contact),
                    'order': [v['name'] for v in views],
                    'legend': 'reference-only magenta; generated-only cyan; intersection white; empty black'}
    return {'resolution': [size, size], 'opacity_channel': 'B', 'opacity_cutoff': .5,
            'framing': 'One reference-derived square orthographic frame per view; no generated refit',
            'z_bounds': z_bounds, 'views': views, 'overview': overview,
            'mean_combined_iou': float(np.mean([v['combined']['iou'] for v in views])),
            'minimum_combined_iou': float(min(v['combined']['iou'] for v in views)),
            'mean_foliage_iou': float(np.mean([v['foliage']['iou'] for v in views])),
            'mean_wood_iou': float(np.mean([v['wood']['iou'] for v in views])),
            'minimum_wood_iou': float(min(v['wood']['iou'] for v in views)),
            'limitations': ['Pixel-center CPU raster at one resolution and opacity threshold; no antialiasing.',
                            'Union silhouette cannot measure depth-order shading, normal quality or all interior depth structure.',
                            'Metrics support multi-direction artist inspection and are not an automatic art approval.']}


def surface_distance(reference, generated, normalization_height):
    """Bidirectional BVH distance at every vertex and triangle centroid.

    This is an explicit finite surface sample, not a Hausdorff bound. Counts and
    the normalization scale are included so it cannot be mistaken for exact fit.
    """
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    def one_direction(origin, target):
        target_tree = BVHTree.FromPolygons([Vector(v) for v in target['vertices']],
                                           target['triangles'].tolist(), all_triangles=True)
        points = np.concatenate((origin['vertices'], origin['vertices'][origin['triangles']].mean(axis=1)))
        distances = np.asarray([target_tree.find_nearest(Vector(point))[3] for point in points], dtype=float)
        return {'samples': len(points), 'vertices': len(origin['vertices']),
                'triangle_centroids': len(origin['triangles']),
                'mean': float(distances.mean()), 'p95': float(np.quantile(distances, .95)),
                'maximum': float(distances.max()),
                'mean_over_height': float(distances.mean() / normalization_height),
                'p95_over_height': float(np.quantile(distances, .95) / normalization_height),
                'maximum_over_height': float(distances.max() / normalization_height)}
    return {'normalization_height': normalization_height,
            'reference_to_generated': one_direction(reference, generated),
            'generated_to_reference': one_direction(generated, reference),
            'sampling': 'All mesh vertices and triangle centroids in both directions; not a continuous-surface maximum',
            'threshold': None, 'art_approval': 'requires visual review'}


def foliage_corner_equivalence(reference, generated, coordinate_tolerance, uv_tolerance=3e-6):
    """Compare position/UV corner pairs in both directions, ignoring vertex order.

    Triangles can be reordered by GN. This check therefore looks for a matching
    corner, not a matching list index. It is reported beside triangle counts,
    surface sampling and silhouettes; it does not alone prove mesh topology or
    one-to-one ownership of source components.
    """
    from mathutils import Vector
    from mathutils.kdtree import KDTree
    if reference['uv_triangles'] is None or generated['uv_triangles'] is None:
        return {'equivalent_within_tolerance': False, 'reason': 'Missing evaluated UVs'}
    def one_direction(origin, target):
        target_xyz = target['vertices'][target['triangles']].reshape((-1, 3))
        target_uv = target['uv_triangles'].reshape((-1, 2))
        tree = KDTree(len(target_xyz))
        for index, point in enumerate(target_xyz):
            tree.insert(Vector(point), index)
        tree.balance()
        origin_xyz = origin['vertices'][origin['triangles']].reshape((-1, 3))
        origin_uv = origin['uv_triangles'].reshape((-1, 2))
        unmatched = []
        max_position, max_uv = 0., 0.
        for index, (point, uv) in enumerate(zip(origin_xyz, origin_uv)):
            neighbors = tree.find_range(Vector(point), coordinate_tolerance)
            candidates = [(distance, float(np.linalg.norm(uv - target_uv[other])))
                          for _, other, distance in neighbors]
            matches = [(distance, uv_distance) for distance, uv_distance in candidates if uv_distance <= uv_tolerance]
            if not matches:
                unmatched.append(index)
            else:
                distance, uv_distance = min(matches)
                max_position = max(max_position, distance)
                max_uv = max(max_uv, uv_distance)
        return {'corners': len(origin_xyz), 'unmatched_corners': len(unmatched),
                'first_unmatched_indices': unmatched[:20], 'maximum_matched_position_distance': max_position,
                'maximum_matched_uv_distance': max_uv}
    forward = one_direction(reference, generated)
    backward = one_direction(generated, reference)
    return {'equivalent_within_tolerance': not forward['unmatched_corners'] and not backward['unmatched_corners'],
            'coordinate_tolerance': coordinate_tolerance, 'uv_tolerance': uv_tolerance,
            'reference_to_generated': forward, 'generated_to_reference': backward,
            'topology_or_component_ownership_proven': False}


def output_mesh(obj, output, changes=None):
    """Route one saved GN output in a temporary copy without saving a blend."""
    import bpy
    scripts = Path(__file__).resolve().parent.parent
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from pcg.core.rna import assign_parameters, parameters
    modifier = obj.modifiers.get('Reverse Tree')
    if modifier is None or modifier.type != 'NODES':
        raise ValueError('Missing Reverse Tree on ' + obj.name)
    original, defaults = modifier.node_group, parameters(modifier)
    tree = original.copy()
    try:
        group_output = next(n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput' and n.is_active_output)
        selected = group_output.inputs.get(output)
        if selected is None or len(selected.links) != 1:
            raise ValueError('Expected one link on ' + output)
        upstream = selected.links[0].from_socket
        for link in list(group_output.inputs[0].links):
            tree.links.remove(link)
        realized = tree.nodes.new('GeometryNodeRealizeInstances')
        tree.links.new(upstream, realized.inputs['Geometry'])
        tree.links.new(realized.outputs['Geometry'], group_output.inputs[0])
        modifier.node_group = tree
        assign_parameters(modifier, defaults, defaults=False)
        if changes:
            assign_parameters(modifier, changes, defaults=False)
        obj.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()
        return evaluated_mesh(obj)
    finally:
        modifier.node_group = original
        assign_parameters(modifier, defaults, defaults=False)
        obj.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.data.node_groups.remove(tree)


def main():
    import bpy
    from mathutils import Matrix
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--size', type=int, default=384)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    root = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
    report, output = (root / args.report).resolve(), (root / args.output_dir).resolve()
    if (not report.is_relative_to(root / 'Data/261018-PCG-Plants/reports') or report.exists()
            or not output.is_relative_to(root / 'Data/261018-PCG-Plants/previews') or output.exists()):
        raise ValueError('Use new plant report and preview paths')
    if (not bpy.app.background or not bpy.data.filepath
            or bpy.context.preferences.filepaths.use_scripts_auto_execute):
        raise RuntimeError('Use a fresh background candidate with disabled autoexec')
    if not 64 <= args.size <= 1024:
        raise ValueError('Size must be between 64 and 1024')
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    candidate = Path(bpy.data.filepath)
    candidate_sha = sha(candidate)
    registry = json.loads(bpy.data.texts['PCR_Registry.json'].as_string())
    source = (root / registry['source']).resolve()
    source_sha = sha(source)
    if source_sha != registry['source_sha256'] or source_sha != ACCEPTED_SOURCE_SHA256:
        raise RuntimeError('Accepted reference identity changed')
    recipes = registry['recipes']
    if isinstance(recipes, list):
        recipes = {r['key']: r for r in recipes}
    names = tuple(sorted({recipe['source_record'][kind]
                          for recipe in recipes.values() for kind in ('wood', 'foliage')}))
    with bpy.data.libraries.load(str(source), link=False) as (available, loaded):
        if not set(names).issubset(available.objects):
            raise ValueError('Reference object names missing')
        # Blender replaces entries in the assigned list with loaded datablocks.
        # Keep the requested names separate so duplicate-name suffixes cannot
        # corrupt the source-name lookup in a candidate containing source scenes.
        loaded.objects = list(names)
    references = dict(zip(names, loaded.objects))
    source_scene = bpy.data.scenes.new('PCR_Independent_Comparison_Reference')
    for obj in references.values():
        source_scene.collection.objects.link(obj)
        obj.hide_render = obj.hide_viewport = False
    output.mkdir(parents=True, exist_ok=False)
    comparisons = []
    for key, recipe in recipes.items():
        row = recipe['source_record']
        source_transform = Matrix(recipe['source_to_local'])
        bpy.context.window.scene = source_scene
        bpy.context.view_layer.update()
        reference_wood = evaluated_mesh(references[row['wood']], source_transform @ references[row['wood']].matrix_world)
        reference_leaf = evaluated_mesh(references[row['foliage']], source_transform @ references[row['foliage']].matrix_world)
        leaf_material = references[row['foliage']].active_material
        images = [n.image for n in leaf_material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
        if not images:
            raise ValueError('Reference B-opacity image missing on ' + key)
        source_image = next((im for im in images if im.name.split('.')[0] == row['atlas']['name'].split('.')[0]), images[0])
        mask = opacity_image(source_image)
        mask_sha = hashlib.sha256(mask.tobytes()).hexdigest()
        bpy.context.window.scene = bpy.data.scenes[recipe.get('scene', 'PCR_' + key)]
        obj = bpy.data.objects[recipe.get('object', 'PCR_' + key)]
        baseline = {'Height Scale': 1., 'Width Scale': 1., 'Trunk Scale': 1.,
                    'Structure Variation': 0., 'Foliage Variation': 0.,
                    'Foliage Density': 1., 'Source Shape': 1.,
                    'Foliage Scale': 1., 'Smooth Normal': False, 'Show Foliage': True}
        tree = obj.modifiers['Reverse Tree'].node_group
        if any(socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.name == 'Source Profile'
               for socket in tree.interface.items_tree):
            baseline['Source Profile'] = 1.
        generated_wood = output_mesh(obj, 'Stems', baseline)
        generated_leaf = output_mesh(obj, 'Foliage', baseline)
        combined_source = np.concatenate((reference_wood['vertices'], reference_leaf['vertices']))
        reference_height = float(np.ptp(combined_source[:, 2]))
        record = {'key': key, 'object': obj.name, 'baseline_inputs': baseline,
                  'reference_wood': {'vertices': len(reference_wood['vertices']), 'triangles': len(reference_wood['triangles'])},
                  'generated_wood': {'vertices': len(generated_wood['vertices']), 'triangles': len(generated_wood['triangles'])},
                  'reference_foliage': {'vertices': len(reference_leaf['vertices']), 'triangles': len(reference_leaf['triangles'])},
                  'generated_foliage': {'vertices': len(generated_leaf['vertices']), 'triangles': len(generated_leaf['triangles'])},
                  'silhouette': silhouette_metrics(reference_wood, reference_leaf, generated_wood, generated_leaf,
                                                   mask, args.size, output / key),
                  'wood_surface_fit': surface_distance(reference_wood, generated_wood, reference_height),
                  'foliage_surface_fit': surface_distance(reference_leaf, generated_leaf, reference_height),
                  'foliage_position_uv_corners': foliage_corner_equivalence(reference_leaf, generated_leaf,
                                                                           reference_height * 1e-5 + 1e-6)}
        record['foliage_baseline_reconstruction'] = {
            'exact_within_reported_tolerance': (
                len(reference_leaf['vertices']) == len(generated_leaf['vertices'])
                and len(reference_leaf['triangles']) == len(generated_leaf['triangles'])
                and record['foliage_position_uv_corners']['equivalent_within_tolerance']),
            'scope': 'Evaluated positions, UV corner pairs and mesh counts; component ownership is checked separately by validate_reverse',
            'shader_or_art_approval': False}
        record['foliage_material_provenance'] = {
            'reference_opacity_image': source_image.name, 'reference_B_pixels_sha256': mask_sha,
            'evaluated_material_images': generated_leaf['material_images'],
            'reference_B_image_present_in_evaluated_material': any(
                row['B_pixels_sha256'] == mask_sha for row in generated_leaf['material_images']),
            'scope': 'Image pixel identity and connected image outputs; silhouette raster deliberately uses the accepted reference mask, not a shader render',
            'shader_or_art_approval': False}
        comparisons.append(record)
        print('__PCR_COMPARED__ ' + key + ' IoU=' + str(record['silhouette']['mean_combined_iou']), flush=True)
    unchanged = sha(candidate) == candidate_sha and sha(source) == source_sha
    result = {'schema': 'pcg-plants.reverse-structural-comparison.v1',
              'candidate': str(candidate), 'candidate_sha256': candidate_sha,
              'source': str(source), 'source_sha256': source_sha,
              'reader_sha256': sha(__file__), 'blender': bpy.app.version_string,
              'saved_blend': False, 'input_files_unchanged': unchanged,
              'structural_comparisons': comparisons,
              'art_approval': 'pending artist review; no automatic threshold',
              'scope': 'Finite baseline surface samples and fixed-reference orthographic alpha silhouettes; no shading parity claim'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    if not unchanged:
        raise RuntimeError('An input file changed during read-only comparison')


if __name__ == '__main__':
    main()
