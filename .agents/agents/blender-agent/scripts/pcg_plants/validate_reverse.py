"""Independently reopen and probe the native reverse-tree parameter contract.

This reader imports no builder or extraction implementation. Its finite numeric
checks establish deterministic behavior and attachment evidence, while the
separate compare_reverse reader reports baseline similarity and review images.
It never saves a blend and refuses existing report paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np


SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import assign_parameters, parameters
from pcg.core.signatures import tree_signature

INPUTS = ('Height Scale', 'Width Scale', 'Trunk Scale', 'Structure Seed', 'Structure Variation',
          'Foliage Seed', 'Foliage Variation', 'Foliage Density', 'Source Shape',
          'Foliage Scale', 'Debug View', 'Smooth Normal', 'Normal Scale', 'Show Foliage')
OUTPUTS = ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts', 'Family Instances')
DEBUG = ('Shaded', 'Flat Color', 'Silhouette', 'Normals', 'Carrier')
ACCEPTED_SOURCE_SHA256 = '3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb'
PERSONAL_SOURCE_SHA256 = '25249c600bb51e179ec1b6c549dff87c170e25a360bd2e9de87d8be8276a4395'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(values):
    return hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


def attribute_array(attribute):
    definition = {'FLOAT_VECTOR': (3, 'vector', np.float32), 'FLOAT_COLOR': (4, 'color', np.float32),
                  'BYTE_COLOR': (4, 'color', np.float32), 'FLOAT2': (2, 'vector', np.float32),
                  'FLOAT': (1, 'value', np.float32), 'INT': (1, 'value', np.int32),
                  'BOOLEAN': (1, 'value', np.int32)}.get(attribute.data_type)
    if definition is None:
        return None
    width, field, dtype = definition
    values = np.empty(len(attribute.data) * width, dtype=dtype)
    attribute.data.foreach_get(field, values)
    return values if width == 1 else values.reshape((-1, width))


def record_mesh(mesh):
    coordinates = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coordinates)
    coordinates = coordinates.reshape((-1, 3))
    mesh.calc_loop_triangles()
    triangles = np.asarray([t.vertices[:] for t in mesh.loop_triangles], dtype=np.int32).reshape((-1, 3))
    edges = np.asarray([edge.vertices[:] for edge in mesh.edges], dtype=np.int32).reshape((-1, 2))
    attrs = {}
    summaries = {}
    for attribute in mesh.attributes:
        if attribute.name.startswith('.'):
            continue
        values = attribute_array(attribute)
        if values is not None:
            attrs[attribute.name] = values
            summaries[attribute.name] = {'domain': attribute.domain, 'type': attribute.data_type,
                                         'count': len(values), 'finite': bool(np.isfinite(values).all()),
                                         'sha256': digest(values)}
    uv = {}
    for layer in mesh.uv_layers:
        values = np.empty(len(layer.data) * 2, dtype=np.float32)
        layer.data.foreach_get('uv', values)
        uv[layer.name] = values.reshape((-1, 2))
    signature = hashlib.sha256(coordinates.tobytes() + triangles.tobytes())
    for name, values in uv.items():
        signature.update(name.encode())
        signature.update(values.tobytes())
    return {'co': coordinates, 'triangles': triangles, 'edges': edges, 'attrs': attrs, 'uv': uv,
            'public': {'vertices': len(coordinates), 'edges': len(mesh.edges),
                       'triangles': len(triangles), 'polygons': len(mesh.polygons),
                       'geometry_sha256': signature.hexdigest(),
                       'coordinates_finite': bool(np.isfinite(coordinates).all()),
                       'bbox_min': coordinates.min(axis=0).tolist() if len(coordinates) else [],
                       'bbox_max': coordinates.max(axis=0).tolist() if len(coordinates) else [],
                       'attributes': summaries,
                       'uv_layers': {n: {'loops': len(v), 'finite': bool(np.isfinite(v).all()), 'sha256': digest(v)}
                                     for n, v in uv.items()}}}


def route(tree, name):
    output = next(n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput' and n.is_active_output)
    socket = output.inputs.get(name)
    if socket is None or len(socket.links) != 1:
        raise ValueError('Expected exactly one link to ' + name)
    upstream = socket.links[0].from_socket
    for link in list(output.inputs[0].links):
        tree.links.remove(link)
    realized = tree.nodes.new('GeometryNodeRealizeInstances')
    separated = tree.nodes.new('GeometryNodeSeparateComponents')
    curves = tree.nodes.new('GeometryNodeCurveToMesh')
    points = tree.nodes.new('GeometryNodePointsToVertices')
    joined = tree.nodes.new('GeometryNodeJoinGeometry')
    tree.links.new(upstream, realized.inputs['Geometry'])
    tree.links.new(realized.outputs['Geometry'], separated.inputs['Geometry'])
    tree.links.new(separated.outputs['Mesh'], joined.inputs['Geometry'])
    tree.links.new(separated.outputs['Curve'], curves.inputs['Curve'])
    tree.links.new(curves.outputs['Mesh'], joined.inputs['Geometry'])
    tree.links.new(separated.outputs['Point Cloud'], points.inputs['Points'])
    tree.links.new(points.outputs['Mesh'], joined.inputs['Geometry'])
    tree.links.new(joined.outputs['Geometry'], output.inputs[0])


class Probe:
    def __init__(self, obj):
        self.obj = obj
        self.modifier = obj.modifiers['Reverse Tree']
        self.original = self.modifier.node_group
        self.defaults = parameters(self.modifier)
        self.records = []

    def take(self, label, output, changes=None):
        tree = self.original.copy()
        started = time.perf_counter()
        try:
            route(tree, output)
            self.modifier.node_group = tree
            assign_parameters(self.modifier, self.defaults, defaults=False)
            if changes:
                assign_parameters(self.modifier, changes, defaults=False)
            actual = parameters(self.modifier)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            graph.update()
            evaluated = self.obj.evaluated_get(graph)
            mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
            try:
                record = record_mesh(mesh)
            finally:
                evaluated.to_mesh_clear()
            record['public'].update(label=label, output=output, parameters=actual,
                                    seconds=time.perf_counter() - started)
            self.records.append(record['public'])
            return record
        finally:
            self.modifier.node_group = self.original
            assign_parameters(self.modifier, self.defaults, defaults=False)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            bpy.data.node_groups.remove(tree)


def same(a, b):
    return a['public']['geometry_sha256'] == b['public']['geometry_sha256']


def point_ids(record):
    for name in ('pcr_host_id', 'pcr_component', 'pcr_component_id', 'pcr_group', 'pt_host_id'):
        if name in record['attrs']:
            return name, set(map(int, record['attrs'][name]))
    return None, set()


def affine_residual(reference, generated):
    """Reject a sole global affine transform as evidence of branch variation."""
    a, b = reference['co'].astype(float), generated['co'].astype(float)
    if a.shape != b.shape or len(a) < 5:
        return {'comparable': False, 'reason': 'Point correspondence unavailable'}
    for name in ('pcr_axis', 'pcr_node'):
        if name in reference['attrs'] and not np.array_equal(reference['attrs'][name], generated['attrs'].get(name)):
            return {'comparable': False, 'reason': 'Point identities changed: ' + name}
    design = np.column_stack((a, np.ones(len(a))))
    transform, _, rank, _ = np.linalg.lstsq(design, b, rcond=None)
    distances = np.linalg.norm(design @ transform - b, axis=1)
    scale = max(float(np.linalg.norm(np.ptp(a, axis=0))), 1e-9)
    return {'comparable': True, 'points': len(a), 'design_rank': int(rank),
            'rms': float(np.sqrt(np.mean(distances ** 2))),
            'maximum': float(distances.max()),
            'rms_over_reference_diagonal': float(np.sqrt(np.mean(distances ** 2)) / scale),
            'scope': 'Same-identity sample positions after best global affine fit; finite check of relative structure change'}


def attachment_distance(reference_skeleton, changed_skeleton, reference_hosts, changed_hosts):
    """Measure host distance to the same reference-nearest scaffold segment.

    Reverse structure variation rotates each measured axis rigidly about its
    parent anchor. Thus a host's explicit source offset must keep its length.
    The segment and interpolation parameter are selected from the reference,
    rather than choosing a new convenient nearest segment after deformation.
    """
    edges = reference_skeleton['edges']
    if (not len(edges) or reference_skeleton['co'].shape != changed_skeleton['co'].shape
            or reference_hosts['co'].shape != changed_hosts['co'].shape
            or not np.array_equal(edges, changed_skeleton['edges'])):
        return {'comparable': False, 'reason': 'Scaffold or host topology changed'}
    for name in ('pcr_host_id', 'pcr_component'):
        if name in reference_hosts['attrs'] and not np.array_equal(reference_hosts['attrs'][name], changed_hosts['attrs'].get(name)):
            return {'comparable': False, 'reason': 'Host identities changed: ' + name}
    a, b = reference_skeleton['co'][edges[:, 0]], reference_skeleton['co'][edges[:, 1]]
    na, nb = changed_skeleton['co'][edges[:, 0]], changed_skeleton['co'][edges[:, 1]]
    delta = (b - a).astype(float)
    length2 = np.einsum('ij,ij->i', delta, delta)
    errors = []
    for point, changed in zip(reference_hosts['co'], changed_hosts['co']):
        t = np.clip(np.einsum('ij,ij->i', point - a, delta) / np.maximum(length2, 1e-20), 0., 1.)
        anchors = a + delta * t[:, None]
        distance = np.linalg.norm(point - anchors, axis=1)
        selected = int(np.argmin(distance))
        changed_anchor = na[selected] + (nb[selected] - na[selected]) * t[selected]
        errors.append(abs(float(np.linalg.norm(changed - changed_anchor)) - float(distance[selected])))
    return {'comparable': True, 'hosts': len(errors),
            'maximum_offset_length_error': max(errors, default=0.),
            'mean_offset_length_error': float(np.mean(errors)) if errors else 0.,
            'scope': 'Offset length to fixed nearest reference scaffold segment; not proof of botanical attachment semantics'}


def seam_pairs(foliage):
    """Identify only coincident corners inside measured shared-UV groups."""
    families, instances = foliage['families'], foliage['family_instances']
    by_component = {int(row['component_index']): row for row in instances}
    pairs = []
    for left, right in foliage.get('seam_adjacency', []):
        left_row, right_row = by_component[int(left)], by_component[int(right)]
        def source_points(row):
            family = families[int(row['family_index'])]
            points = np.asarray(family['vertices'], dtype=float)
            points += np.asarray(row.get('vertex_offsets', np.zeros_like(points)), dtype=float)
            matrix = np.asarray(row['matrix'], dtype=float)
            return points @ matrix[:3, :3].T + matrix[:3, 3]
        left_points, right_points = source_points(left_row), source_points(right_row)
        for i, p in enumerate(left_points):
            for j, q in enumerate(right_points):
                if np.linalg.norm(p - q) <= 2e-5:
                    pairs.append(((int(left), i), (int(right), j)))
    return pairs


def seam_error(record, pairs):
    components, vertices = record['attrs'].get('pcr_component'), record['attrs'].get('pcr_vertex')
    if components is None or vertices is None:
        return {'comparable': False, 'reason': 'Missing component/vertex identities'}
    points = {(int(component), int(vertex)): point for component, vertex, point in zip(components, vertices, record['co'])}
    errors, partial = [], 0
    for left, right in pairs:
        if (left in points) != (right in points):
            partial += 1
        if left in points and right in points:
            errors.append(float(np.linalg.norm(points[left] - points[right])))
    return {'comparable': True, 'measured_pairs': len(pairs), 'surviving_pairs': len(errors),
            'partially_deleted_pairs': partial, 'maximum_gap': max(errors, default=0.)}


def runtime_objects(tree, seen=None):
    seen = set() if seen is None else seen
    if tree in seen:
        return set()
    seen.add(tree)
    result = set()
    for node in tree.nodes:
        if node.bl_idname == 'GeometryNodeObjectInfo' and node.inputs.get('Object'):
            obj = node.inputs['Object'].default_value
            if obj:
                result.add(obj.name)
        if node.bl_idname == 'GeometryNodeCollectionInfo' and node.inputs.get('Collection'):
            collection = node.inputs['Collection'].default_value
            if collection:
                result.update(obj.name for obj in collection.all_objects)
        if node.type == 'GROUP' and node.node_tree:
            result.update(runtime_objects(node.node_tree, seen))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--asset', action='append')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report = (ROOT / args.report).resolve()
    if not report.is_relative_to(ROOT / 'Data/261018-PCG-Plants/reports') or report.exists():
        raise ValueError('Use a new plant report path')
    if (not bpy.app.background or not bpy.data.filepath
            or bpy.context.preferences.filepaths.use_scripts_auto_execute):
        raise RuntimeError('Use a fresh background candidate with disabled autoexec')
    candidate = Path(bpy.data.filepath)
    before = sha(candidate)
    registry = json.loads(bpy.data.texts['PCR_Registry.json'].as_string())
    source = (ROOT / registry['source']).resolve()
    source_before = sha(source)
    checks, snapshots = [], {}
    def check(name, condition, evidence=None):
        checks.append({'name': name, 'passed': bool(condition), 'evidence': evidence})
    check('source.accepted_identity', source_before == registry['source_sha256'] == ACCEPTED_SOURCE_SHA256)
    check('registry.schema', registry.get('schema') == 'pcg-plants.reverse-assets.v1')
    personal = (ROOT / registry['personal_source']['path']).resolve()
    personal_before = sha(personal)
    check('personal_geotree.accepted_identity', personal_before == registry['personal_source']['sha256'] == PERSONAL_SOURCE_SHA256)
    with bpy.data.libraries.load(str(personal), link=False) as (available, loaded):
        loaded.node_groups = ['Smooth Normal']
    source_smooth = loaded.node_groups[0]
    candidate_smooth = bpy.data.node_groups[registry['smooth_group']]
    check('personal_smooth_normal.graph_preserved', tree_signature(source_smooth) == tree_signature(candidate_smooth),
          {'source_nodes': len(source_smooth.nodes), 'source_links': len(source_smooth.links),
           'candidate_nodes': len(candidate_smooth.nodes), 'candidate_links': len(candidate_smooth.links),
           'source_signature': tree_signature(source_smooth), 'candidate_signature': tree_signature(candidate_smooth)})
    measured_foliage = {}
    for path, expected_sha in registry.get('measurements', {}).items():
        measurement = (ROOT / path).resolve()
        check('measurement.identity.' + path, sha(measurement) == expected_sha)
        content = json.loads(measurement.read_text(encoding='utf-8'))
        for asset in content.get('assets', []):
            if 'families' in asset and 'family_instances' in asset:
                measured_foliage[asset['key']] = asset
    recipes = registry['recipes']
    if isinstance(recipes, list):
        recipes = {r['key']: r for r in recipes}
    check('four_accepted_asset_templates', set(recipes) == {'Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B'})
    for key, recipe in recipes.items():
        if args.asset and key not in args.asset:
            continue
        bpy.context.window.scene = bpy.data.scenes[recipe.get('scene', 'PCR_' + key)]
        obj = bpy.data.objects[recipe.get('object', 'PCR_' + key)]
        probe = Probe(obj)
        tree = probe.original
        inputs = {s.name for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}
        outputs = {s.name for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT'}
        check(key + '.input_contract', set(INPUTS).issubset(inputs), sorted(inputs))
        check(key + '.output_contract', set(OUTPUTS).issubset(outputs), sorted(outputs))
        check(key + '.no_object_runtime_driver', obj.animation_data is None or not obj.animation_data.drivers)
        check(key + '.modifier_input_is_point_scaffold', obj.type == 'MESH' and len(obj.data.polygons) == 0,
              {'object_type': obj.type, 'raw_vertices': len(obj.data.vertices) if obj.type == 'MESH' else None,
               'raw_polygons': len(obj.data.polygons) if obj.type == 'MESH' else None})
        source_names = {recipe['source_record'][kind] for kind in ('wood', 'foliage')}
        references = runtime_objects(tree)
        check(key + '.no_whole_source_object_runtime_input', not references.intersection(source_names), sorted(references))
        foliage_measurement = measured_foliage[key]
        families = foliage_measurement['families']
        family_instances = foliage_measurement['family_instances']
        runtime_meshes = {name: {'vertices': len(bpy.data.objects[name].data.vertices),
                                'polygons': len(bpy.data.objects[name].data.polygons)}
                          for name in references if bpy.data.objects[name].type == 'MESH'}
        max_family_faces = max(len(family['faces']) for family in families)
        check(key + '.runtime_meshes_are_scaffolds_or_component_templates',
              all(row['polygons'] <= max_family_faces for row in runtime_meshes.values()), runtime_meshes)
        check(key + '.reusable_families', 0 < len(families) < len(family_instances),
              {'families': len(families), 'measured_components': len(family_instances)})
        baseline = {'Height Scale': 1., 'Width Scale': 1., 'Trunk Scale': 1.,
                    'Structure Variation': 0., 'Foliage Variation': 0., 'Foliage Density': 1.,
                    'Foliage Scale': 1., 'Source Shape': 1., 'Smooth Normal': False,
                    'Debug View': 'Shaded', 'Show Foliage': True}
        if 'Source Profile' in inputs:
            baseline['Source Profile'] = 1.
        base = {output: probe.take('baseline', output, baseline) for output in OUTPUTS[:5]}
        for output, record in base.items():
            p = record['public']
            check(key + '.' + output + '.finite_nonempty', p['vertices'] > 0 and p['coordinates_finite'], p)
            check(key + '.' + output + '.attributes_finite', all(a['finite'] for a in p['attributes'].values()))
        component_attr = base['Foliage']['attrs'].get('pcr_component')
        vertex_attr = base['Foliage']['attrs'].get('pcr_vertex')
        check(key + '.component_vertex_identity_attributes', component_attr is not None and vertex_attr is not None)
        if component_attr is not None and vertex_attr is not None:
            expected_pairs = {(int(instance['component_index']), vertex)
                              for instance in family_instances
                              for vertex in range(len(families[int(instance['family_index'])]['vertices']))}
            actual_pairs = [(int(component), int(vertex)) for component, vertex in zip(component_attr, vertex_attr)]
            check(key + '.every_component_vertex_owned_exactly_once',
                  len(actual_pairs) == len(set(actual_pairs)) and set(actual_pairs) == expected_pairs,
                  {'actual': len(actual_pairs), 'unique': len(set(actual_pairs)), 'expected': len(expected_pairs)})
        repeat = probe.take('baseline-repeat', 'Geometry', baseline)
        check(key + '.baseline_repeat', same(base['Geometry'], repeat))
        zero_seed = probe.take('zero-variation-seed', 'Geometry', dict(baseline, **{'Structure Seed': 37, 'Foliage Seed': 41}))
        check(key + '.zero_variation_seed_preserves_baseline', same(base['Geometry'], zero_seed))
        structural = dict(baseline, **{'Structure Variation': .3, 'Structure Seed': 19})
        changed = {output: probe.take('structure', output, structural) for output in ('Skeleton Curves', 'Hosts', 'Stems', 'Foliage')}
        for output in changed:
            check(key + '.structure_changes_' + output, not same(base[output], changed[output]))
            check(key + '.structure_finite_' + output, changed[output]['public']['coordinates_finite'])
        structure_repeat = probe.take('structure-repeat', 'Skeleton Curves', structural)
        check(key + '.structure_seed_repeat', same(changed['Skeleton Curves'], structure_repeat))
        structure_other = probe.take('structure-other-seed', 'Skeleton Curves', dict(structural, **{'Structure Seed': 23}))
        check(key + '.structure_seed_changes_relative_shape', not same(changed['Skeleton Curves'], structure_other))
        relative = affine_residual(base['Skeleton Curves'], changed['Skeleton Curves'])
        check(key + '.structure_changes_beyond_global_affine_transform',
              relative.get('comparable') and relative.get('rms_over_reference_diagonal', 0.) > 1e-5, relative)
        attachment = attachment_distance(base['Skeleton Curves'], changed['Skeleton Curves'], base['Hosts'], changed['Hosts'])
        diagonal = max(float(np.linalg.norm(np.ptp(base['Skeleton Curves']['co'], axis=0))), 1.)
        check(key + '.host_source_offset_length_preserved', attachment.get('comparable')
              and attachment.get('maximum_offset_length_error', float('inf')) < diagonal * 3e-5, attachment)
        foliar = dict(baseline, **{'Foliage Variation': .3, 'Foliage Seed': 29})
        foliage_changed = probe.take('foliage-seed', 'Foliage', foliar)
        wood_unaffected = probe.take('foliage-seed', 'Stems', foliar)
        check(key + '.foliage_seed_changes_foliage', not same(base['Foliage'], foliage_changed))
        check(key + '.foliage_seed_preserves_wood', same(base['Stems'], wood_unaffected))
        foliage_repeat = probe.take('foliage-repeat', 'Foliage', foliar)
        check(key + '.foliage_seed_repeat', same(foliage_changed, foliage_repeat))
        foliage_other = probe.take('foliage-other-seed', 'Foliage', dict(foliar, **{'Foliage Seed': 31}))
        check(key + '.foliage_seed_changes_relative_clusters', not same(foliage_changed, foliage_other))
        foliage_relative = affine_residual(base['Foliage'], foliage_changed)
        check(key + '.foliage_changes_beyond_global_affine_transform',
              foliage_relative.get('comparable') and foliage_relative.get('rms_over_reference_diagonal', 0.) > 1e-5,
              foliage_relative)
        scaled = dict(structural, **{'Height Scale': 1.2, 'Width Scale': .8})
        scale_points = {output: probe.take('dimensions', output, scaled) for output in ('Skeleton Curves', 'Hosts')}
        check(key + '.dimensions_change_skeleton', not same(base['Skeleton Curves'], scale_points['Skeleton Curves']))
        check(key + '.dimensions_change_hosts', not same(base['Hosts'], scale_points['Hosts']))
        thicker = probe.take('trunk-scale', 'Stems', dict(baseline, **{'Trunk Scale': 1.4}))
        check(key + '.trunk_scale_changes_wood', not same(base['Stems'], thicker))
        thick_skeleton = probe.take('trunk-scale', 'Skeleton Curves', dict(baseline, **{'Trunk Scale': 1.4}))
        check(key + '.trunk_scale_preserves_centerlines', same(base['Skeleton Curves'], thick_skeleton))
        if 'Source Profile' in inputs:
            circular = dict(baseline, **{'Source Profile': 0.})
            circle = {output: probe.take('circle-profile', output, circular)
                      for output in ('Stems', 'Skeleton Curves', 'Foliage')}
            check(key + '.source_profile_changes_wood', not same(base['Stems'], circle['Stems']))
            check(key + '.source_profile_preserves_skeleton', same(base['Skeleton Curves'], circle['Skeleton Curves']))
            check(key + '.source_profile_preserves_foliage', same(base['Foliage'], circle['Foliage']))
            circle_repeat = probe.take('circle-profile-repeat', 'Stems', circular)
            measured_repeat = probe.take('measured-profile-repeat', 'Stems', baseline)
            check(key + '.source_profile_circle_repeat', same(circle['Stems'], circle_repeat))
            check(key + '.source_profile_measured_repeat', same(base['Stems'], measured_repeat))
        empty = probe.take('density-zero', 'Foliage', dict(baseline, **{'Foliage Density': 0.}))
        check(key + '.density_zero_no_foliage', empty['public']['vertices'] == 0)
        half = probe.take('density-half', 'Hosts', dict(baseline, **{'Foliage Density': .5}))
        half_foliage = probe.take('density-half', 'Foliage', dict(baseline, **{'Foliage Density': .5}))
        half_repeat = probe.take('density-half-repeat', 'Hosts', dict(baseline, **{'Foliage Density': .5}))
        check(key + '.density_repeat', same(half, half_repeat))
        id_name, full_ids = point_ids(base['Hosts'])
        _, half_ids = point_ids(half)
        check(key + '.density_stable_identity_attribute', id_name is not None, id_name)
        if id_name is not None:
            check(key + '.density_half_subset', bool(half_ids) and half_ids < full_ids,
                  {'attribute': id_name, 'full': len(full_ids), 'half': len(half_ids)})
        pairs = seam_pairs(foliage_measurement)
        for label, record in [('baseline', base['Foliage']), ('structure', changed['Foliage']),
                              ('foliage-variation', foliage_changed), ('half-density', half_foliage)]:
            evidence = seam_error(record, pairs)
            check(key + '.shared_uv_seams_coherent_' + label, evidence.get('comparable')
                  and evidence['partially_deleted_pairs'] == 0
                  and evidence['maximum_gap'] < diagonal * 3e-5, evidence)
        for mode in DEBUG:
            debug = probe.take('debug-' + mode, 'Foliage', dict(baseline, **{'Debug View': mode}))
            check(key + '.debug_geometry_' + mode, same(base['Foliage'], debug))
        smooth = probe.take('smooth-on', 'Foliage', dict(baseline, **{'Smooth Normal': True}))
        check(key + '.smooth_preserves_geometry', same(base['Foliage'], smooth))
        hidden = probe.take('show-foliage-off', 'Geometry', dict(baseline, **{'Show Foliage': False}))
        check(key + '.hide_foliage_matches_wood', same(base['Stems'], hidden))
        family = probe.take('source-shape-zero', 'Foliage', dict(baseline, **{'Source Shape': 0.}))
        residual_max = max((float(instance.get('measured_deformation_max', 0.)) for instance in family_instances), default=0.)
        check(key + '.source_residual_shape_live', residual_max < 1e-6 or not same(base['Foliage'], family),
              {'measured_residual_max': residual_max, 'geometry_changed': not same(base['Foliage'], family)})
        snapshots[key] = {'defaults': probe.defaults, 'snapshots': probe.records}
        print('__PCR_VALIDATED__ ' + key, flush=True)
    check('candidate.unchanged', sha(candidate) == before)
    check('source.unchanged', sha(source) == source_before)
    check('personal_geotree.unchanged', sha(personal) == personal_before)
    result = {'schema': 'pcg-plants.reverse-validation.v1', 'candidate': str(candidate),
              'candidate_sha256': before, 'source': str(source), 'source_sha256': source_before,
              'reader_sha256': sha(__file__), 'blender': bpy.app.version_string,
              'saved_blend': False, 'passed': all(c['passed'] for c in checks),
              'checks': checks, 'snapshots': snapshots,
              'scope': 'Finite saved native GN behavior probes; independent structural comparison and artist review are separate',
              'art_approval': 'not established by numeric validation'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print('__PCR_QA__ %d/%d' % (sum(c['passed'] for c in checks), len(checks)), flush=True)
    if not result['passed']:
        raise RuntimeError('Reverse tree validation failed; inspect ' + str(report))


if __name__ == '__main__':
    main()
