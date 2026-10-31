"""Closed, metre-scale exterior attachments for the building PCG experiment.

This module creates data blocks only; it never loads or saves a .blend.  Asset
origins are on their supporting surface (Z=0), with their footprint centred in
XY.  Access-hut and entrance fronts face -Y.  Small joints/fasteners are omitted
at the shared D2 detail level.  Each primitive is a closed, outward-facing mesh;
an assembly may contain several intersecting, independently closed components.
"""

import math

import bpy
from mathutils import Vector


MATERIAL_KEYS = ("metal", "equipment", "roof", "trim", "wall", "door", "wood", "dark")


def material_slots(materials):
    """Resolve eight stable slots without creating or editing any material."""
    if not isinstance(materials, dict):
        values = list(materials or [])
        if not values:
            raise ValueError("Supply at least one existing material")
        return (values * 8)[:8]
    available = [v for v in materials.values() if isinstance(v, bpy.types.Material)]
    if not available:
        raise ValueError("Supply at least one existing material")
    aliases = {"metal": ("Metal", "Frame"), "equipment": ("Equipment", "Metal", "Frame"),
               "roof": ("Roof",), "trim": ("Trim", "Frame"),
               "wall": ("Wall",), "door": ("Door", "Entrance"),
               "wood": ("Wood", "Wall"), "dark": ("Dark", "Glass", "Window")}
    return [materials.get(k) or next((materials[a] for a in aliases[k]
                                      if a in materials), available[0])
            for k in MATERIAL_KEYS]


class MeshBuilder:
    """Append independent closed primitives, retaining per-face materials."""

    def __init__(self, materials=None):
        self.vertices = []
        self.faces = []
        self.material_indices = []
        self.metadata = {}
        self.materials = material_slots(materials) if isinstance(materials, dict) else list(materials or [])

    def polyhedron(self, vertices, faces, mi=0):
        start = len(self.vertices)
        self.vertices.extend(tuple(v) for v in vertices)
        self.faces.extend(tuple(start + i for i in face) for face in faces)
        self.material_indices.extend([int(mi)] * len(faces))
        return self

    def box(self, center, size, mi=0, basis=None):
        c = Vector(center)
        sx, sy, sz = (float(s) / 2 for s in size)
        if min(sx, sy, sz) <= 0:
            raise ValueError("Box dimensions must be positive")
        points = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
                  (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
        if basis:
            ux, uy, uz = (Vector(v) for v in basis)
            points = [c + ux * x + uy * y + uz * z for x, y, z in points]
        else:
            points = [c + Vector(p) for p in points]
        return self.polyhedron(points, [(3, 2, 1, 0), (4, 5, 6, 7),
                                       (0, 1, 5, 4), (1, 2, 6, 5),
                                       (2, 3, 7, 6), (3, 0, 4, 7)], mi)

    def cylinder(self, center, radius, depth, mi=0, segments=12, axis=(0, 0, 1)):
        if radius <= 0 or depth <= 0 or segments < 3:
            raise ValueError("Invalid cylinder dimensions")
        c, uz = Vector(center), Vector(axis).normalized()
        ux = uz.cross(Vector((0, 1, 0)) if abs(uz.y) < .9 else Vector((1, 0, 0))).normalized()
        uy = uz.cross(ux)
        points = []
        for z in (-depth / 2, depth / 2):
            for i in range(segments):
                a = 2 * math.pi * i / segments
                points.append(c + ux * (radius * math.cos(a)) +
                              uy * (radius * math.sin(a)) + uz * z)
        faces = [tuple(reversed(range(segments))), tuple(range(segments, 2 * segments))]
        faces.extend((i, (i + 1) % segments, (i + 1) % segments + segments, i + segments)
                     for i in range(segments))
        return self.polyhedron(points, faces, mi)

    def beam(self, a, b, width=.08, mi=0, depth=None):
        a, b = Vector(a), Vector(b)
        uz = b - a
        length = uz.length
        if length < 1e-8:
            raise ValueError("Beam endpoints must differ")
        uz.normalize()
        ux = uz.cross(Vector((0, 1, 0)) if abs(uz.y) < .9 else Vector((1, 0, 0))).normalized()
        uy = uz.cross(ux)
        return self.box((a + b) / 2, (width, depth or width, length), mi, (ux, uy, uz))

    def ring(self, center, outer_radius, inner_radius, depth, mi=0, segments=16):
        """Closed horizontal annular rim, with no filled fan opening."""
        if not 0 < inner_radius < outer_radius or depth <= 0:
            raise ValueError("Invalid annular rim dimensions")
        x, y, z = center
        points = []
        for radius, height in ((outer_radius, -depth / 2), (outer_radius, depth / 2),
                               (inner_radius, -depth / 2), (inner_radius, depth / 2)):
            points.extend((x + radius * math.cos(i * 2 * math.pi / segments),
                           y + radius * math.sin(i * 2 * math.pi / segments), z + height)
                          for i in range(segments))
        faces = []
        for i in range(segments):
            j = (i + 1) % segments
            faces.extend(((i, j, j + segments, i + segments),
                          (i + 2 * segments, i + 3 * segments, j + 3 * segments, j + 2 * segments),
                          (i + segments, j + segments, j + 3 * segments, i + 3 * segments),
                          (i, i + 2 * segments, j + 2 * segments, j)))
        return self.polyhedron(points, faces, mi)

    def append(self, other):
        start = len(self.vertices)
        self.vertices.extend(other.vertices)
        self.faces.extend(tuple(start + i for i in face) for face in other.faces)
        self.material_indices.extend(other.material_indices)
        return self

    def object(self, name, collection, materials=None):
        materials = materials if materials is not None else self.materials
        materials = material_slots(materials) if isinstance(materials, dict) else list(materials)
        self.materials = materials
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        for mat in materials:
            mesh.materials.append(mat)
        for face, index in zip(mesh.polygons, self.material_indices):
            face.material_index = index
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        obj["PCG geometry role"] = "Independent closed attachment assembly"
        obj["PCG detail level"] = "D2 / metre scale / nominal 32 px per metre"
        for key, value in self.metadata.items():
            obj[key] = value
        if self.vertices:
            lo = [min(v[i] for v in self.vertices) for i in range(3)]
            hi = [max(v[i] for v in self.vertices) for i in range(3)]
            obj["PCG bounds min"] = lo
            obj["PCG bounds max"] = hi
            obj["PCG footprint"] = [hi[0] - lo[0], hi[1] - lo[1]]
            obj["PCG height"] = hi[2] - lo[2]
        return obj


def _door(m, x=0, y=1.12, bottom=.08, width=.9, height=2.0):
    m.box((x, y, bottom + height / 2), (width, .05, height), 5)
    for dx in (-width / 2 - .04, width / 2 + .04):
        m.box((x + dx, y + .02, bottom + height / 2), (.08, .07, height + .08), 3)
    m.box((x, y + .02, bottom + height + .04), (width + .16, .07, .08), 3)
    m.box((x + width * .33, y + .07, bottom + height * .48), (.04, .05, .16), 0)


def _gable_roof(m, width, depth, base, rise, thickness=.12, mi=2):
    """Two closed sloping slabs meeting at the ridge; supports are separate."""
    half = width / 2
    for sign in (-1, 1):
        a = Vector((sign * half, 0, base))
        b = Vector((0, 0, base + rise))
        ux = (b - a).normalized()
        uy = Vector((0, 1 if sign < 0 else -1, 0))
        uz = ux.cross(uy)
        m.box((a + b) / 2, ((b - a).length, depth, thickness), mi, (ux, uy, uz))


def create_detail_assets(collection, materials):
    """Return sealed source objects; caller controls visibility/instancing.

    HVAC: 2×1.5×1.1m; Mast: ~1.2×1.2×5m; Chimney: ~.9×.72×2m;
    AccessHut: 2×2×2.5m; Canopy: 1.8×1.2×2.5m;
    Porch: 2.8×2×3.5m; AC: 1.05×.48×.9m.  Exact bounds are recorded.
    """
    slots = material_slots(materials)
    result = {}

    m = MeshBuilder()
    for x in (-.78, .78):
        m.box((x, 0, .12), (.16, 1.5, .24), 0)
    m.box((0, 0, .74), (2.4, 1.7, 1.0), 1)
    m.box((0, -.86, .78), (2.18, .025, .72), 7)
    for i in range(5):
        m.box((0, -.88, .48 + i * .14), (2.2, .04, .055), 0)
    for x in (-.6, .6):
        m.cylinder((x, 0, 1.27), .51, .055, 7, 16)
        m.ring((x, 0, 1.39), .54, .46, .18, 0)
        m.cylinder((x, 0, 1.40), .11, .07, 0, 12)
        for i in range(4):
            a = math.radians(25 + i * 90)
            u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            m.box((x + u.x * .26, u.y * .26, 1.40), (.37, .15, .035), 0,
                  (u, v, Vector((0, 0, 1))))
    m.metadata.update({"PCG host": "Flat roof", "PCG clearance": [.3, .3, .3],
                       "PCG catalog": "C02 HVAC / visible twin fans with supports"})
    result["HVAC"] = m.object("PCG_Detail_HVAC", collection, slots)

    m = MeshBuilder().box((0, 0, .12), (1.15, 1.15, .24), 0)
    m.cylinder((0, 0, 2.55), .065, 4.9, 0, 12)
    m.box((.54, .4, .72), (.58, .48, 1.15), 1)
    for i in range(3):
        a = i * 2 * math.pi / 3
        radial = Vector((math.cos(a), math.sin(a), 0))
        tangent = Vector((-math.sin(a), math.cos(a), 0))
        m.beam((0, 0, 3.7), (radial.x * .45, radial.y * .45, 3.7), .07, 0)
        m.box((radial.x * .48, radial.y * .48, 3.65), (.32, .16, 1.65), 1,
              (tangent, -radial, Vector((0, 0, 1))))
        m.beam((radial.x * .45, radial.y * .45, .25), (0, 0, 1.35), .07, 0)
    m.metadata.update({"PCG host": "Flat roof", "PCG clearance": [.4, .4, .6],
                       "PCG catalog": "C01 communication mast / three panels / cabinet"})
    result["Mast"] = m.object("PCG_Detail_Mast", collection, slots)

    m = MeshBuilder().box((0, 0, .10), (.9, .72, .2), 3)
    m.box((0, 0, .8), (.65, .5, 1.45), 4)
    m.box((0, 0, 1.52), (.78, .61, .12), 3)
    for x in (-.19, .19):
        m.cylinder((x, 0, 1.74), .12, .38, 4, 10)
        m.cylinder((x, 0, 1.94), .15, .06, 3, 10)
        m.cylinder((x, 0, 1.975), .085, .015, 7, 10)
    m.metadata.update({"PCG host": "British pitched roof / ridge or high slope",
                       "PCG clearance": [.2, .2, .3], "PCG catalog": "BR01 paired chimney pots"})
    result["Chimney"] = m.object("PCG_Detail_Chimney", collection, slots)

    m = MeshBuilder().box((0, 0, 1.23), (2.4, 2.2, 2.46), 4)
    m.box((0, 0, 2.53), (2.6, 2.4, .14), 2)
    _door(m)
    m.box((0, 1.28, .04), (1.18, .36, .08), 3)
    m.metadata.update({"PCG host": "Flat roof / reserved circulation zone",
                       "PCG front": [0, 1, 0], "PCG door bottom": .08,
                       "PCG clearance": [.3, 1.0, .2], "PCG catalog": "C04 sealed roof access hut"})
    result["AccessHut"] = m.object("PCG_Detail_AccessHut", collection, slots)

    m = MeshBuilder()
    for x in (-1.16, 1.16):
        m.box((x, .68, 1.3), (.09, .09, 2.6), 0)
        m.box((x, .68, .055), (.22, .22, .11), 3)
        m.beam((x, .68, 2.18), (x, .2, 2.62), .07, 0)
    m.box((0, 0, 2.67), (2.8, 1.8, .14), 2)
    m.box((0, .87, 2.60), (2.8, .08, .15), 3)
    for i in range(3):
        step_height = .3 - i * .1
        m.box((0, .75 + i * .23, step_height / 2), (2.45, .32, step_height), 3)
    m.metadata.update({"PCG host": "Ground entrance / rear canopy edge aligns facade",
                       "PCG front": [0, 1, 0], "PCG catalog": "C12 contemporary canopy and entrance steps"})
    result["Canopy"] = m.object("PCG_Detail_Canopy", collection, slots)

    m = MeshBuilder()
    for x in (-1.12, 1.12):
        m.box((x, .65, 1.27), (.13, .13, 2.54), 6)
        m.box((x, .65, .08), (.25, .25, .16), 3)
        m.beam((x, .65, 2.02), (x * .62, .65, 2.51), .09, 6)
    m.box((0, .65, 2.52), (2.5, .13, .18), 6)
    _gable_roof(m, 2.8, 2.0, 2.58, .74)
    m.box((0, .16, .085), (2.6, 1.35, .17), 3)
    m.box((0, 1.01, .04), (2.15, .4, .08), 3)
    m.metadata.update({"PCG host": "House entrance / rear porch edge aligns facade",
                       "PCG front": [0, 1, 0], "PCG catalog": "C12 gabled porch with knee braces"})
    result["Porch"] = m.object("PCG_Detail_Porch", collection, slots)

    m = MeshBuilder().box((0, 0, .47), (1.05, .45, .72), 1)
    m.cylinder((.12, .24, .48), .25, .035, 7, 16, axis=(0, 1, 0))
    for x in (-.32, .32):
        m.box((x, 0, .06), (.1, .48, .12), 0)
    for i in range(5):
        m.box((-.35, .25, .24 + i * .10), (.21, .04, .035), 0)
    m.metadata.update({"PCG host": "Service balcony / roof / supported wall bracket",
                       "PCG clearance": [.2, .5, .2], "PCG catalog": "C11 domestic AC with visible fan grille"})
    result["AC"] = m.object("PCG_Detail_AC", collection, slots)

    # Eight nominal 0.20m risers.  Local origin is the lower-flight toe;
    # +Y is the ascent direction.  GN supplies landings and floor-level guards.
    m = MeshBuilder()
    for i in range(8):
        m.box((0, (i + .5) * .28, (i + 1) * .2 - .045), (1.04, .292, .09), 3)
    for x in (-.46, .46):
        m.beam((x, 0, .02), (x, 2.24, 1.45), .10, 0)
        railing(m, (x, 0, .10), (x, 2.24, 1.60), height=1.05, width=.07)
    m.metadata.update({"PCG host": "C08 switchback stairs / flight only",
                       "PCG stair steps": 8, "PCG stair rise": .2,
                       "PCG stair tread": .28, "PCG flight run": 2.24,
                       "PCG flight rise": 1.6, "PCG front": [0, 1, 0],
                       "PCG catalog": "C08 closed eight-step flight / stringers / guard rails"})
    result["StairFlight"] = m.object("PCG_Detail_StairFlight", collection, slots)

    def resize(obj, target=None, reverse_front=False):
        bounds = ([min(v.co[i] for v in obj.data.vertices) for i in range(3)],
                  [max(v.co[i] for v in obj.data.vertices) for i in range(3)])
        lo, hi = bounds
        scale = [target[i] / (hi[i] - lo[i]) for i in range(3)] if target else [1, 1, 1]
        center = [(lo[i] + hi[i]) / 2 for i in range(2)]
        for v in obj.data.vertices:
            for i in range(3):
                v.co[i] = (v.co[i] - (center[i] if i < 2 else lo[i])) * scale[i]
            if reverse_front:
                v.co.x *= -1
                v.co.y *= -1
        obj.data.update()
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        obj["PCG bounds min"], obj["PCG bounds max"] = lo, hi
        obj["PCG footprint"] = [hi[0] - lo[0], hi[1] - lo[1]]
        obj["PCG height"] = hi[2] - lo[2]
        if reverse_front:
            obj["PCG front"] = [0, -1, 0]

    resize(result["HVAC"], (2.0, 1.5, 1.1))
    resize(result["Mast"], (1.2, 1.2, 5.0))
    resize(result["AccessHut"], (2.0, 2.0, 2.5), True)
    resize(result["Canopy"], (1.8, 1.2, 2.5), True)
    resize(result["Porch"], reverse_front=True)
    resize(result["AC"], reverse_front=True)
    return result


def railing(builder, a, b, height=1.05, spacing=.85, width=.07, mi=0,
            midrail=True, base_z=None):
    """Posts and rails following the endpoints' height, for paths or stairs."""
    a, b = Vector(a), Vector(b)
    length = (b - a).length
    count = max(1, math.ceil(length / spacing))
    for i in range(count + 1):
        p = a.lerp(b, i / count)
        low = Vector((p.x, p.y, base_z)) if base_z is not None else p
        builder.beam(low, p + Vector((0, 0, height)), width, mi)
    builder.beam(a + Vector((0, 0, height)), b + Vector((0, 0, height)), width, mi)
    if midrail:
        builder.beam(a + Vector((0, 0, height * .52)),
                     b + Vector((0, 0, height * .52)), width * .8, mi)
    return builder


def balcony_assembly(width=3.0, projection=1.25, height=0.0, x=0.0, y=0.0):
    """Local +Y projection, rear edge y=0, slab top at supplied height."""
    m = MeshBuilder().box((x, y + projection / 2, height - .075),
                         (width, projection, .15), 3)
    lo, hi = x - width / 2, x + width / 2
    railing(m, (lo, y, height), (lo, y + projection, height))
    railing(m, (hi, y, height), (hi, y + projection, height))
    railing(m, (lo, y + projection, height), (hi, y + projection, height))
    m.metadata["PCG catalog"] = "C09 supported balcony slab with three guarded edges"
    return m


def stair_assembly(width, depth, floors, floor_height, materials=None,
                   collection=None, name="PCG_ExteriorStair"):
    """Complete switchback stair at the +X side of a centred building.

    Roof is reached at z=floors*floor_height.  Full-level landings have their
    front strip against the wall; caller must replace the wall with matching
    access-door patches at metadata door centres.  No doors are painted over
    existing opaque wall faces here.  `depth` is retained for footprint capacity
    checks, not used to distort comfortable stair proportions.
    """
    floors = int(floors)
    if floors < 1 or floor_height < 2.0 or width <= 0 or depth <= 0:
        raise ValueError("Stair requires positive building size and floor height >=2m")
    steps = max(5, math.ceil(floor_height / (2 * .20)))
    rise = floor_height / (2 * steps)
    if not .16 <= rise <= .22:
        raise ValueError("Unsupported rise; expected .16-.22m")
    tread, flight_width, landing = .28, 1.04, .95
    run = steps * tread
    wall_x = width / 2
    x0 = wall_x + .16
    centers = (x0 + flight_width / 2, x0 + 1.5 * flight_width + .14)
    xhi = x0 + flight_width * 2 + .14
    front, back = -run / 2, run / 2
    door_y = front - landing / 2
    m = MeshBuilder()
    # All levels, including the ground toe, reach the facade and have guards.
    for level in range(floors + 1):
        z = level * floor_height
        m.box(((wall_x + xhi) / 2, door_y, z - .08),
              (xhi - wall_x, landing, .16), 3)
        railing(m, (wall_x + .12, front - landing + .06, z),
                (xhi - .05, front - landing + .06, z))
        railing(m, (xhi - .05, front - landing + .06, z),
                (xhi - .05, front - .04, z))
        # Side columns carry each landing back to its predecessor/ground.
        if level:
            for x in (wall_x + .18, xhi - .12):
                m.beam((x, door_y, (level - 1) * floor_height),
                       (x, door_y, z - .08), .10, 0)
    for level in range(floors):
        base = level * floor_height
        mid = base + floor_height / 2
        m.box(((x0 + xhi) / 2, back + landing / 2, mid - .08),
              (xhi - x0, landing, .16), 3)
        railing(m, (x0 + .05, back + landing - .05, mid),
                (xhi - .05, back + landing - .05, mid))
        for x in (x0 + .12, xhi - .12):
            m.beam((x, back + landing / 2, base),
                   (x, back + landing / 2, mid - .08), .10, 0)
            railing(m, (x, back + .03, mid), (x, back + landing - .05, mid))
        for flight, x in enumerate(centers):
            direction = 1 if flight == 0 else -1
            start_y = front if flight == 0 else back
            start_z = base if flight == 0 else mid
            for i in range(steps):
                y = start_y + direction * (i + .5) * tread
                ztop = start_z + (i + 1) * rise
                m.box((x, y, ztop - .045), (flight_width, tread + .012, .09), 3)
            for edge in (-1, 1):
                bx = x + edge * (flight_width / 2 - .05)
                a = (bx, start_y, start_z + rise / 2)
                b = (bx, start_y + direction * run, start_z + floor_height / 2)
                m.beam((bx, a[1], a[2] - .15), (bx, b[1], b[2] - .15), .10, 0)
                railing(m, a, b, spacing=.82, width=.07)
    m.metadata.update({"PCG catalog": "C08 complete exterior switchback stair assembly",
                       "PCG host": "+X facade / reserved full-height circulation zone",
                       "PCG stair rise": rise, "PCG stair tread": tread,
                       "PCG stair floor height": floor_height,
                       "PCG stair floors": floors,
                       "PCG required facade depth": run + 2 * landing,
                       "PCG footprint fits facade": bool(depth >= run + 2 * landing),
                       "PCG door centres": [(wall_x, door_y, i * floor_height + 1.0)
                                            for i in range(1, floors)],
                       "PCG roof arrival": [wall_x, door_y, floors * floor_height],
                       "PCG ground connection": [wall_x, door_y, 0.0]})
    if collection is not None:
        return m.object(name, collection, material_slots(materials))
    return m
