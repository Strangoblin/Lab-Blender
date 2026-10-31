"""Independently reopen and audit the six fixed batch-2 exterior references.

Never saves or repairs Blender data. Checks actual meshes and ray-probed spaces;
it does not certify architectural engineering, arbitrary collisions or PCG seeds.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_architecture_references as audit

EXPECTED = {"EA_JP_L_COURT_HOUSE", "BR_COURTYARD_APARTMENT", "EA_PODIUM_SINGLE_TOWER",
            "BR_SEMI_DETACHED", "EA_JP_DOGLEG_APARTMENT", "BR_MODERNIST_SLAB_TOWER"}
PROTECTED = ("Library.blend", "Data/261006-PCG/261006-PCG.blend",
             "Data/261006-PCG/references/261006-PCG-References.blend")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geometry_tree(objects, root):
    points, triangles = [], []
    inverse = root.matrix_world.inverted()
    for obj in objects:
        obj.data.calc_loop_triangles()
        base = len(points)
        transform = inverse @ obj.matrix_world
        points.extend(transform @ v.co for v in obj.data.vertices)
        triangles.extend(tuple(base + i for i in t.vertices) for t in obj.data.loop_triangles)
    return BVHTree.FromPolygons(points, triangles, all_triangles=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True)
    parser.add_argument("--build-receipt", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Reopen the saved reference in an independent background process")
    source = Path(bpy.data.filepath).resolve()
    before = sha(source)
    receipt = json.loads((ROOT / args.build_receipt).read_text(encoding="utf-8"))
    checks = audit.Checks()
    checks.add("Saved source matches exact build bytes", before == receipt["sha256"])
    checks.add("No linked source libraries or image dependencies", not bpy.data.libraries and not
               any(i.source != "GENERATED" and i.name not in {"Render Result", "Viewer Node"} for i in bpy.data.images))
    checks.add("No runtime Geometry Nodes generators", not bpy.data.node_groups and
               not any(m.type == "NODES" for o in bpy.data.objects for m in o.modifiers))
    overview = bpy.data.scenes.get("PCG_Batch2_Overview")
    checks.add("Overview exists", overview is not None)
    records = json.loads(overview.get("reference_catalog_json", "[]")) if overview else []
    checks.add("Six unique expected type recipes", len(records) == 6 and
               {r["metadata"]["prototype_id"] for r in records} == EXPECTED)
    checks.add("Three pilots precede three companion types", sorted(r["order"] for r in records) == list(range(1, 7)) and
               all(r["pilot"] == (r["order"] <= 3) for r in records))
    # Register the current IDs only in this disposable auditing process.
    audit.PROTOTYPES.update({pid: {} for pid in EXPECTED})
    meshes, prototypes = [], []
    for record in records:
        pid = record["metadata"]["prototype_id"]
        scene = bpy.data.scenes.get(record["scene"])
        if scene is None:
            checks.add(pid + ": native scene exists", False)
            continue
        bpy.context.window.scene = scene
        bpy.context.view_layer.update()
        root = bpy.data.objects.get(record["root"])
        objects = [bpy.data.objects.get(n) for n in record["parts"]]
        checks.add(pid + ": all documented source parts exist", bool(objects) and all(objects))
        if root is None or not all(objects):
            continue
        checks.add(pid + ": metre scale and unscaled source root", scene.unit_settings.system == "METRIC" and
                   abs(scene.unit_settings.scale_length - 1) < 1e-8 and all(abs(v - 1) < 1e-8 for v in root.scale))
        checks.add(pid + ": dedicated parented semantic collection", all(o.parent == root and
                   o.type == "MESH" and o in scene.objects.values() and o.get("prototype_id") == pid and
                   record["collection"] in {c.name for c in o.users_collection} for o in objects))
        metadata = json.loads(root.get("reference_metadata_json", "{}"))
        checks.add(pid + ": provenance and adaptation relationship records", metadata == record["metadata"] and
                   bool(metadata.get("sources")) and bool(metadata.get("estimated_dimensions")) and
                   bool(metadata.get("relationships")) and bool(metadata.get("adaptation_constraints")))
        checks.add(pid + ": original fixed research scope", "reference_scope" in root and root.library is None)
        shells = [o for o in objects if o.get("geometry_role") == "shell"]
        checks.add(pid + ": continuous single exterior envelope", len(shells) == 1)
        checks.add(pid + ": real recessed opening panels", shells and
                   sum(o.get("closed_opening_count", o.get("opening_count", 0)) for o in shells) >= 4 and
                   any(p.material_index in (5, 6) for o in shells for p in o.data.polygons))
        for obj in objects:
            meshes.append(audit.mesh_audit(obj, checks))
        tree = geometry_tree(objects, root)
        probes = metadata.get("geometry_probes", [])
        checks.add(pid + ": spatial probes documented", len(probes) >= 3)
        observed = []
        for probe in probes:
            direction = Vector(probe["direction"]).normalized()
            position, normal, index, distance = tree.ray_cast(Vector(probe["origin"]), direction, probe["distance"])
            hit = position is not None
            valid = probe["expectation"] in ("clear", "hit")
            passed = valid and hit == (probe["expectation"] == "hit")
            result = dict(probe, actual_hit=hit, actual_distance=distance,
                          actual_position=list(position) if hit else None)
            checks.add(pid + ": " + probe["name"], passed, result)
            observed.append(result)
        prototypes.append(dict(prototype_id=pid, meshes=len(objects), shells=len(shells), probes=observed))
    if overview:
        displays = [o for o in overview.objects if o.get("source_prototype")]
        checks.add("Overview contains six documented collection instances", len(displays) == 6 and
                   {o.get("source_prototype") for o in displays} == EXPECTED and
                   all(o.instance_type == "COLLECTION" and o.get("display_only_scale", 0) > 0 for o in displays))
        checks.add("Overview declares display scaling", "Display instances" in overview.get("display_scale", ""))
    protected = {p: sha(ROOT / p) for p in PROTECTED}
    checks.add("Existing PCG, first references and Library have unchanged disk hashes",
               protected == receipt["protected_before"] == receipt["protected_after"], protected)
    checks.add("Validation did not save or modify source file", sha(source) == before)
    report = dict(file=source.relative_to(ROOT).as_posix(), sha256=before,
                  checked_utc=datetime.now(timezone.utc).isoformat(),
                  passed=not checks.failed, total=len(checks.results),
                  passed_count=len(checks.results) - len(checks.failed), failed=checks.failed,
                  prototypes=prototypes, meshes=meshes, checks=checks.results,
                  total_triangles=sum(m["triangles"] for m in meshes), protected=protected,
                  scope="Fixed original exterior references; finite named spatial rays; no arbitrary collision, engineering or PCG seed certification")
    path = (ROOT / args.report).resolve()
    if not path.is_relative_to((ROOT / "Data/261006-PCG/reports").resolve()) or path.suffix != ".json":
        raise RuntimeError("Reports must be JSON inside the PCG reports folder")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__BATCH2_AUDIT__" + json.dumps(dict(passed=report["passed"], checks=report["total"],
                                             failed=len(checks.failed), triangles=report["total_triangles"])))
    if checks.failed:
        for failure in checks.failed:
            print("FAILED " + json.dumps(failure, ensure_ascii=False))
        raise RuntimeError("Batch-2 reference audit failed")


if __name__ == "__main__":
    main()
