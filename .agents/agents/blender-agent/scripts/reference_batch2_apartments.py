"""Second-batch original apartment studies; importing does not mutate a scene.

Street fronts face -Y.  Geometry uses metres and explicit exterior openings;
the documented real examples supply relationships, not copied plans or meshes.
No scene load/save, material creation, operators, or interior furnishing here.
"""

import json
import math

from building_detail_assets import MeshBuilder, railing
from reference_ea_houses import Study, _shell, _window, _frames, _facebox


BR_SOURCES = [
    {"url": "https://historicengland.org.uk/listing/the-list/list-entry/1292286",
     "title": "Historic England: Westminster Palace Gardens, Artillery Row",
     "features": ["red-brick mansion apartment block around a central courtyard",
                  "central carriage archway connects street to courtyard",
                  "stone and terracotta dressings with slate roof"]},
    {"url": "https://historicengland.org.uk/listing/the-list/list-entry/1246619",
     "title": "Historic England: Peabody Estate, Glamis Place west block",
     "features": ["rectangular courtyard organisation", "sash windows and sill bands",
                  "hipped slate roof and tall brick stacks", "rear stairwell role"]},
    {"url": "https://www.peabodygroup.org.uk/about-us/our-history/our-estate-history/clerkenwell/",
     "title": "Peabody: Clerkenwell estate history",
     "features": ["eight original blocks arranged around a central courtyard"]},
    {"url": "https://www.peabodygroup.org.uk/about-us/our-history/our-estate-history/rosendale-road/",
     "title": "Peabody: Rosendale Road estate history",
     "features": ["ordinary apartment blocks", "red brick rather than earlier yellow brick"]},
]

EA_SOURCES = [
    {"url": "https://www.ur-net.go.jp/lab/kiho162/162-06.pdf",
     "title": "UR: Housing Construction for 60 Years (Research Report 162, 2016)",
     "features": ["repeated apartment units", "single-loaded common-corridor typology",
                  "distinct balcony and access facades"]},
    {"url": "https://akabanemuseum.ur-net.go.jp/museumguide/",
     "title": "UR Town and Life Museum: Lab 41 slab apartment block",
     "features": ["ordinary five-storey slab type", "south-facing balcony role"]},
    {"url": "https://www.keyoperation.com/en/archives/projects/fudomae-voids/",
     "title": "Key Operation: Fudomae Voids, Tokyo (2020)",
     "features": ["open corridors and stairs access all floors",
                  "daylight voids require a real outdoor path"]},
]


def _result(study, metadata):
    metadata["scope"] = "Original exterior feature study; fixed composition; no interior floors or furniture; not an exact replica or a PCG release"
    metadata["dimension_basis"] = "All model dimensions are original metre-scale estimates, not surveyed source dimensions"
    study.root["reference_metadata"] = json.dumps(metadata, ensure_ascii=False)
    study.root["study_batch"] = "261011-PCG-References"
    return {"root": study.root, "objects": study.objects, "metadata": metadata}


def _arch_passage(study, halfwidth=1.7, spring=2.35, rise=1.15):
    """A real vaulted passage: no pane or wall is emitted across its opening."""
    m = study.mesh()
    count = 20
    # Curve travels left to right.  Top corners close the spandrel solid above it.
    cross = [(-halfwidth * math.cos(i * math.pi / count),
              spring + rise * math.sin(i * math.pi / count)) for i in range(count + 1)]
    cross += [(halfwidth, 3.6), (-halfwidth, 3.6)]
    vertices = [(x, y, z) for y in (-12, -5) for x, z in cross]
    n = len(cross)
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
    m.polyhedron(vertices, faces, 0)
    study.finish(m, "vaulted_through_passage_spandrel", "attachment", weld=True)
    trim = study.mesh()
    for y in (-12.1, -4.9):
        for i in range(16):
            a, b = i * math.pi / 16, (i + 1) * math.pi / 16
            outline = [(-halfwidth * math.cos(t), spring + rise * math.sin(t)) for t in (a, b)]
            outline += [(-(halfwidth + .20) * math.cos(t), spring + (rise + .20) * math.sin(t))
                        for t in (b, a)]
            verts = [(x, yy, z) for yy in (y - .11, y + .11) for x, z in outline]
            # The XZ arch outline and Y extrusion have the opposite handedness
            # to MeshBuilder.box's XY outline and Z extrusion.
            faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
                     (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            trim.polyhedron(verts, [tuple(reversed(face)) for face in faces], 2)
        for x in (-halfwidth - .10, halfwidth + .10):
            trim.box((x, y, spring / 2), (.20, .24, spring), 2)
    study.finish(trim, "passage_stone_arch_and_jambs")


def _ring_roof(study):
    """One closed four-wing roof annulus; its middle remains genuinely open."""
    def loop(x, y, z):
        return [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    loops = [loop(14.32, 12.32, 12.85), loop(10.5, 8.5, 15.10),
             loop(6.72, 4.72, 12.98), loop(14.32, 12.32, 12.74),
             loop(6.72, 4.72, 12.74)]
    verts = sum(loops, [])
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces += [(i, j, j + 4, i + 4), (i + 4, j + 4, j + 8, i + 8),
                  (i + 12, i + 16, j + 16, j + 12), (i + 12, j + 12, j, i),
                  (i + 8, j + 8, j + 16, i + 16)]
    roof = study.finish(study.mesh().polyhedron(verts, faces, 1), "joined_four_wing_slate_roof", weld=True)
    roof["continuous_annular_roof"] = True
    detail = study.mesh()
    for i in range(4):
        j = (i + 1) % 4
        detail.beam(loops[1][i], loops[1][j], .13, 1)
        detail.beam(loops[0][i], loops[1][i], .10, 1)
        detail.beam(loops[1][i], loops[2][i], .10, 1)
        for ring in (loops[0], loops[2]):
            a, b = ring[i], ring[j]
            detail.beam((a[0], a[1], a[2] - .07), (b[0], b[1], b[2] - .07), .12, 4)
    # A handful of continuous tile courses make the roof legible without texture.
    for ends in ((loops[0], loops[1]), (loops[1], loops[2])):
        for row in range(1, 7):
            t = row / 7
            ring = [tuple(a[k] + (b[k] - a[k]) * t + (.027 if k == 2 else 0)
                          for k in range(3)) for a, b in zip(*ends)]
            for i in range(4):
                detail.beam(ring[i], ring[(i + 1) % 4], .035, 1)
    study.finish(detail, "slate_courses_ridges_and_gutters")


def _sash_details(study, windows):
    """Street sash frames have glazing bars and lintels; court service bays simplify."""
    m = study.mesh()
    for w in windows:
        axis, plane, sign = w["axis"], w["plane"], w["sign"]
        low, high, bottom, top = w["low"], w["high"], w["bottom"], w["top"]
        u, z = (low + high) / 2, (bottom + top) / 2
        width, height = high - low, top - bottom
        street = abs(plane) in (12, 14)
        for edge in (low, high):
            _facebox(m, axis, plane, sign, edge, z, .095, height + .12, .12, 2)
        for edge in (bottom, top):
            _facebox(m, axis, plane, sign, u, edge, width + .12, .095, .13, 2)
        if w["kind"] == "door":
            _facebox(m, axis, plane, sign, high - .13, bottom + .95, .05, .20, .15, 4)
            continue
        _facebox(m, axis, plane, sign, u, z, width, .07, .09, 2)
        _facebox(m, axis, plane, sign, u, z, .045, height, .075, 2)
        if street:
            _facebox(m, axis, plane, sign, u, top + .17, width + .38, .21, .19, 2)
            _facebox(m, axis, plane, sign, u, bottom - .10, width + .35, .14, .26, 2)
            # Brick relieving arch above the stone lintel is a different host role.
            for du in (-width / 2 - .06, width / 2 + .06):
                _facebox(m, axis, plane, sign, u + du, top + .35, .18, .22, .12, 8)
    study.finish(m, "street_sashes_and_court_service_frames")


def build_courtyard(collection, materials, origin=(0, 0, 0)):
    """BR_COURTYARD_APARTMENT: 28 x 24m, four floors, 14 x 10m open court."""
    study = Study(collection, materials, "BR_COURTYARD_APARTMENT", origin)
    height, fh = 12.8, 3.15
    boxes = [((-14, -12, .12), (-1.7, -5, height)),
             ((1.7, -12, .12), (14, -5, height)),
             ((-1.7, -12, 3.6), (1.7, -5, height)),
             ((-14, -5, .12), (-7, 12, height)),
             ((7, -5, .12), (14, 12, height)),
             ((-7, 5, .12), (7, 12, height))]
    windows = []
    street_x = [-11.8, -9.4, -7, -4.6, -2.45, 2.45, 4.6, 7, 9.4, 11.8]
    street_y = [-9.5, -6.8, -4.1, -1.35, 1.35, 4.1, 6.8, 9.5]
    for level in range(4):
        z = .20 + level * fh
        for plane, sign in ((-12, -1), (12, 1)):
            for x in street_x:
                windows.append(_window(1, plane, sign, x - .64, x + .64, z + .90, z + 2.52))
        if level:
            windows.append(_window(1, -12, -1, -.56, .56, z + .90, z + 2.52))
        for plane, sign in ((-14, -1), (14, 1)):
            for y in street_y:
                windows.append(_window(0, plane, sign, y - .61, y + .61, z + .90, z + 2.52))
        for plane, sign in ((-5, 1), (5, -1)):
            for x in (-5.8, -3.3, 3.3, 5.8):
                windows.append(_window(1, plane, sign, x - .52, x + .52, z + 1.05, z + 2.42))
        # The rear court middle is the stair/core bay, with doors only at grade.
        windows.append(_window(1, 5, -1, -.55, .55, z + (.12 if not level else .70),
                               z + (2.28 if not level else 2.55), "door" if not level else "window"))
        for plane, sign in ((-7, 1), (7, -1)):
            for y in (-3.3, 0, 3.3):
                is_door = level == 0 and y == 0
                windows.append(_window(0, plane, sign, y - .53, y + .53,
                                       z + (.10 if is_door else 1.05), z + 2.42,
                                       "door" if is_door else "window"))
    _shell(study, boxes, windows, "continuous_courtyard_exterior_shell")
    _sash_details(study, windows)
    _arch_passage(study)
    _ring_roof(study)

    courses = study.mesh()
    for z, tall, projection in ((.42, .18, .15), (3.78, .16, .12),
                                (9.90, .17, .16), (12.62, .23, .25)):
        for plane, sign, halfspan, axis in ((-12, -1, 14, 1), (12, 1, 14, 1),
                                           (-14, -1, 12, 0), (14, 1, 12, 0)):
            if z < 3.6 and plane == -12:
                for u in (-7.87, 7.87):
                    _facebox(courses, axis, plane, sign, u, z, 12.26, tall, projection, 2)
            else:
                _facebox(courses, axis, plane, sign, 0, z, 2 * halfspan + .10, tall, projection, 2)
    for x in (-13.72, 13.72):
        for y in (-12.08, 12.08):
            courses.box((x, y, 6.47), (.46, .24, 12.65), 8)
    for plane, sign in ((-7, 1), (7, -1)):
        for y in (-.83, .83):
            _facebox(courses, 0, plane, sign, y, 6.45, .22, 12.65, .13, 8)
    for x in (-.9, .9):
        _facebox(courses, 1, 5, -1, x, 6.45, .23, 12.65, .14, 8)
    study.finish(courses, "brick_piers_street_bands_and_court_stair_bays")

    chimney = study.mesh()
    for x, y in ((-10.5, -3.8), (-10.5, 3.8), (10.5, -3.8), (10.5, 3.8),
                 (-4.2, -8.5), (4.2, -8.5), (-4.2, 8.5), (4.2, 8.5)):
        chimney.box((x, y, 15.36), (1.0, .70, 1.90), 0)
        chimney.box((x, y, 16.32), (1.16, .84, .16), 2)
        for dx in (-.25, .25):
            chimney.cylinder((x + dx, y, 16.62), .115, .48, 8, 10)
            chimney.cylinder((x + dx, y, 16.89), .145, .07, 8, 10)
            chimney.cylinder((x + dx, y, 16.93), .082, .016, 4, 10)
    study.finish(chimney, "wing_bound_chimneys_and_paired_pots")

    ground = study.mesh()
    ground.box((0, 0, .045), (13.95, 9.95, .09), 7)
    ground.box((0, -8.5, .045), (3.35, 7.0, .09), 7)
    # Court paving marks and a modest planted island preserve the circulation axis.
    for x in (-5.0, -2.5, 2.5, 5.0):
        ground.box((x, 0, .095), (.025, 9.92, .012), 2)
    for y in (-2.5, 0, 2.5):
        ground.box((0, y, .095), (13.92, .025, .012), 2)
    for x in (-3.75, 3.75):
        ground.box((x, 1.3, .19), (2.2, 2.8, .28), 7)
    study.finish(ground, "court_paving_and_clear_entrance_axis")

    services = study.mesh()
    for x in (-12.85, 12.85):
        services.cylinder((x, -12.20, 6.45), .07, 12.55, 4, 10)
    for x in (-6.85, 6.85):
        services.cylinder((x, 4.83, 6.45), .06, 12.55, 4, 10)
    study.finish(services, "supported_rainwater_downpipes")

    return _result(study, {
        "prototype_id": study.prototype_id,
        "label": "英伦红砖街区院落公寓 / British red-brick courtyard apartment",
        "sources": BR_SOURCES,
        "estimated_dimensions": {"body_width": 28, "body_depth": 24, "floors": 4,
                                 "floor_height": fh, "body_height": height,
                                 "court_clear_width": 14, "court_clear_depth": 10,
                                 "passage_clear_width": 3.4, "passage_spring_height": 2.35,
                                 "roof_ridge_height": 15.1, "maximum_height": 16.938},
        "relationships": ["four continuous perimeter wings enclose an open court",
                          "street entrance axis passes through the whole front wing into the court",
                          "street sashes and stone lintels differ from quieter court service openings",
                          "court entry/core bays remain vertically legible",
                          "roof annulus follows the same court boundary; chimney stacks follow wing ridges"],
        "parts": [obj["ref_part"] for obj in study.objects],
        "adaptation_constraints": ["use a dedicated courtyard recipe, never switch a plain slab into a ring by seed",
                                   "hold court width, wing depth and height ratios together",
                                   "reserve the full ground passage before placing windows, piers, bands or props",
                                   "roof and facade rhythm must be solved at wing corners before seed variation",
                                   "arch, court paving and core placement are original adaptation decisions; not exact Peabody replicas"],
        "geometry_probes": [
            {"name": "court_open_to_sky", "expectation": "clear", "origin": [0, 0, 2], "direction": [0, 0, 1], "distance": 22},
            {"name": "street_to_court_passage", "expectation": "clear", "origin": [0, -13, 1.5], "direction": [0, 1, 0], "distance": 17},
            {"name": "passage_front_upper_body", "expectation": "hit", "origin": [0, -13, 4.5], "direction": [0, 1, 0], "distance": 3},
            {"name": "passage_left_pier", "expectation": "hit", "origin": [-2.0, -13, 1.5], "direction": [0, 1, 0], "distance": 3},
            {"name": "passage_right_pier", "expectation": "hit", "origin": [2.0, -13, 1.5], "direction": [0, 1, 0], "distance": 3},
        ],
    })


def _dogleg_stairs(study, floor_height):
    """Open return stairs meet each L-gallery at its actual slab height."""
    m = study.mesh()
    floor0, run, tread, steps = .2, 2.52, .28, 9
    rise = floor_height / (steps * 2)
    x0, x1 = -12.0, -10.8
    toe, back = .9, .9 + run
    for level in range(4):
        z = floor0 + level * floor_height
        m.box((-11.4, .55, z - .085), (2.38, .90, .17), 2)
        railing(m, (-12.59, .18, z), (-12.59, .96, z), mi=4, width=.055)
        railing(m, (-10.21, .18, z), (-10.21, .96, z), mi=4, width=.055)
        if level:
            for x in (-12.45, -10.35):
                m.beam((x, .55, floor0), (x, .55, z - .08), .14, 2)
    for level in range(3):
        base, mid = floor0 + level * floor_height, floor0 + (level + .5) * floor_height
        m.box((-11.4, back + .45, mid - .085), (2.38, .90, .17), 2)
        railing(m, (-12.59, back + .88, mid), (-10.21, back + .88, mid), mi=4, width=.055)
        for x in (-12.59, -10.21):
            railing(m, (x, back, mid), (x, back + .88, mid), mi=4, width=.055)
        for x in (-12.45, -10.35):
            m.beam((x, back + .45, floor0), (x, back + .45, mid - .08), .14, 2)
        for flight, x in enumerate((x0, x1)):
            sign, sy, sz = (1, toe, base) if flight == 0 else (-1, back, mid)
            for step in range(steps):
                z = sz + (step + 1) * rise
                m.box((x, sy + sign * (step + .5) * tread, z - .045), (1.04, .291, .09), 2)
            for dx in (-.47, .47):
                a, b = (x + dx, sy, sz + rise / 2), (x + dx, sy + sign * run, sz + floor_height / 2)
                m.beam((a[0], a[1], a[2] - .15), (b[0], b[1], b[2] - .15), .11, 2)
                railing(m, a, b, mi=4, width=.055)
    study.finish(m, "open_return_stair_connected_to_galleries")


def _dogleg_galleries(study, fh):
    floors = study.mesh()
    guards = study.mesh()
    balconies = study.mesh()
    for level in range(4):
        z = .20 + level * fh
        # Two gallery strips meet without a rail or wall across their inner elbow.
        floors.box((-3.7, -.30, z - .085), (18.6, 1.40, .17), 2)
        floors.box((6.30, 5.0, z - .085), (1.40, 12.0, .17), 2)
        # Stair landing access interrupts the outer gallery guard, never the walk line.
        railing(guards, (-13, .37, z), (-12.62, .37, z), mi=4, width=.055)
        railing(guards, (-10.18, .37, z), (5.63, .37, z), mi=4, width=.055)
        railing(guards, (5.63, .37, z), (5.63, 10.95, z), mi=4, width=.055)
        railing(guards, (5.63, 10.95, z), (7.0, 10.95, z), mi=4, width=.055)
        # South living balconies: five bays plus the blank elbow/core strip.
        for x in (-11, -7, -3, 1, 5):
            balconies.box((x, -7.675, z - .09), (3.96, 1.35, .18), 2)
            balconies.box((x, -8.32, z + .37), (3.96, .12, .74), 8)
            railing(guards, (x - 1.97, -8.36, z), (x + 1.97, -8.36, z), mi=4, width=.055)
        for x in (-13, -9, -5, -1, 3, 7):
            balconies.box((x, -7.67, z + 1.10), (.10, 1.30, 2.20), 8)
        # East balconies belong to the return wing and rotate their facade role.
        for y in (1, 5, 9):
            balconies.box((13.675, y, z - .09), (1.35, 3.96, .18), 2)
            balconies.box((14.32, y, z + .37), (.12, 3.96, .74), 8)
            railing(guards, (14.36, y - 1.97, z), (14.36, y + 1.97, z), mi=4, width=.055)
        for y in (-1, 3, 7, 11):
            balconies.box((13.67, y, z + 1.10), (1.30, .10, 2.20), 8)
    study.finish(floors, "continuous_L_access_gallery_slabs")
    study.finish(balconies, "south_east_living_balconies_and_privacy_panels")
    study.finish(guards, "gallery_and_balcony_edge_guards")


def build_dogleg(collection, materials, origin=(0, 0, 0)):
    """EA_JP_DOGLEG_APARTMENT: dedicated 26 x 18m L-slab, four floors."""
    study = Study(collection, materials, "EA_JP_DOGLEG_APARTMENT", origin)
    fh, height = 3.1, 12.6
    boxes = [((-13, -7, .12), (13, -1, height)), ((7, -1, .12), (13, 11, height))]
    windows = []
    for level in range(4):
        z = .20 + level * fh
        for x in (-11, -7, -3, 1, 5):
            windows.append(_window(1, -7, -1, x - 1.27, x + 1.27, z + .10, z + 2.26, "patio_door", .20))
            windows.append(_window(1, -1, 1, x - .49, x + .49, z + .08, z + 2.19, "door", .18))
            windows.append(_window(1, -1, 1, x + .82, x + 1.52, z + 1.65, z + 2.27, "window", .18))
        for y in (1, 5, 9):
            windows.append(_window(0, 13, 1, y - 1.27, y + 1.27, z + .10, z + 2.26, "patio_door", .20))
            windows.append(_window(0, 7, -1, y - .49, y + .49, z + .08, z + 2.19, "door", .18))
            windows.append(_window(0, 7, -1, y + .82, y + 1.52, z + 1.65, z + 2.27, "window", .18))
        # Small end/core windows give the solid ends a purpose without repeating balconies everywhere.
        windows.append(_window(1, -7, -1, 9.85, 10.55, z + .85, z + 2.25))
        windows.append(_window(1, 11, 1, 9.35, 10.65, z + .85, z + 2.25))
        windows.append(_window(0, -13, -1, -4.70, -3.30, z + .95, z + 2.23))
    _shell(study, boxes, windows, "continuous_L_slab_exterior_shell")
    _frames(study, windows, "role_based_sliding_doors_entry_doors_and_service_windows")
    _dogleg_galleries(study, fh)
    _dogleg_stairs(study, fh)

    roof = study.mesh()
    # Roof panels use the same exposed occupancy boundary as the L-shell.
    roof_boxes = [((-13, -7, height), (13, -1, height + .17)),
                  ((7, -1, height), (13, 11, height + .17))]
    obj = _shell(study, roof_boxes, [], "continuous_L_flat_roof")
    obj["geometry_role"] = "attachment"
    for polygon in obj.data.polygons:
        polygon.material_index = 1
    for a, b in (((-13, -7), (13, -7)), ((13, -7), (13, 11)), ((13, 11), (7, 11)),
                 ((7, 11), (7, -1)), ((7, -1), (-13, -1)), ((-13, -1), (-13, -7))):
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        sx, sy = (abs(b[0] - a[0]) or .18), (abs(b[1] - a[1]) or .18)
        roof.box((mx, my, 13.06), (sx, sy, .58), 0)
        roof.box((mx, my, 13.37), (sx + (.12 if sx > .18 else .06),
                                     sy + (.12 if sy > .18 else .06), .08), 2)
    study.finish(roof, "continuous_perimeter_parapet_and_coping")

    entry = study.mesh()
    # Modest entrance canopy above the ground-level gallery arrival.
    entry.box((-11.4, .55, 2.73), (3.2, 2.2, .15), 2)
    for x in (-12.9, -9.9):
        entry.box((x, 1.48, 1.35), (.10, .10, 2.70), 4)
    entry.box((-9.65, -.88, 1.30), (.22, .22, .34), 4)
    study.finish(entry, "ground_gallery_entrance_canopy_and_intercom")

    services = study.mesh()
    for x, y in ((-12.77, -.88), (7.14, 10.70), (12.84, -6.73)):
        services.cylinder((x, y, 6.38), .055, 12.2, 4, 10)
    for level in range(4):
        z = .20 + level * fh
        # Repeated condensers stand on balcony brackets, not in the circulation lane.
        for x in (-6.0, 2.0):
            services.box((x, -7.35, z + .45), (.75, .38, .56), 2)
            services.cylinder((x, -7.56, z + .45), .19, .025, 4, 12, (0, 1, 0))
            for dx in (-.26, .26):
                services.box((x + dx, -7.35, z + .14), (.07, .48, .08), 4)
    study.finish(services, "balcony_service_equipment_and_rainwater")

    return _result(study, {
        "prototype_id": study.prototype_id,
        "label": "日式开放走廊折线板式公寓 / Japanese L-slab apartment",
        "sources": EA_SOURCES,
        "estimated_dimensions": {"body_width": 26, "body_depth": 18, "main_wing_depth": 6,
                                 "return_wing_depth": 6, "return_extension": 12,
                                 "floors": 4, "floor_height": fh, "body_height": height,
                                 "gallery_width": 1.4, "balcony_projection": 1.35,
                                 "maximum_height": 13.41, "stair_rise": fh / 18, "stair_tread": .28},
        "relationships": ["the fixed L-slab defines an open concave exterior space, not a closed ring",
                          "access galleries turn continuously around the inner corner",
                          "south/east living balconies differ from north/west entrance-service facades",
                          "stairs arrive at the same heights as the galleries and actual entry door sills",
                          "stair half-landings guard both exposed sides and their back edge, leaving the two flight mouths open",
                          "balcony partitions follow apartment bays; blank end/core strips retain solid wall",
                          "parapet follows only the exposed L perimeter with no wall across its elbow"],
        "parts": [obj["ref_part"] for obj in study.objects],
        "adaptation_constraints": ["keep this a dedicated L-slab recipe; a seed cannot turn it into a courtyard or tower",
                                   "choose bay counts before window placement and retain the blank elbow/core zone",
                                   "solve gallery and stair access as one assembly before ornamental randomisation",
                                   "do not put doors, posts or privacy panels on the common-gallery walk line",
                                   "the L plan is an original adaptation of ordinary slab and open-circulation principles; Fudomae's six notches are not transferred"],
        "geometry_probes": [
            {"name": "main_gallery_walk_line", "expectation": "clear", "origin": [-12.5, -.30, 4.35], "direction": [1, 0, 0], "distance": 18.8},
            {"name": "return_gallery_walk_line", "expectation": "clear", "origin": [6.30, -.30, 4.35], "direction": [0, 1, 0], "distance": 10.8},
            {"name": "inner_elbow_open_to_sky", "expectation": "clear", "origin": [4.5, 2, 2], "direction": [0, 0, 1], "distance": 15},
            {"name": "balcony_door_glazing", "expectation": "hit", "origin": [-7, -7.35, 4.5], "direction": [0, 1, 0], "distance": 1},
            {"name": "balcony_platform", "expectation": "hit", "origin": [-7, -7.65, 3.55], "direction": [0, 0, -1], "distance": .5},
            {"name": "main_slab_body", "expectation": "hit", "origin": [10, -8.7, 6.3], "direction": [0, 1, 0], "distance": 2.5},
        ],
    })
