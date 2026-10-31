"""Render the saved tree pilot in background Blender without saving its .blend.

Example (the candidate must already be open)::

    blender --background --factory-startup --disable-autoexec candidate.blend \
      --python-exit-code 1 --python preview.py -- --output-dir new-preview-dir

Only PNGs and views.json are written, in an exclusively created output directory.
An image that rendered successfully still requires an actual visual observation.
"""
import argparse
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
import sys

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, write_json
from pcg.core.paths import project_root, resolve_project_path
from pcg.core.rna import interface_sockets, parameter_inventory, set_modifier_value

ROOT = project_root()
SCENE = 'PCGT_Trees'
TREE_NAMES = ('PCGT_PSYL', 'PCGT_QROB')
VIEWS = ('overview', 'pine', 'oak', 'skeleton', 'normal')
PREFIX = '__PCGT_Preview_'
RESOLUTION = (1100, 900)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--views', default=','.join(VIEWS),
                        help='Comma-separated selection: ' + ','.join(VIEWS))
    parser.add_argument('--samples', type=int, default=32)
    values = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    args = parser.parse_args(values)
    args.views = tuple(part.strip() for part in args.views.split(',') if part.strip())
    if not args.views or set(args.views) - set(VIEWS):
        parser.error('--views must select from ' + ','.join(VIEWS))
    if len(args.views) != len(set(args.views)):
        parser.error('--views contains duplicate names')
    if not 1 <= args.samples <= 4096:
        parser.error('--samples must be between 1 and 4096')
    return args


def live_modifier(obj):
    """Identify the pilot through its public interface rather than modifier order."""
    candidates = [modifier for modifier in obj.modifiers
                  if modifier.type == 'NODES' and modifier.node_group is not None
                  and {'Show Foliage', 'Smooth Normal'} <= set(
                      interface_sockets(modifier.node_group))]
    if len(candidates) != 1:
        raise ValueError(obj.name + ' must have exactly one tree GN modifier with '
                         'Show Foliage and Smooth Normal inputs')
    return candidates[0]


def set_parameter(obj, name, value):
    modifier = live_modifier(obj)
    result = set_modifier_value(modifier, interface_sockets(modifier.node_group)[name], value)
    if result != value:
        raise RuntimeError('RNA readback differs for ' + obj.name + ': ' + name)
    obj.update_tag(refresh={'OBJECT', 'DATA'})


def evaluated_bounds(objects):
    from mathutils import Vector
    import bpy
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    corners = []
    for obj in objects:
        evaluated = obj.evaluated_get(graph)
        local = [Vector(corner) for corner in evaluated.bound_box]
        if not local or all(tuple(corner) == (-1.0, -1.0, -1.0) for corner in local):
            raise ValueError('Tree has no evaluated bounds: ' + obj.name)
        corners.extend(evaluated.matrix_world @ corner for corner in local)
    low = Vector(tuple(min(point[axis] for point in corners) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in corners) for axis in range(3)))
    if high.z - low.z < .05:
        raise ValueError('Tree geometry is empty or has a degenerate height')
    return low, high


def new_object(scene, label, data):
    import bpy
    obj = bpy.data.objects.new(PREFIX + label, data)
    scene.collection.objects.link(obj)
    return obj


def aim(obj, point):
    obj.rotation_euler = (point - obj.location).to_track_quat('-Z', 'Y').to_euler()


def prepare_scene(scene, trees, samples):
    import bpy
    from mathutils import Vector
    # Clear only render visibility in this in-memory scene. Referenced source
    # meshes remain available to Object Info nodes, but never appear as props.
    for obj in scene.objects:
        obj.hide_render = obj not in trees
    for collection in scene.collection.children_recursive:
        collection.hide_render = False
    for obj in trees:
        obj.hide_viewport = False
        obj.hide_set(False)
        for modifier in obj.modifiers:
            if modifier.type == 'NODES':
                modifier.show_viewport = True
                modifier.show_render = True
    scene.collection.hide_render = False
    # Unexclude only the two target paths; source objects remain hidden above.
    def unexclude(layer):
        contains_target = any(obj.name in layer.collection.all_objects for obj in trees)
        if contains_target:
            layer.exclude = False
            layer.hide_viewport = False
            layer.collection.hide_viewport = False
        for child in layer.children:
            unexclude(child)
    unexclude(bpy.context.view_layer.layer_collection)
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except (TypeError, ValueError):
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'CPU'
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    if scene.render.engine == 'BLENDER_EEVEE':
        if not hasattr(scene, 'eevee') or not hasattr(scene.eevee, 'taa_render_samples'):
            raise RuntimeError('This Eevee build does not expose render sample control')
        scene.eevee.taa_render_samples = samples
        if hasattr(scene.eevee, 'use_shadows'):
            scene.eevee.use_shadows = True
        if hasattr(scene.eevee, 'use_gtao'):
            scene.eevee.use_gtao = True
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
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
    scene.render.image_settings.color_management = 'FOLLOW_SCENE'
    scene.view_settings.view_transform = 'AgX'
    available_looks = {item.identifier for item in scene.view_settings.bl_rna.properties['look'].enum_items}
    # Look enum values can be generated dynamically and report an empty set.
    if 'AgX - Medium High Contrast' in available_looks:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = .15
    scene.view_settings.gamma = 1.0
    world = bpy.data.worlds.new(PREFIX + 'World')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.79, .74, .66, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .65
    scene.world = world
    low, high = evaluated_bounds(trees)
    center = (low + high) * .5
    height = max(high.z - low.z, 1.0)
    # A large matte plane gives a seamless background in all orthographic views.
    extent = max(100.0, (high - low).length * 6)
    mesh = bpy.data.meshes.new(PREFIX + 'GroundMesh')
    mesh.from_pydata([(-extent, -extent, low.z - .025),
                      (extent, -extent, low.z - .025),
                      (extent, extent, low.z - .025),
                      (-extent, extent, low.z - .025)], [], [(0, 1, 2, 3)])
    mesh.update()
    ground = new_object(scene, 'Ground', mesh)
    material = bpy.data.materials.new(PREFIX + 'GroundMaterial')
    material.use_nodes = True
    principled = material.node_tree.nodes.get('Principled BSDF')
    principled.inputs['Base Color'].default_value = (.73, .675, .575, 1)
    principled.inputs['Roughness'].default_value = .88
    ground.data.materials.append(material)
    lighting = []
    for name, offset, energy, size, color in (
            ('Key', (-.70, -.95, 1.65), 2300, 1.0, (1.0, .88, .72)),
            ('Fill', (1.0, -.30, .95), 1250, 1.2, (.76, .86, 1.0)),
            ('Rim', (.40, .85, 1.35), 1950, .85, (1.0, .97, .85))):
        data = bpy.data.lights.new(PREFIX + name, 'AREA')
        data.energy = energy * (height / 8.0) ** 2
        data.shape = 'DISK'
        data.size = height * size
        data.color = color
        data.use_shadow = True
        light = new_object(scene, name, data)
        light.location = Vector((center.x, center.y, low.z)) + Vector(offset) * height
        aim(light, center)
        lighting.append({'name': light.name, 'type': data.type,
                         'location': list(light.location), 'rotation_euler': list(light.rotation_euler),
                         'energy': data.energy, 'size': data.size, 'color': list(data.color)})
    camera_data = bpy.data.cameras.new(PREFIX + 'Camera')
    camera_data.type = 'ORTHO'
    camera_data.clip_start = .05
    camera_data.clip_end = 1000
    camera = new_object(scene, 'Camera', camera_data)
    scene.camera = camera
    studio = [obj for obj in scene.objects if obj.name.startswith(PREFIX)]
    return camera, studio, {'ground_z': low.z - .025, 'ground_material': material.name,
                            'world_color': [.79, .74, .66, 1], 'world_strength': .65,
                            'lights': lighting}


def frame_camera(camera, bounds, *, direction=(.16, -1.0, .22), margin=1.18):
    from mathutils import Vector
    low, high = bounds
    center = (low + high) * .5
    extent = max((high - low).length, 1.0)
    camera.location = center + Vector(direction).normalized() * extent * 3.0
    aim(camera, center)
    inverse = camera.rotation_euler.to_matrix().transposed()
    points = [inverse @ (Vector(corner) - center)
              for corner in product(*zip(low, high))]
    xspan = max(point.x for point in points) - min(point.x for point in points)
    yspan = max(point.y for point in points) - min(point.y for point in points)
    aspect = RESOLUTION[0] / RESOLUTION[1]
    camera.data.ortho_scale = max(xspan, yspan * aspect) * margin
    camera.data.clip_end = max(1000, extent * 8)
    return {'type': camera.data.type, 'location': list(camera.location),
            'rotation_euler': list(camera.rotation_euler),
            'ortho_scale': camera.data.ortho_scale,
            'clip_start': camera.data.clip_start, 'clip_end': camera.data.clip_end,
            'target_bounds': [list(low), list(high)], 'margin': margin}


def render_settings(scene, samples):
    return {'engine': scene.render.engine, 'samples': samples,
            'device': scene.cycles.device if scene.render.engine == 'CYCLES' else 'EEVEE',
            'resolution': [scene.render.resolution_x, scene.render.resolution_y],
            'resolution_percentage': scene.render.resolution_percentage,
            'film_transparent': scene.render.film_transparent,
            'format': scene.render.image_settings.file_format,
            'color_mode': scene.render.image_settings.color_mode,
            'color_depth': scene.render.image_settings.color_depth,
            'view_transform': scene.view_settings.view_transform,
            'look': scene.view_settings.look, 'exposure': scene.view_settings.exposure,
            'gamma': scene.view_settings.gamma,
            'compositing': scene.render.use_compositing,
            'sequencer': scene.render.use_sequencer}


def main():
    import bpy
    args = arguments()
    if not bpy.app.background:
        raise RuntimeError('Tree preview must run in a fresh background Blender process')
    if not bpy.data.filepath:
        raise ValueError('Open the saved tree candidate before running this script')
    if SCENE not in bpy.data.scenes:
        raise ValueError('Required tree scene is missing: ' + SCENE)
    scene = bpy.data.scenes[SCENE]
    required = set()
    if 'pine' in args.views:
        required.add('PCGT_PSYL')
    if {'oak', 'normal'} & set(args.views):
        required.add('PCGT_QROB')
    missing = [name for name in sorted(required) if scene.objects.get(name) is None]
    if missing:
        raise ValueError('Tree scene is missing object(s): ' + ', '.join(missing))
    source = Path(bpy.data.filepath).resolve()
    before = file_record(source)
    directory = resolve_project_path(args.output_dir, ROOT)
    if directory.exists():
        raise FileExistsError('Preview output directory must be new: ' + str(directory))
    if directory.suffix.lower() == '.blend':
        raise ValueError('Preview output must be a directory, not a .blend path')
    trees = [scene.objects[name] for name in TREE_NAMES if scene.objects.get(name) is not None]
    if not trees:
        raise ValueError('Tree scene has no supported pilot tree objects')
    by_name = {obj.name: obj for obj in trees}
    saved_parameters = {obj.name: parameter_inventory(live_modifier(obj)) for obj in trees}
    bpy.context.window.scene = scene
    for obj in trees:
        set_parameter(obj, 'Show Foliage', True)
    camera, studio, studio_record = prepare_scene(scene, trees, args.samples)
    normal_bounds = None
    if 'normal' in args.views:
        normal_bounds = evaluated_bounds([by_name['PCGT_QROB']])
        # The same crown framing is reused verbatim for both shading states.
        normal_bounds[0].z += (normal_bounds[1].z - normal_bounds[0].z) * .20
    directory.mkdir(parents=True, exist_ok=False)
    images = []
    for requested in args.views:
        states = (True, False) if requested == 'normal' else (None,)
        for smooth in states:
            active = trees if requested in ('overview', 'skeleton') else [
                by_name['PCGT_PSYL' if requested == 'pine' else 'PCGT_QROB']]
            for obj in trees:
                set_parameter(obj, 'Show Foliage', requested != 'skeleton')
                # Restore the saved smooth setting for every independent view.
                set_parameter(obj, 'Smooth Normal', saved_parameters[obj.name]['Smooth Normal']['value'])
                obj.hide_render = obj not in active
            if smooth is not None:
                set_parameter(by_name['PCGT_QROB'], 'Smooth Normal', smooth)
            bpy.context.view_layer.update()
            bounds = normal_bounds if requested == 'normal' else evaluated_bounds(active)
            camera_record = frame_camera(camera, bounds,
                direction=(.16, -1.0, .22) if len(active) == 2 else (.30, -1.0, .22))
            label = requested if smooth is None else 'normal_' + ('on' if smooth else 'off')
            path = directory / (label + '.png')
            if path.exists():
                raise FileExistsError(path)
            scene.render.filepath = str(path)
            actual = {obj.name: {'modifier': live_modifier(obj).name,
                      'node_group': live_modifier(obj).node_group.name,
                      'parameters': parameter_inventory(live_modifier(obj)),
                      'location': list(obj.location), 'rotation_euler': list(obj.rotation_euler),
                      'scale': list(obj.scale), 'visible_in_render': not obj.hide_render}
                      for obj in trees}
            bpy.ops.render.render(write_still=True, scene=scene.name)
            images.append({'view': label, 'image': file_record(path),
                           'objects': actual, 'camera': camera_record,
                           'render': render_settings(scene, args.samples),
                           'visual_status': 'pending_observation',
                           'scope': 'Crown shading comparison' if smooth is not None
                                    else 'Tree structure' if requested == 'skeleton'
                                    else 'Species silhouette and stylized materials'})
            print('__PCGT_PREVIEW__ ' + label, flush=True)
    after = file_record(source)
    if after != before:
        raise RuntimeError('Candidate bytes changed during read-only preview')
    write_json(directory / 'views.json', {
        'schema': 'pcgt.tree-preview/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'candidate': before, 'candidate_unchanged': True, 'saved_blend': False,
        'scene': scene.name, 'frame': scene.frame_current,
        'blender': {'version': bpy.app.version_string,
                    'build_hash': bpy.app.build_hash.decode('utf-8', errors='replace'),
                    'build_branch': bpy.app.build_branch.decode('utf-8', errors='replace'),
                    'background': bpy.app.background},
        'renderer': file_record(__file__), 'requested_views': list(args.views),
        'saved_parameters': saved_parameters, 'studio': studio_record,
        'studio_objects': [obj.name for obj in studio],
        'images': images, 'visual_status': 'pending_observation',
        'scope': 'First Pinus sylvestris / Quercus robur pilot; rendered images '
                 'require actual observation and do not certify every seed or parameter.'})


if __name__ == '__main__':
    main()
