"""Extract usable local architectural parts from the six accepted studies.

Library Append reads the original .blend without opening or saving it. Selected
connected primitives are copied into new metre-scale meshes, then the temporary
source datablocks are removed. Coupled/repeating pieces that cannot be isolated
cleanly are reconstructed from the accepted prototype's construction function.
No scene load, save, rendering, or GUI operations occur in extract_parts().
"""

import hashlib
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

from building_detail_assets import MeshBuilder, create_detail_assets
import reference_br_tower
import reference_ea_tower


SCHEMA_VERSION = 1
MATERIAL_ROLES = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base", "secondarywall")
PROTOTYPES = {
    "BR_VICTORIAN_TERRACE": "Reference_BR_Terrace",
    "BR_COTSWOLD_COTTAGE": "Reference_BR_Cottage",
    "EA_KYOTO_MACHIYA": "Reference_EA_Machiya",
    "EA_JP_SUBURBAN": "Reference_EA_Suburban",
    "BR_CENTRE_POINT_TOWER": "Reference_BR_Tower",
    "EA_SHANGHAI_WFC_TOWER": "Reference_EA_Tower",
}
ASSET_KEYS = (
    "BR_SashWindow", "BR_CantedBayFrame", "BR_StoneCasement", "BR_StoneHoodmould",
    "BR_TerraceChimney", "BR_CottageChimney", "BR_PanelEntrance", "BR_CottageEntrance",
    "EA_MachiyaLattice", "EA_MushikoWindow", "EA_SlidingWindow", "EA_LatticeEntrance",
    "EA_SlidingEntrance", "EA_GenkanPorch", "EA_Balcony", "EA_StreetCanopy",
    "EA_SmokeVent", "BR_ConcreteFoldedFrame", "BR_WaistedPilotis", "BR_BriseSoleilRib",
    "BR_ZigzagCornice", "EA_CurtainMullion", "EA_CurtainTransom", "EA_PortalCrownBand",
    "Common_Parapet", "Common_Gutter", "Common_RoofRidge", "Common_RoofHVAC",
    "Common_RoofMast", "BR_SashWallPatch", "EA_CurtainWallPatch",
)


def _components(obj):
    """Vertex-connected components preserve complete closed source primitives."""
    mesh = obj.data
    neighbours = [[] for _ in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbours[a].append(b)
        neighbours[b].append(a)
    face_ids = [[] for _ in mesh.vertices]
    for face in mesh.polygons:
        for v in face.vertices:
            face_ids[v].append(face.index)
    unseen = set(range(len(mesh.vertices)))
    out = []
    while unseen:
        start = min(unseen)
        stack, indices = [start], set()
        while stack:
            v = stack.pop()
            if v not in unseen:
                continue
            unseen.remove(v)
            indices.add(v)
            stack.extend(neighbours[v])
        points = [mesh.vertices[i].co for i in indices]
        lo = [min(p[k] for p in points) for k in range(3)]
        hi = [max(p[k] for p in points) for k in range(3)]
        out.append({"vertices": sorted(indices),
                    "faces": sorted({f for v in indices for f in face_ids[v]}),
                    "lo": lo, "hi": hi,
                    "center": [(a + b) / 2 for a, b in zip(lo, hi)]})
    return out


def _copy_selected(obj, predicate, builder, shift=(0, 0, 0), scale=(1, 1, 1), cache=None):
    if cache is not None and obj.name not in cache:
        cache[obj.name] = _components(obj)
    comps = cache[obj.name] if cache is not None else _components(obj)
    selected = [c for c in comps if predicate(c)]
    if not selected:
        raise ValueError("No source components selected from " + obj.name)
    for comp in selected:
        offset = len(builder.vertices)
        remap = {old: offset + i for i, old in enumerate(comp["vertices"])}
        builder.vertices.extend(tuple((obj.data.vertices[i].co[k] - shift[k]) * scale[k]
                                      for k in range(3)) for i in comp["vertices"])
        for fi in comp["faces"]:
            face = obj.data.polygons[fi]
            builder.faces.append(tuple(remap[i] for i in face.vertices))
            builder.material_indices.append(face.material_index)
    return {"object": obj.name, "semantic_part": obj.get("ref_part", ""),
            "components": len(selected), "operation": "copy complete connected source primitives",
            "source_origin": list(shift), "source_scale": list(scale)}


def _region(x=None, y=None, z=None, extra=None):
    intervals = (x, y, z)
    return lambda c: all(bounds is None or bounds[0] <= c["center"][i] <= bounds[1]
                         for i, bounds in enumerate(intervals)) and (extra(c) if extra else True)


def _finish_mesh(builder, name, collection, materials, weld=False):
    obj = builder.object(name, collection, list(materials))
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if weld:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def topology_record(obj):
    """Mechanical quality, distinct from collision or historical accuracy."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    components = []
    unseen = set(bm.verts)
    while unseen:
        stack, verts = [next(iter(unseen))], set()
        while stack:
            v = stack.pop()
            if v not in unseen:
                continue
            unseen.remove(v)
            verts.add(v)
            stack.extend(e.other_vert(v) for e in v.link_edges)
        faces = {f for v in verts for f in v.link_faces}
        volume = 0.
        for face in faces:
            points = [v.co for v in face.verts]
            for i in range(1, len(points) - 1):
                volume += points[0].dot(points[i].cross(points[i + 1])) / 6
        components.append({"vertices": len(verts), "faces": len(faces), "signed_volume": volume,
                           "boundary_edges": sum(e.is_boundary for v in verts for e in v.link_edges) // 2})
    result = {"vertices": len(bm.verts), "faces": len(bm.faces),
              "boundary_edges": sum(e.is_boundary for e in bm.edges),
              "nonmanifold_edges": sum(not e.is_manifold for e in bm.edges),
              "degenerate_faces": sum(f.calc_area() < 1e-10 for f in bm.faces),
              "loose_vertices": sum(not v.link_faces for v in bm.verts),
              "finite": all(math.isfinite(n) for v in bm.verts for n in v.co),
              "components": components}
    bm.free()
    return result


def _window_cap(builder, width, height, depth=.17, material=5):
    builder.box((0, depth, height / 2), (width, .025, height), material)


def _open_wall_patch(width, height, opening_width, opening_height, bottom, depth=.17):
    """Only the outside host boundary is open; reveals and glazing seal opening."""
    m = MeshBuilder()
    xs = [-width / 2, -opening_width / 2, opening_width / 2, width / 2]
    zs = [0., bottom, bottom + opening_height, height]
    for i in range(3):
        for j in range(3):
            if i == j == 1:
                continue
            m.polyhedron([(xs[i], 0, zs[j]), (xs[i + 1], 0, zs[j]),
                          (xs[i + 1], 0, zs[j + 1]), (xs[i], 0, zs[j + 1])], [(0, 1, 2, 3)], 0)
    outline = [(-opening_width / 2, bottom), (opening_width / 2, bottom),
               (opening_width / 2, bottom + opening_height), (-opening_width / 2, bottom + opening_height)]
    for a, b in zip(outline, outline[1:] + outline[:1]):
        m.polyhedron([(a[0], 0, a[1]), (b[0], 0, b[1]),
                      (b[0], depth, b[1]), (a[0], depth, a[1])], [(0, 1, 2, 3)], 2)
    m.polyhedron([(x, depth, z) for x, z in outline], [(0, 1, 2, 3)], 5)
    return m


def extract_parts(reference_path, collection):
    """Return assets/catalog/anchors; caller owns hiding, staging, and file save.

    Assets have identity object transforms. X=facade tangent, Y=inward, Z=up.
    Facade origin is the centre of the opening's lower edge on host Y=0.
    Roof and support origins use base Z=0; nominal dimensions are explicitly
    separate from bounds (trim can extend past the nominal opening).
    """
    path = Path(reference_path).resolve()
    if not path.is_file() or path.suffix.lower() != ".blend":
        raise FileNotFoundError("Accepted reference .blend required: " + str(path))
    if not isinstance(collection, bpy.types.Collection):
        raise TypeError("Supply a destination bpy Collection")
    occupied = [k for k in ASSET_KEYS if "PCGR_Part_" + k in bpy.data.objects]
    if occupied:
        raise ValueError("Part extraction already exists; refusing duplicates: " + ", ".join(occupied))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    objects_before_append = set(bpy.data.objects)
    with bpy.data.libraries.load(str(path), link=False) as (available, appended):
        prefixes = ("BR_Terrace_", "BR_COTSWOLD_COTTAGE_", "EA_KYOTO_MACHIYA_",
                    "EA_JP_SUBURBAN_", "BR_CentrePoint_", "EA_SWFC_")
        appended.objects = [n for n in available.objects if n.startswith(prefixes)]
    # Parent roots can be indirect append dependencies and are not returned in
    # appended.objects. Track them too so the PCG file contains only new parts.
    temporary = sorted(set(bpy.data.objects) - objects_before_append, key=lambda o: o.name)
    sources = {o.name: o for o in temporary if o.type == "MESH"}
    cache, assets, catalog, anchors = {}, {}, {}, {}

    def source(name):
        obj = sources.get(name) or next((o for n, o in sources.items() if n.startswith(name + ".")), None)
        if obj is None:
            raise ValueError("Accepted source missing semantic object: " + name)
        return obj

    def slots(name):
        return list(source(name).data.materials)

    def copied(names, predicate, shift=(0, 0, 0), scale=(1, 1, 1)):
        m, provenance = MeshBuilder(), []
        for name in names:
            provenance.append(_copy_selected(source(name), predicate, m, shift, scale, cache))
        return m, provenance

    def register(key, builder, palette, prototype, family, host, nominal, provenance,
                 geometry="closed_attachment", dependencies=(), clearance=(.10, .20, .10),
                 contact=None, opening=None, profile=None, weld=False):
        obj = _finish_mesh(builder, "PCGR_Part_" + key, collection, palette, weld)
        lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
        roles = {str(i): MATERIAL_ROLES[i] for i in range(min(len(palette), len(MATERIAL_ROLES)))}
        used = sorted({p.material_index for p in obj.data.polygons})
        record = {"schema": SCHEMA_VERSION, "key": key, "object": obj.name,
                  "family": family, "sourceprototype": prototype,
                  "source_file": path.name, "source_sha256": sha, "provenance": provenance,
                  "measurement_basis": "accepted original feature study; estimated metre dimensions",
                  "profile": list(profile or [prototype]), "host_role": host,
                  "local_axes": {"X": "facade tangent / span", "Y": "inward", "Z": "up", "front": "-Y"},
                  "origin": "host plane Y=0 and nominal lower edge/base Z=0",
                  "nominal_dimensions": [float(n) for n in nominal],
                  "bounds_min": lo, "bounds_max": hi, "footprint": [hi[0] - lo[0], hi[1] - lo[1]],
                  "geometry_role": geometry, "opening_patch": opening,
                  "contact": contact or "closed component; back/support intersects or touches host; do not globally weld attachments",
                  "clearance": list(clearance), "dependencies": list(dependencies),
                  "exclusions": ["shared party wall" ] if host == "facade_opening" else [],
                  "material_roles": roles, "used_material_roles": [roles.get(str(i), "extra") for i in used],
                  "normalization": "identity object transform; metre mesh coordinates; trim may exceed nominal opening",
                  "parameterization_class": "unit_span" if key in ("Common_Gutter", "Common_RoofRidge", "EA_PortalCrownBand", "Common_Parapet") else "nominal_metre_module",
                  "topology": topology_record(obj)}
        origins = {
            "EA_CurtainTransom": "host plane Y=0; transom centre elevation Z=0 (half-section below datum)",
            "BR_StoneHoodmould": "window head on host Y=0, Z=0; hoodmould sits above nominal opening head",
            "EA_StreetCanopy": "street facade Y=0; front roof eave datum Z=0; timber braces extend below datum",
            "EA_Balcony": "host facade Y=0; access door bottom Z=0; platform and support brackets extend below datum",
            "BR_ConcreteFoldedFrame": "cell lower storey datum Z=0; V sill extends below datum; cell left mullion extends beyond nominal span",
        }
        record["origin"] = origins.get(key, record["origin"])
        top = record["topology"]
        if not top["finite"] or top["degenerate_faces"] or top["loose_vertices"]:
            raise ValueError("Invalid extracted geometry: " + key)
        if geometry == "closed_attachment":
            if top["nonmanifold_edges"] or any(c["signed_volume"] <= 1e-10 for c in top["components"]):
                raise ValueError("Closed attachment not closed/outward: " + key)
        elif geometry == "open_boundary_wallpatch":
            if top["nonmanifold_edges"] != top["boundary_edges"] or top["boundary_edges"] == 0:
                raise ValueError("Wallpatch must have only its intended boundary edges: " + key)
            boundary = []
            edge_use = {}
            for p in obj.data.polygons:
                vs = list(p.vertices)
                for a, b in zip(vs, vs[1:] + vs[:1]):
                    e = tuple(sorted((a, b)))
                    edge_use[e] = edge_use.get(e, 0) + 1
            for (a, b), count in edge_use.items():
                if count == 1:
                    boundary.append([list(obj.data.vertices[a].co), list(obj.data.vertices[b].co)])
            record["host_boundary_edges"] = boundary
        obj["pcg_part_key"] = key
        obj["pcg_part_schema"] = SCHEMA_VERSION
        obj["pcg_profile"] = json.dumps(record["profile"])
        obj["pcg_geometry_role"] = geometry
        obj["pcg_part_dimensions"] = json.dumps(record["nominal_dimensions"])
        obj["pcg_part_catalog_json"] = json.dumps(record, ensure_ascii=False)
        obj.asset_mark()
        obj.asset_data.description = family + " / " + prototype + " / metre-scale PCG part"
        for label in ("PCG", "building", family, prototype):
            obj.asset_data.tags.new(label)
        aset = []
        for suffix, xyz in (("Host", (0, 0, 0)), ("Top", (0, 0, nominal[2])),
                            ("SpanLeft", (-nominal[0] / 2, 0, 0)), ("SpanRight", (nominal[0] / 2, 0, 0))):
            a = bpy.data.objects.new(obj.name + "_Anchor_" + suffix, None)
            collection.objects.link(a)
            a.parent = obj
            a.location = xyz
            a.empty_display_type = "PLAIN_AXES"
            a.empty_display_size = .06
            a.hide_render = True
            a["pcg_anchor_role"] = suffix
            a["pcg_part_key"] = key
            aset.append(a)
        assets[key], catalog[key], anchors[key] = obj, record, aset
        return obj

    try:
        # Victorian sash: actual flat upper-storey module beside the first bay.
        terrace_slots = slots("BR_Terrace_SashAndSurrounds")
        m, prov = copied(["BR_Terrace_SashAndSurrounds"], _region(x=(-4.17, -2.64), y=(-4.9, -4.2), z=(3.73, 5.85)),
                         (-3.405, -4.5, 3.87))
        _window_cap(m, 1.17, 1.8)
        prov.append({"operation": "add sealed glazing cap at accepted .17m recess; no opaque backing"})
        register("BR_SashWindow", m, terrace_slots, "BR_VICTORIAN_TERRACE", "sash_window", "facade_opening",
                 (1.17, .17, 1.8), prov, opening={"width": 1.17, "height": 1.8, "recess": .17})
        m, prov = copied(["BR_Terrace_SashAndSurrounds"], _region(x=(-7.25, -4.15), y=(-5.8, -4.48), z=(.72, 2.85)),
                         (-5.70, -4.5, .88))
        register("BR_CantedBayFrame", m, terrace_slots, "BR_VICTORIAN_TERRACE", "canted_bay_frame", "integral_canted_bay_shell",
                 (2.84, .85, 1.8), prov, dependencies=("canted bay changes shell footprint",),
                 contact="Three facet frame assembly; host glazing/wells must follow three matching bay facets")
        m, prov = copied(["BR_Terrace_PartyWallChimneys"], _region(x=(-7.5, -6.7)), (-7.12, .13, 7.78))
        register("BR_TerraceChimney", m, slots("BR_Terrace_PartyWallChimneys"), "BR_VICTORIAN_TERRACE", "terracotta_chimney", "party_wall_roof_ridge",
                 (.77, 1.26, 2.032), prov, dependencies=("party-wall roof ridge contact",), clearance=(.2, .2, .3))
        m, prov = copied(["BR_Terrace_SashAndSurrounds"], _region(x=(-4.08, -2.72), y=(-4.9, -4.2), z=(.06, 3.25)),
                         (-3.405, -4.5, .24))
        m.box((0, .17, 1.18), (.95, .025, 2.36), 6)
        m.box((0, .17, 2.64), (.95, .025, .42), 5)
        register("BR_PanelEntrance", m, terrace_slots, "BR_VICTORIAN_TERRACE", "panel_entrance_and_overlight", "facade_opening",
                 (.95, .17, 2.85), prov + [{"operation": "reconstruct sealed door/overlight caps replacing shell opening"}],
                 dependencies=("offset entry beside canted bay",), clearance=(.15, 1.0, .1))

        stone_trim = "BR_COTSWOLD_COTTAGE_HeavyRevealsSillsAndHoodmoulds"
        stone_frame = "BR_COTSWOLD_COTTAGE_CasementFramesAndLeadedRhythm"
        stone_glass = "BR_COTSWOLD_COTTAGE_RecessedCasementGlassCaps"
        stone_slots = slots(stone_trim)
        m, prov = copied([stone_frame, stone_glass], _region(x=(-3.25, -1.75), y=(-3.05, -2.4), z=(.7, 2.6)), (-2.5, -2.75, .94))
        prov.append(_copy_selected(source(stone_trim), _region(x=(-3.25, -1.75), y=(-3.05, -2.4), z=(.7, 2.38)),
                                   m, (-2.5, -2.75, .94), cache=cache))
        register("BR_StoneCasement", m, stone_slots, "BR_COTSWOLD_COTTAGE", "small_stone_casement", "facade_opening",
                 (1.2, .20, 1.32), prov, opening={"width": 1.2, "height": 1.32, "recess": .20})
        m, prov = copied([stone_trim], _region(x=(-3.3, -1.7), y=(-3.05, -2.4), z=(2.38, 2.6)), (-2.5, -2.75, 2.26))
        register("BR_StoneHoodmould", m, stone_slots, "BR_COTSWOLD_COTTAGE", "stone_hoodmould", "window_head",
                 (1.62, .29, .30), prov, dependencies=("BR_StoneCasement",))
        m, prov = copied(["BR_COTSWOLD_COTTAGE_RidgeMountedStoneChimneys"], _region(x=(-4, -3)), (-3.4, 0, 5.5))
        register("BR_CottageChimney", m, stone_slots, "BR_COTSWOLD_COTTAGE", "stone_ridge_chimney", "pitched_roof_ridge",
                 (.91, .85, 1.9575), prov, dependencies=("ridge near low eave gable composition",))
        m, prov = copied(["BR_COTSWOLD_COTTAGE_OffsetPlankEntranceAndStep"], lambda c: True, (-.48, -2.75, 0))
        register("BR_CottageEntrance", m, stone_slots, "BR_COTSWOLD_COTTAGE", "plank_door_and_step", "facade_opening",
                 (1.35, .66, 2.36), prov, clearance=(.15, 1.0, .1))

        machiya_frames = "EA_KYOTO_MACHIYA_opening_frames"
        machiya_slots = slots(machiya_frames)
        for key, bounds, shift, dims, mi, family in (
            ("EA_MachiyaLattice", (-2.7, .7, .5, 2.5), (-1., -3.3, .61), (3.14, .22, 1.74), 5, "machiya_wood_lattice"),
            ("EA_MushikoWindow", (-2.5, -.36, 2.8, 4.2), (-1.43, -3.3, 3.03), (1.8, .19, .91), 5, "mushiko_plaster_window"),
            ("EA_LatticeEntrance", (.88, 2.5, .05, 2.6), (1.695, -3.3, .20), (1.31, .26, 2.15), 6, "machiya_lattice_entrance"),
        ):
            m, prov = copied([machiya_frames], _region(x=bounds[:2], y=(-3.8, -3.2), z=bounds[2:]), shift)
            _window_cap(m, dims[0], dims[2], dims[1], mi)
            register(key, m, machiya_slots, "EA_KYOTO_MACHIYA", family, "facade_opening", dims,
                     prov + [{"operation": "add sealed glass/door cap at accepted opening recess"}],
                     opening={"width": dims[0], "height": dims[2], "recess": dims[1]},
                     dependencies=("low upper storey" ,) if key == "EA_MushikoWindow" else ())
        m, prov = copied(["EA_KYOTO_MACHIYA_continuous_street_canopy"], lambda c: True, (0, -3.3, 2.70))
        register("EA_StreetCanopy", m, machiya_slots, "EA_KYOTO_MACHIYA", "continuous_machiya_street_eave", "street_facade_eave",
                 (6.42, 1.06, .49), prov, dependencies=("machiya low upper storey and eave height",),
                 contact="Back edge/support beams meet street facade; span follows complete frontage, never isolated window")
        m, prov = copied(["EA_KYOTO_MACHIYA_roof_smoke_vent"], lambda c: True, (0, -.10, 5.75))
        register("EA_SmokeVent", m, machiya_slots, "EA_KYOTO_MACHIYA", "machiya_smoke_vent", "pitched_roof_ridge",
                 (1.65, 1.04, .795), prov)

        jp_frames = "EA_JP_SUBURBAN_opening_frames"
        jp_slots = slots(jp_frames)
        for key, bounds, shift, dims in (
            ("EA_SlidingWindow", (-4.05, -1.20, .45, 2.79), (-2.625, -3.4, .56), (2.57, .17, 2.12)),
            ("EA_SlidingEntrance", (-4.05, -1.20, 3.3, 5.75), (-2.625, -3.4, 3.42), (2.57, .17, 2.22)),
        ):
            m, prov = copied([jp_frames], _region(x=bounds[:2], y=(-3.7, -3.25), z=bounds[2:]), shift)
            _window_cap(m, dims[0], dims[2], dims[1])
            register(key, m, jp_slots, "EA_JP_SUBURBAN", "aluminium_sliding_glass", "facade_opening", dims,
                     prov + [{"operation": "add sealed glazing cap replacing host window face"}],
                     opening={"width": dims[0], "height": dims[2], "recess": dims[1]},
                     dependencies=("EA_Balcony slab aligned with door bottom",) if key == "EA_SlidingEntrance" else ())
        m, prov = copied(["EA_JP_SUBURBAN_recessed_genkan_and_steps"], lambda c: True, (3.6, -2.15, 0))
        register("EA_GenkanPorch", m, jp_slots, "EA_JP_SUBURBAN", "genkan_steps_and_canopy", "ground_entrance",
                 (2.14, 2.15, 2.86), prov, dependencies=("sealed door on lower genkan wing",), clearance=(.15, 1.0, .15))
        m, prov = copied(["EA_JP_SUBURBAN_upper_balcony_with_matching_access_doors"], lambda c: True, (-1.02, -3.4, 3.42))
        register("EA_Balcony", m, jp_slots, "EA_JP_SUBURBAN", "privacy_balcony_platform_guard_brackets", "balcony_access_door",
                 (6.72, 1.58, 1.03), prov, dependencies=("EA_SlidingEntrance", "slab top equals access door bottom"),
                 clearance=(.15, .25, 2.0), contact="Origin at door bottom; slab extends below Z0; rear slab intersects exterior host, brackets touch facade")

        tower_slots = slots("BR_CentrePoint_PrecastLongFacades")
        m, panes = MeshBuilder(), MeshBuilder()
        reference_br_tower._frame_segment(m, panes, (-1.25, 0), (1.25, 0), 0, 3.25, .70)
        m.append(panes)
        register("BR_ConcreteFoldedFrame", m, tower_slots, "BR_CENTRE_POINT_TOWER", "folded_precast_facade_cell", "glass_tower_facade",
                 (2.5, .70, 3.25), [{"operation": "parametric reconstruction by accepted reference_br_tower._frame_segment",
                 "source_object": "BR_CentrePoint_PrecastLongFacades", "why": "coupled cell primitives intersect neighbours in aggregate source", "depth_m": .70}],
                 dependencies=("glass/spandrel exterior shell", "adjacent frame column and row pitch"),
                 contact="One pointed vertical and one V sill; neighbouring row/column supplies missing upper/right structural edges")
        m, prov = copied(["BR_CentrePoint_WaistedPilotis"], _region(x=(-16.0, -14.0), y=(-8, -6)), (-15, -7.15, .15))
        register("BR_WaistedPilotis", m, tower_slots, "BR_CENTRE_POINT_TOWER", "paired_waisted_pilotis", "tower_base_tier",
                 (2.50, 1.41, 6.45), prov, dependencies=("base support reaches tower facade start",), clearance=(.1, .1, .1))
        m, prov = copied(["BR_CentrePoint_BaseBriseSoleil"], _region(x=(-19.1, -18.9), y=(-9, -7)), (-19, -7.7585, 6.65))
        register("BR_BriseSoleilRib", m, tower_slots, "BR_CENTRE_POINT_TOWER", "facetted_brise_soleil_rib", "tower_base_facade",
                 (.36, .96, 2.32), prov, dependencies=("reserved base rib zone",))
        m = MeshBuilder()
        sections = []
        for x, dz in ((-1.25, .15), (0, 0.), (1.25, .15)):
            sections.append([(x, .58, dz), (x, -.60, dz), (x, -.60, .30 + dz), (x, .58, .30 + dz)])
        reference_br_tower._loft(m, sections, 0)
        register("BR_ZigzagCornice", m, tower_slots, "BR_CENTRE_POINT_TOWER", "zigzag_concrete_cornice", "tower_crown_edge",
                 (2.5, 1.18, .45), [{"operation": "reconstruct one accepted crown chevron segment", "source_object": "BR_CentrePoint_CrownGalleryCornice"}],
                 dependencies=("setback crown gallery", "tower perimeter tangent"))

        swfc_slots = slots("EA_SWFC_CurtainMullions")
        m = MeshBuilder().box((0, -.025, 2.375), (.12, .11, 4.75), 4)
        register("EA_CurtainMullion", m, swfc_slots, "EA_SHANGHAI_WFC_TOWER", "curtain_wall_vertical_mullion", "curved_tower_facade",
                 (.12, .11, 4.75), [{"operation": "straight unit reconstructed from accepted .12×.11m curtain beam section",
                 "source_object": "EA_SWFC_CurtainMullions", "why": "source beam slope depends on height; consumer must deform/align each segment"}],
                 dependencies=("follow local arc-cut shell tangent", "clip at real crown aperture"))
        m = MeshBuilder().box((0, -.045, 0), (3., .16, .25), 4)
        register("EA_CurtainTransom", m, swfc_slots, "EA_SHANGHAI_WFC_TOWER", "curtain_wall_horizontal_transom", "curved_tower_facade",
                 (3., .16, .25), [{"operation": "straight unit reconstructed from accepted curtain floor band section",
                 "source_object": "EA_SWFC_CurtainFloorBands"}], dependencies=("clip at crown aperture",))
        m, prov = copied(["EA_SWFC_SkyPortalCrown"], _region(x=(-.1, .1), y=(-11, -9), z=(444.9, 445.1)),
                         (0, -reference_ea_tower.depth(445.), 444.625), (1 / 46., 1, 1))
        register("EA_PortalCrownBand", m, swfc_slots, "EA_SHANGHAI_WFC_TOWER", "portal_edge_trim_unit", "true_crown_aperture_edge",
                 (1., .45, .75), prov, dependencies=("real shell through aperture; edge trim cannot simulate a filled wall cutout",),
                 contact="Unit horizontal section of lower portal beam; place only along solid aperture perimeter; span-axis scaling is allowed")

        # Generalized host patterns retain honest, distinct provenance.
        m = MeshBuilder().box((0, .11, .30), (1., .22, .60), 0)
        m.box((0, .11, .64), (1., .32, .12), 2)
        register("Common_Parapet", m, tower_slots, "BR_CENTRE_POINT_TOWER", "roof_parapet_and_coping", "flat_roof_perimeter",
                 (1., .32, .70), [{"operation": "generalized closed roof-edge pattern using accepted crown/parapet material roles",
                 "source_object": "BR_CentrePoint_CrownGalleryCornice", "exact_source_replica": False}],
                 profile=("BR_CENTRE_POINT_TOWER", "EA_SHANGHAI_WFC_TOWER", "flat_roof"), clearance=(.05, .05, .05))
        m, prov = copied(["BR_Terrace_Drainage"], _region(x=(-.1, .1), y=(-4.8, -4.6), z=(6.30, 6.32)),
                         (0, -4.71, 6.25), (1 / 15.48, 1, 1))
        register("Common_Gutter", m, terrace_slots, "BR_VICTORIAN_TERRACE", "unit_eave_gutter", "eave_edge",
                 (1., .14, .12), prov, profile=("BR_VICTORIAN_TERRACE", "BR_COTSWOLD_COTTAGE", "EA_JP_SUBURBAN", "EA_KYOTO_MACHIYA"),
                 dependencies=("clip into separate valid eave intervals; do not run through raised gables",), clearance=(.03, .03, .03))
        m, prov = copied(["BR_COTSWOLD_COTTAGE_StoneCopingAndRidges"], _region(x=(-.1, .1), y=(-.1, .1), z=(6.21, 6.23)),
                         (0, 0, 6.15), (1 / 9.4, 1, 1))
        register("Common_RoofRidge", m, stone_slots, "BR_COTSWOLD_COTTAGE", "unit_stone_ridge_cap", "pitched_roof_ridge",
                 (1., .23, .14), prov, profile=("BR_COTSWOLD_COTTAGE", "BR_VICTORIAN_TERRACE"),
                 dependencies=("actual ridge segment and tangent",), clearance=(.03, .03, .03))

        temp_coll = bpy.data.collections.new("_PCG_SupplementalEquipmentExtraction")
        # Old common constructor uses a different slot convention; remap faces
        # explicitly to the stable reference palette rather than relabel slots.
        index_map = (4, 2, 1, 2, 0, 6, 3, 4)
        equipment = create_detail_assets(temp_coll, [tower_slots[i] for i in index_map])
        for key, oldkey, dims in (("Common_RoofHVAC", "HVAC", (2., 1.5, 1.1)),
                                 ("Common_RoofMast", "Mast", (1.2, 1.2, 5.))):
            original = equipment[oldkey]
            m = MeshBuilder()
            provenance = _copy_selected(original, lambda c: True, m)
            m.material_indices = [index_map[i] for i in m.material_indices]
            register(key, m, tower_slots, "COMMON_PREEXISTING_PCG_DETAIL", "roof_equipment", "reserved_flat_roof_service_zone",
                     dims, [provenance, {"operation": "reuse authorized original PCG equipment constructor; supplemental, not measured landmark equipment",
                     "source_module": "building_detail_assets.create_detail_assets", "reference_source_geometry": False}],
                     profile=("BR_CENTRE_POINT_TOWER", "EA_SHANGHAI_WFC_TOWER", "flat_roof"),
                     dependencies=("reserve footprint before scatter; keep crown silhouette and aperture clear",), clearance=(.3, .3, .6))
        for obj in list(temp_coll.objects):
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if not mesh.users:
                bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(temp_coll)

        m = _open_wall_patch(1.8, 2.5, 1.17, 1.8, .35, .17)
        register("BR_SashWallPatch", m, terrace_slots, "BR_VICTORIAN_TERRACE", "sealed_sash_recess_host_patch", "facade_wall_patch",
                 (1.8, .17, 2.5), [{"operation": "reconstruct minimal open host-boundary patch from accepted window recess dimensions",
                 "source_object": "BR_Terrace_ContinuousExterior", "exact_source_replica": False}], geometry="open_boundary_wallpatch",
                 dependencies=("BR_SashWindow placed at local Z .35", "remove matching original shell patch; weld only host perimeter"),
                 opening={"width": 1.17, "height": 1.8, "bottom": .35, "recess": .17},
                 contact="Outer rectangle boundary stays open for host weld; reveal and glass cap seal the window; no back/side wall solid", weld=True)
        m = MeshBuilder().polyhedron([(-1.5, 0, 0), (1.5, 0, 0), (1.5, 0, 4.75), (-1.5, 0, 4.75)], [(0, 1, 2, 3)], 5)
        register("EA_CurtainWallPatch", m, swfc_slots, "EA_SHANGHAI_WFC_TOWER", "glass_curtain_host_patch", "tower_shell_patch",
                 (3., 0., 4.75), [{"operation": "normalized open glass envelope cell derived from accepted facade pitch",
                 "source_object": "EA_SWFC_ArcCutShell", "exact_source_replica": False}], geometry="open_boundary_wallpatch",
                 dependencies=("tile/deform with continuous adjacent shell vertices", "omit cells in true portal domain", "EA_CurtainMullion", "EA_CurtainTransom"),
                 contact="Single exterior skin cell; all four boundary edges must join adjoining envelope; not a closed attachment")

        if set(assets) != set(ASSET_KEYS):
            raise AssertionError("Part catalog key contract incomplete")

    finally:
        for obj in temporary:
            mesh = obj.data if obj.type == "MESH" else None
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh is not None and not mesh.users:
                bpy.data.meshes.remove(mesh)
    collection["pcg_parts_schema"] = SCHEMA_VERSION
    collection["pcg_parts_catalog_json"] = json.dumps(catalog, ensure_ascii=False)
    return {"assets": assets, "catalog": list(catalog.values()), "catalog_by_key": catalog, "anchors": anchors,
            "sources": {"file": str(path), "sha256": sha, "prototypes": list(PROTOTYPES)}}
