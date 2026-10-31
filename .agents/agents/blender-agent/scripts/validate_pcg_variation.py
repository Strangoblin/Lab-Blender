"""Read-only geometry/category verification of the normalized exterior PCG.

Run against a saved candidate in an independent background Blender process.
Only parameter/output probes in this process are changed; this never saves a
blend. Shell checks exclude materials so palette changes cannot masquerade as
structural changes. Category shape checks exclude materials and translations.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import traceback

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from validate_building_pcg import audit_node_trees, interface_sockets, modifier_value, refresh
from validate_building_expansion import OutputRouter, audit_mesh
from extract_pcg_parts import topology_record


LABELS = ("VictorianTerrace", "CotswoldCottage", "KyotoMachiya", "JapaneseSuburban", "ConcreteSlab", "RegularCurtainTower")
SEEDS = (0, 1, 7, 19, 20, 41, 73, 99)


def _hash(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def _geometry_hash(mesh):
    h = hashlib.sha256()
    h.update(struct.pack("<QQ", len(mesh.vertices), len(mesh.polygons)))
    for v in mesh.vertices:
        h.update(struct.pack("<3d", *v.co))
    for p in mesh.polygons:
        h.update(struct.pack("<I", len(p.vertices)))
        for i in p.vertices:
            h.update(struct.pack("<I", i))
    return h.hexdigest()


def _attr_face_value(mesh, name, face, fallback=0):
    attr = mesh.attributes.get(name)
    if attr is None:
        return fallback
    if attr.domain == "FACE":
        return int(attr.data[face.index].value)
    if attr.domain == "POINT":
        return int(attr.data[face.vertices[0]].value)
    return fallback


def _appearance(obj):
    dg = refresh(obj); ev = obj.evaluated_get(dg)
    mesh = ev.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
    try:
        channels = defaultdict(list); material_records = []; variant_ids = defaultdict(set); hosts = defaultdict(set)
        for p in mesh.polygons:
            channel = _attr_face_value(mesh, "pcg_channel_id", p)
            variant = _attr_face_value(mesh, "pcg_variant_id", p)
            host = _attr_face_value(mesh, "pcg_host_id", p, _attr_face_value(mesh, "pcg_anchor_id", p))
            co = [tuple(round(float(c), 6) for c in mesh.vertices[i].co) for i in p.vertices]
            # Local face edge-vector shape ignores translation, including mere
            # raising of an unchanged chimney. Subdivisions and frames change it.
            origin = co[0]
            local = sorted(tuple(round(v[k]-origin[k], 6) for k in range(3)) for v in co)
            channels[channel].append(local)
            variant_ids[channel].add(variant); hosts[channel].add(host)
            mat = mesh.materials[p.material_index] if p.material_index < len(mesh.materials) else None
            material_records.append((mat.name if mat else None, tuple(mat.diffuse_color) if mat else None, co))
        return {"geometry_hash": _geometry_hash(mesh), "appearance_hash": _hash(material_records),
                "channels": {str(c): {"shape_hash": _hash(sorted(records)), "face_count": len(records),
                                      "variant_ids": sorted(variant_ids[c]), "host_ids": sorted(hosts[c])}
                             for c, records in channels.items()},
                "attrs": {a.name: {"domain": a.domain, "type": a.data_type} for a in mesh.attributes},
                "bounds": [[min(float(v.co[k]) for v in mesh.vertices) for k in range(3)],
                           [max(float(v.co[k]) for v in mesh.vertices) for k in range(3)]] if mesh.vertices else None}
    finally:
        ev.to_mesh_clear()


def _compact(audit):
    result = {k: v for k, v in audit.items() if k not in {"components", "entrance_faces", "material_name_face_counts"}}
    comps = audit.get("components", [])
    if comps:
        result["component_summary"] = {"count": len(comps), "min_volume": min(c["signed_volume"] for c in comps),
                                       "nonmanifold_edges": sum(c["nonmanifold_edges"] for c in comps),
                                       "max_genus": max((2-c["euler_characteristic"])/2 for c in comps)}
    return result


class Checks:
    def __init__(self):
        self.tests = []; self.cases = []

    def check(self, name, value, evidence=None):
        self.tests.append({"name": name, "passed": bool(value), "evidence": evidence})
        if not value:
            print("__PCGV_FAIL__ " + name, flush=True)

    def probe(self, name, obj, modifier, router, params, outputs=("Shell", "Details", "Geometry")):
        record = {"name": name, "object": obj.name, "parameters": params, "outputs": {}}
        for output in outputs:
            with router.use(obj, modifier, output, params):
                audit = audit_mesh(obj, output)
                appearance = _appearance(obj)
            self.check(name + "/" + output + "/closed", not audit["errors"], audit["errors"])
            record["outputs"][output] = dict(audit=_compact(audit), appearance=appearance)
        self.cases.append(record)
        print("__PCGV_CASE__ " + name, flush=True)
        return record["outputs"]


def _reachable(tree):
    groups, objects = {}, {}
    def visit(group):
        if group.name in groups:
            return
        groups[group.name] = group
        for n in group.nodes:
            if n.bl_idname == "GeometryNodeGroup" and n.node_tree:
                visit(n.node_tree)
            if n.bl_idname == "GeometryNodeObjectInfo":
                obj = n.inputs["Object"].default_value
                if obj:
                    objects[obj.name] = obj
    visit(tree)
    return groups, objects


def _limits(raw):
    if isinstance(raw, dict) and "min" in raw and "max" in raw:
        return raw["min"], raw["max"]
    if isinstance(raw, (list, tuple)) and len(raw) == 2 and all(isinstance(x, (int, float)) for x in raw):
        return tuple(raw)
    return None


def _recipe(tree, pid):
    return next(n.node_tree for n in tree.nodes if n.bl_idname == "GeometryNodeGroup" and n.name.startswith(str(pid) + " /"))


def _roof_clearance(obj, width, depth, height):
    dg = refresh(obj); ev = obj.evaluated_get(dg); mesh = ev.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
    try:
        ids = {i for p in mesh.polygons if _attr_face_value(mesh, "pcg_channel_id", p) == 3 for i in p.vertices}
        if not ids:
            return {"passed": False, "reason": "no roof service geometry"}
        points = [mesh.vertices[i].co for i in ids]
        return {"passed": all(abs(v.x) <= width/2-.75+1e-4 and abs(v.y) <= depth/2-.75+1e-4 and v.z >= height-.0001 for v in points),
                "service_vertex_count": len(points), "minimum_edge_clearance": min(min(width/2-abs(v.x), depth/2-abs(v.y)) for v in points),
                "minimum_z": min(v.z for v in points)}
    finally:
        ev.to_mesh_clear()


def verify(group_name, scene_name):
    v = Checks()
    scene = bpy.data.scenes.get(scene_name); tree = bpy.data.node_groups.get(group_name)
    if scene is None or tree is None:
        raise AssertionError("Missing active scene/group")
    bpy.context.window.scene = scene
    sockets = interface_sockets(tree)
    for name in ("Profile", "Width", "Depth", "Floor Height", "Floors", "Seed", "Details", "Variation"):
        v.check("interface/" + name, name in sockets)
    v.check("interface/no_landmark_parameters", not {"Crown Opening", "Taper"}.intersection(sockets))
    nodes, errors = audit_node_trees(tree)
    v.check("graph/valid_links", not errors, errors)
    reachable, source_objects = _reachable(tree)
    tokens = ("swfc", "shanghai", "portalcrown", "arccutcurtain")
    invalid = [name for name in (*reachable, *source_objects) if any(t in name.lower() for t in tokens)]
    v.check("graph/no_excluded_landmark_dependency", not invalid, invalid)
    patches = [o.name for o in source_objects.values() if o.get("pcg_geometry_role") in {"open_boundary_wallpatch", "open_boundary_wall_patch"}]
    # Any shell replacement source must belong to the continuous body path,
    # rather than be copied over an existing opaque wall as a closed detail.
    patches.extend(o.name for o in source_objects.values() if o.get("pcg_part_key") in {"BR_SashWallPatch", "EA_CurtainWallPatch"})
    v.check("graph/no_overlaid_open_wall_patches", not patches, sorted(set(patches)))
    v.check("graph/no_runtime_handlers", not [h.__module__ for h in bpy.app.handlers.depsgraph_update_post if "pcg" in h.__module__.lower()])
    manifest = json.loads(scene.get("pcgv_manifest_json", "{}"))
    v.check("registry/six_ordinary_profiles", [p.get("label") for p in manifest.get("active_profiles", [])] == list(LABELS))
    standard = {o.get("pcg_part_key"): o for o in bpy.data.objects if o.type == "MESH" and o.get("pcg_part_schema") == 2}
    v.check("parts/33_standardized_assets", len(standard) == 33, sorted(standard))
    v.check("parts/13_installation_families", len({o.get("pcgv_legacy_family") for o in standard.values()}) == 13)
    anchors = [o for o in bpy.data.objects if o.parent in set(standard.values()) and o.get("pcg_anchor_role")]
    v.check("parts/132_installation_anchors", len(anchors) == 132, len(anchors))
    for key, obj in standard.items():
        topo = topology_record(obj)
        v.check("part/"+key+"/closed", topo["finite"] and not topo["nonmanifold_edges"] and not topo["degenerate_faces"] and not topo["loose_vertices"] and all(c["signed_volume"] > 1e-10 for c in topo["components"]))
        v.check("part/"+key+"/identity", tuple(obj.location) == (0.,)*3 and tuple(obj.scale) == (1.,)*3 and tuple(obj.rotation_euler) == (0.,)*3)
        v.check("part/"+key+"/host_contract", len([a for a in anchors if a.parent == obj]) == 4 and obj.get("pcgv_host_plane") == 0.)
        rec = json.loads(obj["pcg_part_catalog_json"])
        v.check("part/"+key+"/no_opaque_wall_backdrop", rec.get("opaque_wall_backdrop") is False and rec.get("opening_patch") is None)
        v.check("part/"+key+"/ordinary_provenance", rec.get("active_reference") is True and not any(t in json.dumps(rec.get("source_evidence", {})).lower() for t in ("swfc", "shanghai")))
    router = OutputRouter(tree)
    try:
        for pid, label in enumerate(LABELS):
            obj = scene.objects.get("PCGV_" + label)
            if obj is None:
                raise AssertionError("Missing active sample " + label)
            mod = next(m for m in obj.modifiers if m.type == "NODES" and m.node_group == tree)
            recipe = _recipe(tree, pid)
            supported = json.loads(recipe.get("supported_inputs", recipe.get("pcg_supported_inputs_json", "{}")))
            baseline = {n: modifier_value(mod, s) for n, s in sockets.items()}
            variations = []
            for seed in SEEDS:
                variations.append(v.probe(label+"/seed"+str(seed), obj, mod, router, {"Seed": seed, "Variation": True}))
            shell_hashes = [r["Shell"]["appearance"]["geometry_hash"] for r in variations]
            exterior_hashes = [r["Details"]["appearance"]["geometry_hash"] for r in variations]
            v.check(label+"/seed/fixed_structural_boundary", len(set(shell_hashes)) == 1, shell_hashes)
            v.check(label+"/seed/multiple_geometric_exteriors", len(set(exterior_hashes)) >= 3, len(set(exterior_hashes)))
            all_channels = {c for r in variations for c in r["Details"]["appearance"]["channels"] if c != "0"}
            changed_channels = {}
            for channel in sorted(all_channels):
                signatures = [(r["Details"]["appearance"]["channels"].get(channel) or {}).get("shape_hash") for r in variations]
                variants = [(r["Details"]["appearance"]["channels"].get(channel) or {}).get("variant_ids") for r in variations]
                if len(set(signatures)) > 1:
                    changed_channels[channel] = {"distinct_local_shape_hashes": len(set(signatures)), "variant_sequences": variants}
            v.check(label+"/seed/categorical_geometry_channels", len(changed_channels) >= 2, changed_channels)
            v.check(label+"/seed/coherent_material_variants", len({r["Details"]["appearance"]["appearance_hash"] for r in variations}) >= 3)
            repeated = v.probe(label+"/seed99-repeat", obj, mod, router, {"Seed": 99, "Variation": True}, outputs=("Shell", "Details"))
            for output in ("Shell", "Details"):
                v.check(label+"/repeat/"+output, repeated[output]["appearance"] == variations[-1][output]["appearance"])
            frozen_a = v.probe(label+"/variation-disabled-seed7", obj, mod, router, {"Seed": 7, "Variation": False}, outputs=("Shell", "Details"))
            frozen_b = v.probe(label+"/variation-disabled-seed41", obj, mod, router, {"Seed": 41, "Variation": False}, outputs=("Shell", "Details"))
            for output in ("Shell", "Details"):
                v.check(label+"/disabled_seed_independence/"+output, frozen_a[output]["appearance"] == frozen_b[output]["appearance"])
            off = v.probe(label+"/optional-details-disabled", obj, mod, router, {"Details": False}, outputs=("Shell", "Details", "Geometry"))
            v.check(label+"/details_switch/body_retained", off["Shell"]["appearance"]["geometry_hash"] == variations[0]["Shell"]["appearance"]["geometry_hash"])
            if pid < 4:
                v.check(label+"/details_switch/essential_roof_retained", off["Details"]["audit"]["faces"] > 0)
            else:
                v.check(label+"/details_switch/attachments_disabled", off["Details"]["audit"]["faces"] == 0)
            # Probe genuinely supported dimensional/repetition inputs, avoid
            # asserting invented controls such as Units on detached cottages.
            live = {}
            for parameter, entry in supported.items():
                limits = _limits(entry)
                if parameter not in sockets or limits is None or limits[0] == limits[1] or parameter == "Seed":
                    continue
                value = baseline[parameter]
                candidate = limits[0] if value != limits[0] else limits[1]
                live[parameter] = candidate
            if pid in (0, 2):
                # Width is expressed indirectly by documented unit_frontage.
                live["Width"] = float(baseline["Width"]) * 1.12
            altered = v.probe(label+"/live-supported-dimensions", obj, mod, router, live, outputs=("Shell", "Details"))
            v.check(label+"/dimensions/live_boundary", altered["Shell"]["appearance"]["geometry_hash"] != variations[0]["Shell"]["appearance"]["geometry_hash"], live)
            for parameter, candidate in live.items():
                measured = v.probe(label+"/live-input/"+parameter, obj, mod, router, {parameter: candidate}, outputs=("Shell", "Details"))
                v.check(label+"/input_acts/"+parameter,
                        any(measured[o]["appearance"]["geometry_hash"] != variations[2][o]["appearance"]["geometry_hash"] for o in ("Shell", "Details")),
                        {"value": candidate})
            low, high = {}, {}
            for parameter, entry in supported.items():
                limits = _limits(entry)
                if parameter not in sockets or limits is None or parameter == "Seed":
                    continue
                low[parameter] = limits[0]-10; high[parameter] = limits[1]+10
            if low:
                lower = v.probe(label+"/clamp-low", obj, mod, router, low, outputs=("Shell", "Details"))
                upper = v.probe(label+"/clamp-high", obj, mod, router, high, outputs=("Shell", "Details"))
                for side, measured, bound in ((0, lower, "minimum"), (1, upper, "maximum")):
                    expected = {name: _limits(supported[name])[side] for name in low}
                    bounded = v.probe(label+"/documented-"+bound, obj, mod, router, expected, outputs=("Shell",))
                    v.check(label+"/clamp_matches_documented_"+bound,
                            measured["Shell"]["appearance"]["geometry_hash"] == bounded["Shell"]["appearance"]["geometry_hash"], expected)
            if pid in (0, 2):
                unit_probe = v.probe(label+"/actual-unit-repetition", obj, mod, router, {"Units": 2 if baseline["Units"] != 2 else 3}, outputs=("Shell", "Details"))
                v.check(label+"/units/live_repetition", unit_probe["Shell"]["appearance"]["geometry_hash"] != variations[0]["Shell"]["appearance"]["geometry_hash"])
            if pid >= 4:
                for seed in (7, 20, 41):
                    with router.use(obj, mod, "Details", {"Seed": seed}):
                        clearance = _roof_clearance(obj, baseline["Width"], baseline["Depth"], baseline["Floors"]*baseline["Floor Height"])
                    v.check(label+"/roof_host_clearance/seed"+str(seed), clearance["passed"], clearance)
    finally:
        router.close()
    summary = []
    for label in LABELS:
        seed_names = {label+"/seed"+str(seed) for seed in SEEDS}
        records = [c for c in v.cases if c["name"] in seed_names]
        summary.append({"profile": label, "seeds": len(records),
                        "distinct_shell_geometry": len({c["outputs"]["Shell"]["appearance"]["geometry_hash"] for c in records}),
                        "distinct_exterior_geometry": len({c["outputs"]["Details"]["appearance"]["geometry_hash"] for c in records}),
                        "distinct_exterior_appearance": len({c["outputs"]["Details"]["appearance"]["appearance_hash"] for c in records})})
    return {"schema": 2, "file": bpy.data.filepath,
            "file_sha256": hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "seeds": list(SEEDS), "passed": all(t["passed"] for t in v.tests), "test_count": len(v.tests),
            "failure_count": sum(not t["passed"] for t in v.tests), "tests": v.tests, "cases": v.cases,
            "profile_summary": summary,
            "limitations": ["Independent closed attachments may have authored support contacts; this is not a universal intersection solver.",
                            "Low-rise types retain their accepted four body topologies; categorical exterior choices do not imply arbitrary footprint synthesis."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report", required=True)
    p.add_argument("--group", default="PCG_Building_Variants")
    p.add_argument("--scene", default="PCG_Variation_Lab")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    try:
        report = verify(a.group, a.scene)
    except Exception as exc:
        report = {"passed": False, "error": repr(exc), "traceback": traceback.format_exc()}
    path = Path(a.report).resolve(); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("__PCGV_VALIDATION__"+json.dumps({k: report.get(k) for k in ("passed", "test_count", "failure_count", "error")}), flush=True)
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
