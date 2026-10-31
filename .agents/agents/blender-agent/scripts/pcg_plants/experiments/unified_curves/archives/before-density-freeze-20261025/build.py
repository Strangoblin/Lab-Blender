"""Assemble a fresh unified workflow from protected accepted snapshots."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[3]))
sys.dont_write_bytecode = True
from pcg.core.rna import assign_parameters
from pcg.core.signatures import tree_signature

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
PROFILE = {'version': 'length-taper-v1', 'k': .025, 'tip_ratio': .08,
           'radius_semantics': 'multiplier'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(name, value):
    block = bpy.data.texts.get(name) or bpy.data.texts.new(name)
    block.clear()
    block.write(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2))
    return block


def curve_manifest(obj):
    payload = {'contract_version': 'pcg-unified-curves-v1', 'profile': PROFILE,
               'surface_applied': False, 'units': 'world-meters',
               'noise_transform': [v for row in Matrix.Identity(4) for v in row]}
    obj['pgx_curve_manifest'] = json.dumps(payload)
    return payload


def poly_curve(name, rows, collection, physical=False):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 32
    for row in rows:
        coords, radii = row['points'], row['radii']
        length = sum((Vector(a) - Vector(b)).length for a, b in zip(coords, coords[1:]))
        spline = data.splines.new('POLY')
        spline.points.add(len(coords) - 1)
        cumulative = 0.
        for index, (point, coordinate, radius) in enumerate(zip(spline.points, coords, radii)):
            if index:
                cumulative += (Vector(coordinate) - Vector(coords[index - 1])).length
            u = cumulative / length
            point.co = (*coordinate, 1.)
            point.radius = float(radius if physical else radius / (.025 * length * (1. - .92 * u)))
        spline.use_cyclic_u = False
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.hide_render = True
    obj.display_type = 'WIRE'
    if not physical:
        curve_manifest(obj)
    return obj


def new_scene(name):
    scene = bpy.data.scenes.new(name)
    scene.use_fake_user = True
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    bpy.context.window.scene = scene
    sources = bpy.data.collections.new(name + '_Curves')
    surfaces = bpy.data.collections.new(name + '_Surfaces')
    scene.collection.children.link(sources)
    scene.collection.children.link(surfaces)
    return scene, sources, surfaces


def mesh_world_bounds(obj):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    evaluated = obj.evaluated_get(dg)
    mesh = evaluated.to_mesh()
    try:
        points = [evaluated.matrix_world @ v.co for v in mesh.vertices]
        if not points:
            raise RuntimeError('Empty surface: ' + obj.name)
        return Vector(tuple(min(p[k] for p in points) for k in range(3))), Vector(tuple(max(p[k] for p in points) for k in range(3)))
    finally:
        evaluated.to_mesh_clear()


def studio(scene, hosts):
    bounds = [mesh_world_bounds(obj) for obj in hosts]
    low = Vector(tuple(min(a[k] for a, _ in bounds) for k in range(3)))
    high = Vector(tuple(max(b[k] for _, b in bounds) for k in range(3)))
    center = (low + high) * .5
    extent = max((high - low).length, 1.)
    world = bpy.data.worlds.new(scene.name + '_World')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.16, .19, .23, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .7
    scene.world = world
    for name, direction, power in [('Key', (-1., -1.5, 2.), 1700), ('Fill', (1., -.5, 1.), 800), ('Rim', (0., 1., 1.5), 1200)]:
        lamp = bpy.data.lights.new(scene.name + '_' + name, 'AREA')
        lamp.energy = power * max(1., extent / 6.) ** 2
        lamp.shape = 'DISK'
        lamp.size = extent
        obj = bpy.data.objects.new(lamp.name, lamp)
        obj.location = center + Vector(direction) * extent
        obj.rotation_euler = (center - obj.location).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(obj)
    camera = bpy.data.cameras.new(scene.name + '_Camera')
    camera.type = 'ORTHO'
    camera.sensor_fit = 'HORIZONTAL'
    camera.ortho_scale = max(high.x - low.x, (high.z - low.z) * 1.5) * 1.16
    obj = bpy.data.objects.new(camera.name, camera)
    scene.collection.objects.link(obj)
    obj.location = center + Vector((0., -extent * 3., 0.))
    obj.rotation_euler = (center - obj.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = obj
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'AgX'
    scene['pcgu_bounds'] = [*low, *high]
    return {'low': list(low), 'high': list(high)}


def make_surface(name, source, collection, group, material, strength=0.):
    from pcg_plants.experiments.unified_curves.curve_io import set_surface_source
    mesh = bpy.data.meshes.new(name)
    host = bpy.data.objects.new(name, mesh)
    collection.objects.link(host)
    modifier = host.modifiers.new('PCG Surface', 'NODES')
    modifier.node_group = group
    assign_parameters(modifier, {'Surface Seed': 7, 'Surface Strength': strength,
                                 'Quality': 1, 'Material': material}, defaults=True)
    host['pgx_program_source'] = source
    set_surface_source(host, source)
    return host


def embed_tools():
    # A blend-local tool script, independent of the checkout after delivery.
    surface_code = (HERE.parent / 'surface.py').read_text(encoding='utf-8-sig')
    io_code = (HERE.parent / 'curve_io.py').read_text(encoding='utf-8-sig')
    addon_code = (HERE.parent / 'addon.py').read_text(encoding='utf-8-sig')
    text('PCGU_Runtime_Surface.py', surface_code)
    text('PCGU_Runtime_CurveIO.py', io_code)
    loader = (
        'import bpy, sys, types\n'
        'for _name, _text in (("pcgu_curve_io", "PCGU_Runtime_CurveIO.py"),):\n'
        '    _module = types.ModuleType(_name)\n'
        '    sys.modules[_name] = _module\n'
        '    exec(compile(bpy.data.texts[_text].as_string(), _text, "exec"), _module.__dict__)\n'
    )
    text('PCGU_Tools.py', loader + '\n' + addon_code)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(BASE / 'working/PCG-Unified-Curves-Working.blend'))
    parser.add_argument('--skip-export', action='store_true', help='Internal assembly probe only')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    output = Path(args.output).resolve()
    receipt = output.with_suffix('.build.json')
    if not output.is_relative_to(BASE.resolve()) or output.exists() or receipt.exists():
        raise RuntimeError('Fresh output inside unified experiment required')
    if not bpy.app.background:
        raise RuntimeError('New factory background process required')
    baselines = json.loads((BASE / 'reports/source-baselines.json').read_text(encoding='utf-8'))
    source = ROOT / baselines['sources']['random']['path']
    if sha(source) != baselines['sources']['random']['sha256']:
        raise RuntimeError('Protected source hash differs')
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    old_groups = {g.name: tree_signature(g) for g in bpy.data.node_groups}
    old_scenes = sorted(bpy.data.scenes.keys())
    from pcg_plants.experiments.unified_curves.engine import build_engine
    from pcg_plants.experiments.unified_curves.surface import build_surface_group
    from pcg_plants.experiments.unified_curves.curve_io import export_editable
    shared = build_surface_group()
    shared.is_modifier = True
    material = bpy.data.materials.new('PCGU_Clay_Bark')
    material.diffuse_color = (.27, .16, .085, 1.)
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = material.diffuse_color
    shader.inputs['Roughness'].default_value = .78
    manifest = {'schema': 'pcg-unified-workflow.v1', 'contract_version': 'pcg-unified-curves-v1',
                'profile': PROFILE, 'sources': baselines['sources'], 'recipes': {}, 'labs': {},
                'surface_group': shared.name, 'baseline_path': 'reports/source-baselines.json',
                'limits': ['Fixed source topology; separate capped tubes, no welded forks.',
                           'Frozen author curves use Radius multipliers and dynamic world length.',
                           'Program curves normalize multipliers after transforms to preserve world-radius cap.']}
    for key, record in baselines['recipes'].items():
        scene, sources, surfaces = new_scene('PCGU_' + key)
        basis = bpy.data.collections.new('PCGU_' + key + '_Basis')
        scene.collection.children.link(basis)
        basis.hide_render = True
        baseline_sources = {int(identity): poly_curve('PCGU_Basis_' + key + '_' + identity,
            [row], basis, physical=True) for identity, row in record['axes'].items()}
        group = build_engine(key, record['recipe'], baseline_sources, record['reference'], samples=65)
        group.is_modifier = True
        source_obj = poly_curve('PCGU_' + key + '_ProgramCurves', [], sources)
        source_obj.matrix_world = Matrix(record['source_world_matrix'])
        modifier = source_obj.modifiers.new('PCG Curve Generator', 'NODES')
        modifier.node_group = group
        assign_parameters(modifier, {'Trunk Seed': 7, 'Trunk Strength': 0.,
                                     'Branch Seed': 7, 'Branch Strength': 0.}, defaults=True)
        surface = make_surface('PCGU_' + key + '_Surface', source_obj, surfaces, shared, material)
        bounds = studio(scene, [surface])
        for item in basis.objects:
            item.hide_set(True)
        axes = [{'id': int(a['id']), 'parent': int(a['parent']), 'role': a['role'],
                 'parent_u': float(a['parent_u'])} for a in record['recipe']['axes']]
        entry = {'scene': scene.name, 'curve_object': source_obj.name,
                 'curve_modifier': modifier.name, 'engine_group': group.name,
                 'surface_object': surface.name, 'surface_modifier': 'PCG Surface',
                 'surface_group': shared.name, 'curve_output': 'Curves',
                 'axes': axes, 'leader_ids': record['reference']['leader_ids'],
                 'baseline_world_transform': record['source_world_matrix'], 'bounds': bounds}
        manifest['recipes'][key] = entry
        print('ASSEMBLED', key, len(axes), flush=True)
        # Editable example deliberately not linked to the live source modifier.
        if not args.skip_export:
            frozen = export_editable(source_obj, collection=sources, name='PCGU_' + key + '_EditableExample')
            frozen.hide_set(True)
            entry['editable_example'] = frozen.name
        # A separate seed scene keeps live zero baselines easy to inspect.
        lab, lab_sources, lab_surfaces = new_scene('PCGU_' + key + '_SeedLab')
        lab_hosts = []
        cursor = 0.
        for seed in (7, 19, 53):
            obj = source_obj.copy()
            obj.data = source_obj.data.copy()
            obj.name = 'PCGU_' + key + '_Seed' + str(seed)
            lab_sources.objects.link(obj)
            assign_parameters(obj.modifiers[0], {'Trunk Seed': seed, 'Trunk Strength': .65,
                'Branch Seed': 31, 'Branch Strength': .35}, defaults=False)
            obj.location.x += cursor
            host = make_surface(obj.name + '_Surface', obj, lab_surfaces, shared, material, .5)
            low, high = mesh_world_bounds(host)
            cursor += max(high.x - low.x, (high.z - low.z) * .6) * 1.35
            lab_hosts.append(host)
        manifest['labs'][key] = {'scene': lab.name,
            'objects': [o.name for o in lab_hosts], 'bounds': studio(lab, lab_hosts)}
    scene, sources, surfaces = new_scene('PCGU_Handdrawn')
    rows = list(baselines['handdrawn']['axes'].values())
    hand = poly_curve('PCGU_Handdrawn_AllCurves', rows, sources)
    host = make_surface('PCGU_Handdrawn_Surface', hand, surfaces, shared, material)
    manifest['handdrawn'] = {'scene': scene.name, 'curve_object': hand.name,
        'curve_modifier': None, 'surface_object': host.name, 'surface_modifier': 'PCG Surface',
        'surface_group': shared.name, 'axes': [{'id': i, 'parent': -1, 'role': 'author'} for i in range(len(rows))],
        'bounds': studio(scene, [host])}
    for name, signature in old_groups.items():
        if tree_signature(bpy.data.node_groups[name]) != signature:
            raise RuntimeError('Protected reference graph changed: ' + name)
    manifest['legacy_scenes'] = old_scenes
    manifest['preserved_reference_groups'] = len(old_groups)
    text('PCGU_Manifest.json', manifest)
    text('PCGU_README.txt',
         'UNIFIED CURVE WORKFLOW\n'
         'PCGU_<tree>: ProgramCurves modifier has Trunk and Branch Seed/Strength.\n'
         'Surface modifier has Curve source, Surface Seed/Strength, Material, Quality.\n'
         'PCGU_Handdrawn: one Curve with all seven original splines; add any open splines.\n'
         'Radius is a multiplier of .025 * world spline length * taper (1 -> .08).\n'
         'Frozen/manual edits change thickness when length changes. Alt+S edits Radius.\n'
         'Text Editor: run PCGU_Tools.py once; View3D > N > PCG Curves provides export/use/restore.\n'
         'No auto-execution preference is changed. Native GN updates without Python.\n'
         'Export freezes base curves before surface randomness and keeps independent edits.\n'
         'SeedLab scenes provide 7/19/53 samples, .65 trunk / .35 branch / .5 surface.\n'
         'Independent capped tubes remain at branch joins; no welded fork surface.\n')
    embed_tools()
    default_scene = bpy.data.scenes[manifest['recipes']['Mondstadt']['scene']]
    bpy.context.window.scene = default_scene
    active = bpy.data.objects[manifest['recipes']['Mondstadt']['surface_object']]
    for obj in default_scene.objects:
        obj.select_set(False)
    active.select_set(True)
    bpy.context.view_layer.objects.active = active
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.clip_end = 2000.
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    receipt.write_text(json.dumps({'schema': 'pcg-unified-build.v1', 'output': str(output),
        'sha256': sha(output), 'sources': manifest['sources'],
        'code': {p.name: sha(p) for p in HERE.parent.glob('*.py')},
        'recipes': {k: len(v['axes']) for k, v in manifest['recipes'].items()},
        'handdrawn_splines': len(rows), 'preserved_reference_groups': len(old_groups)}, indent=2), encoding='utf-8')
    print('BUILT', output, flush=True)


if __name__ == '__main__':
    main()
