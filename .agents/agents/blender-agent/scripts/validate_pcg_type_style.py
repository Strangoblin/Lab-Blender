"""Independent, read-only saved-file audit of the type/style recipe router.

Checks integration equivalence against the two accepted native engines, rather
than rebuilding recipes or re-certifying their entire historical geometry pool.
Temporary output probes and parameter changes remain in memory; no blend save.
"""
import argparse
from array import array
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pcg_type_style as C
from compact_pcg_parameters import preservation_signature, tree_signature
from validate_architecture_references import _components
from validate_building_pcg import audit_node_trees, interface_sockets, refresh
from validate_building_expansion import connected_components
from validate_pcg_structures import topology

INPUT_TYPES = {
    'Building Type': 'NodeSocketMenu', 'Style': 'NodeSocketMenu',
    'Typology': 'NodeSocketInt', 'Width': 'NodeSocketFloat',
    'Depth': 'NodeSocketFloat', 'Floors': 'NodeSocketInt',
    'Floor Height': 'NodeSocketFloat', 'Roof Height': 'NodeSocketFloat',
    'Units': 'NodeSocketInt', 'Surface Seed': 'NodeSocketInt',
    'Structure Seed': 'NodeSocketInt',
}
CATALOG_PREFIX = 'pcg_catalog_'
STATE_FIELDS = ('type', 'style', 'requested_typology', 'typology',
                'recipe_id', 'fallback', 'valid')


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, name, passed, details=None):
        row = dict(name=name, passed=bool(passed))
        if details is not None:
            row['details'] = details
        self.rows.append(row)
        if not passed:
            print('__TYPE_STYLE_FAIL__ ' + name, flush=True)


def record_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def attribute_values(attr):
    if attr.data_type in ('FLOAT_VECTOR', 'FLOAT_COLOR', 'BYTE_COLOR',
                          'QUATERNION', 'FLOAT4X4'):
        field = {'FLOAT_VECTOR': 'vector', 'FLOAT_COLOR': 'color',
                 'BYTE_COLOR': 'color', 'QUATERNION': 'value',
                 'FLOAT4X4': 'value'}[attr.data_type]
        return [list(getattr(datum, field)) for datum in attr.data]
    return [datum.value for datum in attr.data]


def stable_component_records(bm, degenerate_area=1e-9, inclusive=True):
    """Deterministic comparison metrics; validity uses the accepted gates.

    Vertex coordinates are float32 mesh inputs, promoted to Python double.
    Local origins and oriented face-fan terms use stable indices and math.fsum,
    avoiding the accepted helpers' random set order in float32 Vector addition.
    """
    result = []
    for index, (vertices, edges, faces) in enumerate(connected_components(bm)):
        ordered = sorted(vertices, key=lambda vertex: vertex.index)
        center = tuple(math.fsum(float(vertex.co[axis]) for vertex in ordered) / len(ordered)
                       for axis in range(3))
        terms = []
        for face in sorted(faces, key=lambda item: item.index):
            coordinates = [tuple(float(loop.vert.co[axis]) - center[axis] for axis in range(3))
                           for loop in face.loops]
            a = coordinates[0]
            for offset in range(1, len(coordinates) - 1):
                b, c = coordinates[offset], coordinates[offset + 1]
                cross = (b[1] * c[2] - b[2] * c[1],
                         b[2] * c[0] - b[0] * c[2],
                         b[0] * c[1] - b[1] * c[0])
                terms.append(math.fsum(a[axis] * cross[axis] for axis in range(3)) / 6.)
        result.append(dict(id=index, vertices=len(vertices), faces=len(faces),
                           volume=math.fsum(terms),
                           nonmanifold=sum(not edge.is_manifold for edge in edges),
                           winding=sum(edge.is_manifold and not edge.is_contiguous for edge in edges),
                           degenerate=sum((face.calc_area() <= degenerate_area
                                           if inclusive else face.calc_area() < degenerate_area)
                                          for face in faces),
                           euler=len(vertices) - len(edges) + len(faces)))
    return result


def stabilize_topology(mesh, data):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    try:
        stable = stable_component_records(bm)
        # Both traverse the same graph with connected_components' index order.
        # Keep every accepted discrete metric; replace only comparison volume.
        assert len(stable) == len(data['components'])
        for existing, computed in zip(data['components'], stable):
            assert existing['vertices'] == computed['vertices'] and existing['faces'] == computed['faces']
            existing['volume'] = computed['volume']
        data['volume_comparison_method'] = 'Stable-index local-origin face-fan integration with Python double precision and math.fsum; accepted validity gates use their original signed-volume method'
        return data
    finally:
        bm.free()


def batch2_attachment_topology(mesh):
    """Reuse the accepted second-batch gate for independent closed attachments.

    Its source audit permits position-coincident contacts between separately
    closed attachments. Coordinate duplicate counts remain exact diagnostics;
    the routed output must still match the accepted source mesh fingerprint.
    The body uses the stricter single-envelope/duplicate-skin gate separately.
    """
    diagnostics = topology(mesh, single=False)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    try:
        components = _components(bm)
        errors = []
        nonmanifold = sum(not edge.is_manifold for edge in bm.edges)
        winding = sum(edge.is_manifold and not edge.is_contiguous for edge in bm.edges)
        degenerate = sum(face.calc_area() < 1e-10 for face in bm.faces)
        loose = sum(not vertex.link_faces for vertex in bm.verts)
        if not mesh.polygons:
            errors.append('Empty geometry')
        if not all(math.isfinite(float(c)) for vertex in mesh.vertices for c in vertex.co):
            errors.append('Nonfinite coordinate')
        if nonmanifold or winding or degenerate or loose:
            errors.append('Nonclosed, inconsistent, degenerate or loose attachment geometry')
        for index, component in enumerate(components):
            volume = component['signed_volume_m3']
            if not component['closed'] or not math.isfinite(volume) or volume <= 1e-11:
                errors.append('Nonclosed or nonpositive attachment component ' + str(index))
        records = stable_component_records(bm, degenerate_area=1e-10, inclusive=False)
        return dict(vertices=len(mesh.vertices), faces=len(mesh.polygons),
                    geometry_sha256=diagnostics['geometry_sha256'], components=records,
                    nonmanifold=nonmanifold, winding=winding, degenerate=degenerate,
                    loose=loose, errors=errors,
                    duplicate_faces=diagnostics['duplicate_faces'],
                    opposed_closed_support_contacts=diagnostics['opposed_closed_support_contacts'],
                    gate='batch2_accepted_independent_closed_attachments',
                    gate_source='validate_pcg_batch2.capture/audit_checks',
                    thresholds=dict(degenerate_area_below=1e-10,
                                    nonpositive_component_volume_at_or_below=1e-11),
                    volume_comparison_method='Stable-index local-origin face-fan integration with Python double precision and math.fsum; accepted validity gate uses validate_architecture_references._components signed_volume_m3',
                    coordinate_contacts='Diagnostic only for independent attachments; exact source fingerprint required')
    finally:
        bm.free()


def mesh_record(mesh, audited=False, single=False, batch=1):
    """Exact local geometry, material and semantic fingerprints.

    New catalogue attributes alone are excluded from source semantic equality.
    Original diagnostic and host attributes retain their exact float values.
    """
    geometry = hashlib.sha256()
    nonmaterial = hashlib.sha256()
    counts = (len(mesh.vertices), len(mesh.edges), len(mesh.polygons))
    for digest in (geometry, nonmaterial):
        digest.update(json.dumps(counts).encode('ascii'))
    for collection, field, count, kind in (
            (mesh.vertices, 'co', counts[0] * 3, 'f'),
            (mesh.edges, 'vertices', counts[1] * 2, 'i'),
            (mesh.polygons, 'loop_start', counts[2], 'i'),
            (mesh.polygons, 'loop_total', counts[2], 'i'),
            (mesh.loops, 'vertex_index', len(mesh.loops), 'i'),
            (mesh.polygons, 'use_smooth', counts[2], 'b')):
        values = array(kind, [0]) * count
        if count:
            collection.foreach_get(field, values)
        geometry.update(values.tobytes())
        nonmaterial.update(values.tobytes())
    indices = array('i', [0]) * counts[2]
    if counts[2]:
        mesh.polygons.foreach_get('material_index', indices)
    materials = [material.name if material else None for material in mesh.materials]
    geometry.update(indices.tobytes())
    geometry.update(json.dumps(materials, ensure_ascii=False).encode('utf-8'))
    attrs, catalogue = {}, {}
    for attr in mesh.attributes:
        if attr.name.startswith('.') or not attr.name.startswith('pcg'):
            continue
        values = attribute_values(attr)
        if attr.name.startswith(CATALOG_PREFIX):
            catalogue[attr.name] = values[0] if len(values) == 1 else values
        else:
            attrs[attr.name] = dict(domain=attr.domain, data_type=attr.data_type,
                                   values=values)
    result = dict(vertices=counts[0], edges=counts[1], faces=counts[2],
                  geometry_sha256=geometry.hexdigest(),
                  nonmaterial_sha256=nonmaterial.hexdigest(),
                  semantic_sha256=record_hash(attrs), catalogue=catalogue,
                  finite=all(math.isfinite(float(c)) for v in mesh.vertices for c in v.co),
                  materials_valid=all(0 <= p.material_index < len(mesh.materials)
                                      and mesh.materials[p.material_index] is not None
                                      for p in mesh.polygons),
                  material_slots=materials)
    if counts[0]:
        result['bounds'] = [[min(float(v.co[k]) for v in mesh.vertices) for k in range(3)],
                            [max(float(v.co[k]) for v in mesh.vertices) for k in range(3)]]
    if audited:
        if batch == 2 and not single:
            result['topology'] = batch2_attachment_topology(mesh)
        else:
            result['topology'] = stabilize_topology(mesh, topology(mesh, single=single))
            result['topology']['gate'] = ('batch2_strict_single_body'
                                         if batch == 2 else 'batch1_accepted_exterior')
            result['topology']['gate_source'] = 'validate_pcg_structures.topology'
            result['topology']['thresholds'] = dict(
                degenerate_area_at_or_below=1e-9,
                nonpositive_component_volume_at_or_below=1e-9)
    # The state carrier contains one semantic point, so keep original values
    # for explicit structure-state and category evidence without a large report.
    if counts[0] == 1 and not counts[2]:
        result['state'] = {key: value['values'][0]
                           for key, value in attrs.items() if value['values']}
    return result


class Probes:
    """Isolated holders avoid touching real sample/modifier socket state."""
    def __init__(self, scene):
        self.scene = scene
        self.collection = bpy.data.collections.new('__TYPE_STYLE_AUDIT_HOLDERS')
        scene.collection.children.link(self.collection)
        self.objects, self.trees, self.cache = {}, {}, {}

    def holder(self, tree, output):
        key = (tree.as_pointer(), output)
        if key not in self.objects:
            probe = tree.copy()
            probe.name = '__TYPE_STYLE_AUDIT_' + tree.name + '_' + output
            out = next(node for node in probe.nodes
                       if node.type == 'GROUP_OUTPUT' and node.is_active_output)
            source = out.inputs[output].links[0].from_socket
            for link in list(out.inputs['Geometry'].links):
                probe.links.remove(link)
            probe.links.new(source, out.inputs['Geometry'])
            mesh = bpy.data.meshes.new('__TYPE_STYLE_AUDIT_HOLDER')
            obj = bpy.data.objects.new('__TYPE_STYLE_AUDIT_' + output, mesh)
            self.collection.objects.link(obj)
            mod = obj.modifiers.new('__TYPE_STYLE_AUDIT', 'NODES')
            mod.node_group = probe
            self.objects[key] = (obj, mod)
            self.trees[key] = probe
        return self.objects[key]

    def capture(self, tree, params, output, audited=False, single=False, batch=1):
        key = (tree.as_pointer(), record_hash(params), output, audited, single, batch)
        if key in self.cache:
            return self.cache[key]
        obj, mod = self.holder(tree, output)
        C.setparams(obj, mod, params)
        dg = refresh(obj)
        ev = obj.evaluated_get(dg)
        mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True,
                                              depsgraph=dg)
        try:
            result = mesh_record(mesh, audited, single, batch)
        finally:
            bpy.data.meshes.remove(mesh)
        self.cache[key] = result
        return result

    def close(self):
        for obj, mod in self.objects.values():
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if not mesh.users:
                bpy.data.meshes.remove(mesh)
        for tree in self.trees.values():
            if not tree.users:
                bpy.data.node_groups.remove(tree)
        bpy.data.collections.remove(self.collection)


def category_expected(recipe, params, requested=None):
    typology = int(recipe['typology'])
    requested = int(params['Typology']) if requested is None else requested
    return {CATALOG_PREFIX + name: value for name, value in dict(
        type=int(recipe['type']), style=int(recipe['style']),
        requested_typology=requested, typology=typology,
        recipe_id=int(recipe['id']), fallback=int(requested != typology),
        valid=1).items()}


def comparable_topology(data):
    """Ignore only component traversal identity, retaining all actual metrics."""
    components = [dict((key, value) for key, value in component.items() if key != 'id')
                  for component in data['components']]
    fields = sorted({key for component in components for key in component if key != 'volume'})
    components.sort(key=lambda component: tuple(component[key] for key in fields)
                    + (component['volume'],))
    return dict((key, value) for key, value in data.items() if key != 'components') | {
        'components': components}


def topology_equivalent(actual, source):
    """BMesh set traversal can reorder components and volume summation.

    Mesh fingerprints, counts, closure, winding, degeneracy and contacts remain
    exact. Component IDs describe traversal order only. The sole numerical
    tolerance covers summation order for each already-positive signed volume.
    """
    lhs, rhs = comparable_topology(actual), comparable_topology(source)
    strict_equal = {key: value for key, value in lhs.items() if key != 'components'} == {
        key: value for key, value in rhs.items() if key != 'components'}
    components_equal = len(lhs['components']) == len(rhs['components'])
    if components_equal:
        for first, second in zip(lhs['components'], rhs['components']):
            metrics_equal = {key: value for key, value in first.items() if key != 'volume'} == {
                key: value for key, value in second.items() if key != 'volume'}
            volume_equal = math.isclose(first['volume'], second['volume'],
                                        rel_tol=1e-9, abs_tol=1e-9)
            if not metrics_equal or not volume_equal:
                components_equal = False
                break
    return strict_equal and components_equal, dict(
        strict_fields_equal=strict_equal, components_equal=components_equal,
        actual=lhs, source=rhs, volume_rel_tol=1e-9, volume_abs_tol=1e-9)


def equivalent(checks, probes, recipe, params, prefix, audited=False):
    source_tree = C.engine_for(recipe)
    source_values = C.source_params(recipe, params)
    actual, source = {}, {}
    for output in C.OUTPUTS:
        geometry_audit = audited and output in ('Body Shell', 'Essential Structure', 'Surface')
        single = output == 'Body Shell'
        actual[output] = probes.capture(bpy.data.node_groups[C.MASTER], params,
                                        output, geometry_audit, single, int(recipe['batch']))
        source[output] = probes.capture(source_tree, source_values, output,
                                        geometry_audit, single, int(recipe['batch']))
        lhs, rhs = actual[output], source[output]
        checks.add(prefix + '/' + output + '/source_geometry_exact',
                   lhs['geometry_sha256'] == rhs['geometry_sha256'],
                   dict(actual=lhs['geometry_sha256'], source=rhs['geometry_sha256']))
        checks.add(prefix + '/' + output + '/original_semantics_exact',
                   lhs['semantic_sha256'] == rhs['semantic_sha256'])
        checks.add(prefix + '/' + output + '/finite', lhs['finite'])
        if lhs['faces']:
            checks.add(prefix + '/' + output + '/materials_valid', lhs['materials_valid'])
        if geometry_audit:
            checks.add(prefix + '/' + output + '/topology_valid',
                       not lhs['topology']['errors'], lhs['topology'])
            same, topology_details = topology_equivalent(lhs['topology'], rhs['topology'])
            checks.add(prefix + '/' + output + '/topology_matches_source',
                       same, topology_details)
    expected = category_expected(recipe, params)
    found = actual['Resolved State']['catalogue']
    checks.add(prefix + '/resolved_catalogue',
               all(found.get(name) == value for name, value in expected.items()),
               dict(expected=expected, actual=found))
    return actual


def sample_record(catalog, rid):
    return next(record for record in catalog['samples']
                if int(record.get('recipe_id', record['id'])) == rid)


def saved_sample(checks, record, prefix):
    scene = bpy.data.scenes[record['scene']]
    obj = bpy.data.objects[record['object']]
    mod = obj.modifiers[record.get('modifier', 'PCG Typologies')]
    bpy.context.window.scene = scene
    actual = C.values(mod)
    checks.add(prefix + '/object_in_scene', obj.name in scene.objects)
    checks.add(prefix + '/master_modifier', mod.node_group.name == C.MASTER)
    checks.add(prefix + '/saved_parameters', actual == record['parameters'], actual)
    metadata = obj.get('pcg_catalog_parameters_json')
    checks.add(prefix + '/saved_parameter_json',
               metadata is not None and json.loads(metadata) == actual,
               dict(property='pcg_catalog_parameters_json', present=metadata is not None))
    return actual


def verify(catalog, checks):
    tree = bpy.data.node_groups[C.MASTER]
    original_scene = bpy.context.scene
    checks.add('scene/saved_default', original_scene.name == catalog['default_scene'], original_scene.name)
    layout = bpy.data.screens.get('Layout')
    views = [area.spaces.active.region_3d for area in layout.areas if area.type == 'VIEW_3D'] if layout else []
    checks.add('scene/layout_viewport_present', bool(views))
    ui_center, ui_distance = catalog.get('ui_overview_center'), catalog.get('ui_view_distance')
    checks.add('scene/overview_ui_contract_recorded', ui_center is not None and ui_distance is not None)
    if ui_center is not None and ui_distance is not None:
        for index, view in enumerate(views):
            checks.add('scene/layout_viewport_center/' + str(index),
                       all(math.isclose(float(a), float(b), rel_tol=1e-6, abs_tol=1e-4)
                           for a, b in zip(view.view_location, ui_center)), list(view.view_location))
            checks.add('scene/layout_viewport_distance/' + str(index),
                       math.isclose(view.view_distance, ui_distance, rel_tol=1e-6, abs_tol=1e-4)
                       and view.view_distance >= 200., view.view_distance)
    sockets = interface_sockets(tree)
    checks.add('public/exact_11_input_names', tuple(sockets) == tuple(INPUT_TYPES), list(sockets))
    for name, kind in INPUT_TYPES.items():
        checks.add('public/socket_type/' + name,
                   name in sockets and sockets[name].socket_type == kind)
        if name in sockets:
            checks.add('public/constant_input/' + name, sockets[name].force_non_field)
    outputs = [s.name for s in tree.interface.items_tree
               if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT']
    checks.add('public/eight_semantic_outputs', outputs == list(C.OUTPUTS), outputs)
    checks.add('public/modifier_group', tree.is_modifier)
    checks.add('public/no_frame_seed', 'Frame Seed' not in sockets)
    for name, labels in (('Building Type', C.TYPE_NAMES), ('Style', C.STYLE_NAMES)):
        menus = [node for node in tree.nodes
                 if node.bl_idname == 'GeometryNodeMenuSwitch'
                 and node.label == name + ' choices']
        actual = [[item.name for item in node.enum_definition.enum_items] for node in menus]
        checks.add('public/menu_items/' + name, actual == [list(labels)], actual)
    graph, errors = audit_node_trees(tree)
    checks.add('native/graph_valid', not errors, dict(errors=errors, graph=graph))
    dependencies = []
    for item in graph['trees']:
        group = bpy.data.node_groups[item['name']]
        checks.add('native/no_frame_seed/' + group.name,
                   'Frame Seed' not in interface_sockets(group))
        for node in group.nodes:
            if node.bl_idname == 'GeometryNodeObjectInfo':
                sock = node.inputs['Object']
                obj = sock.default_value
                valid = sock.is_linked or (obj is not None and obj.name in bpy.data.objects)
                dependencies.append(dict(tree=group.name, node=node.name,
                                         object=obj.name if obj else None,
                                         linked=sock.is_linked, valid=valid))
                checks.add('native/object_info/' + group.name + '/' + node.name, valid)
    checks.add('preserved/original_datablocks',
               preservation_signature(catalog['preserved_names']) == catalog['preservation_signature'])
    checks.add('preserved/imported_dependencies',
               preservation_signature(catalog['imported_preserved_names'])
               == catalog['imported_preservation_signature'])
    for name, signature in catalog['engine_signatures'].items():
        checks.add('preserved/engine/' + name,
                   name in bpy.data.node_groups and tree_signature(bpy.data.node_groups[name]) == signature)
    for path, digest in catalog['protected_hashes'].items():
        checks.add('protected/' + path, C.sha(C.ROOT / path) == digest)
    recipes = catalog['recipes']
    checks.add('catalog/12_complete_recipes', len(recipes) == 12)
    checks.add('catalog/stable_unique_recipe_ids', sorted(int(r['id']) for r in recipes) == list(range(12)))
    triples = [(int(r['type']), int(r['style']), int(r['typology'])) for r in recipes]
    checks.add('catalog/unique_type_style_typology', len(set(triples)) == 12, triples)
    checks.add('catalog/accepted_recipe_identity_mapping',
               [(r['type'], r['style'], r['typology'], r['batch'], r['source_id']) for r in recipes]
               == [(r['type'], r['style'], r['typology'], r['batch'], r['source_id']) for r in C.RECIPES])
    checks.add('catalog/twelve_metre_scale_samples', len(catalog['samples']) == 12)
    checks.add('catalog/six_original_migrations', len(catalog['migrations']) == 6)
    checks.add('catalog/42_second_batch_import_migrations', len(catalog['imports']) == 42)
    live_count = sum(1 for obj in bpy.data.objects for mod in obj.modifiers
                     if mod.type == 'NODES' and mod.node_group == tree)
    checks.add('scene/72_unified_live_objects', live_count == catalog['live_count'] == 72, live_count)
    pools = {(kind, style): sorted((r for r in recipes if r['type'] == kind and r['style'] == style),
                                  key=lambda r: r['typology'])
             for kind in range(3) for style in range(2)}
    checks.add('catalog/six_type_style_families', all(pools.values()))
    for key, pool in pools.items():
        checks.add('catalog/contiguous_typologies/' + str(key),
                   [r['typology'] for r in pool] == list(range(len(pool))))
    samples = []
    audit_scene = bpy.data.scenes.new('__TYPE_STYLE_AUDIT_SCENE')
    bpy.context.window.scene = audit_scene
    probes = Probes(audit_scene)
    try:
        for recipe in recipes:
            rid = int(recipe['id'])
            saved = sample_record(catalog, rid)
            params = saved_sample(checks, saved, 'sample/' + str(rid))
            bpy.context.window.scene = audit_scene
            prefix = 'recipe/' + str(rid)
            baseline = equivalent(checks, probes, recipe, params, prefix + '/default', audited=True)
            variants = {}
            for layer in ('Surface Seed', 'Structure Seed'):
                hashes = []
                for seed in (0, 7, 19):
                    current = dict(params, **{layer: seed})
                    outputs = equivalent(checks, probes, recipe, current,
                                         prefix + '/' + layer + '/' + str(seed))
                    hashes.append(outputs['Geometry']['geometry_sha256'])
                    if layer == 'Surface Seed':
                        for stable in ('Body Shell', 'Essential Structure', 'Hosts'):
                            lhs, rhs = outputs[stable], baseline[stable]
                            same = lhs['nonmaterial_sha256'] == rhs['nonmaterial_sha256']
                            if stable == 'Hosts':
                                same = same and lhs['semantic_sha256'] == rhs['semantic_sha256']
                            checks.add(prefix + '/surface_preserves/' + stable + '/' + str(seed), same)
                    checks.add(prefix + '/seed_does_not_choose_recipe/' + layer + '/' + str(seed),
                               outputs['Resolved State']['catalogue'].get('pcg_catalog_recipe_id') == rid)
                variants[layer] = len(set(hashes))
            dimensioned = dict(params, Width=params['Width'] * 1.12,
                              Depth=params['Depth'] * 1.07, Floors=params['Floors'] + 1)
            changed = equivalent(checks, probes, recipe, dimensioned, prefix + '/dimensions')
            checks.add(prefix + '/dimensions_respond',
                       changed['Geometry']['nonmaterial_sha256'] != baseline['Geometry']['nonmaterial_sha256'])
            if int(recipe['batch']) == 2:
                seeds = {0: (7, 0, 2), 1: (0, 3, 1), 2: (0, 5, 2),
                         3: (1, 2, 0), 4: (1, 13, 0), 5: (0, 1, 2)}[int(recipe['source_id'])]
                structure_states = []
                for variant, seed in enumerate(seeds):
                    current = dict(params, **{'Surface Seed': 7, 'Structure Seed': seed})
                    outputs = equivalent(checks, probes, recipe, current,
                                         prefix + '/accepted_structure/' + str(variant))
                    state = outputs['Resolved State'].get('state', {})
                    checks.add(prefix + '/accepted_structure/' + str(variant) + '/resolved_variant',
                               state.get('pcg2_structure_variant') == variant, state)
                    structure_states.append(dict(variant=variant, seed=seed,
                                                 geometry_sha256=outputs['Geometry']['geometry_sha256']))
                checks.add(prefix + '/three_distinct_accepted_structures',
                           len({r['geometry_sha256'] for r in structure_states}) == 3)
            else:
                structure_states = []
            samples.append(dict(id=rid, parameters=params, default_outputs=baseline,
                                finite_seed_unique_geometry=variants,
                                second_batch_structure_states=structure_states))
            print('__TYPE_STYLE_RECIPE__' + json.dumps(dict(
                id=rid, checks=len(checks.rows), failures=sum(not x['passed'] for x in checks.rows))),
                flush=True)
        # Same explicit selector can outlive a type/style change. Clamp within
        # the requested family's legal pool; never select a different family.
        for (kind, style), pool in pools.items():
            template = pool[0]
            params = dict(sample_record(catalog, int(template['id']))['parameters'])
            for requested in (-1, 2, 32):
                resolved = min(max(requested, 0), len(pool) - 1)
                chosen = pool[resolved]
                current = dict(params, Typology=requested)
                equivalent(checks, probes, chosen, current,
                           'fallback/' + str(kind) + '/' + str(style) + '/' + str(requested))
        for kind, records in (('migration', catalog['migrations']),
                              ('import', catalog['imports'])):
            for index, migration in enumerate(records):
                rid = int(migration['recipe_id'])
                recipe = next(r for r in recipes if int(r['id']) == rid)
                prefix = kind + '/' + str(index)
                saved_sample(checks, migration, prefix)
                obj = bpy.data.objects[migration['object']]
                checks.add(prefix + '/placement_preserved',
                           list(obj.location) == migration['location']
                           and list(obj.rotation_euler) == migration['rotation']
                           and list(obj.scale) == migration['scale'])
                checks.add(prefix + '/source_parameter_mapping_exact',
                           C.source_params(recipe, migration['parameters']) == migration['source_parameters'])
                bpy.context.window.scene = audit_scene
                equivalent(checks, probes, recipe, migration['parameters'],
                           prefix + '/old_output_equivalence')
        # Real saved samples must remain untouched by all temporary probes.
        for record in catalog['samples']:
            saved_sample(checks, record, 'restored_sample/' + str(record['id']))
    finally:
        bpy.context.window.scene = audit_scene
        probes.close()
        bpy.context.window.scene = original_scene
        bpy.data.scenes.remove(audit_scene)
    checks.add('preserved/original_datablocks_after_probes',
               preservation_signature(catalog['preserved_names']) == catalog['preservation_signature'])
    checks.add('preserved/imported_dependencies_after_probes',
               preservation_signature(catalog['imported_preserved_names'])
               == catalog['imported_preservation_signature'])
    return dict(samples=samples, object_info_dependencies=dependencies,
                graph=graph, evaluated_output_cache_entries=len(probes.cache))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    source = Path(bpy.data.filepath).resolve()
    digest = C.sha(source)
    catalog = C.read(C.ROOT / args.catalog)
    checks = Checks()
    checks.add('candidate/exact_saved_bytes', digest == catalog['candidate_sha256'])
    checks.add('candidate/background_only', bpy.app.background)
    evidence, exception = {}, None
    try:
        evidence = verify(catalog, checks)
    except Exception:
        exception = traceback.format_exc()
        checks.add('audit/completed_without_exception', False, exception)
    checks.add('candidate/read_only_bytes_unchanged', C.sha(source) == digest)
    failures = [row for row in checks.rows if not row['passed']]
    report = dict(source=source.relative_to(C.ROOT).as_posix(), source_sha256=digest,
                  checked_at=datetime.now(timezone.utc).isoformat(), passed=not failures,
                  total=len(checks.rows), pass_count=len(checks.rows) - len(failures),
                  fail_count=len(failures), checks=checks.rows, failures=failures,
                  coverage='Twelve defaults and all eight outputs compared exactly with accepted engines; '
                           'finite surface/structure seeds 0/7/19; original surface invariants; '
                           '18 accepted second-batch middle states; dimensions, legal family fallbacks, '
                           'saved sample/migration parameters, graph/dependencies and protected assets. '
                           'Not a new exhaustive geometry, space/collision or arbitrary-parameter certification.',
                  saved_blend=False, **evidence)
    target = (C.ROOT / args.report).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__TYPE_STYLE_AUDIT__' + json.dumps(dict(total=report['total'], failures=len(failures))), flush=True)
    if failures:
        raise RuntimeError('Type/style integration audit failed; inspect ' + str(target))


if __name__ == '__main__':
    main()
