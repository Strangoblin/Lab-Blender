"""Append accepted native families to the release without rebuilding geometry.

The two immutable carriers are read only. The old twelve native roots and
sample bindings are preserved; registry data extends the public catalogue.
Native ID expansion writes only the four release scenes and their dependencies.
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
from pcg.core.io import file_record, read_json, verify_file, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import assign_parameters, parameters
from pcg.gn.catalog_v4 import MASTER, build_catalog
from pcg.pipeline.slim_release import dependencies_from_users, recursive_dependencies
from pcg.registry.runtime_v4 import DEFAULT, FAMILIES, load_registry, source_paths

ROOT = project_root()
FOLDER = 'Data/261006-PCG/'
SCENES = {'PCG_Modular_release': None, 'PCG_Houses': 0,
          'PCG_Apartments': 1, 'PCG_Towers': 2}
PROTECTED = ('Library.blend', FOLDER+'261006-PCG.blend',
    FOLDER+'references/261006-PCG-References.blend',
    FOLDER+'references/261011-PCG-References.blend',
    FOLDER+'references/261017-PCG-References.blend')


def add_samples(master, rows, hidden):
    import bpy
    output = []
    for name, category in SCENES.items():
        scene = bpy.data.scenes[name]
        added = [row for row in rows if category is None or row['type'] == category]
        cursor = len([obj for obj in scene.objects if obj.get('pcg_recipe_id') is not None])
        columns = 4 if category is None else 2
        for index, row in enumerate(added, cursor):
            title = name+f'.{row["id"]:02d} '+row['label']+' [Fixed size]'
            obj = bpy.data.objects.new(title, bpy.data.meshes.new(title+'.Input'))
            scene.collection.objects.link(obj)
            obj.location = ((index % columns)*85., (index//columns)*90., 0.)
            mod = obj.modifiers.new('Registered modular building', 'NODES')
            mod.node_group = master
            actual = assign_parameters(mod, row['sample_parameters'])
            obj['pcg_recipe_id'], obj['pcg_recipe_key'] = row['id'], row['key']
            obj['pcg_dimension_policy'] = row['dimension_policy']
            obj['pcg_fixed_parameters_json'] = json.dumps(row['fixed_parameters'], sort_keys=True)
            output.append({'scene': name, 'recipe_id': row['id'], 'object': obj.name,
                           'parameters': actual, 'location': list(obj.location)})
    return output


def save_view(target, asset_names, new_count, text_contents):
    import bpy
    from mathutils import Euler, Vector
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False)
    if set(bpy.data.scenes) != {bpy.data.scenes[name] for name in SCENES}:
        raise RuntimeError('Native dependency serialization changed the four-scene release')
    hidden = bpy.data.collections['PCG_Internal_Assets']
    if not hidden.hide_render:
        raise RuntimeError('Internal assets must remain hidden from ordinary rendering')
    # Text IDs are not reliably retained by the native library carrier. Add
    # the plain manifest after its construction reopen, before the normal
    # main-file save, within this same exclusive writer timeline.
    for name, content in text_contents.items():
        text = bpy.data.texts.get(name)
        if text is not None and text.as_string() != content:
            raise RuntimeError('Unexpected text identity after construction reopen')
        if text is None:
            text = bpy.data.texts.new(name)
            text.write(content)
        text.use_fake_user = True
    for name in SCENES:
        scene = bpy.data.scenes[name]
        for layer in scene.view_layers:
            for asset_name in asset_names:
                obj = layer.objects.get(asset_name)
                if obj is None:
                    raise RuntimeError('A required native object is absent from the saved view layer')
                obj.hide_set(True, view_layer=layer)
    overview = bpy.data.scenes['PCG_Modular_release']
    bpy.context.window.scene = overview
    first = next(obj for obj in overview.objects if obj.get('pcg_recipe_id') == 0)
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    first.select_set(True)
    bpy.context.view_layer.objects.active = first
    location = (127.5, 180. if new_count > 2 else 135., 40.)
    distance = 580. if new_count > 2 else 480.
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.clip_start, space.clip_end = .1, 5000.
                space.shading.type = 'MATERIAL'
                view = space.region_3d
                if view is not None:
                    view.view_location = Vector(location)
                    view.view_distance = distance
                    view.view_rotation = Euler((math.radians(65), 0, math.radians(-30)), 'XYZ').to_quaternion()
                    view.view_perspective = 'ORTHO'
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, check_existing=False)
    return {'scene': overview.name, 'location': location, 'distance': distance, 'perspective': 'ORTHO'}


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', choices=(*FAMILIES, 'all'), default='all')
    parser.add_argument('--registry', default=DEFAULT)
    parser.add_argument('--target', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Use a fresh factory-startup writer')
    target = output_path(args.target, root=ROOT, allowed_root=FOLDER+'candidates/batch3-integration', suffixes=('.blend',))
    recovery = output_path(FOLDER+'backups/batch3-integration/'+target.stem+'.initial.blend',
        root=ROOT, allowed_root=FOLDER+'backups/batch3-integration', suffixes=('.blend',))
    report = output_path(args.report, root=ROOT, allowed_root=FOLDER+'reports/batch3-integration')
    preflight_path = resolve_project_path(args.preflight, ROOT)
    receipt = read_json(preflight_path)
    if receipt.get('passed') is not True or receipt.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('Exact fresh candidate coordination is required')
    if target.exists() or recovery.exists():
        raise FileExistsError('Use fresh candidate and independent recovery paths')
    registry = load_registry(args.registry)
    if not verify_file(registry['research_registry']):
        raise ValueError('The public-interface research registry binding changed')
    registry_record = file_record(ROOT/args.registry)
    paths = source_paths(registry, verify=False)
    protected = [file_record(ROOT/path) for path in PROTECTED]
    # Rebuilding a fresh candidate remains valid after the formal file was
    # upgraded. Its current bytes are protected from concurrent edits below;
    # only the separate publisher may decide whether replacing it is allowed.
    selected = list(FAMILIES) if args.scope == 'all' else [args.scope]
    rows = [row for row in registry['recipes'] if row['id'] < 12 or row.get('family') in selected]
    new_rows = [row for row in rows if row['id'] >= 12]
    bpy.ops.wm.open_mainfile(filepath=str(paths['release']), load_ui=True)
    if set(bpy.data.scenes.keys()) != set(SCENES):
        raise ValueError('Accepted release must contain exactly the four production scenes')
    old_master = bpy.data.node_groups[MASTER]
    old_samples = [(mod, parameters(mod)) for obj in bpy.data.objects for mod in obj.modifiers
                   if mod.type == 'NODES' and mod.node_group == old_master]
    if len(old_samples) != 24:
        raise ValueError('Expected twenty-four accepted production samples')
    wanted = [row['root_group'] for row in new_rows]
    if any(name in bpy.data.node_groups for name in wanted):
        raise ValueError('A new native family name collides with accepted release data')
    with bpy.data.libraries.load(str(paths['batch3']), link=False) as (available, loaded):
        if not set(wanted) <= set(available.node_groups):
            raise ValueError('An accepted third-batch native family is missing')
        loaded.node_groups = list(wanted)
    if [tree.name for tree in loaded.node_groups] != wanted:
        raise ValueError('Append renamed an accepted native group')
    trees = {row['id']: bpy.data.node_groups[row['root_group']] for row in rows}
    research = read_json(ROOT/'.agents/agents/blender-agent/scripts/pcg/registry/recipes.v1.json')
    research['recipes'] = [*research['recipes'], *new_rows]
    old_master.name = '__Previous_Twelve_Recipe_Catalog'
    master = build_catalog({**registry, 'recipes': rows}, research, trees)
    for mod, values in old_samples:
        mod.node_group = master
        if assign_parameters(mod, values) != values:
            raise RuntimeError('Rebinding changed an accepted sample parameter')
    hidden = bpy.data.collections['PCG_Internal_Assets']
    closure = recursive_dependencies({master}, dependencies_from_users(bpy.data.user_map()))
    assets = {value for value in closure if isinstance(value, bpy.types.Object)}
    for obj in assets:
        if obj.name not in hidden.objects:
            hidden.objects.link(obj)
    added = add_samples(master, new_rows, hidden)
    manifest = {'schema': 'pcg.release-integration/v1', 'registry': registry_record,
        'sources': registry['sources'], 'scope': selected, 'recipes': [row['id'] for row in rows],
        'default_scene': 'PCG_Modular_release', 'dimension_policy': 'Batch 3 fixed accepted dimensions; two seeds only.'}
    manifest_text = bpy.data.texts.new('PCG_Integration.json')
    manifest_text.use_fake_user = True
    manifest_text.write(json.dumps(manifest, ensure_ascii=False, indent=2))
    readme = bpy.data.texts.new('README_PCG_18_Recipes.txt')
    readme.use_fake_user = True
    readme.write('REGISTERED BUILDINGS / TYPE + STYLE + TYPOLOGY\n'
        'Batches 1/2 retain their dimensional controls and original indices.\n'
        'Batch 3 appends six fixed-size types. Copy their labelled samples; change Structure Seed / Surface Seed.\n'
        'Batch 3 dimensions are locked; native State records requested and effective nominal parameters.\n'
        'Storey elevations and base budgets are authored in each native recipe; nominal Floors x Floor Height is not total height.\n'
        'PCG_Houses / PCG_Apartments / PCG_Towers are metre-scale type samples.\n'
        'Hidden PCG_Internal_Assets supplies live native dependencies; keep it when copying the generator.\n\n'+
        '\n'.join(f'{row["id"]}: type {row["type"]}, style {row["style"]}, typology {row["typology"]} - {row.get("label", row["key"])}'
                    for row in rows))
    scenes = [bpy.data.scenes[name] for name in SCENES]
    text_contents = {item.name: item.as_string() for item in (manifest_text, readme)}
    asset_names = sorted(obj.name for obj in assets)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or recovery.exists():
        raise FileExistsError('Fresh output appeared during preparation')
    bpy.data.libraries.write(str(target), {*scenes, master, manifest_text, readme},
                             path_remap='RELATIVE_ALL', fake_user=False, compress=True)
    view = save_view(target, asset_names, len(new_rows), text_contents)
    recovery.parent.mkdir(parents=True, exist_ok=True)
    with target.open('rb') as a, recovery.open('xb') as b:
        shutil.copyfileobj(a, b)
    if file_record(target)['sha256'] != file_record(recovery)['sha256']:
        raise RuntimeError('Independent candidate recovery differs')
    if (any(file_record(ROOT/item['path']) != item for item in protected)
            or any(file_record(paths[role]) != item for role, item in registry['sources'].items())
            or file_record(ROOT/args.registry) != registry_record):
        raise RuntimeError('A read-only input changed concurrently')
    if not verify_file(registry['research_registry']):
        raise RuntimeError('The public-interface registry changed during construction')
    write_json(report, {'schema': 'pcg.release-integration-build/v1', 'saved': True,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'candidate': file_record(target),
        'recovery': file_record(recovery), 'sources': registry['sources'], 'registry': registry_record,
        'preflight': file_record(preflight_path), 'protected': protected, 'scope': selected,
        'native_recipes': [row['id'] for row in rows], 'added_samples': added,
        'asset_objects': len(asset_names), 'saved_view': view,
        'implementation': [file_record(Path(__file__)), file_record(SCRIPTS/'pcg/gn/catalog_v4.py'),
            file_record(SCRIPTS/'pcg/registry/runtime_v4.py'), file_record(SCRIPTS/'pcg/gn/catalog_v2.py')],
        'scope_note': 'No building geometry generation or scale transform; accepted native dependencies and four-scene presentation only.'})
    print('__INTEGRATION_SAVED__', file_record(target), flush=True)


if __name__ == '__main__':
    main()
