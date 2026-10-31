"""Append the remaining four deterministic base families to accepted studies."""
import argparse
from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import shutil
import sys

SCRIPTS = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.paths import project_root, resolve_project_path, output_path
from pcg.core.rna import assign_parameters
from pcg.core.scene import aim_camera
from pcg.gn.ground_families import compile_family
from pcg.studies.ground_floor.build import COLORS, PROTECTED, setup_scene
from pcg.studies.ground_floor.mesh import Study

ROOT = project_root()
SOURCE = 'Data/261006-PCG/candidates/batch3-tower/Classic-Tower-v3.blend'
SOURCE_SHA = 'f8cd5642eae16fdc60342a695890ec1dcf33c47c6fa627364c0b73cd62958b17'
FAMILIES = {'EA-A': 'arcade_apartment', 'EA-T': 'galleria_tower',
            'BR-H': 'terrace_house', 'EA-H': 'kyoto_house'}


def camera_base(scene, records, height, identity):
    """Aim at the new ground floors, keeping the fixed tower above the crop."""
    from mathutils import Vector
    low, high, cursor = [], [], 0.0
    for record in records:
        a, b = record['bounds']
        width = b[0] - a[0]
        offset = cursor - a[0]
        low.append((a[0] + offset, a[1], a[2]))
        high.append((b[0] + offset, b[1], height))
        cursor += width + max(7, width * .2)
    bounds = [[min(p[k] for p in low) for k in range(3)],
              [max(p[k] for p in high) for k in range(3)]]
    center = Vector([(a+b)/2 for a,b in zip(*bounds)])
    span = max(b-a for a,b in zip(*bounds))
    direction = Vector((-1.7, -.95, .36) if identity == 'EA-T' else (.55, -1.8, .4)).normalized()
    scene.camera.location = center + direction * span * 3
    aim_camera(scene.camera, center)
    from itertools import product
    inverse = scene.camera.rotation_euler.to_matrix().transposed()
    points = [inverse @ (Vector(p)-center) for p in product(*zip(*bounds))]
    aspect = scene.render.resolution_x / scene.render.resolution_y
    scene.camera.data.ortho_scale = max(max(p.x for p in points)-min(p.x for p in points),
        (max(p.y for p in points)-min(p.y for p in points))*aspect)*1.16


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', choices=(*FAMILIES, 'all'), default='all')
    parser.add_argument('--target', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Fresh factory-startup worker is required')
    target = output_path(args.target, root=ROOT, allowed_root='Data/261006-PCG/candidates/batch3-families', suffixes=('.blend',))
    report = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-families')
    recovery = output_path('Data/261006-PCG/backups/batch3-families/'+target.stem+'.initial.blend',
        root=ROOT, allowed_root='Data/261006-PCG/backups/batch3-families', suffixes=('.blend',))
    receipt_path = resolve_project_path(args.preflight, ROOT)
    receipt = read_json(receipt_path)
    if receipt.get('passed') is not True or receipt.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('Exact fresh write coordination required')
    if target.exists() or recovery.exists():
        raise FileExistsError('Fresh candidate/recovery is already occupied')
    source = ROOT/SOURCE
    if file_record(source)['sha256'] != SOURCE_SHA:
        raise ValueError('Accepted prior studies changed')
    protected = [file_record(ROOT/name) for name in (*PROTECTED,
        'Data/261006-PCG/references/261017-PCG-References.blend')]
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=True)
    palette = {key: bpy.data.materials['B3.'+key] for key in COLORS}
    definitions = bpy.data.scenes.new('B3_Remaining_Definitions')
    bpy.context.window.scene = definitions
    manifest = {'schema': 'pcg.batch3-remaining-families/v1', 'families': [],
                'source': file_record(source), 'units': 'metres',
                'scope': 'Three fixed-size deterministic states per family; no seed/production registration.'}
    selected = list(FAMILIES) if args.scope == 'all' else [args.scope]
    implementation = [Path(__file__), SCRIPTS/'pcg/gn/ground_families.py',
                      SCRIPTS/'pcg/studies/ground_floor/build.py']
    default_scene = None
    for identity in selected:
        module = importlib.import_module('pcg.studies.ground_floor.'+FAMILIES[identity])
        config = module.CONFIG
        implementation.append(Path(module.__file__))
        plans = [module.plan(mode) for mode in range(3)]
        study = Study(identity+'-Parts', config['title'], config['category'], config['style'])
        specs = module.build_assets(study)
        if set(specs) != set(study.parts):
            raise ValueError('Every generated part must have one asset specification: '+identity)
        objects = {}
        assets = bpy.data.collections.new('B3_'+identity.replace('-', '_')+'_Declared_Assets')
        keys = list(palette)
        for key, part in study.parts.items():
            if not part.faces or len(part.materials) != len(part.faces):
                raise ValueError('Empty or invalid declared detail part: '+identity+'/'+key)
            name = 'B3.'+identity+'.Asset.'+key
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(part.vertices, [], part.faces)
            mesh.update()
            for material in palette.values():
                mesh.materials.append(material)
            role = mesh.attributes.new('b3_material_role', 'INT', 'FACE')
            for face, value, attr in zip(mesh.polygons, part.materials, role.data):
                face.material_index = keys.index(value)
                attr.value = keys.index(value)
            obj = bpy.data.objects.new(name, mesh)
            obj['b3_asset_group'] = key
            obj['b3_asset_spec'] = json.dumps(specs[key], sort_keys=True)
            assets.objects.link(obj)
            objects[key] = obj
        group = compile_family(config, plans, objects, specs, palette)
        records = []
        stem = 'B3_'+identity.replace('-', '_')
        bpy.context.window.scene = definitions
        for mode, plan in enumerate(plans):
            name = stem+'_Mode'+str(mode)
            collection = bpy.data.collections.new(name)
            definitions.collection.children.link(collection)
            mesh = bpy.data.meshes.new(name+'.Empty')
            obj = bpy.data.objects.new(name+'.PCG', mesh)
            collection.objects.link(obj)
            modifier = obj.modifiers.new('Native deterministic first storey', 'NODES')
            modifier.node_group = group
            assign_parameters(modifier, {'Base Mode': mode})
            obj['b3_pilot'] = identity
            obj['b3_base_mode'] = mode
            records.append({'id': name, 'title': plan['mode_name'], 'style': config['style'],
                            'category': config['category'], 'bounds': config['bounds']})
        overview = setup_scene(stem+'_Pilot', records)
        if default_scene is None:
            default_scene = overview
        comparison = setup_scene(stem+'_Base_Comparison', records, closeup=config['closeup'])
        comparison.render.resolution_x, comparison.render.resolution_y = 2400, 620
        camera_base(comparison, records, config['closeup'], identity)
        for mode, record in enumerate(records):
            scene = setup_scene(stem+'_Base_'+str(mode), [record], closeup=config['closeup'])
            camera_base(scene, [record], config['closeup'], identity)
        manifest['families'].append({'config': config, 'plans': plans, 'asset_specs': specs,
            'group': group.name, 'asset_objects': [obj.name for obj in objects.values()], 'metadata': study.meta})
        print('__FAMILY_BUILT__', identity, len(objects), flush=True)
    bpy.data.texts.new('B3_Remaining_Families.json').write(json.dumps(manifest, ensure_ascii=False, indent=2))
    bpy.data.texts.new('README_B3_Remaining_Pilots.txt').write(
        'REMAINING THIRD-BATCH DETERMINISTIC FIRST-STOREY STUDIES\n'
        'EA-A: shop-house arcade; EA-T: galleria tower; BR-H: Georgian terrace; EA-H: Kyoto street house.\n'
        'Pilot scenes compare three finite states. Base_Comparison and Base_0/1/2 show ground relations.\n'
        'Existing six fixed references and the two accepted British pilots are retained.\n'
        'Dimensions are research estimates; all new states are design adaptations, not surveyed variants.\n'
        'Only Base Mode is exposed. No random seeds, interiors or production registration in this stage.\n')
    bpy.context.window.scene = default_scene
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
        raise FileExistsError('Fresh output appeared during construction')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    with target.open('rb') as a, recovery.open('xb') as b:
        shutil.copyfileobj(a, b)
    if any(file_record(ROOT/record['path']) != record for record in protected):
        raise RuntimeError('A protected input changed concurrently')
    write_json(report, {'schema': 'pcg.batch3-remaining-families-build/v1', 'saved': True,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'scope': selected,
        'source': file_record(source), 'candidate': file_record(target), 'recovery': file_record(recovery),
        'preflight': file_record(receipt_path), 'protected': protected,
        'families': [{'id': f['config']['id'], 'group': f['group'], 'assets': len(f['asset_objects'])}
                     for f in manifest['families']], 'implementation': [file_record(path) for path in implementation]})


if __name__ == '__main__':
    main()
