"""Independently prove a saved revision changes only four trunk-lab cameras.

Opens the previous and revised candidates sequentially in one disposable
background process, never saves, and binds prior geometry QA by file identity.
Camera coverage uses actual evaluated vertices, including the six text labels.
No builder, recipe extractor or deformation evaluator is imported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import numpy as np

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.signatures import tree_signature as core_tree_signature, rna_properties, custom_properties, plain_exact
from pcg.core.rna import parameter_inventory, parameters, interface_inventory
from pcg.core.mesh import attribute_values

SEEDS = (7, 19, 37, 53, 71, 101)
KEYS = {'Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B'}
SIGNATURE_FALLBACKS = set()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def tree_signature(tree):
    """Core-compatible snapshot; 5.2 IndexSwitchItem has no name property.

    Every core field and ordered switch-item list is retained. Only absent
    item.name receives None, so this is evidence-reader compatibility rather
    than a graph/data migration. Existing core files remain untouched.
    """
    try:
        return core_tree_signature(tree)
    except AttributeError as error:
        if "name" not in str(error):
            raise
    SIGNATURE_FALLBACKS.add(tree.name)
    ui = ('select', 'location', 'width', 'width_hidden', 'height', 'hide',
          'show_options', 'show_preview', 'show_texture', 'use_custom_color', 'color', 'label')
    nodes = []
    for node in sorted(tree.nodes, key=lambda node: node.name):
        record = {'name': node.name, 'type': node.bl_idname,
                  'properties': rna_properties(node, ui), 'custom': custom_properties(node)}
        for direction in ('inputs', 'outputs'):
            record[direction] = [{'identifier': socket.identifier, 'name': socket.name,
                                  'type': socket.bl_idname,
                                  'default': plain_exact(getattr(socket, 'default_value', None))}
                                 for socket in getattr(node, direction)]
        for field in ('image', 'node_tree', 'object', 'texture'):
            if hasattr(node, field):
                record[field] = plain_exact(getattr(node, field))
        for field in ('enum_definition', 'index_switch_items', 'state_items', 'repeat_items'):
            if hasattr(node, field):
                items = getattr(node, field)
                items = getattr(items, 'enum_items', items)
                record[field] = [{'name': getattr(item, 'name', None),
                                  'identifier': getattr(item, 'identifier', None),
                                  'socket_type': getattr(item, 'socket_type', None)} for item in items]
        nodes.append(record)
    links = sorted((link.from_node.name, link.from_socket.identifier,
                    link.to_node.name, link.to_socket.identifier) for link in tree.links)
    return fingerprint({'schema': 'pcg.core.functional-tree/v1', 'custom': custom_properties(tree),
                        'interface': plain_exact(interface_inventory(tree)), 'nodes': nodes, 'links': links})


def array_hash(collection, field, width, dtype):
    array = np.empty(len(collection) * width, dtype=dtype)
    if len(array):
        collection.foreach_get(field, array)
    return hashlib.sha256(array.tobytes()).hexdigest()


def attributes(mesh):
    result = {}
    kinds = {'FLOAT_VECTOR': ('vector', 3, np.float32), 'FLOAT2': ('vector', 2, np.float32),
             'FLOAT_COLOR': ('color', 4, np.float32), 'BYTE_COLOR': ('color', 4, np.float32),
             'FLOAT': ('value', 1, np.float32), 'INT': ('value', 1, np.int32),
             'BOOLEAN': ('value', 1, np.int32)}
    for attribute in mesh.attributes:
        if attribute.data_type in kinds:
            field, width, dtype = kinds[attribute.data_type]
            signature = array_hash(attribute.data, field, width, dtype)
        else:
            signature = fingerprint(plain_exact(attribute_values(attribute)))
        result[attribute.name] = {'domain': attribute.domain, 'type': attribute.data_type,
                                  'count': len(attribute.data), 'sha256': signature}
    return result


def mesh_signature(mesh):
    record = {'vertices': len(mesh.vertices), 'edges': len(mesh.edges),
              'polygons': len(mesh.polygons), 'loops': len(mesh.loops),
              'co': array_hash(mesh.vertices, 'co', 3, np.float32),
              'edge_vertices': array_hash(mesh.edges, 'vertices', 2, np.int32),
              'loop_vertex_index': array_hash(mesh.loops, 'vertex_index', 1, np.int32),
              'polygon_start': array_hash(mesh.polygons, 'loop_start', 1, np.int32),
              'polygon_count': array_hash(mesh.polygons, 'loop_total', 1, np.int32),
              'polygon_smooth': array_hash(mesh.polygons, 'use_smooth', 1, np.int32),
              'polygon_material': array_hash(mesh.polygons, 'material_index', 1, np.int32),
              'materials': [m.name if m else None for m in mesh.materials],
              'attributes': attributes(mesh),
              'uv_layers': {layer.name: {'sha256': array_hash(layer.data, 'uv', 2, np.float32),
                                         'active_render': layer.active_render,
                                         'active_clone': layer.active_clone}
                            for layer in mesh.uv_layers},
              'active_uv': mesh.uv_layers.active.name if mesh.uv_layers.active else None,
              'custom': custom_properties(mesh)}
    return {'sha256': fingerprint(record), 'vertices': len(mesh.vertices),
            'polygons': len(mesh.polygons), 'attribute_count': len(record['attributes']),
            'material_slots': record['materials'], 'detail': record}


def modifier_record(modifier):
    try:
        modifier_custom = custom_properties(modifier)
    except TypeError as error:
        if "doesn't support IDProperties" not in str(error):
            raise
        modifier_custom = {}
    record = {'type': modifier.type, 'properties': rna_properties(modifier),
              'custom': modifier_custom}
    if modifier.type == 'NODES' and modifier.node_group:
        record.update(group=modifier.node_group.name, parameters=parameter_inventory(modifier))
    return record


def object_record(obj):
    # matrix_world/dimensions can be cached for inactive source scenes. Stored
    # basis plus parent identity/inverse are the actual editable transform.
    excluded = ('matrix_world', 'matrix_local', 'matrix_basis', 'matrix_parent_inverse', 'dimensions')
    return {'type': obj.type, 'data': obj.data.name if obj.data else None,
            'properties': rna_properties(obj, excluded), 'custom': custom_properties(obj),
            'basis': plain_exact(obj.matrix_basis), 'parent_inverse': plain_exact(obj.matrix_parent_inverse),
            'parent': obj.parent.name if obj.parent else None,
            'modifiers': {m.name: modifier_record(m) for m in obj.modifiers},
            'material_slots': [(slot.link, slot.material.name if slot.material else None) for slot in obj.material_slots],
            'collections': sorted(c.name for c in obj.users_collection),
            'constraints': {c.name: rna_properties(c) for c in obj.constraints}}


def image_record(image):
    pixel_count = len(image.pixels)
    pixels = np.empty(pixel_count, dtype=np.float32)
    if pixel_count:
        image.pixels.foreach_get(pixels)
    packed = []
    for item in image.packed_files:
        block = item.packed_file
        packed.append({'filepath': item.filepath, 'size': block.size,
                       'sha256': hashlib.sha256(bytes(block.data)).hexdigest()})
    return {'source': image.source, 'filepath': image.filepath, 'filepath_raw': image.filepath_raw,
            'size': list(image.size), 'channels': image.channels, 'alpha_mode': image.alpha_mode,
            'colorspace': image.colorspace_settings.name, 'use_view_as_render': image.use_view_as_render,
            'pixel_count': pixel_count, 'pixels_float32_sha256': hashlib.sha256(pixels.tobytes()).hexdigest(),
            'packed_files': packed, 'custom': custom_properties(image)}


def lab_projection(scene, recipe):
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    camera = scene.camera
    render = scene.render
    projection = np.asarray(camera.calc_matrix_camera(graph,
                    x=render.resolution_x, y=render.resolution_y,
                    scale_x=render.pixel_aspect_x, scale_y=render.pixel_aspect_y), dtype=float)
    view = np.asarray(camera.matrix_world.inverted(), dtype=float)
    records = []
    for obj in sorted(scene.objects, key=lambda value: value.name):
        if obj.hide_render or obj.type not in {'MESH', 'FONT', 'CURVE', 'SURFACE', 'META'}:
            continue
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        try:
            coordinates = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.vertices.foreach_get('co', coordinates)
            coordinates = coordinates.reshape((-1, 3)).astype(float)
            world = np.asarray(evaluated.matrix_world, dtype=float)
            points = np.column_stack((coordinates, np.ones(len(coordinates)))) @ world.T
            viewed = points @ view.T
            clip = viewed @ projection.T
            ndc = clip[:, :3] / np.maximum(np.abs(clip[:, 3:4]), 1e-30)
            screen = ndc[:, :2] * .5 + .5
            low = screen.min(axis=0).tolist() if len(screen) else []
            high = screen.max(axis=0).tolist() if len(screen) else []
            front = -viewed[:, 2]
            inside = (len(screen) > 0 and bool(np.isfinite(screen).all())
                      and bool(np.all(screen >= -2e-6)) and bool(np.all(screen <= 1. + 2e-6))
                      and bool(np.all(front > camera.data.clip_start)) and bool(np.all(front < camera.data.clip_end)))
            official_error = 0.
            for index in sorted(set((0, len(screen)//2, len(screen)-1))) if len(screen) else ():
                official = world_to_camera_view(scene, camera, Vector(points[index, :3]))
                official_error = max(official_error, float(np.linalg.norm(screen[index] - np.asarray(official[:2]))))
            records.append({'object': obj.name, 'type': obj.type, 'vertices': len(coordinates),
                            'projected_min_xy': low, 'projected_max_xy': high,
                            'in_camera_frame': inside, 'projection_api_crosscheck_error': official_error,
                            'depth_range': [float(front.min()), float(front.max())] if len(front) else [],
                            'evaluated_mesh_sha256': mesh_signature(mesh)['sha256'],
                            'modifier_parameters': parameters(obj.modifiers['Growth Tree']) if obj.modifiers.get('Growth Tree') else None,
                            'label': obj.data.body if obj.type == 'FONT' else None})
        finally:
            evaluated.to_mesh_clear()
    return {'scene': scene.name, 'camera': camera.name, 'camera_data': camera.data.name,
            'resolution': [render.resolution_x, render.resolution_y, render.resolution_percentage],
            'pixel_aspect': [render.pixel_aspect_x, render.pixel_aspect_y],
            'matrix': [list(row) for row in camera.matrix_world],
            'ortho_scale': camera.data.ortho_scale, 'objects': records}


def capture(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    registry_text = bpy.data.texts['PGR_Registry.json'].as_string()
    registry = json.loads(registry_text)
    recipes = registry['recipes']
    if isinstance(recipes, list):
        recipes = {r['key']: r for r in recipes}
    labs = {key: bpy.data.scenes[recipe['trunk_lab']['scene']] for key, recipe in recipes.items()}
    allowed_objects = {scene.camera.name for scene in labs.values()}
    allowed_data = {scene.camera.data.name for scene in labs.values()}
    record = {'registry_sha256': hashlib.sha256(registry_text.encode('utf-8')).hexdigest(),
              'registry_recipes': sorted(recipes), 'smooth_group': registry['smooth_group'],
              'node_groups': {g.name: tree_signature(g) for g in bpy.data.node_groups},
              'meshes': {m.name: mesh_signature(m) for m in bpy.data.meshes},
              'objects': {o.name: object_record(o) for o in bpy.data.objects if o.name not in allowed_objects},
              'materials': {m.name: {'properties': rna_properties(m), 'custom': custom_properties(m),
                                      'node_tree': tree_signature(m.node_tree) if m.node_tree else None}
                            for m in bpy.data.materials},
              'images': {image.name: image_record(image) for image in bpy.data.images},
              'texts': {text.name: hashlib.sha256(text.as_string().encode('utf-8')).hexdigest() for text in bpy.data.texts},
              'cameras_unchanged': {c.name: rna_properties(c) for c in bpy.data.cameras if c.name not in allowed_data},
              'lights': {light.name: {'properties': rna_properties(light), 'custom': custom_properties(light),
                                      'node_tree': tree_signature(light.node_tree) if light.node_tree else None}
                         for light in bpy.data.lights},
              'worlds': {world.name: {'properties': rna_properties(world), 'custom': custom_properties(world),
                                     'node_tree': tree_signature(world.node_tree) if world.node_tree else None}
                         for world in bpy.data.worlds},
              'curves': {curve.name: {'properties': rna_properties(curve), 'custom': custom_properties(curve),
                                      'materials': [m.name if m else None for m in curve.materials]}
                         for curve in bpy.data.curves},
              'scenes': {}, 'allowed_camera_objects': sorted(allowed_objects), 'allowed_camera_data': sorted(allowed_data)}
    lab_names = {scene.name for scene in labs.values()}
    for scene in bpy.data.scenes:
        excluded = ('resolution_x', 'resolution_y', 'resolution_percentage') if scene.name in lab_names else ()
        record['scenes'][scene.name] = {'objects': sorted(o.name for o in scene.objects),
                                       'camera': scene.camera.name if scene.camera else None,
                                       'world': scene.world.name if scene.world else None,
                                       'render': rna_properties(scene.render, excluded),
                                       'eevee': rna_properties(scene.eevee),
                                       'view_settings': rna_properties(scene.view_settings),
                                       'custom': custom_properties(scene)}
    record['allowed_cameras'] = {name: {'object': object_record(bpy.data.objects[name]),
                                       'data': rna_properties(bpy.data.objects[name].data)}
                                 for name in allowed_objects}
    record['labs'] = {key: lab_projection(scene, recipes[key]) for key, scene in labs.items()}
    # Discard large raw mesh detail after signing; every named attribute and UV
    # layer participated in the mesh digest, without making the report huge.
    for value in record['meshes'].values():
        value.pop('detail')
    return record


def differences(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return [] if a == b else ['value']
    result = []
    for key in sorted(set(a) | set(b)):
        if key not in a or key not in b:
            result.append(key + ' (added or removed)')
        elif a[key] != b[key]:
            result.append(key)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', required=True)
    parser.add_argument('--revised', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--evidence', action='append', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Fresh background process with --disable-autoexec required')
    previous, revised, report = [(ROOT / path).resolve() for path in (args.previous, args.revised, args.report)]
    if previous == revised or not previous.is_file() or not revised.is_file():
        raise ValueError('Two distinct saved candidates required')
    if not report.is_relative_to(ROOT / 'Data/261018-PCG-Plants/reports') or report.exists():
        raise ValueError('Fresh plant report required')
    before_sha, revised_sha = sha(previous), sha(revised)
    check_rows, evidence_records = [], []
    def check(name, passed, evidence=None):
        check_rows.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
    for path in args.evidence:
        evidence_path = (ROOT / path).resolve()
        content = json.loads(evidence_path.read_text(encoding='utf-8'))
        identity = {'path': str(evidence_path), 'sha256': sha(evidence_path),
                    'schema': content.get('schema'),
                    'candidate_sha256': content.get('candidate_sha256'), 'passed': content.get('passed'),
                    'check_count': len(content.get('checks', [])),
                    'passed_count': sum(row.get('passed') is True for row in content.get('checks', []))}
        evidence_records.append(identity)
        check('old_evidence_bound.' + evidence_path.name,
              content.get('passed') is True and content.get('candidate_sha256') == before_sha, identity)
    expected_evidence = {'pcg-plants.trunk-forms-validation.v1': 401,
                         'pcg-plants.growth-validation.v1': 562}
    for schema, count in expected_evidence.items():
        matches = [row for row in evidence_records if row['schema'] == schema]
        check('required_previous_geometry_evidence.' + schema,
              len(matches) == 1 and matches[0]['check_count'] == matches[0]['passed_count'] == count,
              matches)
    old = capture(previous)
    print('__CAMERA_REVISION__ previous captured', flush=True)
    new = capture(revised)
    print('__CAMERA_REVISION__ revised captured', flush=True)
    for section in ('registry_sha256', 'registry_recipes', 'smooth_group', 'node_groups', 'meshes', 'objects',
                    'materials', 'images', 'texts', 'cameras_unchanged', 'lights', 'worlds', 'curves', 'scenes',
                    'allowed_camera_objects', 'allowed_camera_data'):
        diff = differences(old[section], new[section])
        check('unchanged.' + section, old[section] == new[section], diff)
    check('exactly_four_lab_cameras', len(new['allowed_camera_objects']) == 4 and len(new['allowed_camera_data']) == 4)
    check('four_expected_lab_assets', set(new['labs']) == KEYS)
    check('personal_smooth_normal_signature_unchanged',
          old['node_groups'][old['smooth_group']] == new['node_groups'][new['smooth_group']],
          new['node_groups'][new['smooth_group']])
    for key, lab in new['labs'].items():
        rows = lab['objects']
        tree_rows = [row for row in rows if row['modifier_parameters'] is not None]
        labels = [row for row in rows if row['type'] == 'FONT']
        seeds = sorted(int(row['modifier_parameters']['Trunk Seed']) for row in tree_rows)
        check(key + '.six_expected_trunk_seeds', seeds == sorted(SEEDS), seeds)
        check(key + '.six_expected_labels', sorted(row['label'] for row in labels) == sorted('Seed ' + str(seed) for seed in SEEDS))
        check(key + '.lab_other_layers_fixed', all(
            row['modifier_parameters']['Branch Seed'] == 7 and row['modifier_parameters']['Foliage Seed'] == 7
            and row['modifier_parameters']['Branch Variation'] == 0. and row['modifier_parameters']['Foliage Variation'] == 0.
            and row['modifier_parameters']['Trunk Form'] == 'Auto'
            and abs(row['modifier_parameters']['Trunk Variation'] - .8) < 1e-6
            and row['modifier_parameters']['Growth'] == 1. for row in tree_rows))
        check(key + '.visible_geometry_is_six_trees_and_labels', len(rows) == 12 and len(tree_rows) == 6 and len(labels) == 6)
        check(key + '.actual_vertices_in_camera_frame', all(row['in_camera_frame'] for row in rows), rows)
        check(key + '.projection_matches_official_api', all(row['projection_api_crosscheck_error'] < 2e-5 for row in rows))
        old_geometry = {row['object']: row['evaluated_mesh_sha256'] for row in old['labs'][key]['objects']}
        new_geometry = {row['object']: row['evaluated_mesh_sha256'] for row in rows}
        check(key + '.all_lab_evaluated_geometry_unchanged', old_geometry == new_geometry, differences(old_geometry, new_geometry))
    check('previous_candidate_unchanged_on_disk', sha(previous) == before_sha)
    check('revised_candidate_unchanged_on_disk', sha(revised) == revised_sha)
    for item in evidence_records:
        check('old_evidence_file_unchanged.' + Path(item['path']).name, sha(item['path']) == item['sha256'])
    passed = all(row['passed'] for row in check_rows)
    result = {'schema': 'pcg-plants.camera-revision-validation.v1',
              'previous_candidate': str(previous), 'previous_candidate_sha256': before_sha,
              'candidate': str(revised), 'candidate_sha256': revised_sha, 'reader_sha256': sha(SCRIPT),
              'saved_blend': False, 'passed': passed, 'checks': check_rows,
              'bound_previous_evidence': evidence_records,
              'signature_reader_compatibility': {'fallback_groups': sorted(SIGNATURE_FALLBACKS),
                  'scope': 'Core tree snapshot fields preserved; absent IndexSwitchItem.name serialized as None. Core source unchanged.'},
              'may_reuse_previous_geometry_regression': passed,
              'allowed_changes': 'Four active TrunkLab camera objects/data and render resolution fields only. All texts, including registry/README, must remain byte-identical.',
              'previous': old, 'revised': new,
              'scope': 'Exact saved data equivalence plus finite actual evaluated tree/label camera projections. Reuses bound geometry regression; no new full parameter matrix or art approval.'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print('__CAMERA_REVISION_QA__ %d/%d' % (sum(row['passed'] for row in check_rows), len(check_rows)), flush=True)
    if not passed:
        raise RuntimeError('Camera-only revision verification failed: ' + str(report))


if __name__ == '__main__':
    main()
