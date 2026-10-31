"""Build three fresh study/release files from one registered native definition.

All twelve compilers receive one append of the accepted source, preserving
shared asset identities and exact material names. Old published files are read
only. Prototype scenes are preserved under a historical data-block namespace.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, verify_file, write_json
from pcg.core.paths import output_path, project_root, repository_path, resolve_project_path
from pcg.registry.runtime_v3 import load_registry, validate_registry, source_paths, OUTPUTS, DEFAULT

ROOT = project_root()
STEP = 'refactor-step6'
SCOPES = ('release', 'batch1-study', 'batch2-study')
EVIDENCE = 'Data/261006-PCG/reports/refactor-step5/step5-evidence.json'
ACCEPTED_QA = 'Data/261006-PCG/reports/refactor-step5/package-validation-v1.json'
PREVIOUS_REGISTRY = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v2.json'
COMPILERS = ('pcg/recipes/all_recipes_v2.py', 'pcg/gn/catalog_v2.py')
PACKAGE_INIT = '.agents/agents/blender-agent/scripts/pcg/__init__.py'
ACCEPTED_ANCHOR = '202f7aa44ccc9db5a194969d44d9843e537a24a9'
ACCEPTED_RECEIPT_SHA256 = 'e38b808a7b4b2b72d6457cd29ea05df81c3a3143a60abcadf8373b1fce848b96'
SUPPLEMENTAL_INIT = {'path': PACKAGE_INIT, 'bytes': 75,
    'sha256': '27fdf494bc6690a844bb072f6897812ce9eec6cc6bab7ca3479f1875bd2539e8'}


def accepted_reuse(registry, research, frozen, blender_identity, *, root=None):
    """Fail closed unless every accepted native-definition input is unchanged.

    This proves eligibility to append a previously compiled carrier. It does
    not claim a new compilation or replace independently checking the new save.
    """
    from pcg.qa.tool_inventory import import_targets
    root = ROOT if root is None else Path(root).resolve()
    scripts = root / '.agents/agents/blender-agent/scripts'
    evidence = read_json(repository_path(root, EVIDENCE))
    if evidence.get('schema') != 'pcg.refactor.step5-evidence/v1' or evidence.get('passed') is not True:
        raise ValueError('Passed step5 acceptance evidence required for reuse')
    records = {row['path']: row for row in evidence.get('records', [])}
    anchors = []
    def anchored_initializer(name):
        # Step5 omitted only this package initializer from its receipt. Its
        # exact accepted Git tree supplies a bounded supplemental binding;
        # ordinary compiler modules never receive this fallback.
        if name != PACKAGE_INIT:
            raise ValueError('Missing accepted compiler evidence: ' + name)
        receipt_digest = file_record(root / EVIDENCE, root=root)['sha256']
        if receipt_digest != ACCEPTED_RECEIPT_SHA256:
            raise ValueError('Accepted evidence differs from exact step5 Git anchor')
        record = file_record(root / name, root=root)
        if record != SUPPLEMENTAL_INIT:
            raise ValueError('Accepted package initializer differs from Git anchor')
        anchor = {'git_anchor': ACCEPTED_ANCHOR, 'path': name,
            'git_blob_sha256': record['sha256'], 'acceptance_evidence_sha256': receipt_digest}
        anchors.append(anchor)
        return {**record, **anchor}
    def bound(name):
        row = records.get(name)
        if row is None or not verify_file(row, root=root):
            raise ValueError('Missing or changed accepted reuse input: ' + name)
        return row
    previous_record = bound(PREVIOUS_REGISTRY)
    previous = read_json(root / previous_record['path'])
    if registry['recipes'] != previous['recipes'] or registry['source'] != previous['source']:
        raise ValueError('Current native recipe/source identities differ from accepted registry')
    if not verify_file(registry['source_package'], root=root):
        raise ValueError('Frozen source package differs')
    physical = file_record(frozen['release'], root=root)
    if physical['sha256'] != registry['source']['sha256']:
        raise ValueError('Frozen compiler source differs from accepted logical source')
    qa_record = bound(ACCEPTED_QA)
    qa = read_json(root / qa_record['path'])
    if qa.get('passed') is not True or qa.get('fail_count') != 0:
        raise ValueError('Complete passed accepted output matrix required')
    accepted = qa.get('candidates', {}).get('release', {})
    if accepted.get('case_count') != 152:
        raise ValueError('Complete accepted release matrix required')
    carrier = accepted['candidate']; carrier_record = bound(carrier['path'])
    if carrier != carrier_record:
        raise ValueError('Carrier differs from exact accepted QA binding')
    behavior_record = bound(qa['accepted_behavior']['path'])
    if behavior_record != qa['accepted_behavior']:
        raise ValueError('Behavior environment differs from accepted QA binding')
    environment = read_json(root / behavior_record['path']).get('environment', {})
    expected_blender = {'version': environment.get('blender_version'), 'build_hash': environment.get('blender_build_hash')}
    if not all(expected_blender.values()) or blender_identity != expected_blender:
        raise ValueError('Blender version/build differs from accepted behavior environment')
    pending, closure = [*(scripts / name for name in COMPILERS), root / PACKAGE_INIT], {}
    while pending:
        path = pending.pop(); name = path.relative_to(root).as_posix()
        if name in closure:
            continue
        closure[name] = bound(name) if name in records else anchored_initializer(name)
        dependencies, missing = import_targets(path, scripts)
        if missing:
            raise ValueError('Unresolved compiler imports: ' + name)
        pending.extend(target for target, _ in dependencies)
    if len(registry['recipes']) != 12 or len({row['root_group'] for row in registry['recipes']}) != 12:
        raise ValueError('Expected twelve distinct accepted native recipes')
    return root / carrier['path'], {'mode': 'append-accepted-native-definitions',
        'accepted_carrier': carrier_record, 'accepted_registry': previous_record,
        'accepted_qa': qa_record, 'accepted_behavior': behavior_record,
        'acceptance_evidence': file_record(root / EVIDENCE, root=root),
        'frozen_source': physical, 'source_package': registry['source_package'],
        'compiler_import_closure': [closure[name] for name in sorted(closure)],
        'supplemental_git_bindings': anchors,
        'blender': blender_identity, 'compiled_recipes': 0,
        'limits': 'Unchanged accepted definitions reused; newly saved file still requires independent output checks.'}


def reject_external_assets():
    import bpy
    # Append can leave an unused Library record in bpy.data.libraries. Actual
    # linked datablocks, rather than that container's length, determine whether
    # the appended definitions still depend on an external blend.
    if any(value.library is not None for value in bpy.data.user_map()):
        raise ValueError('Accepted carrier appended linked datablock dependencies')
    for image in bpy.data.images:
        if image.source in {'GENERATED', 'VIEWER'}:
            continue
        packed = bool(image.packed_file) or bool(getattr(image, 'packed_files', ()))
        if image.source == 'TILED':
            packed = len(image.packed_files) == len(image.tiles)
        if not packed or image.source in {'SEQUENCE', 'MOVIE'}:
            raise ValueError('Accepted carrier has unpacked external image: ' + image.name)


def package_paths(scope, version, *, root=None):
    """Pure output planning; every rebuild has an explicit portable identity."""
    import re
    root = ROOT if root is None else root
    if scope not in (*SCOPES, 'all'):
        raise ValueError('Unknown package scope')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', version):
        raise ValueError('Version must be a portable nonempty tag, max 64 characters')
    scopes = SCOPES if scope == 'all' else (scope,)
    targets, recoveries = {}, {}
    for key in scopes:
        stem = 'Rebuild-' + version + '-' + key
        targets[key] = output_path('Data/261006-PCG/candidates/' + STEP + '/' + stem + '.blend',
            root=root, allowed_root='Data/261006-PCG/candidates/' + STEP, suffixes=('.blend',))
        recoveries[key] = output_path('Data/261006-PCG/backups/' + STEP + '/' + stem + '.initial.blend',
            root=root, allowed_root='Data/261006-PCG/backups/' + STEP, suffixes=('.blend',))
    return targets, recoveries


def validate_preflight(safety, targets, *, root=None):
    """Require the exact fresh-write coordination receipt, not a truthy flag."""
    root = ROOT if root is None else Path(root).resolve()
    names = {path.relative_to(root).as_posix() for path in targets.values()}
    checks = safety.get('checks', [])
    if (safety.get('schema') != 'pcg.fresh-write-preflight/v1' or safety.get('passed') is not True
            or len(safety.get('targets', [])) != len(names)
            or set(safety.get('targets', [])) != names or len(checks) != len(names)
            or {row.get('target') for row in checks} != names):
        raise ValueError('Exact package target preflight required')
    if any(type(row.get('exit_code')) is not int for row in checks):
        raise ValueError('Preflight must record actual checker exit codes')
    if any(row['exit_code'] != 0 for row in checks):
        from pcg.pipeline.preflight_native import background_only
        processes = safety.get('processes')
        if (safety.get('background_only_resolution') is not True or not isinstance(processes, list)
                or not background_only(processes, targets.values())):
            raise ValueError('Unresolved writer ownership in package preflight')



def snapshot(probe, params, output):
    import bpy
    from pcg.core.mesh import mesh_record, named_attributes
    probe.route(output); actual = probe.assign(params)
    graph, evaluated = probe.evaluate()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    try:
        record = mesh_record(mesh)
        record['all_legacy_attributes_sha256'] = record_hash({k: v for k, v in named_attributes(mesh).items()
                                                            if not k.startswith('pcg_core_')})
        return actual, record
    finally:
        bpy.data.meshes.remove(mesh)


def display_scene(master, research, scope):
    import bpy
    from pcg.core.rna import assign_parameters
    from mathutils import Euler, Vector
    import math
    scene = bpy.data.scenes.new('PCG_Modular_' + scope.replace('-', '_'))
    scene.unit_settings.system = 'METRIC'; scene.unit_settings.scale_length = 1.
    bpy.context.window.scene = scene
    registered = bpy.data.collections.new('PCG_Registered_Templates_' + scope)
    scene.collection.children.link(registered)
    for obj in list(bpy.data.objects):
        if not obj.users_collection:
            registered.objects.link(obj); obj.hide_render = True; obj.hide_set(True)
    registered.hide_render = True
    rows = [r for r in research['recipes'] if scope == 'release' or r['batch'] == (1 if scope == 'batch1-study' else 2)]
    for index, row in enumerate(rows):
        mesh = bpy.data.meshes.new('PCG_Display_' + str(row['id']))
        obj = bpy.data.objects.new(f'{row["id"]:02d} {row["label"]}', mesh)
        scene.collection.objects.link(obj)
        obj.location = ((index % 4) * 85., (index // 4) * 90., 0.)
        modifier = obj.modifiers.new('Registered modular building', 'NODES'); modifier.node_group = master
        params = row['accepted_sample_requested_parameters']
        assign_parameters(modifier, params)
        obj['pcg_recipe_id'] = row['id']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                view = area.spaces.active
                view.region_3d.view_location = Vector((125., 80., 15.))
                view.region_3d.view_distance = 390.
                view.region_3d.view_rotation = Euler((math.radians(65), 0., math.radians(-30)), 'XYZ').to_quaternion()
                view.region_3d.view_perspective = 'ORTHO'; view.shading.type = 'MATERIAL'
    first = next(obj for obj in scene.objects if obj.get('pcg_recipe_id') is not None)
    bpy.context.view_layer.objects.active = first; first.select_set(True)
    return scene


def append_prototypes(path, prefix):
    import bpy
    categories = ('scenes', 'collections', 'objects', 'meshes', 'curves', 'materials', 'node_groups', 'images', 'worlds', 'cameras', 'lights')
    before = {category: {value.as_pointer() for value in getattr(bpy.data, category)} for category in categories}
    with bpy.data.libraries.load(str(path), link=False) as (available, loaded):
        source_names = list(available.scenes)
        loaded.scenes = list(source_names)
    scene_origins = {value.as_pointer(): name for name, value in zip(source_names, loaded.scenes)}
    renamed = []
    for category in categories:
        # Renaming reorders Blender's live ID collection; iterate a snapshot.
        for value in list(getattr(bpy.data, category)):
            if value.as_pointer() not in before[category]:
                original = value.name; value.name = prefix + original
                renamed.append({'kind': category, 'original_name': original, 'study_name': value.name,
                                **({'source_scene_name': scene_origins[value.as_pointer()]} if category == 'scenes' else {})})
    return renamed


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', default=DEFAULT)
    parser.add_argument('--scope', choices=(*SCOPES, 'all'), default='all')
    parser.add_argument('--version', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--reuse-accepted', action='store_true',
        help='Append accepted native definitions only when every reuse identity gate passes; never fall back')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if bpy.data.filepath:
        raise ValueError('Use a fresh factory-startup process')
    registry_path = resolve_project_path(args.registry, ROOT)
    registry = load_registry(args.registry); research = validate_registry(registry)
    report = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/' + STEP, suffixes=('.json',))
    targets, recovery = package_paths(args.scope, args.version)
    if any(p.exists() for p in [report, *targets.values(), *recovery.values()]):
        raise FileExistsError('Package, independent recovery and report must be fresh')
    safety_path = resolve_project_path(args.preflight, ROOT); safety = read_json(safety_path)
    validate_preflight(safety, targets)
    frozen = source_paths(registry)
    protected = [ROOT / 'Library.blend', *frozen.values(), *(ROOT / row['path'] for row in research['artifacts'][:3])]
    before = [file_record(p) for p in protected]
    leaf_names = [r['source']['leaf_group'] for r in research['recipes']]
    source_master_name = research['public_contract']['master']
    trees, metadata, trials, reuse_proof = {}, {}, [], None
    started = time.perf_counter()
    if args.reuse_accepted:
        carrier, reuse_proof = accepted_reuse(registry, research, frozen,
            {'version': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode('ascii')})
        carrier_before = file_record(carrier)
        if carrier_before != reuse_proof['accepted_carrier']:
            raise ValueError('Accepted carrier changed after reuse eligibility')
        protected.append(carrier); before.append(carrier_before)
        # Read only the frozen file's group-name table. No obsolete business
        # graph is appended or evaluated in this path.
        with bpy.data.libraries.load(str(frozen['release']), link=False) as (available, loaded):
            if not set((source_master_name, *leaf_names)).issubset(available.node_groups):
                raise ValueError('Frozen legacy leaf input contract is incomplete')
        names = ['PCG_Building_Modular_v2', *[row['root_group'] for row in registry['recipes']]]
        with bpy.data.libraries.load(str(carrier), link=False) as (available, loaded):
            if not set(names).issubset(available.node_groups):
                raise ValueError('Accepted carrier lacks the complete native definition set')
            loaded.node_groups = list(names)
        if any(tree is None or tree.name != name for name, tree in zip(names, loaded.node_groups)):
            raise ValueError('Accepted native names changed during append')
        master = loaded.node_groups[0]
        reject_external_assets()
        print('__ACCEPTED_NATIVE_DEFINITIONS_REUSED__', len(names) - 1, flush=True)
    else:
        from pcg.core.mesh import Probe
        from pcg.gn.catalog_v2 import build_catalog
        from pcg.recipes.all_recipes_v2 import compile_registered
        with bpy.data.libraries.load(str(frozen['release']), link=False) as (available, loaded):
            loaded.node_groups = [source_master_name, *leaf_names]
        source_master = loaded.node_groups[0]
        sources = {r['id']: loaded.node_groups[index + 1] for index, r in enumerate(research['recipes'])}
        old_groups = {tree for tree in bpy.data.node_groups if tree.bl_idname == 'GeometryNodeTree'}
        for row in sorted(registry['recipes'], key=lambda r: r['id']):
            trees[row['id']], metadata[str(row['id'])] = compile_registered(row, sources[row['id']],
                read_json(ROOT / row['capture']['path']), read_json(ROOT / row['plan']['path']))
            print('__REGISTERED_COMPILED__', row['id'], trees[row['id']].name, flush=True)
        master = build_catalog(registry, research, trees)
        with Probe(source_master) as old, Probe(master) as new:
            for row in research['recipes']:
                for output in OUTPUTS:
                    a_params, a = snapshot(old, row['accepted_sample_requested_parameters'], output)
                    b_params, b = snapshot(new, row['accepted_sample_requested_parameters'], output)
                    keys = ('vertices', 'edges', 'faces', 'geometry_sha256', 'nonmaterial_sha256',
                            'semantic_sha256', 'material_slots', 'all_legacy_attributes_sha256')
                    differences = [key for key in keys if a[key] != b[key]]
                    if a_params != b_params:
                        differences.append('typed_public_parameters')
                    trials.append({'recipe_id': row['id'], 'output': output, 'source': a, 'candidate': b, 'differences': differences})
        if any(row['differences'] for row in trials):
            write_json(report, {'saved': False, 'trials': trials, 'registry': file_record(registry_path)})
            raise RuntimeError('Classified default trial differs; no package saved')
        for obj in bpy.data.objects:
            if any(m.type == 'NODES' and m.node_group in old_groups for m in obj.modifiers):
                raise ValueError('An asset still uses a historical business graph')
        for tree in old_groups:
            bpy.data.node_groups.remove(tree, do_unlink=True)
    for obj in list(bpy.data.objects):
        if obj.name in ('Cube', 'Camera', 'Light') and not obj.get('pcg_recipe_id'):
            bpy.data.objects.remove(obj, do_unlink=True)
    prototypes, outputs = {}, {}
    # Save a base to a requested release when available. For study-only builds,
    # remove the previous study's appended IDs before the next study; no hidden
    # staging blend or production write is needed.
    display_scene(master, research, 'release')
    def save(scope):
        if targets[scope].exists() or recovery[scope].exists():
            raise FileExistsError('Package or recovery appeared after preflight')
        targets[scope].parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(targets[scope]), check_existing=True)
        recovery[scope].parent.mkdir(parents=True, exist_ok=True)
        with targets[scope].open('rb') as source, recovery[scope].open('xb') as target:
            shutil.copyfileobj(source, target, 1024 * 1024)
        outputs[scope] = {'candidate': file_record(targets[scope]), 'recovery': file_record(recovery[scope])}
        if outputs[scope]['candidate']['sha256'] != outputs[scope]['recovery']['sha256']:
            raise RuntimeError('Package recovery mismatch')
    if 'release' in targets:
        save('release')
    for scope, index in (('batch1-study', 1), ('batch2-study', 2)):
        if scope not in targets:
            continue
        if 'release' in outputs:
            bpy.ops.wm.open_mainfile(filepath=str(targets['release']), load_ui=False)
        else:
            # Only one study can be requested without release (scope is scalar).
            release_scene = bpy.data.scenes.get('PCG_Modular_release')
            if release_scene is not None:
                bpy.data.scenes.remove(release_scene)
        prototypes[scope] = append_prototypes(frozen[scope], 'HistoricalStudy' + str(index) + '.')
        if args.reuse_accepted:
            reject_external_assets()
        display_scene(bpy.data.node_groups['PCG_Building_Modular_v2'], research, scope)
        save(scope)
    after = [file_record(p) for p in protected]
    if before != after:
        raise RuntimeError('Read-only published sources changed')
    write_json(report, {'schema': 'pcg.modular-package-build/v3', 'built_utc': datetime.now(timezone.utc).isoformat(),
        'saved': True, 'registry': file_record(registry_path), 'preflight': file_record(safety_path),
        'scope': args.scope, 'version': args.version, 'source_package': registry['source_package'],
        'build_mode': 'reuse-accepted' if args.reuse_accepted else 'compile', 'reuse_proof': reuse_proof,
        'compiled_recipe_count': 0 if args.reuse_accepted else len(trees),
        'protected_before': before, 'protected_after': after, 'outputs': outputs, 'metadata': metadata,
        'trials': trials, 'prototypes': prototypes, 'construction_and_save_seconds': time.perf_counter() - started,
        'implementation': [file_record(SCRIPTS / 'pcg' / name) for name in
            ('pipeline/build_package.py', 'recipes/all_recipes_v2.py', 'gn/catalog_v2.py', 'registry/runtime_v3.py')],
        'limits': 'Fresh selected packages share native definitions. Immutable legacy copies supply old leaves and historical prototypes; production filenames are read-only protected outputs, not compiler inputs.'})
    print('__MODULAR_PACKAGE_SAVED__', {scope: row['candidate']['sha256'] for scope, row in outputs.items()}, flush=True)


if __name__ == '__main__':
    main()
