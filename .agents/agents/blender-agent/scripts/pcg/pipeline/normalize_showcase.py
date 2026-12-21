"""Normalize the release's saved examples, without editing recipe definitions.

Run through current.py showcase-normalize; every output path must be fresh.
Third-batch dimensions remain authored facts. Uniform object scales give all
examples of one category the same display height, without stretching parts.
"""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import shutil
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.mesh import mesh_record
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import assign_parameters, parameters
from pcg.qa.integration_validate import dependency_snapshot
from pcg.registry.runtime_v4 import load_registry

ROOT = project_root()
FOLDER = 'Data/261006-PCG/'
MASTER = 'PCG_Building_Modular_v2'
SCENES = {'PCG_Modular_release': None, 'PCG_Houses': 0,
          'PCG_Apartments': 1, 'PCG_Towers': 2}
# User-confirmed presentation grouping. Existing type/style/typology routes
# remain stable: these two urban terraces are still called through House.
DISPLAY_OVERRIDES = {0: 1, 12: 1}
PRESETS = {
    0: {'label': 'HOUSES', 'height': 9., 'y': 0., 'parameters': {
        'Width': 12., 'Depth': 10., 'Floors': 2, 'Floor Height': 3.,
        'Roof Height': 1.8, 'Units': 2}},
    1: {'label': 'APARTMENTS', 'height': 18., 'y': 65., 'parameters': {
        'Width': 24., 'Depth': 18., 'Floors': 5, 'Floor Height': 3.2,
        'Roof Height': 1.5, 'Units': 4}},
    2: {'label': 'TOWERS', 'height': 65., 'y': 140., 'parameters': {
        'Width': 26., 'Depth': 20., 'Floors': 18, 'Floor Height': 3.3,
        'Roof Height': 1.5, 'Units': 6}},
}


def main():
    import bpy
    from mathutils import Euler, Vector
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', default=FOLDER+'261006-PCG.blend')
    parser.add_argument('--target', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source = resolve_project_path(args.source, ROOT)
    target = output_path(args.target, root=ROOT,
        allowed_root=FOLDER+'candidates/showcase-normalization', suffixes=('.blend',))
    backup = output_path(FOLDER+'backups/showcase-normalization/'+target.stem+'.before.blend',
        root=ROOT, allowed_root=FOLDER+'backups/showcase-normalization', suffixes=('.blend',))
    report = output_path(args.report, root=ROOT, allowed_root=FOLDER+'reports/showcase-normalization')
    preflight_path = resolve_project_path(args.preflight, ROOT)
    preflight = read_json(preflight_path)
    if preflight.get('passed') is not True or preflight.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('Fresh candidate preflight is required')
    if source == target or target.exists() or backup.exists():
        raise FileExistsError('Use fresh candidate and recovery paths')
    before = file_record(source)
    protected_names = ['Library.blend', FOLDER+'261006-PCG.blend', *[FOLDER+'references/'+name for name in (
        '261006-PCG-References.blend', '261011-PCG-References.blend', '261017-PCG-References.blend')]]
    protected = [file_record(ROOT/name) for name in protected_names]
    registry = load_registry(verify=False)
    rows = {row['id']: row for row in registry['recipes']}
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=True)
    if set(bpy.data.scenes.keys()) != set(SCENES):
        raise ValueError('Expected the four release scenes')
    if any(obj.get('pcg_showcase_label') for obj in bpy.data.objects):
        raise ValueError('This file already has a normalized showcase; use its prior source for a new version')
    native = dependency_snapshot([MASTER])
    moved = []
    houses, apartments = bpy.data.scenes['PCG_Houses'], bpy.data.scenes['PCG_Apartments']
    old_collections = {houses.collection, *houses.collection.children_recursive}
    for obj in list(houses.objects):
        if obj.get('pcg_recipe_id') not in DISPLAY_OVERRIDES:
            continue
        if len(obj.users_scene) != 1:
            raise ValueError('Cannot move a sample shared with another scene')
        prior_name = obj.name
        apartments.collection.objects.link(obj)
        for collection in list(obj.users_collection):
            if collection in old_collections:
                collection.objects.unlink(obj)
        obj.name = obj.name.replace('PCG_Houses', 'PCG_Apartments', 1)
        moved.append({'recipe_id': obj['pcg_recipe_id'], 'from_scene': houses.name,
                      'to_scene': apartments.name, 'old_object': prior_name, 'object': obj.name})
    if {row['recipe_id'] for row in moved} != set(DISPLAY_OVERRIDES):
        raise ValueError('Expected both confirmed urban terrace examples in the source house scene')
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, backup)
    if file_record(backup)['sha256'] != before['sha256']:
        raise RuntimeError('Recovery copy differs from input')
    records, categories, evaluated = [], {}, {}
    for name, category in SCENES.items():
        scene = bpy.data.scenes[name]
        bpy.context.window.scene = scene
        samples = sorted((obj for obj in scene.objects if obj.get('pcg_recipe_id') is not None),
                         key=lambda obj: obj['pcg_recipe_id'])
        expected = {key for key, row in rows.items()
                    if category is None or DISPLAY_OVERRIDES.get(key, row['type']) == category}
        if {obj['pcg_recipe_id'] for obj in samples} != expected or len(samples) != len(expected):
            raise ValueError('Missing or duplicate saved sample in '+name)
        for obj in samples:
            row = rows[obj['pcg_recipe_id']]
            display_type = DISPLAY_OVERRIDES.get(row['id'], row['type'])
            mods = [mod for mod in obj.modifiers if mod.type == 'NODES' and mod.node_group.name == MASTER]
            if len(mods) != 1 or obj.parent or any(abs(v) > 1e-6 for v in obj.rotation_euler):
                raise ValueError('Unexpected sample binding or transform: '+obj.name)
            mod = mods[0]
            prior = {'parameters': parameters(mod), 'location': list(obj.location), 'scale': list(obj.scale)}
            if row['id'] < 12:
                assign_parameters(mod, PRESETS[display_type]['parameters'], defaults=False)
            obj.update_tag()
            records.append({'scene': name, 'object': obj.name, 'recipe_id': row['id'],
                            'category': display_type, 'source_category': row['type'], 'before': prior,
                            'parameters': parameters(mod), 'dimension_policy': row.get('dimension_policy', 'parametric')})
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        for obj in samples:
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph),
                preserve_all_data_layers=True, depsgraph=graph)
            try:
                record = mesh_record(mesh)
                if not record['finite'] or not record['vertices'] or not record['faces']:
                    raise ValueError('Invalid/empty sample: '+obj.name)
                record.pop('catalogue', None)
                evaluated[obj.name] = record
            finally:
                bpy.data.meshes.remove(mesh)
        categories[name] = samples
    # Use one pitch for all three rows, measured from actual normalized extents.
    widths = []
    depths = {key: [] for key in PRESETS}
    for record in records:
        bounds = evaluated[record['object']]['bounds']
        scale = PRESETS[record['category']]['height']/(bounds[1][2]-bounds[0][2])
        widths.append((bounds[1][0]-bounds[0][0])*scale)
        depths[record['category']].append((bounds[1][1]-bounds[0][1])*scale)
    pitch = max(44., max(widths)+10.)
    label_material = bpy.data.materials.new('PCG_Showcase_Label')
    label_material.diffuse_color = (.055, .075, .1, 1.)
    label_material.use_nodes = True
    label_material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (.055, .075, .1, 1.)
    for name, samples in categories.items():
        scene = bpy.data.scenes[name]
        category = SCENES[name]
        scene['pcg_showcase_policy'] = 'category-parameters-and-uniform-height/v2'
        scene['pcg_showcase_presets_json'] = json.dumps(PRESETS, sort_keys=True)
        scene['pcg_showcase_display_overrides_json'] = json.dumps(DISPLAY_OVERRIDES, sort_keys=True)
        for type_id, preset in PRESETS.items():
            group = [obj for obj in samples
                     if DISPLAY_OVERRIDES.get(obj['pcg_recipe_id'], rows[obj['pcg_recipe_id']]['type']) == type_id]
            if not group:
                continue
            y = preset['y'] if category is None else 0.
            for index, obj in enumerate(group):
                bounds = evaluated[obj.name]['bounds']
                factor = preset['height']/(bounds[1][2]-bounds[0][2])
                obj.scale = (factor,)*3
                obj.location = ((index-(len(group)-1)/2)*pitch-(bounds[0][0]+bounds[1][0])/2*factor,
                                y-(bounds[0][1]+bounds[1][1])/2*factor, -bounds[0][2]*factor)
                obj['pcg_showcase_target_height'] = preset['height']
                obj['pcg_showcase_category'] = type_id
                obj['pcg_showcase_policy'] = 'uniform-display-scale/v1'
            curve = bpy.data.curves.new('PCG_Showcase.'+name+'.'+preset['label'], 'FONT')
            curve.body = f'{preset["label"]}  /  {len(group)} TYPES  /  H = {preset["height"]:g} m'
            curve.size = 2.5
            curve.materials.append(label_material)
            label = bpy.data.objects.new(curve.name, curve)
            label['pcg_showcase_label'] = True
            scene.collection.objects.link(label)
            label.location = (-(len(group)-1)/2*pitch-max(widths)/2,
                              y-max(depths[type_id])/2-9., .01)
    for record in records:
        obj = bpy.data.objects[record['object']]
        record.update(location=list(obj.location), scale=list(obj.scale), local_mesh=evaluated[obj.name])
    overview = bpy.data.scenes['PCG_Modular_release']
    bpy.context.window.scene = overview
    first = next(obj for obj in categories[overview.name] if obj['pcg_recipe_id'] == 0)
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    first.select_set(True)
    bpy.context.view_layer.objects.active = first
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.clip_start, space.clip_end = .1, 5000.
                space.region_3d.view_location = Vector((0., 68., 24.))
                space.region_3d.view_distance = max(390., pitch*8.5)
                space.region_3d.view_rotation = Euler((math.radians(58), 0., 0.), 'XYZ').to_quaternion()
                space.region_3d.view_perspective = 'ORTHO'
    note = bpy.data.texts.new('PCG_Showcase_Normalization_v2.txt')
    note.write('Saved examples only. Houses / apartments / towers occupy separate rows.\n'
               'Legacy parametric examples use category parameter presets.\n'
               'All examples use uniform display scales for heights 9 / 18 / 65 m.\n'
               'Third-batch inputs retain authored dimensions and floor counts.\n'
               'Display rows each contain six recipes. IDs 0 and 12 are presented with apartments.\n'
               'Their generator classification remains House, preserving existing calls.\n'
               'Display height is not a certification of arbitrary recipe dimensions.\n')
    note.use_fake_user = True
    if dependency_snapshot([MASTER]) != native:
        raise RuntimeError('A recipe dependency changed during showcase editing')
    if file_record(source) != before or [file_record(ROOT/name) for name in protected_names] != protected:
        raise RuntimeError('A source or protected file changed concurrently')
    target.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, check_existing=False)
    write_json(report, {'schema': 'pcg.showcase-normalization-build/v1', 'saved': True,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'source': before,
        'candidate': file_record(target), 'recovery': file_record(backup),
        'preflight': file_record(preflight_path), 'writer': file_record(__file__),
        'protected': protected, 'presets': PRESETS, 'column_pitch': pitch,
        'display_overrides': DISPLAY_OVERRIDES, 'moved_samples': moved,
        'native_dependencies': native, 'samples': records,
        'limits': 'Display normalization only; accepted generators and fixed-study dimension policy unchanged.'})
    print('__SHOWCASE_SAVED__', len(records), 'samples; pitch', pitch, flush=True)


if __name__ == '__main__':
    main()
