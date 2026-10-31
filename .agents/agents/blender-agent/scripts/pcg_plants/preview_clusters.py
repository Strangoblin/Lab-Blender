"""Read-only, fixed-studio previews of the single-twig cluster experiment.

Open the saved candidate in a fresh Blender process; this script never saves it::

    blender --background --factory-startup --disable-autoexec candidate.blend \
      --python-exit-code 1 --python preview_clusters.py -- \
      --output-dir Data/261018-PCG-Plants/previews/leaf-cluster-v1/new-run

The default is five foliage modes by ten directions, plus opposite-direction
Smooth Normal / silhouette / normal / carrier diagnostics. Contact-sheet rows
and columns are explicitly mapped in views.json. Rendering is evidence for
human observation, not an automatic visual approval or a whole-tree budget.
"""

import argparse
import binascii
from datetime import datetime, timezone
from itertools import product
import math
from pathlib import Path
import struct
import sys
import zlib

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, write_json
from pcg.core.paths import project_root, resolve_project_path
from pcg.core.rna import interface_sockets, parameter_inventory, set_modifier_value

ROOT = project_root()
PREVIEW_ROOT = ROOT / 'Data/261018-PCG-Plants/previews'
SCENE = 'PCGC_Cluster_Lab'
OBJECT = 'PCGC_QROB_Module'
MODIFIER = 'PCG Leaf Cluster'
PREFIX = '__PCGC_Preview_'
MODES = (
    ('detailed', 'Detailed', 0), ('cross2', 'Cross 2', 1),
    ('cross3', 'Cross 3', 2), ('octahedron', 'Octahedron', 3),
    ('box', 'Box', 4),
)
DEBUG = {'shaded': ('Shaded', 0), 'silhouette': ('Silhouette', 1),
         'normals': ('Normals', 2), 'carrier': ('Carrier', 3)}
VIEWS = tuple(('az%03d' % azimuth, azimuth, 15) for azimuth in range(0, 360, 45)) + (
    ('top', 0, 75), ('bottom', 0, -60))


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--samples', type=int, default=8)
    parser.add_argument('--size', type=int, default=320,
                        help='Square image size; all modes share the same size')
    parser.add_argument('--modes', default=','.join(mode[0] for mode in MODES))
    parser.add_argument('--views', default=','.join(view[0] for view in VIEWS))
    parser.add_argument('--representative-views', default='az045,az225')
    parser.add_argument('--skip-diagnostics', action='store_true')
    values = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    args = parser.parse_args(values)
    for field, choices in (
            ('modes', {mode[0] for mode in MODES}),
            ('views', {view[0] for view in VIEWS}),
            ('representative_views', {view[0] for view in VIEWS})):
        selected = tuple(part.strip() for part in getattr(args, field).split(',') if part.strip())
        if not selected or len(selected) != len(set(selected)) or set(selected) - choices:
            parser.error('--' + field.replace('_', '-') + ' must select unique names from '
                         + ','.join(sorted(choices)))
        setattr(args, field, selected)
    if not 1 <= args.samples <= 4096:
        parser.error('--samples must be between 1 and 4096')
    if not 64 <= args.size <= 1024:
        parser.error('--size must be between 64 and 1024')
    return args


def live_modifier(obj):
    modifier = obj.modifiers.get(MODIFIER)
    if modifier is None or modifier.type != 'NODES' or modifier.node_group is None:
        raise ValueError('Required Geometry Nodes modifier is missing: ' + MODIFIER)
    sockets = interface_sockets(modifier.node_group)
    expected = {'Foliage Mode': 'NodeSocketMenu', 'Debug View': 'NodeSocketMenu',
                'Leaf Color': 'NodeSocketColor', 'Smooth Normal': 'NodeSocketBool',
                'Show Foliage': 'NodeSocketBool'}
    for name, kind in expected.items():
        if name not in sockets or sockets[name].socket_type != kind:
            raise ValueError('Cluster public input is missing or has wrong type: ' + name)
    return modifier


def set_parameters(obj, modifier, **values):
    sockets = interface_sockets(modifier.node_group)
    for name, value in values.items():
        actual = set_modifier_value(modifier, sockets[name], value)
        if isinstance(value, (tuple, list)):
            valid = len(actual) == len(value) and all(
                math.isclose(left, right, rel_tol=1e-6, abs_tol=1e-7)
                for left, right in zip(actual, value))
        else:
            valid = actual == value
        if not valid:
            raise RuntimeError('RNA readback differs for ' + name + ': ' + repr(actual))
    obj.update_tag(refresh={'OBJECT', 'DATA'})


def evaluated_bounds(obj):
    import bpy
    from mathutils import Vector
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    evaluated = obj.evaluated_get(graph)
    corners = [evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box]
    if not corners or not all(math.isfinite(value) for corner in corners for value in corner):
        raise ValueError('Cluster has no finite evaluated bounds')
    low = Vector(tuple(min(point[axis] for point in corners) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in corners) for axis in range(3)))
    if (high - low).length <= 1e-5:
        raise ValueError('Cluster geometry is empty or degenerate')
    return low, high


def aim(obj, point):
    obj.rotation_euler = (point - obj.location).to_track_quat('-Z', 'Y').to_euler()


def direction(azimuth, pitch):
    from mathutils import Vector
    azimuth, pitch = math.radians(azimuth), math.radians(pitch)
    return Vector((math.cos(pitch) * math.cos(azimuth),
                   math.cos(pitch) * math.sin(azimuth), math.sin(pitch)))


def create_object(scene, name, data):
    import bpy
    obj = bpy.data.objects.new(PREFIX + name, data)
    scene.collection.objects.link(obj)
    return obj


def prepare_scene(scene, obj, bounds, samples, size):
    import bpy
    from mathutils import Vector
    # Existing source objects remain available to GN, but are not studio props.
    for other in scene.objects:
        other.hide_render = other != obj
    scene.collection.hide_render = False
    for collection in scene.collection.children_recursive:
        collection.hide_render = False

    def unexclude(layer):
        if obj.name in layer.collection.all_objects:
            layer.exclude = False
            layer.hide_viewport = False
            layer.collection.hide_viewport = False
        for child in layer.children:
            unexclude(child)
    unexclude(bpy.context.view_layer.layer_collection)
    obj.hide_viewport = False
    obj.hide_set(False)
    for modifier in obj.modifiers:
        if modifier.type == 'NODES':
            modifier.show_viewport = True
            modifier.show_render = True
    scene.render.engine = 'BLENDER_EEVEE'
    if not hasattr(scene, 'eevee') or not hasattr(scene.eevee, 'taa_render_samples'):
        raise RuntimeError('This Eevee build does not expose render sample control')
    scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, 'use_shadows'):
        scene.eevee.use_shadows = True
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 20
    scene.render.image_settings.color_management = 'FOLLOW_SCENE'
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.use_stamp = False
    scene.render.use_border = False
    scene.render.use_freestyle = False
    scene.render.use_simplify = False
    scene.view_settings.view_transform = 'Standard'
    try:
        scene.view_settings.look = 'None'
    except (TypeError, ValueError):
        pass
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    world = bpy.data.worlds.new(PREFIX + 'World')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.19, .19, .19, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .55
    scene.world = world
    low, high = bounds
    center = (low + high) * .5
    extent = (high - low).length
    lights = []
    for name, offset, energy, light_size in (
            ('Key', (-.8, -1.0, 1.4), 28.0, 1.0),
            ('Fill', (1.0, -.2, .6), 10.0, 1.2),
            ('Rim', (.2, 1.0, 1.1), 18.0, .8)):
        data = bpy.data.lights.new(PREFIX + name, 'AREA')
        data.energy = energy * extent * extent
        data.shape = 'DISK'
        data.size = extent * light_size
        data.color = (1.0, 1.0, 1.0)
        data.use_shadow = True
        light = create_object(scene, name, data)
        light.location = center + Vector(offset) * extent
        aim(light, center)
        lights.append({'name': light.name, 'type': data.type,
                       'location': list(light.location), 'rotation_euler': list(light.rotation_euler),
                       'energy': data.energy, 'size': data.size, 'color': list(data.color),
                       'use_shadow': data.use_shadow})
    data = bpy.data.cameras.new(PREFIX + 'Camera')
    data.type = 'ORTHO'
    data.clip_start = max(.0001, extent * .001)
    data.clip_end = max(100.0, extent * 10.0)
    camera = create_object(scene, 'Camera', data)
    scene.camera = camera
    # One scale accommodates every selected angle and all five mode bounds.
    maximum_span = 0.0
    for _, azimuth, pitch in VIEWS:
        camera.location = center + direction(azimuth, pitch) * extent * 3.0
        aim(camera, center)
        inverse = camera.rotation_euler.to_matrix().transposed()
        projected = [inverse @ (Vector(corner) - center)
                     for corner in product(*zip(low, high))]
        maximum_span = max(maximum_span,
            max(point.x for point in projected) - min(point.x for point in projected),
            max(point.y for point in projected) - min(point.y for point in projected))
    data.ortho_scale = maximum_span * 1.16
    return camera, {'center': list(center), 'bounds': [list(low), list(high)],
                    'distance': extent * 3.0, 'ortho_scale': data.ortho_scale,
                    'framing_margin': 1.16, 'world_color': [.19, .19, .19, 1],
                    'world_strength': .55, 'ground': None, 'lights': lights,
                    'fixed_across_modes': True,
                    'direction_convention': 'Camera +X at azimuth 0; +Y at 90; pitch above XY'}


def camera_view(camera, studio, view, debug='shaded'):
    from mathutils import Vector
    name, azimuth, pitch = view
    frame = studio['carrier_frame'] if debug == 'carrier' else studio['source_frame']
    center = Vector(frame['center'])
    camera.location = center + direction(azimuth, pitch) * frame['distance']
    aim(camera, center)
    camera.data.ortho_scale = frame['ortho_scale']
    return {'name': name, 'azimuth_degrees': azimuth, 'pitch_degrees': pitch,
            'type': camera.data.type, 'location': list(camera.location),
            'rotation_euler': list(camera.rotation_euler),
            'ortho_scale': camera.data.ortho_scale,
            'clip_start': camera.data.clip_start, 'clip_end': camera.data.clip_end,
            'framing': 'all-carrier bounds' if debug == 'carrier' else 'detailed-source bounds'}


def source_frame(obj, bounds):
    """Fit actual detailed vertices, avoiding empty corners of its tilted AABB."""
    import bpy
    from mathutils import Vector
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        points = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()
    if not points:
        raise ValueError('Detailed source has no realized vertices for close framing')
    low, high = bounds
    center = (low + high) * .5
    span = 0.0
    for _, azimuth, pitch in VIEWS:
        rotation = (-direction(azimuth, pitch)).to_track_quat('-Z', 'Y').to_matrix().transposed()
        projected = [rotation @ (point - center) for point in points]
        # Center stays at the same source origin; fit both positive and negative
        # extrema, including an asymmetric distribution around that center.
        span = max(span, *(abs(point.x) * 2 for point in projected),
                   *(abs(point.y) * 2 for point in projected))
    return {'center': list(center), 'bounds': [list(low), list(high)],
            'distance': (high - low).length * 3.0, 'ortho_scale': span * 1.12,
            'framing_margin': 1.12, 'method': 'Detailed vertices projected over all ten directions',
            'vertex_count': len(points)}


def render_settings(scene, samples):
    return {'engine': scene.render.engine, 'samples': samples,
            'resolution': [scene.render.resolution_x, scene.render.resolution_y],
            'resolution_percentage': scene.render.resolution_percentage,
            'format': scene.render.image_settings.file_format,
            'color_mode': scene.render.image_settings.color_mode,
            'color_depth': scene.render.image_settings.color_depth,
            'film_transparent': scene.render.film_transparent,
            'view_transform': scene.view_settings.view_transform,
            'look': scene.view_settings.look, 'exposure': scene.view_settings.exposure,
            'gamma': scene.view_settings.gamma,
            'compositing': scene.render.use_compositing,
            'sequencer': scene.render.use_sequencer}


def read_png_rgb(path):
    """Decode our non-interlaced 8-bit render PNGs without color conversion."""
    payload = Path(path).read_bytes()
    if not payload.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Invalid PNG signature: ' + str(path))
    position, compressed, header = 8, bytearray(), None
    while position < len(payload):
        size = struct.unpack_from('>I', payload, position)[0]
        kind = payload[position + 4:position + 8]
        chunk = payload[position + 8:position + 8 + size]
        if len(chunk) != size or position + 12 + size > len(payload):
            raise ValueError('Truncated PNG chunk: ' + str(path))
        checksum = struct.unpack_from('>I', payload, position + 8 + size)[0]
        if binascii.crc32(kind + chunk) & 0xffffffff != checksum:
            raise ValueError('PNG checksum mismatch: ' + str(path))
        if kind == b'IHDR':
            header = struct.unpack('>IIBBBBB', chunk)
        elif kind == b'IDAT':
            compressed.extend(chunk)
        position += size + 12
        if kind == b'IEND':
            break
    if header is None:
        raise ValueError('PNG header is missing: ' + str(path))
    width, height, depth, color, compression, filtering, interlace = header
    if depth != 8 or color not in (2, 6) or any((compression, filtering, interlace)):
        raise ValueError('Contact sheets require non-interlaced RGB/RGBA 8-bit PNGs')
    channels = 3 if color == 2 else 4
    stride = width * channels
    raw = zlib.decompress(compressed)
    if len(raw) != height * (stride + 1):
        raise ValueError('Unexpected PNG raster length: ' + str(path))
    result, previous = bytearray(width * height * 3), bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        filter_type = raw[start]
        row = bytearray(raw[start + 1:start + 1 + stride])
        if filter_type not in range(5):
            raise ValueError('Invalid PNG scanline filter')
        if filter_type:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                above = previous[x]
                upper_left = previous[x - channels] if x >= channels else 0
                if filter_type == 1:
                    predictor = left
                elif filter_type == 2:
                    predictor = above
                elif filter_type == 3:
                    predictor = (left + above) // 2
                else:
                    estimate = left + above - upper_left
                    distances = (abs(estimate - left), abs(estimate - above), abs(estimate - upper_left))
                    predictor = (left if distances[0] <= distances[1] and distances[0] <= distances[2]
                                 else above if distances[1] <= distances[2] else upper_left)
                row[x] = (row[x] + predictor) & 255
        target = y * width * 3
        if channels == 3:
            result[target:target + width * 3] = row
        else:
            for x in range(width):
                result[target + x * 3:target + x * 3 + 3] = row[x * 4:x * 4 + 3]
        previous = row
    return width, height, result


def write_png_rgb(path, width, height, pixels):
    """Encode display RGB bytes; contact sheets do not reapply a view transform."""
    def chunk(kind, value):
        return (struct.pack('>I', len(value)) + kind + value
                + struct.pack('>I', binascii.crc32(kind + value) & 0xffffffff))
    if len(pixels) != width * height * 3:
        raise ValueError('Contact sheet raster length differs from its dimensions')
    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)
        scanlines.extend(pixels[y * width * 3:(y + 1) * width * 3])
    data = (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'sRGB', b'\x00')
            + chunk(b'IDAT', zlib.compress(scanlines, 6)) + chunk(b'IEND', b''))
    with Path(path).open('xb') as stream:
        stream.write(data)


def contact_sheet(path, rows, columns, cells, size):
    """Cells are keyed by (mode key, column key); missing cells remain gray."""
    gutter = 4
    width = len(columns) * size + (len(columns) + 1) * gutter
    height = len(rows) * size + (len(rows) + 1) * gutter
    pixels = bytearray([42]) * (width * height * 3)
    grid = []
    for row_index, mode in enumerate(rows):
        for column_index, column in enumerate(columns):
            image = cells.get((mode[0], column['key']))
            if image is None:
                raise ValueError('Contact sheet is missing a cell: ' + mode[0] + '/' + column['key'])
            source_width, source_height, source = read_png_rgb(image)
            if (source_width, source_height) != (size, size):
                raise ValueError('Contact sheet image size differs: ' + str(image))
            x, y = gutter + column_index * (size + gutter), gutter + row_index * (size + gutter)
            for offset in range(size):
                destination = ((y + offset) * width + x) * 3
                pixels[destination:destination + size * 3] = source[offset * size * 3:(offset + 1) * size * 3]
            grid.append({'row': row_index, 'column': column_index, 'mode': mode[1],
                         'column_key': column['key'], 'image': str(image.name),
                         'pixel_rectangle_xywh': [x, y, size, size]})
    write_png_rgb(path, width, height, pixels)
    return {'image': file_record(path), 'dimensions': [width, height],
            'rows': [{'index': index, 'mode': mode[1], 'menu_value': mode[1], 'menu_index': mode[2]}
                     for index, mode in enumerate(rows)],
            'columns': [dict(column, index=index) for index, column in enumerate(columns)],
            'cells': grid, 'gutter_pixels': gutter,
            'pixel_operation': 'Lossless byte copy from the rendered PNGs; no color transform',
            'visual_status': 'pending_observation'}


def main():
    import bpy
    from mathutils import Vector
    args = arguments()
    if not bpy.app.background:
        raise RuntimeError('Cluster preview requires a fresh background Blender process')
    if not {'--factory-startup', '--disable-autoexec'} <= set(sys.argv):
        raise RuntimeError('Invoke Blender with --factory-startup --disable-autoexec')
    if not bpy.data.filepath:
        raise ValueError('Open the saved cluster candidate before running this script')
    scene = bpy.data.scenes.get(SCENE)
    obj = scene.objects.get(OBJECT) if scene is not None else None
    if scene is None or obj is None:
        raise ValueError('Required single-twig cluster scene/object is missing')
    modifier = live_modifier(obj)
    source = Path(bpy.data.filepath).resolve()
    before = file_record(source)
    directory = resolve_project_path(args.output_dir, ROOT)
    if directory == PREVIEW_ROOT or not directory.is_relative_to(PREVIEW_ROOT):
        raise ValueError('Output must be a new directory under Data/261018-PCG-Plants/previews')
    if directory.suffix.lower() == '.blend':
        raise ValueError('Preview output must be a directory, not a .blend path')
    if directory.exists():
        raise FileExistsError('Preview output directory must be new: ' + str(directory))
    modes = tuple(mode for mode in MODES if mode[0] in args.modes)
    views_by_name = {view[0]: view for view in VIEWS}
    views = tuple(views_by_name[name] for name in args.views)
    representative = tuple(views_by_name[name] for name in args.representative_views)
    original = parameter_inventory(modifier)
    leaf_color = original['Leaf Color']['value']
    if not isinstance(leaf_color, (list, tuple)) or len(leaf_color) != 4:
        raise ValueError('Saved Leaf Color is not an RGBA value')
    if bpy.context.window is None:
        raise RuntimeError('Background process has no scene context window')
    bpy.context.window.scene = scene
    directory.mkdir(parents=True, exist_ok=False)
    images, sheets, bounds_by_mode = [], [], {}
    try:
        # Every mode contributes to common framing, even in a subset preview.
        obj.hide_viewport = False
        obj.hide_set(False)
        modifier.show_viewport = modifier.show_render = True
        for mode in MODES:
            set_parameters(obj, modifier, **{'Foliage Mode': mode[1], 'Debug View': 'Shaded',
                'Smooth Normal': True, 'Show Foliage': True, 'Leaf Color': leaf_color})
            bounds_by_mode[mode[0]] = evaluated_bounds(obj)
            if mode[0] == 'detailed':
                detailed_frame = source_frame(obj, bounds_by_mode[mode[0]])
        low = Vector(tuple(min(bounds[0][axis] for bounds in bounds_by_mode.values()) for axis in range(3)))
        high = Vector(tuple(max(bounds[1][axis] for bounds in bounds_by_mode.values()) for axis in range(3)))
        camera, studio = prepare_scene(scene, obj, (low, high), args.samples, args.size)
        studio['carrier_frame'] = {key: studio[key] for key in
            ('center', 'bounds', 'distance', 'ortho_scale', 'framing_margin')}
        studio['source_frame'] = detailed_frame
        studio['framing_contract'] = ('Shaded, Silhouette and Normals share the detailed-source '
            'frame across every mode. Carrier alone uses a second, common all-carrier '
            'frame so its larger unmasked shell is visible without clipping.')
        settings = render_settings(scene, args.samples)
        cells = {}

        def render(mode, view, debug='shaded', smooth=True):
            set_parameters(obj, modifier, **{'Foliage Mode': mode[1], 'Debug View': DEBUG[debug][0],
                'Smooth Normal': smooth, 'Show Foliage': True, 'Leaf Color': leaf_color})
            bpy.context.view_layer.update()
            camera_record = camera_view(camera, studio, view, debug)
            label = '%s__%s__%s__smooth-%s' % (mode[0], debug, view[0], 'on' if smooth else 'off')
            path = directory / (label + '.png')
            if path.exists():
                raise FileExistsError(path)
            scene.render.filepath = str(path)
            actual = parameter_inventory(modifier)
            bpy.ops.render.render(write_still=True, scene=scene.name)
            images.append({'label': label, 'image': file_record(path), 'mode': mode[1],
                           'mode_menu_value': mode[1], 'mode_menu_index': mode[2],
                           'debug_view': DEBUG[debug][0],
                           'smooth_normal': smooth, 'parameters': actual,
                           'camera': camera_record, 'render': settings,
                           'visual_status': 'pending_observation'})
            cells[(mode[0], debug, view[0], smooth)] = path
            print('__PCGC_PREVIEW__ ' + label, flush=True)

        for mode in modes:
            for view in views:
                render(mode, view)
        shaded_columns = [{'key': view[0], 'view': view[0], 'debug_view': 'Shaded',
                           'smooth_normal': True, 'azimuth_degrees': view[1],
                           'pitch_degrees': view[2]} for view in views]
        sheets.append(contact_sheet(directory / 'sheet-shaded.png', modes, shaded_columns,
            {(mode[0], view[0]): cells[(mode[0], 'shaded', view[0], True)]
             for mode in modes for view in views}, args.size))
        if not args.skip_diagnostics:
            columns = []
            diagnostic_cells = {}
            for mode in modes:
                for view in representative:
                    if (mode[0], 'shaded', view[0], True) not in cells:
                        render(mode, view)
                    render(mode, view, smooth=False)
                    for debug in ('silhouette', 'normals', 'carrier'):
                        render(mode, view, debug)
            for view in representative:
                for debug, smooth in (('shaded', True), ('shaded', False),
                                      ('silhouette', True), ('normals', True), ('carrier', True)):
                    key = '%s__%s__smooth-%s' % (view[0], debug, 'on' if smooth else 'off')
                    columns.append({'key': key, 'view': view[0], 'debug_view': DEBUG[debug][0],
                                    'smooth_normal': smooth, 'azimuth_degrees': view[1],
                                    'pitch_degrees': view[2]})
                    for mode in modes:
                        diagnostic_cells[(mode[0], key)] = cells[(mode[0], debug, view[0], smooth)]
            sheets.append(contact_sheet(directory / 'sheet-diagnostics.png', modes, columns,
                                        diagnostic_cells, args.size))
    finally:
        after = file_record(source)
        if after != before:
            raise RuntimeError('Candidate bytes changed during the read-only cluster preview')
    write_json(directory / 'views.json', {
        'schema': 'pcgc.single-twig-preview/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'candidate_before': before, 'candidate_after': after,
        'candidate_unchanged': True, 'saved_blend': False,
        'renderer': file_record(__file__),
        'rna_helper': file_record(SCRIPTS / 'pcg/core/rna.py'),
        'scene': scene.name, 'object': obj.name, 'modifier': modifier.name,
        'node_group': modifier.node_group.name, 'frame': scene.frame_current,
        'object_transform': {'location': list(obj.location), 'rotation_euler': list(obj.rotation_euler),
                             'scale': list(obj.scale)},
        'blender': {'version': bpy.app.version_string,
                    'build_hash': bpy.app.build_hash.decode('utf-8', errors='replace'),
                    'background': bpy.app.background, 'factory_startup': True,
                    'autoexec_disabled': True},
        'saved_parameters': original, 'leaf_color_linear_rgba': list(leaf_color),
        'leaf_color_source': 'Saved modifier Leaf Color, unchanged for the preview',
        'mode_menu': [{'key': mode[0], 'label': mode[1], 'value': mode[1], 'index': mode[2]}
                      for mode in MODES],
        'debug_menu': [{'key': key, 'label': value[0], 'value': value[0], 'index': value[1]}
                       for key, value in DEBUG.items()],
        'requested_modes': list(args.modes), 'requested_views': list(args.views),
        'diagnostics': not args.skip_diagnostics,
        'representative_views': list(args.representative_views),
        'bounds_by_mode': {key: [list(value[0]), list(value[1])] for key, value in bounds_by_mode.items()},
        'studio': studio, 'render': settings, 'images': images, 'contact_sheets': sheets,
        'visual_status': 'pending_observation',
        'scope': 'One terminal oak twig module. All modes use identical source framing, light, '
                 'base leaf color and render settings. Images require human observation; '
                 'Carrier debug uses its separately documented all-shell framing. '
                 'this report certifies no whole-tree budget, GPU speed, or species quality.'})
    print('__PCGC_PREVIEW_COMPLETE__ ' + str(directory), flush=True)


if __name__ == '__main__':
    main()
