"""Upgrade a protected tree snapshot to fresh semantic GN modules.

Only node architecture changes. Geometry algorithms, interface identifiers,
modifier values, source meshes, materials, scenes and prior registry remain.
"""
from __future__ import annotations

import argparse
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
from pcg.core.rna import parameters, assign_parameters, interface_inventory
from pcg_plants.growth_modules import build_modular_tree, CONTRACTS
from pcg_plants.migrate_trunk_lab_cameras import mesh_hash, compatible_tree_signature, file_sha

SOURCE = 'Data/261018-PCG-Plants/candidates/module-refactor-v1/recovery/user-session-before-modules-20261020.blend'
SOURCE_SHA = 'ab5c5d0d88f040a3845daafb156a9b8c61248c56c61f12c14b1ebf3075385e95'
ACCEPTED = 'Data/261018-PCG-Plants/candidates/trunk-forms-v1/PCG-Trunk-Forms-v3.blend'
ACCEPTED_SHA = '1c200729f815766820f5e77ccd77227ead560290223cd827553a2b84fdef8043'


def _hash_record(record):
    return hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def _protected(roots, source_groups):
    return {'meshes': {mesh.name: mesh_hash(mesh) for mesh in bpy.data.meshes},
            'materials': {material.name: compatible_tree_signature(material.node_tree) if material.node_tree else None
                          for material in bpy.data.materials},
            'texts': {text.name: hashlib.sha256(text.as_string().encode('utf-8')).hexdigest()
                      for text in bpy.data.texts if text.name != 'PGM_Modules.json'},
            'other_node_groups': {group.name: compatible_tree_signature(group) for group in bpy.data.node_groups
                                  if group.name in source_groups and group.name not in roots},
            'modifier_values': {obj.name: {mod.name: {'group': mod.node_group.name, 'parameters': parameters(mod)}
                                          for mod in obj.modifiers if mod.type == 'NODES' and mod.node_group}
                                for obj in bpy.data.objects},
            'objects': {obj.name: {'type': obj.type, 'data': obj.data.name if obj.data else None,
                                  'matrix_basis': [list(row) for row in obj.matrix_basis]}
                        for obj in bpy.data.objects},
            'scenes': {scene.name: {'objects': sorted(obj.name for obj in scene.objects),
                                   'camera': scene.camera.name if scene.camera else None,
                                   'engine': scene.render.engine,
                                   'resolution': [scene.render.resolution_x, scene.render.resolution_y,
                                                  scene.render.resolution_percentage]}
                       for scene in bpy.data.scenes}}


def _evaluated_probe(obj, scene):
    bpy.context.window.scene = scene
    obj.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    try:
        return {'vertices': len(mesh.vertices), 'polygons': len(mesh.polygons),
                'mesh_sha256': mesh_hash(mesh)}
    finally:
        evaluated.to_mesh_clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--receipt', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Factory background with --disable-autoexec required')
    source, accepted = PROJECT_ROOT / SOURCE, PROJECT_ROOT / ACCEPTED
    output, receipt = [(PROJECT_ROOT / value).resolve() for value in (args.output, args.receipt)]
    recovery = output.parent / 'recovery' / output.name
    if (not output.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/candidates/module-refactor-v1')
            or output.suffix != '.blend' or not receipt.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/reports/module-refactor-v1')):
        raise ValueError('Fresh module-refactor candidate/report paths required')
    if any(path.exists() for path in (output, recovery, receipt)):
        raise FileExistsError('Candidate, recovery and receipt must be fresh')
    for path, expected in ((source, SOURCE_SHA), (accepted, ACCEPTED_SHA)):
        if file_sha(path) != expected:
            raise RuntimeError('Protected source identity changed: ' + str(path))
    safety_paths = [PROJECT_ROOT / 'Data/261018-PCG-Plants/reports/module-refactor-v1' / name
                    for name in ('session-snapshot.json', 'session-delta.json')]
    if any(not path.is_file() for path in safety_paths):
        raise RuntimeError('Root safety snapshot/delta evidence required before fresh background write')
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    registry = json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    roots = {recipe['group'] for recipe in registry['recipes'].values()}
    source_groups = {group.name for group in bpy.data.node_groups}
    before = _protected(roots, source_groups)
    baseline = {key: _evaluated_probe(bpy.data.objects[recipe['object']], bpy.data.scenes[recipe['scene']])
                for key, recipe in registry['recipes'].items()}
    records = {}
    for key, recipe in registry['recipes'].items():
        original = bpy.data.node_groups[recipe['group']]
        interface_before = interface_inventory(original)
        users = [(obj, mod, parameters(mod)) for obj in bpy.data.objects for mod in obj.modifiers
                 if mod.type == 'NODES' and mod.node_group == original]
        hosts = bpy.data.objects[recipe['hosts_object']]
        prototypes = [bpy.data.objects[name] for name in recipe['family_objects']]
        bark, leaf = [bpy.data.objects[name].active_material for name in recipe['reference_objects']]
        tree = build_modular_tree(key, recipe, hosts, prototypes, bpy.data.node_groups[registry['smooth_group']],
                                  leaf, bark, interface_template=original)
        original_name = original.name
        original.name = '.PGM_PreModule_' + key
        tree.name = original_name
        for obj, mod, values in users:
            mod.node_group = tree
            assign_parameters(mod, values, defaults=False)
            obj.update_tag(refresh={'OBJECT', 'DATA'})
        # The saved node editor can also hold this root in its breadcrumb path.
        # Remap those ID users after explicitly preserving all modifier values.
        original.user_remap(tree)
        bpy.context.view_layer.update()
        if original.users:
            dependents = [str(value) for value in bpy.data.user_map().get(original, set())]
            raise RuntimeError('Unexpected remaining users of old root tree ' + original.name
                               + ': ' + str(original.users) + ' ' + str(dependents))
        bpy.data.node_groups.remove(original)
        interface_after = interface_inventory(tree)
        if interface_after != interface_before:
            raise RuntimeError('External interface changed: ' + key)
        result = _evaluated_probe(bpy.data.objects[recipe['object']], bpy.data.scenes[recipe['scene']])
        if result != baseline[key]:
            raise RuntimeError('Initial native geometry/attribute probe changed: ' + key + ' ' + str((baseline[key], result)))
        stages = json.loads(tree['pg_modules'])
        records[key] = {'root': tree.name, 'root_nodes': len(tree.nodes), 'root_links': len(tree.links),
                        'stages': stages, 'stage_nodes': {stage: len(bpy.data.node_groups[name].nodes) for stage, name in stages.items()},
                        'modifiers_preserved': [{'object': obj.name, 'modifier': mod.name, 'parameters': values}
                                               for obj, mod, values in users],
                        'initial_probe': result,
                        'interface_sha256': _hash_record(interface_after)}
        print('__MODULE_TREE__ ' + key + ' nodes=' + str(len(tree.nodes)), flush=True)
    after = _protected(roots, source_groups)
    if before != after:
        raise RuntimeError('Protected data changed: ' + ', '.join(name for name in before if before[name] != after[name]))
    module_record = {'schema': 'pcg-plants.modules.v1', 'source': SOURCE, 'source_sha256': SOURCE_SHA,
                     'accepted': ACCEPTED, 'accepted_sha256': ACCEPTED_SHA,
                     'contracts': CONTRACTS, 'recipes': records,
                     'behavior': 'Architecture only; exact original surface algorithms and all existing public controls/outputs retained.'}
    bpy.data.texts.new('PGM_Modules.json').write(json.dumps(module_record, ensure_ascii=False, indent=2))
    bpy.context.window.scene = bpy.data.scenes['PG_Mondstadt']
    output.parent.mkdir(parents=True, exist_ok=True)
    recovery.parent.mkdir(parents=True, exist_ok=True)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), check_existing=False, compress=True)
    shutil.copyfile(output, recovery)
    for path, expected in ((source, SOURCE_SHA), (accepted, ACCEPTED_SHA)):
        if file_sha(path) != expected:
            raise RuntimeError('Protected source changed after save')
    if file_sha(output) != file_sha(recovery):
        raise RuntimeError('Recovery identity mismatch')
    record = {'schema': 'pcg-plants.module-upgrade-receipt.v1', 'source': str(source), 'source_sha256': SOURCE_SHA,
              'accepted': str(accepted), 'accepted_sha256': ACCEPTED_SHA,
              'output': str(output), 'output_sha256': file_sha(output),
              'recovery': str(recovery), 'recovery_sha256': file_sha(recovery),
              'safety_evidence': {str(path.relative_to(PROJECT_ROOT)): file_sha(path) for path in safety_paths},
              'pre_op_resolution': 'Different GUI file remains dirty and untouched. Root saved an independent copy=True session snapshot; fresh target isolation verified before this worker.',
              'protected_before_sha256': _hash_record(before), 'protected_after_sha256': _hash_record(after),
              'protected_counts': {name: len(value) for name, value in before.items()},
              'scripts_sha256': {name: file_sha(SCRIPT.parent / name)
                                 for name in ('upgrade_growth_modules.py', 'growth_modules.py', 'build_growth.py',
                                              'growth_native_wood.py', 'growth_native_foliage.py', 'trunk_forms.py')},
              'recipes': records, 'blender': bpy.app.version_string}
    receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print('__MODULES_SAVED__ ' + str(output), flush=True)


if __name__ == '__main__':
    main()
