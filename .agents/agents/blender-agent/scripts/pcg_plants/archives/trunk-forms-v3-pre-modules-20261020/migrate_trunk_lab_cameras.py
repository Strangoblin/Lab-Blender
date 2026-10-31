"""Fresh camera-only revision of the four saved six-seed TrunkLab scenes.

Run with factory background Blender and --disable-autoexec. No source asset,
node group, mesh, material, modifier, registry or README is rewritten.
"""
from __future__ import annotations

import argparse
from array import array
import hashlib
import json
from pathlib import Path
import shutil
import sys

import bpy

SCRIPT = Path(__file__).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import parameters, interface_inventory
from pcg.core.signatures import custom_properties, plain_exact, rna_properties
from pcg_plants.build_growth import frame_trunk_lab

SOURCE = 'Data/261018-PCG-Plants/candidates/trunk-forms-v1/PCG-Trunk-Forms-v2.blend'
SOURCE_SHA = 'ab4e36d20736dbed45057108eb3276fda437014ff3c557b171a039d6cbbb3a09'
KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def compatible_tree_signature(tree):
    """Same functional-tree/v1 snapshot, allowing unnamed IndexSwitchItem.

    This is deliberately local to the migration evidence. Named enum records
    retain the existing encoding; unnamed items retain their list order,
    identifier and socket_type without changing shared architectural tools.
    """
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
    return digest({'schema': 'pcg.core.functional-tree/v1', 'custom': custom_properties(tree),
                   'interface': plain_exact(interface_inventory(tree)), 'nodes': nodes, 'links': links})


def mesh_hash(mesh):
    h = hashlib.sha256()
    def raw(collection, property_name, count, kind='f'):
        values = array(kind, [0]) * (len(collection) * count)
        collection.foreach_get(property_name, values)
        h.update(values.tobytes())
    raw(mesh.vertices, 'co', 3)
    raw(mesh.edges, 'vertices', 2, 'i')
    raw(mesh.loops, 'vertex_index', 1, 'i')
    for name in ('loop_start', 'loop_total', 'material_index'):
        raw(mesh.polygons, name, 1, 'i')
    data_types = {'FLOAT': ('value', 1, 'f'), 'INT': ('value', 1, 'i'),
                  'INT8': ('value', 1, 'i'), 'BOOLEAN': ('value', 1, 'b'),
                  'FLOAT_VECTOR': ('vector', 3, 'f'), 'FLOAT2': ('vector', 2, 'f'),
                  'FLOAT_COLOR': ('color', 4, 'f'), 'BYTE_COLOR': ('color', 4, 'f'),
                  'QUATERNION': ('value', 4, 'f'), 'INT32_2D': ('value', 2, 'i'),
                  'INT16_2D': ('value', 2, 'i')}
    for attribute in sorted(mesh.attributes, key=lambda item: item.name):
        h.update((attribute.name + '\0' + attribute.data_type + '\0' + attribute.domain).encode('utf-8'))
        if attribute.data_type not in data_types:
            raise ValueError('Unsupported preserved mesh attribute ' + attribute.data_type)
        prop, count, kind = data_types[attribute.data_type]
        raw(attribute.data, prop, count, kind)
    h.update(json.dumps([material.name if material else None for material in mesh.materials]).encode())
    return h.hexdigest()


def camera_record(scene):
    camera = scene.camera
    return {'object': camera.name, 'data': camera.data.name,
            'matrix_world': [list(row) for row in camera.matrix_world],
            'location': list(camera.location), 'rotation_euler': list(camera.rotation_euler),
            'type': camera.data.type, 'sensor_fit': camera.data.sensor_fit,
            'ortho_scale': camera.data.ortho_scale,
            'clip_start': camera.data.clip_start, 'clip_end': camera.data.clip_end,
            'resolution': [scene.render.resolution_x, scene.render.resolution_y,
                           scene.render.resolution_percentage],
            'pixel_aspect': [scene.render.pixel_aspect_x, scene.render.pixel_aspect_y],
            'render_engine': scene.render.engine}


def preservation_snapshot(excluded_cameras):
    """In-process identity guard; independent reader also reopens both files."""
    return {
        'meshes': {mesh.name: mesh_hash(mesh) for mesh in bpy.data.meshes},
        'node_groups': {tree.name: compatible_tree_signature(tree) for tree in bpy.data.node_groups},
        'materials': {material.name: compatible_tree_signature(material.node_tree) if material.node_tree else None
                      for material in bpy.data.materials},
        'texts': {text.name: hashlib.sha256(text.as_string().encode('utf-8')).hexdigest()
                  for text in bpy.data.texts},
        'objects': {obj.name: {'type': obj.type, 'data': obj.data.name if obj.data else None,
                              'matrix_basis': plain_exact(obj.matrix_basis),
                              'metadata': custom_properties(obj),
                              'modifiers': [{'name': modifier.name, 'type': modifier.type,
                                             'group': modifier.node_group.name if modifier.type == 'NODES' and modifier.node_group else None,
                                             'parameters': parameters(modifier) if modifier.type == 'NODES' and modifier.node_group else None}
                                            for modifier in obj.modifiers]}
                    for obj in bpy.data.objects if obj.name not in excluded_cameras},
        'scenes': {scene.name: {'objects': sorted(obj.name for obj in scene.objects),
                              'camera': scene.camera.name if scene.camera else None,
                              'engine': scene.render.engine,
                              'resolution': [scene.render.resolution_x, scene.render.resolution_y,
                                             scene.render.resolution_percentage],
                              'pixel_aspect': [scene.render.pixel_aspect_x, scene.render.pixel_aspect_y]}
                   for scene in bpy.data.scenes},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--receipt', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Factory background Blender with --disable-autoexec required')
    source = (PROJECT_ROOT / SOURCE).resolve()
    output, receipt = [(PROJECT_ROOT / value).resolve() for value in (args.output, args.receipt)]
    recovery = output.parent / 'recovery' / output.name
    if not output.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/candidates/trunk-forms-v1') or output.suffix != '.blend':
        raise ValueError('Fresh trunk-forms candidate required')
    if not receipt.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/reports/trunk-forms-v1'):
        raise ValueError('Receipt must stay in trunk-forms reports')
    if any(path.exists() for path in (output, recovery, receipt)):
        raise FileExistsError('Candidate, recovery and receipt must all be fresh')
    if file_sha(source) != SOURCE_SHA:
        raise RuntimeError('Protected v2 source identity changed')
    bpy.ops.wm.open_mainfile(filepath=str(source))
    scenes = [bpy.data.scenes['PG_' + key + '_TrunkLab'] for key in KEYS]
    excluded = {scene.camera.name for scene in scenes}
    before_cameras = {scene.name: camera_record(scene) for scene in scenes}
    before = preservation_snapshot(excluded)
    framing = {scene.name: frame_trunk_lab(scene) for scene in scenes}
    after_cameras = {scene.name: camera_record(scene) for scene in scenes}
    after = preservation_snapshot(excluded)
    if before != after:
        changed = [name for name in before if before[name] != after[name]]
        raise RuntimeError('Camera-only migration modified protected data: ' + ', '.join(changed))
    output.parent.mkdir(parents=True, exist_ok=True)
    recovery.parent.mkdir(parents=True, exist_ok=True)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), check_existing=False, compress=True)
    shutil.copyfile(output, recovery)
    if file_sha(source) != SOURCE_SHA or file_sha(output) != file_sha(recovery):
        raise RuntimeError('Source changed or recovery identity mismatch')
    record = {'schema': 'pcg-plants.camera-only-migration.v1',
              'source': str(source), 'source_sha256': SOURCE_SHA,
              'output': str(output), 'output_sha256': file_sha(output),
              'recovery': str(recovery), 'recovery_sha256': file_sha(recovery),
              'migration_script': str(SCRIPT), 'migration_script_sha256': file_sha(SCRIPT),
              'build_script': str(SCRIPT.parent / 'build_growth.py'),
              'build_script_sha256': file_sha(SCRIPT.parent / 'build_growth.py'),
              'source_v2_build': {
                  'receipt': str(source.with_suffix('.build.json')),
                  'receipt_sha256': file_sha(source.with_suffix('.build.json')),
                  'record': json.loads(source.with_suffix('.build.json').read_text(encoding='utf-8')),
                  'archived_sources': str(SCRIPT.parent / 'archives/trunk-forms-v2-20261020/manifest.json'),
                  'archived_manifest_sha256': file_sha(SCRIPT.parent / 'archives/trunk-forms-v2-20261020/manifest.json')},
              'current_sources_sha256': {
                  name: file_sha(SCRIPT.parent / name)
                  for name in json.loads(source.with_suffix('.build.json').read_text(encoding='utf-8'))['scripts']},
              'source_note': 'No generator rebuilt. v2 graph/mesh/text data preserved. Current helper only frames cameras; current trunk_forms UTF-8 BOM removal is an encoding-only difference from the archived v2 source.',
              'changed_scope': 'Only four TrunkLab camera objects/data; scene resolution and engine unchanged.',
              'protected_snapshot_before_sha256': digest(before),
              'protected_snapshot_after_sha256': digest(after),
              'protected_counts': {name: len(values) for name, values in before.items()},
              'before_cameras': before_cameras, 'after_cameras': after_cameras,
              'framing': framing, 'blender': bpy.app.version_string}
    receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print('__CAMERA_MIGRATION__ ' + str(output), flush=True)


if __name__ == '__main__':
    main()
