"""Live low-rise Geometry Nodes recipes derived from accepted exterior studies.

No file I/O, handlers, or whole-reference-object scaling. Terrace and machiya
repeat open unit boundaries and weld only the exterior; suburban variants emit
the union boundary for 1–3 floors; the cottage deliberately retains its accepted
two unequal eave-gable topology with live semantic-coordinate deformation.
All dimensions are typological estimates. See each group's supported_inputs.
"""
import json
import math

import bmesh
import bpy
from mathutils import Vector

from build_building_pcg import Graph
from building_detail_assets import MeshBuilder
import reference_br_cottage as cottage
import reference_ea_houses as ea


KEYS = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base", "secondarywall")
DEFAULTS = {
    0: (15., 9., 3.2, 2, 3, 2.),
    1: (9., 5.5, 3.25, 1, 1, 2.93),
    2: (6., 11.6, 2.85, 2, 1, 1.36),
    3: (7.1, 6.9, 3.05, 2, 1, 1.85),
}
LABELS = ("VictorianTerrace", "CotswoldCottage", "KyotoMachiya", "JapaneseSuburban")


def _normals(mesh, weld=True):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    if weld:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _collection():
    coll = bpy.data.collections.new("PCG_Lowrise_Boundary_Templates")
    bpy.context.scene.collection.children.link(coll)
    coll["purpose"] = "Hidden procedural boundary patterns, not fixed whole-building instances"
    return coll


def _template(obj, name, mapping):
    """Store four semantic coefficients; evaluated positions are computed in GN."""
    obj.name = name
    obj.parent = None
    obj.location = (0, 0, 0)
    obj.hide_render = True
    obj.hide_set(True)
    coeffs = [mapping(v.co) for v in obj.data.vertices]
    for i, key in enumerate(("pcg_x", "pcg_y", "pcg_eave", "pcg_rise")):
        attr = obj.data.attributes.new(key, "FLOAT", "POINT")
        for datum, values in zip(attr.data, coeffs):
            datum.value = values[i]
    obj["PCG asset kind"] = "Parametric exposed-boundary template"
    obj["PCG semantic deformation"] = "X*Width, Y*Depth, eave*FloorHeight + rise*RoofHeight"
    return obj


def _obj(m, name, coll, mats, mapping=lambda p: (p.x, p.y, p.z, 0)):
    obj = m.object(name, coll, mats)
    _normals(obj.data)
    return _template(obj, name, mapping)


def _remove(obj):
    mesh = obj.data if obj.type == "MESH" else None
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh and not mesh.users:
        bpy.data.meshes.remove(mesh)


def _mesh_subset(obj, predicate, name, coll):
    vertices = [tuple(v.co) for v in obj.data.vertices]
    faces = [tuple(p.vertices) for p in obj.data.polygons if predicate(p)]
    mids = [p.material_index for p in obj.data.polygons if predicate(p)]
    m = MeshBuilder(list(obj.data.materials))
    m.vertices, m.faces, m.material_indices = vertices, faces, mids
    result = m.object(name, coll, list(obj.data.materials))
    bm = bmesh.new()
    bm.from_mesh(result.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(result.data)
    bm.free()
    result.data.update()
    return result


def _graph(profile):
    w, d, h, f, u, r = DEFAULTS[profile]
    inputs = [("Width", "Float", w, 1., 100., "Total principal body frontage in metres; unit minima apply."),
              ("Depth", "Float", d, 2., 30.),
              ("Floor Height", "Float", h, 2., 4.5),
              ("Floors", "Int", f, 1, 4),
              ("Units", "Int", u, 1, 8),
              ("Roof Height", "Float", r, .1, 6.),
              ("Seed", "Int", 7), ("Details", "Bool", True), ("Wing", "Bool", True)]
    g = Graph("PCG_Prototype_" + LABELS[profile], inputs,
              [("Geometry", "Geometry"), ("Shell", "Geometry"), ("Details", "Geometry")])
    g.tree.is_modifier = True
    g.tree["profile_id"] = profile
    g.tree["PCG recipe version"] = "2026-10-07 reference-derived live exterior v1"
    return g


def _clamp(g, value, low, high, label):
    return g.math("MINIMUM", g.math("MAXIMUM", value, low, label + " lower bound"), high, label + " upper bound")


def _parameters(g, profile):
    p = g.inp.outputs
    units = _clamp(g, p["Units"], 1, 8 if profile == 0 else 6 if profile == 2 else 1, "Logical units")
    floors = _clamp(g, p["Floors"], 1, 4 if profile == 0 else 2 if profile == 2 else 3 if profile == 3 else 1, "Storeys")
    minunit = (4.3, 6.5, 4.6, 5.4)[profile]
    maxunit = (7., 13., 8., 10.)[profile]
    width = _clamp(g, p["Width"], g.math("MULTIPLY", units, minunit),
                   g.math("MULTIPLY", units, maxunit), "Valid total frontage")
    depth = _clamp(g, p["Depth"], (6., 4.5, 8., 5.4)[profile], (14., 8., 18., 10.)[profile], "Body depth")
    fh = _clamp(g, p["Floor Height"], (2.6, 2.8, 2.5, 2.6)[profile], (3.6, 3.8, 3.2, 3.6)[profile], "Floor height")
    rise = _clamp(g, p["Roof Height"], (.9, 2., .8, 1.1)[profile], (3., 4., 2., 2.8)[profile], "Roof rise")
    return dict(width=width, depth=depth, fh=fh, rise=rise, floors=floors, units=units,
                unitw=g.math("DIVIDE", width, units), wing=p["Wing"], details=p["Details"], seed=p["Seed"])


def _read(g, name):
    n = g.node("GeometryNodeInputNamedAttribute", "Semantic " + name, data_type="FLOAT")
    g.put(n, "Name", name)
    return n.outputs["Attribute"]


def _deform(g, obj, width, depth, fh, rise=0, label="Parametric boundary"):
    n = g.node("GeometryNodeObjectInfo", label + " template", transform_space="ORIGINAL")
    g.put(n, "Object", obj)
    g.put(n, "As Instance", False)
    x = g.math("MULTIPLY", _read(g, "pcg_x"), width)
    y = g.math("MULTIPLY", _read(g, "pcg_y"), depth)
    z = g.math("ADD", g.math("MULTIPLY", _read(g, "pcg_eave"), fh),
               g.math("MULTIPLY", _read(g, "pcg_rise"), rise))
    node = g.node("GeometryNodeSetPosition", label + " semantic dimensions")
    g.put(node, "Geometry", n.outputs["Geometry"])
    g.put(node, "Position", g.vector(x, y, z))
    return node.outputs["Geometry"]


def _transform(g, geo, translation=None, scale=None, rotation=None, label="Anchor transform"):
    n = g.node("GeometryNodeTransform", label)
    g.put(n, "Geometry", geo)
    for key, value in (("Translation", translation), ("Scale", scale), ("Rotation", rotation)):
        if value is not None:
            g.put(n, key, value)
    return n.outputs["Geometry"]


def _repeat(g, geo, count, offset, start=(0, 0, 0), label="Repeat structural pattern"):
    line = g.node("GeometryNodeMeshLine", label + " anchors", mode="OFFSET")
    g.put(line, "Count", count)
    g.put(line, "Start Location", start)
    g.put(line, "Offset", offset)
    inst = g.node("GeometryNodeInstanceOnPoints", label)
    g.put(inst, "Points", line.outputs["Mesh"])
    g.put(inst, "Instance", geo)
    real = g.node("GeometryNodeRealizeInstances", label + " realized exterior")
    g.put(real, "Geometry", inst.outputs["Instances"])
    return real.outputs["Geometry"]


def _weld(g, geometries, label):
    n = g.node("GeometryNodeMergeByDistance", label)
    g.put(n, "Geometry", g.join(geometries, label + " assembled"))
    g.put(n, "Distance", .00001)
    return n.outputs["Geometry"]


def _asset_dimensions(obj):
    if "pcg_part_dimensions" in obj:
        nominal = json.loads(obj["pcg_part_dimensions"])
        if isinstance(nominal, list) and len(nominal) == 3:
            return nominal
    coords = [v.co for v in obj.data.vertices]
    return [max(v[i] for v in coords) - min(v[i] for v in coords) for i in range(3)]


def _detail(g, assets, key, x, y, z, width=None, height=None, angle=0., label=None, depth=None):
    if key not in assets:
        raise KeyError("Missing required reusable part: " + key)
    obj = assets[key]
    dims = _asset_dimensions(obj)
    source = g.node("GeometryNodeObjectInfo", key + " reusable mesh", transform_space="ORIGINAL")
    g.put(source, "Object", obj)
    g.put(source, "As Instance", False)
    sx = g.math("DIVIDE", width, dims[0]) if width is not None else 1.
    sy = g.math("DIVIDE", depth, dims[1]) if depth is not None else 1.
    sz = g.math("DIVIDE", height, dims[2]) if height is not None else 1.
    return _transform(g, source.outputs["Geometry"], g.vector(x, y, z),
                      g.vector(sx, sy, sz), g.vector(z=angle), label or key + " support anchor")


def _variation(g, params, profile):
    n = g.node("FunctionNodeRandomValue", "Seeded modest equipment proportions", data_type="FLOAT")
    g.put(n, "Min", .94)
    g.put(n, "Max", 1.06)
    # ID has an implicit per-element field when unlinked. Link a constant so
    # this random value is a single supported Transform Geometry parameter.
    identity = g.node("FunctionNodeInputInt", "Stable equipment variation channel", integer=profile+110)
    g.put(n, "ID", identity.outputs[0])
    g.put(n, "Seed", params["seed"])
    return n.outputs["Value"]


def _roof_template(coll, mats, name, xmin, xmax, ymin, ymax, eave, rise, hip=False):
    """Closed essential roof assembly with independently live eave/rise fields."""
    m = MeshBuilder(mats)
    vertices = [(xmin, ymin, eave), (xmax, ymin, eave), (xmax, ymax, eave), (xmin, ymax, eave)]
    if hip:
        # Bounded hip topology; an X ridge remains nonzero throughout supported ranges.
        vertices += [((xmin + xmax) / 2 - .10 * (xmax - xmin), (ymin + ymax) / 2, eave + rise),
                     ((xmin + xmax) / 2 + .10 * (xmax - xmin), (ymin + ymax) / 2, eave + rise)]
        faces = [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)]
    else:
        vertices += [(xmin, (ymin + ymax) / 2, eave + rise), (xmax, (ymin + ymax) / 2, eave + rise)]
        faces = [(3, 2, 1, 0), (0, 1, 5, 4), (4, 5, 2, 3), (0, 4, 3), (1, 2, 5)]
    m.polyhedron(vertices, faces, 1)
    return _obj(m, name, coll, mats, lambda p: (p.x, p.y, eave, (p.z - eave) / rise))


def _finish(g, shell, details, params, supported, limitations, essential=None):
    details = g.switch("GEOMETRY", params["details"], None, details, "Optional extracted architectural parts")
    if essential is not None:
        details = g.join([essential, details], "Essential roof silhouette plus optional extracted parts")
    final = g.join([shell, details], "Exterior shell and anchored parts")
    g.tree.description = "Reference-derived exterior recipe; semantic dimensions and structural repeats remain live."
    g.tree["supported_inputs"] = json.dumps(supported, ensure_ascii=False)
    g.tree["limitations"] = json.dumps(limitations, ensure_ascii=False)
    g.tree["shell_policy"] = "Shell = one closed exposed body boundary. Details = essential closed roof assemblies plus optional parts. No interiors or shared unit walls."
    return g.finish({"Geometry": final, "Shell": shell, "Details": details})


def _terrace_templates(coll, mats):
    """One facade-strip floor, with canted projection integral to its outline."""
    perim = [(0., -.5), (.076, -.5), (.196, -.595), (.524, -.595), (.644, -.5), (1., -.5),
             (1., .5), (0., .5)]
    # Front strips, back strip; edges 5 and 7 are the logical-unit boundaries.
    ground, upper = [[] for _ in perim], [[] for _ in perim]
    for edge in (1, 2, 3):
        ground[edge] = upper[edge] = [(.13, .87, .275, .84, "window")]
    ground[4] = [(.24, .77, .075, .81, "door"), (.24, .77, .84, .965, "window")]
    upper[4] = [(.18, .84, .275, .84, "window")]
    ground[6] = upper[6] = [(.11, .34, .275, .84, "window"), (.56, .79, .275, .84, "window")]
    zs = sorted({0., 1., *(v for ops in ground + upper for op in ops for v in op[2:4])})
    us = []
    for a, b in zip(ground, upper):
        us.append(sorted({0., 1., *(v for op in a + b for v in op[:2])}))
    boundaries = []
    for i, (a, b) in enumerate(zip(perim, perim[1:] + perim[:1])):
        boundaries.extend((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])) for t in us[i][:-1])

    def floor(ops, name):
        m = MeshBuilder(mats)
        for edge, (a, b) in enumerate(zip(perim, perim[1:] + perim[:1])):
            if edge in (5, 7):
                continue
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            normal = (dy / length, -dx / length)
            for u0, u1 in zip(us[edge], us[edge][1:]):
                for z0, z1 in zip(zs, zs[1:]):
                    found = next((op for op in ops[edge] if op[0] <= (u0 + u1) / 2 <= op[1]
                                  and op[2] <= (z0 + z1) / 2 <= op[3]), None)
                    recess = -.022 if found else 0.
                    outer = [(a[0] + u * dx, a[1] + u * dy, z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
                    inner = [(x + normal[0] * recess, y + normal[1] * recess, z) for x, y, z in outer]
                    m.polyhedron(inner, [(0, 1, 2, 3)], 6 if found and found[4] == "door" else 5 if found else 0)
                    if found:
                        checks = (abs(z0 - found[2]) < 1e-7, abs(u1 - found[1]) < 1e-7,
                                  abs(z1 - found[3]) < 1e-7, abs(u0 - found[0]) < 1e-7)
                        for j, boundary in enumerate(checks):
                            if boundary:
                                k = (j + 1) % 4
                                m.polyhedron([outer[j], outer[k], inner[k], inner[j]], [(0, 1, 2, 3)], 2)
        return _obj(m, name, coll, mats)

    result = {"ground": floor(ground, "PCG_BR_Terrace_GroundStrip"),
              "upper": floor(upper, "PCG_BR_Terrace_UpperStrip")}
    for name, z, reverse in (("bottom", 0., True), ("top", 1., False)):
        m = MeshBuilder(mats)
        verts = [(x, y, z) for x, y in boundaries]
        indices = tuple(range(len(verts)))
        m.polyhedron(verts, [tuple(reversed(indices)) if reverse else indices], 7 if reverse else 0)
        result[name] = _obj(m, "PCG_BR_Terrace_" + name, coll, mats)
    for name, x in (("left", 0.), ("right", 1.)):
        m = MeshBuilder(mats)
        for z0, z1 in zip(zs, zs[1:]):
            points = [(x, -.5, z0), (x, .5, z0), (x, .5, z1), (x, -.5, z1)]
            m.polyhedron(points, [(0, 1, 2, 3)] if name == "right" else [(3, 2, 1, 0)], 0)
        result[name] = _obj(m, "PCG_BR_Terrace_" + name, coll, mats)
    result["roof"] = _roof_template(coll, mats, "PCG_BR_Terrace_ContinuousRoof", -.515, .515, -.53, .53, 1., 1.)
    return result, perim


def _build_terrace(assets, mats, coll):
    g = _graph(0)
    p = _parameters(g, 0)
    t, outline = _terrace_templates(coll, mats)
    uw, d, fh, floors, units = (p[k] for k in ("unitw", "depth", "fh", "floors", "units"))
    h = g.math("MULTIPLY", floors, fh)
    origin = g.vector(x=g.math("MULTIPLY", p["width"], -.5))
    dx, dz = g.vector(x=uw), g.vector(z=fh)
    def unitgeo(name, eave=fh):
        return _repeat(g, _deform(g, t[name], uw, d, eave, label=name + " terrace boundary"), units, dx, origin, "Terrace " + name + " units")
    ground = unitgeo("ground")
    upper = _repeat(g, unitgeo("upper"), g.math("MAXIMUM", g.math("SUBTRACT", floors, 1), 1), dz,
                    g.vector(z=fh), "Repeated upper sash storeys")
    upper = g.switch("GEOMETRY", g.math("GREATER_THAN", floors, 1), None, upper)
    sides = []
    for name, x in (("left", g.math("MULTIPLY", p["width"], -.5)), ("right", g.math("MULTIPLY", p["width"], .5))):
        side = _deform(g, t[name], 0., d, fh, label=name + " external endwall")
        side = _transform(g, side, g.vector(x=x))
        sides.append(_repeat(g, side, floors, dz, label=name + " endwall floors"))
    boundary = _weld(g, [ground, upper, unitgeo("bottom"), unitgeo("top", h), *sides], "Weld terrace exterior without party walls")
    roof = _deform(g, t["roof"], p["width"], d, h, p["rise"], "Continuous street-parallel roof")
    # Supported shallow caps complete the canted-bay silhouette at the eaves.
    cap = MeshBuilder(mats)
    verts = [(x, y, 1.) for x, y in outline[1:5]] + [(.36, -.50, 1.22)]
    cap.polyhedron(verts, [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], 1)
    capobj = _obj(cap, "PCG_BR_CantedBayRoofCap", coll, mats,
                  lambda v: (v.x, v.y, 1., (v.z - 1.) / 1.22))
    capgeo = _repeat(g, _deform(g, capobj, uw, d, h, p["rise"]), units, dx, origin, "Canted bay roof caps")
    essential = g.join([roof, capgeo], "Essential street roof and canted bay caps")
    details = []
    windows = []
    for edge in (1, 2, 3):
        a, b = outline[edge], outline[edge + 1]
        tx, ty = g.math("MULTIPLY", uw, b[0] - a[0]), g.math("MULTIPLY", d, b[1] - a[1])
        length = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", tx, tx), g.math("MULTIPLY", ty, ty)))
        angle = g.math("ARCTAN2", ty, tx)
        windows.append(_detail(g, assets, "BR_SashWindow", g.math("MULTIPLY", uw, (a[0] + b[0]) / 2),
                               g.math("MULTIPLY", d, (a[1] + b[1]) / 2), g.math("MULTIPLY", fh, .275),
                               g.math("MULTIPLY", length, .74), g.math("MULTIPLY", fh, .565), angle))
    for x in (.325, .755):
        windows.append(_detail(g, assets, "BR_SashWindow", g.math("MULTIPLY", uw, x), g.math("MULTIPLY", d, .5),
                               g.math("MULTIPLY", fh, .275), g.math("MULTIPLY", uw, .23), g.math("MULTIPLY", fh, .565), math.pi))
    winunits = _repeat(g, g.join(windows), units, dx, origin, "Terrace sash anchors per unit")
    details.append(_repeat(g, winunits, floors, dz, label="Terrace sash anchors per floor"))
    upperflat = _detail(g, assets, "BR_SashWindow", g.math("MULTIPLY", uw, .82556),
                        g.math("MULTIPLY", d, -.5), g.math("MULTIPLY", fh, .275),
                        g.math("MULTIPLY", uw, .23496), g.math("MULTIPLY", fh, .565))
    upperflat = _repeat(g, upperflat, units, dx, origin, "Upper sash above each offset entrance")
    upperflat = _repeat(g, upperflat, g.math("MAXIMUM", g.math("SUBTRACT", floors,1),1), dz,
                        g.vector(z=fh), "Entrance-bay sash layers")
    details.append(g.switch("GEOMETRY",g.math("GREATER_THAN",floors,1),None,upperflat))
    door = _detail(g, assets, "BR_PanelEntrance", g.math("MULTIPLY", uw, .824), g.math("MULTIPLY", d, -.5),
                   g.math("MULTIPLY", fh, .075), g.math("MULTIPLY", uw, .189), g.math("MULTIPLY", fh, .735))
    details.append(_repeat(g, door, units, dx, origin, "One offset entrance per logical terrace unit"))
    # Chimneys stay on party boundaries rather than random roof positions.
    chim = _detail(g, assets, "BR_TerraceChimney", 0., 0., g.math("ADD", h, g.math("SUBTRACT", p["rise"], .28)),
                   .65, g.math("MULTIPLY", _variation(g,p,0), 1.7))
    details.append(_repeat(g, chim, g.math("ADD", units, 1), dx,
                           g.vector(x=g.math("MULTIPLY", p["width"], -.5)), "Party-boundary chimney anchors"))
    return _finish(g, boundary, g.join(details), p,
                   {"Units": [1, 8], "Floors": [1, 4], "unit_frontage": [4.3, 7.], "Depth": [6., 14.], "Floor Height": [2.6, 3.6], "Roof Height": [.9, 3.], "Seed":"optional chimney height varies by ±6%; anchored base unchanged"},
                   ["Width is total frontage; clamped to 4.3–7.0m per unit.", "Wing has no effect for the terrace.",
                    "Roof and bay caps are independently closed supported assemblies.", "Seed varies chimney height while keeping party-boundary contact and frontage handedness.", "Details=false retains essential roof geometry."], essential)


def _cottage_templates(coll, materials):
    """Two accepted roof-replacement topologies, with and without the rear wing."""
    templates = {}
    for wing in (False, True):
        sub = bpy.data.collections.new("PCG_Cottage_Temporary_" + str(wing))
        bpy.context.scene.collection.children.link(sub)
        oldbool = cottage._boolean
        if not wing:
            def selective_boolean(obj, operand, operation):
                if "TemporaryRearWing" in operand.name or "TemporaryRearWindowCut" in operand.name:
                    _remove(operand)
                else:
                    oldbool(obj, operand, operation)
            cottage._boolean = selective_boolean
        try:
            study = cottage.build(sub, materials)
        finally:
            cottage._boolean = oldbool
        keep = []
        for obj in study["objects"]:
            if obj.get("ref_part") in ("UnifiedStoneEnvelope", "MainRoofWithGableSurfaceReplacement", "UnequalEaveGableRoofs") or (wing and obj.get("ref_part") == "LowerRearGabledWingRoof"):
                keep.append(obj)
        if not wing:
            # The original rear roof was clipped for its wing. Restore its full
            # back slope, preserving the front's two genuine replacement notches.
            oldroof = next(o for o in keep if o.get("ref_part") == "MainRoofWithGableSurfaceReplacement")
            front = [(-4.72, -2.98)]
            for x, half, eave, ridge in ((-2.35, .85, 4.25, 5.21), (1.65, 1.09, 4.53, 5.73)):
                ys, yr = (eave - 6.18) / 1.04, (ridge - 6.18) / 1.04
                front.extend(((x-half, -2.98), (x-half, ys), (x, yr), (x+half, ys), (x+half, -2.98)))
            front.extend(((4.72, -2.98), (4.72, 0), (-4.72, 0)))
            back = [(-4.72, 0), (4.72, 0), (4.72, 2.98), (-4.72, 2.98)]
            m = cottage._roof_shell(MeshBuilder(list(oldroof.data.materials)), front, back, lambda x, y: 6.18 - abs(y)*1.04)
            newroof = m.object("PCG_Cottage_NoWingRoof", coll, list(oldroof.data.materials))
            _normals(newroof.data)
            keep.remove(oldroof)
            keep.append(newroof)
        core = next(o for o in keep if o.get("ref_part") == "UnifiedStoneEnvelope")
        # Existing shallow cap faces become the actual sealed glass/door surface;
        # no opaque original wall remains behind the extracted frame modules.
        windows = [(-2.5, 1.6, 1.2, 1.32), (1.7, 1.57, 1.45, 1.36), (3.64, 1.81, .55, .8),
                   (-2.35, 3.84, .91, 1.13), (1.65, 4.02, 1.19, 1.37)]
        for face in core.data.polygons:
            c = face.center
            if face.normal.y < -.8 and c.y > -2.70:
                if any(abs(c.x-x) < w/2-.001 and abs(c.z-z) < h/2-.001 for x,z,w,h in windows):
                    face.material_index = 5
                elif abs(c.x+.48) < .50 and .07 < c.z < 2.19:
                    face.material_index = 6
        for idx, obj in enumerate(keep):
            for owner in list(obj.users_collection):
                owner.objects.unlink(obj)
            coll.objects.link(obj)
            _template(obj, "PCG_Cottage_" + ("Wing_" if wing else "NoWing_") + str(idx),
                      lambda v: (v.x/9., v.y/5.5, min(v.z, 3.25)/3.25, max(v.z-3.25, 0)/2.93))
        templates[wing] = keep
        # The unused detailed reference meshes are temporary construction aids.
        for c in [sub, *sub.children]:
            for obj in list(c.objects):
                if obj not in keep:
                    _remove(obj)
        for c in list(sub.children):
            bpy.data.collections.remove(c)
        bpy.data.collections.remove(sub)
    return templates


def _build_cottage(assets, materials, mats, coll):
    g = _graph(1)
    p = _parameters(g, 1)
    templates = _cottage_templates(coll, materials)
    def shape(wing, role):
        keep = [o for o in templates[wing] if (o.get("ref_part") == "UnifiedStoneEnvelope") == (role == "shell")]
        return g.join([_deform(g, o, p["width"], p["depth"], p["fh"], p["rise"], o.name) for o in keep])
    shell = g.switch("GEOMETRY", p["wing"], shape(False,"shell"), shape(True,"shell"), "Real rear-wing boundary variant")
    essential = g.switch("GEOMETRY", p["wing"], shape(False,"roof"), shape(True,"roof"), "Clipped cottage roof variant")
    details = []
    windows = [(-2.5, -2.75, 1.6, 1.2, 1.32), (1.7, -2.75, 1.57, 1.45, 1.36),
               (3.64, -2.75, 1.81, .55, .8), (-2.35, -2.83, 3.84, .91, 1.13), (1.65, -2.83, 4.02, 1.19, 1.37)]
    def zfield(z):
        return g.math("ADD", g.math("MULTIPLY", p["fh"], min(z, 3.25)/3.25),
                      g.math("MULTIPLY", p["rise"], max(z-3.25, 0)/2.93))
    for x,y,z,w,h in windows:
        # Attic frame endpoints follow the same two semantic height zones.
        bottom = zfield(z-h/2)
        height = g.math("SUBTRACT", zfield(z+h/2), bottom)
        details.append(_detail(g, assets, "BR_StoneCasement", g.math("MULTIPLY", p["width"], x/9.),
                               g.math("MULTIPLY", p["depth"], y/5.5), bottom,
                               g.math("MULTIPLY", p["width"], w/9.), height))
    details.append(_detail(g, assets, "BR_CottageEntrance", g.math("MULTIPLY", p["width"], -.48/9),
                           g.math("MULTIPLY", p["depth"], -2.75/5.5), zfield(.07),
                           g.math("MULTIPLY", p["width"], 1.02/9), g.math("MULTIPLY", p["fh"], 2.12/3.25)))
    chimneyheight = g.math("MULTIPLY",_variation(g,p,1),1.65)
    for x in (-3.70, 3.72):
        details.append(_detail(g, assets, "BR_CottageChimney", g.math("MULTIPLY", p["width"], x/9), 0.,
                               g.math("ADD", p["fh"], g.math("SUBTRACT", p["rise"], .32)), .68, chimneyheight))
    return _finish(g, shell, g.join(details), p,
                   {"Units": [1, 1], "Floors": [1, 1], "Width": [6.5, 13.], "Depth": [4.5, 8.], "Floor Height": [2.8, 3.8], "Roof Height": [2., 4.], "Wing": "real joined rear-wing variant", "Seed":"optional chimney height varies by ±6%; anchored base unchanged"},
                   ["Fixed one-and-a-half-storey topology: two unequal eave-gables; Floors and Units clamp to 1.",
                    "Width/depth and semantic eave/rise coordinates are live; gable count and locations remain fixed.",
                    "Main roof is genuinely clipped around the eave-gable and rear-wing roofs.", "Seed varies ridge chimney height while retaining fixed support anchors.", "Details=false retains essential roof geometry."], essential)


def _axis_shell(coll, materials, name, boxes, windows, mapping):
    study = ea.Study(coll, materials, name, (0, 0, 0))
    obj = ea._shell(study, boxes, windows)
    obj.parent = None
    _remove(study.root)
    return _template(obj, name, mapping)


def _machiya_templates(coll, materials, mats):
    result = {}
    for floors in (1, 2):
        for wing in (False, True):
            h = 1. + (.56 if floors == 2 else 0.)
            rearh = .93 if wing else h
            boxes = [((-.5, -.5, 0), (.5, .052, h)), ((-.5, .052, 0), (.5, .5, rearh))]
            windows = [ea._window(1, -.5, -1, -.43, .095, .20, .82, depth=.018),
                       ea._window(1, -.5, -1, .174, .392, .07, .82, "door", .022),
                       ea._window(1, .5, 1, -.32, .13, .24, .77, depth=.018)]
            if floors == 2:
                windows += [ea._window(1, -.5, -1, -.388, -.088, 1.063, 1.38, depth=.018),
                            ea._window(1, -.5, -1, .117, .405, 1.063, 1.38, depth=.018)]
            full = _axis_shell(coll, materials, "PCG_Machiya_Exterior_"+str(floors)+str(wing), boxes, windows, lambda v: (v.x,v.y,v.z,0))
            def endplane(face, plane):
                return all(abs(full.data.vertices[i].co.x-plane)<1e-6 for i in face.vertices)
            inner = _mesh_subset(full, lambda face: not endplane(face,-.5) and not endplane(face,.5), full.name+"_UnitOpenEnds", coll)
            left = _mesh_subset(full, lambda face: endplane(face,-.5), full.name+"_LeftEnd", coll)
            right = _mesh_subset(full, lambda face: endplane(face,.5), full.name+"_RightEnd", coll)
            _remove(full)
            result[floors,wing] = [_template(o, o.name, lambda v: (v.x,v.y,v.z,0)) for o in (inner,left,right)]
    return result


def _build_machiya(assets, materials, mats, coll):
    g = _graph(2)
    p = _parameters(g, 2)
    templates = _machiya_templates(coll, materials, mats)
    h = g.math("MULTIPLY", p["fh"], g.switch("FLOAT", g.math("GREATER_THAN", p["floors"], 1), 1., 1.56))
    wh = g.switch("FLOAT", p["wing"], h, g.math("MULTIPLY", p["fh"], .93))
    def topology(floors, wing):
        unit, left, right = templates[floors,wing]
        middle = _repeat(g, _deform(g, unit, p["unitw"],p["depth"],p["fh"]), p["units"],
                         g.vector(x=p["unitw"]), g.vector(x=g.math("MULTIPLY", g.math("SUBTRACT", p["width"],p["unitw"]),-.5)), "Machiya repeated exposed unit boundaries")
        ends = []
        for obj, sign in ((left,-1),(right,1)):
            end = _deform(g,obj,0.,p["depth"],p["fh"])
            ends.append(_transform(g,end,g.vector(x=g.math("MULTIPLY",p["width"],sign*.5))))
        return _weld(g,[middle,*ends],"Machiya continuous exterior, no party walls")
    one = g.switch("GEOMETRY",p["wing"],topology(1,False),topology(1,True))
    two = g.switch("GEOMETRY",p["wing"],topology(2,False),topology(2,True))
    boundary = g.switch("GEOMETRY",g.math("GREATER_THAN",p["floors"],1),one,two)
    # Front main roof and lower rear roof are continuous over the whole frontage.
    roof = _roof_template(coll,mats,"PCG_Machiya_HirairiRoof",-.58,.58,-.54,.09,1.,1.)
    roofgeo = _deform(g,roof,p["width"],p["depth"],h,p["rise"])
    rear = _roof_template(coll,mats,"PCG_Machiya_RearRoof",-.56,.56,.054,.53,1.,.65)
    reargeo = _deform(g,rear,p["width"],p["depth"],wh,g.math("MULTIPLY",p["rise"],.65))
    # Essential canopy remains visible with Details disabled.
    canopy = _detail(g, assets,"EA_StreetCanopy",0.,g.math("MULTIPLY",p["depth"],-.5),g.math("MULTIPLY",p["fh"],.94),p["width"],.52)
    essential = g.join([roofgeo,reargeo,canopy],"Essential hirairi roofs and continuous street canopy")
    details = []
    uw,fh,d = p["unitw"],p["fh"],p["depth"]
    for key,x,z,w,hh in (("EA_MachiyaLattice",-.1675,.20,.525,.62),("EA_LatticeEntrance",.283,.07,.218,.75)):
        details.append(_detail(g,assets,key,g.math("MULTIPLY",uw,x),g.math("MULTIPLY",d,-.5),g.math("MULTIPLY",fh,z),g.math("MULTIPLY",uw,w),g.math("MULTIPLY",fh,hh)))
    mush = []
    for x,w in ((-.238,.300),(.261,.288)):
        mush.append(_detail(g,assets,"EA_MushikoWindow",g.math("MULTIPLY",uw,x),g.math("MULTIPLY",d,-.5),g.math("MULTIPLY",fh,1.063),g.math("MULTIPLY",uw,w),g.math("MULTIPLY",fh,.317)))
    details.append(g.switch("GEOMETRY",g.math("GREATER_THAN",p["floors"],1),None,g.join(mush)))
    details.append(_detail(g,assets,"EA_MachiyaLattice",g.math("MULTIPLY",uw,-.095),g.math("MULTIPLY",d,.5),g.math("MULTIPLY",fh,.24),g.math("MULTIPLY",uw,.45),g.math("MULTIPLY",fh,.53),math.pi))
    ventvariation = _variation(g,p,2)
    details.append(_detail(g,assets,"EA_SmokeVent",0.,g.math("MULTIPLY",d,-.225),
                           g.math("ADD",h,g.math("SUBTRACT",p["rise"],.12)),
                           g.math("MULTIPLY",ventvariation,1.35),g.math("MULTIPLY",ventvariation,.72)))
    detailunits = _repeat(g,g.join(details),p["units"],g.vector(x=uw),
                          g.vector(x=g.math("MULTIPLY",g.math("SUBTRACT",p["width"],uw),-.5)),"Machiya lattice/mushiko/entry per frontage unit")
    return _finish(g,boundary,detailunits,p,
                   {"Units":[1,6],"Floors":[1,2],"unit_frontage":[4.6,8.],"Depth":[8.,18.],"Floor Height":[2.5,3.2],"Roof Height":[.8,2.],"Wing":"lower rear-volume exposed-boundary variant","Seed":"optional smoke-vent width/height vary by ±6%; ridge anchor unchanged"},
                   ["Upper storey is 0.56 of the ground-storey height (tsushi-nikai).","Width clamps to 4.6–8.0m per unit.",
                    "Continuous roofs/canopy span all units; no internal party-wall faces.","Seed varies smoke vents while retaining coherent entrance/lattice rhythm.","Details=false retains roofs and canopy."], essential)


def _suburban_templates(coll, materials, mats):
    result = {}
    for floors in (1,2,3):
        for wing in (False,True):
            boxes = [((-.5,-.5,0),(.5,.5,float(floors)))]
            if wing:
                boxes.append(((.5,-.319,0),(.923,.5,.967)))
            windows = []
            for floor in range(floors):
                for lo,hi in ((-.396,-.034),(.036,.411)):
                    windows.append(ea._window(1,-.5,-1,lo,hi,floor+.18,floor+.88,
                                               "patio_door" if floor==1 else "window",.025))
                for sign in (-1,1):
                    if sign==1 and wing and floor==0:
                        continue
                    for lo,hi in ((-.285,-.09),(.19,.37)):
                        windows.append(ea._window(0,sign*.5,sign,lo,hi,floor+.33,floor+.76,depth=.025))
                windows.append(ea._window(1,.5,1,-.30,.16,floor+.30,floor+.76,depth=.025))
            if wing:
                windows += [ea._window(1,-.319,-1,.568,.738,.118,.833,"door",.035),
                            ea._window(0,.923,1,-.14,.22,.34,.755,depth=.025)]
            else:
                # A first-storey side entrance replaces one complete rear patch.
                windows[-1] = ea._window(1,.5,1,-.30,.16,(floors-1)+.30,(floors-1)+.76,depth=.025)
                windows.append(ea._window(1,.5,1,.26,.43,.118,.833,"door",.035))
            obj = _axis_shell(coll,materials,"PCG_Suburban_UnionBoundary_"+str(floors)+str(wing),boxes,windows,lambda v:(v.x,v.y,v.z,0))
            result[floors,wing] = obj
    return result


def _build_suburban(assets, materials, mats, coll):
    g = _graph(3)
    p = _parameters(g,3)
    templates = _suburban_templates(coll,materials,mats)
    boundaries = []
    for floors in (1,2,3):
        no = _deform(g,templates[floors,False],p["width"],p["depth"],p["fh"])
        yes = _deform(g,templates[floors,True],p["width"],p["depth"],p["fh"])
        boundaries.append(g.switch("GEOMETRY",p["wing"],no,yes,"Genkan joined-envelope variant"))
    boundary = g.switch("GEOMETRY",g.math("GREATER_THAN",p["floors"],1.5),boundaries[0],boundaries[1])
    boundary = g.switch("GEOMETRY",g.math("GREATER_THAN",p["floors"],2.5),boundary,boundaries[2])
    h = g.math("MULTIPLY",p["floors"],p["fh"])
    main = _roof_template(coll,mats,"PCG_Suburban_DeepEaveHipRoof",-.608,.608,-.611,.611,1.,1.,True)
    maingeo = _deform(g,main,p["width"],p["depth"],h,p["rise"])
    wing = _roof_template(coll,mats,"PCG_Suburban_GenkanHipRoof",.494,1.007,-.406,.587,.967,1.,True)
    winggeo = _deform(g,wing,p["width"],p["depth"],p["fh"],g.math("MULTIPLY",p["rise"],.55))
    winggeo = g.switch("GEOMETRY",p["wing"],None,winggeo,"Lower genkan roof only with wing")
    essential = g.join([maingeo,winggeo],"Essential deep-eave hip roofs")
    details = []
    w,d,fh = p["width"],p["depth"],p["fh"]
    windowfloor = []
    for lo,hi in ((-.396,-.034),(.036,.411)):
        windowfloor.append(_detail(g,assets,"EA_SlidingWindow",g.math("MULTIPLY",w,(lo+hi)/2),g.math("MULTIPLY",d,-.5),g.math("MULTIPLY",fh,.18),g.math("MULTIPLY",w,hi-lo),g.math("MULTIPLY",fh,.70)))
    for lo,hi in ((-.285,-.09),(.19,.37)):
        windowfloor.append(_detail(g,assets,"EA_SlidingWindow",g.math("MULTIPLY",w,-.5),g.math("MULTIPLY",d,(lo+hi)/2),g.math("MULTIPLY",fh,.33),g.math("MULTIPLY",d,hi-lo),g.math("MULTIPLY",fh,.43),-math.pi/2))
    windowfloor.append(_detail(g,assets,"EA_SlidingWindow",g.math("MULTIPLY",w,-.07),g.math("MULTIPLY",d,.5),g.math("MULTIPLY",fh,.30),g.math("MULTIPLY",w,.46),g.math("MULTIPLY",fh,.46),math.pi))
    details.append(_repeat(g,g.join(windowfloor),p["floors"],g.vector(z=fh),label="Suburban window groups per exterior storey"))
    rightwindows = []
    for lo,hi in ((-.285,-.09),(.19,.37)):
        rightwindows.append(_detail(g,assets,"EA_SlidingWindow",g.math("MULTIPLY",w,.5),g.math("MULTIPLY",d,(lo+hi)/2),
                                    g.math("MULTIPLY",fh,.33),g.math("MULTIPLY",d,hi-lo),g.math("MULTIPLY",fh,.43),math.pi/2))
    rightall = _repeat(g,g.join(rightwindows),p["floors"],g.vector(z=fh),label="Unwinged exposed right facade windows")
    rightupper = _repeat(g,g.join(rightwindows),g.math("MAXIMUM",g.math("SUBTRACT",p["floors"],1),1),
                         g.vector(z=fh),g.vector(z=fh),"Right facade above lower genkan roof")
    rightupper = g.switch("GEOMETRY",g.math("GREATER_THAN",p["floors"],1.5),None,rightupper)
    details.append(g.switch("GEOMETRY",p["wing"],rightall,rightupper))
    wingwindow = _detail(g,assets,"EA_SlidingWindow",g.math("MULTIPLY",w,.923),g.math("MULTIPLY",d,.04),
                         g.math("MULTIPLY",fh,.34),g.math("MULTIPLY",d,.36),g.math("MULTIPLY",fh,.415),math.pi/2)
    details.append(g.switch("GEOMETRY",p["wing"],None,wingwindow))
    # The balcony aligns with the second-floor sealed patio-door patches.
    balcony = _detail(g,assets,"EA_Balcony",g.math("MULTIPLY",w,-.017),g.math("MULTIPLY",d,-.5),g.math("MULTIPLY",fh,1.03),g.math("MULTIPLY",w,.94),1.30)
    details.append(g.switch("GEOMETRY",g.math("GREATER_THAN",p["floors"],1.5),None,balcony,"Balcony with actual upper access openings"))
    porch = _detail(g,assets,"EA_GenkanPorch",g.math("MULTIPLY",w,.653),g.math("MULTIPLY",d,-.319),0.,g.math("MULTIPLY",w,.28),g.math("MULTIPLY",fh,.93))
    entry = _detail(g,assets,"EA_SlidingEntrance",g.math("MULTIPLY",w,.653),g.math("MULTIPLY",d,-.319),g.math("MULTIPLY",fh,.118),g.math("MULTIPLY",w,.17),g.math("MULTIPLY",fh,.715))
    details.append(g.switch("GEOMETRY",p["wing"],None,g.join([porch,entry]),"Genkan porch and sealed offset entry"))
    rearentry = _detail(g,assets,"EA_SlidingEntrance",g.math("MULTIPLY",w,.345),g.math("MULTIPLY",d,.5),g.math("MULTIPLY",fh,.118),g.math("MULTIPLY",w,.17),g.math("MULTIPLY",fh,.715),math.pi)
    details.append(g.switch("GEOMETRY",p["wing"],rearentry,None,"Rear entry for compact unwinged variant"))
    equipmentvariation = _variation(g,p,3)
    rightplane = g.math("MULTIPLY",w,g.switch("FLOAT",p["wing"],.5,.923))
    equipment = _detail(g,assets,"Common_RoofHVAC",g.math("ADD",rightplane,.54),g.math("MULTIPLY",d,.10),0.,
                        g.math("MULTIPLY",equipmentvariation,.9),g.math("MULTIPLY",equipmentvariation,.75),
                        label="Ground-supported side service HVAC",depth=.50)
    details.append(equipment)
    return _finish(g,boundary,g.join(details),p,
                   {"Units":[1,1],"Floors":[1,3],"Width":[5.4,10.],"Depth":[5.4,10.],"Floor Height":[2.6,3.6],"Roof Height":[1.1,2.8],"Wing":"real union boundary; lower genkan extension adds 0.423 of main frontage","Seed":"optional side-service HVAC width/height vary by ±6%; ground support unchanged"},
                   ["Width measures the principal mass; enabled wing extends its right side.","Units clamps to 1; detached houses remain single logical dwellings.",
                    "Hip ridge runs along X with bounded fixed topology; floor count rebuilds actual exterior opening layers.","Balcony appears only above a real second-storey access opening.","Common HVAC is re-used as a compact ground-supported side-service unit; Seed varies its width/height.","Details=false retains essential hip roofs."], essential)


def build_profiles(assets, materials):
    """Return four editable node groups; creates hidden boundary-template assets."""
    if "assets" in assets and isinstance(assets["assets"],dict):
        assets = assets["assets"]
    # Accept one shared or per-profile palette without editing original materials.
    def palette(profile):
        if profile in materials and isinstance(materials[profile],dict):
            return materials[profile]
        if LABELS[profile] in materials and isinstance(materials[LABELS[profile]],dict):
            return materials[LABELS[profile]]
        return materials
    coll = _collection()
    groups = {}
    for profile in range(4):
        colors = palette(profile)
        fallback = next(v for v in colors.values() if isinstance(v,bpy.types.Material))
        colors = {k:colors.get(k,fallback) for k in KEYS}
        mats = [colors[k] for k in KEYS]
        if profile==0:
            groups[profile] = _build_terrace(assets,mats,coll)
        elif profile==1:
            groups[profile] = _build_cottage(assets,colors,mats,coll)
        elif profile==2:
            groups[profile] = _build_machiya(assets,colors,mats,coll)
        else:
            groups[profile] = _build_suburban(assets,colors,mats,coll)
    for obj in coll.objects:
        obj.hide_render = True
        obj.hide_set(True)
    return groups
