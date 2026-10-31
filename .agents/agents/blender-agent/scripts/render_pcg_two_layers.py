"""Read-only, independently varied surface/structure rows for restored PCG.

Samples the live nine-input wrapper, chooses real geometric/structural changes,
and writes PNGs plus an exact-source views manifest. Temporary evaluation and
render fixtures exist only in this background process; no .blend is saved.
"""
import argparse
from itertools import combinations
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_structure_core as core
from validate_building_pcg import interface_sockets, modifier_value, refresh
from validate_pcg_structures import Router, read_mesh, point_records
from validate_pcg_variation import _geometry_hash
from render_modular_pcg import _gray, _lighting, _camera, _render, _text

MASTER = 'PCG_Building_TwoLayers'
RESOLUTION = (2100, 1200)
STRUCTURE_SEEDS = tuple(range(64)) + (73, 99)
SURFACE_SEEDS = (7,) + tuple(seed for seed in range(20) if seed != 7)
FIELDS = ('bay', 'gables', 'eaves', 'wing', 'roof', 'setback', 'mechanical', 'density', 'balcony')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def evaluate(obj, mod, router, output, params):
    with router.use(obj, mod, output, params):
        return read_mesh(obj)


def resolved(obj, mod, router, params):
    mesh = evaluate(obj, mod, router, 'Resolved State', params)
    try:
        records = point_records(mesh)
        if len(records) != 1 or not records[0].get('pcg_valid'):
            raise RuntimeError('Invalid structural draw: ' + json.dumps(params))
        return records[0]
    finally:
        bpy.data.meshes.remove(mesh)


def surface_selection(obj, mod, router, fixed):
    selected, seen, scanned = [], set(), []
    for seed in SURFACE_SEEDS:
        params = dict(fixed, **{'Surface Seed': seed, 'Structure Seed': 7})
        mesh = evaluate(obj, mod, router, 'Surface', params)
        try:
            fingerprint = _geometry_hash(mesh)
            if not mesh.vertices:
                raise RuntimeError('Empty surface sample: ' + obj.name)
        finally:
            bpy.data.meshes.remove(mesh)
        record = dict(seed=seed, geometry_sha256=fingerprint)
        scanned.append(record)
        if fingerprint not in seen:
            seen.add(fingerprint)
            selected.append(record)
        if len(selected) == 3:
            break
    if len(selected) < 3:
        raise RuntimeError('Fewer than three actual surface geometries in seeds 0-19: ' + obj.name)
    for record in selected:
        params = dict(fixed, **{'Surface Seed': record['seed'], 'Structure Seed': 7})
        record['resolved_state'] = resolved(obj, mod, router, params)
    return selected, scanned


def state_values(record):
    return tuple(record['resolved_state']['resolved_' + field] for field in FIELDS)


def structure_score(profile, records):
    states = [record['resolved_state'] for record in records]
    values = lambda field: {state['resolved_' + field] for state in states}
    seed_tie = (int(any(record['seed'] == 7 for record in records)),
                -sum(record['seed'] for record in records))
    if profile == 0:
        return (len(values('bay')), *seed_tie)
    if profile == 1:
        return (len(values('gables')), len(values('wing')), *seed_tie)
    if profile == 2:
        return (len(values('eaves')), len(values('wing')), *seed_tie)
    if profile == 3:
        return (len(values('roof')), len(values('wing')), len(values('balcony')), *seed_tie)
    # Readable tower comparison: ordinary top, roof room, and actual setback.
    # Keep density equal when the finite live pool supplies those combinations.
    categories = {2 if state['resolved_setback'] else state['resolved_mechanical']
                  for state in states}
    return (len(categories), len(values('setback')), len(values('mechanical')),
            -len(values('density')), *seed_tie)


def structure_selection(profile, obj, mod, router, fixed):
    unique, scanned = {}, []
    for seed in STRUCTURE_SEEDS:
        params = dict(fixed, **{'Surface Seed': 7, 'Structure Seed': seed})
        record = dict(seed=seed, resolved_state=resolved(obj, mod, router, params))
        scanned.append(record)
        key = state_values(record)
        # Retain the accepted default seed where it represents the same state.
        if key not in unique or seed == 7:
            unique[key] = record
    count = min(3, len(unique))
    if count < 2:
        raise RuntimeError('No meaningful structural diversity in finite pool: ' + obj.name)
    selected = list(max(combinations(unique.values(), count),
                        key=lambda records: structure_score(profile, records)))
    if profile == 0:
        selected.sort(key=lambda record: record['resolved_state']['resolved_bay'])
    elif profile == 1:
        selected.sort(key=lambda record: record['resolved_state']['resolved_gables'])
    elif profile == 2:
        selected.sort(key=lambda record: (record['resolved_state']['resolved_wing'],
                                         record['resolved_state']['resolved_eaves']))
    elif profile == 3:
        selected.sort(key=lambda record: record['resolved_state']['resolved_roof'])
    else:
        selected.sort(key=lambda record: (record['resolved_state']['resolved_setback'],
                                         record['resolved_state']['resolved_mechanical']))
    return selected, scanned


def mesh_bounds(mesh):
    if not mesh.vertices:
        raise RuntimeError('Cannot render an empty live building')
    return (Vector(tuple(min(vertex.co[axis] for vertex in mesh.vertices) for axis in range(3))),
            Vector(tuple(max(vertex.co[axis] for vertex in mesh.vertices) for axis in range(3))))


def selected_meshes(obj, mod, router, layer, records, fixed):
    entries = []
    for record in records:
        params = dict(fixed, **{'Surface Seed': record['seed'] if layer == 'surface' else 7,
                               'Structure Seed': record['seed'] if layer == 'structure' else 7})
        mesh = evaluate(obj, mod, router, 'Geometry', params)
        low, high = mesh_bounds(mesh)
        entries.append(dict(mesh=mesh, low=low, high=high, parameters=params, **record))
    return entries


def render_row(profile, label, layer, entries, shared_bounds, dest, source_sha, views):
    scene = bpy.data.scenes.new('__PCG_TwoLayers_Render_' + str(profile) + '_' + layer)
    bpy.context.window.scene = scene
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    low, high = shared_bounds
    # Both layer rows of this type share one scale and local datum. No selected
    # seed is independently enlarged or recentered against its own envelope.
    scale = 12.0 / max(high.z - low.z, .01)
    spacing = (high.x - low.x) * scale + 9.0
    center = Vector(((low.x + high.x) * .5, (low.y + high.y) * .5, low.z))
    models, captions = [], []
    for column, entry in enumerate(entries):
        origin = Vector(((column - (len(entries) - 1) / 2) * spacing, 0, 0))
        model = bpy.data.objects.new('__PCG_Row_' + str(profile) + '_' + layer + '_' + str(entry['seed']),
                                     entry['mesh'])
        scene.collection.objects.link(model)
        model.scale = (scale,) * 3
        model.location = origin - center * scale
        models.append(model)
        surface_seed = entry['parameters']['Surface Seed']
        structure_seed = entry['parameters']['Structure Seed']
        caption = f'Surface {surface_seed}  /  Structure {structure_seed}'
        captions.append(_text(scene, caption,
                              origin + Vector((0, (low.y - center.y) * scale - 3.5, .25)), .72))
    _lighting(scene, models)
    labelmat = bpy.data.materials.get('PCGR_Render_LabelMaterial')
    if labelmat:
        labelmat.diffuse_color = (.85, .89, .95, 1.)
        if labelmat.use_nodes:
            for node in labelmat.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    node.inputs['Base Color'].default_value = (.85, .89, .95, 1.)
                    if node.inputs.get('Emission Color'):
                        node.inputs['Emission Color'].default_value = (.85, .89, .95, 1.)
                        node.inputs['Emission Strength'].default_value = .3
    # Set the final aspect before fitting, then refit camera-facing captions.
    camera = _camera(scene, models + captions, str(profile) + '_' + layer, (.15, -2.8, 1.9))
    for caption in captions:
        caption.rotation_euler = camera.rotation_euler
    bpy.context.view_layer.update()
    base.fit_camera(scene, camera, models + captions, margin=.09)
    for gray in (False, True):
        mode = 'gray' if gray else 'material'
        path = dest / f'{profile}_{label}_{layer}_{mode}.png'
        if path.exists():
            raise RuntimeError('Refusing to overwrite an existing preview: ' + str(path))
        if gray:
            with _gray():
                _render(scene, path, RESOLUTION)
        else:
            _render(scene, path, RESOLUTION)
        views.append(dict(profile=profile, label=label, layer=layer, mode=mode, gray=gray,
                          file=path.relative_to(base.ROOT).as_posix(), source_sha256=source_sha,
                          resolution=list(RESOLUTION), camera=camera.name,
                          varied_seed='Surface Seed' if layer == 'surface' else 'Structure Seed',
                          fixed_seed={'Structure Seed': 7} if layer == 'surface' else {'Surface Seed': 7},
                          display_scale=scale, shared_local_bounds=[list(low), list(high)],
                          scale_policy='One scale and local datum across both rows of this type; source dimensions fixed.',
                          samples=[dict(seed=entry['seed'], parameters=entry['parameters'],
                                        resolved_state=entry['resolved_state'],
                                        surface_geometry_sha256=entry.get('geometry_sha256'),
                                        geometry_sha256=_geometry_hash(entry['mesh'])) for entry in entries]))
        print('__PCG_TWO_LAYERS_VIEW__' + path.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-sha256', required=True)
    parser.add_argument('--output-dir', default='Data/261006-PCG/previews/two-layers')
    parser.add_argument('--profiles', default='0,1,2,3,4,5')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('A saved-file factory background process is required')
    source_path = Path(bpy.data.filepath).resolve()
    before = sha(source_path)
    if before != args.source_sha256.lower():
        raise RuntimeError('Saved candidate differs from requested exact source SHA256')
    dest = (base.ROOT / args.output_dir).resolve()
    previews = (base.PCG_ROOT / 'previews').resolve()
    if not dest.is_relative_to(previews):
        raise RuntimeError('Preview output must stay within the PCG previews directory')
    manifest_path = dest / 'views.json'
    if manifest_path.exists():
        raise RuntimeError('A new preview manifest is required')
    dest.mkdir(parents=True, exist_ok=True)
    scene = bpy.data.scenes['PCG_Structure_Lab']
    tree = bpy.data.node_groups[MASTER]
    if len(interface_sockets(tree)) != 9:
        raise RuntimeError('Expected restored nine-input public wrapper')
    router = Router(tree)
    views, selections = [], []
    try:
        for profile in (int(item) for item in args.profiles.split(',') if item):
            if profile not in range(6):
                raise ValueError('Unsupported profile ID: ' + str(profile))
            bpy.context.window.scene = scene
            label = core.LABELS[profile]
            obj = scene.objects['PCGS_' + label]
            mod = next(modifier for modifier in obj.modifiers
                       if modifier.type == 'NODES' and modifier.node_group == tree)
            fixed = {name: modifier_value(mod, socket) for name, socket in interface_sockets(tree).items()}
            surface, surface_scan = surface_selection(obj, mod, router, fixed)
            structure, structure_scan = structure_selection(profile, obj, mod, router, fixed)
            surface_entries = selected_meshes(obj, mod, router, 'surface', surface, fixed)
            structure_entries = selected_meshes(obj, mod, router, 'structure', structure, fixed)
            all_entries = surface_entries + structure_entries
            shared_bounds = (Vector(tuple(min(entry['low'][axis] for entry in all_entries) for axis in range(3))),
                             Vector(tuple(max(entry['high'][axis] for entry in all_entries) for axis in range(3))))
            selections.append(dict(profile=profile, label=label, source_object=obj.name,
                                   fixed_parameters=fixed, surface_selected=surface,
                                   surface_scanned=surface_scan, structure_selected=structure,
                                   structure_scanned=structure_scan,
                                   structure_selection_policy='Finite actual resolved states; prioritize roof/bay/gable/eave/setback silhouettes, then compatible secondary differences.',
                                   surface_selection_policy='Three distinct Surface geometry SHA256 values; colors alone cannot select a representative.'))
            render_row(profile, label, 'surface', surface_entries, shared_bounds, dest, before, views)
            render_row(profile, label, 'structure', structure_entries, shared_bounds, dest, before, views)
            print('__PCG_TWO_LAYERS_PROFILE__' + str(profile), flush=True)
    finally:
        bpy.context.window.scene = scene
        router.close()
        refresh(scene.objects['PCGS_' + core.LABELS[0]])
    unchanged = sha(source_path) == before
    if not unchanged:
        raise RuntimeError('Source .blend bytes changed during read-only rendering')
    manifest = dict(source=source_path.relative_to(base.ROOT).as_posix(), source_sha256=before,
                    read_only=True, saved_blend=False, file_unchanged=True, views=views,
                    selections=selections, structure_scan_range=list(STRUCTURE_SEEDS),
                    surface_scan_pool=list(SURFACE_SEEDS),
                    comparison_policy='One seed layer varies per row; seven basic inputs and the other layer stay fixed. Per-type identical scale across both layers.')
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCG_TWO_LAYERS_RENDER__' + json.dumps(dict(views=len(views), file_unchanged=True,
                                                     source_sha256=before)), flush=True)


if __name__ == '__main__':
    main()
