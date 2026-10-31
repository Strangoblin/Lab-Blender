"""Original Victorian bay-fronted terrace feature study; no external mesh import.

build() creates objects only. Dimensions are study estimates, not a measured
reconstruction. See reference-br-terrace-research.md for source/quality notes.
Facade fronts face -Y; three attached houses share one exterior shell. Its
canted bays are in the footprint and its glazing/door panels replace wall faces.
"""

import json
import math

import bpy
import bmesh
from mathutils import Vector

from building_detail_assets import MeshBuilder


PROTOTYPE_ID = "BR_VICTORIAN_TERRACE"
MATERIAL_KEYS = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base")


def _close_mesh(builder, name, collection, slots, weld=False):
    obj = builder.object(name, collection, slots)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if weld:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.000001)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def _point(a, tangent, normal, u, z, offset=0):
    return Vector((a[0], a[1], z)) + tangent * u + normal * offset


def _frame(m, a, b, opening, mi=2, sash=True):
    """Upright sash and stone surround for one actual recessed opening."""
    tangent = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
    normal = Vector((tangent.y, -tangent.x, 0))
    u0, u1, z0, z1, kind = opening
    middle, width, height = (u0 + u1) / 2, u1 - u0, z1 - z0
    basis = (tangent, -normal, Vector((0, 0, 1)))
    def box(u, z, w, h, depth=.10, offset=.03, mat=mi):
        m.box(_point(a, tangent, normal, u, z, offset), (w, depth, h), mat, basis)
    for u in (u0 - .065, u1 + .065):
        box(u, (z0 + z1) / 2, .13, height + .18)
    box(middle, z0 - .055, width + .26, .11, .25, .075)
    box(middle, z1 + .075, width + .28, .15, .15)
    if sash:
        box(middle, (z0 + z1) / 2, width, .065, .07, -.085, 3)
        # Victorian sliding sash, deliberately restrained pane subdivision.
        for u in (u0 + .035, u1 - .035):
            box(u, (z0 + z1) / 2, .065, height, .07, -.085, 3)
        for z in (z0 + .03, z1 - .03):
            box(middle, z, width, .065, .07, -.085, 3)
    if kind == "entrance":
        # The back panel is the door, without any opaque wall behind it.
        for z in (z0 + height * .25, z0 + height * .67):
            for u in (middle - width * .22, middle + width * .22):
                box(u, z, width * .32, height * .27, .026, -.132, 3)
        box(u1 - .13, z0 + 1.00, .05, .16, .05, -.093, 4)


def _facade_shell(perimeter, openings, height, slots, collection):
    """Closed boundary with global Z sampling and per-opening inset caps.

    Shared edge sampling prevents T junctions at bay corners. The top/floor caps
    include every facade U subdivision. There are no hidden whole wall faces at
    openings, no room meshes, and no closed unit cubes at shared party walls.
    """
    all_z = {0., height}
    for group in openings:
        for op in group:
            all_z.update((op[2], op[3]))
    zs = sorted(all_z)
    m = MeshBuilder()
    bottom_boundary = []
    top_boundary = []
    frames = MeshBuilder()
    for idx, (a, b) in enumerate(zip(perimeter, perimeter[1:] + perimeter[:1])):
        tangent = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
        normal = Vector((tangent.y, -tangent.x, 0))
        length = math.dist(a, b)
        ops = openings[idx]
        us = sorted({0., length, *(v for op in ops for v in op[:2])})
        for u in us[:-1]:
            bottom_boundary.append(tuple(_point(a, tangent, normal, u, 0)))
            top_boundary.append(tuple(_point(a, tangent, normal, u, height)))
        for ui, (u0, u1) in enumerate(zip(us, us[1:])):
            for zi, (z0, z1) in enumerate(zip(zs, zs[1:])):
                found = next((op for op in ops if op[0] - 1e-7 <= u0 and u1 <= op[1] + 1e-7
                              and op[2] - 1e-7 <= z0 and z1 <= op[3] + 1e-7), None)
                recess = -.17 if found else 0.
                corners = [_point(a, tangent, normal, u, z, recess)
                           for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
                m.polyhedron(corners, [(0, 1, 2, 3)],
                             6 if found and found[4] == "entrance" else 5 if found else 0)
                if found:
                    # Reveal only at the opening boundary, not between cap cells.
                    edges = [(0, 1, abs(z0 - found[2]) < 1e-7),
                             (1, 2, abs(u1 - found[1]) < 1e-7),
                             (2, 3, abs(z1 - found[3]) < 1e-7),
                             (3, 0, abs(u0 - found[0]) < 1e-7)]
                    for ia, ib, boundary in edges:
                        if boundary:
                            m.polyhedron([corners[ia], corners[ib],
                                          corners[ib] - normal * recess,
                                          corners[ia] - normal * recess], [(0, 1, 2, 3)], 2)
        for opening in ops:
            _frame(frames, a, b, opening, sash=opening[4] == "window")
    m.polyhedron(bottom_boundary, [tuple(reversed(range(len(bottom_boundary))))], 0)
    m.polyhedron(top_boundary, [tuple(range(len(top_boundary)))], 0)
    shell = _close_mesh(m, "BR_Terrace_ContinuousExterior", collection, slots, weld=True)
    shell["opening_count"] = sum(len(group) for group in openings)
    shell["entrance_count"] = sum(op[4] == "entrance" for group in openings for op in group)
    shell["party_wall_internal_faces"] = 0
    return shell, _close_mesh(frames, "BR_Terrace_SashAndSurrounds", collection, slots)


def _prism(m, polygon, bottom, top, mi=0):
    count = len(polygon)
    points = [(x, y, bottom) for x, y in polygon] + [(x, y, top) for x, y in polygon]
    faces = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    faces.extend((i, (i + 1) % count, (i + 1) % count + count, i + count)
                 for i in range(count))
    m.polyhedron(points, faces, mi)


def build(collection, materials, origin=(0, 0, 0)):
    """Return root, semantic object list, and provenance/dimension metadata."""
    slots = [materials[k] for k in MATERIAL_KEYS]
    objects = []
    root = bpy.data.objects.new("BR_VictorianTerrace_Reference", None)
    collection.objects.link(root)
    root.location = origin
    root["prototype_id"] = PROTOTYPE_ID
    root["reference_kind"] = "Original feature-focused typological study; estimated dimensions"
    root["front_direction"] = [0., -1., 0.]
    def own(obj, part, role="attachment", contact="Supported by the exterior shell"):
        obj.parent = root
        obj["prototype_id"] = PROTOTYPE_ID
        obj["ref_part"] = part
        obj["geometry_role"] = role
        obj["contact_policy"] = contact
        obj["measurement_basis"] = "Study estimate, metres; not an address survey"
        objects.append(obj)
        return obj
    def out(m, name, part, role="attachment", contact="Supported by the exterior shell"):
        return own(_close_mesh(m, name, collection, slots), part, role, contact)

    # One long volume: canted bays are integral to its concave footprint.
    front, back, eaves = -4.5, 4.5, 6.35
    perimeter, openings = [(-7.5, front)], []
    for unit in range(3):
        x0 = -7.5 + unit * 5.
        points = [(x0 + .38, front), (x0 + .98, front - .85),
                  (x0 + 2.62, front - .85), (x0 + 3.22, front),
                  (x0 + 5., front)]
        for j, p in enumerate(points):
            a = perimeter[-1]
            length = math.dist(a, p)
            ops = []
            if j in (1, 2, 3):
                pad = .10 if j != 2 else .14
                for z0, z1 in ((.88, 2.68), (3.87, 5.67)):
                    ops.append((pad, length - pad, z0, z1, "window"))
            elif j == 4:
                ops.extend([(.40, 1.35, .24, 2.60, "entrance"),
                            (.40, 1.35, 2.67, 3.09, "fanlight"),
                            (.29, 1.46, 3.87, 5.67, "window")])
            perimeter.append(p)
            openings.append(ops)
    perimeter.append((7.5, back)); openings.append([])
    # Rear sash rhythm retains independent unit reading, without internal walls.
    for unit in reversed(range(3)):
        x0 = -7.5 + unit * 5.
        a = perimeter[-1]
        b = (x0, back)
        ops = []
        for u0, u1 in ((.55, 1.70), (2.80, 3.95)):
            for z0, z1 in ((.88, 2.68), (3.87, 5.67)):
                ops.append((u0, u1, z0, z1, "window"))
        perimeter.append(b); openings.append(ops)
    openings.append([])
    shell, frames = _facade_shell(perimeter, openings, eaves, slots, collection)
    own(shell, "Continuous two-storey shell with three integral canted bays", "shell",
        "Single closed exterior; three logical units; no internal party-wall meshes")
    own(frames, "Recessed sliding-sash frames, stone sills and lintels")

    # Continuous slate pitch, parallel with street; closed triangular end pieces.
    roofs = MeshBuilder()
    roof_y, ridge = 4.78, 8.32
    for sign in (-1, 1):
        top = [(-7.70, sign * roof_y, eaves + .08),
               (7.70, sign * roof_y, eaves + .08),
               (7.70, 0, ridge), (-7.70, 0, ridge)]
        roofs.polyhedron(top + [(x, y, z - .13) for x, y, z in top],
                         [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1),
                          (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], 1)
    for x in (-7.5, 7.5):
        vertices = [(x - .11, -4.5, eaves), (x - .11, 4.5, eaves),
                    (x - .11, 0, ridge - .18), (x + .11, -4.5, eaves),
                    (x + .11, 4.5, eaves), (x + .11, 0, ridge - .18)]
        roofs.polyhedron(vertices, [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3),
                                     (1, 2, 5, 4), (2, 0, 3, 5)], 0)
    roofs.box((0, 0, ridge + .02), (15.5, .18, .13), 1)
    # Canted bay caps have their own shallow hipped slate silhouette.
    for unit in range(3):
        x0 = -7.5 + unit * 5.
        outline = [(x0 + .26, -4.52), (x0 + .87, -5.47),
                   (x0 + 2.73, -5.47), (x0 + 3.34, -4.52)]
        apex = (x0 + 1.8, -4.54, eaves + .58)
        points = [(x, y, eaves + .04) for x, y in outline] + [apex]
        roofs.polyhedron(points, [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4),
                                 (2, 3, 4), (3, 0, 4)], 1)
    out(roofs, "BR_Terrace_SlateRoof", "Street-parallel slate ridge, end gables, hipped bay caps")

    courses = MeshBuilder()
    courses.box((0, front - .035, .35), (15., .15, .32), 2)
    courses.box((0, front - .04, 3.31), (15., .16, .12), 2)
    # Broad eaves cornice supplies the coherent horizontal terrace rhythm.
    courses.box((0, front - .14, 6.19), (15.26, .36, .18), 2)
    courses.box((0, front - .21, 6.33), (15.34, .47, .11), 2)
    for unit in range(3):
        x0 = -7.5 + unit * 5.
        bay_points = [(x0 + .38, front), (x0 + .98, front - .85),
                      (x0 + 2.62, front - .85), (x0 + 3.22, front)]
        for a, b in zip(bay_points, bay_points[1:]):
            tangent = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
            normal = Vector((tangent.y, -tangent.x, 0))
            for z, h, d in ((.41, .30, .13), (3.18, .19, .22),
                             (3.34, .10, .28), (6.13, .17, .26)):
                center = Vector(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z)) + normal * d / 2
                courses.box(center, (math.dist(a, b), d, h), 2,
                            (tangent, -normal, Vector((0, 0, 1))))
        # Restrain decoration to large mouldings rather than giant brick relief.
        for j in range(16):
            courses.box((x0 + .12 + j * .31, front - .18, 6.01), (.11, .20, .13), 2)
    out(courses, "BR_Terrace_StoneCourses", "Bay cornices, plinth, sill course and eaves dentils")

    chimney = MeshBuilder()
    for x in (-7.12, -2.50, 2.50, 7.12):
        # Party-wall stacks lie on the continuous roof ridge, not random roof points.
        chimney.box((x, .13, 8.52), (.62, 1.12, 1.48), 0)
        chimney.box((x, .13, 9.22), (.77, 1.26, .15), 2)
        chimney.box((x, .13, 8.78), (.68, 1.18, .11), 0)
        for y in (-.26, .11, .48):
            chimney.cylinder((x, y, 9.52), .115, .45, 0, 10)
            chimney.cylinder((x, y, 9.76), .145, .07, 0, 10)
            chimney.cylinder((x, y, 9.803), .082, .018, 4, 10)
    out(chimney, "BR_Terrace_PartyWallChimneys", "Four party-wall chimney stacks with twelve terracotta pots")

    drains = MeshBuilder()
    for y in (front - .21, back + .16):
        drains.box((0, y, 6.31), (15.48, .14, .12), 4)
    for x in (-7.34, -2.35, 2.65, 7.32):
        drains.cylinder((x, front - .16, 3.02), .045, 5.88, 4, 10)
        drains.beam((x, front - .16, 5.94), (x, front - .23, 6.31), .08, 4)
        drains.beam((x, front - .16, .15), (x, front - .42, .09), .08, 4)
    out(drains, "BR_Terrace_Drainage", "Cast-iron eaves gutter and facade downpipes")

    forecourt = MeshBuilder()
    rails = MeshBuilder()
    for unit in range(3):
        x0 = -7.5 + unit * 5.
        forecourt.box((x0 + 2.5, -6.22, .02), (4.9, 3.5, .08), 7)
        # Gate gap aligns with the offset doorway; frontage does not block entry.
        gate = x0 + 4.095
        for lo, hi in ((x0, gate - .56), (gate + .56, x0 + 5.)):
            if hi - lo <= .01:
                continue
            forecourt.box(((lo + hi) / 2, -7.84, .24), (hi - lo, .24, .48), 0)
            forecourt.box(((lo + hi) / 2, -7.84, .52), (hi - lo + .04, .31, .10), 2)
            rails.beam((lo, -7.84, .99), (hi, -7.84, .99), .035, 4)
            for i in range(int((hi - lo) / .20) + 1):
                x = lo + (hi - lo) * i / max(1, int((hi - lo) / .20))
                rails.beam((x, -7.84, .55), (x, -7.84, 1.12), .025, 4)
        for x in (gate - .6, gate + .6):
            forecourt.box((x, -7.84, .44), (.36, .36, .88), 0)
            forecourt.box((x, -7.84, .91), (.44, .44, .09), 2)
        forecourt.box((gate, -6.26, .065), (1.13, 3.06, .13), 2)
        forecourt.box((gate, -4.465, .12), (1.10, .27, .24), 2)
        for i in range(3):
            forecourt.box((gate, -4.91 - i * .23, .12 - i * .04),
                          (1.10, .62 if i == 0 else .31, .24 - i * .08), 2)
    out(forecourt, "BR_Terrace_Forecourts", "Three small street forecourts, low walls, gate piers and aligned paths",
        contact="Independent closed paving/wall/step components; ground-supported")
    out(rails, "BR_Terrace_ForecourtRailings", "Restrained black iron railings",
        contact="Posts supported by forecourt coping; closed beam assemblies")

    metadata = {
        "prototype_id": PROTOTYPE_ID,
        "label": "England / late-Victorian bay-fronted terrace study",
        "region": "BR-EN", "era": "Late Victorian, circa 1880–1900 typology",
        "geometry_origin": "Original scripted exterior study; no third-party mesh imported",
        "dimensions_m": {"unit_frontage": 5.0, "units": 3, "body_depth": 9.0,
                         "eaves": eaves, "ridge": ridge, "bay_projection": .85},
        "dimension_evidence": "All dimensions estimated for typology study; no measured survey used",
        "sources": [
            "https://historicengland.org.uk/images-books/photos/item/EFC01/01/05/032/24894",
            "https://democracy.brent.gov.uk/documents/s14308/Queens%20Park%20Design%20Guide%20-%20Appendix2.pdf",
            "https://www.londonpicturearchive.org.uk/view-item?i=56614"],
        "characteristics": ["narrow repeated terrace frontage", "two-storey canted bays",
                            "offset recessed entrances and overlights", "vertical sash openings",
                            "continuous street-parallel slate roof", "party-wall chimney stacks",
                            "bay cornices and eaves mouldings", "small forecourts with iron railings"],
        "scope": "Exterior feature study; no interiors; no PCG recipe replacement yet",
        "future_rules": ["Repeat unit frontage while maintaining bay/door handedness",
                         "Keep chimneys at party-wall roof contacts",
                         "Reserve door-to-gate path before positioning forecourt walls",
                         "Place canted-bay windows in the shell footprint and wall patches"]}
    root["reference_metadata_json"] = json.dumps(metadata, ensure_ascii=False)
    return {"root": root, "objects": objects, "metadata": metadata}
