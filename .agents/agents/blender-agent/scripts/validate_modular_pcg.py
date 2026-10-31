"""Independent read-only checks for the six reference-derived PCG grammars.

Open the saved review/final .blend in a NEW background process. Parameter probes
and output routing alter only that process; the script never saves the .blend.
JSON reports summarize measured geometry, declared limits and feature probes.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from validate_building_pcg import (audit_node_trees, interface_sockets, modifier_value,
    modifier_uses_attribute, refresh, resolve_project_path)
from validate_building_expansion import OutputRouter, audit_mesh, connected_components, component_volume


GROUP_NAME = "PCG_Building_Regional"
SCENE_NAME = "PCG_Regional_Lab"
PROFILES = [
    ("PCGR_VictorianTerrace", "PCG_Prototype_VictorianTerrace"),
    ("PCGR_CotswoldCottage", "PCG_Prototype_CotswoldCottage"),
    ("PCGR_KyotoMachiya", "PCG_Prototype_KyotoMachiya"),
    ("PCGR_JapaneseSuburban", "PCG_Prototype_JapaneseSuburban"),
    ("PCGR_CentrePoint", "PCGR_Profile_04_CentrePoint"),
    ("PCGR_SWFC", "PCGR_Profile_05_ArcCutCurtain"),
]
INPUT_TYPES = {"Profile": "NodeSocketInt", "Width": "NodeSocketFloat", "Depth": "NodeSocketFloat",
    "Floor Height": "NodeSocketFloat", "Floors": "NodeSocketInt", "Units": "NodeSocketInt",
    "Roof Height": "NodeSocketFloat", "Seed": "NodeSocketInt", "Details": "NodeSocketBool",
    "Wing": "NodeSocketBool", "Taper": "NodeSocketFloat", "Crown Opening": "NodeSocketBool"}
EXPECTED_PARTS = {
    "BR_SashWindow", "BR_CantedBayFrame", "BR_StoneCasement", "BR_StoneHoodmould",
    "BR_TerraceChimney", "BR_CottageChimney", "BR_PanelEntrance", "BR_CottageEntrance",
    "EA_MachiyaLattice", "EA_MushikoWindow", "EA_SlidingWindow", "EA_LatticeEntrance",
    "EA_SlidingEntrance", "EA_GenkanPorch", "EA_Balcony", "EA_StreetCanopy", "EA_SmokeVent",
    "BR_ConcreteFoldedFrame", "BR_WaistedPilotis", "BR_BriseSoleilRib", "BR_ZigzagCornice",
    "EA_CurtainMullion", "EA_CurtainTransom", "EA_PortalCrownBand", "Common_Parapet",
    "Common_Gutter", "Common_RoofRidge", "Common_RoofHVAC", "Common_RoofMast",
    "BR_SashWallPatch", "EA_CurtainWallPatch",
}
OPEN_PARTS = {"BR_SashWallPatch": 12, "EA_CurtainWallPatch": 4}


def _compact(audit):
    result = dict(audit)
    components = audit.get("components", [])
    if len(components) > 2:
        result.pop("components", None)
        result["component_summary"] = {"count": len(components),
            "min_signed_volume": min(c["signed_volume"] for c in components),
            "max_nonmanifold_edges": max(c["nonmanifold_edges"] for c in components),
            "max_noncontiguous_edges": max(c["noncontiguous_edges"] for c in components),
            "euler_counts": dict(Counter(str(c["euler_characteristic"]) for c in components))}
    return result


def _raw_part(obj):
    """Audit source assets separately; they intentionally have no output role."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    try:
        comps = connected_components(bm)
        volumes = [component_volume(vertices, faces) for vertices, _, faces in comps]
        duplicates = Counter(tuple(sorted(p.vertices)) for p in obj.data.polygons)
        return {"vertices": len(bm.verts), "faces": len(bm.faces), "components": len(comps),
            "boundary_edges": sum(e.is_boundary for e in bm.edges),
            "nonmanifold_edges": sum(not e.is_manifold for e in bm.edges),
            "noncontiguous_internal_edges": sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
            "degenerate_faces": sum(f.calc_area() <= 1e-9 for f in bm.faces),
            "loose_vertices": sum(not v.link_faces for v in bm.verts),
            "duplicate_index_faces": sum(n - 1 for n in duplicates.values() if n > 1),
            "finite": all(math.isfinite(c) for v in bm.verts for c in v.co),
            "min_component_volume": min(volumes) if volumes else None,
            "front_skin_normals": [list(f.normal) for f in bm.faces
                                   if abs(f.normal.y) > .9] if obj.get("pcg_geometry_role") == "open_boundary_wallpatch" else []}
    finally:
        bm.free()


def _range(entry):
    if isinstance(entry, dict) and "min" in entry and "max" in entry:
        return entry["min"], entry["max"]
    if isinstance(entry, (list, tuple)) and len(entry) == 2 and all(isinstance(n, (int, float)) for n in entry):
        return entry
    return None


def _material_regions(obj, role="door"):
    """Count connected actual material face patches, without object-name claims."""
    graph = refresh(obj)
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    try:
        selected = set()
        for p in mesh.polygons:
            mat = mesh.materials[p.material_index] if p.material_index < len(mesh.materials) else None
            if mat is not None and (mat.get("reference_material_role") == role or
                                    mat.get("pcg_material_role") == role or
                                    mat.name.lower().endswith("_" + role)):
                selected.add(p.index)
        edge_to_faces = {}
        for fi in selected:
            vs = list(mesh.polygons[fi].vertices)
            for a, b in zip(vs, vs[1:] + vs[:1]):
                edge_to_faces.setdefault(tuple(sorted((a, b))), []).append(fi)
        neighbours = {i: set() for i in selected}
        for group in edge_to_faces.values():
            for i in group:
                neighbours[i].update(group)
        remaining, count = set(selected), 0
        while remaining:
            count += 1
            stack = [next(iter(remaining))]
            while stack:
                fi = stack.pop()
                if fi not in remaining:
                    continue
                remaining.remove(fi)
                stack.extend(neighbours[fi])
        return {"regions": count, "faces": len(selected)}
    finally:
        evaluated.to_mesh_clear()


def _portal_rays(obj, params, opening):
    graph = refresh(obj)
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    try:
        bvh = BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices],
                                  [tuple(p.vertices) for p in mesh.polygons], all_triangles=False)
        width, depth = float(params["Width"]), float(params["Depth"])
        height = int(params["Floors"]) * float(params["Floor Height"])
        lo, hi = 445 / 492, 478 / 492
        rays = []
        for f in (.15, .5, .85):
            t = lo + (hi - lo) * f
            halfwidth = width / 2 * (23 / 41 + f * 7 / 41)
            for xf in (-.8, 0., .8):
                origin = Vector((xf * halfwidth, -max(depth, 1) * 3, height * t))
                hit, normal, index, distance = bvh.ray_cast(origin, Vector((0, 1, 0)), max(depth, 1) * 6)
                rays.append({"fraction": f, "x_fraction": xf, "hit": hit is not None,
                             "hit_face": index, "distance": distance})
        return {"expected_clear": bool(opening), "rays": rays,
                "passed": all(r["hit"] != bool(opening) for r in rays)}
    finally:
        evaluated.to_mesh_clear()


class Verification:
    def __init__(self):
        self.tests, self.cases = [], []

    def check(self, name, value, evidence=None):
        self.tests.append({"name": name, "passed": bool(value), "evidence": evidence})
        if not value:
            print("__PCGR_FAIL__ " + name, flush=True)

    def case(self, label, obj, modifier, router, params, outputs=("Geometry", "Shell", "Details")):
        record = {"label": label, "object": obj.name, "parameters": params, "outputs": {}}
        for output in outputs:
            with router.use(obj, modifier, output, params):
                if "evaluated_inputs" not in record:
                    record["evaluated_inputs"] = {n: modifier_value(modifier, socket)
                                                  for n, socket in interface_sockets(modifier.node_group).items()}
                result = audit_mesh(obj, output)
            self.check(label + "/" + output + "/geometry", not result["errors"], result["errors"])
            record["outputs"][output] = _compact(result)
        self.cases.append(record)
        print("__PCGR_CASE__ " + label, flush=True)
        return record["outputs"]


def _supported_group(name, pid):
    tree = bpy.data.node_groups.get(name)
    if tree is None:
        # Naming alone is not a quality claim; tolerate root's profile wrappers
        # if the recipe itself exposes an explicit profile ID.
        tree = next((g for g in bpy.data.node_groups if g.get("profile_id") == pid and
                     (g.get("supported_inputs") or g.get("pcg_supported_inputs_json"))), None)
    if tree is None:
        raise AssertionError("Missing documented profile group: " + name)
    raw = tree.get("supported_inputs") or tree.get("pcg_supported_inputs_json")
    if not raw:
        raise AssertionError("Profile does not document supported inputs: " + tree.name)
    return tree, json.loads(raw)


def verify():
    v = Verification()
    group = bpy.data.node_groups.get(GROUP_NAME)
    if group is None:
        raise AssertionError("Missing main live group " + GROUP_NAME)
    scene = bpy.data.scenes.get(SCENE_NAME)
    if scene is None:
        raise AssertionError("Missing generated regional scene " + SCENE_NAME)
    bpy.context.window.scene = scene
    sockets = interface_sockets(group)
    for name, kind in INPUT_TYPES.items():
        v.check("interface/" + name, name in sockets and sockets[name].socket_type == kind)
    node_audit, node_errors = audit_node_trees(group)
    v.check("nodegraph/valid_links", not node_errors, {"audit": node_audit, "errors": node_errors})

    parts = {o.get("pcg_part_key"): o for o in bpy.data.objects if o.type == "MESH" and o.get("pcg_part_key")}
    v.check("parts/key_contract", set(parts) == EXPECTED_PARTS, sorted(parts))
    for key, obj in sorted(parts.items()):
        row = json.loads(obj.get("pcg_part_catalog_json", "{}"))
        audit = _raw_part(obj)
        base_ok = (audit["finite"] and not audit["degenerate_faces"] and not audit["loose_vertices"]
                   and not audit["duplicate_index_faces"] and not audit["noncontiguous_internal_edges"])
        if key in OPEN_PARTS:
            v.check("part/" + key + "/declared_open_boundary",
                base_ok and row.get("geometry_role") == "open_boundary_wallpatch" and
                audit["boundary_edges"] == OPEN_PARTS[key] == audit["nonmanifold_edges"], audit)
            v.check("part/" + key + "/front_normals", all(n[1] < -.9 for n in audit["front_skin_normals"]))
        else:
            v.check("part/" + key + "/closed", base_ok and row.get("geometry_role") == "closed_attachment" and
                    audit["nonmanifold_edges"] == 0 and audit["min_component_volume"] > 1e-10, audit)
        v.check("part/" + key + "/catalog",
            all(n in row for n in ("profile", "host_role", "local_axes", "footprint", "contact", "clearance",
                                  "dependencies", "exclusions", "material_roles", "provenance", "source_sha256")) and
            row.get("key") == key and obj.asset_data is not None)
        v.check("part/" + key + "/identity_transform", all(abs(obj.matrix_basis[i][j] - (1 if i == j else 0)) < 1e-7
                                                                   for i in range(4) for j in range(4)))
        anchors = [o.get("pcg_anchor_role") for o in obj.children if o.type == "EMPTY"]
        v.check("part/" + key + "/anchors", set(anchors) == {"Host", "Top", "SpanLeft", "SpanRight"}, anchors)

    router = OutputRouter(group)
    try:
        for pid, (name, recipe_name) in enumerate(PROFILES):
            obj = scene.objects.get(name)
            if obj is None:
                raise AssertionError("Missing generated sample " + name)
            mod = next((m for m in obj.modifiers if m.type == "NODES" and m.node_group == group), None)
            if mod is None:
                raise AssertionError("Sample does not use live main group: " + name)
            params = {n: modifier_value(mod, s) for n, s in sockets.items()}
            v.check(name + "/profile_selector", int(params["Profile"]) == pid)
            v.check(name + "/typed_values", all(not modifier_uses_attribute(mod, s) for s in sockets.values()))
            tree, supported = _supported_group(recipe_name, pid)
            default = v.case(name + "/default", obj, mod, router, params)
            v.check(name + "/outputs_combine", default["Geometry"]["faces"] ==
                    default["Shell"]["faces"] + default["Details"]["faces"])
            with router.use(obj, mod, "Shell", params):
                entrances = _material_regions(obj)
            v.check(name + "/real_door_material_patch", entrances["regions"] >= 1 if pid < 4 else True, entrances)

            # Documented small and large dimensions, with unit frontage coupled
            # to total Width and topology counts rather than arbitrary values.
            for bound, sign in (("supported_min", 0), ("supported_max", 1)):
                values = dict(params)
                for n in ("Width", "Depth", "Floor Height", "Roof Height"):
                    bounds = _range(supported.get(n))
                    if bounds is not None:
                        values[n] = bounds[sign]
                if pid < 4:
                    for n in ("Units", "Floors"):
                        bounds = _range(supported.get(n))
                        if bounds is not None:
                            values[n] = int(bounds[sign])
                unit_width = _range(supported.get("unit_frontage"))
                if unit_width:
                    values["Width"] = unit_width[sign] * int(values["Units"])
                # Huge 160-row tower probes repeat already checked structural
                # cells. Test dimension endpoints with a nontrivial 16 rows and
                # separately test the declared row endpoints on the shell only.
                if pid >= 4:
                    values["Floors"] = 1 if sign == 0 else 16
                v.case(name + "/" + bound, obj, mod, router, values)

            details_off_params = dict(params, Details=False)
            details_off = v.case(name + "/details_off", obj, mod, router, details_off_params)
            v.check(name + "/details_do_not_replace_shell", details_off["Shell"]["sha256"] == default["Shell"]["sha256"])
            if pid < 4:
                v.check(name + "/essential_roof_survives", details_off["Details"]["faces"] > 0 and
                        details_off["Geometry"]["bounds_max"][2] > details_off["Shell"]["bounds_max"][2] + .10)
            v.check(name + "/optional_details_switch", details_off["Geometry"]["faces"] < default["Geometry"]["faces"])

            seed_params = dict(params, Seed=int(params["Seed"]) + 13)
            changed_seed = v.case(name + "/seed_changed", obj, mod, router, seed_params, ("Shell", "Details"))
            repeated_seed = v.case(name + "/seed_repeat", obj, mod, router, seed_params, ("Details",))
            v.check(name + "/seed_reproducible", changed_seed["Details"]["sha256"] == repeated_seed["Details"]["sha256"])
            v.check(name + "/seed_keeps_body", changed_seed["Shell"]["sha256"] == default["Shell"]["sha256"])
            seed_metadata = json.dumps(supported.get("Seed", ""), ensure_ascii=False).lower()
            limitations = str(tree.get("limitations", "")).lower()
            seed_active = pid >= 4 or ("Seed" in supported and not any(s in seed_metadata for s in ("reserved", "ignored")))
            if seed_active and not ("seed" in limitations and ("reserved" in limitations or "ignored" in limitations)):
                v.check(name + "/seed_changes_selected_parts", changed_seed["Details"]["sha256"] != default["Details"]["sha256"])

            floors_range = _range(supported.get("Floors"))
            if floors_range and floors_range[1] > floors_range[0]:
                values = dict(params, Floors= int(params["Floors"]) + 1 if int(params["Floors"]) < floors_range[1] else int(params["Floors"]) - 1)
                more = v.case(name + "/floors_changed", obj, mod, router, values, ("Shell", "Details"))
                v.check(name + "/floors_change_body_height", not math.isclose(more["Shell"]["bounds_max"][2], default["Shell"]["bounds_max"][2], abs_tol=1e-5))
                if pid >= 4:
                    v.check(name + "/floors_change_actual_module_count", more["Details"]["connected_components"] != default["Details"]["connected_components"])
                    for bound in floors_range:
                        v.case(name + "/shell_floor_endpoint_" + str(bound), obj, mod, router,
                               dict(params, Floors=int(bound)), ("Shell",))

            if pid >= 4:
                # Interface UI limits do not establish a procedural clamp.
                # Submit values beyond every published tower dimension/count
                # bound and compare actual evaluated shells to their endpoints.
                for label, requested, clamped in (
                    ("below", {"Width": -10., "Depth": -10., "Floor Height": 0., "Floors": 0},
                              {"Width": 6., "Depth": 2., "Floor Height": 2., "Floors": 1}),
                    ("above", {"Width": 300., "Depth": 300., "Floor Height": 10., "Floors": 200},
                              {"Width": 180., "Depth": 160., "Floor Height": 8., "Floors": 160}),
                ):
                    outside = v.case(name + "/outside_range_" + label, obj, mod, router,
                                     dict(params, **requested), ("Shell",))
                    endpoint = v.case(name + "/clamped_endpoint_" + label, obj, mod, router,
                                      dict(params, **clamped), ("Shell",))
                    v.check(name + "/procedural_clamp_" + label,
                            outside["Shell"]["sha256"] == endpoint["Shell"]["sha256"],
                            {"requested": requested, "clamped": clamped,
                             "requested_result": outside["Shell"]["sha256"],
                             "endpoint_result": endpoint["Shell"]["sha256"]})

            units_range = _range(supported.get("Units"))
            if units_range and units_range[1] > units_range[0]:
                unit_count = int(params["Units"]) + 1
                width_per_unit = float(params["Width"]) / int(params["Units"])
                values = dict(params, Units=unit_count, Width=width_per_unit * unit_count)
                units_changed = v.case(name + "/units_changed", obj, mod, router, values, ("Shell",))
                with router.use(obj, mod, "Shell", values):
                    changed_entrances = _material_regions(obj)
                v.check(name + "/units_create_actual_entries", changed_entrances["regions"] == unit_count,
                        {"new_units": unit_count, "entries": changed_entrances})
                v.check(name + "/units_rebuild_body", units_changed["Shell"]["faces"] > default["Shell"]["faces"])

            if pid in (1, 3):
                values = dict(params, Wing=not bool(params["Wing"]))
                wing = v.case(name + "/wing_changed", obj, mod, router, values, ("Shell", "Details"))
                v.check(name + "/wing_changes_exterior_footprint", wing["Shell"]["sha256"] != default["Shell"]["sha256"])
            if pid == 5:
                for opened in (True, False):
                    values = dict(params, **{"Crown Opening": opened})
                    crown = v.case(name + "/crown_" + str(opened), obj, mod, router, values, ("Shell", "Geometry"))
                    v.check(name + "/crown_topology_" + str(opened), crown["Shell"]["components"][0]["euler_characteristic"] == (0 if opened else 2))
                    with router.use(obj, mod, "Geometry", values):
                        rays = _portal_rays(obj, values, opened)
                    v.check(name + "/real_through_portal_" + str(opened), rays["passed"], rays)
                for taper in (0., .96):
                    values = dict(params, Taper=taper, **{"Crown Opening": True})
                    v.case(name + "/taper_" + str(taper), obj, mod, router, values, ("Shell",))
    finally:
        router.close()
    return {"tests": v.tests, "cases": v.cases, "passed": all(t["passed"] for t in v.tests),
            "passed_checks": sum(t["passed"] for t in v.tests), "total_checks": len(v.tests)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="Data/261006-PCG/261006-PCG.blend")
    parser.add_argument("--report", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    target, report_path = resolve_project_path(args.target), resolve_project_path(args.report)
    loaded = Path(bpy.data.filepath).resolve()
    if loaded != target or not bpy.app.background:
        raise RuntimeError("Independent background read of specified saved target required")
    before_hash = hashlib.sha256(target.read_bytes()).hexdigest()
    result = {"file": str(target), "source_sha256": before_hash,
              "checked_at": datetime.now(timezone.utc).isoformat(), "read_only": True}
    try:
        result.update(verify())
    except Exception:
        result.update({"passed": False, "fatal_error": traceback.format_exc()})
    result["file_unchanged"] = hashlib.sha256(target.read_bytes()).hexdigest() == before_hash
    result["passed"] = bool(result.get("passed") and result["file_unchanged"])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__PCGR_VALIDATION__" + json.dumps({k: result.get(k) for k in
          ("passed", "passed_checks", "total_checks", "file_unchanged", "fatal_error")}), flush=True)
    if not result["passed"]:
        raise AssertionError("Modular PCG validation failed; see " + str(report_path))


if __name__ == "__main__":
    main()
