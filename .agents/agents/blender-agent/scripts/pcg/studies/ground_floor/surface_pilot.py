"""Append compatible hosted surface kits to the accepted Structure Seed study."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys

SCRIPTS = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.mesh import Probe
from pcg.core.paths import project_root, output_path, resolve_project_path
from pcg.core.rna import assign_parameters
from pcg.gn.ground_surface import compile_surface
from pcg.studies.ground_floor.build import COLORS, PROTECTED
from pcg.studies.ground_floor.surface_assets import build_surface_assets
from pcg.studies.ground_floor.surface_gallery import create_surface_gallery, create_surface_family_scene

ROOT = project_root()
SOURCE = 'Data/261006-PCG/candidates/batch3-seeds/Structure-Seeds-v1.blend'
SOURCE_SHA = 'd5689886025e952050c93bdd628e2c668e990839fd6424cb4ac78b43012535e0'
IDS = ('BR-H', 'EA-H', 'BR-A', 'EA-A', 'BR-T', 'EA-T')


def representative_seeds(tree, structure_seed):
    found = {}
    with Probe(tree) as probe:
        for seed in range(64):
            unused, record = probe.capture({'Structure Seed': structure_seed, 'Surface Seed': seed}, 'Resolved State')
            variant = record['attributes']['b3_surface_variant']['values'][0]
            if variant not in (0, 1, 2):
                raise ValueError('Invalid resolved surface variant')
            found.setdefault(variant, seed)
            if len(found) == 3:
                return [found[v] for v in range(3)]
    raise ValueError('Surface seed search did not cover all three variants')


def create_assets(identity, parts, contract):
    import bpy
    collection = bpy.data.collections.new('B3_Surface_Assets.'+identity)
    palette = {key: bpy.data.materials['B3.'+key] for key in COLORS}
    keys, assets = list(palette), {}
    for variant, slots in parts.items():
        assets[variant] = {}
        for slot, part in slots.items():
            declaration = next(r for r in contract['variants'] if r['index'] == variant)
            host = next(r for r in declaration['hosts'] if r['slot'] == slot)
            fits = part if isinstance(part, dict) else {None: part}
            objects = {}
            for mode, fitted_part in fits.items():
                name = f'B3.Surface.{identity}.V{variant}.Slot{slot}'
                if mode is not None:
                    name += f'.Base{mode}'
                obj = _mesh_object(name, fitted_part, palette, keys, variant, slot)
                collection.objects.link(obj)
                objects[mode] = obj
                fit = host if mode is None else host['by_mode'][str(mode)]
                fit['object'], fit['faces'] = obj.name, len(obj.data.polygons)
            assets[variant][slot] = objects[None] if None in objects else objects
    return assets


def _mesh_object(name, part, palette, keys, variant, slot):
    import bpy
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(part.vertices, [], part.faces)
    mesh.update()
    for material in palette.values():
        mesh.materials.append(material)
    for key, value in (('b3_surface_addition', 1), ('b3_surface_slot', slot),
                       ('b3_surface_variant', variant)):
        attr = mesh.attributes.new(key, 'INT', 'FACE')
        for datum in attr.data:
            datum.value = value
    role = mesh.attributes.new('b3_material_role', 'INT', 'FACE')
    for polygon, material, datum in zip(mesh.polygons, part.materials, role.data):
        polygon.material_index = keys.index(material)
        datum.value = keys.index(material)
    obj = bpy.data.objects.new(name, mesh)
    obj['b3_asset_group'] = name
    return obj


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', choices=(*IDS, 'all'), default='all')
    parser.add_argument('--target', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Surface writer requires factory startup')
    folder = 'Data/261006-PCG/'
    target = output_path(args.target, root=ROOT, allowed_root=folder+'candidates/batch3-surfaces', suffixes=('.blend',))
    report = output_path(args.report, root=ROOT, allowed_root=folder+'reports/batch3-surfaces')
    recovery = output_path(folder+'backups/batch3-surfaces/'+target.stem+'.initial.blend', root=ROOT,
        allowed_root=folder+'backups/batch3-surfaces', suffixes=('.blend',))
    preflight_path = resolve_project_path(args.preflight, ROOT)
    preflight = read_json(preflight_path)
    if preflight.get('passed') is not True or preflight.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('Exact fresh candidate coordination required')
    if target.exists() or recovery.exists():
        raise FileExistsError('Candidate or independent recovery already exists')
    source = ROOT/SOURCE
    source_record = file_record(source)
    if source_record['sha256'] != SOURCE_SHA:
        raise ValueError('Accepted Structure Seed source changed')
    protected = [file_record(ROOT/name) for name in (*PROTECTED, folder+'references/261017-PCG-References.blend')]
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=True)
    previous = json.loads(bpy.data.texts['B3_Structure_Seed.json'].as_string())
    source_families = {family['id']: family for family in previous['families']}
    definitions = bpy.data.scenes.new('B3_Surface_Definitions')
    manifest = {'schema': 'pcg.batch3-surface-seed/v1', 'source': source_record, 'families': [],
        'compatibility': {'version': 2, 'upper_variants': [0], 'base_modes': [0, 1, 2],
            'surface_variants': [0, 1, 2], 'legal_pairs': [[b, s] for b in range(3) for s in range(3)],
            'reason': 'Thin local infill kits fit the intersection of existing base-family support surfaces.'},
        'surface_channel': 41001,
        'scope': 'Fixed research dimensions; actual hosted surface additions. No roof, arbitrary size or production registration.'}
    records = []
    selected = IDS if args.scope == 'all' else (args.scope,)
    for identity in selected:
        family = source_families[identity]
        parts, contract = build_surface_assets(identity)
        assets = create_assets(identity, parts, contract)
        source_tree = bpy.data.node_groups[family['seeded_group']]
        tree = compile_surface(source_tree, identity, assets)
        structure_seeds = family['representative_seeds']
        structure_seed = structure_seeds[1]
        surface_seeds = representative_seeds(tree, structure_seed)
        family_records = []
        bpy.context.window.scene = definitions
        for variant, surface_seed in enumerate(surface_seeds):
            name = 'B3_'+identity.replace('-', '_')+'_Surface_Mode'+str(variant)
            coll = bpy.data.collections.new(name)
            definitions.collection.children.link(coll)
            obj = bpy.data.objects.new(name+'.PCG', bpy.data.meshes.new(name+'.Empty'))
            coll.objects.link(obj)
            modifier = obj.modifiers.new('Compatible structure and surface seeds', 'NODES')
            modifier.node_group = tree
            assign_parameters(modifier, {'Structure Seed': structure_seed, 'Surface Seed': surface_seed})
            for key, value in (('b3_surface_pilot', identity), ('b3_base_mode', 1),
                    ('b3_surface_variant', variant), ('b3_structure_seed', structure_seed),
                    ('b3_surface_seed', surface_seed)):
                obj[key] = value
            title = next(v['title'] for v in contract['variants'] if v['index'] == variant)
            family_records.append({'id': name, 'family': identity, 'style': identity.split('-')[0],
                'bounds': family['bounds'], 'title': title, 'base_mode': 1, 'variant': variant,
                'structure_seed': structure_seed, 'surface_seed': surface_seed})
        scene = create_surface_family_scene(family_records)
        records.extend(family_records)
        manifest['families'].append({'id': identity, 'source_group': source_tree.name,
            'detailed_group': tree.name, 'salt': family['salt'], 'structure_seeds': structure_seeds,
            'surface_seeds': surface_seeds, 'sample_collections': [r['id'] for r in family_records],
            'family_scene': scene.name, 'assets': contract})
        print('__SURFACE_FAMILY_BUILT__', identity, surface_seeds, flush=True)
    gallery = create_surface_gallery(records)
    manifest['overview_scene'] = gallery.name
    manifest['gallery_records'] = records
    bpy.data.texts.new('B3_Surface_Seed.json').write(json.dumps(manifest, ensure_ascii=False, indent=2))
    bpy.data.texts.new('README_B3_Surface_Seed.txt').write(
        'THIRD BATCH - COMPATIBLE STRUCTURE AND SURFACE SEEDS\n'
        'B3_Surface_Overview: six families, three surface examples each. Display scales are labelled.\n'
        'B3_BR_H/EA_H/BR_A/EA_A/BR_T/EA_T_Surface: metre-scale first-storey close-ups.\n'
        'In B3_Surface_Definitions select a .PCG holder and edit Structure Seed / Surface Seed.\n'
        'Both seeds are independent. Structure retains the accepted 31001 channel; surface uses 41001.\n'
        'Variant 0 retains the original infill. Variants 1/2 add supported local surface detail.\n'
        'All three surface kits fit all three base states; roofs, supports, passage and upper forms stay fixed.\n'
        'Saved labels describe representative values; Resolved State is the actual resolved result.\n'
        'Original references, Base Mode and Structure-only definitions are retained.\n'
        'Fixed dimensions only; not yet production registration or arbitrary size support.\n')
    bpy.context.window.scene = gallery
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
        raise FileExistsError('Fresh surface output appeared during construction')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    with target.open('rb') as a, recovery.open('xb') as b:
        shutil.copyfileobj(a, b)
    if file_record(source) != source_record or any(file_record(ROOT/r['path']) != r for r in protected):
        raise RuntimeError('A protected source changed concurrently')
    write_json(report, {'schema': 'pcg.batch3-surface-seed-build/v1', 'saved': True,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'scope': list(selected),
        'candidate': file_record(target), 'recovery': file_record(recovery), 'source': source_record,
        'preflight': file_record(preflight_path), 'protected': protected,
        'families': manifest['families'], 'overview_scene': gallery.name,
        'implementation': [file_record(Path(__file__)), file_record(SCRIPTS/'pcg/gn/ground_surface.py'),
            file_record(Path(__file__).with_name('surface_assets.py')),
            file_record(Path(__file__).with_name('surface_gallery.py'))]})


if __name__ == '__main__':
    main()
