"""Finite ordinary-tower structure grammar with two independent seed domains.

Only creates new local datablocks.  The authored stepped carriers are analytical
outer boundaries, never a stack of overlapping storey or tower cubes.  Local
facade spans deliberately bypass the whole-building width/depth clamp.
"""
import json
import math

import bpy
import bmesh

import expand_building_pcg as ex
import pcg_tower_variation as old
import pcg_structure_core as core


SCHEMA = "pcg.tower-structure.v1"
FACADE_ROLE = 1
BAND_ROLE = 7
SERVICE_ROLE = 6
MECHANICAL_ROLE = 8


def candidates():
    """Local options, rather than a catalogue of finished buildings."""
    return [dict(id=1 + setback * 6 + mechanical * 3 + density,
                 roof=3, bay=0, balcony=0, wing=0,
                 setback=setback, mechanical=mechanical, density=density,
                 weight=(4 if not setback else 3) * (3 if not mechanical else 2),
                 min_floors=6 if setback else 2,
                 min_width=12. if setback else 8.,
                 min_depth=10. if setback else 6.)
            for setback in (0, 1) for mechanical in (0, 1) for density in (0, 1, 2)]


def _named(g, name, kind="INT"):
    n = g.node("GeometryNodeInputNamedAttribute", name, data_type=kind)
    g.put(n, "Name", name)
    return n.outputs["Attribute"]


def _store(g, geo, name, value, kind="INT", domain="POINT"):
    n = g.node("GeometryNodeStoreNamedAttribute", name, data_type=kind, domain=domain)
    g.put(n, "Geometry", geo); g.put(n, "Name", name); g.put(n, "Value", value)
    return n.outputs["Geometry"]


def _number(g, value):
    return g.switch("FLOAT", value, 0., 1.)


def _parameters(g):
    p = {s.name: s for s in g.inp.outputs}
    for name, lo, hi in (("Width", 8., 120.), ("Depth", 6., 100.),
                         ("Floor Height", 2.5, 6.), ("Floors", 2., 100.)):
        p[name] = g.math("MINIMUM", g.math("MAXIMUM", p[name], lo), hi,
                         "Whole-building supported " + name)
    p["Height"] = ex.mul(g, p["Floors"], p["Floor Height"])
    return p


def _carrier(collection, profile, setback, mechanical):
    """Ordered convex rectangular boundary loops plus shoulder strips."""
    name = f"PCGS_T{profile}_Boundary_s{setback}_m{mechanical}"
    vertices, layer_values, faces, mechanical_faces = [], [], [], []
    # Layer IDs: ground, lower shoulder, upper shoulder, roof, mechanical
    # shoulder and mechanical roof. Paired equal-Z loops form exterior terraces.
    layers = ([0, 1, 2, 3] if setback else [0, 3])
    if mechanical:
        layers += [4, 5]
    for layer in layers:
        for x, y in ((-1., -1.), (1., -1.), (1., 1.), (-1., 1.)):
            vertices.append((x, y, layer)); layer_values.append(layer)
    faces.append((3, 2, 1, 0))
    mechanical_faces.append(False)
    for k in range(len(layers) - 1):
        for i in range(4):
            j = (i + 1) % 4
            faces.append((k * 4 + i, k * 4 + j, (k + 1) * 4 + j, (k + 1) * 4 + i))
            mechanical_faces.append(layers[k] == 4)
    start = (len(layers) - 1) * 4
    faces.append(tuple(start + i for i in range(4)))
    mechanical_faces.append(bool(mechanical))
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.attributes.new("pcgs_tower_layer", "INT", "POINT").data.foreach_set("value", layer_values)
    mesh.attributes.new("pcgs_mechanical_surface", "BOOLEAN", "FACE").data.foreach_set("value", mechanical_faces)
    bm = bmesh.new(); bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh); collection.objects.link(obj)
    obj.hide_render = True; obj.hide_set(True)
    obj["pcg_role"] = "single analytical outer boundary; no internal common walls or floors"
    obj["pcgs_carrier_schema"] = SCHEMA
    return obj


def _boundary(g, p, top, sources, state, palette):
    geo = ex.source(g, sources[0, 0])
    for setback, mechanical in ((0, 1), (1, 0), (1, 1)):
        cond = ex.allof(g, g.math("COMPARE", state["setback"], setback),
                        g.math("COMPARE", state["mechanical"], mechanical))
        geo = g.switch("GEOMETRY", cond, geo, ex.source(g, sources[setback, mechanical]),
                       "Analytical outer-boundary topology")
    # Select positions by layer semantics, not topology index.
    layer = _named(g, "pcgs_tower_layer")
    sign = g.split(g.node("GeometryNodeInputPosition", "Boundary corner signs").outputs["Position"])
    upper = g.math("GREATER_THAN", layer, 1.5)
    mech = g.math("GREATER_THAN", layer, 3.5)
    width = g.switch("FLOAT", upper, p["Width"], top["Width"])
    depth = g.switch("FLOAT", upper, p["Depth"], top["Depth"])
    width = g.switch("FLOAT", mech, width, top["Mechanical Width"])
    depth = g.switch("FLOAT", mech, depth, top["Mechanical Depth"])
    z = old._choose(g, layer, [0., top["Z"], top["Z"], p["Height"], p["Height"],
                               ex.add(g, p["Height"], top["Mechanical Height"])], label="Exterior loop level")
    ycenter = g.switch("FLOAT", mech, 0., top["Mechanical Y"])
    n = g.node("GeometryNodeSetPosition", "Continuous local-span tower shell")
    g.put(n, "Geometry", geo)
    g.put(n, "Position", g.vector(ex.mul(g, sign["X"], ex.mul(g, width, .5)),
                                  ex.add(g, ex.mul(g, sign["Y"], ex.mul(g, depth, .5)), ycenter), z))
    geo = g.material(n.outputs["Geometry"], palette["glass"], "Fixed structural body material")
    machine_mat = g.node("GeometryNodeSetMaterial", "Service-room opaque wall and cap material")
    g.put(machine_mat, "Geometry", geo)
    g.put(machine_mat, "Selection", _named(g, "pcgs_mechanical_surface", "BOOLEAN"))
    g.put(machine_mat, "Material", palette["wall"])
    return machine_mat.outputs["Geometry"]


def _host_attributes(g, points, nominal, identity, role, floor, side, slot,
                     family, orientation=(0., 0., 0.), support=-1, roof=-1):
    """Publish a point domain before any component installation."""
    values = {
        "host_id": identity, "pcg_host_id": identity, "pcg_anchor_id": identity,
        "host_role": role, "unit_id": 0, "floor_id": floor, "facade_id": side,
        "semantic_slot": slot, "support_id": support, "opening_id": identity if role == FACADE_ROLE else -1,
        "roof_plane_id": roof, "allowed_family": family,
    }
    for name, value in values.items():
        points = _store(g, points, name, value)
    for name, value in (("nominal_size", g.vector(*nominal)),
                        ("orientation", g.vector(*orientation)),
                        ("position", g.node("GeometryNodeInputPosition", "Semantic host world position").outputs["Position"])):
        points = _store(g, points, name, value, "FLOAT_VECTOR")
    return _store(g, points, "clearance", .75 if role == SERVICE_ROLE else .15, "FLOAT")


def _facades(g, p, standard, profile, themes, family, density, theme, zbase, segment):
    keys = (("BR_Concrete_Rectangular", "BR_Concrete_Recessed", "BR_Concrete_Chamfered")
            if profile == 4 else ("Common_Curtain_Grid", "Common_Curtain_Horizontal", "Common_Curtain_Vertical"))
    nominal_w, nominal_h = (2.5, 3.25) if profile == 4 else (3., 4.75)
    pitch = old._choose(g, density, [nominal_w * 1.38, nominal_w * 1.15, nominal_w * .90], label="Structural secondary grid pitch")
    sources = []
    for i, key in enumerate(keys):
        geo = old._paint(g, ex.source(g, standard[key]), themes, theme)
        max_y = max(float(v.co.y) for v in standard[key].data.vertices)
        geo = ex.transform(g, geo, (0., -max_y - .025, 0.), label="Sealed cassette outside body datum")
        geo = old._tag(g, geo, "pcgv_variant", i)
        sources.append(geo)
    library = g.node("GeometryNodeGeometryToInstance", "Compatible fixed-host facade variants")
    for source in reversed(sources):
        g.put(library, "Geometry", source)
    geometries, published_hosts = [], []
    for side, span, side_pos, rotation in (
            (0, p["Width"], (0., ex.neg(g, ex.mul(g, p["Depth"], .5)), 0.), 0.),
            (1, p["Width"], (0., ex.mul(g, p["Depth"], .5), 0.), math.pi),
            (2, p["Depth"], (ex.mul(g, p["Width"], .5), 0., 0.), math.pi / 2),
            (3, p["Depth"], (ex.neg(g, ex.mul(g, p["Width"], .5)), 0., 0.), -math.pi / 2)):
        bays = g.math("MAXIMUM", 2., g.math("FLOOR", g.math("DIVIDE", span, pitch)), "Local segment bay capacity")
        cell = g.math("DIVIDE", span, bays)
        row = ex.line(g, bays, (ex.add(g, ex.neg(g, ex.mul(g, span, .5)), ex.mul(g, cell, .5)), 0., 0.),
                      (cell, 0., 0.), "Explicit local columns")
        idx = g.node("GeometryNodeInputIndex", "Column ordinal in explicit line domain").outputs["Index"]
        row = _store(g, row, "semantic_slot", idx)
        levels = ex.line(g, p["Floors"], (0., 0., ex.add(g, zbase, ex.mul(g, p["Floor Height"], .14))),
                         (0., 0., p["Floor Height"]), "Explicit local floor levels")
        level_idx = g.node("GeometryNodeInputIndex", "Floor ordinal in explicit level domain").outputs["Index"]
        floor_base = g.math("ROUND", g.math("DIVIDE", zbase, p["Floor Height"]))
        levels = _store(g, levels, "floor_id", ex.add(g, level_idx, floor_base))
        points = ex.realize(g, ex.repeat(g, row, levels, "Cartesian facade host domain"))
        points = ex.transform(g, points, side_pos, rotation=(0., 0., rotation), label="Semantic facade orientation")
        slot, floor = _named(g, "semantic_slot"), _named(g, "floor_id")
        # Floor / face / local-column grammar address: no evaluated Index identity.
        # All IDs stay below 2^24: GN ShaderNodeMath is single precision and
        # larger arithmetic IDs would alias neighbouring semantic columns.
        identity = ex.add(g, profile * 2000000 + side * 100000,
                          ex.add(g, ex.mul(g, floor, 1000.), slot))
        width, height = ex.mul(g, cell, .94), ex.mul(g, p["Floor Height"], .77)
        points = _host_attributes(g, points, (width, .36 if profile == 5 else .70, height),
                                  identity, FACADE_ROLE, floor, side, slot,
                                  12 if profile == 4 else 13, (0., 0., rotation), support=side)
        published_hosts.append(points)
        accent = g.math("COMPARE", g.math("MODULO", slot, 4.), 2.)
        variant = g.switch("INT", accent, family, g.math("MODULO", ex.add(g, family, 1.), 3.), "Coordinated secondary cell")
        n = g.node("GeometryNodeInstanceOnPoints", f"Install local segment {segment} / facade {side}")
        g.put(n, "Points", points); g.put(n, "Instance", library.outputs["Instances"])
        g.put(n, "Pick Instance", True); g.put(n, "Instance Index", variant)
        g.put(n, "Rotation", g.vector(0., 0., rotation))
        g.put(n, "Scale", g.vector(g.math("DIVIDE", width, nominal_w), 1., g.math("DIVIDE", height, nominal_h)))
        geometries.append(ex.realize(g, n.outputs["Instances"]))
    return old._tag(g, g.join(geometries), "pcgv_channel", 1), g.join(published_hosts)


def _bands(g, p, ring, themes, cadence_type, theme, profile, zbase):
    # Every floor is a structural host. Surface cadence only chooses decoration
    # presence on this unchanged domain; it does not create/move host addresses.
    rows = ex.line(g, p["Floors"], (0., 0., zbase), (0., 0., p["Floor Height"]), "All floor-band semantic hosts")
    idx = g.node("GeometryNodeInputIndex", "Floor-band explicit level ordinal").outputs["Index"]
    floor_base = g.math("ROUND", g.math("DIVIDE", zbase, p["Floor Height"]))
    floor = ex.add(g, floor_base, idx)
    rows = _host_attributes(g, rows, (p["Width"], p["Depth"], ex.mul(g, p["Floor Height"], .105)),
                            ex.add(g, profile * 2000000 + 800000, floor), BAND_ROLE, floor, -1, 0, 104, support=0)
    band = old._ring(g, ring, p["Width"], p["Depth"], .18 if profile == 4 else .095,
                     ex.mul(g, p["Floor Height"], .105), .01, "Local-span exterior band")
    band = old._solid_paint(g, band, [x["wall" if profile == 4 else "metal"] for x in themes], theme, "Floor band expression")
    cadence = old._choose(g, cadence_type, [2., 4., 6.], label="Decorative band cadence")
    selection = g.math("COMPARE", g.math("MODULO", _named(g, "floor_id"), cadence), 0.)
    geo = ex.realize(g, ex.repeat(g, band, rows, "Fixed-host floor band expression", selection=selection))
    return old._tag(g, geo, "pcgv_channel", 2), rows


def _services(g, p, top, assets, themes, theme, state, profile):
    # Hosts are always in the front half of the top platform. The optional
    # mechanical room occupies the rear quarter and cannot consume this domain.
    usable_width = g.math("MAXIMUM", 0., ex.add(g, top["Width"], -1.5))
    capacity = g.math("MAXIMUM", 1., g.math("FLOOR", g.math("DIVIDE", usable_width, 3.)))
    desired = g.switch("FLOAT", state["mechanical"], 2., 1.)
    count = g.math("MINIMUM", desired, capacity)
    halfspan = ex.mul(g, ex.add(g, count, -1.), 1.5)
    # Includes the authored 0.9325m forward vent/slat bound, not only the
    # nominal 0.8m equipment depth, in the 0.75m roof-edge clearance.
    service_y = g.math("MINIMUM", ex.mul(g, top["Depth"], .27), ex.add(g, ex.mul(g, top["Depth"], .5), -1.70))
    rows = ex.line(g, count, (ex.neg(g, halfspan), ex.neg(g, service_y),
                             p["Height"]), (3., 0., 0.), "Cleared top roof equipment semantic slots")
    idx = g.node("GeometryNodeInputIndex", "Equipment ordinal in explicit service domain").outputs["Index"]
    rows = _host_attributes(g, rows, (2.4, 1.6, 1.15), ex.add(g, profile * 2000000 + 900000, idx),
                            SERVICE_ROLE, p["Floors"], -1, idx, 14, support=0, roof=1)
    service = old._normalize(g, assets["Common_RoofHVAC"], (2.4, 1.6, 1.15))
    service = old._solid_paint(g, service, [x["metal"] for x in themes], theme, "Compatible service expression")
    # Adding a fixed-size outer vent accent is a surface expression channel; it
    # cannot alter the equipment support layout.
    expression = core.surface_category(g, profile, 43, 3)
    vent = ex.box(g, (0., -.84, .63), (2.10, .12, .48), themes[0]["metal"], "Standard equipment vent expression")
    slats = [ex.box(g, (0., -.915, .44 + i * .12), (1.90, .035, .025), themes[0]["metal"], "Equipment slat") for i in range(4)]
    accent = old._choose(g, expression, [None, vent, g.join(slats)], "GEOMETRY", "Roof unit expression")
    service = g.join([service, accent])
    return old._tag(g, ex.realize(g, ex.repeat(g, service, rows, "Surface equipment on fixed structural hosts")), "pcgv_channel", 3), rows


def _essential(g, p, top, ring, palette, profile, state):
    material = palette["wall" if profile == 4 else "metal"]
    cornice = old._ring(g, ring, top["Width"], top["Depth"], .23 if profile == 4 else .16,
                        ex.mul(g, p["Floor Height"], .12), p["Height"], "Required local-width flat roof cornice")
    cornice = g.material(cornice, material, "Fixed necessary roof edge material")
    # Terrace shoulder is already a face of the continuous shell. This ring
    # runs at the lower outline only; its inner face meets the body boundary.
    ledge = old._ring(g, ring, p["Width"], p["Depth"], .18, .14, top["Z"], "Required setback perimeter edging")
    ledge = g.material(ledge, material, "Fixed setback edging material")
    ledge = g.switch("GEOMETRY", state["setback"], None, ledge)
    roof = old._ring(g, ring, top["Mechanical Width"], top["Mechanical Depth"], .12, .15,
                     ex.add(g, p["Height"], top["Mechanical Height"]), "Required mechanical roof edge")
    roof = ex.transform(g, roof, (0., top["Mechanical Y"], 0.), label="Mechanical roof datum")
    roof = g.material(roof, material, "Fixed mechanical roof material")
    roof = g.switch("GEOMETRY", state["mechanical"], None, roof)
    return g.join([cornice, ledge, roof], "Surface-seed-independent necessary roof edges")


def _build(profile, assets, palette, standard, collection):
    defaults = dict(Width=30. if profile == 4 else 24., Depth=14. if profile == 4 else 20.,
                    **{"Floor Height": 3.25 if profile == 4 else 3.4, "Floors": 18 if profile == 4 else 22,
                       "Units": 1, "Wing": False, "Roof Height": 2.})
    g = core.new_graph(profile, defaults)
    p = _parameters(g)
    # Accepted tower seed 7 evaluates old density category 1 (.90 nominal
    # pitch), certified by the independent Blender evaluator in the selftest.
    # New enum ordering Coarse/Regular/Fine maps that to density 2, candidate 3.
    state = core.resolve(g, profile, candidates(), baseline_id=3)
    top_floors = g.math("MAXIMUM", 2., g.math("FLOOR", ex.mul(g, p["Floors"], .22)))
    lower_floors = g.switch("FLOAT", state["setback"], p["Floors"], g.math("SUBTRACT", p["Floors"], top_floors))
    top = dict(Width=g.switch("FLOAT", state["setback"], p["Width"], ex.mul(g, p["Width"], .78)),
               Depth=g.switch("FLOAT", state["setback"], p["Depth"], ex.mul(g, p["Depth"], .78)),
               Z=ex.mul(g, lower_floors, p["Floor Height"]))
    top["Mechanical Width"] = ex.mul(g, top["Width"], .30)
    top["Mechanical Depth"] = ex.mul(g, top["Depth"], .25)
    top["Mechanical Height"] = ex.mul(g, p["Floor Height"], .72)
    top["Mechanical Y"] = ex.mul(g, top["Depth"], .17)
    sources = {(s, m): _carrier(collection, profile, s, m) for s in (0, 1) for m in (0, 1)}
    body = _boundary(g, p, top, sources, state, palette)
    themes = old._themes(profile, palette)
    for theme in themes:
        for mat in theme.values():
            mat["pcgs_owned"] = True
    family = core.surface_category(g, profile, 41, 3)
    cadence = core.surface_category(g, profile, 42, 3)
    theme = core.surface_category(g, profile, 45, 3)
    ring = old._ring_source(collection, f"PCGS_T{profile}_CorniceCarrier")
    lower = dict(p, Floors=lower_floors)
    facade, fh = _facades(g, lower, standard, profile, themes, family, state["density"], theme, 0., 0)
    bands, bh = _bands(g, lower, ring, themes, cadence, theme, profile, 0.)
    upper = dict(p, Width=top["Width"], Depth=top["Depth"], Floors=top_floors)
    upper_facade, ufh = _facades(g, upper, standard, profile, themes, family, state["density"], theme, top["Z"], 1)
    upper_bands, ubh = _bands(g, upper, ring, themes, cadence, theme, profile, top["Z"])
    upper_facade = g.switch("GEOMETRY", state["setback"], None, upper_facade)
    upper_bands = g.switch("GEOMETRY", state["setback"], None, upper_bands)
    ufh = g.switch("GEOMETRY", state["setback"], None, ufh)
    ubh = g.switch("GEOMETRY", state["setback"], None, ubh)
    services, sh = _services(g, p, top, assets, themes, theme, state, profile)
    essential = _essential(g, p, top, ring, palette, profile, state)
    hosts = g.join([fh, bh, ufh, ubh, sh], "Independent structure-resolved tower host domain")
    optional = g.join([facade, bands, upper_facade, upper_bands, services], "Compatible tower surface expressions")
    optional = old._tag(g, optional, "pcg_palette_id", theme)
    g.tree["pcgs_tower_candidates_json"] = json.dumps(candidates())
    g.tree["pcgs_tower_surface_channels_json"] = json.dumps(["facade family", "decorative floor-band expression", "service vent expression", "compatible palette"])
    g.tree["pcgs_tower_host_policy"] = "profile/facade/floor/semantic-column identities; explicit domain ordinals decoded before cartesian construction; no evaluated Index IDs"
    g.tree["pcgs_tower_boundary_policy"] = "single closed analytical rectangle/once-setback/mechanical union boundary; no internal floor plates or common walls"
    g.tree["pcgs_tower_service_domain"] = "top footprint front strip, 0.75m edge clearance, 0.6m separation; mechanical room confined to rear quarter"
    g.tree["pcgs_tower_parts_json"] = json.dumps(["BR_Concrete_Rectangular", "BR_Concrete_Recessed", "BR_Concrete_Chamfered"] if profile == 4 else ["Common_Curtain_Grid", "Common_Curtain_Horizontal", "Common_Curtain_Vertical"])
    g.tree["pcg_host_family_codes_json"] = json.dumps({"BR_Concrete": 12, "Common_Curtain": 13,
                                                       "Common_RoofHVAC": 14, "Common_FloorBand": 104})
    diagnostic_parameters = core.parameters(g, profile)
    return core.finish(g, profile, diagnostic_parameters, state, body, essential, None, optional, hosts)


def build_profiles(assets, palettes, standard, collection):
    """Return new profile groups 4/5 without touching accepted groups/assets."""
    standard_assets = standard["assets"]
    needed = {"BR_Concrete_Rectangular", "BR_Concrete_Recessed", "BR_Concrete_Chamfered",
              "Common_Curtain_Grid", "Common_Curtain_Horizontal", "Common_Curtain_Vertical"}
    if needed.difference(standard_assets):
        raise ValueError("Missing certified tower facade assets: " + str(sorted(needed.difference(standard_assets))))
    if "Common_RoofHVAC" not in assets:
        raise ValueError("Missing Common_RoofHVAC closed service asset")
    return {i: _build(i, assets, palettes[i], standard_assets, collection) for i in (4, 5)}
