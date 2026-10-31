"""Present existing seeded holders without duplicating geometry or node groups.

The overview is a labelled display layout: its tower instances are uniformly
scaled within each family.  The separate family scenes retain metre units and
unit instance scale.  This module never saves a file or selects a default scene.
"""
from itertools import product
import math

from pcg.core.scene import aim_camera, union_bounds
from pcg.studies.ground_floor.build import setup_scene, text


_ROWS = {'H': (0.0, 'HOUSES'), 'A': (54.0, 'APARTMENTS'),
         'T': (108.0, 'TOWERS')}
_COLUMNS = {'BR': (0.0, 32.0, 64.0), 'EA': (108.0, 140.0, 172.0)}


def _records(records):
    """Validate display identities before setup_scene creates any datablocks."""
    result = list(records)
    if not result:
        raise ValueError('Seed gallery requires at least one existing holder')
    seen_ids, seen_states = set(), set()
    for record in result:
        identity, family = record['id'], record['family']
        style, category = family.split('-')
        if style not in _COLUMNS or category not in _ROWS or record['style'] != style:
            raise ValueError('Unsupported seeded family: '+str(family))
        if record['mode'] not in (0, 1, 2) or not isinstance(record['seed'], int):
            raise ValueError('Seed gallery requires integer seed and resolved mode 0..2')
        union_bounds([record['bounds']])
        if record['bounds'][1][2] <= record['bounds'][0][2]:
            raise ValueError('Seeded holder requires positive height')
        state = (family, record['mode'])
        if identity in seen_ids or state in seen_states:
            raise ValueError('Seed gallery holder identities and family modes must be unique')
        seen_ids.add(identity)
        seen_states.add(state)
    return sorted(result, key=lambda r: (
        _ROWS[r['family'].split('-')[1]][0], r['style'], r['mode']))


def _new_scene(name, records):
    import bpy
    if name in bpy.data.scenes:
        raise ValueError('Seed gallery scene already exists: '+name)
    missing = [r['id'] for r in records if r['id'] not in bpy.data.collections]
    if missing:
        raise ValueError('Missing existing seeded holder collections: '+repr(missing))
    return setup_scene(name, records)


def _display(scene, identity):
    return next(obj for obj in scene.objects if obj.get('b3_display_id') == identity)


def _label(scene, identity):
    return next(obj for obj in scene.objects
                if obj.type == 'FONT' and obj.name.startswith(identity+'.Label'))


def _label_body(record, scale):
    return (f"{record['family']} | S {record['seed']} | state {record['mode']}"
            f" | display x{scale:.3f}\n{record['title']}")


def _tag(display, record, scale):
    display['b3_seeded_family'] = record['family']
    display['b3_structure_seed'] = record['seed']
    display['b3_base_mode'] = record['mode']
    display['display_scale'] = scale


def _frame(scene, bounds, direction, padding=1.12):
    from mathutils import Vector
    center = Vector([(a+b)/2 for a, b in zip(*bounds)])
    span = max(b-a for a, b in zip(*bounds))
    camera = scene.camera
    camera.location = center+Vector(direction).normalized()*span*3
    aim_camera(camera, center)
    inverse = camera.rotation_euler.to_matrix().transposed()
    projected = [inverse@(Vector(point)-center) for point in product(*zip(*bounds))]
    aspect = scene.render.resolution_x/scene.render.resolution_y
    camera.data.ortho_scale = max(
        max(p.x for p in projected)-min(p.x for p in projected),
        (max(p.y for p in projected)-min(p.y for p in projected))*aspect)*padding
    camera.data.clip_end = max(5000, span*12)


def create_seed_gallery(records):
    """Create B3_Seeded_Overview from one representative seed per resolved mode.

    Accept all eighteen records or a subset.  Families share a display scale
    computed from their largest supplied height; columns always reflect the
    resolved mode, so a partial scope does not reshuffle the remaining cases.
    """
    records = _records(records)
    scene = _new_scene('B3_Seeded_Overview', records)
    scene['b3_seeded_gallery'] = 'pcg.batch3-seeded-gallery/v1'
    scene['display_units'] = 'metres; each family uses its labelled display scale'
    scene.render.resolution_x = 3000
    scene.render.resolution_y = 2200
    scene.render.resolution_percentage = 100
    scales = {}
    for record in records:
        height = record['bounds'][1][2]-record['bounds'][0][2]
        scales[record['family']] = min(scales.get(record['family'], 1.0), 24.0/height)
    placements = []
    for record in records:
        family, bounds = record['family'], record['bounds']
        style, category = family.split('-')
        scale = scales[family]
        column = _COLUMNS[style][record['mode']]
        row = _ROWS[category][0]
        location = (column-(bounds[0][0]+bounds[1][0])*scale/2,
                    row-(bounds[0][1]+bounds[1][1])*scale/2,
                    -bounds[0][2]*scale)
        display = _display(scene, record['id'])
        display.location = location
        display.scale = (scale,)*3
        _tag(display, record, scale)
        placed = [[bounds[a][k]*scale+location[k] for k in range(3)] for a in range(2)]
        placements.append(placed)
        label = _label(scene, record['id'])
        label.data.body = _label_body(record, scale)
        label.data.size = .66
        label.data.space_line = 1.15
        label.location = (column-12.0, placed[0][1]-3.2, .08)
        label['b3_label_for'] = record['id']
        # Labels face the camera from negative Y, like the shared study labels.
        label.rotation_euler = (math.pi/2, 0, 0)
        placements.append([[column-12.0, placed[0][1]-3.4, 0],
                           [column+18.0, placed[0][1]-3.2, 2.0]])
    for category, (row, title) in _ROWS.items():
        for style, columns in _COLUMNS.items():
            if not any(r['family'] == style+'-'+category for r in records):
                continue
            name = f'B3_Seeded_Overview.{style}_{category}.Heading'
            heading = text(scene, name, f'{title} / {style}',
                           (columns[0]-12.0, row-18.5, .08), 1.12)
            heading['display_only'] = True
            placements.append([[columns[0]-12.0, row-18.5, 0],
                               [columns[0]+30.0, row-18.0, 2.0]])
    bounds = union_bounds(placements)
    floor = scene.objects.get(scene.name+'.DisplayFloor')
    low, high = bounds
    margin = 12.0
    for vertex, point in zip(floor.data.vertices, (
            (low[0]-margin, low[1]-margin, -1.35),
            (high[0]+margin, low[1]-margin, -1.35),
            (high[0]+margin, high[1]+margin, -1.35),
            (low[0]-margin, high[1]+margin, -1.35))):
        vertex.co = point
    floor.data.update()
    _frame(scene, bounds, (.22, -1.6, 2.35))
    return scene


def create_seed_family_scene(records):
    """Create a single family's seed comparison at true metre scale."""
    records = _records(records)
    families = {record['family'] for record in records}
    if len(families) != 1:
        raise ValueError('A seeded family scene accepts only one family')
    family = next(iter(families))
    scene = _new_scene('B3_'+family.replace('-', '_')+'_Seeded', records)
    scene['b3_seeded_gallery'] = 'pcg.batch3-seeded-family/v1'
    scene['display_units'] = 'metres; instance scale 1'
    scene.render.resolution_x = 2400
    scene.render.resolution_y = 1600
    scene.render.resolution_percentage = 100
    placements = []
    for record in records:
        display = _display(scene, record['id'])
        _tag(display, record, 1.0)
        label = _label(scene, record['id'])
        label.data.body = _label_body(record, 1.0)
        label['b3_label_for'] = record['id']
        bounds = record['bounds']
        placements.append([[bounds[a][k]+display.location[k] for k in range(3)]
                           for a in range(2)])
        placements.append([[label.location.x, label.location.y, 0],
                           [label.location.x+24, label.location.y, 3]])
    _frame(scene, union_bounds(placements), (.55, -1.8, .9))
    return scene
