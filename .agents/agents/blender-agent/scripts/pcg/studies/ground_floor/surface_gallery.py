"""Display the existing dual-seed holders; close-ups retain metre units."""
import math

from pcg.core.scene import union_bounds
from pcg.studies.ground_floor.build import setup_scene
from pcg.studies.ground_floor.seed_gallery import _frame, _display, _label


UPPER_Z = {'BR-H': 3.75, 'EA-H': 2.65, 'BR-A': 3.8,
           'EA-A': 3.6, 'BR-T': 5.4, 'EA-T': 9.0}


def label(record, scale):
    return (f"{record['family']} | base {record['base_mode']} | surface {record['variant']}"
            f" | display x{scale:.3f}\n"
            f"Structure {record['structure_seed']} / Surface {record['surface_seed']}"
            f" | {record['title']}")


def tag(obj, record, scale):
    obj['b3_surface_family'] = record['family']
    obj['b3_base_mode'] = record['base_mode']
    obj['b3_surface_variant'] = record['variant']
    obj['b3_structure_seed'] = record['structure_seed']
    obj['b3_surface_seed'] = record['surface_seed']
    obj['display_scale'] = scale


def create_surface_family_scene(records):
    family = records[0]['family']
    if len(records) != 3 or {r['family'] for r in records} != {family}:
        raise ValueError('Surface comparison requires three holders of one family')
    scene = setup_scene('B3_'+family.replace('-', '_')+'_Surface', records)
    scene['display_units'] = 'metres; actual first-storey geometry, upper tower cropped by camera'
    scene['b3_surface_gallery'] = 'pcg.batch3-surface-family/v1'
    scene.render.resolution_x, scene.render.resolution_y = 3600, 500
    scene.render.resolution_percentage = 100
    placements = []
    for record in records:
        display = _display(scene, record['id'])
        tag(display, record, 1.0)
        caption = _label(scene, record['id'])
        caption.data.body = label(record, 1.0)
        caption.data.size = .27 if family.endswith('H') else .34
        caption.rotation_euler = (math.pi/2, 0, 0)
        bounds = record['bounds']
        placements.append([[bounds[a][k]+display.location[k] for k in range(3)]
                           for a in range(2)])
        placements[-1][1][2] = UPPER_Z[family]+.3
        placements[-1][1][1] = min(placements[-1][1][1], bounds[0][1]+6.0)
        placements.append([[caption.location.x, caption.location.y, -.1],
                           [caption.location.x+20, caption.location.y, 1.0]])
    _frame(scene, union_bounds(placements), (.045, -1.8, .34), padding=1.07)
    return scene


def create_surface_gallery(records):
    scene = setup_scene('B3_Surface_Overview', records)
    scene['b3_surface_gallery'] = 'pcg.batch3-surface-overview/v1'
    scene['display_units'] = 'metres; uniformly scaled tower displays, see labels'
    scene.render.resolution_x, scene.render.resolution_y = 3000, 2200
    scene.render.resolution_percentage = 100
    rows = {'H': 0, 'A': 54, 'T': 108}
    columns = {'BR': (0, 32, 64), 'EA': (108, 140, 172)}
    placements = []
    for record in records:
        bounds = record['bounds']
        scale = min(1.0, 24/(bounds[1][2]-bounds[0][2]))
        x = columns[record['style']][record['variant']]
        y = rows[record['family'].split('-')[1]]
        display = _display(scene, record['id'])
        display.location = (x-(bounds[0][0]+bounds[1][0])*scale/2,
                            y-(bounds[0][1]+bounds[1][1])*scale/2, -bounds[0][2]*scale)
        display.scale = (scale,)*3
        tag(display, record, scale)
        placed = [[bounds[a][k]*scale+display.location[k] for k in range(3)] for a in range(2)]
        placements.append(placed)
        caption = _label(scene, record['id'])
        caption.data.body = label(record, scale)
        caption.data.size = .58
        caption.location = (x-12, placed[0][1]-3.2, .08)
        caption.rotation_euler = (math.pi/2, 0, 0)
        placements.append([[x-12, placed[0][1]-3.4, 0], [x+18, placed[0][1]-3.2, 2]])
    bounds = union_bounds(placements)
    low, high = bounds
    floor = scene.objects[scene.name+'.DisplayFloor']
    for vertex, co in zip(floor.data.vertices, (
            (low[0]-12, low[1]-12, -1.35), (high[0]+12, low[1]-12, -1.35),
            (high[0]+12, high[1]+12, -1.35), (low[0]-12, high[1]+12, -1.35))):
        vertex.co = co
    floor.data.update()
    _frame(scene, bounds, (.22, -1.6, 2.35))
    return scene
