"""Batch 2 original house studies, built from real typological relationships.

No load/save or GUI side effects. Front is -Y, dimensions are original metre
estimates, and all openings replace the wall boundary with sealed recesses.
See reference-batch2-houses-research.md for primary sources and scope.
"""

import json

import bmesh
import bpy

from building_detail_assets import MeshBuilder
from reference_ea_houses import Study, _shell, _window, _frames, _hip, _facebox


MATERIAL_KEYS = ("wall", "roof", "trim", "wood", "metal", "glass", "door",
                 "base", "secondarywall")

L_SOURCES = [
    {"url": "https://www.hearth-a.com/works/detail/?id=20",
     "title": "HEARTH Architects / 草津の家 (Kusatsu House), 2020",
     "features": ["L-shaped plan with south-facing open court",
                  "LDK and Japanese room related across the garden",
                  "large timber-framed openings and L-shaped engawa",
                  "two-storey timber residence; source gives areas, not these dimensions"]},
    {"url": "https://s-designfarm.co.jp/en/works/the-house-of-fan-rafters/",
     "title": "S Design Farm / The House of Fan Rafters, 2020",
     "features": ["L-shaped garden enclosure on a flag-pole site",
                  "low domestic scale and generous garden openings",
                  "natural material palette; complex fan rafters are excluded"]},
]

SEMI_SOURCES = [
    {"url": "https://heritageportal.buckinghamshire.gov.uk/Monument/MBC26191",
     "title": "Buckinghamshire Heritage Portal / 24–26 Station Road, Winslow",
     "features": ["early twentieth-century semi-detached pair",
                  "brick, render and timber detailing",
                  "two-storey projecting bays with front gables",
                  "recessed timber doors and chimney stacks with terracotta pots"]},
    {"url": "https://www.blackpool.gov.uk/Residents/Planning-environment-and-community/Planning/Conservation/Layton-conservation-area/Layton-conservation-area-appraisal.aspx",
     "title": "Blackpool Council / Layton Conservation Area Appraisal, sections 8–10",
     "features": ["Edwardian semi-detached villas with mock timber gables",
                  "bay-window rhythm, red brick and light lintels",
                  "pitched slate or clay tile roofs; brick stacks and terracotta pots",
                  "street elevation is more formal than side and garden elevations"]},
    {"url": "https://www.merton.gov.uk/system/files?file=0177_kenilworth_ave_character_assessment.pdf",
     "title": "Merton Council / Kenilworth Avenue Character Assessment, 2005",
     "features": ["17 ordinary semi-detached pairs with street-facing gable rhythm",
                  "square double-height bays under the gables",
                  "embedded street photograph visually checked; exact attic topology is excluded"]},
]


def _probe(name, expectation, origin, direction, distance, reason):
    return dict(name=name, expectation=expectation, origin=list(origin),
                direction=list(direction), distance=distance, reason=reason)


def _result(study, label, sources, dimensions, relationships, constraints, probes):
    metadata = dict(
        prototype_id=study.prototype_id, label=label, sources=sources,
        estimated_dimensions=dimensions, relationships=relationships,
        parts=[dict(name=o["ref_part"], geometry_role=o["geometry_role"],
                    object_name=o.name) for o in study.objects],
        adaptation_constraints=constraints, geometry_probes=probes,
        scope="Original exterior-only fixed typological study. No third-party mesh, "
              "no rooms or engineering claim. Dimensions and simplified junctions "
              "are original study estimates; no seeds or live PCG adaptation yet.",
    )
    study.root["front_direction"] = [0., -1., 0.]
    study.root["metadata_json"] = json.dumps(metadata, ensure_ascii=False)
    return dict(root=study.root, objects=study.objects, metadata=metadata)


def _sliding_frames(study, windows, indices, part):
    """Large sliding openings: deliberate broad bays rather than equal cells."""
    m = study.mesh()
    for idx in indices:
        w = windows[idx]
        width = w["high"] - w["low"]
        for ratio in (1 / 3, 2 / 3):
            _facebox(m, w["axis"], w["plane"] - w["sign"] * .09,
                     w["sign"], w["low"] + width * ratio,
                     (w["bottom"] + w["top"]) / 2,
                     .052, w["top"] - w["bottom"], .07, 3)
    return study.finish(m, part)


def _shed_roof(study, xmin, xmax, ymin, ymax, low, rise, fall_axis, part,
               overhang=.55):
    """Thin-edge single pitch with white wedge ends and broad standing seams."""
    x0, x1 = xmin - overhang, xmax + overhang
    y0, y1 = ymin - overhang, ymax + overhang
    # Main wing descends towards +X garden; return descends towards -Y garden.
    top = ([low + rise, low, low, low + rise] if fall_axis == 0 else
           [low, low, low + rise, low + rise])
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    pts = [(x, y, low - .06) for x, y in corners]
    pts += [(x, y, z) for (x, y), z in zip(corners, top)]
    m = study.mesh()
    m.polyhedron(pts, [(3, 2, 1, 0), (4, 5, 6, 7)], 1)
    m.polyhedron(pts, [(0, 1, 5, 4), (1, 2, 6, 5),
                       (2, 3, 7, 6), (3, 0, 4, 7)], 0)
    study.finish(m, part, weld=True)
    edges = study.mesh()
    for i in range(4):
        j = (i + 1) % 4
        edges.beam((corners[i][0], corners[i][1], top[i] + .03),
                   (corners[j][0], corners[j][1], top[j] + .03), .095, 4)
    if fall_axis == 0:
        count = max(6, int((y1 - y0) / .72))
        for n in range(1, count):
            y = y0 + (y1 - y0) * n / count
            edges.beam((x0, y, low + rise + .035),
                       (x1, y, low + .035), .026, 4)
    else:
        count = max(6, int((x1 - x0) / .72))
        for n in range(1, count):
            x = x0 + (x1 - x0) * n / count
            edges.beam((x, y0, low + .035),
                       (x, y1, low + rise + .035), .026, 4)
    study.finish(edges, part + "_thin_fascia_standing_seams")


def build_l_court(collection, materials, origin=(0, 0, 0)):
    """Modern Japanese L-court: high private wing and low garden return."""
    study = Study(collection, materials, "EA_JP_L_COURT_HOUSE", origin)
    # True L occupancy: no closed block, cap, roof or infill covers the court.
    boxes = [((-5.6, -5.6, .12), (-1.2, 5.6, 5.60)),
             ((-1.2, 1.7, .12), (5.6, 5.6, 3.15))]
    windows = [
        _window(1, -5.6, -1, -4.75, -3.55, .27, 2.42, "door", .27),
        _window(1, -5.6, -1, -4.95, -4.43, 3.30, 5.12),
        _window(1, -5.6, -1, -2.66, -2.20, 3.45, 5.15),
        _window(0, -1.2, 1, -4.45, -.85, .34, 2.57, "patio_door", .19),
        _window(0, -1.2, 1, -.30, 1.15, .34, 2.57, "patio_door", .19),
        _window(0, -1.2, 1, -4.1, -2.45, 3.70, 5.03),
        _window(0, -1.2, 1, -1.30, .35, 3.70, 5.03),
        _window(0, -1.2, 1, 2.75, 4.65, 3.70, 5.03),
        _window(1, 1.7, -1, -.42, 2.05, .34, 2.57, "patio_door", .19),
        _window(1, 1.7, -1, 2.72, 4.94, .34, 2.57, "patio_door", .19),
        _window(0, -5.6, -1, -3.9, -2.5, 1.33, 2.20),
        _window(0, -5.6, -1, 2.4, 3.8, 3.97, 4.77),
        _window(1, 5.6, 1, -4.8, -2.7, .91, 2.25),
        _window(1, 5.6, 1, -4.8, -2.7, 3.80, 5.00),
        _window(1, 5.6, 1, 3.6, 4.95, 1.18, 2.23),
        _window(0, 5.6, 1, 2.62, 4.54, 1.08, 2.27),
    ]
    shell = _shell(study, boxes, windows, "continuous_L_body_with_recessed_openings")
    shell["court_open_to_sky"] = True
    shell["court_local_bounds"] = [-1.2, 5.6, -5.6, 1.7]
    _frames(study, windows, "timber_opening_surrounds", wood=True)
    _sliding_frames(study, windows, (3, 8, 9), "garden_sliding_sash_divisions")

    # Fixed height hierarchy prevents the low return acquiring a tower silhouette.
    _shed_roof(study, -5.6, -1.2, -5.6, 5.6, 5.6, .95, 0,
               "main_wing_single_pitch_metal_roof", overhang=.55)
    _shed_roof(study, -1.2, 5.6, 1.7, 5.6, 3.15, .43, 1,
               "garden_return_single_pitch_deep_eave_roof", overhang=.66)

    veranda = study.mesh()
    veranda.box((-.62, -1.57, .24), (1.16, 6.44, .20), 3)
    veranda.box((2.50, 1.13, .24), (5.1, 1.14, .20), 3)
    # Broad board seams, not decorative microgeometry or an filled garden slab.
    for x in (-1.1, -.88, -.66, -.44, -.22, 0.):
        veranda.box((x, -1.57, .348), (.015, 6.42, .015), 4)
    for y in (.67, .89, 1.11, 1.33, 1.55):
        veranda.box((2.50, y, .348), (5.08, .015, .015), 4)
    for y in (-4.25, -.4, 1.4):
        veranda.box((-.12, y, .13), (.14, .17, .25), 7)
    veranda.box((2.52, .48, .145), (2.0, .38, .14), 7)
    veranda.box((.29, -3.16, .145), (.38, 1.35, .14), 7)
    study.finish(veranda, "L_engawa_and_garden_steps")

    canopy = study.mesh()
    canopy.box((-.61, -1.59, 2.82), (1.56, 6.50, .14), 1)
    canopy.box((.11, -1.59, 2.74), (.12, 6.50, .16), 3)
    for y in (-4.65, -.55, 1.40):
        canopy.box((.07, y, 1.51), (.105, .105, 2.58), 3)
        canopy.box((.07, y, .30), (.20, .20, .12), 7)
    for y in (-4.5, -3.65, -2.8, -1.95, -1.1, -.25, .6, 1.35):
        canopy.box((-.61, y, 2.72), (1.45, .075, .15), 3)
    study.finish(canopy, "supported_ground_floor_garden_eave")

    entry = study.mesh()
    entry.box((-4.15, -6.02, 2.60), (1.62, 1.05, .12), 1)
    entry.box((-4.15, -6.11, .17), (1.56, 1.10, .10), 7)
    entry.box((-4.15, -6.40, .07), (1.34, .53, .14), 7)
    for x in (-3.02, -2.84, -2.66, -2.48, -2.30):
        entry.box((x, -5.69, 1.45), (.080, .13, 2.58), 3)
    for z in (.28, 2.64):
        entry.box((-2.66, -5.67, z), (.83, .12, .12), 3)
    # The genkan and court sides intentionally do not share a uniform window grid.
    entry.box((-5.08, -5.74, 1.17), (.12, .07, .20), 4)
    study.finish(entry, "recessed_genkan_canopy_and_privacy_screen")

    drainage = study.mesh()
    for x, y, high in ((-5.57, -5.50, 5.6), (-5.57, 5.51, 5.6),
                       (5.57, 5.50, 3.15)):
        drainage.cylinder((x, y, (high + .32) / 2), .041,
                          high - .32, 4, 8)
        drainage.beam((x, y, high), (x, y, high + .1), .075, 4)
    study.finish(drainage, "outer_corner_rainwater_pipes")

    return _result(study, "日式现代 L 形庭院住宅 / Japanese modern L court house",
                   L_SOURCES,
                   {"body_width_m": 11.2, "body_depth_m": 11.2,
                    "main_eave_m": 5.60, "low_wing_eave_m": 3.15,
                    "main_roof_peak_m": 6.55, "low_roof_peak_m": 3.58,
                    "court_width_m": 6.8, "court_depth_m": 7.3,
                    "dimension_basis": "Original estimates; not a survey of either source"},
                   ["A continuous high/low L encloses two garden edges; the court is open on the other two",
                    "Main wing height is fixed at two levels; return is a subordinate one-level garden room",
                    "Large ground garden sash doors meet an L-shaped engawa at z=.34 m",
                    "Street entry is restrained and private; the garden face is wide and open",
                    "Two subdued single-pitch metal roofs retain the observed modern Japanese silhouette",
                    "Roof overhang, wooden sash, engawa and privacy screen form one domestic material family"],
                   ["Keep court occupancy empty and open to sky; do not complete a U or closed square",
                    "Keep the high wing and low return relationship; do not seed both wings independently",
                    "Engawa belongs to garden openings, never the street slit-window facade",
                    "Garden sash bottom and engawa top must share the same datum",
                    "Lower roof must remain below the upper window bottoms on the exposed high-wing court face",
                    "Common parts may be reused; this L body needs its own future PCG recipe"],
                   [_probe("open_court_to_sky", "clear", (3.0, -2.2, .55), (0, 0, 1), 12,
                           "Real open garden away from the engawa and two eaves"),
                    _probe("court_to_high_wing", "hit", (3.0, -2.2, 1.45), (-1, 0, 0), 5,
                           "Garden sash and high-wing boundary face the court"),
                    _probe("court_to_low_return", "hit", (3.0, -2.2, 1.45), (0, 1, 0), 5,
                           "The garden-room sash closes the north edge"),
                    _probe("genkan_door_backplate", "hit", (-4.15, -5.88, 1.3), (0, 1, 0), .8,
                           "The door backing is at y=-5.33 inside the sealed recess")])


def _gable_y(builder, x0, x1, y0, y1, eave, rise):
    """British cross-gable solid: plaster end faces, no Japanese tile caps."""
    mid = (x0 + x1) / 2
    pts = [(x0, y0, eave), (x1, y0, eave), (x1, y1, eave),
           (x0, y1, eave), (mid, y0, eave + rise),
           (mid, y1, eave + rise)]
    builder.polyhedron(pts, [(3, 2, 1, 0), (0, 4, 5, 3), (4, 1, 2, 5)], 1)
    builder.polyhedron(pts, [(0, 1, 4), (3, 5, 2)], 8)


def _union_roof(study, main, extras):
    """Resolve roof junctions in this fixed study, without live modifiers.

    Only this builder's temporary operands are removed, never existing assets.
    A single continuous roof boundary exposes the proper cross-gable valleys.
    """
    for extra in extras:
        modifier = main.modifiers.new("Study_fixed_roof_union", "BOOLEAN")
        modifier.operation, modifier.solver = "UNION", "EXACT"
        modifier.object = extra
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        newmesh = bpy.data.meshes.new_from_object(main.evaluated_get(dg), depsgraph=dg)
        oldmesh = main.data
        main.modifiers.remove(modifier)
        main.data = newmesh
        if oldmesh.users == 0:
            bpy.data.meshes.remove(oldmesh)
        study.objects.remove(extra)
        extra_mesh = extra.data
        bpy.data.objects.remove(extra, do_unlink=True)
        if extra_mesh.users == 0:
            bpy.data.meshes.remove(extra_mesh)
    main["ref_part"] = "unified_hip_roof_and_paired_front_gables"
    main["roof_junctions_resolved"] = True
    bm = bmesh.new()
    bm.from_mesh(main.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.000001)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(main.data)
    bm.free()
    main.data.update()


def build_semi_detached(collection, materials, origin=(0, 0, 0)):
    """Edwardian British pair: one shell, coherent mirrored facade grammar."""
    study = Study(collection, materials, "BR_SEMI_DETACHED", origin)
    boxes = [((-6.4, -3.8, .12), (6.4, 4.6, 5.7)),
             ((-5.25, -5.05, .12), (-1.95, -3.8, 5.7)),
             ((1.95, -5.05, .12), (5.25, -3.8, 5.7))]
    windows = []
    for sign in (-1, 1):
        lo, hi = sorted((sign * .38, sign * 1.48))
        windows.append(_window(1, -3.8, -1, lo, hi, .23, 2.47, "door", .26))
        windows.append(_window(1, -3.8, -1, lo, hi, 3.58, 5.08))
        lo, hi = sorted((sign * 2.25, sign * 4.95))
        for bottom, top in ((.82, 2.59), (3.48, 5.18)):
            windows.append(_window(1, -5.05, -1, lo, hi, bottom, top, depth=.20))
        for x, outward in ((sign * 1.95, -sign), (sign * 5.25, sign)):
            for bottom, top in ((.82, 2.59), (3.48, 5.18)):
                windows.append(_window(0, x, outward, -4.80, -4.06, bottom, top))
        for y0, y1 in ((-2.30, -.80), (1.55, 2.92)):
            for bottom, top in ((1.07, 2.46), (3.65, 5.00)):
                windows.append(_window(0, sign * 6.4, sign, y0, y1, bottom, top))
        lo, hi = sorted((sign * 3.20, sign * 5.18))
        for bottom, top in ((.86, 2.51), (3.52, 5.12)):
            windows.append(_window(1, 4.6, 1, lo, hi, bottom, top))
        lo, hi = sorted((sign * 1.20, sign * 2.19))
        windows.append(_window(1, 4.6, 1, lo, hi, .23, 2.40, "door", .22))
        windows.append(_window(1, 4.6, 1, lo, hi, 3.64, 5.02))
    shell = _shell(study, boxes, windows, "continuous_pair_body_with_integral_double_bays")
    shell["party_wall_internal_faces"] = 0
    shell["household_count"] = 2
    _frames(study, windows, "painted_timber_casements_and_door_surrounds", wood=True)

    # Pale rendered upper bay panels contrast with red main walls, around rather
    # than over actual windows. Timber surrounds remain separate closed parts.
    panels = study.mesh()
    for center in (-3.6, 3.6):
        for z, height in ((3.0, .71), (5.44, .43)):
            panels.box((center, -5.085, z), (3.31, .07, height), 8)
        for x in (center - 1.575, center + 1.575):
            panels.box((x, -5.085, 4.30), (.15, .07, 1.80), 8)
        for z in (.65, 2.75, 3.30, 5.34):
            panels.box((center, -5.15, z), (3.40, .23, .12), 2)
        for x in (center - .45, center + .45):
            for z in (1.7, 4.33):
                panels.box((x, -5.12, z), (.068, .13, 1.75), 3)
        panels.box((center, -5.12, 2.09), (2.67, .12, .062), 3)
        panels.box((center, -5.12, 4.67), (2.67, .12, .062), 3)
    study.finish(panels, "double_bay_render_panels_casement_transoms_and_stone_bands")

    start = len(study.objects)
    _hip(study, -6.4, 6.4, -3.8, 4.6, 5.7, 2.28,
         "main_shared_hip_roof", overhang=.30)
    mainroof = study.objects[start]
    extras = []
    for center in (-3.6, 3.6):
        m = study.mesh()
        _gable_y(m, center - 1.89, center + 1.89, -5.35, -.70, 5.70, 1.66)
        extras.append(study.finish(m, "temporary_cross_gable", weld=True))
    _union_roof(study, mainroof, extras)

    gable = study.mesh()
    for center in (-3.6, 3.6):
        left, right, y, base, peak = center - 1.89, center + 1.89, -5.40, 5.70, 7.36
        for x in (left, right):
            gable.beam((x, y, base), (center, y, peak), .145, 3)
        gable.beam((left, y, base + .05), (right, y, base + .05), .145, 3)
        gable.beam((center, y, base + .05), (center, y, peak - .07), .10, 3)
        for x in (center - .8, center + .8):
            upper = peak - 1.66 * abs(x - center) / 1.89
            gable.beam((x, y, base + .05), (x, y, upper - .05), .095, 3)
        gable.beam((center - .8, y, base + .06), (center, y, base + .76), .08, 3)
        gable.beam((center + .8, y, base + .06), (center, y, base + .76), .08, 3)
    study.finish(gable, "paired_front_gable_bargeboards_and_mock_timber")

    entrances = study.mesh()
    for sign in (-1, 1):
        center = sign * .93
        entrances.box((center, -4.1, 2.67), (1.50, .87, .13), 1)
        entrances.box((center, -4.10, .19), (1.50, .78, .11), 7)
        entrances.box((center, -4.42, .075), (1.30, .38, .15), 7)
        for x in (center - .65, center + .65):
            entrances.box((x, -3.91, 1.40), (.16, .23, 2.33), 2)
            entrances.beam((x, -3.90, 2.43), (x, -4.39, 2.61), .11, 3)
        entrances.box((center, -3.965, 2.51), (1.50, .22, .17), 2)
        # Glazed fanlight is the upper portion of the recessed door backing.
        entrances.box((center, -3.548, 2.22), (1.00, .026, .31), 5)
        entrances.box((center, -3.576, 2.05), (1.08, .036, .060), 3)
        for z in (.68, 1.40):
            entrances.box((center, -3.565, z), (.75, .031, .48), 3)
        rear = sign * 1.695
        entrances.box((rear, 4.87, .18), (1.31, .65, .12), 7)
        entrances.box((rear, 5.10, .075), (1.20, .34, .15), 7)
    study.finish(entrances, "mirrored_recessed_entrances_fanlights_and_rear_steps")

    stacks = study.mesh()
    for x in (-6.03, 6.03):
        stacks.box((x, .4, 7.20), (.72, 1.13, 2.55), 0)
        stacks.box((x, .4, 8.40), (.90, 1.28, .16), 2)
        stacks.box((x, .4, 6.16), (.89, 1.29, .14), 4)
        for y in (.12, .68):
            stacks.cylinder((x, y, 8.72), .125, .52, 0, 10)
            stacks.cylinder((x, y, 8.98), .158, .085, 0, 10)
            stacks.cylinder((x, y, 9.028), .095, .015, 4, 10)
    study.finish(stacks, "paired_outer_chimney_stacks_and_terracotta_pots")

    services = study.mesh()
    for x in (-6.34, 6.34):
        services.cylinder((x, -3.71, 2.87), .045, 5.44, 4, 8)
        services.cylinder((x, 4.52, 2.87), .045, 5.44, 4, 8)
    services.box((0, -3.88, .46), (3.64, .17, .13), 2)
    study.finish(services, "corner_drainage_and_street_plinth")

    return _result(study, "英伦双拼民房 / British Edwardian semi-detached pair",
                   SEMI_SOURCES,
                   {"body_width_m": 12.8, "body_depth_m": 9.65,
                    "eave_m": 5.70, "main_roof_peak_m": 7.98,
                    "front_gable_peak_m": 7.36, "chimney_top_m": 9.04,
                    "bay_projection_m": 1.25, "households": 2,
                    "dimension_basis": "Original estimates; not a survey of the named address"},
                   ["Two households share one exterior occupancy and a single roof; no interior party-wall faces",
                    "Front double-height bays align vertically with paired gables",
                    "Entrances are mirrored at the inner edges; windows belong to bay, entrance, side or rear roles",
                    "Pale rendered gables and upper bay bands support restrained dark timber detailing",
                    "Outer chimney stacks are coordinated with the paired roof rather than freely scattered"],
                   ["Keep paired proportions and mirrored bay/entrance spacing when resizing",
                    "Do not independently randomize one half's roof geometry or gable style",
                    "One shared body/roof recipe is required; do not instance two overlapping closed house cubes",
                    "Keep two-storey bays and gables aligned; guard the entry gap and recessed door clearances",
                    "Cross-gable valleys must be regenerated as a complete roof junction",
                    "Side/rear facades retain quieter window rules; do not copy the formal street grid around the house"],
                   [_probe("left_front_door_backplate", "hit", (-.93, -4.03, 1.17), (0, 1, 0), .8,
                           "Inner-left recessed door backing at y=-3.54"),
                    _probe("right_front_door_backplate", "hit", (.93, -4.03, 1.17), (0, 1, 0), .8,
                           "Inner-right recessed door backing at y=-3.54"),
                    _probe("party_wall_interior_removed", "clear", (-.25, .4, 2.0), (1, 0, 0), .5,
                           "No double closed cube or party-wall boundary at x=0"),
                    _probe("left_bay_window", "hit", (-3.6, -5.40, 1.35), (0, 1, 0), .8,
                           "Integral bay has a real sealed glazing recess"),
                    _probe("right_bay_window", "hit", (3.6, -5.40, 1.35), (0, 1, 0), .8,
                           "Mirrored bay uses the same opening datum")])
