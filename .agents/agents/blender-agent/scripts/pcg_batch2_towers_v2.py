"""Two live, typology-specific tower recipes for the 261011 study batch.

Only creates local datablocks.  The facade patches replace the wall boundary;
no complete reference building is selected or scaled, and no handlers or I/O
are installed.  Counts and dimensions are evaluated by Geometry Nodes.
"""
import json
import math

import bpy

import pcg_batch2_core_v2 as C


IDS = {2: "EA_PODIUM_SINGLE_TOWER", 5: "BR_MODERNIST_SLAB_TOWER"}


def _a(g, a, b):
    return g.math("ADD", a, b)


def _m(g, a, b):
    return g.math("MULTIPLY", a, b)


def _n(g, a):
    return _m(g, a, -1.)


def _s(g, a, b):
    return g.math("SUBTRACT", a, b)


def _half(g, a):
    return _m(g, a, .5)


def _div(g, a, b):
    return g.math("DIVIDE", a, b)


def _vector(g, value):
    return g.vector(*value) if isinstance(value, (tuple, list)) else value


def _transform(g, geometry, translation=None, rotation=None, scale=None, label="Anchor"):
    return C.transform(g, geometry, _vector(g, translation) if translation is not None else None,
                       rotation=_vector(g, rotation) if rotation is not None else None,
                       scale=_vector(g, scale) if scale is not None else None, label=label)


def _repeat(g, geometry, count, offset, start=(0., 0., 0.), label="Repeat"):
    return C.repeat(g, geometry, count, _vector(g, offset), _vector(g, start), label)


def _box(g, mats, key, size, center, label):
    return C.box(g, mats, key, size, center, label)


def _wall(g, mats, key, span, height, origin, angle, label, steps=1, segments=1):
    """Single open-boundary blank wall; local outward normal is -Y."""
    n = g.node("GeometryNodeMeshGrid", label)
    g.put(n, "Size X", span)
    g.put(n, "Size Y", height)
    g.put(n, "Vertices X", _a(g, segments, 1.))
    g.put(n, "Vertices Y", _a(g, steps, 1.))
    geo = g.material(n.outputs["Mesh"], mats[key], label + " material")
    geo = _transform(g, geo, (0., 0., _half(g, height)),
                      rotation=(math.pi / 2, 0., 0.), label=label + " vertical")
    return _transform(g, geo, origin, rotation=(0., 0., angle), label=label + " location")


def _rim(g, mats, key, w, d, z, height, thickness, origin=(0., 0., 0.), label="Parapet"):
    """Closed-segment parapet ring. Corners do not contain overlapping solids."""
    wh, dh = _half(g, w), _half(g, d)
    zc = _a(g, z, _half(g, height))
    parts = []
    for side in (-1., 1.):
        parts.append(_box(g, mats, key, (w, thickness, height),
                          (0., _m(g, _s(g, dh, _half(g, thickness)), side), zc), label + " horizontal"))
        parts.append(_box(g, mats, key, (thickness, _s(g, d, _m(g, thickness, 2.)), height),
                          (_m(g, _s(g, wh, _half(g, thickness)), side), 0., zc), label + " return"))
    return _transform(g, g.join(parts, label), origin, label=label + " datum")


def _weld(g, geometries, label):
    node = g.node("GeometryNodeMergeByDistance", label)
    g.put(node, "Geometry", g.join(geometries, label + " patches"))
    g.put(node, "Distance", .0002)
    return node.outputs["Geometry"]


def _cap_at(g, sides, plane, mats, key, label, reverse=False):
    """Fill actual horizontal edge loops; preserves bay/floor edge samples."""
    neigh = g.node("GeometryNodeInputMeshEdgeNeighbors", label + " edge neighbours")
    boundary = g.math("COMPARE", neigh.outputs["Face Count"], 1.)
    position = g.node("GeometryNodeInputPosition", label + " position")
    z = g.split(position.outputs["Position"])[2]
    onplane = g.math("LESS_THAN", g.math("ABSOLUTE", _s(g, z, plane)), .0001)
    curves = g.node("GeometryNodeMeshToCurve", label + " exact boundary loops")
    g.put(curves, "Mesh", sides)
    g.put(curves, "Selection", g.boolean("AND", boundary, onplane))
    fill = g.node("GeometryNodeFillCurve", label + " empty-region cap")
    g.put(fill, "Curve", curves.outputs["Curve"])
    g.put(fill, "Mode", "Triangles")
    geo = _transform(g, fill.outputs["Mesh"], (0., 0., plane), label=label + " restored roof datum")
    if reverse:
        f = g.node("GeometryNodeFlipFaces", label + " downward winding")
        g.put(f, "Mesh", geo)
        geo = f.outputs["Mesh"]
    return g.material(geo, mats[key], label + " material")


def _stepped_shell(g, walls, mats, caps, label):
    sides = _weld(g, walls, label + " vertical seams")
    return _weld(g, [sides, *[_cap_at(g, sides, z, mats, key, label + " cap " + str(i), down)
                             for i, (z, key, down) in enumerate(caps)]], label + " closed boundary")


def _levels(g, geo, count, fh, z, label):
    return _repeat(g, geo, count, (0., 0., fh), start=(0., 0., z), label=label)


def _bays(g, length, pitch, minimum=2):
    return g.math("MAXIMUM", minimum, g.math("FLOOR", _div(g, length, pitch)))


def _facade(g, collection, mats, length, fh, floors, pitch, origin, angle, label,
            opening=(.17, .83, .22, .87), kind="window", bays=None, door_index=None):
    centered_origin = (_s(g, origin[0], _m(g, length, .5 * math.cos(angle))),
                       _s(g, origin[1], _m(g, length, .5 * math.sin(angle))), origin[2])
    return C.facade(g, collection, mats, length, fh, floors,
                    bays if bays is not None else _bays(g, length, pitch),
                    centered_origin, angle=angle, kind=kind, door_index=door_index,
                    opening=opening, label=label)


def _surface_bay(g, mats, width, fh, expression, label):
    """A surface seed adds compatible mullions on an unchanged sealed bay."""
    one = _box(g, mats, "metal", (.047, .105, _m(g, fh, .59)),
               (0., -.045, _m(g, fh, .54)), label + " middle mullion")
    two = g.join([_box(g, mats, "metal", (.044, .105, _m(g, fh, .59)),
                       (_m(g, width, k), -.045, _m(g, fh, .54)), label + " pair mullion")
                  for k in (-.14, .14)])
    return g.switch("GEOMETRY", g.math("GREATER_THAN", expression, 1.5), one, two,
                    label + " coherent surface expression")


def _decorate_facade(g, mats, length, fh, floors, pitch, origin, angle, expression, label):
    bays = _bays(g, length, pitch)
    cell = _div(g, length, bays)
    detail = _surface_bay(g, mats, cell, fh, expression, label)
    row = _repeat(g, detail, bays, (cell, 0., 0.),
                   start=(_a(g, _n(g, _half(g, length)), _half(g, cell)), 0., 0.), label=label + " columns")
    return _transform(g, _levels(g, row, floors, fh, 0., label + " floors"),
                       origin, rotation=(0., 0., angle), label=label + " facade")


def _plant(g, mats, label="Roof plant"):
    """One metre-scale plant component, generated on explicit roof hosts."""
    parts = [_box(g, mats, "base", (.22, 1.7, .20), (x, 0., .10), label + " roof foot")
             for x in (-.80, .80)]
    parts += [_box(g, mats, "metal", (2.3, 1.7, .92), (0., 0., .65), label + " body"),
              _box(g, mats, "metal", (.92, .92, .12), (0., 0., 1.17), label + " fan outlet")]
    for i in range(5):
        parts.append(_box(g, mats, "trim", (2.05, .065, .042),
                          (0., -.875, .32 + i * .145), label + " grille"))
    return g.join(parts, label)


def _screen(g, mats, length, height, label):
    slat = _box(g, mats, "metal", (length, .10, .085), (0., 0., .35), label + " slat")
    parts = [_repeat(g, slat, 7, (0., 0., _div(g, height, 8.)), label=label + " slat stack"),
             _box(g, mats, "trim", (length, .22, .22), (0., 0., .11), label + " support plinth")]
    for x in (-1., 1.):
        parts.append(_box(g, mats, "metal", (.095, .16, height),
                          (_m(g, _s(g, _half(g, length), .07), x), 0., _half(g, height)), label + " endpost"))
    return g.join(parts, label)


def _podium(collection, mats):
    g = C.graph(2)
    p = C.parameters(g, 2)
    w = C.clamp(g, p["w"], 22., 70., "Supported podium width")
    d = C.clamp(g, p["d"], 17., 46., "Supported podium depth")
    fh = C.clamp(g, p["fh"], 2.8, 4.2, "Tower floor height")
    floors = C.clamp(g, p["floors"], 6., 60., "Total podium-tower floors")
    variant = C.structure_choice(g, 2, 3)
    setback = g.math("COMPARE", variant, 1.)
    mechanical = g.math("COMPARE", variant, 2.)
    # The footprint is fixed. Only a coherent top-floor/roof/facade package
    # changes, with the occupied floor count preserved by the inset tier.
    upper_floors = g.switch("FLOAT", setback, 0., 2.)
    tf = _s(g, _s(g, floors, 2.), upper_floors)
    pfh = _m(g, fh, 1.3125)
    ph = _m(g, pfh, 2.)
    th = _a(g, ph, _m(g, tf, fh))
    su = g.inp.outputs["Surface Seed"]
    tw = _m(g, w, .60)
    td = _m(g, d, .54)
    cy = _m(g, d, .0875)
    tower_pitch = C.clamp(g, _div(g, tw, p["units"]), 2.5, 3.7, "Safe fine tower bay density")
    crown_scale = C.clamp(g, p["rise"], .6, 1.4, "Coordinated crown height")
    cw = _m(g, tw, .22)
    cd = C.clamp(g, _m(g, d, .058), 1.15, 1.8, "Rear spine depth")
    wh, dh, twh, tdh, cwh = (_half(g, v) for v in (w, d, tw, td, cw))
    ymin, ymax = _s(g, cy, tdh), _a(g, cy, tdh)
    spine_back = _a(g, ymax, cd)
    spine_h = _m(g, fh, _a(g, .57, upper_floors))
    spine_top = _a(g, th, spine_h)
    opening = (.10, .90, .22, .87)
    walls, surface, hosts = [], [], []
    # A single podium uses wide storefront hosts; tower bays are independent.
    for span, origin, angle, tag in (
            (w, (0., _n(g, dh), 0.), 0., "street"),
            (w, (0., dh, 0.), math.pi, "rear"),
            (d, (wh, 0., 0.), math.pi / 2., "right"),
            (d, (_n(g, wh), 0., 0.), -math.pi / 2., "left")):
        a, b, c = _facade(g, collection, mats, span, pfh, 2, 4.4, origin, angle,
                          "Podium " + tag, opening=(.12, .88, .14, .79),
                          door_index=3 if tag == "street" else None)
        walls.append(a); surface.append(b); hosts.append(c)
    # The rear elevation is interrupted by the attached service spine.
    rear_span = _half(g, _s(g, tw, cw))
    rear_center = _half(g, _a(g, twh, cwh))
    tower_sides = [(tw, (0., ymin, ph), 0., "street"),
                   (td, (twh, cy, ph), math.pi / 2., "right"),
                   (td, (_n(g, twh), cy, ph), -math.pi / 2., "left"),
                   (rear_span, (_n(g, rear_center), ymax, ph), math.pi, "rear left"),
                   (rear_span, (rear_center, ymax, ph), math.pi, "rear right")]
    expression = g.math("FLOOR", C.random(g, su, 2150, 0., 2.99))
    for span, origin, angle, tag in tower_sides:
        a, b, c = _facade(g, collection, mats, span, fh, tf, tower_pitch, origin, angle,
                          "Tower " + tag, opening=opening)
        walls.append(a); surface.append(b); hosts.append(c)
        surface.append(_decorate_facade(g, mats, span, fh, tf, tower_pitch, origin, angle,
                                        expression, "Tower " + tag))
    # Narrow spine windows and blank core returns use their own host family.
    a, b, c = _facade(g, collection, mats, cw, fh, tf, 1.7,
                      (0., spine_back, ph), math.pi, "Rear circulation spine",
                      opening=(.27, .73, .27, .85), bays=2)
    walls.append(a); surface.append(b); hosts.append(c)
    for sign in (-1., 1.):
        walls += [_wall(g, mats, "wall", cd, _s(g, th, ph),
                        (_m(g, cwh, sign), _a(g, ymax, _half(g, cd)), ph),
                        sign * math.pi / 2., "Spine lower side", steps=tf),
                  _wall(g, mats, "wall", cd, spine_h,
                        (_m(g, cwh, sign), _a(g, ymax, _half(g, cd)), th),
                        sign * math.pi / 2., "Spine crown side")]
    walls += [_wall(g, mats, "wall", cw, spine_h, (0., spine_back, th), math.pi, "Spine top rear", segments=2),
              _wall(g, mats, "wall", cw, spine_h, (0., ymax, th), 0., "Spine top front")]
    # Filling the actual wall loops at ph yields only the usable terrace
    # outside the inset tower and attached spine, including their setbacks.
    # A roof access hut belongs to the roof boundary, not to a solid below it.
    hw = _m(g, tw, g.switch("FLOAT", setback,
                             g.switch("FLOAT", mechanical, .31, .56), .74))
    hd = _m(g, td, g.switch("FLOAT", setback,
                             g.switch("FLOAT", mechanical, .36, .62), .68))
    hh = g.switch("FLOAT", setback,
                   _m(g, _m(g, fh, g.switch("FLOAT", mechanical, .73, 1.55)), crown_scale),
                   _m(g, fh, 2.))
    hy = _a(g, cy, _m(g, td, .035))
    hx0, hx1 = _n(g, _half(g, hw)), _half(g, hw)
    hy0, hy1 = _s(g, hy, _half(g, hd)), _a(g, hy, _half(g, hd))
    # The inset state is two occupied storeys with its own window domain.
    # The ordinary and mechanical crowns use a compatible roof-access door.
    aa, bb, cc = _facade(g, collection, mats, hw, hh, 1, hw, (0., hy0, th), 0.,
                         "Roof access door", opening=(.37, .63, .04, .90), kind="door", bays=1)
    a2, b2, c2 = _facade(g, collection, mats, hw, fh, 2, tower_pitch,
                         (0., hy0, th), 0., "Inset occupied top front", opening=opening)
    a, b, c = (g.switch("GEOMETRY", setback, x, y, "Coherent inset front " + name)
               for x, y, name in ((aa, a2, "wall"), (bb, b2, "frame"), (cc, c2, "hosts")))
    walls.append(a); surface.append(b); hosts.append(c)
    for span, origin, angle, name in ((hw, (0., hy1, th), math.pi, "back"),
                                    (hd, (hx1, hy, th), math.pi / 2., "right"),
                                    (hd, (hx0, hy, th), -math.pi / 2., "left")):
        plain = _wall(g, mats, "wall", span, hh, origin, angle, "Roof access " + name)
        va, vb, vc = _facade(g, collection, mats, span, fh, 2, tower_pitch,
                             origin, angle, "Inset occupied top " + name, opening=opening)
        walls.append(g.switch("GEOMETRY", setback, plain, va, "Inset top side wall"))
        surface.append(g.switch("GEOMETRY", setback, None, vb, "Inset top side glazing"))
        hosts.append(g.switch("GEOMETRY", setback, None, vc, "Inset top side hosts"))
    shell = _stepped_shell(g, walls, mats,
                           [(0., "base", True), (ph, "roof", False), (th, "roof", False),
                            (spine_top, "roof", False), (_a(g, th, hh), "roof", False)],
                           "Weld continuous podium tower exterior")
    essential = []
    # Ordinary and inset towers keep restrained floor fascias. The machine
    # crown state uses broad horizontal sunbreaks every third floor, a large
    # scale facade organization rather than small roof-screen perturbations.
    ring = _rim(g, mats, "trim", _a(g, tw, .18), _a(g, td, .18), 0., .14, .18,
                label="Restrained tower floor fascia")
    essential.append(_transform(g, _levels(g, ring, _a(g, tf, 1.), fh, ph,
                                           "Tower floor fascias"), (0., cy, 0.), label="Tower fascia datum"))
    shade = _rim(g, mats, "trim", _a(g, tw, 1.55), _a(g, td, 1.55), 0., .30, .83,
                 label="Deep grouped horizontal sunbreak")
    shade = _transform(g, _levels(g, shade, g.math("CEIL", _div(g, tf, 3.)),
                                  _m(g, fh, 3.), _a(g, ph, fh), "Threefloor sunbreak register"),
                       (0., cy, 0.), label="Supported grouped sunbreak datum")
    essential.append(g.switch("GEOMETRY", mechanical, None, shade, "Machine crown facade package"))
    inset_fascia = _rim(g, mats, "trim", _a(g, hw, .20), _a(g, hd, .20),
                        0., .17, .18, label="Inset occupied top fascia")
    inset_fascia = _transform(g, _levels(g, inset_fascia, 3, fh, th,
                                         "Inset twofloor fascias"), (0., hy, 0.))
    essential.append(g.switch("GEOMETRY", setback, None, inset_fascia, "Inset fascia package"))
    for x in (-.493, -.16, .16, .493):
        essential.append(_box(g, mats, "trim", (.23, .32, _s(g, th, ph)),
                              (_m(g, tw, x), _s(g, ymin, .13), _half(g, _a(g, th, ph))), "Paired fullheight pier"))
    podium_ring = _rim(g, mats, "secondarywall", _a(g, w, .40), _a(g, d, .40),
                       0., .23, .26, label="Podium fascia")
    essential.append(_levels(g, podium_ring, 2, pfh, pfh, "Podium fascia levels"))
    canopy_depth = 2.20
    canopy = _box(g, mats, "secondarywall", (_a(g, w, .48), canopy_depth, .26),
                  (0., _s(g, _n(g, dh), _half(g, canopy_depth)), _s(g, pfh, .25)), "Supported street canopy")
    essential.append(canopy)
    post_count = _a(g, _bays(g, w, 4.4), 1.)
    post_pitch = _div(g, w, _s(g, post_count, 1.))
    post = _box(g, mats, "secondarywall", (.24, .28, _s(g, pfh, .43)),
                (0., 0., _half(g, _s(g, pfh, .43))), "Canopy bearing pier")
    essential.append(_repeat(g, post, post_count, (post_pitch, 0., 0.),
                              start=(_n(g, wh), _s(g, _n(g, dh), _m(g, canopy_depth, .80)), .12), label="Canopy structural bay supports"))
    essential += [_rim(g, mats, "secondarywall", _a(g, w, .08), _a(g, d, .08),
                       ph, 1.04, .20, label="Usable podium terrace guard"),
                  _rim(g, mats, "trim", _a(g, tw, .22), _a(g, td, .22), th, .78, .21,
                       origin=(0., cy, 0.), label="Tower roof or setback terrace parapet")]
    upper_rim = _rim(g, mats, "trim", _a(g, hw, .16), _a(g, hd, .16), _a(g, th, hh), .62, .18,
                     origin=(0., hy, 0.), label="Inset and mechanical crown roof parapet")
    essential.append(g.switch("GEOMETRY", g.boolean("OR", setback, mechanical), None, upper_rim,
                               "Raised crown roof boundary"))
    # Two plant banks are always roof-supported and clear of the access hut.
    plant = _plant(g, mats)
    raised_plant = g.boolean("OR", setback, mechanical)
    plant_roof = g.switch("FLOAT", raised_plant, th, _a(g, th, hh))
    plant_width = g.switch("FLOAT", raised_plant, tw, hw)
    plant_depth = g.switch("FLOAT", raised_plant, td, hd)
    plant_center_y = g.switch("FLOAT", raised_plant, cy, hy)
    for sign in (-1., 1.):
        px = _m(g, plant_width, g.switch("FLOAT", raised_plant, sign * .31, sign * .25))
        for yy in (-.20, .20):
            py = _a(g, plant_center_y, _m(g, plant_depth, yy))
            essential.append(_transform(g, plant, (px, py, plant_roof), label="Resolved crown roof plant bank"))
            hosts.append(C.host(g, g.vector(px, py, plant_roof), 5,
                                2300 + (1 if sign > 0 else 0) * 2 + (1 if yy > 0 else 0),
                                g.vector(2.3, 1.7, 1.23)))
    screen_h = _m(g, g.switch("FLOAT", setback,
                             g.switch("FLOAT", mechanical, 1.72, 1.35), .86), crown_scale)
    for yy in (-.365, .365):
        essential.append(_transform(g, _screen(g, mats, _m(g, plant_width, .86), screen_h, "Crown long screen"),
                                     (0., _a(g, plant_center_y, _m(g, plant_depth, yy)), plant_roof), label="Screen roof bearing"))
    for xx in (-.43, .43):
        essential.append(_transform(g, _screen(g, mats, _m(g, plant_depth, .73), screen_h, "Crown short screen"),
                                     (_m(g, plant_width, xx), plant_center_y, plant_roof), rotation=(0., 0., math.pi / 2.), label="Screen roof return"))
    # Terrace furniture is constrained to the front setback, independent of
    # tower proportions; it cannot enter the tower occupancy.
    terrace_depth = _s(g, ymin, _n(g, dh))
    terrace_y = _a(g, _n(g, dh), _m(g, terrace_depth, .56))
    furnishing = True
    for xx in (-.34, .34):
        plan = g.join([_box(g, mats, "secondarywall", (2.4, 1.7, .60),
                           (_m(g, w, xx), terrace_y, _a(g, ph, .30)), "Terrace planter rim"),
                       _box(g, mats, "wood", (2.0, 1.32, .50),
                           (_m(g, w, xx), terrace_y, _a(g, ph, .85)), "Stylized restrained roof planting")])
        essential.append(g.switch("GEOMETRY", furnishing, None, plan, "Coordinated usable terrace"))
        terrace_host = C.host(g, g.vector(_m(g, w, xx), terrace_y, ph), 6,
                              2400 + (1 if xx > 0 else 0), g.vector(2.4, 1.7, 1.1))
        hosts.append(g.switch("GEOMETRY", furnishing, None, terrace_host,
                              "Occupied terrace support host"))
    # Cedar louvres stay above storefront glazing, not on tower facade hosts.
    slats = _box(g, mats, "wood", (.115, .24, .48), (0., 0., 0.), "Upper podium cedar slat")
    screen = _repeat(g, slats, _bays(g, w, .38), (.38, 0., 0.),
                      start=(_a(g, _n(g, wh), .32), _s(g, _n(g, dh), .17), _s(g, ph, .53)), label="Cedar storefront head screen")
    surface.append(screen)
    tree = C.finish(g, 2, shell, g.join(essential, "Podium tower essential structure"),
                    g.join(surface, "Podium tower surface expressions"), g.join(hosts, "Podium tower semantic hosts"),
                    state={"width": w, "depth": d, "floors": floors, "floor_height": fh,
                           "tower_width": tw, "tower_depth": td, "tower_center_y": cy,
                           "tower_front": ymin, "tower_back": ymax,
                           "spine_width": cw, "spine_depth": cd, "spine_back": spine_back,
                           "spine_top": spine_top, "podium_height": ph,
                           "tower_top": th, "tower_floors": tf, "canopy_depth": canopy_depth,
                           "access_width": hw, "access_depth": hd, "access_center_y": hy,
                           "access_height": hh, "terrace_y": terrace_y,
                           "terrace_furnished": furnishing,
                           "upper_occupied_floors": upper_floors,
                           "top_width": g.switch("FLOAT", setback, tw, hw),
                           "top_depth": g.switch("FLOAT", setback, td, hd),
                           "occupied_roof_level": g.switch("FLOAT", setback, th, _a(g, th, hh)),
                           "plant_roof_level": plant_roof,
                           "crown_roof_level": _a(g, th, hh),
                           "grouped_sunbreaks": mechanical})
    tree["pcg_typology"] = IDS[2]
    tree["pcg_rules"] = "Fixed supported single tower; coherent fullheight / inset top two floors / mechanical crown and grouped sunbreaks; resolved roof-supported plant hosts"
    tree["pcg2_structure_options"] = json.dumps(["FULLHEIGHT_PLAIN_TOWER", "INSET_TWO_FLOOR_TOP", "MECHANICAL_CROWN_GROUPED_SUNBREAKS"])
    return tree


def _slab(collection, mats):
    g = C.graph(5)
    p = C.parameters(g, 5)
    w = C.clamp(g, p["w"], 19., 65., "Thin slab width")
    d = C.clamp(g, p["d"], 7.2, _m(g, w, .39), "Thin slab depth hierarchy")
    fh = C.clamp(g, p["fh"], 2.7, 3.6, "Residential slab floor height")
    nf = C.clamp(g, p["floors"], 6., 45., "Supported residential slab floors")
    gf = _m(g, fh, 1.266666667)
    rf = _s(g, nf, 1.)
    top = _a(g, gf, _m(g, rf, fh))
    su = g.inp.outputs["Surface Seed"]
    variant = C.structure_choice(g, 5, 3)
    continuous = g.math("COMPARE", variant, 0.)
    vertical_groups = g.math("COMPARE", variant, 1.)
    threefloor_bands = g.math("COMPARE", variant, 2.)
    wh, dh = _half(g, w), _half(g, d)
    cw = _m(g, w, .155)
    cd = _m(g, d, .395)
    nw, nd = _m(g, w, .048), _m(g, d, .086)
    core_x0, core_x1 = _s(g, wh, cw), wh
    core_back = _a(g, dh, cd)
    core_top = _a(g, top, _m(g, fh, 1.20))
    left_end = _a(g, _n(g, wh), nw)
    pair_hint = C.clamp(g, _m(g, p["units"], .4), 3., 8., "Dwelling pair density hint")
    pair_capacity = g.math("FLOOR", _div(g, w, 5.8))
    front_bays = _m(g, g.math("MINIMUM", g.math("ROUND", pair_hint), pair_capacity), 2.)
    cell = _div(g, w, front_bays)
    pair_count = _div(g, front_bays, 2.)
    # Balcony organization is a complete facade package. The side core,
    # dwelling grid and depth remain fixed across all three states.
    phase = False
    balcony_depth = 1.36
    expression = g.math("FLOOR", C.random(g, su, 5150, 0., 2.99))
    walls, surface, hosts, essential = [], [], [], []
    # A taller ground/lobby register is distinct from residential floors.
    a, b, c = _facade(g, collection, mats, w, gf, 1, cell, (0., _n(g, dh), 0.), 0.,
                      "Slab ground lobby", opening=(.14, .86, .18, .81), bays=front_bays,
                      door_index=_s(g, front_bays, 1.))
    walls.append(a); surface.append(b); hosts.append(c)
    # The single-floor door/window cells share their perimeter. Partitioning
    # the residential domain into three residue classes makes doors and
    # balconies agree even for a final partial three-floor group.
    first_x = _a(g, _n(g, wh), _half(g, cell))
    for ordinal in (0., 1.):
        a0, b0, c0 = _facade(g, collection, mats, cell, fh, 1, cell, (0., 0., 0.), 0.,
                            "Slab paired window " + str(int(ordinal)), opening=(.13, .87, .23, .83), bays=1)
        a1, b1, c1 = _facade(g, collection, mats, cell, fh, 1, cell, (0., 0., 0.), 0.,
                            "Slab balcony door " + str(int(ordinal)), opening=(.13, .87, .04, .83), kind="door", bays=1)
        start = (_a(g, first_x, _m(g, cell, ordinal)), _n(g, dh), gf)
        for residue in range(3):
            selected_group = g.boolean("OR", continuous,
                                       vertical_groups if ordinal == 0. else False)
            balcony_condition = g.boolean("OR", selected_group,
                                            threefloor_bands if residue == 0 else False)
            group_count = g.math("CEIL", _div(g, _s(g, rf, float(residue)), 3.))
            group_start = (start[0], start[1], _a(g, gf, _m(g, fh, float(residue))))
            for destination, no, yes, tag in ((walls, a0, a1, "wall"), (surface, b0, b1, "frame"), (hosts, c0, c1, "host")):
                geo = g.switch("GEOMETRY", balcony_condition, no, yes, "Balcony/window compatible " + tag)
                row = _repeat(g, geo, pair_count, (_m(g, cell, 2.), 0., 0.), label="Paired residential " + tag)
                destination.append(_repeat(g, row, group_count, (0., 0., _m(g, fh, 3.)), start=group_start,
                                            label="Exact occupied residue domain " + tag))
        mullion = _surface_bay(g, mats, cell, fh, expression, "Slab paired facade")
        surface.append(_repeat(g, _levels(g, mullion, rf, fh, 0., "Slab mullion floors"),
                                pair_count, (_m(g, cell, 2.), 0., 0.), start=start, label="Paired surface mullions"))
        sill = _m(g, fh, .04)
        balcony = [_box(g, mats, "trim", (_m(g, cell, .88), balcony_depth, .22),
                        (0., _n(g, _m(g, balcony_depth, .47)), _s(g, sill, .11)), "Balcony slab / door datum"),
                   _box(g, mats, "secondarywall", (_m(g, cell, .88), .14, .85),
                        (0., _n(g, _s(g, balcony_depth, .08)), _a(g, sill, .445)), "Balcony concrete parapet"),
                   _box(g, mats, "metal", (_m(g, cell, .83), .075, .075),
                        (0., _n(g, _s(g, balcony_depth, .08)), _a(g, sill, 1.02)), "Balcony handrail")]
        for xx in (-.416, .416):
            balcony.append(_box(g, mats, "trim", (.14, _s(g, balcony_depth, .08), _m(g, fh, .77)),
                                (_m(g, cell, xx), _n(g, _m(g, balcony_depth, .48)), _a(g, sill, _m(g, fh, .385))), "Balcony fulldepth cheek"))
            balcony.append(_box(g, mats, "metal", (.065, .075, .22),
                                (_m(g, cell, xx), _n(g, _s(g, balcony_depth, .08)), _a(g, sill, .91)), "Balcony upper rail stanchion"))
        balcony = g.switch("GEOMETRY", vertical_groups if ordinal == 0. else False,
                            None, g.join(balcony, "Compatible complete balcony"), "Vertical balcony column package")
        essential.append(_repeat(g, _levels(g, balcony, rf, fh, 0., "Balcony floor domain"), pair_count,
                                  (_m(g, cell, 2.), 0., 0.), start=start, label="Vertical grouped balcony domain"))
    # Continuous galleries have one uninterrupted slab and guard per row;
    # they are not a row of small separated cantilevers. End returns and
    # repeated rail posts close every exposed edge.
    sill = _m(g, fh, .04)
    fullspan = _s(g, w, .24)
    continuous_parts = [
        _box(g, mats, "trim", (fullspan, balcony_depth, .22),
             (0., _n(g, _m(g, balcony_depth, .47)), _s(g, sill, .11)), "Continuous fullwidth balcony floor"),
        _box(g, mats, "secondarywall", (fullspan, .14, .85),
             (0., _n(g, _s(g, balcony_depth, .08)), _a(g, sill, .445)), "Continuous fullwidth concrete guard"),
        _box(g, mats, "metal", (fullspan, .075, .075),
             (0., _n(g, _s(g, balcony_depth, .08)), _a(g, sill, 1.02)), "Continuous fullwidth handrail")]
    for sign in (-1., 1.):
        endx = _m(g, _s(g, wh, .17), sign)
        continuous_parts += [
            _box(g, mats, "secondarywall", (.14, _s(g, balcony_depth, .08), .85),
                 (endx, _n(g, _m(g, balcony_depth, .48)), _a(g, sill, .445)), "Continuous balcony end guard"),
            _box(g, mats, "metal", (.075, _s(g, balcony_depth, .08), .075),
                 (endx, _n(g, _m(g, balcony_depth, .48)), _a(g, sill, 1.02)), "Continuous balcony end handrail")]
    post = _box(g, mats, "metal", (.065, .075, .24),
                (0., _n(g, _s(g, balcony_depth, .08)), _a(g, sill, .91)), "Continuous balcony rail post")
    rail_pitch = _div(g, _s(g, w, .34), front_bays)
    continuous_parts.append(_repeat(g, post, _a(g, front_bays, 1.), (rail_pitch, 0., 0.),
                                    start=(_a(g, _n(g, wh), .17), 0., 0.), label="Continuous balcony guarded bay posts"))
    support = _box(g, mats, "trim", (.16, _s(g, balcony_depth, .08), .20),
                   (0., _n(g, _m(g, balcony_depth, .45)), _s(g, sill, .30)), "Continuous balcony cantilever rib")
    continuous_parts.append(_repeat(g, support, _s(g, pair_count, 1.), (_m(g, cell, 2.), 0., 0.),
                                    start=(_a(g, _n(g, wh), _m(g, cell, 2.)), 0., 0.), label="Continuous balcony structural ribs"))
    continuous_row = g.join(continuous_parts, "Complete fullwidth balcony row")
    whole_stack = _transform(g, _levels(g, continuous_row, rf, fh, gf, "Continuous balconies every occupied floor"),
                             (0., _n(g, dh), 0.))
    grouped_stack = _transform(g, _levels(g, continuous_row, g.math("CEIL", _div(g, rf, 3.)),
                                          _m(g, fh, 3.), gf, "Continuous balcony bands every third occupied floor"),
                               (0., _n(g, dh), 0.))
    essential += [g.switch("GEOMETRY", continuous, None, whole_stack, "Continuous horizontal balcony package"),
                  g.switch("GEOMETRY", threefloor_bands, None, grouped_stack, "Interrupted threefloor balcony package")]
    # Rear wall is the clear facade BETWEEN cores. Neither core is modeled as
    # a freely lowered side wing, and no hidden shared rear wall is emitted.
    rear_span, rear_center = _s(g, core_x0, left_end), _half(g, _a(g, core_x0, left_end))
    a, b, c = _facade(g, collection, mats, rear_span, fh, rf, 3.6,
                      (rear_center, dh, gf), math.pi, "Rear residential between cores",
                      opening=(.15, .85, .24, .79))
    walls.append(a); surface.append(b); hosts.append(c)
    walls.append(_wall(g, mats, "wall", rear_span, gf, (rear_center, dh, 0.), math.pi, "Rear ground register", segments=_bays(g, rear_span, 3.6)))
    # End facades consist of only the exposed plane, with core extension
    # separately parameterized and consistently attached for the whole height.
    for sign, tag in ((-1., "left"), (1., "right")):
        a, b, c = _facade(g, collection, mats, d, fh, rf, 3.4,
                          (_m(g, wh, sign), 0., gf), sign * math.pi / 2., "Slab " + tag + " end",
                          opening=(.36, .64, .26, .79), bays=2)
        walls.append(a); surface.append(b); hosts.append(c)
        walls.append(_wall(g, mats, "wall", d, gf, (_m(g, wh, sign), 0., 0.), sign * math.pi / 2., "End ground register", segments=2))
    # Main attached core has its own deep slit family and rooftop extension.
    core_cx = _half(g, _a(g, core_x0, core_x1))
    a, b, c = _facade(g, collection, mats, cw, fh, rf, 1.5,
                      (core_cx, core_back, gf), math.pi, "Fullheight service core",
                      opening=(.33, .67, .22, .83), bays=3)
    walls.append(a); surface.append(b); hosts.append(c)
    a, b, c = _facade(g, collection, mats, cw, gf, 1, cw,
                      (core_cx, core_back, 0.), math.pi, "Rear service entry",
                      opening=(.16, .84, .04, .70), kind="door", bays=3)
    walls.append(a); surface.append(b); hosts.append(c)
    for x, sign in ((core_x0, -1.), (core_x1, 1.)):
        walls += [_wall(g, mats, "wall", cd, gf,
                        (x, _a(g, dh, _half(g, cd)), 0.), sign * math.pi / 2., "Core ground side"),
                  _wall(g, mats, "wall", cd, _m(g, rf, fh),
                        (x, _a(g, dh, _half(g, cd)), gf), sign * math.pi / 2., "Main core residential side", steps=rf),
                  _wall(g, mats, "wall", cd, _s(g, core_top, top),
                        (x, _a(g, dh, _half(g, cd)), top), sign * math.pi / 2., "Main core crown side")]
    walls += [_wall(g, mats, "wall", cw, _s(g, core_top, top), (core_cx, core_back, top), math.pi, "Core crown rear", segments=3),
              _wall(g, mats, "wall", cw, _s(g, core_top, top), (core_cx, dh, top), 0., "Core crown front")]
    # Narrow secondary core completes the end of the three-floor rear bands.
    ncx, nback = _a(g, _n(g, wh), _half(g, nw)), _a(g, dh, nd)
    a, b, c = _facade(g, collection, mats, nw, fh, rf, nw,
                      (ncx, nback, gf), math.pi, "Secondary core narrow slits",
                      opening=(.28, .72, .26, .81), bays=1)
    walls.append(a); surface.append(b); hosts.append(c)
    walls += [_wall(g, mats, "wall", nw, gf, (ncx, nback, 0.), math.pi, "Secondary core ground"),
              _wall(g, mats, "wall", nd, gf, (_n(g, wh), _a(g, dh, _half(g, nd)), 0.), -math.pi / 2., "Secondary core outer ground"),
              _wall(g, mats, "wall", nd, _m(g, rf, fh), (_n(g, wh), _a(g, dh, _half(g, nd)), gf), -math.pi / 2., "Secondary core outer return", steps=rf),
              _wall(g, mats, "wall", nd, gf, (left_end, _a(g, dh, _half(g, nd)), 0.), math.pi / 2., "Secondary core inner ground"),
              _wall(g, mats, "wall", nd, _m(g, rf, fh), (left_end, _a(g, dh, _half(g, nd)), gf), math.pi / 2., "Secondary core inner return", steps=rf)]
    # Roof access hut removes exactly its footprint from the slab roof.
    hw, hd, hy, hh = (_m(g, w, .20), _m(g, d, .39), _m(g, d, .145),
                      _m(g, _m(g, fh, .78), C.clamp(g, p["rise"], .6, 1.4, "Slab crown height")))
    hx0, hx1 = _n(g, _half(g, hw)), _half(g, hw)
    hy0, hy1 = _s(g, hy, _half(g, hd)), _a(g, hy, _half(g, hd))
    a, b, c = _facade(g, collection, mats, hw, hh, 1, hw,
                      (0., hy0, top), 0., "Slab roof access", opening=(.37, .63, .04, .90), kind="door", bays=1)
    walls.append(a); surface.append(b); hosts.append(c)
    walls += [_wall(g, mats, "wall", hw, hh, (0., hy1, top), math.pi, "Slab hut rear"),
              _wall(g, mats, "wall", hd, hh, (hx1, hy, top), math.pi / 2., "Slab hut right"),
              _wall(g, mats, "wall", hd, hh, (hx0, hy, top), -math.pi / 2., "Slab hut left")]
    # Actual union-footprint loops close the ground and each stepped roof;
    # hut and core occupancy remove their regions from the corresponding cap.
    shell = _stepped_shell(g, walls, mats,
                           [(0., "base", True), (top, "roof", False),
                            (core_top, "roof", False), (_a(g, top, hh), "roof", False)],
                           "Weld slab and attached cores exterior")
    # Concrete fascias always register at floor datums. Crosswalls define
    # paired dwellings independently of the individual window expression.
    ring = _rim(g, mats, "trim", _a(g, w, .28), _a(g, d, .22), 0., .27, .20, label="Concrete slab floor fascia")
    essential.append(_levels(g, ring, _a(g, rf, 1.), fh, gf, "Concrete fascia floor domain"))
    crosswall = _box(g, mats, "trim", (.23, .34, _s(g, top, gf)),
                     (0., _s(g, _n(g, dh), .11), _half(g, _a(g, top, gf))), "Paired dwelling crosswall")
    essential.append(_repeat(g, crosswall, _a(g, pair_count, 1.), (_m(g, cell, 2.), 0., 0.),
                              start=(_n(g, wh), 0., 0.), label="Paired concrete crosswall cadence"))
    for x in (core_x0, core_x1):
        essential.append(_box(g, mats, "trim", (.21, .22, core_top),
                              (x, _a(g, core_back, .07), _half(g, core_top)), "Core continuous upright"))
    # ceil((floors-1)/3) includes the final residual residential group. Each
    # band starts on a real occupied floor; no extra band is above the roof.
    gallery_count = g.math("CEIL", _div(g, rf, 3.), label="Include final partial three-floor access group")
    gy = _a(g, dh, .47)
    gallery = g.join([
        _box(g, mats, "trim", (rear_span, 1.02, .24), (rear_center, gy, -.12), "Rear grouped band floor"),
        _box(g, mats, "secondarywall", (rear_span, .14, .75), (rear_center, _a(g, dh, .96), .39), "Rear grouped band parapet"),
        _box(g, mats, "metal", (rear_span, .075, .075), (rear_center, _a(g, dh, .96), .98), "Rear grouped band handrail")], "Rear threefloor band assembly")
    essential.append(_levels(g, gallery, gallery_count, _m(g, fh, 3.), gf, "Rear grouped access floor domain with remainder"))
    brackets = _box(g, mats, "trim", (.15, .74, .13), (0., _a(g, dh, .34), -.32), "Rear band support bracket")
    brace_count = _bays(g, rear_span, 3.4)
    brace_step = _div(g, rear_span, brace_count)
    bracket_row = _repeat(g, brackets, brace_count, (brace_step, 0., 0.),
                           start=(_a(g, left_end, _half(g, brace_step)), 0., 0.), label="Rear band supports")
    essential.append(_levels(g, bracket_row, gallery_count, _m(g, fh, 3.), gf, "Rear bracket grouped floor domain"))
    essential += [_rim(g, mats, "trim", _a(g, w, .20), _a(g, d, .20), top, .90, .22, label="Slab flat roof parapet"),
                  _rim(g, mats, "trim", _a(g, cw, .15), _a(g, cd, .12), core_top, .47, .20,
                       origin=(core_cx, _a(g, dh, _half(g, cd)), 0.), label="Core crown rim")]
    plant = _plant(g, mats, "Slab low roof plant")
    for xx in (-.27, .27):
        essential.append(_transform(g, plant, (_m(g, w, xx), _m(g, d, .13), top), label="Slab plant roof bearing"))
        hosts.append(C.host(g, g.vector(_m(g, w, xx), _m(g, d, .13), top), 5,
                            5300 + (1 if xx > 0 else 0), g.vector(2.3, 1.7, 1.23)))
        screen = _screen(g, mats, 3.8, 1.38, "Slab low plant screen")
        for yy in (-.01, .27):
            essential.append(_transform(g, screen, (_m(g, w, xx), _m(g, d, yy), top), label="Roof-cleared plant screen"))
    entrance_x = _s(g, wh, _half(g, cell))
    essential.append(_box(g, mats, "trim", (_m(g, cell, 1.16), 1.88, .20),
                          (entrance_x, _s(g, _n(g, dh), .89), _m(g, gf, .85)), "Main slab entry canopy"))
    for xx in (-.48, .48):
        essential.append(_box(g, mats, "metal", (.15, .15, _m(g, gf, .79)),
                              (_a(g, entrance_x, _m(g, cell, xx)), _s(g, _n(g, dh), 1.56), _m(g, gf, .395)), "Lobby canopy bearing pier"))
    essential.append(_box(g, mats, "trim", (_m(g, cw, .64), 1.30, .18),
                          (core_cx, _a(g, core_back, .60), _m(g, gf, .72)), "Rear service entry canopy"))
    # The attached service side is fixed; no frame seed or whole-body mirror
    # remains. Middle-layer choices change the actual door/balcony domain.
    mirror = False
    essent = g.join(essential, "Slab essential structure")
    surf = g.join(surface, "Slab surface expressions")
    host = g.join(hosts, "Slab semantic hosts")
    tree = C.finish(g, 5, shell, essent, surf, host,
                    state={"width": w, "depth": d, "floors": nf, "floor_height": fh,
                           "ground_height": gf, "slab_depth": d,
                           "core_width": cw, "core_depth": cd, "core_top": core_top,
                           "core_center_x": core_cx,
                           "core_back": core_back, "secondary_core_width": nw,
                           "secondary_core_depth": nd,
                           "roof_level": top, "balcony_phase": phase, "balcony_depth": balcony_depth,
                           "gallery_groups": gallery_count, "mirrored_service_side": mirror,
                           "access_width": hw, "access_depth": hd, "access_center_y": hy,
                           "access_height": hh,
                           "balcony_organization": variant,
                           "balcony_column_stride": g.switch("FLOAT", vertical_groups, 1., 2.),
                           "balcony_floor_stride": g.switch("FLOAT", threefloor_bands, 1., 3.),
                           "continuous_balcony_bands": g.boolean("OR", continuous, threefloor_bands)})
    tree["pcg_typology"] = IDS[5]
    tree["pcg_rules"] = "Fixed thin slab and attached service core; coherent continuous / vertical grouped / threefloor interrupted balcony domains; doors and complete guards follow occupied levels"
    tree["pcg2_structure_options"] = json.dumps(["CONTINUOUS_ALL_FLOOR_BALCONIES", "VERTICAL_GROUPED_BALCONIES", "INTERRUPTED_THREE_FLOOR_BALCONY_BANDS"])
    return tree


def build_profiles(collection, palettes):
    """Return the two strictly separate, live tower node groups."""
    return {2: _podium(collection, palettes[2]), 5: _slab(collection, palettes[5])}
