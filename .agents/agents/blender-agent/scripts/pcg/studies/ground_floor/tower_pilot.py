"""Replace only the British tower study and add a deterministic native pilot.

The accepted apartment pilot is the immutable input. Presentation scenes are
rebuilt only after proving they contain display instances, labels, cameras,
lights and presentation floors; the other five reference definitions survive.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys

SCRIPTS = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import assign_parameters, parameter_inventory
from pcg.studies.ground_floor.build import COLORS, PROTECTED, publish_study, setup_scene
from pcg.studies.ground_floor.mesh import Study
from pcg.studies.ground_floor.tower_classic import build_assets, build_reference, plan

ROOT = project_root()
SOURCE = 'Data/261006-PCG/candidates/batch3-pilot/Apartment-Deterministic-v2.blend'
SOURCE_SHA = 'dd9dcb4a124be9c1f2bac4496c4870982bd5c1bf4ea2299261c96e0e925ee059'
REFERENCE_ID = 'B3-BR-T'
REFERENCE_TEXT = 'README_261017_Batch3.txt'
REBUILD_SCENES = ('B3_Overview', 'B3_Towers', 'B3_Base_BR')


def _reference_manifest(bpy):
    text = bpy.data.texts.get(REFERENCE_TEXT)
    if text is None:
        raise ValueError('Accepted source reference manifest is absent')
    body = text.as_string()
    manifest = json.loads(body[body.index('{'):])
    records = manifest.get('studies', [])
    expected = {'B3-BR-H', 'B3-EA-H', 'B3-BR-A', 'B3-EA-A', 'B3-BR-T', 'B3-EA-T'}
    if (manifest.get('schema') != 'pcg.batch3-fixed-studies/v1'
            or len(records) != 6 or {r['id'] for r in records} != expected):
        raise ValueError('Source must contain the six accepted reference records')
    return text, manifest


def _remove_unused_data(bpy, kind, data):
    if data is None or data.users != 0:
        return
    owners = {'MESH': bpy.data.meshes, 'FONT': bpy.data.curves,
              'CAMERA': bpy.data.cameras, 'LIGHT': bpy.data.lights}
    if kind in owners:
        owners[kind].remove(data)


def _remove_presentation_scene(bpy, name, reference_ids):
    scene = bpy.data.scenes.get(name)
    if scene is None or list(scene.collection.children):
        raise ValueError('Expected a direct-object presentation scene: ' + name)
    objects = list(scene.objects)
    for obj in objects:
        if obj.get('b3_prototype_id') or set(obj.users_scene) != {scene}:
            raise ValueError('Presentation deletion would touch shared/prototype data: ' + obj.name)
        display_id = obj.get('b3_display_id')
        display = (display_id in reference_ids and obj.type == 'EMPTY'
                   and obj.instance_type == 'COLLECTION'
                   and obj.instance_collection is not None
                   and obj.instance_collection.get('b3_prototype_id') == display_id)
        label = (obj.type == 'FONT' and any(obj.data.body.startswith(identity + ' | ')
                 and obj.name.startswith(identity + '.Label') for identity in reference_ids))
        camera = obj.type == 'CAMERA' and obj == scene.camera
        light = obj.type == 'LIGHT' and obj.data.type == 'SUN' and obj.name.startswith(name + '.Sun')
        floor = (obj.type == 'MESH' and obj.get('display_only') is True
                 and obj.name.startswith(name + '.DisplayFloor'))
        if not (display or label or camera or light or floor):
            raise ValueError('Unclassified object in presentation scene: ' + obj.name)
    if bpy.context.window.scene == scene:
        alternative = next((other for other in bpy.data.scenes if other != scene
                            and other.name not in REBUILD_SCENES), None)
        if alternative is None:
            raise ValueError('No retained scene available during presentation replacement')
        bpy.context.window.scene = alternative
    world = scene.world
    removed = []
    for obj in objects:
        data, kind = obj.data, obj.type
        removed.append(obj.name)
        bpy.data.objects.remove(obj, do_unlink=True)
        _remove_unused_data(bpy, kind, data)
    bpy.data.scenes.remove(scene)
    if world is not None and world.users == 0:
        bpy.data.worlds.remove(world)
    return {'scene': name, 'objects': removed, 'display_only_verified': True}


def _remove_old_reference(bpy):
    collection = bpy.data.collections.get(REFERENCE_ID)
    if collection is None or collection.get('b3_prototype_id') != REFERENCE_ID:
        raise ValueError('Exact old British tower definition is absent')
    if list(collection.children):
        raise ValueError('Unexpected nested collections in the old British tower')
    instances = [o.name for o in bpy.data.objects if o.instance_collection == collection]
    if instances or collection.users:
        raise ValueError('Old British tower still has consumers: ' + repr(instances))
    objects = list(collection.objects)
    for obj in objects:
        if (obj.get('b3_prototype_id') != REFERENCE_ID
                or set(obj.users_collection) != {collection}):
            raise ValueError('Old reference definition contains shared/unclassified object: ' + obj.name)
    names = []
    for obj in objects:
        names.append(obj.name)
        data, kind = obj.data, obj.type
        bpy.data.objects.remove(obj, do_unlink=True)
        _remove_unused_data(bpy, kind, data)
    bpy.data.collections.remove(collection)
    return names


def _retained_state(bpy, identities):
    """In-process guard against touching the five other prototype definitions."""
    result = {}
    for identity in sorted(identities):
        collection = bpy.data.collections.get(identity)
        if collection is None or collection.get('b3_prototype_id') != identity:
            raise ValueError('Retained reference definition is absent: ' + identity)
        result[identity] = {'collection': collection.as_pointer(),
            'metadata': collection.get('metadata'), 'probes': collection.get('probes'),
            'objects': sorted((obj.name, obj.as_pointer(),
                               obj.data.as_pointer() if obj.data else None,
                               tuple(float(v) for row in obj.matrix_local for v in row))
                              for obj in collection.objects)}
    return result


def _apartment_state(bpy):
    result = {}
    for obj in bpy.data.objects:
        if obj.get('b3_pilot') == 'BR-A':
            result[obj.name] = (obj.as_pointer(), obj.data.as_pointer(),
                tuple((modifier.name, modifier.node_group.as_pointer(),
                       record_hash(parameter_inventory(modifier)))
                      for modifier in obj.modifiers if modifier.type == 'NODES'))
    if len(result) != 3:
        raise ValueError('Accepted source must retain three British apartment pilot definitions')
    return result


def main():
    import bpy
    from pcg.gn.ground_tower import compile_tower

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if bpy.data.filepath:
        raise ValueError('Tower pilot writer requires factory startup')
    target = output_path(args.target, root=ROOT,
        allowed_root='Data/261006-PCG/candidates/batch3-tower', suffixes=('.blend',))
    report = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-tower')
    recovery = output_path('Data/261006-PCG/backups/batch3-tower/' + target.stem + '.initial.blend',
        root=ROOT, allowed_root='Data/261006-PCG/backups/batch3-tower', suffixes=('.blend',))
    preflight_path = resolve_project_path(args.preflight, ROOT)
    receipt = read_json(preflight_path)
    if receipt.get('passed') is not True or receipt.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('Exact fresh target preflight required')
    if target.exists() or recovery.exists():
        raise FileExistsError('Fresh tower pilot target or recovery already exists')
    source = ROOT / SOURCE
    if file_record(source)['sha256'] != SOURCE_SHA:
        raise ValueError('Accepted apartment pilot source identity changed')
    protected_paths = (*PROTECTED, 'Data/261006-PCG/references/261017-PCG-References.blend')
    protected = [file_record(ROOT / name) for name in protected_paths]
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=True)
    palette = {key: bpy.data.materials['B3.' + key] for key in COLORS}
    text, manifest = _reference_manifest(bpy)
    identities = {record['id'] for record in manifest['studies']}
    retained = _retained_state(bpy, identities - {REFERENCE_ID})
    apartment = _apartment_state(bpy)
    removed_scenes = [_remove_presentation_scene(bpy, name, identities) for name in REBUILD_SCENES]
    removed_reference = _remove_old_reference(bpy)

    study = Study(REFERENCE_ID, 'Classic British stone office - Adelaide-type adaptation', 'towers', 'BR')
    build_reference(study)
    replacement = publish_study(study, palette)
    manifest['studies'] = [replacement if record['id'] == REFERENCE_ID else record
                           for record in manifest['studies']]
    setup_scene('B3_Overview', manifest['studies'], overview=True)
    setup_scene('B3_Towers', [record for record in manifest['studies'] if record['category'] == 'towers'])
    setup_scene('B3_Base_BR', [replacement], closeup=8.0)

    assets = Study('B3-BR-T-Assets', 'Classic British tower anchored details', 'towers', 'BR')
    specs = build_assets(assets)
    assets.part('fixed_site').box((0, 0, -0.12), (26.2, 20.2, 0.24), 'stone')
    specs['fixed_site'] = {'stream': 'Surface', 'domain': 'fixed', 'slot': None, 'family': 'all'}
    collection = bpy.data.collections.new('B3_Tower_Declared_Assets')
    objects = {}
    keys = list(palette)
    for key, part in assets.parts.items():
        if key not in specs or not part.faces:
            raise ValueError('Unexpected or empty tower detail asset: ' + key)
        mesh = bpy.data.meshes.new('B3.Tower.Asset.' + key)
        mesh.from_pydata(part.vertices, [], part.faces)
        mesh.update()
        for material in palette.values():
            mesh.materials.append(material)
        attribute = mesh.attributes.new('b3_material_role', 'INT', 'FACE')
        for polygon, role, datum in zip(mesh.polygons, part.materials, attribute.data):
            polygon.material_index = keys.index(role)
            datum.value = keys.index(role)
        obj = bpy.data.objects.new('B3.Tower.Asset.' + key, mesh)
        obj['b3_asset_group'] = key
        obj['b3_asset_spec'] = json.dumps(specs[key], sort_keys=True)
        collection.objects.link(obj)
        objects[key] = obj
    group = compile_tower(objects, palette, specs)
    definitions = bpy.data.scenes.new('B3_Tower_Pilot_Definitions')
    bpy.context.window.scene = definitions
    pilots = []
    for mode in range(3):
        resolved = plan(mode)
        name = 'B3_BR_T_Mode' + str(mode)
        family = bpy.data.collections.new(name)
        definitions.collection.children.link(family)
        mesh = bpy.data.meshes.new(name + '.Empty')
        obj = bpy.data.objects.new(name + '.PCG', mesh)
        family.objects.link(obj)
        modifier = obj.modifiers.new('Native deterministic tower base', 'NODES')
        modifier.node_group = group
        assign_parameters(modifier, {'Base Mode': mode})
        obj['b3_pilot'] = 'BR-T'
        obj['b3_base_mode'] = mode
        pilots.append({'id': name, 'title': resolved['mode_name'], 'category': 'towers',
                       'style': 'BR', 'bounds': replacement['bounds']})
    overview = setup_scene('B3_BR_T_Pilot', pilots)
    for mode, record in enumerate(pilots):
        setup_scene('B3_BR_T_Base_' + str(mode), [record], closeup=8.0)
    comparison = setup_scene('B3_BR_T_Base_Comparison', pilots, closeup=8.0)
    # A wide strip gives the three ground floors useful image space. Individual
    # Base scenes retain their closer 4:3 cameras for inspecting recess depth.
    comparison.render.resolution_x = 2400
    comparison.render.resolution_y = 540

    manifest['updated_utc'] = datetime.now(timezone.utc).isoformat()
    manifest['scenes'] = sorted(scene.name for scene in bpy.data.scenes if scene.name.startswith('B3_'))
    manifest['british_tower_update'] = {
        'reference': 'Adelaide House, 1924-25, facade vocabulary',
        'adaptation': 'Original flat-site twelve-storey rectangular office; all dimensions estimated',
        'ground_states': [plan(mode)['mode_name'] for mode in range(3)],
        'state_basis': 'Project design extrapolations, not three surveyed forms of Adelaide House',
        'source_apartment_pilot': SOURCE,
    }
    text.clear()
    text.write('THIRD BATCH - FIXED PROTOTYPES AND DETERMINISTIC BASE PILOTS\n'
        'Six reference definitions remain, with the British tower replaced by an original Adelaide-type office.\n'
        'Adelaide House has eleven storeys, including two below its London Bridge entrance.\n'
        'This model instead has twelve storeys on a flat site; dimensions are estimates, not a survey.\n'
        'The stone base, recessed glass lobby and deep colonnade are original PCG design extrapolations.\n'
        'Category scenes use metres; overview towers are display-scaled. Exterior/visible ground spaces only.\n\n'
        + json.dumps(manifest, ensure_ascii=False, indent=2))
    bpy.data.texts.new('README_B3_BR_T_Pilot.txt').write(
        'CLASSIC BRITISH OFFICE - THREE DETERMINISTIC GROUND STATES\n'
        'Main scene: B3_BR_T_Pilot; comparison: B3_BR_T_Base_Comparison.\n'
        'Base Mode 0: closed stone base; 1: recessed glass lobby; 2: deep stone colonnade.\n'
        'Fixed 24x18m body, six front stone supports, rear grounded core, soffit and eleven upper floors.\n'
        'Adelaide House supplies facade/material vocabulary; this twelve-storey flat-site model is original.\n'
        'All dimensions are estimates. The three ground states are project design extrapolations.\n'
        'Only Base Mode is exposed; dimensions/seeds are not certified or exposed at this pilot stage.\n'
        'The other five references, accepted apartment pilot and production files remain protected.\n')
    if _retained_state(bpy, identities - {REFERENCE_ID}) != retained or _apartment_state(bpy) != apartment:
        raise RuntimeError('An unrelated reference or accepted apartment definition changed')
    bpy.context.window.scene = overview
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.region_3d.view_camera_zoom = 0
                area.spaces.active.shading.type = 'SOLID'
                area.spaces.active.shading.color_type = 'MATERIAL'
    target.parent.mkdir(parents=True, exist_ok=True)
    recovery.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or recovery.exists():
        raise FileExistsError('Fresh tower pilot target/recovery appeared during construction')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    with target.open('rb') as saved, recovery.open('xb') as copy:
        shutil.copyfileobj(saved, copy)
    if [file_record(ROOT / name) for name in protected_paths] != protected or file_record(source)['sha256'] != SOURCE_SHA:
        raise RuntimeError('Protected product/source changed concurrently')
    write_json(report, {
        'schema': 'pcg.batch3-deterministic-classic-tower-pilot/v1', 'saved': True,
        'candidate': file_record(target), 'recovery': file_record(recovery), 'source': file_record(source),
        'preflight': file_record(preflight_path), 'protected': protected,
        'replacement_reference': replacement, 'retained_reference_ids': sorted(identities - {REFERENCE_ID}),
        'apartment_definition_names': sorted(apartment), 'removed_reference_objects': removed_reference,
        'rebuilt_presentation_scenes': removed_scenes, 'group': group.name,
        'asset_groups': len(objects), 'asset_specs': specs, 'extraction': assets.meta,
        'plans': [plan(mode) for mode in range(3)], 'scenes': manifest['scenes'],
        'stage_groups': [node.node_tree.name for node in group.nodes if node.type == 'GROUP'],
        'implementation': [file_record(Path(__file__)),
            file_record(Path(__file__).with_name('tower_classic.py')),
            file_record(Path(__file__).with_name('build.py')),
            file_record(SCRIPTS / 'pcg/gn/ground_tower.py')],
    })


if __name__ == '__main__':
    main()
