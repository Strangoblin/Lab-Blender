"""Original Arlington Row feature study; never loads or saves a .blend.

Dimensions are estimates chosen for an architectural study, not a survey of any
numbered cottage.  The closed wall envelope is boolean-unioned before shallow
recesses are cut.  Raised eave-gables replace the main roof surface; a lower
rear wing intersects the main wall and roof.  No rooms or internal floors.
"""

import math
import random

import bmesh
import bpy
from mathutils import Vector

from building_detail_assets import MeshBuilder


PROTOTYPE_ID = "BR_COTSWOLD_COTTAGE"
SOURCE_URL = "https://historicengland.org.uk/listing/the-list/list-entry/1155677"
PHOTO_URL = ("https://nt.global.ssl.fastly.net/binaries/content/gallery/website/holidays/"
             "library/cotswolds-gloucestershire/1-arlington-row/"
             "1-arlington-row---other-houses-on-the-row.jpg")


def _normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _boolean(obj, operand, operation):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    mod = obj.modifiers.new("Reference envelope " + operation, "BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.object = operand
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    mesh = operand.data
    bpy.data.objects.remove(operand, do_unlink=True)
    if not mesh.users:
        bpy.data.meshes.remove(mesh)
    _normals(obj)


def _prism(m, profile, a, b, axis="X", mi=0):
    """Closed extrusion of a 2D profile; normal orientation fixed on output."""
    n = len(profile)
    if axis == "X":
        points = [(x, u, v) for x in (a, b) for u, v in profile]
    else:
        points = [(u, y, v) for y in (a, b) for u, v in profile]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
    return m.polyhedron(points, faces, mi)


def _slab(m, polygon, zfunc, thickness=.12, mi=1):
    if len(polygon) < 3:
        return m
    area = abs(sum(polygon[i][0] * polygon[(i + 1) % len(polygon)][1] -
                   polygon[(i + 1) % len(polygon)][0] * polygon[i][1]
                   for i in range(len(polygon))) / 2)
    if area < 1e-7:
        return m
    points = [(x, y, zfunc(x, y) + dz) for dz in (-thickness, 0) for x, y in polygon]
    n = len(polygon)
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
    return m.polyhedron(points, faces, mi)


def _halfplane(poly, a, b, inside=True):
    """Clip a convex XY polygon against the directed edge of a CCW polygon."""
    if not poly:
        return []
    def signed(p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    out = []
    previous = poly[-1]
    dprevious = signed(previous)
    for current in poly:
        dcurrent = signed(current)
        pin = dprevious >= -1e-9 if inside else dprevious <= 1e-9
        cin = dcurrent >= -1e-9 if inside else dcurrent <= 1e-9
        if cin != pin:
            fraction = dprevious / (dprevious - dcurrent)
            out.append(tuple(previous[j] + fraction * (current[j] - previous[j]) for j in (0, 1)))
        if cin:
            out.append(current)
        previous, dprevious = current, dcurrent
    clean = []
    for p in out:
        if not clean or math.dist(p, clean[-1]) > 1e-7:
            clean.append(p)
    if len(clean) > 1 and math.dist(clean[0], clean[-1]) < 1e-7:
        clean.pop()
    return clean


def _subtract(poly, convex_cutter):
    remaining, outside = poly, []
    for i, a in enumerate(convex_cutter):
        b = convex_cutter[(i + 1) % len(convex_cutter)]
        piece = _halfplane(remaining, a, b, False)
        if len(piece) >= 3:
            outside.append(piece)
        remaining = _halfplane(remaining, a, b, True)
        if len(remaining) < 3:
            break
    return outside


def _roof_shell(m, front, back, zfunc, thickness=.15):
    """One closed bent slab; each slope may have eave-open replacement notches."""
    vertices, faces, lookup = [], [], {}
    edge_uses = {}
    def index(x, y, dz):
        point = (float(x), float(y), zfunc(x, y) + dz)
        key = tuple(round(c, 8) for c in point)
        if key not in lookup:
            lookup[key] = len(vertices)
            vertices.append(point)
        return lookup[key]
    for poly in (front, back):
        top = [index(x, y, 0) for x, y in poly]
        bottom = [index(x, y, -thickness) for x, y in poly]
        faces.extend((tuple(top), tuple(reversed(bottom))))
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            edgekey = tuple(sorted((a, b)))
            edge_uses.setdefault(edgekey, []).append((top[i], top[(i + 1) % len(poly)],
                                                     bottom[(i + 1) % len(poly)], bottom[i]))
    for uses in edge_uses.values():
        if len(uses) == 1:
            faces.append(uses[0])
    return m.polyhedron(vertices, faces, 1)


def build(collection, materials, origin=(0, 0, 0)):
    """Build an original feature reconstruction and return root/objects/metadata."""
    keys = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base")
    fallback = next(iter(materials.values()))
    mats = [materials.get(k, fallback) for k in keys]
    objects = []
    parts = {}
    for name in ("Envelope", "StoneSlateRoof", "CasementsAndEntrance", "Chimneys", "Drainage"):
        child = bpy.data.collections.new(PROTOTYPE_ID + "_" + name)
        collection.children.link(child)
        parts[name] = child
    root = bpy.data.objects.new(PROTOTYPE_ID + "_Root", None)
    collection.objects.link(root)
    root.location = origin
    root["prototype_id"] = PROTOTYPE_ID
    root["ref_part"] = "reference prototype root"
    root["source_url"] = SOURCE_URL
    root["reconstruction_basis"] = "Original Arlington Row feature study; not an exact numbered cottage"
    root["dimensions_status"] = "Estimated, not measured"

    def obj(name, m, part="Envelope", role="attachment", include=True):
        result = m.object(PROTOTYPE_ID + "_" + name, parts[part], mats)
        _normals(result)
        result["prototype_id"] = PROTOTYPE_ID
        result["ref_part"] = name
        result["geometry_role"] = role
        result["PCG geometry role"] = role
        result["source_url"] = SOURCE_URL
        if role == "attachment":
            result["attachment_contact"] = "Independent closed component; intentional support embedding"
        if include:
            objects.append(result)
        return result

    def box(name, center, size, mi, part="Envelope", include=True):
        return obj(name, MeshBuilder(mats).box(center, size, mi), part, include=include)

    # Long frontage, low eaves, high attic. Ridge runs along X, not along depth.
    shell = obj("UnifiedStoneEnvelope", _prism(MeshBuilder(mats),
                [(-2.75, 0), (2.75, 0), (2.75, 3.25), (0, 6.05), (-2.75, 3.25)],
                -4.5, 4.5), role="shell")
    # Deliberately unequal eaves-mounted gables, tied to the low eaves line.
    gables = [dict(x=-2.35, half=.72, eave=4.12, ridge=5.08),
              dict(x=1.65, half=.96, eave=4.40, ridge=5.60)]
    for i, d in enumerate(gables):
        profile = [(d["x"] - d["half"], 2.20), (d["x"] + d["half"], 2.20),
                   (d["x"] + d["half"], d["eave"]), (d["x"], d["ridge"]),
                   (d["x"] - d["half"], d["eave"])]
        cutter = obj("TemporaryRaisedGable", _prism(MeshBuilder(mats), profile, -2.83, .10, "Y"),
                     include=False)
        _boolean(shell, cutter, "UNION")

    # A rear gabled addition with ridge perpendicular to the main ridge.
    # Its hidden beginning is inside the original main body, then union removes
    # the common wall rather than retaining two overlapping complete houses.
    wing_profile = [(.4, 0), (3.2, 0), (3.2, 2.65), (1.8, 4.03), (.4, 2.65)]
    wing = obj("TemporaryRearWing", _prism(MeshBuilder(mats), wing_profile, 1.30, 5.65, "Y"),
               include=False)
    _boolean(shell, wing, "UNION")

    # Shallow closed window recesses; no openings reach a room or cavity.
    windows = [dict(x=-2.50, y=-2.75, z=1.60, w=1.20, h=1.32, kind="ground"),
               dict(x=1.70, y=-2.75, z=1.57, w=1.45, h=1.36, kind="ground"),
               dict(x=3.64, y=-2.75, z=1.81, w=.55, h=.80, kind="small"),
               dict(x=-2.35, y=-2.83, z=3.84, w=.91, h=1.13, kind="attic"),
               dict(x=1.65, y=-2.83, z=4.02, w=1.19, h=1.37, kind="attic")]
    for index, w in enumerate(windows):
        recess = box("TemporaryWindowCut", (w["x"], w["y"] - .045, w["z"]),
                     (w["w"], .49, w["h"]), 0, include=False)
        _boolean(shell, recess, "DIFFERENCE")

    door_x, door_z = -.48, 1.13
    recess = box("TemporaryDoorCut", (door_x, -2.79, door_z), (1.02, .48, 2.12), 0, include=False)
    _boolean(shell, recess, "DIFFERENCE")

    # Window on the rear wing end. Recess depth remains small and capped.
    recess = box("TemporaryRearWindowCut", (1.8, 5.65, 1.48), (1.10, .49, 1.15), 0, include=False)
    _boolean(shell, recess, "DIFFERENCE")
    shell["surface_strategy"] = "Unified exposed envelope; boolean shallow recesses keep opaque closure caps"
    shell["envelope_units"] = "Main 1.5-storey cottage plus two raised eave gables and one rear gabled wing"

    # Roof front is replaced where each raised eave-gable penetrates its slope.
    roof_z = lambda x, y: 6.18 - abs(y) * 1.04
    cutters = []
    for d in gables:
        half = d["half"] + .13
        eave, ridge = d["eave"] + .13, d["ridge"] + .13
        yside, yridge = (eave - 6.18) / 1.04, (ridge - 6.18) / 1.04
        cutters.append([(d["x"] - half, -3.12), (d["x"] + half, -3.12),
                        (d["x"] + half, yside), (d["x"], yridge), (d["x"] - half, yside)])

    # All replacement zones open onto the eaves, so a simple concave outline
    # gives a continuous slab without abutting closed fragments/internal faces.
    front = [(-4.72, -2.98)]
    for cutter in cutters:
        left, right = cutter[0][0], cutter[1][0]
        front.extend(((left, -2.98), cutter[-1], cutter[-2], cutter[-3], (right, -2.98)))
    front.extend(((4.72, -2.98), (4.72, 0), (-4.72, 0)))
    wing_intersection_y = (6.18 - 4.16) / 1.04
    wing_intersection_half = (4.16 - roof_z(0, 2.98)) / .986
    wing_cutter = [(1.8 - wing_intersection_half, 2.98), (1.8, wing_intersection_y),
                   (1.8 + wing_intersection_half, 2.98), (3.5, 6), (.1, 6)]
    back = [(-4.72, 0), (4.72, 0), (4.72, 2.98),
            (1.8 + wing_intersection_half, 2.98), (1.8, wing_intersection_y),
            (1.8 - wing_intersection_half, 2.98), (-4.72, 2.98)]
    roof_base = _roof_shell(MeshBuilder(mats), front, back, roof_z)
    roof_obj = obj("MainRoofWithGableSurfaceReplacement", roof_base, "StoneSlateRoof")
    roof_obj["surface_strategy"] = "Main front roof polygons clipped around eave gables; no intact roof behind gable roofs"

    # Individual broad stone slates, graded from large eaves courses to smaller
    # ridge courses. Physical course lips and joints remain visible in grey clay.
    tiles = MeshBuilder(mats)
    for side in (-1, 1):
        yedges = [0]
        for i in range(16):
            yedges.append(2.98 * ((i + 1) / 16) ** 1.16)
        for row in range(16):
            near, far = yedges[row], yedges[row + 1]
            tile_width = .34 + .24 * far / 2.98
            number = math.ceil(9.44 / tile_width)
            for k in range(number + 1):
                raw_begin = -4.72 + (k - (.5 if row % 2 else 0)) * tile_width
                x0 = max(-4.72, raw_begin)
                x1 = min(4.72, raw_begin + tile_width - .012)
                if x1 - x0 < .035:
                    continue
                lo, hi = sorted((side * (near + .004), side * (far - .004)))
                polygons = [[(x0, lo), (x1, lo), (x1, hi), (x0, hi)]]
                if side < 0:
                    for cutter in cutters:
                        polygons = [p for old in polygons for p in _subtract(old, cutter)]
                else:
                    polygons = [p for old in polygons for p in _subtract(old, wing_cutter)]
                for poly in polygons:
                    # Large lower slates project a little beyond the support.
                    _slab(tiles, poly, lambda x, y: roof_z(x, y) + .026 + .025 * abs(y) / 2.98,
                          .032, 1)
    obj("GradedStoneSlateCourses", tiles, "StoneSlateRoof")

    dormer_roofs = MeshBuilder(mats)
    coping = MeshBuilder(mats)
    for index, d in enumerate(gables):
        half = d["half"] + .13
        eave, ridge = d["eave"] + .13, d["ridge"] + .13
        yside, yridge = (eave - 6.18) / 1.04, (ridge - 6.18) / 1.04
        for sign in (-1, 1):
            xside = d["x"] + sign * half
            poly = [(d["x"], -3.04), (xside, -3.04), (xside, yside), (d["x"], yridge)]
            zfunc = lambda x, y, d=d, half=half, eave=eave, ridge=ridge: ridge - abs(x - d["x"]) * (ridge - eave) / half
            _slab(dormer_roofs, poly, zfunc, .115, 1)
            coping.beam((xside, -3.035, eave + .035), (d["x"], -3.035, ridge + .035), .105, 2, .14)
            # Roof courses on raised gables, restrained to preserve shape.
            for course in range(1, 6):
                a = half * course / 6
                xx = d["x"] + sign * a
                zz = zfunc(xx, 0) + .035
                ymax = (zz - 6.18) / 1.04
                coping.beam((xx, -3.02, zz), (xx, ymax, zz), .035, 1, .07)
    obj("UnequalEaveGableRoofs", dormer_roofs, "StoneSlateRoof")

    # Rear wing roof comes from its real intersection with the main slope.
    wing_roof = MeshBuilder(mats)
    wing_z = lambda x, y: 4.16 - abs(x - 1.8) * .986
    for sign in (-1, 1):
        xside = 1.8 + sign * 1.55
        side_z = wing_z(xside, 0)
        # Main back roof z=6.18-1.04*y; no wing roof under main roof.
        yside, yridge = (6.18 - side_z) / 1.04, (6.18 - 4.16) / 1.04
        poly = [(1.8, yridge), (xside, yside), (xside, 5.86), (1.8, 5.86)]
        _slab(wing_roof, poly, wing_z, .13, 1)
        coping.beam((xside, 5.86, side_z + .035), (1.8, 5.86, 4.195), .11, 2, .15)
    wing_roof_obj = obj("LowerRearGabledWingRoof", wing_roof, "StoneSlateRoof")
    wing_roof_obj["surface_strategy"] = "Wing slopes terminate at main-roof intersection; main rear roof locally replaced"

    # Main gable stone coping and ridge. Front roof has short, local interrupted
    # eaves; slate extends past wall only ~0.23m instead of a deep modern canopy.
    for x in (-4.70, 4.70):
        for y in (-2.98, 2.98):
            coping.beam((x, y, roof_z(x, y) + .025), (x, 0, 6.205), .12, 2, .15)
    coping.beam((-4.7, 0, 6.22), (4.7, 0, 6.22), .14, 2, .23)
    obj("StoneCopingAndRidges", coping, "StoneSlateRoof")

    trim = MeshBuilder(mats)
    panes = MeshBuilder(mats)
    frames = MeshBuilder(mats)
    for index, w in enumerate(windows):
        x, y, z, width, height = (w[k] for k in ("x", "y", "z", "w", "h"))
        # Stone reveal and sill; the casing has a visible recession from wall.
        for sign in (-1, 1):
            trim.box((x + sign * (width / 2 + .065), y - .025, z), (.13, .20, height + .22), 2)
        trim.box((x, y - .07, z - height / 2 - .08), (width + .30, .34, .14), 2)
        trim.box((x, y - .055, z + height / 2 + .085), (width + .28, .22, .16), 2)
        if w["kind"] == "ground":
            trim.box((x, y - .095, z + height / 2 + .22), (width + .42, .29, .075), 2)
            for sign in (-1, 1):
                trim.box((x + sign * (width / 2 + .17), y - .095,
                          z + height / 2 + .14), (.075, .29, .18), 2)
        for sign in (-1, 1):
            frames.box((x + sign * (width / 2 - .045), y + .09, z), (.07, .06, height - .04), 3)
        for sign in (-1, 1):
            frames.box((x, y + .09, z + sign * (height / 2 - .045)), (width - .04, .06, .07), 3)
        if width > .7:
            frames.box((x, y + .082, z), (.065, .065, height - .07), 3)
        frames.box((x, y + .08, z), (width - .07, .065, .037), 3)
        # Glass overlaps the opaque recess cap slightly; exterior stays sealed.
        panes.box((x, y + .193, z), (width - .13, .055, height - .13), 5)
        # Fine leaded subdivisions are kept readable, not multiplied per pane.
        if width > .7:
            for sign in (-1, 1):
                frames.box((x + sign * width * .245, y + .13, z), (.024, .025, height - .14), 4)
            for fraction in (-.24, .24):
                frames.box((x, y + .13, z + height * fraction), (width - .14, .025, .024), 4)

    # Rear window with its own reflected orientation at +Y.
    trim.box((1.8, 5.73, .86), (1.37, .26, .13), 2)
    trim.box((1.8, 5.70, 2.13), (1.32, .20, .15), 2)
    for x in (1.20, 2.40):
        trim.box((x, 5.69, 1.48), (.11, .18, 1.24), 2)
    panes.box((1.8, 5.445, 1.48), (.95, .07, 1.01), 5)
    for x in (1.30, 1.8, 2.30):
        frames.box((x, 5.58, 1.48), (.06, .06, 1.05), 3)
    for z in (.96, 1.48, 2.0):
        frames.box((1.8, 5.58, z), (1.05, .06, .06), 3)

    obj("HeavyRevealsSillsAndHoodmoulds", trim, "CasementsAndEntrance")
    obj("RecessedCasementGlassCaps", panes, "CasementsAndEntrance")
    obj("CasementFramesAndLeadedRhythm", frames, "CasementsAndEntrance")
    entrance = MeshBuilder(mats)
    entrance.box((door_x, -2.565, door_z), (.94, .065, 2.05), 6)
    # Plank door, heavy timber lintel, one shallow stone doorstep, offset entry.
    for index in range(5):
        entrance.box((door_x - .36 + index * .18, -2.603, door_z), (.016, .012, 1.99), 3)
    entrance.box((door_x, -2.81, 2.265), (1.35, .25, .19), 3)
    for sign in (-1, 1):
        entrance.box((door_x + sign * .55, -2.805, door_z), (.12, .23, 2.17), 2)
    entrance.box((door_x, -3.01, .07), (1.35, .66, .14), 7)
    entrance.box((door_x + .30, -2.633, 1.13), (.04, .055, .14), 4)
    obj("OffsetPlankEntranceAndStep", entrance, "CasementsAndEntrance")

    # Coarse rubble relief conveys this prototype's masonry in a grey model.
    # These are shallow, independently closed facing stones, not internal wall
    # blocks or a reconstruction of the original building's particular joints.
    stones = MeshBuilder(mats)
    rng = random.Random(261006)
    forbidden = [(w["x"] - w["w"] / 2 - .14, w["x"] + w["w"] / 2 + .14,
                  w["z"] - w["h"] / 2 - .14, w["z"] + w["h"] / 2 + .20)
                 for w in windows]
    forbidden.append((door_x - .67, door_x + .67, 0, 2.43))
    def front_stones(left, right, low, high, face_y, max_top=None):
        z = low
        row = 0
        while z < high - .10:
            height = rng.uniform(.17, .26)
            x = left - (rng.uniform(.16, .25) if row % 2 else 0)
            while x < right - .10:
                width = rng.uniform(.27, .61)
                xa, xb = max(left, x), min(right, x + width)
                za, zb = z, min(high, z + height)
                if max_top:
                    zb = min(zb, max_top(xa), max_top(xb))
                if xb - xa > .10 and zb - za > .08:
                    # Slightly skewed faces create varied courses without thin
                    # overlapping bits, with ~0.02m forward relief.
                    skew = rng.uniform(-.018, .018)
                    polygons = [[(xa + .018, za + .018), (xb - .018, za + .018 + skew),
                                 (xb - .018, zb - .018), (xa + .018, zb - .018 - skew)]]
                    for a, b, c, d in forbidden:
                        if xa < b and xb > a and za < d and zb > c:
                            cut = [(a, c), (b, c), (b, d), (a, d)]
                            polygons = [p for old in polygons for p in _subtract(old, cut)]
                    for poly in polygons:
                        area = abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] -
                                       poly[(i + 1) % len(poly)][0] * poly[i][1]
                                       for i in range(len(poly))) / 2)
                        if area > .001:
                            _prism(stones, poly, face_y - .035, face_y + .007, "Y", 0)
                x += width
            z += height
            row += 1
    front_stones(-4.5, 4.5, .10, 3.23, -2.75)
    for d in gables:
        top = lambda x, d=d: d["ridge"] - abs(x - d["x"]) * (d["ridge"] - d["eave"]) / d["half"]
        front_stones(d["x"] - d["half"], d["x"] + d["half"], 3.26,
                     d["ridge"] - .05, -2.83, top)
    rubble_obj = obj("CoarseRubbleStoneFacing", stones, "Envelope")
    rubble_obj["surface_detail_basis"] = "Original irregular facing simplification, not copied surveyed joints"

    stacks = MeshBuilder(mats)
    # Unequal ashlar/rubble stacks are near the ridge, not randomly on slopes.
    for x, width, depth, top in ((-3.40, .74, .68, 7.34), (2.92, .60, .57, 7.08)):
        stacks.box((x, 0, (5.50 + top) / 2), (width, depth, top - 5.50), 0)
        stacks.box((x, 0, top), (width + .17, depth + .17, .17), 2)
        stacks.box((x, 0, top - .20), (width + .08, depth + .08, .09), 2)
        # Plain open-looking dark crown is capped; no chimney interior model.
        stacks.box((x, 0, top + .10), (width - .17, depth - .17, .035), 4)
        for band in (6.22, 6.56, 6.90):
            if band < top - .23:
                stacks.box((x, -.346 if width > .7 else -.291, band), (width - .02, .013, .025), 2)
    obj("RidgeMountedStoneChimneys", stacks, "Chimneys")

    drains = MeshBuilder(mats)
    # Segmented front gutters terminate at the two raised eave-gable edges.
    intervals = [(-4.53, gables[0]["x"] - gables[0]["half"] - .14),
                 (gables[0]["x"] + gables[0]["half"] + .14,
                  gables[1]["x"] - gables[1]["half"] - .14),
                 (gables[1]["x"] + gables[1]["half"] + .14, 4.53)]
    for a, b in intervals:
        drains.beam((a, -2.99, 3.13), (b, -2.99, 3.13), .10, 4, .13)
    for x in (-4.22, 4.18):
        drains.beam((x, -2.97, 3.12), (x, -2.85, 2.93), .075, 4)
        drains.beam((x, -2.85, 2.93), (x, -2.85, .22), .075, 4)
        drains.beam((x, -2.85, .22), (x, -3.03, .09), .075, 4)
        for z in (.70, 1.60, 2.60):
            drains.box((x, -2.77, z), (.14, .15, .055), 4)
    obj("InterruptedEavesGuttersAndCornerDownpipes", drains, "Drainage")

    for result in objects:
        result.parent = root
    bpy.context.view_layer.update()
    metadata = {
        "prototype_id": PROTOTYPE_ID,
        "title": "Cotswold / Arlington Row feature cottage",
        "reference_kind": "Original feature reconstruction based on official record and inspected photo",
        "not_exact_replica": True,
        "source_url": SOURCE_URL,
        "photo_url": PHOTO_URL,
        "dimensions_status": "Estimated, not surveyed; hidden rear composition inferred",
        "estimated_dimensions_m": {"frontage": 9.0, "main_depth": 5.5, "eaves": 3.25,
                                    "ridge": 6.18, "rear_wing_width": 2.8, "rear_wing_length": 2.9},
        "features": ["long low-eaved 1.5-storey stone mass", "steep stone-slate roof with graded courses",
                     "two unequal eaves-mounted gables", "recessed small casements with stone hoodmoulds",
                     "offset plank door", "ridge stone chimneys", "lower perpendicular rear gabled wing",
                     "short eaves and stone coping"],
        "geometry_strategy": "Unioned opaque exterior shell; shallow capped openings; clipped roof replacement; closed attachments",
        "pcg_candidates": ["unequal eave-gable patch", "casement and hoodmould", "graded stone slate roof",
                           "ridge stone chimney", "rear wing roof intersection", "plank entry"],
        "exterior_only": True,
        "foreign_mesh_acquired": False,
        "reference_model_quality": "Candidate listings only;403 prevents acquisition; no external mesh quality verdict",
    }
    return {"root": root, "objects": objects, "metadata": metadata}
