"""Read-only saved-file checks of the expanded ordinary-building reference set.

Run in a fresh background Blender process with the reference candidate loaded.
The baseline and candidate are reopened only for exact preservation snapshots;
parameter/output probes change this process's memory and never save a .blend.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import traceback

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from build_building_pcg import ROOT, PCG_ROOT
from validate_architecture_references import (
    _custom, _node_tree_snapshot, _plain, lowrise_signature, signature_hash,
)
from validate_building_pcg import audit_node_trees, interface_sockets, modifier_value, refresh
from validate_building_expansion import OutputRouter
from validate_pcg_variation import Checks, LABELS, _reachable, _attr_face_value
from extract_pcg_parts import topology_record

GALLERY = "PCG_Typology_Grammar_Studies"
PART_SCENE = "PCG_Reference_StandardParts"
EXCLUDED = ("swfc", "shanghai", "reference_ea_tower", "portal", "arccutcurtain")


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _excluded(name):
    return any(token in name.lower() for token in EXCLUDED)


def _protection_snapshot():
    """Exact accepted low-rise data and mature group/material functionality."""
    target = bpy.data.collections.get("Reference_EA_Tower")
    removed_objects = set(target.all_objects) if target else set()
    removed_materials, kept_materials = set(), set()
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        used = {mat.name for mat in obj.data.materials if mat}
        (removed_materials if obj in removed_objects else kept_materials).update(used)
    allowed_material_deletions = sorted(removed_materials - kept_materials)
    return {
        "lowrise": lowrise_signature(),
        "groups": {g.name: _node_tree_snapshot(g) for g in bpy.data.node_groups},
        "materials": {m.name: {"custom": _custom(m), "color": _plain(m.diffuse_color),
                                "tree": _node_tree_snapshot(m.node_tree)} for m in bpy.data.materials},
        "allowed_material_deletions": allowed_material_deletions,
    }


def _preserved(v, baseline):
    current = _protection_snapshot()
    before, after = signature_hash(baseline["lowrise"]), signature_hash(current["lowrise"])
    v.check("preservation/accepted_lowrise_exact_signature", before == after,
            {"baseline": before, "candidate": after})
    material_allowed = set(baseline["allowed_material_deletions"])
    for kind in ("groups", "materials"):
        missing, changed, retained = [], [], []
        for name, original in baseline[kind].items():
            actual = current[kind].get(name)
            if actual is None:
                allowed = name in material_allowed if kind == "materials" else _excluded(name)
                if not allowed:
                    missing.append(name)
            elif original != actual:
                changed.append(name)
            else:
                retained.append(name)
        v.check("preservation/original_" + kind + "_functional_snapshots", not missing and not changed,
                {"retained_count": len(retained), "unallowed_missing": missing, "changed": changed,
                 "allowed_deleted": sorted(set(baseline[kind]) - set(current[kind]) - set(missing))})


def _terrace_opening_clearance(obj, modifier, router, floor_height):
    """Cast into actual body overlight panes through the optional trim layer.

    Opening positions come from evaluated structural glass faces, rather than
    copying placement fractions from the trim generator. Probe the decorated
    category and reject a supported-looking corbel if it blocks an opening.
    """
    panes = []
    with router.use(obj, modifier, "Shell", {}):
        graph = refresh(obj)
        ev = obj.evaluated_get(graph)
        mesh = ev.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        try:
            for face in mesh.polygons:
                mat = mesh.materials[face.material_index] if face.material_index < len(mesh.materials) else None
                role = (mat.get("pcg_material_role") or mat.get("reference_material_role")) if mat else None
                is_glass = role == "glass" or (mat and mat.name.lower().endswith("_glass"))
                points = [mesh.vertices[i].co for i in face.vertices]
                if is_glass and face.normal.y < -.98 and min(p.z for p in points) >= .83 * floor_height \
                        and max(p.z for p in points) < floor_height and all(p.y < 0 for p in points):
                    panes.append({"xmin": min(p.x for p in points), "xmax": max(p.x for p in points),
                                  "zmin": min(p.z for p in points), "zmax": max(p.z for p in points),
                                  "y": sum(p.y for p in points) / len(points)})
        finally:
            ev.to_mesh_clear()
    if not panes:
        return {"passed": False, "reason": "Expected entrance overlight glass was not found in the structural body"}
    decorated_seed, rays = None, []
    for seed in (0, 1, 2, 3, 7, 8, 19, 41, 73, 99):
        with router.use(obj, modifier, "Details", {"Seed": seed, "Variation": True, "Details": True}):
            graph = refresh(obj)
            ev = obj.evaluated_get(graph)
            mesh = ev.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
            try:
                faces = [face for face in mesh.polygons if _attr_face_value(mesh, "pcg_channel_id", face) == 3
                         and _attr_face_value(mesh, "pcg_variant_id", face) == 2]
                if not faces:
                    continue
                decorated_seed = seed
                bvh = BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices],
                    [tuple(face.vertices) for face in faces], all_triangles=False)
                for index, pane in enumerate(panes):
                    for xf in (.25, .5, .75):
                        for zf in (.15, .5, .8):
                            origin = Vector((pane["xmin"] + xf * (pane["xmax"] - pane["xmin"]),
                                             pane["y"] - 1., pane["zmin"] + zf * (pane["zmax"] - pane["zmin"])))
                            hit, normal, face, distance = bvh.ray_cast(origin, Vector((0, 1, 0)), 1.001)
                            rays.append({"pane": index, "x_fraction": xf, "z_fraction": zf,
                                         "blocked_by_trim": hit is not None, "distance": distance})
                break
            finally:
                ev.to_mesh_clear()
    return {"passed": decorated_seed is not None and bool(rays) and all(not ray["blocked_by_trim"] for ray in rays),
            "seed": decorated_seed, "actual_overlight_panes": len(panes), "rays": rays}


def verify(baseline_path, expected_baseline_sha=None):
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Independent background process with saved candidate required")
    candidate = Path(bpy.data.filepath).resolve()
    baseline_path = Path(baseline_path).resolve()
    candidate_sha, baseline_sha = _sha(candidate), _sha(baseline_path)
    if candidate == baseline_path:
        raise RuntimeError("Candidate and preservation baseline must be distinct files")
    if expected_baseline_sha and baseline_sha.lower() != expected_baseline_sha.lower():
        raise RuntimeError("Preservation baseline hash does not match expected source")
    bpy.ops.wm.open_mainfile(filepath=str(baseline_path), load_ui=False, use_scripts=False)
    baseline = _protection_snapshot()
    bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False, use_scripts=False)
    v = Checks()
    _preserved(v, baseline)

    scene = bpy.data.scenes.get(GALLERY)
    v.check("registry/active_gallery_scene", scene is not None)
    if scene is None:
        raise AssertionError("Active generalized reference gallery missing")
    bpy.context.window.scene = scene
    v.check("registry/gallery_active", scene.get("pcgv_status") == "active")
    manifest = json.loads(scene.get("pcgv_active_reference_manifest_json", "{}"))
    v.check("registry/six_ordinary_types", manifest.get("active_types") == list(LABELS))
    description = str(manifest.get("gallery", "")).lower()
    v.check("provenance/gallery_original_inferred_nominal_studies",
            all(word in description for word in ("original", "generalized", "estimated")), description)
    excluded = manifest.get("excluded", [])
    v.check("registry/landmark_exclusion_explicit",
            any("shanghai" in str(item.get("name", "")).lower() and item.get("reason") for item in excluded), excluded)
    evidence = manifest.get("source_evidence", {})
    urls = sorted({url for record in evidence.values() for url in record.get("urls", [])})
    v.check("provenance/at_least_12_consulted_source_urls", len(urls) >= 12, urls)
    v.check("provenance/at_least_seven_type_evidence_records", len(evidence) >= 7, sorted(evidence))
    for name, record in evidence.items():
        v.check("provenance/" + name + "/documented_inspection",
                bool(record.get("type") and record.get("features") and record.get("verified"))
                and all(url.startswith("https://") for url in record.get("urls", [])), record)
        v.check("provenance/" + name + "/ordinary_not_excluded_landmark",
                not any(token in json.dumps(record).lower() for token in ("swfc", "shanghai", "financial center")))

    excluded_objects = [o.name for o in bpy.data.objects if "reference_ea_tower" in o.name.lower()
                        or (o.type == "MESH" and _excluded(o.name))]
    excluded_collections = [c.name for c in bpy.data.collections if _excluded(c.name)]
    excluded_meshes = [m.name for m in bpy.data.meshes if _excluded(m.name)]
    v.check("exclusion/no_landmark_objects", not excluded_objects, excluded_objects)
    v.check("exclusion/no_landmark_collections", not excluded_collections, excluded_collections)
    v.check("exclusion/no_landmark_meshes", not excluded_meshes, excluded_meshes)
    # Old tower studies/JSON may remain as an explicitly historical recovery
    # context. Their scene names/status must not claim active source membership.
    historical = [s for s in bpy.data.scenes if "tower" in s.name.lower()
                  and s.name not in {GALLERY, PART_SCENE}]
    v.check("registry/old_tower_scenes_classified_as_archives",
            all(s.name.startswith("Archive_") and s.get("pcgv_status") for s in historical),
            [{"name": s.name, "status": s.get("pcgv_status")} for s in historical])

    parts = {o.get("pcg_part_key"): o for o in bpy.data.objects
             if o.type == "MESH" and o.get("pcg_part_schema") == 2}
    v.check("parts/33_source_assets", len(parts) == 33, sorted(parts))
    families = {o.get("pcgv_legacy_family") for o in parts.values()}
    v.check("parts/13_installation_families", len(families) == 13, sorted(families))
    source_objects = set(parts.values())
    anchors = [o for o in bpy.data.objects if o.parent in source_objects and o.get("pcg_anchor_role")]
    v.check("parts/132_source_anchors", len(anchors) == 132, len(anchors))
    part_scene = bpy.data.scenes.get(PART_SCENE)
    v.check("parts/source_display_scene", part_scene is not None)
    for key, obj in parts.items():
        topo = topology_record(obj)
        v.check("part/" + key + "/closed_positive_components", topo["finite"]
                and not topo["nonmanifold_edges"] and not topo["degenerate_faces"]
                and not topo["loose_vertices"] and all(c["signed_volume"] > 1e-10 for c in topo["components"]))
        v.check("part/" + key + "/stable_identity_and_host", tuple(obj.location) == (0.,) * 3
                and tuple(obj.scale) == (1.,) * 3 and tuple(obj.rotation_euler) == (0.,) * 3
                and obj.get("pcgv_host_plane") == 0. and len([a for a in anchors if a.parent == obj]) == 4)
        record = json.loads(obj.get("pcg_part_catalog_json", "{}"))
        v.check("part/" + key + "/explicit_geometry_and_source_roles",
                record.get("geometry_role") == "closed_attachment"
                and record.get("opaque_wall_backdrop") is False
                and record.get("opening_patch") is None and record.get("active_reference") is True
                and record.get("provenance_class") == "type_inference"
                and "not surveyed" in record.get("measurement_basis", ""))
        if part_scene:
            v.check("part/" + key + "/source_and_display_are_distinct",
                    obj.name in part_scene.objects and any(o.get("display_source") == obj.name
                        and o.type == "MESH" and o.data == obj.data and o != obj for o in part_scene.objects))

    models = [o for o in scene.objects if o.type == "MESH"
              and any(m.type == "NODES" and m.node_group for m in o.modifiers)]
    v.check("gallery/18_live_models", len(models) == 18, [o.name for o in models])
    tree = bpy.data.node_groups.get("PCG_Building_Variants")
    if tree is None:
        raise AssertionError("Live reference gallery master group missing")
    nodes, errors = audit_node_trees(tree)
    v.check("gallery/valid_node_links", not errors, errors)
    reachable, dependency_objects = _reachable(tree)
    bad = [name for name in (*reachable, *dependency_objects) if _excluded(name)]
    v.check("gallery/no_landmark_or_portal_dependencies", not bad, bad)
    sockets = interface_sockets(tree)
    v.check("gallery/no_landmark_parameters", not {"Crown Opening", "Taper"}.intersection(sockets))
    v.check("gallery/no_runtime_pcg_handlers", not [h.__module__ for h in bpy.app.handlers.depsgraph_update_post
                                                   if "pcg" in h.__module__.lower()])
    by_profile = defaultdict(list)
    router = OutputRouter(tree)
    try:
        for obj in sorted(models, key=lambda o: o.name):
            mod = next(m for m in obj.modifiers if m.type == "NODES" and m.node_group == tree)
            params = {name: modifier_value(mod, socket) for name, socket in sockets.items()}
            pid = int(params["Profile"])
            v.check("gallery/" + obj.name + "/valid_profile_and_seed", pid in range(6)
                    and int(params["Seed"]) in (1, 7, 19) and params["Variation"] is True)
            outputs = v.probe("gallery/" + obj.name, obj, mod, router, {}, outputs=("Shell", "Details", "Geometry"))
            by_profile[pid].append({"object": obj.name, "modifier": mod, "params": params, "outputs": outputs})
        for pid, name in enumerate(LABELS):
            row = by_profile[pid]
            v.check("gallery/" + name + "/three_seed_expressions", len(row) == 3
                    and {int(entry["params"]["Seed"]) for entry in row} == {1, 7, 19})
            if not row:
                continue
            sizes = [dict(entry["params"], Seed=0) for entry in row]
            v.check("gallery/" + name + "/same_live_dimensions", all(params == sizes[0] for params in sizes))
            shells = {entry["outputs"]["Shell"]["appearance"]["geometry_hash"] for entry in row}
            details = {entry["outputs"]["Details"]["appearance"]["geometry_hash"] for entry in row}
            appearances = {entry["outputs"]["Geometry"]["appearance"]["appearance_hash"] for entry in row}
            v.check("gallery/" + name + "/identical_structural_body", len(shells) == 1)
            v.check("gallery/" + name + "/multiple_real_geometric_expressions", len(details) >= 2, len(details))
            v.check("gallery/" + name + "/multiple_visible_appearances", len(appearances) >= 2, len(appearances))
            entry = row[0]
            obj = bpy.data.objects[entry["object"]]
            if pid == 0:
                clearance = _terrace_opening_clearance(obj, entry["modifier"], router, entry["params"]["Floor Height"])
                v.check("gallery/" + name + "/decorated_trim_preserves_actual_overlight_clearzones",
                        clearance["passed"], clearance)
            off = v.probe("gallery/" + name + "/optional_parts_off", obj, entry["modifier"], router,
                          {"Details": False}, outputs=("Shell", "Details", "Geometry"))
            v.check("gallery/" + name + "/optional_switch_preserves_body",
                    off["Shell"]["appearance"]["geometry_hash"] in shells)
            if pid < 4:
                v.check("gallery/" + name + "/necessary_roofs_retained", off["Details"]["audit"]["faces"] > 0)
            else:
                v.check("gallery/" + name + "/optional_tower_parts_disabled", off["Details"]["audit"]["faces"] == 0)
    finally:
        router.close()
    v.check("read_only/candidate_disk_bytes_unchanged", _sha(candidate) == candidate_sha)
    v.check("read_only/baseline_disk_bytes_unchanged", _sha(baseline_path) == baseline_sha)
    return {"schema": 2, "file": str(candidate), "file_sha256": candidate_sha,
            "baseline": str(baseline_path), "baseline_sha256": baseline_sha,
            "timestamp": datetime.now(timezone.utc).isoformat(), "passed": all(t["passed"] for t in v.tests),
            "test_count": len(v.tests), "failure_count": sum(not t["passed"] for t in v.tests),
            "source_urls": urls, "tests": v.tests, "cases": v.cases,
            "limitations": ["Evidence checks inspect saved consultation records and URLs; they do not refetch remote pages.",
                            "Visual validation is performed separately against actual saved-file renders.",
                            "Independent sealed attachments retain authored support contact; no universal self-intersection solver is claimed."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report", required=True)
    p.add_argument("--baseline", default=str(PCG_ROOT / "backups/261006-PCG-References_before-variation_efc61f95.blend"))
    p.add_argument("--baseline-sha256")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    try:
        report = verify((ROOT / args.baseline).resolve(), args.baseline_sha256)
    except Exception as exc:
        report = {"passed": False, "error": repr(exc), "traceback": traceback.format_exc()}
    path = Path(args.report).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__PCGV_REF_VALIDATION__" + json.dumps({key: report.get(key) for key in
        ("passed", "test_count", "failure_count", "error")}), flush=True)
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
