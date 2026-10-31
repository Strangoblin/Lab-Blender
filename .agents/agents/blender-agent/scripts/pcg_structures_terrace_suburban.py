"""Live terrace and detached-house structural grammars.

New local boundary patterns leave accepted prototypes/variants untouched.  A
structure decision constructs the exposed envelope and independent semantic
hosts before surface-family decisions. No handlers, runtime Python or file I/O.
"""
import json
import math

import bmesh
import bpy

from building_detail_assets import MeshBuilder
import pcg_lowrise_profiles as low
import pcg_lowrise_variation as surface
import reference_ea_houses as ea
import pcg_structure_core as core


TERRACE_CANDIDATES = [
    dict(id=0, roof=1, bay=0, balcony=0, wing=0, weight=1),
    dict(id=1, roof=1, bay=1, balcony=0, wing=0, weight=2),
]
SUBURBAN_CANDIDATES = [
    dict(id=i, roof=roof, bay=0, balcony=balcony, wing=wing,
         min_floors=2 if balcony else 1,
         weight=2 if roof == 2 else 1)
    for i, (roof, wing, balcony) in enumerate(
        (r, w, b) for r in (2, 1, 3) for b in (0, 1) for w in (0, 1))
]
FAMILY_IDS = {"BR_SashWindow": 1, "BR_PanelEntrance": 2,
              "EA_SlidingWindow": 9, "EA_SlidingEntrance": 10,
              "EA_Balcony": 11}
ROLE_WINDOW, ROLE_ENTRY, ROLE_ACCESS, ROLE_RAIL, ROLE_ROOF_SERVICE, ROLE_TRIM = 1, 2, 3, 4, 6, 7


def _store(g, geo, name, value, kind="INT", domain="POINT"):
    n = g.node("GeometryNodeStoreNamedAttribute", "Semantic " + name,
               data_type=kind, domain=domain)
    g.put(n, "Geometry", geo)
    g.put(n, "Name", name)
    g.put(n, "Value", value)
    return n.outputs["Geometry"]


def _matlist(palettes, profile):
    colors = palettes.get(profile, palettes.get(low.LABELS[profile], palettes))
    fallback = next(v for v in colors.values() if isinstance(v, bpy.types.Material))
    return [colors.get(key, fallback) for key in low.KEYS]


class Parts:
    def __init__(self, g, profile, assets, standard):
        self.g, self.profile = g, profile
        self.assets = assets.get("assets", assets)
        self.families = surface._families(standard)
        self.categories = {}
        self.catalog = []

    def category(self, key):
        if key not in self.categories:
            channel = FAMILY_IDS[key]
            self.categories[key] = core.surface_category(
                self.g, self.profile, channel, len(self.families[key]))
            self.catalog.append(dict(family=key, channel=channel,
                                     assets=[o.name for o in self.families[key]]))
        return self.categories[key]

    def part(self, key, x, y, z, width, height, angle=0., host_id=0):
        g = self.g
        category = self.category(key)
        variants = [low._detail(g, {key: obj}, key, x, y, z, width, height, angle,
                               label=obj.name + " certified nominal host")
                    for obj in self.families[key]]
        geo = surface._choose(g, variants, category, "GEOMETRY", key + " surface expression")
        geo = _store(g, geo, "pcg_variant_id", category, domain="FACE")
        geo = _store(g, geo, "pcg_channel_id", FAMILY_IDS[key], domain="FACE")
        return _store(g, geo, "pcg_host_id", host_id, domain="FACE")


def _host_line(g, position, nominal, host_id, role, count=1, offset=(0, 0, 0),
               floor=0, facade=0, slot=0, family=0, angle=0., support=-1,
               opening=-1, roof=-1, clearance=.15):
    """One independent installation slot repeated at explicit unit addresses.

    Index is the logical MeshLine unit address, never an implicit random ID.
    Each slot has its own point carrier, so adding another slot cannot reindex
    any existing host. Floor/facade/slot fields are explicit grammar constants.
    """
    n = g.node("GeometryNodeMeshLine", "Independent semantic host " + str(host_id), mode="OFFSET")
    g.put(n, "Count", count)
    g.put(n, "Start Location", position)
    g.put(n, "Offset", offset)
    index = g.node("GeometryNodeInputIndex", "Logical unit address for host " + str(host_id))
    uid = index.outputs["Index"]
    identity = g.math("ADD", host_id + floor * 1000,
                      g.math("MULTIPLY", uid, 100), "Stable unit/floor/slot host address")
    opening_identity = (g.math("ADD", opening + floor * 1000,
                              g.math("MULTIPLY", uid, 100), "Stable resolved opening address")
                        if isinstance(opening, int) and opening >= 0 else opening)
    geo = n.outputs["Mesh"]
    for name, value, kind in (
        ("host_id", identity, "INT"), ("pcg_host_id", identity, "INT"),
        ("host_role", role, "INT"), ("unit_id", uid, "INT"),
        ("floor_id", floor, "INT"), ("facade_id", facade, "INT"),
        ("semantic_slot", slot, "INT"), ("nominal_size", nominal, "FLOAT_VECTOR"),
        ("orientation", g.vector(z=angle), "FLOAT_VECTOR"),
        ("support_id", support, "INT"), ("opening_id", opening_identity, "INT"),
        ("roof_plane_id", roof, "INT"), ("clearance", clearance, "FLOAT"),
        ("allowed_family", family, "INT")):
        geo = _store(g, geo, name, value, kind)
    pos = g.node("GeometryNodeInputPosition", "Resolved installation position")
    return _store(g, geo, "position", pos.outputs["Position"], "FLOAT_VECTOR")


def _enabled(g, test, geo, label):
    return g.switch("GEOMETRY", test, None, geo, label)


def _palette_finish(g, profile, p, state, body, essential, required, optional, hosts):
    """Copy/tint only installed materials; retain geometry and source shaders."""
    materials = surface._referenced_materials(g.tree, {})
    category = core.surface_category(g, profile, 8, 3)
    cache, streams = {}, []
    for name, geometry in (("Body", body), ("Essential", essential),
                           ("Required", required), ("Optional", optional)):
        streams.append(surface._palette(g, profile, geometry, category,
                                        materials, cache, name))
    g.tree["pcgs_palette_policy"] = "Stable surface channel 8 selects three coherent regional palettes by cloning installed source materials; no geometry changes or source shader edits."
    return core.finish(g, profile, p, state, *streams, hosts)


def _surface_units(g, geo, count, offset, origin, host_id, floor=0, label="Semantic surface units"):
    """Transport explicit unit addresses to realized faces, then form host keys."""
    line = g.node("GeometryNodeMeshLine", label + " logical addresses", mode="OFFSET")
    g.put(line, "Count", count)
    g.put(line, "Start Location", origin)
    g.put(line, "Offset", offset)
    index = g.node("GeometryNodeInputIndex", label + " explicit unit address")
    points = _store(g, line.outputs["Mesh"], "pcg_unit_id", index.outputs["Index"])
    inst = g.node("GeometryNodeInstanceOnPoints", label)
    g.put(inst, "Points", points)
    g.put(inst, "Instance", geo)
    real = g.node("GeometryNodeRealizeInstances", label + " realized address carriers")
    g.put(real, "Geometry", inst.outputs["Instances"])
    read = g.node("GeometryNodeInputNamedAttribute", label + " persistent unit address", data_type="INT")
    g.put(read, "Name", "pcg_unit_id")
    identity = g.math("ADD", host_id + floor * 1000,
                      g.math("MULTIPLY", read.outputs["Attribute"], 100))
    result = _store(g, real.outputs["Geometry"], "pcg_host_id", identity, domain="FACE")
    result = _store(g, result, "unit_id", read.outputs["Attribute"], domain="FACE")
    return _store(g, result, "floor_id", floor, domain="FACE")


def _terrace_templates(coll, mats, canted=False):
    """Conforming unit strip, with entrance caps matching the certified asset.

    The full nominal entrance is .89FH. Its standard opaque leaf occupies
    2.17/2.85 of that height and its overlight fills the rest. New body patches
    use those same intervals, avoiding an old opaque pier behind upper glass.
    """
    perim = ([(0., -.5), (.076, -.5), (.196, -.595), (.524, -.595),
              (.644, -.5), (1., -.5), (1., .5), (0., .5)] if canted
             else [(0., -.5), (1., -.5), (1., .5), (0., .5)])
    ground, upper = [[] for _ in perim], [[] for _ in perim]
    door_top = .075 + .89 * 2.17 / 2.85
    if canted:
        for edge in (1, 2, 3):
            ground[edge] = upper[edge] = [(.13, .87, .275, .84, "window")]
        ground[4] = [(.24, .77, .075, door_top, "door"), (.24, .77, door_top, .965, "window")]
        upper[4] = [(.18, .84, .275, .84, "window")]
    else:
        ground[0] = [(.14, .32, .275, .84, "window"), (.39, .57, .275, .84, "window"),
                     (.7295, .9185, .075, door_top, "door"), (.7295, .9185, door_top, .965, "window")]
        upper[0] = [(.14, .32, .275, .84, "window"), (.39, .57, .275, .84, "window"),
                    (.70808, .94304, .275, .84, "window")]
    rear_edge = 6 if canted else 2
    ground[rear_edge] = upper[rear_edge] = [(.11, .34, .275, .84, "window"), (.56, .79, .275, .84, "window")]
    zs = sorted({0., 1., *(v for ops in ground + upper for op in ops for v in op[2:4])})
    us = [sorted({0., 1., *(v for op in a + b for v in op[:2])}) for a, b in zip(ground, upper)]
    boundary = [(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                for edge, (a, b) in enumerate(zip(perim, perim[1:] + perim[:1]))
                for t in us[edge][:-1]]

    def strip(ops, name):
        m = MeshBuilder(mats)
        for edge, (a, b) in enumerate(zip(perim, perim[1:] + perim[:1])):
            if edge in ((5, 7) if canted else (1, 3)):
                continue
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            normal = (dy / length, -dx / length)
            for u0, u1 in zip(us[edge], us[edge][1:]):
                for z0, z1 in zip(zs, zs[1:]):
                    found = next((op for op in ops[edge] if op[0] < (u0 + u1) / 2 < op[1]
                                  and op[2] < (z0 + z1) / 2 < op[3]), None)
                    outer = [(a[0] + u * dx, a[1] + u * dy, z)
                             for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
                    inner = [(x - normal[0] * .022, y - normal[1] * .022, z)
                             for x, y, z in outer] if found else outer
                    m.polyhedron(inner, [(0, 1, 2, 3)], 6 if found and found[4] == "door" else 5 if found else 0)
                    if found:
                        shared_bottom = any(op is not found and abs(op[3] - z0) < 1e-7
                                            and op[0] < (u0+u1)/2 < op[1] for op in ops[edge])
                        shared_top = any(op is not found and abs(op[2] - z1) < 1e-7
                                         and op[0] < (u0+u1)/2 < op[1] for op in ops[edge])
                        checks = (abs(z0 - found[2]) < 1e-7 and not shared_bottom,
                                  abs(u1 - found[1]) < 1e-7,
                                  abs(z1 - found[3]) < 1e-7 and not shared_top,
                                  abs(u0 - found[0]) < 1e-7)
                        for j, yes in enumerate(checks):
                            if yes:
                                k = (j + 1) % 4
                                m.polyhedron([outer[j], outer[k], inner[k], inner[j]], [(0, 1, 2, 3)], 2)
        return low._obj(m, "PCGS_Terrace" + ("Canted_" if canted else "Flat_") + name, coll, mats)

    result = dict(ground=strip(ground, "ground"), upper=strip(upper, "upper"))
    for name, z, reverse in (("bottom", 0., True), ("top", 1., False)):
        m = MeshBuilder(mats)
        ids = tuple(range(len(boundary)))
        m.polyhedron([(x, y, z) for x, y in boundary],
                     [tuple(reversed(ids)) if reverse else ids], 7 if reverse else 0)
        result[name] = low._obj(m, "PCGS_Terrace" + ("Canted_" if canted else "Flat_") + name, coll, mats)
    for name, x in (("left", 0.), ("right", 1.)):
        m = MeshBuilder(mats)
        for z0, z1 in zip(zs, zs[1:]):
            m.polyhedron([(x, -.5, z0), (x, .5, z0), (x, .5, z1), (x, -.5, z1)],
                         [(0, 1, 2, 3)] if name == "right" else [(3, 2, 1, 0)], 0)
        result[name] = low._obj(m, "PCGS_Terrace" + ("Canted_" if canted else "Flat_") + name, coll, mats)
    return result, perim


def _terrace_body(g, p, templates):
    uw, d, fh, floors, units = (p[k] for k in ("unitw", "depth", "fh", "floors", "units"))
    h = g.math("MULTIPLY", floors, fh)
    origin = g.vector(x=g.math("MULTIPLY", p["width"], -.5))
    dx, dz = g.vector(x=uw), g.vector(z=fh)
    def unitsgeo(name, eave=fh):
        return low._repeat(g, low._deform(g, templates[name], uw, d, eave), units, dx, origin,
                           "PCGS terrace " + name + " logical units")
    ground = unitsgeo("ground")
    upper = low._repeat(g, unitsgeo("upper"), g.math("MAXIMUM", g.math("SUBTRACT", floors, 1), 1),
                        dz, g.vector(z=fh), "PCGS terrace upper storeys")
    upper = _enabled(g, g.math("GREATER_THAN", floors, 1), upper, "Actual upper-storey boundary")
    sides = []
    for name, sign in (("left", -.5), ("right", .5)):
        geo = low._deform(g, templates[name], 0., d, fh)
        geo = low._transform(g, geo, g.vector(x=g.math("MULTIPLY", p["width"], sign)))
        sides.append(low._repeat(g, geo, floors, dz, label="Exposed terrace " + name + " endwall"))
    return low._weld(g, [ground, upper, unitsgeo("bottom"), unitsgeo("top", h), *sides],
                     "One continuous terrace body without party walls")


def _build_terrace(assets, palettes, standard, coll):
    g = core.new_graph(0)
    p = low._parameters(g, 0)
    state = core.resolve(g, 0, TERRACE_CANDIDATES, baseline_id=1, p=p)
    mats = _matlist(palettes, 0)
    parts = Parts(g, 0, assets, standard)
    canted, outline = _terrace_templates(coll, mats, True)
    flat, _ = _terrace_templates(coll, mats)
    body = g.switch("GEOMETRY", state["bay"], _terrace_body(g, p, flat), _terrace_body(g, p, canted),
                    "Resolved flat or integral canted envelope")
    h = g.math("MULTIPLY", p["floors"], p["fh"])
    w, d, fh, uw = (p[k] for k in ("width", "depth", "fh", "unitw"))
    origin = g.vector(x=g.math("MULTIPLY", w, -.5))
    dx = g.vector(x=uw)
    rooftemplate = low._roof_template(coll, mats, "PCGS_Terrace_ContinuousGableRoof",
                                      -.515, .515, -.53, .53, 1., 1.)
    roof = low._deform(g, rooftemplate, w, d, h, p["rise"], "Continuous street gable roof")
    cap = MeshBuilder(mats)
    verts = [(x, y, 1.) for x, y in outline[1:5]] + [(.36, -.50, 1.22)]
    cap.polyhedron(verts, [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], 1)
    capobj = low._obj(cap, "PCGS_TerraceCanted_RequiredCap", coll, mats,
                      lambda v: (v.x, v.y, 1., (v.z - 1.) / 1.22))
    capgeo = low._repeat(g, low._deform(g, capobj, uw, d, h, p["rise"]), p["units"], dx, origin)
    essential = g.join([roof, _enabled(g, state["bay"], capgeo, "Canted caps only with canted body")])
    optional, hosts = [], []

    def front_slots(canted_mode):
        rows, hostrows = [], []
        for floor in range(4):
            floor_enabled = g.math("GREATER_THAN", p["floors"], floor)
            z = g.math("MULTIPLY", fh, floor + .275)
            specs = []
            if canted_mode:
                for slot, edge in enumerate((1, 2, 3)):
                    a, b = outline[edge], outline[edge + 1]
                    tx, ty = g.math("MULTIPLY", uw, b[0] - a[0]), g.math("MULTIPLY", d, b[1] - a[1])
                    length = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", tx, tx), g.math("MULTIPLY", ty, ty)))
                    specs.append((slot, g.math("MULTIPLY", uw, (a[0] + b[0]) / 2),
                                  g.math("MULTIPLY", d, (a[1] + b[1]) / 2),
                                  g.math("MULTIPLY", length, .74), g.math("ARCTAN2", ty, tx)))
            else:
                specs = [(0, g.math("MULTIPLY", uw, .23), g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", uw, .18), 0.),
                         (1, g.math("MULTIPLY", uw, .48), g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", uw, .18), 0.)]
            if floor > 0:
                specs.append((3, g.math("MULTIPLY", uw, .82556), g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", uw, .23496), 0.))
            for slot, x, y, width, angle in specs:
                ident = 10000 + slot
                hh = g.math("MULTIPLY", fh, .565)
                geo = parts.part("BR_SashWindow", x, y, z, width, hh, angle, ident + floor * 1000)
                rows.append(_enabled(g, floor_enabled, _surface_units(g, geo, p["units"], dx, origin, ident, floor), "Existing front sash floor"))
                pos = g.vector(g.math("ADD", x, g.math("MULTIPLY", w, -.5)), y, z)
                hostrows.append(_enabled(g, floor_enabled,
                    _host_line(g, pos, g.vector(width, .22, hh), ident, ROLE_WINDOW, p["units"], dx,
                               floor, 0, slot, FAMILY_IDS["BR_SashWindow"], angle, opening=ident), "Existing front hosts"))
        return g.join(rows), g.join(hostrows)
    cgeo, chost = front_slots(True)
    fgeo, fhost = front_slots(False)
    optional.append(g.switch("GEOMETRY", state["bay"], fgeo, cgeo))
    hosts.append(g.switch("GEOMETRY", state["bay"], fhost, chost))
    for floor in range(4):
        for slot, x in enumerate((.325, .775)):
            xx, yy, zz = g.math("MULTIPLY", uw, x), g.math("MULTIPLY", d, .5), g.math("MULTIPLY", fh, floor + .275)
            ww, hh = g.math("MULTIPLY", uw, .23), g.math("MULTIPLY", fh, .565)
            ident = 10110 + slot
            present = g.math("GREATER_THAN", p["floors"], floor)
            geo = parts.part("BR_SashWindow", xx, yy, zz, ww, hh, math.pi, ident + floor * 1000)
            optional.append(_enabled(g, present, _surface_units(g, geo, p["units"], dx, origin, ident, floor), "Existing rear sash floor"))
            hosts.append(_enabled(g, present, _host_line(g,
                g.vector(g.math("ADD", xx, g.math("MULTIPLY", w, -.5)), yy, zz), g.vector(ww, .22, hh),
                ident, ROLE_WINDOW, p["units"], dx, floor, 2, slot, 1, math.pi, opening=ident), "Existing rear hosts"))
    doorw = g.math("MULTIPLY", uw, .189)
    # The certified entrance includes the overlight: its nominal host reaches
    # .965FH, while its lower opaque patch follows the certified leaf ratio.
    doorh = g.math("MULTIPLY", fh, .89)
    xx, yy, zz = g.math("MULTIPLY", uw, .824), g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", fh, .075)
    door = parts.part("BR_PanelEntrance", xx, yy, zz, doorw, doorh, host_id=10020)
    optional.append(_surface_units(g, door, p["units"], dx, origin, 10020,
                                    label="Visible offset entrance per dwelling"))
    hosts.append(_host_line(g, g.vector(g.math("ADD", xx, g.math("MULTIPLY", w, -.5)), yy, zz),
                            g.vector(doorw, .25, doorh), 10020, ROLE_ENTRY, p["units"], dx,
                            facade=0, slot=20, family=2, opening=10020, clearance=.6))
    chimneyz = g.math("ADD", h, g.math("SUBTRACT", p["rise"], .28))
    chimney = low._detail(g, parts.assets, "BR_TerraceChimney", 0., 0., chimneyz, .65, 1.7)
    chimney = _store(g, chimney, "pcg_channel_id", 105, domain="FACE")
    chimney = _store(g, chimney, "pcg_variant_id", 0, domain="FACE")
    count = g.math("ADD", p["units"], 1)
    optional.append(_surface_units(g, chimney, count, dx, origin, 20000,
                                    label="Fixed party-boundary chimney addresses"))
    chimney_dims = low._asset_dimensions(parts.assets["BR_TerraceChimney"])
    hosts.append(_host_line(g, g.vector(g.math("MULTIPLY", w, -.5), 0., chimneyz),
                            (.65, chimney_dims[1], 1.7), 20000, ROLE_ROOF_SERVICE,
                            count=count, offset=dx, facade=4, slot=50, family=105,
                            roof=0, clearance=.25))
    parts.catalog.append(dict(family="BR_TerraceChimney", channel=105,
                              assets=[parts.assets["BR_TerraceChimney"].name],
                              policy="fixed geometry, semantic roof-service hosts, palette only"))
    # Trim paths use the actual structural outline, never cross the entry at
    # low sill level; the high frieze sits above its complete overlight host.
    trim_category = core.surface_category(g, 0, 30, 3)
    def trim(perim):
        beams, high, blocks = [], [], []
        for edge, (a, b) in enumerate(zip(perim, perim[1:] + perim[:1])):
            if abs(a[0] - b[0]) < 1e-7 and a[0] in (0., 1.):
                continue
            tx, ty = g.math("MULTIPLY", uw, b[0] - a[0]), g.math("MULTIPLY", d, b[1] - a[1])
            length = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", tx, tx), g.math("MULTIPLY", ty, ty)))
            angle = g.math("ARCTAN2", ty, tx)
            x, y = g.math("MULTIPLY", uw, (a[0]+b[0])/2), g.math("MULTIPLY", d, (a[1]+b[1])/2)
            high.append(surface._cube(g, g.vector(length, .10, .065), g.vector(x, y, g.math("MULTIPLY", fh, .99)), mats[2], "Resolved continuous upper frieze", angle))
            # Only bay/window strips or rear get low bands, so front doors
            # remain clear in both the flat and canted configurations.
            if a[1] == .5 or (len(perim) > 4 and edge in (0, 1, 2, 3)):
                beams.append(surface._cube(g, g.vector(length, .10, .085), g.vector(x, y, g.math("MULTIPLY", fh, .17)), mats[2], "Resolved sill strip", angle))
            for u in (.08, .92):
                blocks.append(surface._cube(g, (.085, .10, .10), g.vector(
                    g.math("MULTIPLY", uw, a[0]+u*(b[0]-a[0])),
                    g.math("MULTIPLY", d, a[1]+u*(b[1]-a[1])),
                    g.math("MULTIPLY", fh, .94)), mats[2], "Supported edge corbel", angle))
        chosen = surface._choose(g, [g.join(beams), g.join([*beams, *high]), g.join([*beams, *high, *blocks])], trim_category, "GEOMETRY", "Coherent trim style")
        chosen = low._repeat(g, chosen, p["units"], dx, origin)
        return low._repeat(g, chosen, p["floors"], g.vector(z=fh))
    optional.append(g.switch("GEOMETRY", state["bay"], trim([(0.,-.5),(1.,-.5),(1.,.5),(0.,.5)]), trim(outline)))
    g.tree["pcg_surface_families_json"] = json.dumps(parts.catalog)
    g.tree["pcgs_actual_supported_dimensions"] = json.dumps(dict(
        unit_frontage=[4.3,7.],Depth=[6.,14.],FloorHeight=[2.6,3.6],
        RoofHeight=[.9,3.],Floors=[1,4],Units=[1,8]))
    g.tree["pcg_local_structure_policy"] = "Integral canted or flat terrace shell; continuous gable roof; no shared party walls; correlated entire-row bay mode."
    g.tree["pcgs_baseline_differences_json"] = json.dumps([
        "The new entrance opaque/glass sealing intervals match the standard asset's 2.17/2.85 leaf ratio and complete .89FH opening; old source templates remain unchanged.",
        "Rear sash attachment centers are corrected from .755UW to .775UW to match the actual recessed opening.",
        "New semantic host streams and fixed required-structure outputs are independent of surface Seed."
    ])
    return _palette_finish(g, 0, p, state, body, essential, g.join([]), g.join(optional), g.join(hosts))


def _suburban_templates(coll, colors):
    result = {}
    for floors in (1, 2, 3):
        for wing in (False, True):
            for balcony in (False, True):
                if balcony and floors == 1:
                    continue
                boxes = [((-.5, -.5, 0), (.5, .5, float(floors)))]
                if wing:
                    boxes.append(((.5, -.319, 0), (.923, .5, .967)))
                windows = []
                for floor in range(floors):
                    for slot, (lo, hi) in enumerate(((-.396, -.034), (.036, .411))):
                        if floor == 0 and not wing and slot == 1:
                            windows.append(ea._window(1, -.5, -1, .24, .41, .03, .81, "door", .035))
                        else:
                            bottom = floor + (.03 if floor == 1 and balcony else .18)
                            windows.append(ea._window(1, -.5, -1, lo, hi, bottom, floor + .88,
                                                      "patio_door" if floor == 1 and balcony else "window", .025))
                    for sign in (-1, 1):
                        if sign == 1 and wing and floor == 0:
                            continue
                        for lo, hi in ((-.285, -.09), (.19, .37)):
                            windows.append(ea._window(0, sign * .5, sign, lo, hi, floor+.33, floor+.76, depth=.025))
                    windows.append(ea._window(1, .5, 1, -.30, .16, floor+.30, floor+.76, depth=.025))
                if wing:
                    windows.extend([ea._window(1, -.319, -1, .568, .738, .03, .81, "door", .035),
                                    ea._window(0, .923, 1, -.14, .22, .34, .755, depth=.025)])
                name = "PCGS_Suburban_Union_f%d_w%d_b%d" % (floors, wing, balcony)
                result[floors, wing, balcony] = low._axis_shell(coll, colors, name, boxes, windows,
                                                              lambda v: (v.x, v.y, v.z, 0.))
    return result


def _balcony_components(obj, coll, label):
    """Split certified closed components by their actual installation role.

    Standard balcony builders place the complete deck and both braces at z<=0;
    every railing component lies above deck level. No material-index inference,
    partial face extraction, repeated platform or opaque extra balcony body.
    """
    neighbors = {v.index: set() for v in obj.data.vertices}
    for edge in obj.data.edges:
        a, b = edge.vertices
        neighbors[a].add(b)
        neighbors[b].add(a)
    structural, rail = set(), set()
    remaining = set(neighbors)
    while remaining:
        component, stack = set(), [next(iter(remaining))]
        while stack:
            vertex = stack.pop()
            if vertex in component:
                continue
            component.add(vertex)
            stack.extend(neighbors[vertex] - component)
        remaining -= component
        maximum = max(obj.data.vertices[i].co.z for i in component)
        (structural if maximum <= .00001 else rail).update(component)
    if not structural or not rail:
        raise ValueError("Uncertified balcony semantic component partition: " + obj.name)
    results = []
    for role, keep in (("FixedDeckAndBraces", structural), ("RequiredRailing", rail)):
        m = MeshBuilder(list(obj.data.materials))
        ids = {old: new for new, old in enumerate(sorted(keep))}
        m.vertices = [tuple(obj.data.vertices[i].co) for i in sorted(keep)]
        for face in obj.data.polygons:
            if all(i in keep for i in face.vertices):
                m.faces.append(tuple(ids[i] for i in face.vertices))
                m.material_indices.append(face.material_index)
        result = m.object("PCGS_Balcony_" + label + "_" + role, coll, list(obj.data.materials))
        low._normals(result.data, weld=False)
        result.hide_render = True
        result.hide_set(True)
        result["pcg_part_dimensions"] = json.dumps([6.72, 1.58, 1.03])
        result["pcg_component_role"] = role
        result["pcg_source_asset"] = obj.name
        results.append(result)
    return results


def _flat_roof(g, width, depth, h, mats, label, centerx=0., centery=0.):
    slab = surface._cube(g, g.vector(g.math("ADD", width, .10), g.math("ADD", depth, .10), .13),
                         g.vector(centerx, centery, g.math("ADD", h, .065)), mats[1], label + " sealed roof slab")
    ring = []
    for sign in (-1., 1.):
        ring.append(surface._cube(g, g.vector(g.math("ADD", width, .16), .16, .36),
                    g.vector(centerx, g.math("ADD", centery, g.math("MULTIPLY", depth, sign*.5)), g.math("ADD", h, .25)),
                    mats[0], label + " front/rear parapet"))
        # Small positive corner overlaps make the exact union robust instead
        # of asking it to fuse merely touching coplanar beam end faces.
        ring.append(surface._cube(g, g.vector(.16, g.math("ADD", depth, .16), .36),
                    g.vector(g.math("ADD", centerx, g.math("MULTIPLY", width, sign*.5)), centery, g.math("ADD", h, .25)),
                    mats[0], label + " side parapet"))
    return _roof_union(g, [slab, *ring], label + " continuous flat roof and parapet")


def _roof_union(g, geometries, label):
    """Exact union of small certified closed roof volumes, not body remeshing."""
    n = g.node("GeometryNodeMeshBoolean", label, operation="UNION", solver="EXACT")
    # UNION exposes the multi-input Mesh 2 socket; Mesh 1 is inactive.
    for geo in geometries:
        g.put(n, "Mesh 2", geo)
    g.put(n, "Self Intersection", True)
    # Independent semantic coordinate arithmetic may differ by a few float
    # ULPs on coincident parapet faces. Merge only those numerical seam points;
    # the 10-micrometre tolerance is far below the smallest certified detail.
    clean = g.node("GeometryNodeMergeByDistance", label + " numerical seam cleanup")
    g.put(clean, "Geometry", n.outputs["Mesh"])
    g.put(clean, "Distance", .00001)
    return clean.outputs["Geometry"]


def _build_suburban(assets, palettes, standard, coll):
    g = core.new_graph(3)
    p = low._parameters(g, 3)
    state = core.resolve(g, 3, SUBURBAN_CANDIDATES, baseline_id=3, p=p)
    p["wing"] = state["wing"]
    mats = _matlist(palettes, 3)
    colors = dict(zip(low.KEYS, mats))
    parts = Parts(g, 3, assets, standard)
    templates = _suburban_templates(coll, colors)
    body = None
    for floor in (1, 2, 3):
        variants = []
        for wing in (False, True):
            no = low._deform(g, templates[floor, wing, False], p["width"], p["depth"], p["fh"])
            if floor > 1:
                yes = low._deform(g, templates[floor, wing, True], p["width"], p["depth"], p["fh"])
                no = g.switch("GEOMETRY", state["balcony"], no, yes, "Real access slot or normal window well")
            variants.append(no)
        selected = g.switch("GEOMETRY", state["wing"], *variants, "Joined genkan wing or visible main-front entry")
        body = g.switch("GEOMETRY", g.math("COMPARE", p["floors"], floor), body, selected, "Resolved live storey envelope")
    w, d, fh = (p[k] for k in ("width", "depth", "fh"))
    h = g.math("MULTIPLY", p["floors"], fh)
    roofs = []
    for hip in (False, True):
        roof = low._roof_template(coll, mats, "PCGS_Suburban_" + ("Hip" if hip else "Gable"),
                                  -.608, .608, -.611, .611, 1., 1., hip)
        roofs.append(low._deform(g, roof, w, d, h, p["rise"]))
    roof = g.switch("GEOMETRY", g.math("COMPARE", state["roof"], 2), roofs[0], roofs[1])
    roof = g.switch("GEOMETRY", g.math("COMPARE", state["roof"], 3), roof,
                    _flat_roof(g, w, d, h, mats, "Main house"), "Certified pitched or modern-flat branch")
    wingroof = low._roof_template(coll, mats, "PCGS_Suburban_GenkanRoof", .494, 1.007, -.406, .587, .967, 1., True)
    winggeo = low._deform(g, wingroof, w, d, fh, g.math("MULTIPLY", p["rise"], .55))
    winggeo = g.switch("GEOMETRY", g.math("COMPARE", state["roof"], 3), winggeo,
                       _flat_roof(g, g.math("MULTIPLY", w, .423), g.math("MULTIPLY", d, .819),
                                  g.math("MULTIPLY", fh, .967), mats, "Genkan wing",
                                  g.math("MULTIPLY", w, .7115), g.math("MULTIPLY", d, .0905)))
    separate = g.join([roof, _enabled(g, state["wing"], winggeo, "Necessary lower genkan roof")])
    joined = _roof_union(g, [roof, winggeo], "One-storey main and genkan roof real union seam")
    share_roof = g.boolean("AND", state["wing"], g.math("COMPARE", p["floors"], 1))
    roofassembly = g.switch("GEOMETRY", share_roof, separate, joined,
                            "Single-storey overlapping roofs replaced by one exposed boundary")
    essentials = [roofassembly]
    optional, hosts, required = [], [], []

    def slot(ident, role, floor, facade, local_slot, x, y, z, ww, hh, angle=0., present=True, key="EA_SlidingWindow"):
        geo = parts.part(key, x, y, z, ww, hh, angle, ident + floor*1000)
        access = g.math("COMPARE", role, ROLE_ACCESS)
        family = FAMILY_IDS[key]
        if floor == 1 and facade == 0:
            # Access hosts receive certified doors with leaf and handle, never
            # a stretched window assembly. The ordinary window family remains
            # selected only when the balcony/access grammar is off.
            door = parts.part("EA_SlidingEntrance", x, y, z, ww, hh, angle, ident + floor*1000)
            geo = g.switch("GEOMETRY", access, geo, door, "Certified balcony access door or ordinary window")
            family = g.switch("INT", access, FAMILY_IDS[key], FAMILY_IDS["EA_SlidingEntrance"])
        optional.append(_enabled(g, present, geo, "Resolved surface slot " + str(ident)))
        passage = g.boolean("OR", access, g.math("COMPARE", role, ROLE_ENTRY))
        host = _host_line(g, g.vector(x, y, z), g.vector(ww, .20, hh), ident, role,
                          floor=floor, facade=facade, slot=local_slot, family=family,
                          angle=angle, opening=ident,
                          support=g.switch("INT", access, -1, 30040),
                          clearance=g.switch("FLOAT", passage, .15, .55))
        hosts.append(_enabled(g, present, host, "Independent structural host " + str(ident)))

    for floor in range(3):
        exists = g.math("GREATER_THAN", p["floors"], floor)
        for local_slot, (lo, hi) in enumerate(((-.396, -.034), (.036, .411))):
            present = exists
            if floor == 0 and local_slot == 1:
                present = g.boolean("AND", exists, state["wing"])
            bottom = g.switch("FLOAT", state["balcony"], .18, .03) if floor == 1 else .18
            zz = g.math("MULTIPLY", fh, g.math("ADD", floor, bottom))
            hh = g.math("MULTIPLY", fh, g.math("SUBTRACT", .88, bottom))
            role = ROLE_ACCESS if floor == 1 else ROLE_WINDOW
            # Role changes with the actual access grammar, not the part name.
            actual_role = g.switch("INT", state["balcony"], ROLE_WINDOW, role) if floor == 1 else role
            slot(30000+local_slot, actual_role, floor, 0, local_slot,
                 g.math("MULTIPLY", w, (lo+hi)/2), g.math("MULTIPLY", d, -.5), zz,
                 g.math("MULTIPLY", w, hi-lo), hh, present=present)
        for sign, facade in ((-1, 3), (1, 1)):
            present = exists
            if sign == 1 and floor == 0:
                present = g.boolean("AND", exists, g.boolean("NOT", state["wing"]))
            for local_slot, (lo, hi) in enumerate(((-.285,-.09),(.19,.37))):
                slot(30010+facade*3+local_slot, ROLE_WINDOW, floor, facade, local_slot,
                     g.math("MULTIPLY", w, sign*.5), g.math("MULTIPLY", d, (lo+hi)/2),
                     g.math("MULTIPLY", fh, floor+.33), g.math("MULTIPLY", d, hi-lo),
                     g.math("MULTIPLY", fh, .43), sign*math.pi/2, present)
        slot(30022, ROLE_WINDOW, floor, 2, 0, g.math("MULTIPLY", w, -.07), g.math("MULTIPLY", d, .5),
             g.math("MULTIPLY", fh, floor+.30), g.math("MULTIPLY", w, .46),
             g.math("MULTIPLY", fh, .46), math.pi, exists)
    # Entry responsibility always resolves to a visible front: wing or main.
    entryx = g.math("MULTIPLY", w, g.switch("FLOAT", state["wing"], .325, .653))
    entryy = g.math("MULTIPLY", d, g.switch("FLOAT", state["wing"], -.5, -.319))
    slot(30030, ROLE_ENTRY, 0, 0, 30, entryx, entryy, g.math("MULTIPLY", fh, .03),
         g.math("MULTIPLY", w, .17), g.math("MULTIPLY", fh, .78), key="EA_SlidingEntrance")
    slot(30031, ROLE_WINDOW, 0, 1, 31, g.math("MULTIPLY", w, .923), g.math("MULTIPLY", d, .04),
         g.math("MULTIPLY", fh, .34), g.math("MULTIPLY", d, .36), g.math("MULTIPLY", fh, .415),
         math.pi/2, state["wing"])
    # Porch sits above the passage; the mature decorative genkan object has
    # side pillars that used to collide with the broadened door, so this local
    # complete canopy uses the resolved entry host instead.
    porch = surface._cube(g, g.vector(g.math("MULTIPLY", w, .28), .72, .14),
                          g.vector(entryx, g.math("SUBTRACT", entryy, .28), g.math("MULTIPLY", fh, .88)),
                          mats[1], "Necessary front-entry rain canopy")
    essentials.append(porch)
    railing_variants = []
    decks = []
    for i, obj in enumerate(parts.families["EA_Balcony"]):
        deck, rail = _balcony_components(obj, coll, str(i))
        decks.append(deck)
        railing_variants.append(low._detail(g, {"rail": rail}, "rail", g.math("MULTIPLY", w, -.017),
            g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", fh, 1.03),
            g.math("MULTIPLY", w, .94), 1.30, depth=1.58))
    # Exact component coordinates of all three fixed parts must match.
    fingerprints = [([(tuple(v.co)) for v in o.data.vertices], [tuple(f.vertices) for f in o.data.polygons]) for o in decks]
    if any(signature != fingerprints[0] for signature in fingerprints[1:]):
        raise ValueError("Standard balcony choices disagree on fixed platform/support geometry")
    deckgeo = low._detail(g, {"deck": decks[0]}, "deck", g.math("MULTIPLY", w, -.017),
                g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", fh, 1.03),
                g.math("MULTIPLY", w, .94), 1.30, depth=1.58)
    essentials.append(_enabled(g, state["balcony"], deckgeo, "Fixed balcony deck and certified cantilever braces"))
    railing = surface._choose(g, railing_variants, parts.category("EA_Balcony"), "GEOMETRY", "Required railing surface style")
    railing = _store(g, railing, "pcg_variant_id", parts.category("EA_Balcony"), domain="FACE")
    railing = _store(g, railing, "pcg_channel_id", FAMILY_IDS["EA_Balcony"], domain="FACE")
    railing = _store(g, railing, "pcg_host_id", 31040, domain="FACE")
    required.append(_enabled(g, state["balcony"], railing, "Railing survives Details false"))
    hosts.append(_enabled(g, state["balcony"], _host_line(g,
                 g.vector(g.math("MULTIPLY", w, -.017), g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", fh, 1.03)),
                 g.vector(g.math("MULTIPLY", w, .94), 1.58, 1.30), 30040, ROLE_RAIL,
                 floor=1, facade=0, slot=40, family=11, support=30040, opening=30000, clearance=.8), "Resolved independent railing host"))
    rightplane = g.math("MULTIPLY", w, g.switch("FLOAT", state["wing"], .5, .923))
    optional.append(low._detail(g, parts.assets, "Common_RoofHVAC", g.math("ADD", rightplane, .54),
                               g.math("MULTIPLY", d, .10), 0., .9, .75, depth=.50,
                               label="Fixed ground-supported side service HVAC"))
    g.tree["pcg_surface_families_json"] = json.dumps(parts.catalog)
    g.tree["pcgs_actual_supported_dimensions"] = json.dumps(dict(
        Width=[5.4,10.],Depth=[5.4,10.],FloorHeight=[2.6,3.6],
        RoofHeight=[1.1,2.8],Floors=[1,3],Units=[1,1],
        Balcony="Floors>=2, access leaf/handle family10, fixed deck top1.03FH"))
    g.tree["pcg_local_structure_policy"] = "Continuous house/genkan union; Hip/Gable/modern Flat; balcony changes real upper slot bottom to deck level and swaps required rails with fixed deck/braces; front entrance always present."
    g.tree["pcg_balcony_split_policy"] = "Certified complete connected components: z<=0 deck/support vs z>0 rails, no material guess; all styles share verified identical fixed geometry."
    g.tree["pcgs_baseline_differences_json"] = json.dumps([
        "The no-wing ground front-right slot is a real entrance instead of a rear-only entrance.",
        "Selected second-storey access slots start at 1.03FH, matching the exact balcony deck top.",
        "The entry rain canopy follows its actual host and replaces the mature widened-door pillar collision.",
        "One-storey main/genkan roof intersections become an exact local union; modern flat slab/parapets are continuous.",
        "Railing and fixed platform/braces are split by complete geometric components; Details=False preserves required rails."
    ])
    return _palette_finish(g, 3, p, state, body, g.join(essentials), g.join(required), g.join(optional), g.join(hosts))


def build_profiles(assets, palettes, standard, collection):
    """Return editable profile 0/3 groups; collection owns new local patterns."""
    result = {0: _build_terrace(assets, palettes, standard, collection),
              3: _build_suburban(assets, palettes, standard, collection)}
    for obj in collection.objects:
        obj.hide_render = True
        obj.hide_set(True)
    return result
