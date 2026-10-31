"""Original Shanghai WFC exterior feature study, with a real through crown portal.

The KPF / IMA sources describe a square prism carved by opposing arcs.  This
study uses a clipped diamond loft: broad elevation remains nearly constant
while opposing cuts reduce its depth to a blade crown.  Estimated dimensions
and simplified hidden faces are explicit in metadata.  No external geometry,
interior rooms, floor plates, save calls or operators that alter a user's scene.
"""

import json
import math

import bpy
import bmesh
from mathutils import Vector

from building_detail_assets import MeshBuilder


PROTOTYPE_ID = "EA_SHANGHAI_WFC_TOWER"
MATERIAL_KEYS = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base")
HEIGHT = 492.0
HALF_DIAGONAL = 41.0
PORTAL_BOTTOM = 445.0
PORTAL_TOP = 478.0


def depth(z):
    """Study approximation of opposing arc cuts, not a surveyed curve."""
    return 40.0 - 37.0 * (z / HEIGHT) ** 2


def portal_halfwidth(z):
    return 23.0 + 7.0 * (z - PORTAL_BOTTOM) / (PORTAL_TOP - PORTAL_BOTTOM)


def _ring(z):
    d = depth(z)
    w = HALF_DIAGONAL - d
    # Extra ring vertices coincide with real aperture edges at aperture levels.
    h = min(w * .68, 23.0) if z < PORTAL_BOTTOM else (
        portal_halfwidth(z) if z <= PORTAL_TOP else 30.0)
    return [(-HALF_DIAGONAL, 0., z), (-w, -d, z), (-h, -d, z),
            (h, -d, z), (w, -d, z), (HALF_DIAGONAL, 0., z),
            (w, d, z), (h, d, z), (-h, d, z), (-w, d, z)]


def _closed(builder, name, collection, slots):
    obj = builder.object(name, collection, slots)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def _shell(collection, slots):
    # Each loft ring is shared by adjacent exterior panels.  No internal caps.
    zs = sorted({0., HEIGHT, PORTAL_BOTTOM, PORTAL_TOP,
                 *(min(HEIGHT, n * 4.75) for n in range(1, 105))})
    verts = [p for z in zs for p in _ring(z)]
    faces = [tuple(reversed(range(10)))]
    materials = [7]
    for i, (lo, hi) in enumerate(zip(zs, zs[1:])):
        aperture = PORTAL_BOTTOM <= lo and hi <= PORTAL_TOP
        for edge in range(10):
            if aperture and edge in (2, 7):
                continue
            faces.append((i * 10 + edge, i * 10 + (edge + 1) % 10,
                          (i + 1) * 10 + (edge + 1) % 10, (i + 1) * 10 + edge))
            materials.append(5 if lo < PORTAL_TOP else 4)
        if aperture:
            # Left/right reveal surfaces join front to back, producing genus 1.
            faces.extend([(i * 10 + 2, (i + 1) * 10 + 2,
                           (i + 1) * 10 + 8, i * 10 + 8),
                          (i * 10 + 3, i * 10 + 7,
                           (i + 1) * 10 + 7, (i + 1) * 10 + 3)])
            materials.extend((4, 4))
    for z, reverse in ((PORTAL_BOTTOM, False), (PORTAL_TOP, True)):
        j = zs.index(z) * 10
        f = (j + 2, j + 3, j + 7, j + 8)
        faces.append(tuple(reversed(f)) if reverse else f)
        materials.append(4)
    faces.append(tuple((len(zs) - 1) * 10 + i for i in range(10)))
    materials.append(1)
    m = MeshBuilder()
    m.polyhedron(verts, faces)
    m.material_indices = materials
    return _closed(m, "EA_SWFC_ArcCutShell", collection, slots)


def build(collection, materials, origin=(0, 0, 0)):
    slots = [materials[key] for key in MATERIAL_KEYS]
    root = bpy.data.objects.new("EA_SWFC_ReferenceRoot", None)
    collection.objects.link(root)
    root.location = origin
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 8
    root["prototype_id"] = PROTOTYPE_ID
    objects = []

    def register(obj, part, role="attachment", contact="Closed exterior overlay supported by main envelope"):
        obj.parent = root
        obj["prototype_id"] = PROTOTYPE_ID
        obj["ref_part"] = part
        obj["geometry_role"] = role
        obj["reference_contact_note"] = contact
        objects.append(obj)
        return obj

    def out(builder, name, part, contact=None):
        return register(_closed(builder, name, collection, slots), part,
                        contact=contact or "Closed exterior overlay supported by main envelope")

    register(_shell(collection, slots),
             "Square-to-blade envelope with opposing arc cuts and true trapezoidal sky portal",
             "shell", "One connected closed genus-1 boundary; no internal floors; aperture open through Y")

    # Architectural curtain rhythm, independent closed narrow beams.  It is
    # not a floor-stack implementation and never closes the crown aperture.
    bands = MeshBuilder()
    for n in range(2, 103):
        z = n * 4.75
        if z >= HEIGHT:
            continue
        ring = _ring(z)
        for i in range(10):
            if PORTAL_BOTTOM < z < PORTAL_TOP and i in (2, 7):
                continue
            a, b = Vector(ring[i]), Vector(ring[(i + 1) % 10])
            # Outward displacement is small enough for positive shell contact.
            normal = Vector((b.y - a.y, -(b.x - a.x), 0)).normalized()
            bands.beam(a + normal * .045, b + normal * .045, .25, 4, .16)
    out(bands, "EA_SWFC_CurtainFloorBands", "Dense horizontal curtain-wall transoms, clipped at sky portal")

    mullions = MeshBuilder()
    for x in range(-36, 37, 3):
        # Broad flattened facade appears progressively out of the square prism.
        start = HEIGHT * math.sqrt(max(0., (abs(x) + .24 - 1.) / 37.))
        start = max(9.5, start)
        levels = {start, HEIGHT, PORTAL_BOTTOM, PORTAL_TOP,
                  *(z for z in (n * 9.5 for n in range(1, 53)) if z > start)}
        if 23 < abs(x) < 30:
            levels.add(PORTAL_BOTTOM + (abs(x) - 23) * 33 / 7)
        levels = sorted(z for z in levels if start <= z <= HEIGHT)
        for lo, hi in zip(levels, levels[1:]):
            mid = (lo + hi) / 2
            if PORTAL_BOTTOM <= mid <= PORTAL_TOP and abs(x) < portal_halfwidth(mid) + .10:
                continue
            for side in (-1, 1):
                mullions.beam((x, side * (depth(lo) + .025), lo),
                              (x, side * (depth(hi) + .025), hi), .12, 4, .11)
    # The four diagonal faces keep their own regular planar mullions.  Their
    # upper tips end where the arc-cut front/back facades meet them.
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            for d in range(3, 40, 3):
                top = HEIGHT * math.sqrt((40. - d) / 37.)
                if top <= 9.5:
                    continue
                x, y = sign_x * (HALF_DIAGONAL - d), sign_y * d
                outward = Vector((sign_x, sign_y, 0)).normalized() * .025
                mullions.beam(Vector((x, y, 9.5)) + outward,
                              Vector((x, y, top)) + outward, .12, 4, .11)
    out(mullions, "EA_SWFC_CurtainMullions", "Vertical steel curtain mullions ending at the arc cuts and portal")

    edges = MeshBuilder()
    for sign in (-1, 1):
        edges.beam((sign * HALF_DIAGONAL, 0, .4),
                   (sign * HALF_DIAGONAL, 0, HEIGHT), .32, 2, .32)
        for side in (-1, 1):
            levels = [n * 9.84 for n in range(51)]
            for lo, hi in zip(levels, levels[1:]):
                edges.beam((sign * (HALF_DIAGONAL - depth(lo)), side * depth(lo), lo),
                           (sign * (HALF_DIAGONAL - depth(hi)), side * depth(hi), hi),
                           .32, 2, .32)
    out(edges, "EA_SWFC_ArcSeams", "Continuous silver outer edges and opposing arc-cut seams")

    crown = MeshBuilder()
    for side in (-1, 1):
        for z in (PORTAL_BOTTOM, PORTAL_TOP):
            h = portal_halfwidth(z)
            crown.beam((-h, side * depth(z), z), (h, side * depth(z), z), .75, 2, .45)
        for sign in (-1, 1):
            crown.beam((sign * 23., side * depth(PORTAL_BOTTOM), PORTAL_BOTTOM),
                       (sign * 30., side * depth(PORTAL_TOP), PORTAL_TOP), .60, 2, .45)
        w = HALF_DIAGONAL - depth(HEIGHT)
        crown.beam((-w, side * depth(HEIGHT), HEIGHT), (w, side * depth(HEIGHT), HEIGHT), .40, 2, .45)
        for z in (481., 484.5, 488.):
            w = HALF_DIAGONAL - depth(z)
            crown.beam((-w, side * depth(z), z), (w, side * depth(z), z), .18, 2, .20)
    out(crown, "EA_SWFC_SkyPortalCrown", "Trapezoidal portal perimeter and upper observation bridge cladding")

    podium = MeshBuilder()
    podium.box((55., 6., 7.), (38., 68., 14.), 5)
    podium.box((56., 10., 16.), (32., 55., 4.), 5)
    podium.box((55., 14., 20.), (28., 43., 4.), 5)
    podium.box((-51., 9., 6.), (24., 58., 12.), 5)
    out(podium, "EA_SWFC_Podium", "Simplified asymmetric low glass podium wings",
        "Estimated source-informed podium masses; independent closed exterior volumes intersect ground and tower base")

    podium_trim = MeshBuilder()
    for x, y, sx, sy, top in ((55., 6., 38., 68., 14.), (56., 10., 32., 55., 18.),
                              (55., 14., 28., 43., 22.), (-51., 9., 24., 58., 12.)):
        podium_trim.box((x, y, top + .1), (sx + .35, sy + .35, .32), 2)
        for z in range(3, int(top), 3):
            for side in (-1, 1):
                podium_trim.box((x, y + side * sy / 2, z), (sx, .20, .17), 4)
                podium_trim.box((x + side * sx / 2, y, z), (.20, sy, .17), 4)
    # Rear service block / parapet and opaque louvers, deliberately discreet.
    podium_trim.box((55., 17., 24.), (12., 17., 4.), 4)
    for z in (22.9, 23.6, 24.3, 25.):
        podium_trim.box((55., 8.45, z), (11.2, .22, .18), 2)
    out(podium_trim, "EA_SWFC_PodiumTrim", "Podium roof lines, curtain bands and small service penthouse")

    entrance = MeshBuilder()
    # Main canopy touches a diagonal base face; dimensions and handedness are
    # compositional estimates, not a measured account of every SWFC entrance.
    tangent = Vector((1, -1, 0)).normalized()
    inward = Vector((1, 1, 0)).normalized()
    basis = (tangent, inward, Vector((0, 0, 1)))
    center = Vector((-20.5, -20.5, 0))
    entrance.box(center + Vector((0, 0, 5.8)) - inward * 4., (15., 8.3, .60), 2, basis)
    for u in (-6.5, 6.5):
        entrance.box(center + tangent * u - inward * 7.6 + Vector((0, 0, 2.85)),
                     (.45, .45, 5.70), 4)
    entrance.box(center - inward * .10 + Vector((0, 0, 2.4)), (9.6, .28, 4.8), 6, basis)
    for u in (-4.8, -1.6, 1.6, 4.8):
        entrance.box(center + tangent * u - inward * .31 + Vector((0, 0, 2.4)),
                     (.18, .20, 4.9), 2, basis)
    entrance.box(center - inward * 4.3 + Vector((0, 0, .17)), (16., 9.3, .34), 7, basis)
    out(entrance, "EA_SWFC_Entrance", "Diagonal-facade entrance canopy, columns and sealed door panels")

    base = MeshBuilder()
    base.box((0, 1, -.45), (159., 114., .9), 7)
    out(base, "EA_SWFC_Plaza", "Simple plaza platform supporting original exterior study",
        "Independent closed ground slab; plaza design is inferred")

    metadata = {
        "prototype_id": PROTOTYPE_ID,
        "label": "Shanghai / contemporary supertall curtain-wall and sky-portal study",
        "region": "EA-CN", "era": "Contemporary, completed 2008",
        "geometry_origin": "Original scripted exterior study; no third-party mesh imported",
        "dimensions_m": {"height": HEIGHT, "base_diagonal": 82.,
                         "base_depth": 80., "crown_depth": 6., "curtain_band_pitch": 4.75,
                         "portal_bottom_z": PORTAL_BOTTOM, "portal_top_z": PORTAL_TOP,
                         "portal_bottom_width": 46., "portal_top_width": 60.},
        "dimension_evidence": "492 m height supported by IMA; every other dimension and arc profile estimated from source photographs/drawing; not a measured replica",
        "sources": ["https://www.kpf.com/project/shanghai-world-financial-center",
                    "https://www.imae.co.jp/en/works/shanghai-world-financial-center"],
        "characteristics": ["square prism carved by opposing arcs", "nearly constant broad elevation and strongly narrowing depth",
                            "blade crown with real upward-widening trapezoidal through aperture",
                            "dense horizontal curtain rhythm and silver arc seams",
                            "asymmetric low glass podium", "diagonal base entrance"],
        "scope": "Exterior feature study; no interiors or floor plates; no PCG recipe replacement",
        "inferred_parts": ["Simplified podium extents / terracing", "Rear service penthouse", "Entrance dimensions / handedness", "Plaza footprint"],
        "future_rules": ["Derive tower envelope from base prism and opposing height-dependent cuts",
                         "Keep aperture as true hole with reveals, then clip facade rhythm against it",
                         "Separate crown bridge, portal frame, envelope and curtain grid semantics",
                         "Place low podium and entry relative to tower ground footprint, preserving tower silhouette"],
        "opening_axis": "Y", "broad_front_axis": "-Y", "shell_genus": 1,
    }
    root["reference_metadata_json"] = json.dumps(metadata, ensure_ascii=False)
    return {"root": root, "objects": objects, "metadata": metadata}
