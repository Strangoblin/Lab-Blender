"""Original Japanese architectural feature studies; no file load/save side effects.

Sources and inferred dimensions are documented in reference-ea-houses-research.md.
The two studies are original meshes, not copies of third-party model geometry.
Street fronts face -Y.  Shell occupancy emits exposed boundary faces only;
sealed window/door wells replace the wall face instead of sitting on a solid wall.
"""

import json
import math

import bmesh
import bpy
from mathutils import Vector

from building_detail_assets import MeshBuilder


KEYS = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base", "secondarywall")


class Study:
    def __init__(self, collection, materials, prototype_id, origin):
        self.collection = collection
        self.slots = [materials.get(k, materials["wall"]) for k in KEYS]
        self.prototype_id = prototype_id
        self.root = bpy.data.objects.new(prototype_id, None)
        collection.objects.link(self.root)
        self.root.location = origin
        self.root.empty_display_type = "PLAIN_AXES"
        self.root.empty_display_size = .5
        self.root["prototype_id"] = prototype_id
        self.root["reference_kind"] = "Original exterior feature study / inferred dimensions"
        self.objects = []

    def mesh(self):
        return MeshBuilder(self.slots)

    def finish(self, builder, part, role="attachment", weld=False):
        obj = builder.object(self.prototype_id + "_" + part, self.collection, self.slots)
        obj.parent = self.root
        obj["prototype_id"] = self.prototype_id
        obj["ref_part"] = part
        obj["geometry_role"] = role
        if weld:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.00001)
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()
        self.objects.append(obj)
        return obj


def _window(axis, plane, sign, low, high, bottom, top, kind="window", depth=.17):
    return dict(axis=axis, plane=plane, sign=sign, low=low, high=high,
                bottom=bottom, top=top, kind=kind, depth=depth)


def _shell(study, boxes, windows, part="joined_exterior_shell"):
    """Union of axis-aligned occupancy regions, with conforming recessed patches.

    This is a boundary construction; solid voxels and shared walls are not emitted.
    All facade and opening edges share the same axis samples, including the wells.
    """
    axes = [set() for _ in range(3)]
    for lo, hi in boxes:
        for i in range(3):
            axes[i].update((lo[i], hi[i]))
    for w in windows:
        axes[1 - w["axis"]].update((w["low"], w["high"]))
        axes[2].update((w["bottom"], w["top"]))
    if min(axes[2]) < .25 < max(axes[2]):
        axes[2].add(.25)
    coords = [sorted(a) for a in axes]
    counts = [len(a) - 1 for a in coords]
    occupied = set()
    for ix in range(counts[0]):
        for iy in range(counts[1]):
            for iz in range(counts[2]):
                c = tuple((coords[k][idx] + coords[k][idx + 1]) / 2
                          for k, idx in enumerate((ix, iy, iz)))
                if any(all(lo[k] < c[k] < hi[k] for k in range(3)) for lo, hi in boxes):
                    occupied.add((ix, iy, iz))
    m = study.mesh()
    for cell in sorted(occupied):
        lo = [coords[k][cell[k]] for k in range(3)]
        hi = [coords[k][cell[k] + 1] for k in range(3)]
        for axis in range(3):
            for sign in (-1, 1):
                adjacent = list(cell)
                adjacent[axis] += sign
                if tuple(adjacent) in occupied:
                    continue
                plane = hi[axis] if sign == 1 else lo[axis]
                other = [k for k in range(3) if k != axis]
                points = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = [0, 0, 0]
                    p[axis] = plane
                    p[other[0]] = (lo, hi)[a][other[0]]
                    p[other[1]] = (lo, hi)[b][other[1]]
                    points.append(p)
                # Depending on omitted axis, the default loop normal differs.
                natural = -1 if axis == 1 else 1
                if natural != sign:
                    points.reverse()
                found = None
                if axis != 2:
                    u = 1 - axis
                    cu, cz = (lo[u] + hi[u]) / 2, (lo[2] + hi[2]) / 2
                    found = next((w for w in windows if w["axis"] == axis and
                                  w["sign"] == sign and abs(w["plane"] - plane) < 1e-6 and
                                  w["low"] < cu < w["high"] and
                                  w["bottom"] < cz < w["top"]), None)
                if not found:
                    mi = 7 if (axis == 2 and sign == -1) or hi[2] <= .25 else 0
                    m.polyhedron(points, [(0, 1, 2, 3)], mi)
                    continue
                inner = [p.copy() for p in points]
                for p in inner:
                    p[axis] -= sign * found["depth"]
                pane_mi = 6 if found["kind"] == "door" else 5
                m.polyhedron(inner, [(0, 1, 2, 3)], pane_mi)
                # Only the window perimeter receives reveals; no internal cell walls.
                for i in range(4):
                    j = (i + 1) % 4
                    a, b = points[i], points[j]
                    if ((abs(a[u] - b[u]) < 1e-6 and
                         any(abs(a[u] - bound) < 1e-6 for bound in (found["low"], found["high"]))) or
                        (abs(a[2] - b[2]) < 1e-6 and
                         any(abs(a[2] - bound) < 1e-6 for bound in (found["bottom"], found["top"])))):
                        m.polyhedron([a, b, inner[j], inner[i]], [(0, 1, 2, 3)], 2)
    obj = study.finish(m, part, "shell", weld=True)
    obj["closed_opening_count"] = len(windows)
    obj["shared_walls_removed"] = True
    return obj


def _facebox(m, axis, plane, sign, u, z, width, height, depth, mi):
    center = [0, 0, z]
    center[axis] = plane + sign * depth / 2
    center[1 - axis] = u
    size = [0, 0, height]
    size[axis] = depth
    size[1 - axis] = width
    m.box(center, size, mi)


def _frames(study, windows, part="opening_frames", wood=False, lattice_indices=(), mushiko_indices=()):
    m = study.mesh()
    for i, w in enumerate(windows):
        axis, plane, sign = w["axis"], w["plane"], w["sign"]
        u, z = (w["low"] + w["high"]) / 2, (w["bottom"] + w["top"]) / 2
        width, height = w["high"] - w["low"], w["top"] - w["bottom"]
        mi = 0 if i in mushiko_indices else (3 if wood else 4)
        thickness = .11 if wood else .065
        for edge in (w["low"], w["high"]):
            _facebox(m, axis, plane, sign, edge, z, thickness, height + thickness, .12, mi)
        for edge in (w["bottom"], w["top"]):
            _facebox(m, axis, plane, sign, u, edge, width + thickness, thickness, .12, mi)
        if i in mushiko_indices:
            for k in range(max(5, int(width / .18))):
                step = width / max(5, int(width / .18))
                _facebox(m, axis, plane + sign * .02, sign,
                         w["low"] + (k + .5) * step, z, .082, height, .17, 0)
            for edge in (w["bottom"] - .1, w["top"] + .1):
                _facebox(m, axis, plane, sign, u, edge, width + .29, .20, .20, 0)
        elif i in lattice_indices:
            divisions = max(5, int(width / .14))
            for k in range(divisions):
                _facebox(m, axis, plane + sign * .04, sign,
                         w["low"] + (k + .5) * width / divisions, z,
                         .044, height, .08, 3)
            for t in (.28, .62):
                _facebox(m, axis, plane + sign * .09, sign, u,
                         w["bottom"] + height * t, width, .058, .045, 3)
        elif w["kind"] in ("window", "patio_door"):
            _facebox(m, axis, plane, sign, u, z, .055, height, .095, mi)
            if w["kind"] == "patio_door":
                _facebox(m, axis, plane, sign, u + .095,
                         w["bottom"] + .99, .035, .22, .14, 4)
        else:
            _facebox(m, axis, plane, sign, w["high"] - .15,
                     w["bottom"] + .95, .055, .28, .15, 4)
    return study.finish(m, part)


def _gable(study, xmin, xmax, ymin, ymax, eave, rise, part, overhang=.40):
    """A closed hirairi roof with ridge along X, plus cylindrical edge tile caps."""
    m = study.mesh()
    x0, x1 = xmin - overhang, xmax + overhang
    y0, y1 = ymin - overhang, ymax + overhang
    ridge_y = (ymin + ymax) / 2
    vertices = [(x0, y0, eave), (x1, y0, eave), (x1, y1, eave), (x0, y1, eave),
                (x0, ridge_y, eave + rise), (x1, ridge_y, eave + rise)]
    m.polyhedron(vertices, [(3, 2, 1, 0)], 1)
    m.polyhedron(vertices, [(0, 1, 5, 4), (4, 5, 2, 3)], 1)
    m.polyhedron(vertices, [(0, 4, 3), (1, 2, 5)], 0)
    # Treat separately assembled roof skins as attachments; closed and supported.
    study.finish(m, part, weld=True)
    detail = study.mesh()
    detail.cylinder(((x0 + x1) / 2, ridge_y, eave + rise + .085), .15,
                    x1 - x0 + .14, 1, 10, (1, 0, 0))
    detail.box(((x0 + x1) / 2, ridge_y, eave + rise - .025),
               (x1 - x0, .27, .19), 1)
    for y in (y0, y1):
        detail.box(((x0 + x1) / 2, y, eave - .055), (x1 - x0, .17, .16), 3)
        tiles = max(15, int((x1 - x0) / .22))
        for k in range(tiles):
            x = x0 + (k + .5) * (x1 - x0) / tiles
            detail.cylinder((x, y, eave + .035), .08, .29, 1, 8, (0, 1, 0))
    for x in (x0 + .07, x1 - .07):
        for y in (y0, y1):
            detail.beam((x, y, eave + .05), (x, ridge_y, eave + rise + .075), .14, 1)
    # Major tile courses are geometry for this unlimited feature study.
    for direction, end in ((-1, y0), (1, y1)):
        course_count = max(5, int(abs(end - ridge_y) / .4))
        for k in range(1, course_count):
            t = k / course_count
            y = ridge_y + (end - ridge_y) * t
            z = eave + rise * (1 - t) + .028
            detail.box(((x0 + x1) / 2, y, z), (x1 - x0, .065, .038), 1)
    study.finish(detail, part + "_ridge_eave_tiles")


def _hip(study, xmin, xmax, ymin, ymax, eave, rise, part, overhang=.65):
    """Closed hip roof with unified four slopes, deep overhang and hip caps."""
    x0, x1, y0, y1 = xmin - overhang, xmax + overhang, ymin - overhang, ymax + overhang
    width, depth = x1 - x0, y1 - y0
    m = study.mesh()
    if width >= depth:
        r0, r1 = (x0 + depth / 2, (y0 + y1) / 2, eave + rise), (x1 - depth / 2, (y0 + y1) / 2, eave + rise)
        topfaces = [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)]
        corner_ridge = ((0, 4), (1, 5), (2, 5), (3, 4))
    else:
        r0, r1 = ((x0 + x1) / 2, y0 + width / 2, eave + rise), ((x0 + x1) / 2, y1 - width / 2, eave + rise)
        topfaces = [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)]
        corner_ridge = ((0, 4), (1, 4), (2, 5), (3, 5))
    vertices = [(x0, y0, eave), (x1, y0, eave), (x1, y1, eave), (x0, y1, eave), r0, r1]
    m.polyhedron(vertices, [(3, 2, 1, 0)] + topfaces, 1)
    study.finish(m, part)
    cap = study.mesh()
    if (Vector(r1) - Vector(r0)).length > .001:
        cap.beam(Vector(r0) + Vector((0, 0, .055)), Vector(r1) + Vector((0, 0, .055)), .14, 1)
    for a, b in corner_ridge:
        cap.beam(Vector(vertices[a]) + Vector((0, 0, .055)),
                 Vector(vertices[b]) + Vector((0, 0, .055)), .13, 1)
    for y in (y0, y1):
        cap.box(((x0 + x1) / 2, y, eave - .06), (width, .16, .16), 2)
    for x in (x0, x1):
        cap.box((x, (y0 + y1) / 2, eave - .06), (.16, depth, .16), 2)
    # Inset rectangular contours lie on all four hips; tile courses retain the
    # real example's roof rhythm even in the untextured shape comparison.
    rows = max(6, int(min(width, depth) / .60))
    for k in range(1, rows):
        t = k / rows
        inset = min(width, depth) * .5 * t
        xx0, xx1 = x0 + inset, x1 - inset
        yy0, yy1 = y0 + inset, y1 - inset
        z = eave + rise * t + .025
        for y in (yy0, yy1):
            cap.box(((xx0 + xx1) / 2, y, z), (xx1 - xx0, .045, .035), 1)
        for x in (xx0, xx1):
            cap.box((x, (yy0 + yy1) / 2, z), (.045, yy1 - yy0, .035), 1)
    study.finish(cap, part + "_hips_fascia")


def build_machiya(collection, materials, origin=(0, 0, 0)):
    study = Study(collection, materials, "EA_KYOTO_MACHIYA", origin)
    front, rear = -3.3, 8.3
    boxes = [((-3, front, .12), (3, 3.1, 4.45)),
             ((-3, 3.1, .12), (3, rear, 2.65))]
    windows = [_window(1, front, -1, -2.57, .57, .61, 2.35, "window", .22),
               _window(1, front, -1, 1.04, 2.35, .20, 2.35, "door", .26),
               _window(1, front, -1, -2.33, -.53, 3.03, 3.94),
               _window(1, front, -1, .70, 2.43, 3.03, 3.94),
               _window(1, rear, 1, -1.9, .8, .72, 2.2),
               _window(1, rear, 1, 1.25, 2.25, .22, 2.25, "door")]
    _shell(study, boxes, windows)
    _frames(study, windows, wood=True, lattice_indices=(0, 1, 4), mushiko_indices=(2, 3))
    timber = study.mesh()
    for x in (-2.96, .82, 2.96):
        timber.box((x, front - .09, 1.4), (.17, .21, 2.55), 3)
    for z in (.42, 2.58):
        timber.box((0, front - .075, z), (6.0, .17, .18), 3)
    # Panel base is structure, with upper wall kept plaster for contrast.
    timber.box((-1.0, front - .065, .36), (3.70, .12, .40), 3)
    study.finish(timber, "street_timber_frame")
    _gable(study, -3, 3, front, 3.1, 4.45, 1.36, "hirairi_main_tiled_roof", .48)
    _gable(study, -3, 3, 3.15, rear, 2.65, 1.05, "rear_tiled_roof", .36)
    canopy = study.mesh()
    canopy.polyhedron([(-3.2, -4.36, 2.70), (3.2, -4.36, 2.70), (3.2, -3.13, 3.06), (-3.2, -3.13, 3.06),
                       (-3.2, -4.36, 2.83), (3.2, -4.36, 2.83), (3.2, -3.13, 3.19), (-3.2, -3.13, 3.19)],
                      [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], 1)
    canopy.box((0, -4.32, 2.73), (6.42, .18, .16), 3)
    for k in range(30):
        canopy.cylinder((-3.1 + k * 6.2 / 29, -4.34, 2.83), .075, .27, 1, 8, (0, 1, 0))
    for x in (-2.9, -.1, 2.9):
        canopy.beam((x, front - .12, 2.44), (x, -4.02, 2.68), .095, 3)
    study.finish(canopy, "continuous_street_canopy")
    side = study.mesh()
    for x in (-3.025, 3.025):
        side.box((x, -3.76, 3.62), (.18, .90, 1.75), 0)
        side.box((x, -3.77, 4.52), (.21, 1.05, .12), 1)
    # Inuyarai protective low sloping guard and folding shop bench.
    for k in range(19):
        x = -2.8 + k * 3.48 / 18
        side.beam((x, -3.93, .15), (x, -3.48, .88), .045, 3)
    side.box((-1.05, -3.94, .46), (3.60, .052, .065), 3)
    side.box((-1.05, -3.52, .84), (3.60, .052, .065), 3)
    study.finish(side, "sodekabe_and_inuyarai")
    vent = study.mesh()
    vent.box((0, -.10, 6.08), (1.35, .82, .66), 3)
    for k in range(9):
        vent.box((-.60 + k * .15, -.535, 6.08), (.056, .06, .54), 3)
    vent.box((0, -.1, 6.46), (1.65, 1.04, .17), 1)
    study.finish(vent, "roof_smoke_vent")
    drain = study.mesh()
    for x in (-2.85, 2.85):
        drain.cylinder((x, -4.3, 1.44), .043, 2.58, 4, 10)
        drain.beam((x, -4.3, .15), (x, -4.52, .15), .075, 4)
    drain.box((0, -4.45, 2.69), (6.43, .12, .10), 4)
    study.finish(drain, "street_eave_drainage")
    base = study.mesh()
    base.box((0, 2.5, .06), (6.18, 11.95, .12), 7)
    base.box((1.69, -3.72, .095), (1.48, .84, .19), 7)
    study.finish(base, "stone_base_and_entry_threshold")
    metadata = {
        "prototype_id": "EA_KYOTO_MACHIYA", "name": "Kyoto tsushi-nikai machiya feature study",
        "region": "Japan / Kyoto / traditional Edo-Meiji lineage", "creation": "original mesh",
        "primary_reference": "https://kyoto-irodoru.city.kyoto.lg.jp/fushimi/itoke.html",
        "reference_scope": "Itoke exterior language plus Kyoto city tsushi-nikai typology; dimensions inferred",
        "features": ["narrow deep plot", "low upper storey", "hirairi roof parallel to street",
                     "continuous first-storey street canopy", "wood lattice frontage and offset entrance",
                     "plaster mushiko openings", "sodekabe", "smoke vent", "rear lower wing"],
        "dimensions_inferred_m": {"frontage": 6.0, "depth": 11.6, "main_eave": 4.45, "main_ridge": 5.81},
        "shell_rules": "exposed occupancy boundary with sealed opening wells; no rooms or shared internal walls",
    }
    study.root["reference_metadata"] = json.dumps(metadata, ensure_ascii=False)
    return dict(root=study.root, objects=study.objects, metadata=metadata)


def build_suburban(collection, materials, origin=(0, 0, 0)):
    study = Study(collection, materials, "EA_JP_SUBURBAN", origin)
    boxes = [((-4.65, -3.4, 0), (2.45, 3.5, 6.1)),
             ((2.45, -2.15, 0), (5.45, 3.5, 2.95))]
    windows = [_window(1, -3.4, -1, -3.91, -1.34, .56, 2.68),
               _window(1, -3.4, -1, -.84, 1.82, .56, 2.68),
               _window(1, -3.4, -1, -3.91, -1.34, 3.42, 5.64, "patio_door"),
               _window(1, -3.4, -1, -.84, 1.82, 3.42, 5.64, "patio_door"),
               _window(1, -2.15, -1, 2.94, 4.15, .36, 2.54, "door", .26),
               _window(0, -4.65, -1, -1.93, -.60, 1.01, 2.3),
               _window(0, -4.65, -1, 1.30, 2.53, 1.06, 2.1),
               _window(0, -4.65, -1, -1.95, -.42, 4.15, 5.45),
               _window(0, -4.65, -1, 1.05, 2.57, 4.15, 5.45),
               _window(0, 2.45, 1, -1.93, -.37, 4.18, 5.43),
               _window(0, 2.45, 1, 1.09, 2.67, 4.18, 5.43),
               _window(1, 3.5, 1, -3.71, -1.44, 1.01, 2.33),
               _window(1, 3.5, 1, -.33, 1.66, 4.18, 5.32),
               _window(0, 5.45, 1, -.91, 1.50, 1.05, 2.3)]
    _shell(study, boxes, windows)
    _frames(study, windows)
    _hip(study, -4.65, 2.45, -3.4, 3.5, 6.1, 1.85, "dominant_deep_eave_hip_roof", .77)
    _hip(study, 2.4, 5.45, -2.15, 3.5, 2.95, 1.02, "lower_genkan_wing_hip_roof", .60)
    balcony = study.mesh()
    balcony.box((-1.02, -4.14, 3.23), (6.67, 1.53, .28), 7)
    balcony.box((-1.02, -4.92, 3.87), (6.72, .19, 1.02), 8)
    for x in (-4.36, 2.31):
        balcony.box((x, -4.13, 3.87), (.18, 1.58, 1.02), 8)
    # Wooden horizontal louvres as part of the front privacy rail.
    for z in (3.44, 3.65, 3.86, 4.07, 4.28):
        balcony.box((.18, -5.035, z), (4.08, .095, .12), 3)
    for x in (-1.9, 2.27):
        balcony.box((x, -5.045, 3.85), (.085, .13, 1.09), 4)
    for x in (-3.75, 1.79):
        balcony.beam((x, -3.43, 2.69), (x, -4.56, 3.14), .12, 4)
    study.finish(balcony, "upper_balcony_with_matching_access_doors")
    balcony_roof = study.mesh()
    balcony_roof.box((-1.02, -4.18, 5.98), (6.76, 1.53, .13), 1)
    for x in (-4.25, 2.19):
        balcony_roof.box((x, -4.73, 5.14), (.11, .11, 1.67), 4)
    study.finish(balcony_roof, "balcony_eave_extension")
    porch = study.mesh()
    porch.box((3.60, -2.68, .23), (1.95, 1.14, .46), 7)
    for k in range(2):
        porch.box((3.60, -3.39 - k * .33, .15 - k * .06), (1.95, .42, .30 - k * .12), 7)
    porch.box((3.60, -2.65, 2.80), (2.14, 1.28, .12), 2)
    porch.box((4.54, -3.17, 1.64), (.095, .095, 2.32), 4)
    study.finish(porch, "recessed_genkan_and_steps")
    # Structural facade bands follow massing; small siding joints are omitted.
    bands = study.mesh()
    for x in (-4.69, 2.48):
        bands.box((x, .05, .42), (.12, 7.04, .24), 7)
    for y in (-3.44, 3.54):
        bands.box((-1.1, y, .43), (7.19, .12, .25), 7)
    bands.box((-1.1, -3.47, 3.03), (7.24, .11, .14), 2)
    for x in (-4.59, 2.39):
        bands.box((x, -3.475, 3.17), (.13, .15, 5.83), 2)
    study.finish(bands, "foundation_and_storey_bands")
    shutters = study.mesh()
    for w in windows[:2]:
        for u in (w["low"] - .21, w["high"] + .21):
            _facebox(shutters, 1, -3.41, -1, u, 1.60, .31, 2.12, .08, 2)
        _facebox(shutters, 1, -3.44, -1, (w["low"] + w["high"]) / 2,
                 2.79, w["high"] - w["low"] + .44, .17, .16, 4)
    study.finish(shutters, "ground_window_shutter_boxes")
    equipment = study.mesh()
    for y in (-.67, 1.35):
        equipment.box((5.94, y, .145), (.62, 1.15, .29), 7)
        equipment.box((5.94, y, .75), (.58, 1.05, .76), 2)
        equipment.cylinder((6.255, y, .75), .28, .08, 4, 16, (1, 0, 0))
        for z in (.35, .91):
            equipment.beam((5.44, y, z), (5.93, y, z), .065, 4)
    for y in (2.32, 2.79):
        equipment.box((5.95, y, .10), (.43, .43, .20), 7)
        equipment.cylinder((5.95, y, .80), .19, 1.20, 4, 12)
        equipment.cylinder((5.95, y, 1.46), .105, .17, 4, 10)
    equipment.box((5.54, 2.59, 1.87), (.17, .68, .46), 2)
    study.finish(equipment, "side_service_ac_and_gas_cylinders")
    drains = study.mesh()
    for x in (-4.59, 2.39):
        drains.cylinder((x, 3.55, 3.13), .049, 5.76, 4, 10)
        drains.beam((x, 3.55, 5.98), (x, 4.22, 5.98), .082, 4)
    for x in (-5.30, 3.12):
        drains.box((x, .05, 5.995), (.10, 8.34, .14), 4)
    drains.box((-1.10, -4.22, 5.995), (8.50, .10, .14), 4)
    study.finish(drains, "roof_gutters_and_service_downpipes")
    metadata = {
        "prototype_id": "EA_JP_SUBURBAN", "name": "Japanese deep-eave hip-roof detached house feature study",
        "region": "Japan / contemporary suburban detached dwelling", "creation": "original mesh",
        "primary_reference": "https://www.nichiha.co.jp/works/residential/655",
        "secondary_reference": "https://www.daiwahouse.co.jp/jutaku/visit/vol311/index.html",
        "reference_scope": "Nichiha example 655 roof/wing/balcony language; Daiwa vol311 mass articulation; inferred dimensions and rear",
        "features": ["dominant deep-eave hip roof", "attached lower genkan wing", "offset recessed entrance",
                     "paired sliding-size facade openings", "balcony with matching access doors",
                     "privacy parapet and horizontal wood rails", "shutter housings", "side equipment zone"],
        "dimensions_inferred_m": {"frontage": 10.10, "main_depth": 6.90, "main_eave": 6.10, "main_ridge": 7.95},
        "shell_rules": "joined exposed occupancy boundary, recessed sealed openings, no rooms or shared internal walls",
    }
    study.root["reference_metadata"] = json.dumps(metadata, ensure_ascii=False)
    return dict(root=study.root, objects=study.objects, metadata=metadata)
