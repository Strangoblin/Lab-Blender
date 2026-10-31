"""Batch 2 original tower exterior studies, without file/scene I/O.

Metre dimensions are inferred design studies, not surveys of source buildings.
Facade front is -Y.  Recesses replace exterior wall patches in a joined closed
shell.  Attachments are independent closed primitives.  No rooms are generated.
"""

import json

from reference_ea_houses import Study, _shell, _window, _frames


EA_SOURCES = [
    {"url": "https://imae.co.jp/en/works/toranomon-hills-business-tower",
     "title": "IMA — Toranomon Hills Business Tower",
     "features": ["horizontal deep eaves", "low-rise retail podium", "tower/podium hierarchy"]},
    {"url": "https://kkaa.co.jp/en/project/kita-aoyama-3-chome-district-town-development-project/",
     "title": "KKAA — NonoAoyama, Kita Aoyama 3-chome",
     "features": ["residential tower over mixed low-rise uses", "human-scale podium roof", "podium louvres"]},
]

BR_SOURCES = [
    {"url": "https://historicengland.org.uk/listing/the-list/list-entry/1427917?section=official-list-entry",
     "title": "Historic England — Glenkerry House, listing 1427917",
     "features": ["thin residential slab", "attached right-angle service core", "paired recessed windows",
                  "shallow balcony rhythm", "horizontal concrete fascia"]},
    {"url": "https://historicengland.org.uk/listing/the-list/list-entry/1334931?section=official-list-entry",
     "title": "Historic England — Balfron Tower, listing 1334931",
     "features": ["repetitive crosswall bays", "deep concrete reveals", "three-floor access grouping"]},
    {"url": "https://www.glenkerry.org.uk/gallery/glenkerry-house",
     "title": "Glenkerry Co-operative Housing Association — exterior gallery",
     "features": ["photographic check of slab/core facade family", "paired windows and shallow projections"]},
]


def _rim(builder, xmin, xmax, ymin, ymax, z, height, thickness, mi):
    """Four independent sealed rim segments, with non-overlapping corners."""
    builder.box(((xmin + xmax) / 2, ymin + thickness / 2, z + height / 2),
                (xmax - xmin, thickness, height), mi)
    builder.box(((xmin + xmax) / 2, ymax - thickness / 2, z + height / 2),
                (xmax - xmin, thickness, height), mi)
    for x in (xmin + thickness / 2, xmax - thickness / 2):
        builder.box((x, (ymin + ymax) / 2, z + height / 2),
                    (thickness, ymax - ymin - 2 * thickness, height), mi)


def _hvac(builder, x, y, roof, size=(2.4, 1.7), mi=4):
    """Roof-supported closed plant, with a visible outlet and grille."""
    for dx in (-.85, .85):
        builder.box((x + dx, y, roof + .10), (.20, size[1], .20), 7)
    builder.box((x, y, roof + .68), (size[0], size[1], .96), mi)
    builder.cylinder((x, y, roof + 1.18), .52, .08, 4, 16)
    builder.ring((x, y, roof + 1.28), .56, .48, .16, 4, 16)
    # Fan blades are visible sealed solids inside the ring.
    for a, b in (((x - .42, y, roof + 1.28), (x + .42, y, roof + 1.28)),
                 ((x, y - .42, roof + 1.28), (x, y + .42, roof + 1.28))):
        builder.beam(a, b, .095, 4)
    for k in range(5):
        builder.box((x, y - size[1] / 2 - .015, roof + .38 + k * .14),
                    (size[0] - .25, .06, .045), 2)


def _complete(study, metadata):
    metadata["scope"] = ("Original fixed exterior prototype; inferred metre dimensions; "
                         "no interiors, no downloaded model geometry, no PCG randomization yet")
    study.root["reference_metadata"] = json.dumps(metadata, ensure_ascii=False)
    study.root["prototype_label"] = metadata["label"]
    study.root["batch"] = "261011-PCG-References"
    return {"root": study.root, "objects": study.objects, "metadata": metadata}


def build_podium_tower(collection, materials, origin=(0, 0, 0)):
    """EA_PODIUM_SINGLE_TOWER: a restrained Japanese office/podium study."""
    study = Study(collection, materials, "EA_PODIUM_SINGLE_TOWER", origin)
    podium_top, tower_top = 8.4, 53.2
    # The rear circulation spine and rooftop access room belong to the same
    # occupancy union, so they cannot leave an unsupported tower-bottom seam.
    boxes = [((-16, -12, .12), (16, 12, podium_top)),
             ((-9.5, -4, podium_top), (9.5, 9, tower_top)),
             ((-2.1, 9, podium_top), (2.1, 10.4, 55.0)),
             ((-3.1, .3, tower_top), (3.1, 5.5, 55.55))]
    openings = []
    # Both podium levels use a wider storefront pitch than the tower facade.
    for level in range(2):
        floor = .12 + level * 4.14
        for x in (-13.5, -9, -4.5, 0, 4.5, 9, 13.5):
            is_entry = level == 0 and x == 0
            openings.append(_window(1, -12, -1, x - 1.65, x + 1.65,
                                    floor + (.08 if is_entry else .55), floor + 3.30,
                                    "patio_door" if is_entry else "window", .34))
        for axis, plane, sign in ((0, -16, -1), (0, 16, 1)):
            for y in (-8.9, -3.0, 3.0, 8.9):
                openings.append(_window(axis, plane, sign, y - 2.1, y + 2.1,
                                        floor + .70, floor + 3.25, depth=.28))
        for x in (-12, -6, 0, 6, 12):
            openings.append(_window(1, 12, 1, x - 2.0, x + 2.0,
                                    floor + .70, floor + 3.25, depth=.28))
    for level in range(14):
        floor = podium_top + level * 3.2
        for x in (-7.6, -4.56, -1.52, 1.52, 4.56, 7.6):
            openings.append(_window(1, -4, -1, x - 1.22, x + 1.22,
                                    floor + .72, floor + 2.80, depth=.20))
            if abs(x) > 2.1:
                openings.append(_window(1, 9, 1, x - 1.22, x + 1.22,
                                        floor + .72, floor + 2.80, depth=.20))
        for axis, plane, sign in ((0, -9.5, -1), (0, 9.5, 1)):
            for y in (-1.7, 2.5, 6.7):
                openings.append(_window(axis, plane, sign, y - 1.65, y + 1.65,
                                        floor + .72, floor + 2.80, depth=.20))
        for x in (-.75, .75):
            openings.append(_window(1, 10.4, 1, x - .32, x + .32,
                                    floor + .86, floor + 2.70, depth=.18))
    openings.append(_window(1, .3, -1, -.7, .7, tower_top + .13,
                            tower_top + 2.15, "door", .23))
    _shell(study, boxes, openings, "continuous_podium_tower_and_service_shell")
    _frames(study, openings, "recessed_storefront_and_tower_frames")

    eaves = study.mesh()
    # Eaves wrap all four elevations.  Paired vertical piers and horizontal
    # overhangs are separate scales, rather than a uniform cuboid window grid.
    for level in range(15):
        z = podium_top + level * 3.2
        for y in (-4.28, 9.28):
            eaves.box((0, y, z + .05), (19.65, .74, .20), 2)
        for x in (-9.78, 9.78):
            eaves.box((x, 2.5, z + .05), (.74, 12.65, .20), 2)
    for x in (-9.42, -3.04, 3.04, 9.42):
        eaves.box((x, -4.15, 30.8), (.24, .39, 44.8), 2)
    for x in (-9.52, 9.52):
        eaves.box((x, 2.5, 30.8), (.18, .20, 44.8), 2)
    study.finish(eaves, "horizontal_deep_eaves_and_paired_vertical_piers")

    podium = study.mesh()
    for z in (4.26, podium_top):
        for y in (-12.12, 12.12):
            podium.box((0, y, z), (32.5, .38, .24), 8)
        for x in (-16.12, 16.12):
            podium.box((x, 0, z), (.38, 24.0, .24), 8)
    # Broad ground canopy is supported by piers along real bay boundaries.
    podium.box((0, -13.0, 3.96), (32.55, 2.50, .26), 8)
    for x in (-15.6, -11.25, -6.75, -2.25, 2.25, 6.75, 11.25, 15.6):
        podium.box((x, -13.65, 1.99), (.28, .32, 3.72), 8)
        podium.box((x, -13.65, .20), (.47, .49, .16), 7)
    for x in (-15.4, 15.4):
        podium.box((x, -12.12, 4.27), (.52, .32, 8.28), 8)
    # Upper podium cedar screens stay inside wall piers and above storefronts.
    for center in (-13.5, -9, -4.5, 0, 4.5, 9, 13.5):
        for k in range(10):
            podium.box((center - 1.6 + k * .355, -12.30, 7.88),
                        (.12, .30, .52), 3)
    study.finish(podium, "podium_fascias_supported_canopy_and_cedar_screen")

    terrace = study.mesh()
    _rim(terrace, -16.05, 16.05, -12.05, 12.05, podium_top, 1.04, .20, 8)
    for x in (-12.4, 12.4):
        # Closed planters are rooftop additions, not interior solids.
        terrace.box((x, -7.3, podium_top + .30), (2.6, 3.2, .60), 8)
        terrace.box((x, -7.3, podium_top + .61), (2.22, 2.82, .05), 7)
        terrace.box((x, -7.3, podium_top + .90), (1.60, 2.18, .56), 3)
    for x in (-6.8, 6.8):
        terrace.box((x, -9.0, podium_top + .42), (2.2, .75, .12), 3)
        for dx in (-.8, .8):
            terrace.box((x + dx, -9, podium_top + .19), (.12, .55, .38), 4)
    study.finish(terrace, "occupied_podium_roof_terrace_and_guard")

    crown = study.mesh()
    _rim(crown, -9.62, 9.62, -4.12, 9.12, tower_top, .78, .21, 2)
    # Two separated plant banks, leaving a clear access route to the hut door.
    for x in (-6.1, 6.1):
        for y in (1.1, 4.6):
            _hvac(crown, x, y, tower_top)
    # Louvre screen is raised on a roof-level plinth, not floating railwork.
    for y in (-1.6, 7.6):
        crown.box((0, y, tower_top + .12), (16.5, .20, .24), 2)
        for k in range(8):
            crown.box((0, y, tower_top + .36 + k * .19), (16.5, .12, .095), 4)
        for x in (-8.15, -4.1, 0, 4.1, 8.15):
            crown.box((x, y, tower_top + .88), (.095, .16, 1.76), 4)
    for x in (-8.2, 8.2):
        crown.box((x, 3, tower_top + .12), (.20, 9.4, .24), 2)
        for k in range(8):
            crown.box((x, 3, tower_top + .36 + k * .19), (.12, 9.4, .095), 4)
    study.finish(crown, "roof_supported_plant_and_louvred_crown")
    return _complete(study, {
        "prototype_id": "EA_PODIUM_SINGLE_TOWER", "label": "东亚现代裙房单塔 / Japanese podium single tower",
        "sources": EA_SOURCES,
        "estimated_dimensions": {"podium_footprint_m": [32, 24], "podium_height_m": 8.4,
                                 "tower_footprint_m": [19, 13], "tower_storeys": 14,
                                 "tower_floor_height_m": 3.2, "highest_roof_m": 55.55},
        "relationships": ["one continuous podium supports one fully inset tower", "large storefront pitch below finer tower bays",
                          "deep horizontal eaves wrap corners at the same floor levels", "rear service spine controls rooftop access",
                          "podium terrace remains outside tower occupancy", "plant banks remain inside screened crown"],
        "parts": [o["ref_part"] for o in study.objects],
        "adaptation_constraints": ["never select multi-tower, slab or courtyard topology within this type",
                                   "tower footprint must fit podium with usable setback", "storefront and tower grids are separate hosts",
                                   "preserve horizontal eaves, pier pairing and controlled crown as a coordinated facade family",
                                   "roof access, plant banks and screen require explicit roof clearance"],
        "geometry_probes": [
            {"name": "setback_air_clear", "expectation": "clear", "origin": [12.5, 0, 12], "direction": [0, 0, 1], "distance": 30},
            {"name": "tower_side_above_podium", "expectation": "hit", "origin": [12, 0, 10], "direction": [-1, 0, 0], "distance": 4},
            {"name": "setback_podium_support", "expectation": "hit", "origin": [12.5, 0, 10], "direction": [0, 0, -1], "distance": 2},
            {"name": "roof_access_room_supported", "expectation": "hit", "origin": [0, 2, 56], "direction": [0, 0, -1], "distance": 3},
            {"name": "plant_roof_bearing", "expectation": "hit", "origin": [6.1, 1.1, 53.38], "direction": [0, 0, -1], "distance": .5},
        ],
    })


def build_slab_tower(collection, materials, origin=(0, 0, 0)):
    """BR_MODERNIST_SLAB_TOWER: restrained postwar British slab language."""
    study = Study(collection, materials, "BR_MODERNIST_SLAB_TOWER", origin)
    start, step, top = 3.8, 3.0, 48.8
    boxes = [((-15, -5.25, .12), (15, 5.25, top)),
             ((10.5, 5.25, .12), (15, 9.5, 52.4)),
             ((-15, 5.25, .12), (-13.6, 6.15, top)),
             ((-3, -.6, top), (3, 3.7, 51.15))]
    openings = []
    bays = (-12.6, -9, -5.4, -1.8, 1.8, 5.4, 9, 12.6)
    for x in bays:
        entry = x == 12.6
        openings.append(_window(1, -5.25, -1, x - 1.30, x + 1.30,
                                .23 if entry else .75, 3.1, "patio_door" if entry else "window", .36))
    for level in range(15):
        floor = start + level * step
        for i, x in enumerate(bays):
            balcony = i % 2 == 0
            openings.append(_window(1, -5.25, -1, x - 1.32, x + 1.32,
                                    floor + (.12 if balcony else .68), floor + 2.48,
                                    "patio_door" if balcony else "window", .30))
            if x + 1.32 < 10.5 and x - 1.32 > -13.6:
                openings.append(_window(1, 5.25, 1, x - 1.32, x + 1.32,
                                        floor + .72, floor + 2.36, depth=.28))
        # Narrow end openings differ from the main dwelling bays.
        for x, sign in ((-15, -1), (15, 1)):
            for y in (-2.4, 1.1):
                openings.append(_window(0, x, sign, y - .43, y + .43,
                                        floor + .80, floor + 2.30, depth=.28))
        for x in (11.35, 12.75, 14.15):
            openings.append(_window(1, 9.5, 1, x - .25, x + .25,
                                    floor + .65, floor + 2.48, depth=.22))
        openings.append(_window(1, 6.15, 1, -14.66, -14.04,
                                floor + .80, floor + 2.35, depth=.22))
    openings.append(_window(1, 9.5, 1, 11.8, 13.8, .22, 2.50, "patio_door", .35))
    openings.append(_window(1, -.6, -1, -.7, .7, top + .12, top + 2.1, "door", .20))
    _shell(study, boxes, openings, "continuous_slab_with_attached_service_core")
    _frames(study, openings, "paired_deep_window_frames_and_core_slits")

    facade = study.mesh()
    for level in range(16):
        z = start + level * step
        for y in (-5.34, 5.34):
            facade.box((0, y, z), (30.28, .32, .28), 2)
        for x in (-15.06, 15.06):
            facade.box((x, 0, z), (.24, 10.50, .28), 2)
    # Crosswalls visibly partition dwelling pairs; the service core is not
    # treated as another window bay or arbitrarily lowered side wing.
    for x in (-14.93, -7.2, 0, 7.2, 14.93):
        facade.box((x, -5.34, (start + top) / 2), (.25, .36, top - start), 2)
    for x in (10.58, 14.92):
        facade.box((x, 9.57, 26.2), (.21, .22, 52.16), 2)
    facade.box((12.75, 9.61, 51.08), (4.64, .22, .32), 2)
    # Ground-floor masonry plinth uses the existing secondary material role.
    for x in (-15.05, 15.05):
        facade.box((x, 0, .46), (.16, 10.50, .66), 7)
    # Plinth stops at the entrance opening rather than blocking its threshold.
    facade.box((-1.86, -5.33, .44), (26.23, .16, .52), 7)
    facade.box((14.46, -5.33, .44), (1.03, .16, .52), 7)
    study.finish(facade, "concrete_fascias_crosswalls_and_core_verticals")

    balconies = study.mesh()
    for level in range(15):
        z = start + level * step
        for x in bays[::2]:
            balconies.box((x, -5.85, z - .11), (3.10, 1.40, .22), 2)
            balconies.box((x, -6.49, z + .46), (3.10, .15, .86), 8)
            # Full-depth dividing cheeks align to the opening's bay, not a
            # freely selected surface decoration on an unrelated substrate.
            for xx in (x - 1.48, x + 1.48):
                balconies.box((xx, -5.89, z + 1.15), (.14, 1.32, 2.30), 2)
            for xx in (x - 1.4, x + 1.4):
                balconies.box((xx, -6.48, z + .92), (.065, .065, .19), 4)
            balconies.box((x, -6.48, z + 1.04), (2.93, .075, .075), 4)
    study.finish(balconies, "alternating_shallow_balcony_bays_and_concrete_cheeks")

    galleries = study.mesh()
    # The grouped access rhythm is a facade clue, not an interior circulation
    # simulation.  It occupies the rear clear region between attached cores.
    for level in (0, 3, 6, 9, 12):
        z = start + level * step
        galleries.box((-1.55, 5.68, z - .12), (24.10, 1.05, .24), 2)
        galleries.box((-1.55, 6.12, z + .39), (24.10, .14, .75), 8)
        galleries.box((-1.55, 6.12, z + .98), (24.10, .07, .075), 4)
        for x in (-12.5, -9, -5.4, -1.8, 1.8, 5.4, 9.7):
            galleries.beam((x, 5.23, z - .58), (x, 5.99, z - .19), .13, 2)
            galleries.box((x, 6.12, z + .84), (.07, .07, .35), 4)
    study.finish(galleries, "rear_three_storey_access_banding_and_brackets")

    entrance = study.mesh()
    entrance.box((12.6, -6.10, 3.22), (4.15, 1.92, .20), 2)
    for x in (10.76, 14.44):
        entrance.box((x, -6.76, 1.62), (.16, .16, 3.0), 4)
    entrance.box((12.6, -6.10, .145), (3.10, 1.88, .05), 7)
    # Secondary door belongs to the service spine on the rear elevation.
    entrance.box((12.8, 10.10, 2.66), (2.8, 1.37, .18), 2)
    entrance.box((12.8, 10.05, .16), (2.70, 1.3, .08), 7)
    study.finish(entrance, "main_lobby_and_service_core_entrance_canopies")

    roof = study.mesh()
    _rim(roof, -15.10, 15.10, -5.35, 5.35, top, .91, .22, 2)
    _rim(roof, 10.4, 15.1, 5.25, 9.60, 52.4, .48, .20, 2)
    # Low plant located on the slab roof; service core stays visually legible.
    for x in (-8, 7):
        _hvac(roof, x, 1.4, top, mi=8)
    for x in (-8, 7):
        for y in (-.2, 3):
            roof.box((x, y, top + .14), (4.0, .14, .28), 2)
            for k in range(5):
                roof.box((x, y, top + .43 + k * .20), (4.0, .11, .10), 4)
            for xx in (x - 1.95, x + 1.95):
                roof.box((xx, y, top + .75), (.09, .13, 1.50), 4)
    study.finish(roof, "flat_roof_parapets_low_plant_and_service_core_cap")
    return _complete(study, {
        "prototype_id": "BR_MODERNIST_SLAB_TOWER", "label": "英伦近现代板式高楼 / British modernist slab tower",
        "sources": BR_SOURCES,
        "estimated_dimensions": {"main_slab_footprint_m": [30, 10.5], "attached_core_extension_m": [4.5, 4.25],
                                 "storeys": 16, "ground_height_m": 3.8, "standard_floor_height_m": 3.0,
                                 "main_roof_m": 48.8, "core_roof_m": 52.4},
        "relationships": ["thin high slab and perpendicular attached full-height circulation core",
                          "paired dwelling bays with alternating shallow balconies", "deep reveals under continuous concrete fascias",
                          "rear access grouping every third residential floor", "narrow core/end slits distinct from dwelling windows",
                          "low plant and core cap retain flat-roof silhouette"],
        "parts": [o["ref_part"] for o in study.objects],
        "adaptation_constraints": ["keep slab depth and bay hierarchy; do not randomize into L/U/podium topology",
                                   "balcony door, slab, cheek and parapet are a single compatible assembly",
                                   "core remains attached and full height with independent slit rhythm",
                                   "three-floor gallery grouping needs a coordinated floor-count remainder rule",
                                   "do not copy detached bridge tower or sculptural projecting boiler house"],
        "geometry_probes": [
            {"name": "thin_slab_body", "expectation": "hit", "origin": [0, -9, 25], "direction": [0, 1, 0], "distance": 5},
            {"name": "attached_full_height_core", "expectation": "hit", "origin": [18, 7.4, 25], "direction": [-1, 0, 0], "distance": 4},
            {"name": "main_entry_recess", "expectation": "hit", "origin": [12.6, -7.5, 1.5], "direction": [0, 1, 0], "distance": 4},
            {"name": "roof_plant_bearing", "expectation": "hit", "origin": [7, 1.4, 48.96], "direction": [0, 0, -1], "distance": .5},
            {"name": "slab_side_free_air", "expectation": "clear", "origin": [-18, 0, 8], "direction": [0, 0, 1], "distance": 35},
        ],
    })
