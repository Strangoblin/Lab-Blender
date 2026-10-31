"""Ordinary tower facade grammars with deterministic categorical variation.

Creates new Geometry Nodes groups and new hidden source carriers only.  No
landmark mesh is used, no GUI/file is saved, and no existing rule is edited.
The eight-vertex outer shell is independent of Seed; source-derived closed
attachments occupy explicit facade/roof hosts.  All variation runs in GN.
"""
import json
import math

import bpy
import bmesh
from mathutils import Vector

import build_building_pcg as base
import expand_building_pcg as ex


Graph = base.Graph
ROLES = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base", "secondarywall")
PARAMETERS = [
    ("Width", "Float", 30., 8., 120., "Structural footprint width; categorical Seed changes do not alter it."),
    ("Depth", "Float", 14., 6., 100., "Structural footprint depth in metres."),
    ("Floor Height", "Float", 3.25, 2.5, 6., "Actual facade row pitch; no interior floor plates."),
    ("Floors", "Int", 18, 2, 100, "Actual count of exterior facade rows."),
    ("Seed", "Int", 7, 0, 100000, "Facade family, bay rhythm, band cadence, palette and roof service layout."),
    ("Details", "Bool", True, None, None, "Closed facade and service attachments; the body always remains."),
    ("Variation", "Bool", True, None, None, "False uses seed 7 for a reproducible standard appearance."),
]


def _specs(profile):
    # Bool specifications have no min/max: Graph only accepts bounds for numeric
    # sockets.  Keep the descriptions on the node-group metadata instead.
    out = []
    for spec in PARAMETERS:
        if spec[1] == "Bool":
            spec = spec[:3]
        if profile == 5 and spec[0] in {"Width", "Depth", "Floor Height", "Floors"}:
            values = {"Width": 24., "Depth": 20., "Floor Height": 3.4, "Floors": 22}
            spec = (spec[0], spec[1], values[spec[0]], *spec[3:])
        out.append(spec)
    return out


def _named(g, name, kind="INT"):
    n = g.node("GeometryNodeInputNamedAttribute", name, data_type=kind)
    g.put(n, "Name", name)
    return n.outputs["Attribute"]


def _tag(g, geo, name, value):
    n = g.node("GeometryNodeStoreNamedAttribute", name, data_type="INT", domain="FACE")
    g.put(n, "Geometry", geo); g.put(n, "Name", name); g.put(n, "Value", value)
    result = n.outputs["Geometry"]
    alias = {"pcgv_channel": "pcg_channel_id", "pcgv_variant": "pcg_variant_id"}.get(name)
    if alias:
        m = g.node("GeometryNodeStoreNamedAttribute", alias, data_type="INT", domain="FACE")
        g.put(m, "Geometry", result); g.put(m, "Name", alias); g.put(m, "Value", value)
        result = m.outputs["Geometry"]
    return result


def _category(g, seed, divisor, count, label):
    # A stable building-wide decision ID makes independent channels decorrelate
    # across arbitrary seed magnitudes. No implicit per-face/point ID is used.
    n = g.node("FunctionNodeRandomValue", label + " categorical Seed", data_type="INT")
    g.put(n, "Min", 0); g.put(n, "Max", int(count) - 1); g.put(n, "Seed", seed)
    identity = g.node("FunctionNodeInputInt", label + " stable decision ID", integer=37000+int(divisor)*37)
    g.put(n, "ID", identity.outputs[0])
    return n.outputs["Value"]


def _choose(g, index, values, kind="FLOAT", label="Categorical choice"):
    out = values[0]
    for i, value in enumerate(values[1:], 1):
        out = g.switch(kind, g.math("COMPARE", index, i), out, value, label + " " + str(i))
    return out


def _bounded(g):
    p = {s.name: s for s in g.inp.outputs}
    for name, lo, hi in (("Width", 8., 120.), ("Depth", 6., 100.),
                         ("Floor Height", 2.5, 6.), ("Floors", 2, 100), ("Seed", 0, 100000)):
        p[name] = g.math("MINIMUM", g.math("MAXIMUM", p[name], lo), hi, "Supported " + name)
    p["Seed"] = g.switch("FLOAT", p["Variation"], 7., p["Seed"], "Variation off = standard seed 7")
    p["Height"] = ex.mul(g, p["Floors"], p["Floor Height"])
    return p


def _tinted(material, name, color):
    mat = material.copy()
    mat.name = name
    mat.diffuse_color = (*color, 1.)
    if mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                node.inputs["Base Color"].default_value = (*color, 1.)
    mat["pcgv_palette_policy"] = "Compatible ordinary facade family; source material is untouched"
    return mat


def _themes(profile, palette):
    if profile == 4:
        concrete = ((.64, .63, .57), (.80, .73, .58), (.72, .77, .78))
        glass = ((.065, .12, .15), (.13, .18, .18), (.075, .14, .20))
        metal = ((.19, .22, .22), (.26, .22, .17), (.22, .31, .35))
    else:
        concrete = ((.52, .59, .62), (.67, .63, .51), (.72, .76, .77))
        glass = ((.09, .23, .30), (.15, .26, .24), (.12, .18, .26))
        metal = ((.27, .40, .48), (.38, .36, .25), (.61, .66, .70))
    return [{role: _tinted(palette[role], f"PCGV_T{profile}_Theme{theme}_{role}", color)
             for role, color in (("wall", concrete[theme]), ("trim", concrete[theme]),
                                 ("glass", glass[theme]), ("metal", metal[theme]))}
            for theme in range(3)]


def _paint(g, geo, themes, theme):
    role = _named(g, "pcgv_material_role")
    for key, role_id in (("wall", 0), ("trim", 2), ("metal", 4), ("glass", 5)):
        choices = []
        for i in range(3):
            n = g.node("GeometryNodeSetMaterial", f"Palette {i} / {key}")
            g.put(n, "Geometry", geo); g.put(n, "Selection", g.math("COMPARE", role, role_id))
            g.put(n, "Material", themes[i][key])
            choices.append(n.outputs["Geometry"])
        geo = _choose(g, theme, choices, "GEOMETRY", key + " compatible palette")
    return geo


def _solid_paint(g, geo, materials, category, label):
    return _choose(g, category, [g.material(geo, mat, label + " " + str(i))
                                 for i, mat in enumerate(materials)], "GEOMETRY", label)


def _facade(g, p, standard, profile, themes, family, rhythm, theme):
    keys = (("BR_Concrete_Rectangular", "BR_Concrete_Recessed", "BR_Concrete_Chamfered")
            if profile == 4 else ("Common_Curtain_Grid", "Common_Curtain_Horizontal", "Common_Curtain_Vertical"))
    nominal_w, nominal_h = (2.5, 3.25) if profile == 4 else (3., 4.75)
    # Density is a building-wide cadence, rather than independently scattered
    # panels.  Three compatible counts change the facade without moving its body.
    pitch = _choose(g, rhythm, [nominal_w * 1.15, nominal_w * .90, nominal_w * 1.38], label="Facade bay density")
    primary = family
    secondary = g.math("MODULO", ex.add(g, family, 1.), 3.)
    cadence = _choose(g, rhythm, [3., 4., 5.], label="Recurring accent column cadence")
    sources = []
    for i, key in enumerate(keys):
        geo = _paint(g, ex.source(g, standard[key]), themes, theme)
        # These are facade cassettes over a continuous body, not replacement
        # wall patches. Bring their sealed glazing cap just outside the body,
        # preserving the authored frame recess in front of that backing cap.
        max_y = max(float(v.co.y) for v in standard[key].data.vertices)
        geo = ex.transform(g, geo, (0., -max_y - .025, 0.), label="Facade cassette support datum")
        geo = _tag(g, geo, "pcgv_variant", i)
        sources.append(geo)
    library = g.node("GeometryNodeGeometryToInstance", "Three compatible facade components")
    for source in reversed(sources):
        g.put(library, "Geometry", source)
    facades = []
    for side, span, side_pos, rotation in (
            (0, p["Width"], (0., ex.neg(g, ex.mul(g, p["Depth"], .5)), 0.), 0.),
            (1, p["Width"], (0., ex.mul(g, p["Depth"], .5), 0.), math.pi),
            (2, p["Depth"], (ex.mul(g, p["Width"], .5), 0., 0.), math.pi / 2),
            (3, p["Depth"], (ex.neg(g, ex.mul(g, p["Width"], .5)), 0., 0.), -math.pi / 2)):
        bays = g.math("MAXIMUM", 2., g.math("FLOOR", g.math("DIVIDE", span, pitch)), "Facade bay count " + str(side))
        cell = g.math("DIVIDE", span, bays)
        row = ex.line(g, bays, (ex.add(g, ex.neg(g, ex.mul(g, span, .5)), ex.mul(g, cell, .5)), 0., 0.),
                      (cell, 0., 0.), "Stable facade bay hosts " + str(side))
        zrows = ex.line(g, p["Floors"], (0., 0., ex.mul(g, p["Floor Height"], .14)),
                        (0., 0., p["Floor Height"]), "Actual exterior row hosts " + str(side))
        points = ex.realize(g, ex.repeat(g, row, zrows, "Build facade domain " + str(side)))
        idx = g.node("GeometryNodeInputIndex", "Stable facade host ID " + str(side)).outputs["Index"]
        host_tag = g.node("GeometryNodeStoreNamedAttribute", "Facade host address " + str(side), data_type="INT", domain="POINT")
        g.put(host_tag, "Geometry", points); g.put(host_tag, "Name", "pcg_anchor_id")
        g.put(host_tag, "Value", ex.add(g, idx, profile * 1000000 + side * 100000))
        points = host_tag.outputs["Geometry"]
        column = g.math("MODULO", idx, bays)
        accent = g.math("COMPARE", g.math("MODULO", column, cadence), rhythm)
        variant = g.switch("INT", accent, primary, secondary, "Compatible recurring secondary cell")
        n = g.node("GeometryNodeInstanceOnPoints", "Install facade modules " + str(side))
        g.put(n, "Points", points); g.put(n, "Instance", library.outputs["Instances"])
        g.put(n, "Pick Instance", True); g.put(n, "Instance Index", variant)
        # Gaps reserve shared architectural band/gap space and avoid doubled
        # closed frames at coincident cell boundaries.
        g.put(n, "Scale", g.vector(ex.mul(g, cell, .94 / nominal_w), 1.,
                                     ex.mul(g, p["Floor Height"], .77 / nominal_h)))
        modules = ex.realize(g, n.outputs["Instances"])
        modules = ex.transform(g, modules, side_pos, rotation=(0., 0., rotation), label="Facade tangent/normal " + str(side))
        modules = _tag(g, modules, "pcgv_host_side", side + 1)
        facades.append(modules)
    return _tag(g, g.join(facades, "Closed exterior facade components"), "pcgv_channel", 1)


def _ring_source(collection, name):
    # Two nested rectangular loops at bottom/top form one closed solid ring.
    # X/Y signs and inside/outside tags provide semantic deformation in GN.
    vertices, attrs = [], {"pcgv_ring_inner": [], "pcgv_ring_upper": []}
    for upper in (0., 1.):
        for inner in (0., 1.):
            for x, y in ((-1., -1.), (1., -1.), (1., 1.), (-1., 1.)):
                vertices.append((x, y, upper))
                attrs["pcgv_ring_inner"].append(inner); attrs["pcgv_ring_upper"].append(upper)
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces.extend(((i, j, 8+j, 8+i), (4+i, 12+i, 12+j, 4+j),
                      (i, 4+i, 4+j, j), (8+i, 8+j, 12+j, 12+i)))
    mesh = bpy.data.meshes.new(name + "_Mesh"); mesh.from_pydata(vertices, [], faces)
    for attr, vals in attrs.items():
        mesh.attributes.new(attr, "FLOAT", "POINT").data.foreach_set("value", vals)
    bm = bmesh.new(); bm.from_mesh(mesh); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh); collection.objects.link(obj); obj.hide_render = True; obj.hide_set(True)
    obj["PCG role"] = "closed semantic cornice carrier; no landmark source"
    return obj


def _ring(g, source, width, depth, projection, thickness, z, label):
    pos = g.split(g.node("GeometryNodeInputPosition", label + " signs").outputs["Position"])
    inner = _named(g, "pcgv_ring_inner", "FLOAT")
    # Inner loop lies at the host body boundary; outer loop projects outwards.
    offset = ex.mul(g, g.math("SUBTRACT", 1., inner), projection)
    n = g.node("GeometryNodeSetPosition", label)
    g.put(n, "Geometry", ex.source(g, source))
    g.put(n, "Position", g.vector(ex.mul(g, pos["X"], ex.add(g, ex.mul(g, width, .5), offset)),
                                  ex.mul(g, pos["Y"], ex.add(g, ex.mul(g, depth, .5), offset)),
                                  ex.add(g, z, ex.mul(g, _named(g, "pcgv_ring_upper", "FLOAT"), thickness))))
    return n.outputs["Geometry"]


def _rhythm(g, p, ring, themes, cadence_type, theme, profile):
    cadence = _choose(g, cadence_type, [2., 4., 6.], label="Spandrel band floor cadence")
    count = g.math("CEIL", g.math("DIVIDE", p["Floors"], cadence))
    # Band occupies reserved floor-bottom zone; the glass/frame module starts
    # at .14 storey and never crosses this .105 storey band.
    band = _ring(g, ring, p["Width"], p["Depth"], .18 if profile == 4 else .095,
                 ex.mul(g, p["Floor Height"], .105), .01, "Exterior spandrel band")
    band = _solid_paint(g, band, [x["wall" if profile == 4 else "metal"] for x in themes], theme, "Band palette")
    rows = ex.line(g, count, (0., 0., 0.), (0., 0., ex.mul(g, p["Floor Height"], cadence)), "Floor-band hosts")
    bands = ex.realize(g, ex.repeat(g, band, rows, "Recurring exterior bands"))
    bands = _tag(g, bands, "pcgv_variant", cadence_type)
    return _tag(g, bands, "pcgv_channel", 2)


def _normalize(g, obj, size):
    corners = [Vector(v) for v in obj.bound_box]
    lo = Vector([min(v[k] for v in corners) for k in range(3)])
    hi = Vector([max(v[k] for v in corners) for k in range(3)])
    center = ((lo.x + hi.x) / 2., (lo.y + hi.y) / 2., lo.z)
    geo = ex.transform(g, ex.source(g, obj), tuple(-x for x in center), label="Service bottom-centre host")
    return ex.transform(g, geo, scale=tuple(size[i] / max(hi[i]-lo[i], .001) for i in range(3)), label="Service standard dimensions")


def _roof(g, p, assets, themes, equipment_type, theme):
    desired = ex.add(g, equipment_type, 1.)
    # 0.75m host clearance, fixed 2.4m width, >=0.6m between service items.
    capacity = g.math("MAXIMUM", 1., g.math("FLOOR", g.math("DIVIDE", ex.add(g, p["Width"], -.90), 3.)))
    count = g.math("MINIMUM", desired, capacity)
    halfspan = ex.mul(g, ex.add(g, count, -1.), 1.5)
    allowed = g.math("MAXIMUM", 0., g.math("SUBTRACT", ex.add(g, ex.mul(g, p["Width"], .5), -1.95), halfspan))
    shift = ex.mul(g, g.math("MINIMUM", .6, ex.mul(g, allowed, .5)), _choose(g, theme, [-1., 0., 1.]))
    back = ex.mul(g, g.math("MAXIMUM", 0., ex.add(g, ex.mul(g, p["Depth"], .5), -1.55)), .7)
    start = (ex.add(g, ex.neg(g, halfspan), shift), back, ex.add(g, p["Height"], .04))
    hosts = ex.line(g, count, start, (3., 0., 0.), "Cleared roof service hosts")
    host_tag = g.node("GeometryNodeStoreNamedAttribute", "Roof service host address", data_type="INT", domain="POINT")
    g.put(host_tag, "Geometry", hosts); g.put(host_tag, "Name", "pcg_anchor_id")
    idx = g.node("GeometryNodeInputIndex", "Stable roof host ID").outputs["Index"]
    g.put(host_tag, "Value", ex.add(g, idx, 9000000))
    hosts = host_tag.outputs["Geometry"]
    service = _normalize(g, assets["Common_RoofHVAC"], (2.4, 1.6, 1.15))
    service = _solid_paint(g, service, [x["metal"] for x in themes], theme, "Roof service palette")
    equipment = ex.realize(g, ex.repeat(g, service, hosts, "Roof service count/layout"))
    equipment = _tag(g, equipment, "pcgv_variant", equipment_type)
    return _tag(g, equipment, "pcgv_channel", 3)


def _build(profile, assets, palette, standard, collection):
    label = "ConcreteSlab" if profile == 4 else "EARegularTower"
    g = Graph(f"PCGV_Profile0{profile}_{label}", _specs(profile), [(x, "Geometry") for x in ("Geometry", "Shell", "Details")])
    p = _bounded(g)
    family = _category(g, p["Seed"], 1., 3., "Facade family")
    rhythm = _category(g, p["Seed"], 3., 3., "Facade density/rhythm")
    cadence = _category(g, p["Seed"], 9., 3., "Band cadence category")
    theme = _category(g, p["Seed"], 5., 3., "Compatible building colour family")
    equipment = _category(g, p["Seed"], 2., 3., "Roof service count category")
    themes = _themes(profile, palette)
    # One boundary cube, independent of facade bay counts and all Seed channels.
    shell = ex.box(g, (0., 0., ex.mul(g, p["Height"], .5)), (p["Width"], p["Depth"], p["Height"]),
                   palette["glass"], "Single continuous structural boundary")
    ring = _ring_source(collection, f"PCGV_T{profile}_CorniceCarrier")
    facade = _facade(g, p, standard, profile, themes, family, rhythm, theme)
    bands = _rhythm(g, p, ring, themes, cadence, theme, profile)
    roof = _roof(g, p, assets, themes, equipment, theme)
    cornice = _ring(g, ring, p["Width"], p["Depth"], .23 if profile == 4 else .16,
                    ex.mul(g, p["Floor Height"], .12), p["Height"], "Continuous flat roof cornice")
    cornice = _solid_paint(g, cornice, [x["wall" if profile == 4 else "metal"] for x in themes], theme, "Cornice palette")
    cornice = _tag(g, cornice, "pcgv_channel", 4)
    details = g.join([facade, bands, roof, cornice], "Supported closed exterior attachments")
    details = _tag(g, details, "pcg_palette_id", theme)
    details = _tag(g, details, "pcg_host_id", _named(g, "pcg_anchor_id"))
    details = g.switch("GEOMETRY", p["Details"], None, details, "Details switch")
    g.tree.description = ("Ordinary concrete slab facade grammar: categorical precast cells and repeated floor bands. " if profile == 4 else
                          "Ordinary East Asian office/apartment facade grammar: regular curtain subdivisions and spandrel cadence. ") + "Seed never changes the structural body."
    g.tree["pcg_supported_inputs_json"] = json.dumps({
        "Width": {"min": 8., "max": 120.}, "Depth": {"min": 6., "max": 100.},
        "Floor Height": {"min": 2.5, "max": 6.}, "Floors": {"min": 2, "max": 100},
        "Seed": {"min": 0, "max": 100000, "semantics": "five categorical channels; fixed structural body"},
        "Details": {"semantics": "all supported facade/service attachments"},
        "Variation": {"semantics": "false uses appearance seed 7; structural dimensions remain editable"}}, ensure_ascii=False)
    g.tree["pcgv_variation_channels_json"] = json.dumps(["facade_component_family", "bay_density_and_recurring_secondary_cells", "spandrel_band_cadence", "compatible_material_palette", "roof_service_count_and_layout"])
    g.tree["pcgv_part_keys_json"] = json.dumps(list(("BR_Concrete_Rectangular", "BR_Concrete_Recessed", "BR_Concrete_Chamfered") if profile == 4 else
                                                ("Common_Curtain_Grid", "Common_Curtain_Horizontal", "Common_Curtain_Vertical")) + ["Common_RoofHVAC"])
    g.tree["pcgv_boundary_policy"] = "One closed genus-0 structural body. Facade attachments have reserved gaps and separate closed glazing; no wall replacement patches or internal floors."
    g.tree["pcgv_roof_clearance_m"] = .75
    return g.finish({"Geometry": g.join([shell, details], "Complete generic tower exterior"), "Shell": shell, "Details": details})


def build_profiles(assets, palettes, standard_assets):
    """Build profiles 4/5; inputs are plain key->object and profile->palette maps."""
    required = {"BR_Concrete_Rectangular", "BR_Concrete_Recessed", "BR_Concrete_Chamfered",
                "Common_Curtain_Grid", "Common_Curtain_Horizontal", "Common_Curtain_Vertical"}
    missing = required.difference(standard_assets)
    if missing:
        raise ValueError("Missing standardized tower assets: " + ", ".join(sorted(missing)))
    if "Common_RoofHVAC" not in assets:
        raise ValueError("Missing closed Common_RoofHVAC asset")
    collection = bpy.data.collections.new("PCGV_Tower_Carriers")
    bpy.context.scene.collection.children.link(collection)
    return {i: _build(i, assets, palettes[i], standard_assets, collection) for i in (4, 5)}
