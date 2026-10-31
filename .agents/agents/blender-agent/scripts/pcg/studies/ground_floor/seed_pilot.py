"""Append Structure Seed research groups to the six accepted finite studies."""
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
from pcg.gn.ground_seed import compile_seeded, FAMILY_CONFIG, BASE_CHANNEL
from pcg.studies.ground_floor.build import PROTECTED
from pcg.studies.ground_floor.seed_gallery import create_seed_gallery, create_seed_family_scene

ROOT = project_root()
SOURCE = 'Data/261006-PCG/candidates/batch3-families/Four-Families-v2.blend'
SOURCE_SHA = '48407e5edc6dd2944d331b3d6f37ee332c8a00baf064d29de0082fb8a781d0f0'


def representative_seeds(tree):
    """Find a concrete seed for each accepted state using the saved native flow."""
    found = {}
    with Probe(tree) as probe:
        for seed in range(64):
            actual, state = probe.capture({'Structure Seed': seed}, 'Resolved State')
            mode = state['attributes']['b3_base_mode']['values'][0]
            if mode not in (0, 1, 2) or actual['Structure Seed'] != seed:
                raise ValueError('Seed did not resolve a complete legal base state')
            found.setdefault(mode, seed)
            if len(found) == 3:
                return [found[index] for index in range(3)]
    raise ValueError('Could not cover all legal states within the representative seed search')


def study_config(identity, serialized):
    if identity in serialized:
        return serialized[identity]
    if identity == 'BR-A':
        return {'id': identity, 'style': 'BR', 'category': 'apartments',
            'title': 'British shop-and-apartment base',
            'bounds': [[-10, -6, -.24], [10, 6, 19.385]]}
    if identity == 'BR-T':
        import bpy
        return {'id': identity, 'style': 'BR', 'category': 'towers',
            'title': 'Classic British stone office base',
            'bounds': json.loads(bpy.data.collections['B3-BR-T']['bounds'])}
    raise ValueError('Missing accepted study presentation contract: ' + identity)


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', choices=(*FAMILY_CONFIG, 'all'), default='all')
    parser.add_argument('--target', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Seed study writer requires factory startup')
    target = output_path(args.target, root=ROOT, allowed_root='Data/261006-PCG/candidates/batch3-seeds', suffixes=('.blend',))
    report = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-seeds')
    recovery = output_path('Data/261006-PCG/backups/batch3-seeds/'+target.stem+'.initial.blend',
        root=ROOT, allowed_root='Data/261006-PCG/backups/batch3-seeds', suffixes=('.blend',))
    preflight_path = resolve_project_path(args.preflight, ROOT)
    preflight = read_json(preflight_path)
    if preflight.get('passed') is not True or preflight.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('Exact fresh candidate coordination required')
    if target.exists() or recovery.exists():
        raise FileExistsError('Fresh candidate or recovery already exists')
    source = ROOT/SOURCE
    if file_record(source)['sha256'] != SOURCE_SHA:
        raise ValueError('Accepted six-family deterministic source changed')
    protected = [file_record(ROOT/name) for name in (*PROTECTED,
        'Data/261006-PCG/references/261017-PCG-References.blend')]
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=True)
    previous = json.loads(bpy.data.texts['B3_Remaining_Families.json'].as_string())
    configs = {family['config']['id']: family['config'] for family in previous['families']}
    plans = {family['config']['id']: family['plans'] for family in previous['families']}
    definitions = bpy.data.scenes.new('B3_Seeded_Definitions')
    bpy.context.window.scene = definitions
    selected = list(FAMILY_CONFIG) if args.scope == 'all' else [args.scope]
    manifest = {'schema': 'pcg.batch3-structure-seed/v1', 'families': [],
        'source': file_record(source), 'structure_channel': BASE_CHANNEL,
        'compatibility': {'version': 1, 'upper_variants': [0], 'legal_base_modes': [0, 1, 2],
            'dimensions': 'Each family retains its accepted fixed research dimensions',
            'surface_seed': 'Not exposed until compatible surface/roof choices are implemented'},
        'scope': 'Seeded selection among complete accepted base states; not production registration.'}
    all_records = []
    for identity in selected:
        config = FAMILY_CONFIG[identity]
        tree = compile_seeded(bpy.data.node_groups[config['source_group']], identity)
        seeds = representative_seeds(tree)
        presentation = study_config(identity, configs)
        records = []
        bpy.context.window.scene = definitions
        for mode, seed in enumerate(seeds):
            name = 'B3_'+identity.replace('-', '_')+'_Seed_Mode'+str(mode)
            collection = bpy.data.collections.new(name)
            definitions.collection.children.link(collection)
            mesh = bpy.data.meshes.new(name+'.Empty')
            obj = bpy.data.objects.new(name+'.PCG', mesh)
            collection.objects.link(obj)
            modifier = obj.modifiers.new('Seeded complete first-storey state', 'NODES')
            modifier.node_group = tree
            assign_parameters(modifier, {'Structure Seed': seed})
            obj['b3_seed_pilot'] = identity
            obj['b3_structure_seed'] = seed
            obj['b3_base_mode'] = mode
            title = (plans[identity][mode]['mode_name'] if identity in plans else
                     ('street-shop', 'arcade', 'deep-porch')[mode] if identity == 'BR-A' else
                     ('closed-stone-base', 'recessed-glass-lobby', 'deep-stone-colonnade')[mode])
            records.append({'id': name, 'family': identity, 'style': identity.split('-')[0],
                'category': presentation['category'], 'title': title, 'bounds': presentation['bounds'],
                'seed': seed, 'mode': mode})
        scene = create_seed_family_scene(records)
        all_records.extend(records)
        manifest['families'].append({'id': identity, **config, 'legal_modes': [0, 1, 2],
            'representative_seeds': seeds, 'sample_collections': [record['id'] for record in records],
            'family_scene': scene.name, 'bounds': presentation['bounds']})
        print('__SEED_FAMILY_BUILT__', identity, seeds, flush=True)
    gallery = create_seed_gallery(all_records)
    manifest['overview_scene'] = gallery.name
    manifest['gallery_records'] = all_records
    bpy.data.texts.new('B3_Structure_Seed.json').write(json.dumps(manifest, ensure_ascii=False, indent=2))
    bpy.data.texts.new('README_B3_Structure_Seed.txt').write(
        'THIRD BATCH - STRUCTURE SEED\n'
        'Open B3_Seeded_Overview for all six families; each row shows three representative seeds.\n'
        'B3_BR_H/EA_H/BR_A/EA_A/BR_T/EA_T_Seeded are metre-scale comparisons.\n'
        'Select the original PCG holder in B3_Seeded_Definitions to change Structure Seed.\n'
        'Each seed resolves one complete legal first-storey state before construction.\n'
        'The upper building and seven construction stages are shared with accepted deterministic studies.\n'
        'Existing _Pilot and _Base scenes retain their explicit Base Mode comparisons.\n'
        'Compatibility v1: fixed upper state 0 with base states 0/1/2. No random roof/surface family yet.\n'
        'No interior generation, arbitrary size certification or production recipe registration.\n')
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
        raise FileExistsError('Fresh output appeared while building')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    with target.open('rb') as a, recovery.open('xb') as b:
        shutil.copyfileobj(a, b)
    if any(file_record(ROOT/r['path']) != r for r in protected):
        raise RuntimeError('A protected input changed concurrently')
    write_json(report, {'schema': 'pcg.batch3-structure-seed-build/v1', 'saved': True,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'scope': selected,
        'candidate': file_record(target), 'recovery': file_record(recovery), 'source': file_record(source),
        'preflight': file_record(preflight_path), 'protected': protected,
        'families': manifest['families'], 'overview_scene': gallery.name,
        'implementation': [file_record(Path(__file__)), file_record(SCRIPTS/'pcg/gn/ground_seed.py'),
            file_record(Path(__file__).with_name('seed_gallery.py'))]})


if __name__ == '__main__':
    main()
