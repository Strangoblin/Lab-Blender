"""Original, host-compatible exterior variants inferred from ordinary typologies.

Creates datablocks only. No file load/save, GUI access, model download, or
handlers. Each assembly consists of independently closed outward primitives;
glass seals the nominal opening but no opaque wall is placed behind a window.
All meshes use metres, X span / Y inward / Z up, front -Y, identity transforms.
Nominal openings are independent of outer trim bounds. See the research record.
"""

import json

import bpy

from building_detail_assets import MeshBuilder
from extract_pcg_parts import topology_record


SCHEMA = 2
MATERIAL_ROLES = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base", "secondarywall")
SOURCE_EVIDENCE = {
    "BR_TERRACE": {
        "type": "ordinary Georgian / Victorian / early twentieth-century terraces",
        "urls": ["https://historicengland.org.uk/images-books/publications/conserving-georgian-victorian-terraced-housing/",
                 "https://www.kirklees.gov.uk/beta/planning-applications/pdf/windows-historic-buildings.pdf"],
        "verified": "Read primary guidance; visually inspected council sash-window diagrams, PDF pages 2 and 3.",
        "features": "Repeated aligned openings; six-over-six, two-over-two and one-over-one sliding sash; coordinated joinery.",
    },
    "BR_COTTAGE": {
        "type": "ordinary limestone cottage rows / vernacular stone houses",
        "urls": ["https://historicengland.org.uk/listing/the-list/list-entry/1340866",
                 "https://www.cotswold.gov.uk/planning-and-building/cotswold-design-guidance/historic-building-features/"],
        "verified": "Read primary listed-building description and local-authority guidance index.",
        "features": "Two-light and three-light stone-mullioned casements; stopped hoodmoulds; plank/panel entrances.",
    },
    "BR_POSTWAR": {
        "type": "post-war repeated concrete slab housing / facade bays",
        "urls": ["https://historicengland.org.uk/images-books/photos/item/AAA02/01/S1980",
                 "https://historicengland.org.uk/listing/the-list/list-entry/1130403"],
        "verified": "Read primary archive caption and estate description, not a measured model.",
        "features": "Repeated storey/bay grids; concrete edges, recessed glazing, consistent balcony bands.",
    },
    "EA_MACHIYA": {
        "type": "Kyoto low-upper-storey / full-two-storey / single-storey machiya and nagaya",
        "urls": ["https://www.city.kyoto.lg.jp/tokei/page/0000004248.html",
                 "https://kyoto-machisen.jp/result/detail/aggregate_1.html",
                 "https://kyoto-bunkaisan.city.kyoto.lg.jp/kyotoisan/nintei-theme/kyoumachiya.html"],
        "verified": "Read municipal survey categories and municipal cultural feature descriptions.",
        "features": "Koshi, mushiko windows, timber/glass upper windows, continuous street eaves; subtype-coherent choices.",
    },
    "EA_HOUSE": {
        "type": "ordinary Japanese postwar / suburban houses and sliding openings",
        "urls": ["https://www.ykkap.co.jp/consumer/satellite/products/articles/mado_textbook/open/",
                 "https://www.ykkap.co.jp/consumer/products/window/uchiremo/lineup"],
        "verified": "Read manufacturer's opening taxonomy; catalogue line-up is supplementary and includes interior products.",
        "features": "Horizontal sliding windows; two/three/four leaves; framed terrace doors and entrance side lights.",
    },
    "EA_APARTMENT": {
        "type": "standard Japanese apartment slabs / ordinary terrace-house units",
        "urls": ["https://akabanemuseum.ur-net.go.jp/museumguide/",
                 "https://www.ur-net.go.jp/chintai_portal/rebuild/rn2/aura243/index.html"],
        "verified": "Read UR typology explanations and official renovation case record.",
        "features": "Standard south-facing balcony rows, unit repetition, aluminium sash renovation; no landmark crown.",
    },
    "COMMON_CURTAIN": {
        "type": "generic modern grid / horizontal / vertical curtain-wall expression",
        "urls": ["https://www.ykkap.co.jp/business/building/products/cw/systema_9221c",
                 "https://www.ykkap.co.jp/business/building/products/cw/systema_81u"],
        "verified": "Read manufacturer's facade-expression and unit-construction descriptions.",
        "features": "Mullion/transom grid; horizontal or vertical emphasis; unitized facade repetition.",
    },
}


def _frame(m, width, height, role=2, thick=.08, y=-.08, depth=.14, overhang=0., below=0.):
    """Four closed frame beams; origin remains nominal opening lower centre."""
    outer_w = width + 2 * overhang
    m.box((-width / 2 - overhang / 2, y, height / 2), (thick + overhang, depth, height + 2 * below), role)
    m.box((width / 2 + overhang / 2, y, height / 2), (thick + overhang, depth, height + 2 * below), role)
    m.box((0, y, height + below / 2), (outer_w + thick, depth, thick + below), role)
    m.box((0, y, -below / 2), (outer_w + thick, depth, thick + below), role)


def _glass(m, width, height, y=.17, bottom=0., x=0.):
    m.box((x, y, bottom + height / 2), (width, .025, height), 5)


def _sash(pattern):
    m, w, h = MeshBuilder(), 1.17, 1.8
    _frame(m, w, h, thick=.12, y=-.11, depth=.18, overhang=.075, below=.11)
    _glass(m, w, h)
    # Actual meeting rail distinguishes a double sash from a uniform grid.
    m.box((0, .015, h / 2), (w, .11, .095), 3)
    columns, rows = {"6over6": (3, 2), "2over2": (2, 1), "1over1": (1, 1)}[pattern]
    for half in (0, 1):
        for c in range(1, columns):
            m.box((-w / 2 + w * c / columns, .015, (half + .5) * h / 2), (.032, .10, h / 2), 3)
        for r in range(1, rows):
            m.box((0, .015, half * h / 2 + h / 2 * r / rows), (w, .10, .032), 3)
    if pattern != "6over6":
        for x in (-w / 2 + .055, w / 2 - .055):
            m.box((x, -.03, h / 2 - .08), (.085, .12, .16), 3)
    m.box((0, -.07, -.075), (1.45, .26, .07), 2)
    return m


def _casement(lights):
    m, w, h = MeshBuilder(), 1.2, 1.32
    _frame(m, w, h, thick=.15, y=-.09, depth=.30, overhang=.075, below=.15)
    _glass(m, w, h, .208)
    for i in range(1, lights):
        m.box((-w / 2 + w * i / lights, -.08, h / 2), (.10, .23, h), 2)
    for i in range(lights):
        x = -w / 2 + w * (i + .5) / lights
        m.box((x, .055, h / 2), (w / lights - .04, .08, .027), 4)
        m.box((x, .055, h / 4), (w / lights - .04, .08, .020), 4)
        m.box((x, .055, h * .75), (w / lights - .04, .08, .020), 4)
    return m


def _entrance(kind, cottage=False):
    m = MeshBuilder()
    if cottage:
        w, h = 1.35, 2.36
        _frame(m, w - .23, h - .12, thick=.12, y=-.055, depth=.27)
        m.box((0, .16, 1.06), (w - .26, .06, 2.12), 6)
        if kind == "Plank":
            for i in range(7):
                m.box((-.48 + .16 * i, .11, 1.06), (.024, .035, 2.10), 3)
        else:
            for z in (.53, 1.56):
                _panel_border(m, 0, z, .80, .69, y=.095)
        m.box((0, -.25, .055), (w, .66, .11), 7)
        m.box((.39, .065, 1.06), (.045, .065, .18), 4)
        return m
    w, h = .95, 2.85
    _frame(m, w, h, thick=.12, y=-.11, depth=.18, overhang=.06, below=.11)
    door_h = 2.17
    m.box((0, .155, door_h / 2), (w, .07, door_h), 6)
    _glass(m, w, h - door_h, y=.17, bottom=door_h)
    m.box((0, .015, door_h), (w, .10, .075), 3)
    if kind == "Panel":
        for x in (-.22, .22):
            for z in (.52, 1.40):
                _panel_border(m, x, z, .33, .66)
    elif kind == "Glazed":
        _glass(m, .69, .88, y=.09, bottom=1.03)
        _panel_border(m, 0, 1.47, .72, .91, y=.035)
        _panel_border(m, 0, .53, .68, .63)
    else:
        for x in (-.28, 0, .28):
            m.beam((0, .045, door_h + .025), (x, .045, h - .04), .027, 3)
        _panel_border(m, 0, .57, .73, .76)
        _panel_border(m, 0, 1.55, .73, .70)
    m.box((.34, .065, 1.07), (.045, .065, .18), 4)
    return m


def _panel_border(m, x, z, w, h, y=.105):
    for px in (x - w / 2, x + w / 2):
        m.box((px, y, z), (.028, .035, h), 3)
    for pz in (z - h / 2, z + h / 2):
        m.box((x, y, pz), (w, .035, .028), 3)


def _koshi(style, entrance=False):
    m = MeshBuilder()
    w, h, cap_y = (1.31, 2.15, .26) if entrance else (3.14, 1.74, .22)
    _frame(m, w, h, role=3, thick=.11, y=-.07, depth=.13)
    _glass(m, w, h, cap_y)
    if style == "Panel":
        m.box((0, .12, h * .28), (w - .09, .07, h * .56), 6)
        count, bottom, top = 8, h * .58, h
    else:
        count, bottom, top = (25 if style == "Dense" else 18), 0., h
        if entrance:
            count = 11
        if style == "UpperLight":
            top = h * .70
    for i in range(1, count):
        if style == "Grouped" and i % 5 == 0:
            continue
        m.box((-w / 2 + w * i / count, -.06, (bottom + top) / 2), (.035 if entrance else .042, .095, top - bottom), 3)
    for z in ([h * .32, h * .66] if style != "UpperLight" else [h * .34, h * .70]):
        m.box((0, -.025, z), (w, .07, .055), 3)
    return m


def _mushiko(count):
    m, w, h = MeshBuilder(), 1.8, .91
    _frame(m, w, h, role=0, thick=.18, y=-.06, depth=.28, overhang=.055, below=.15)
    _glass(m, w, h, .19)
    for i in range(1, count):
        m.box((-w / 2 + w * i / count, -.075, h / 2), (.09, .25, h), 0)
    return m


def _slider(style, entry=False):
    m, w, h = MeshBuilder(), 2.57, 2.22 if entry else 2.12
    _frame(m, w, h, role=4, thick=.065, y=-.045, depth=.15)
    _glass(m, w, h, .17)
    if entry:
        doorw = 1.04 if style == "Single" else 1.34
        for x in (-doorw / 2, doorw / 2):
            m.box((x, -.035, h / 2), (.07, .11, h), 4)
        if style == "Single":
            m.box((0, .11, h / 2), (doorw, .055, h), 6)
            for z in (.66, 1.6):
                _panel_border(m, 0, z, .72, .63, y=.075)
        else:
            m.box((0, .08, .24), (doorw, .075, .48), 6)
            m.box((0, -.015, 1.18), (doorw, .09, .055), 4)
        m.box((doorw / 2 - .11, -.085, 1.05), (.055, .06, .21), 4)
    else:
        count = 3 if style == "Three" else 2
        for i in range(1, count):
            m.box((-w / 2 + w * i / count, -.04, h / 2), (.075, .14, h), 4)
        if style == "Transom":
            m.box((0, -.04, h * .76), (w, .14, .07), 4)
    return m


def _hood(stopped):
    m = MeshBuilder()
    m.box((0, -.095, .16), (1.62, .29, .10), 2)
    m.box((0, -.08, .235), (1.52, .25, .045), 2)
    if stopped:
        for x in (-.755, .755):
            m.box((x, -.095, .095), (.11, .29, .09), 2)
    else:
        m.box((0, -.135, .075), (1.54, .20, .050), 2)
    return m


def _balcony(style):
    m, w, d = MeshBuilder(), 6.72, 1.58
    m.box((0, -d / 2, -.085), (w + .14, d + .12, .17), 7)
    for x in (-w * .32, w * .32):
        m.beam((x, .02, -.65), (x, -d + .14, -.12), .10, 4)
    m.box((0, -d - .04, .925), (w + .14, .14, .10), 4)
    for x in (-w / 2, w / 2):
        m.box((x, -d / 2, .925), (.14, d + .12, .10), 4)
    if style == "Picket":
        for i in range(29):
            m.box((-w / 2 + w * i / 28, -d - .04, .45), (.050, .080, .90), 4)
        for x in (-w / 2, w / 2):
            for i in range(7):
                m.box((x, -d * i / 6, .45), (.080, .050, .90), 4)
    elif style == "Privacy":
        m.box((0, -d - .015, .45), (w, .14, .9), 0)
        for x in (-w / 2, w / 2):
            m.box((x, -d / 2, .45), (.14, d, .9), 0)
        for i in range(1, 6):
            m.box((-w / 2 + w * i / 6, -d - .10, .45), (.065, .05, .9), 4)
    else:
        for i in range(7):
            z = .07 + .13 * i
            m.box((0, -d - .04, z), (w, .10, .070), 4)
            for x in (-w / 2, w / 2):
                m.box((x, -d / 2, z), (.10, d, .070), 4)
        for x in (-w / 2, 0, w / 2):
            m.box((x, -d + .03, .45), (.08, .08, .9), 4)
    return m


def _curtain(style):
    m, w, h = MeshBuilder(), 3., 4.75
    _glass(m, w, h, .03)
    _frame(m, w - .08, h - .08, role=4, thick=.08, y=-.055, depth=.14)
    if style == "Grid":
        m.box((0, -.055, h / 2), (.09, .14, h), 4)
        m.box((0, -.055, h * .32), (w, .14, .10), 4)
    elif style == "Horizontal":
        for z in (h * .24, h * .75):
            m.box((0, -.095, z), (w, .25, .13), 4)
    else:
        for x in (-w / 6, w / 6):
            m.box((x, -.15, h / 2), (.12, .36, h), 4)
    return m


def _concrete(style):
    m, w, h = MeshBuilder(), 2.5, 3.25
    _glass(m, w - .30, h - .35, .055, bottom=.175)
    projection = .34 if style == "Rectangular" else .53
    for x in (-w / 2 + .10, w / 2 - .10):
        if style != "Chamfered":
            m.box((x, -projection / 2, h / 2), (.20, projection, h), 0)
        else:
            # Original closed chamfered column extrusion, no landmark V profile.
            section = [(x - .10, 0), (x + .10, 0), (x + .10, -.34),
                       (x + .055, -.53), (x - .055, -.53), (x - .10, -.34)]
            n = len(section)
            pts = [(px, py, z) for z in (0., h) for px, py in section]
            faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
            faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
            m.polyhedron(pts, faces, 0)
    for z in (.095, h - .095):
        m.box((0, -projection / 2, z), (w, projection, .19), 0)
    if style == "Recessed":
        for z in (.29, h - .29):
            m.box((0, -.035, z), (w - .4, .12, .12), 2)
        m.box((0, -.16, h / 2), (.075, .18, h - .4), 4)
    elif style == "Chamfered":
        m.box((0, -.09, h * .31), (w - .4, .2, .08), 4)
    return m


def build_parts(collection, palettes):
    """Return assets/catalog/anchors/families; caller manages visibility and save.

    palettes is either a role->Material mapping or profile-index->role mapping.
    families maps each compatible legacy host key to ordered Object variants.
    pcgv_material_role is a FACE int using MATERIAL_ROLES indices, not a new
    alternative encoding. pcgv_host_plane=0 is the precise facade datum Y=0.
    """
    assets, catalog, anchors, families = {}, [], {}, {}

    def add(key, family, builder, profile, evidence, dims, descriptor, host="facade_opening"):
        palette = palettes.get(profile, palettes) if isinstance(palettes, dict) else palettes
        if isinstance(palette, dict):
            fallback = next(v for v in palette.values() if isinstance(v, bpy.types.Material))
            slots = [palette.get(role, fallback) for role in MATERIAL_ROLES]
        else:
            values = list(palette)
            slots = (values * 9)[:9]
        obj = builder.object("PCGS_Part_" + key, collection, slots)
        # Primitives carry their own face winding. Recalculate each component to
        # accommodate the deliberately clockwise chamfer section above.
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()
        topo = topology_record(obj)
        if (not topo["finite"] or topo["nonmanifold_edges"] or topo["degenerate_faces"] or topo["loose_vertices"]
                or any(c["signed_volume"] <= 1e-10 for c in topo["components"])):
            raise ValueError("Invalid standardized closed assembly: " + key)
        role_attr = obj.data.attributes.new("pcgv_material_role", "INT", "FACE")
        for datum, face in zip(role_attr.data, obj.data.polygons):
            datum.value = face.material_index
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        record = {"schema": SCHEMA, "key": key, "object": obj.name, "family": family,
                  "profile": profile, "source_type": SOURCE_EVIDENCE[evidence]["type"],
                  "source_evidence": SOURCE_EVIDENCE[evidence], "construction": "original generalized typological part; no external mesh copied",
                  "measurement_basis": "nominal estimates compatible with existing PCG hosts, not surveyed real dimensions",
                  "descriptor": descriptor, "geometry_role": "closed_attachment", "host_role": host,
                  "host_schema": "pcg.facade-opening.bottom-centre.v2" if host == "facade_opening" else "pcg." + host + ".v2",
                  "local_axes": {"X": "span", "Y": "inward", "Z": "up", "front": "-Y"},
                  "origin": "host datum Y=0, nominal opening lower centre Z=0", "host_plane": 0.,
                  "nominal_dimensions": list(dims), "bounds_min": lo, "bounds_max": hi,
                  "footprint": [hi[0] - lo[0], hi[1] - lo[1]],
                  "clearance": [.10, .20, .10], "contact": "facade/support datum; closed parts can contact host; do not weld independent attachments",
                  "opening_patch": None, "opaque_wall_backdrop": False,
                  "material_roles": {str(i): role for i, role in enumerate(MATERIAL_ROLES)},
                  "used_material_roles": [MATERIAL_ROLES[i] for i in sorted({p.material_index for p in obj.data.polygons})],
                  "constraints": ["host opening and structural shell remain fixed across Seed", "select within compatible style family", "nominal opening excludes trim bounds"],
                  "topology": topo, "active_reference": True, "provenance_class": "type_inference"}
        if host == "window_head":
            record["origin"] = "window opening upper edge Y=0,Z=0; hood sits above head"
        elif host == "balcony_access":
            record["origin"] = "facade Y=0, access door bottom Z=0; platform and brackets extend below datum"
        obj["pcg_part_key"] = key
        obj["pcg_part_schema"] = SCHEMA
        obj["pcg_profile"] = json.dumps([profile])
        obj["pcg_geometry_role"] = "closed_attachment"
        obj["pcg_part_dimensions"] = json.dumps(list(dims))
        obj["pcg_part_catalog_json"] = json.dumps(record, ensure_ascii=False)
        obj["pcgv_legacy_family"] = family
        obj["pcgv_host_plane"] = 0.
        obj.asset_mark()
        obj.asset_data.description = descriptor + " / original type inference / compatible PCG host"
        for tag in ("PCG", "standardized", family, evidence):
            obj.asset_data.tags.new(tag)
        points = []
        for name, xyz in (("Host", (0, 0, 0)), ("Top", (0, 0, dims[2])),
                          ("SpanLeft", (-dims[0] / 2, 0, 0)), ("SpanRight", (dims[0] / 2, 0, 0))):
            anchor = bpy.data.objects.new(obj.name + "_Anchor_" + name, None)
            collection.objects.link(anchor)
            anchor.parent = obj
            anchor.location = xyz
            anchor.empty_display_type = "PLAIN_AXES"
            anchor.empty_display_size = .06
            anchor.hide_render = True
            anchor["pcg_anchor_role"] = name
            points.append(anchor)
        assets[key], anchors[key] = obj, points
        families.setdefault(family, []).append(obj)
        catalog.append(record)

    for pattern in ("6over6", "2over2", "1over1"):
        add("BR_Sash_" + pattern, "BR_SashWindow", _sash(pattern), 0, "BR_TERRACE", (1.17, .17, 1.80), pattern + " sash with meeting rail")
    for lights, label in ((2, "Twin"), (3, "Triple")):
        add("BR_Casement_" + label, "BR_StoneCasement", _casement(lights), 1, "BR_COTTAGE", (1.2, .2, 1.32), str(lights) + "-light stone casement")
    for label in ("Panel", "Glazed", "Fanlight"):
        add("BR_Entrance_" + label, "BR_PanelEntrance", _entrance(label), 0, "BR_TERRACE", (.95, .17, 2.85), label + " entrance and overlight")
    for label in ("Plank", "Panel"):
        add("BR_CottageDoor_" + label, "BR_CottageEntrance", _entrance(label, True), 1, "BR_COTTAGE", (1.35, .66, 2.36), label + " cottage entrance")
    for stopped, label in ((True, "Stopped"), (False, "Straight")):
        add("BR_Hood_" + label, "BR_StoneHoodmould", _hood(stopped), 1, "BR_COTTAGE", (1.62, .29, .30), label + " stone window head trim", "window_head")
    for label in ("Dense", "Grouped", "UpperLight"):
        add("EA_Koshi_" + label, "EA_MachiyaLattice", _koshi(label), 2, "EA_MACHIYA", (3.14, .22, 1.74), label + " timber street lattice")
    for count, label in ((10, "Close"), (6, "Wide")):
        add("EA_Mushiko_" + label, "EA_MushikoWindow", _mushiko(count), 2, "EA_MACHIYA", (1.80, .19, .91), label + " plaster upper lattice")
    for label in ("Two", "Three", "Transom"):
        add("EA_Slider_" + label, "EA_SlidingWindow", _slider(label), 3, "EA_HOUSE", (2.57, .17, 2.12), label + " aluminium slider")
    for label, construction in (("Lattice", "Dense"), ("Panel", "Panel")):
        add("EA_MachiyaDoor_" + label, "EA_LatticeEntrance", _koshi(construction, True), 2, "EA_MACHIYA", (1.31, .26, 2.15), label + " timber entrance")
    for label in ("Single", "Glazed"):
        add("EA_SuburbanDoor_" + label, "EA_SlidingEntrance", _slider(label, True), 3, "EA_HOUSE", (2.57, .17, 2.22), label + " access door with fixed side lights")
    for label in ("Picket", "Privacy", "Louvre"):
        add("EA_Balcony_" + label, "EA_Balcony", _balcony(label), 3, "EA_APARTMENT", (6.72, 1.58, 1.03), label + " balcony railing, deck and supported brackets", "balcony_access")
    for label in ("Grid", "Horizontal", "Vertical"):
        add("Common_Curtain_" + label, "EA_CurtainPanel", _curtain(label), 5, "COMMON_CURTAIN", (3., .36, 4.75), label + " curtain expression, sealed glazed cell")
    for label in ("Rectangular", "Recessed", "Chamfered"):
        add("BR_Concrete_" + label, "BR_ConcreteFoldedFrame", _concrete(label), 4, "BR_POSTWAR", (2.5, .70, 3.25), label + " repeated concrete bay")
    collection["pcg_standard_part_schema"] = SCHEMA
    collection["pcg_standard_part_count"] = len(assets)
    return {"assets": assets, "catalog": catalog, "anchors": anchors, "families": families,
            "catalog_by_key": {item["key"]: item for item in catalog}, "source_evidence": SOURCE_EVIDENCE}
