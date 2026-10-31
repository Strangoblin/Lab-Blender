"""Read-only fixed-camera previews of the saved PCG tree generators.

Run a candidate in a fresh factory background Blender with disabled autoexec::

    blender --background --factory-startup --disable-autoexec candidate.blend \
      --python-exit-code 1 --python preview_generators.py -- \
      --output-dir Data/261018-PCG-Plants/previews/tree-generators-v1/new-run

The normal run renders thirteen views; --quick renders two shaded trees and
their bare branch structures.  A new preview directory is mandatory.  The
candidate's own blue-gray studio is used, and no blend is ever saved.  Results
remain pending human observation even when rendering succeeds numerically.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys


sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, write_json
from pcg.core.paths import project_root, resolve_project_path
from pcg.core.rna import (assign_parameters, interface_sockets, parameters,
                          parameter_inventory)
from pcg_plants import preview as camera_helpers
from pcg_plants.preview_clusters import contact_sheet


ROOT = project_root()
PREVIEW_ROOT = ROOT / 'Data/261018-PCG-Plants/previews'
SCENE = 'PCGP_Trees'
TREES = {'oak': 'PCGP_QROB', 'spruce': 'PCGP_PABI'}
MODIFIER = 'PCG Tree Generator'
STUDIO = ('PCGP_Ground', 'PCGP_Key', 'PCGP_Fill', 'PCGP_Rim')
VIEWS = ('overview', 'oak', 'spruce', 'oak_back', 'spruce_back',
         'oak_skeleton', 'spruce_skeleton', 'oak_carrier', 'spruce_carrier',
         'oak_flat', 'spruce_flat', 'oak_normals', 'spruce_normals')
QUICK = ('oak', 'spruce', 'oak_skeleton', 'spruce_skeleton')
EXTRA = ('oak_crown', 'spruce_crown', 'oak_smooth_off', 'spruce_smooth_off')
DEBUG = {'carrier': 'Carrier', 'flat': 'Flat Color', 'normals': 'Normals'}


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--views', help='Comma-separated selection: ' + ','.join(VIEWS + EXTRA))
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--samples', type=int, default=8)
    parser.add_argument('--size', type=int, default=640)
    parser.add_argument('--foliage-mode', choices=('saved', 'Folded', 'Crossed'), default='saved')
    values = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    args = parser.parse_args(values)
    if args.quick and args.views:
        parser.error('--quick and --views are mutually exclusive')
    args.views = tuple(part.strip() for part in args.views.split(',') if part.strip()) if args.views else (QUICK if args.quick else VIEWS)
    if not args.views or set(args.views) - set(VIEWS + EXTRA):
        parser.error('--views must select known view names')
    if len(args.views) != len(set(args.views)):
        parser.error('--views contains duplicate names')
    if not 1 <= args.samples <= 4096 or not 64 <= args.size <= 4096:
        parser.error('--samples must be 1..4096 and --size must be 64..4096')
    return args


def live_modifier(obj):
    modifier = obj.modifiers.get(MODIFIER)
    if modifier is None or modifier.type != 'NODES' or modifier.node_group is None:
        raise ValueError('Missing ' + MODIFIER + ' on ' + obj.name)
    inputs = interface_sockets(modifier.node_group)
    if not {'Show Foliage', 'Foliage Mode', 'Debug View', 'Smooth Normal'} <= set(inputs):
        raise ValueError('Incomplete generator interface on ' + obj.name)
    return modifier


def set_parameters(obj, values):
    modifier = live_modifier(obj)
    actual = assign_parameters(modifier, values, defaults=False)
    for key, value in values.items():
        if actual[key] != value:
            raise RuntimeError('Parameter readback mismatch: ' + obj.name + '/' + key)
    obj.update_tag(refresh={'OBJECT', 'DATA'})


def evaluated_bounds(objects):
    """Include native instances as well as the owner's realised mesh bounds."""
    import bpy
    from mathutils import Vector

    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    active = {obj.name for obj in objects}
    corners = []

    def append(obj, matrix):
        bounds = list(obj.bound_box)
        if not bounds or all(tuple(point) == (-1.0, -1.0, -1.0) for point in bounds):
            return
        corners.extend(matrix @ Vector(point) for point in bounds)

    for obj in objects:
        evaluated = obj.evaluated_get(graph)
        append(evaluated, evaluated.matrix_world)
    for instance in graph.object_instances:
        if (instance.is_instance and instance.parent is not None
                and instance.parent.original.name in active):
            append(instance.object, instance.matrix_world)
    if not corners:
        raise ValueError('No evaluated geometry or native instance bounds')
    low = Vector(tuple(min(point[axis] for point in corners) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in corners) for axis in range(3)))
    if high.z - low.z < .05:
        raise ValueError('Tree has degenerate height')
    return low, high


def union_bounds(values):
    from mathutils import Vector
    return (Vector(tuple(min(bounds[0][axis] for bounds in values) for axis in range(3))),
            Vector(tuple(max(bounds[1][axis] for bounds in values) for axis in range(3))))


def prepare_scene(scene, trees, samples, size):
    """Use the candidate's authored studio; add only a disposable camera."""
    import bpy

    missing = [name for name in STUDIO if scene.objects.get(name) is None]
    if missing:
        raise ValueError('Candidate studio is missing: ' + ', '.join(missing))
    allowed = {obj.name for obj in trees} | set(STUDIO)
    for obj in scene.objects:
        obj.hide_render = obj.name not in allowed
    for collection in scene.collection.children_recursive:
        collection.hide_render = False
    scene.collection.hide_render = False

    def unexclude(layer):
        if any(name in layer.collection.all_objects for name in allowed):
            layer.exclude = False
            layer.hide_viewport = False
            layer.collection.hide_viewport = False
        for child in layer.children:
            unexclude(child)

    unexclude(bpy.context.view_layer.layer_collection)
    for obj in trees:
        obj.hide_viewport = False
        obj.hide_set(False)
        modifier = live_modifier(obj)
        modifier.show_viewport = modifier.show_render = True
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except (TypeError, ValueError):
        scene.render.engine = 'CYCLES'
    if scene.render.engine == 'BLENDER_EEVEE':
        if not hasattr(scene.eevee, 'taa_render_samples'):
            raise RuntimeError('Eevee sample control is unavailable')
        scene.eevee.taa_render_samples = samples
    else:
        scene.cycles.device = 'CPU'
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 20
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.use_stamp = False
    scene.render.use_border = False
    scene.render.use_freestyle = False
    scene.render.use_simplify = False
    camera_data = bpy.data.cameras.new('__PCGP_Preview_Camera')
    camera_data.type = 'ORTHO'
    camera_data.clip_start = .05
    camera = bpy.data.objects.new('__PCGP_Preview_Camera', camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_helpers.RESOLUTION = (size, size)
    record = {
        'method': 'Candidate ground/world/area lights preserved; disposable fixed orthographic camera',
        'ground': 'PCGP_Ground', 'world': scene.world.name if scene.world else None,
        'lights': [{'name': scene.objects[name].name, 'type': scene.objects[name].data.type,
                    'location': list(scene.objects[name].location),
                    'rotation_euler': list(scene.objects[name].rotation_euler),
                    'energy': scene.objects[name].data.energy,
                    'color': list(scene.objects[name].data.color),
                    'size': scene.objects[name].data.size}
                   for name in STUDIO if scene.objects[name].type == 'LIGHT'],
    }
    return camera, record


def main():
    import bpy

    args = arguments()
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Open a saved candidate in a fresh background Blender process')
    if not {'--factory-startup', '--disable-autoexec'} <= set(sys.argv):
        raise RuntimeError('Launch Blender with --factory-startup --disable-autoexec')
    if bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Launch Blender with --disable-autoexec')
    if SCENE not in bpy.data.scenes:
        raise ValueError('Missing scene: ' + SCENE)
    scene = bpy.data.scenes[SCENE]
    if bpy.context.window is None:
        raise RuntimeError('Background process has no context window')
    bpy.context.window.scene = scene
    trees = [scene.objects[name] for name in TREES.values()]
    by_key = {key: scene.objects[name] for key, name in TREES.items()}
    source = Path(bpy.data.filepath).resolve()
    before = file_record(source)
    directory = resolve_project_path(args.output_dir, ROOT)
    if (directory == PREVIEW_ROOT or not directory.is_relative_to(PREVIEW_ROOT)
            or directory.exists() or directory.suffix.lower() == '.blend'):
        raise ValueError('Output must be a new directory under Data/261018-PCG-Plants/previews')
    originals = {obj.name: parameters(live_modifier(obj)) for obj in trees}
    saved_inventory = {obj.name: parameter_inventory(live_modifier(obj)) for obj in trees}
    camera, studio = prepare_scene(scene, trees, args.samples, args.size)
    common_bounds, bounds_probes = {}, {}
    images, sheets = [], []
    try:
        # Include both carriers plus bare stems even for a small view subset.
        # Every diagnostic uses the same species frame rather than reframing
        # the geometry when leaves disappear or a carrier becomes opaque.
        for key, obj in by_key.items():
            probes = {}
            for mode in ('Folded', 'Crossed'):
                for show in (True, False):
                    set_parameters(obj, {'Foliage Mode': mode, 'Debug View': 'Carrier',
                                         'Show Foliage': show})
                    probes[mode + ('_foliage' if show else '_stems')] = evaluated_bounds([obj])
            common_bounds[key] = union_bounds(list(probes.values()))
            bounds_probes[key] = {name: [list(v[0]), list(v[1])] for name, v in probes.items()}
            set_parameters(obj, originals[obj.name])
        directory.mkdir(parents=True, exist_ok=False)
        for view in args.views:
            active_keys = tuple(TREES) if view == 'overview' else (view.split('_', 1)[0],)
            suffix = view.split('_', 1)[1] if '_' in view else 'shaded'
            active = [by_key[key] for key in active_keys]
            for obj in trees:
                set_parameters(obj, originals[obj.name])
                changes = {'Debug View': DEBUG.get(suffix, 'Shaded'),
                           'Show Foliage': suffix != 'skeleton'}
                if args.foliage_mode != 'saved':
                    changes['Foliage Mode'] = args.foliage_mode
                if suffix == 'smooth_off':
                    changes['Smooth Normal'] = False
                set_parameters(obj, changes)
                obj.hide_render = obj not in active
            bounds = union_bounds([common_bounds[key] for key in active_keys])
            if suffix == 'crown':
                bounds = (bounds[0].copy(), bounds[1].copy())
                bounds[0].z += (bounds[1].z - bounds[0].z) * .38
            direction = (-.30, 1.0, .18) if suffix == 'back' else (.30, -1.0, .18)
            frame = camera_helpers.frame_camera(camera, bounds, direction=direction, margin=1.12)
            path = directory / (view + '.png')
            if path.exists():
                raise FileExistsError(path)
            scene.render.filepath = str(path)
            actual = {obj.name: {'modifier': live_modifier(obj).name,
                                'node_group': live_modifier(obj).node_group.name,
                                'parameters': parameter_inventory(live_modifier(obj)),
                                'visible_in_render': not obj.hide_render,
                                'location': list(obj.location), 'rotation_euler': list(obj.rotation_euler),
                                'scale': list(obj.scale)} for obj in trees}
            bpy.ops.render.render(write_still=True, scene=scene.name)
            images.append({'view': view, 'image': file_record(path), 'camera': frame,
                           'objects': actual, 'render': camera_helpers.render_settings(scene, args.samples),
                           'visual_status': 'pending_observation',
                           'scope': 'Bare woody axes' if suffix == 'skeleton' else
                                    'Foliage carrier coverage' if suffix == 'carrier' else
                                    'Generator species shape and texture appearance'})
            print('__PCGP_PREVIEW__ ' + view, flush=True)
        # A byte-preserving contact sheet provides a navigable view index.
        selected = {row['view'] for row in images}
        columns = [{'key': key} for key in TREES
                   if any(view == key or view.startswith(key + '_') for view in selected)]
        diagnostics = ('shaded', 'back', 'skeleton', 'carrier', 'flat', 'normals', 'crown', 'smooth_off')
        rows = [(suffix, suffix, index) for index, suffix in enumerate(diagnostics) if columns and
                all((column['key'] if suffix == 'shaded' else column['key'] + '_' + suffix)
                    in selected for column in columns)]
        cells = {}
        for suffix, _, _ in rows:
            for column in columns:
                key = column['key']
                name = key if suffix == 'shaded' else key + '_' + suffix
                if name in selected:
                    cells[(suffix, key)] = directory / (name + '.png')
        if rows:
            sheet = contact_sheet(directory / 'structure-debug-sheet.png', rows, columns, cells, args.size)
            sheets.append(sheet)
    finally:
        for obj in trees:
            set_parameters(obj, originals[obj.name])
        after = file_record(source)
        if after != before:
            raise RuntimeError('Saved candidate bytes changed during read-only preview')
    write_json(directory / 'views.json', {
        'schema': 'pcg-plants.tree-generator-preview.v1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'candidate_before': before, 'candidate_after': after,
        'candidate_unchanged': True, 'saved_blend': False,
        'renderer': file_record(__file__),
        'helpers': [file_record(SCRIPTS / 'pcg_plants/preview.py'),
                    file_record(SCRIPTS / 'pcg_plants/preview_clusters.py'),
                    file_record(SCRIPTS / 'pcg/core/rna.py')],
        'scene': scene.name, 'frame': scene.frame_current,
        'blender': {'version': bpy.app.version_string,
                    'build_hash': bpy.app.build_hash.decode('utf-8', errors='replace'),
                    'background': True, 'autoexec_disabled': True},
        'saved_parameters': saved_inventory, 'requested_views': list(args.views),
        'foliage_mode_override': args.foliage_mode,
        'bounds_by_species': {key: [list(value[0]), list(value[1])] for key, value in common_bounds.items()},
        'bounds_probes': bounds_probes,
        'framing_contract': 'Per-species common bounds include Folded/Crossed and bare stems. Front debug views share one camera. Back reverses direction; optional crown uses the upper 62% of the same bounds.',
        'studio': studio, 'images': images, 'contact_sheets': sheets,
        'visual_status': 'pending_observation',
        'scope': 'Two procedural tree structures, their own four-tile textures and debug modes; sampled views only. This evidence does not certify all seeds, game export or GPU cost.'})
    print('__PCGP_PREVIEW_COMPLETE__ ' + str(directory), flush=True)


if __name__ == '__main__':
    main()
