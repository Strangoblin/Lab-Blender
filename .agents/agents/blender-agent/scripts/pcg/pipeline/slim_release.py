"""Write a fresh four-scene release using Blender's dependency expansion.

The accepted modular package is read only. New scenes explicitly link only
the native master's recursive Object/Collection/material dependencies and
the accepted demonstration objects. Native libraries.write follows every ID
reference; it does not depend on a hand-maintained node-type allowlist and
does not purge or mutate the original file. Independent reopening and output
validation are required after this construction report.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import math
from pathlib import Path
import shutil
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import assign_parameters

ROOT = project_root()
MASTER = 'PCG_Building_Modular_v2'
ACCEPTED_SOURCE = 'Data/261006-PCG/candidates/refactor-step5/PCG-Release-Modular-v1.blend'
ACCEPTED_SHA256 = '3e8a22a8fd8418f06abd206da3d250bb0ddf29817bd207b496b7388a421c0c45'
SCENES = (('PCG_Modular_release', None), ('PCG_Houses', 0),
          ('PCG_Apartments', 1), ('PCG_Towers', 2))


def id_record(value):
    return {'type': value.bl_rna.identifier, 'name': value.name_full}


def id_records(values):
    return sorted((id_record(value) for value in values),
                  key=lambda row: (row['type'], row['name']))


def dependencies_from_users(user_map):
    """Invert Blender's reference map: user ID -> every directly used ID."""
    result = {}
    for dependency, users in user_map.items():
        for user in users:
            result.setdefault(user, set()).add(dependency)
    return result


def recursive_dependencies(roots, dependencies):
    seen, pending = set(), list(roots)
    while pending:
        value = pending.pop()
        if value in seen:
            continue
        seen.add(value)
        pending.extend(dependencies.get(value, ()))
    return seen


def make_scenes(master, research, assets):
    import bpy
    # Keep the previous scene in memory for comparison, but never serialize it.
    for name, _ in SCENES:
        existing = bpy.data.scenes.get(name)
        if existing is not None:
            existing.name = '__Step5_Source_' + name
    hidden = bpy.data.collections.new('PCG_Internal_Assets')
    hidden.hide_render = True
    for obj in sorted(assets, key=lambda value: value.name):
        hidden.objects.link(obj)
    scenes, rows = [], []
    for name, type_id in SCENES:
        scene = bpy.data.scenes.new(name)
        scene.unit_settings.system = 'METRIC'
        scene.unit_settings.scale_length = 1.
        scene.collection.children.link(hidden)
        scene['pcg_release_role'] = 'overview' if type_id is None else 'type_samples'
        scene['pcg_native_master'] = MASTER
        samples = [row for row in research['recipes']
                   if type_id is None or row['type'] == type_id]
        samples.sort(key=lambda row: row['id'])
        columns = 4 if type_id is None else 2
        actual = []
        for index, recipe in enumerate(samples):
            prefix = name + f'.{recipe["id"]:02d} '
            mesh = bpy.data.meshes.new(prefix + 'Input')
            obj = bpy.data.objects.new(prefix + recipe['label'], mesh)
            scene.collection.objects.link(obj)
            obj.location = ((index % columns) * 85., (index // columns) * 90., 0.)
            modifier = obj.modifiers.new('Registered modular building', 'NODES')
            modifier.node_group = master
            parameters = assign_parameters(modifier, recipe['accepted_sample_requested_parameters'])
            obj['pcg_recipe_id'] = recipe['id']
            obj['pcg_recipe_key'] = recipe['key']
            actual.append({'recipe_id': recipe['id'], 'object': obj.name,
                           'parameters': parameters, 'location': list(obj.location)})
        rows.append({'name': name, 'type_id': type_id, 'metric_scale': 1.,
                     'samples': actual})
        scenes.append(scene)
    bpy.context.window.scene = scenes[0]
    return scenes, rows, hidden


def prepare_saved_view(target, asset_names):
    """Reopen the library-written file and save its final, usable main-file UI.

    This remains the same exclusive writer timeline, before any independent
    recovery or construction receipt is created. A library write alone has no
    WindowManager/UI state and cannot choose the user's initial scene/view.
    """
    import bpy
    from mathutils import Euler, Vector
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False)
    if set(bpy.data.scenes.keys()) != {name for name, _ in SCENES}:
        raise RuntimeError('Native library expansion did not preserve exactly four scenes')
    if bpy.data.node_groups.get(MASTER) is None:
        raise RuntimeError('Native master missing after construction reopen')
    hidden = bpy.data.collections.get('PCG_Internal_Assets')
    if hidden is None or not hidden.hide_render:
        raise RuntimeError('Hidden asset collection missing after construction reopen')
    for name, _ in SCENES:
        scene = bpy.data.scenes[name]
        if scene.unit_settings.system != 'METRIC' or scene.unit_settings.scale_length != 1.:
            raise RuntimeError('Metric scene settings changed in serialization')
        for layer in scene.view_layers:
            for asset_name in asset_names:
                obj = layer.objects.get(asset_name)
                if obj is None:
                    raise RuntimeError('Dependency object absent from saved scene: ' + asset_name)
                # View-layer base hiding keeps Object/Collection Info data
                # available to GN; global hide_viewport/exclusion may not.
                obj.hide_set(True, view_layer=layer)
    overview = bpy.data.scenes[SCENES[0][0]]
    bpy.context.window.scene = overview
    first = next(obj for obj in overview.objects if obj.get('pcg_recipe_id') == 0)
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    first.select_set(True)
    bpy.context.view_layer.objects.active = first
    view_state = {'scene': overview.name, 'perspective': 'ORTHO',
                  'location': [127.5, 90., 25.], 'distance': 390.,
                  'rotation_degrees_xyz': [65., 0., -30.], 'shading': 'MATERIAL'}
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != 'VIEW_3D':
                continue
            space = area.spaces.active
            space.clip_start, space.clip_end = 0.1, 3000.
            space.shading.type = view_state['shading']
            if space.region_3d is not None:
                view = space.region_3d
                view.view_location = Vector(view_state['location'])
                view.view_distance = view_state['distance']
                view.view_rotation = Euler(tuple(math.radians(value) for value in
                                                 view_state['rotation_degrees_xyz']), 'XYZ').to_quaternion()
                view.view_perspective = view_state['perspective']
    # This only affects this disposable worker process. Avoid creating a
    # redundant intermediate .blend1 alongside the requested fresh candidate.
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False, compress=True)
    return view_state


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', default=ACCEPTED_SOURCE)
    parser.add_argument('--source-sha256', default=ACCEPTED_SHA256)
    parser.add_argument('--research-registry', default='.agents/agents/blender-agent/scripts/pcg/registry/recipes.v1.json')
    parser.add_argument('--target', default='Data/261006-PCG/candidates/refactor-step6/PCG-Release-Final-v1.blend')
    parser.add_argument('--recovery', default='Data/261006-PCG/backups/refactor-step6/PCG-Release-Final-v1.initial.blend')
    parser.add_argument('--report', required=True)
    parser.add_argument('--preflight', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if bpy.data.filepath:
        raise ValueError('Use a fresh factory-startup writer')
    source = resolve_project_path(args.source, ROOT)
    target = output_path(args.target, root=ROOT, allowed_root='Data/261006-PCG/candidates/refactor-step6', suffixes=('.blend',))
    recovery = output_path(args.recovery, root=ROOT, allowed_root='Data/261006-PCG/backups/refactor-step6', suffixes=('.blend',))
    report = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/refactor-step6', suffixes=('.json',))
    preflight_path = resolve_project_path(args.preflight, ROOT)
    preflight = read_json(preflight_path)
    if preflight.get('passed') is not True or preflight.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('An exact fresh-target preflight is required')
    if any(path.exists() for path in (target, recovery, report)):
        raise FileExistsError('Target, independent recovery and report must be fresh')
    source_before = file_record(source)
    if source_before['sha256'] != args.source_sha256:
        raise ValueError('Accepted source bytes differ')
    registry_path = resolve_project_path(args.research_registry, ROOT)
    registry_before = file_record(registry_path)
    research = read_json(registry_path)
    if len(research['recipes']) != 12 or {row['id'] for row in research['recipes']} != set(range(12)) or {
            row['type'] for row in research['recipes']} != {0, 1, 2}:
        raise ValueError('Expected the accepted twelve-recipe classification')
    started = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
    master = bpy.data.node_groups.get(MASTER)
    if master is None:
        raise ValueError('Accepted native master is absent')
    original_map = bpy.data.user_map()
    original_records = {value: id_record(value) for value in original_map}
    master_dependencies = recursive_dependencies({master}, dependencies_from_users(original_map))
    assets = {value for value in master_dependencies if isinstance(value, bpy.types.Object)}
    scenes, scene_records, hidden = make_scenes(master, research, assets)
    # Collections referenced by GN remain ID dependencies even when their
    # objects are linked into this dedicated scene collection for evaluation.
    roots = {*scenes, master}
    selected = recursive_dependencies(roots, dependencies_from_users(bpy.data.user_map()))
    omitted = [record for value, record in original_records.items() if value not in selected]
    omitted.sort(key=lambda row: (row['type'], row['name']))
    # Plain records must be captured before open_mainfile invalidates old IDs.
    master_dependency_records = id_records(master_dependencies)
    selected_records = id_records(selected)
    asset_names = sorted(obj.name for obj in assets)
    hidden_name = hidden.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if any(path.exists() for path in (target, recovery, report)):
        raise FileExistsError('A target appeared after preparation')
    # Native dependency expansion preserves every RNA ID dependency, including
    # node socket defaults, material graphs, images, modifiers and collections.
    bpy.data.libraries.write(str(target), roots, path_remap='RELATIVE_ALL',
                             fake_user=True, compress=True)
    view_state = prepare_saved_view(target, asset_names)
    recovery.parent.mkdir(parents=True, exist_ok=True)
    with target.open('rb') as source_stream, recovery.open('xb') as recovery_stream:
        shutil.copyfileobj(source_stream, recovery_stream)
    candidate_record, recovery_record = file_record(target), file_record(recovery)
    if candidate_record['sha256'] != recovery_record['sha256']:
        raise RuntimeError('Independent recovery differs')
    if file_record(source) != source_before or file_record(registry_path) != registry_before:
        raise RuntimeError('Read-only construction inputs changed')
    write_json(report, {'schema': 'pcg.slim-release-build/v1',
        'built_utc': datetime.now(timezone.utc).isoformat(), 'saved': True,
        'source': source_before, 'research_registry': registry_before,
        'preflight': file_record(preflight_path), 'worker': file_record(__file__),
        'candidate': candidate_record, 'recovery': recovery_record,
        'scenes': scene_records, 'master': MASTER,
        'master_dependency_ids': master_dependency_records,
        'linked_dependency_objects': asset_names,
        'hidden_asset_collection': hidden_name,
        'saved_view': view_state,
        'selected_id_counts': dict(sorted(Counter(row['type'] for row in selected_records).items())),
        'selected_ids': selected_records,
        'original_id_counts': dict(sorted(Counter(row['type'] for row in original_records.values()).items())),
        'omitted_original_ids': omitted,
        'construction_seconds': time.perf_counter() - started,
        'scope': 'Four metric display scenes and native-master dependencies written by native Blender ID expansion, reopened and saved with an overview UI in the same writer timeline. Dependency objects use per-view-layer hiding. Original accepted source and studies remain unchanged. Construction reopen and ID selection are construction evidence; independent reopen/output validation is required. No topology or runtime performance change is claimed.'})
    print('__SLIM_RELEASE_SAVED__', candidate_record, flush=True)


if __name__ == '__main__':
    main()
