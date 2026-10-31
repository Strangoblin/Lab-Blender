"""Index accepted PCG images without re-rendering or claiming a fresh review.

Stdlib-only. Run from any working directory; all evidence paths are project-relative.
Original release manifests and image hashes remain authoritative and are checked
before writing the new, deterministic index. No Blender file is modified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
PACKAGE = "Data/261006-PCG"
DEFAULT_OUTPUT = f"{PACKAGE}/baselines/refactor-step1/observations.json"
SETS = (
    {
        "key": "batch1_two_layers",
        "preview": "two-layers",
        "binding": "backups/261006-PCG_before-type-style_29028bfa.blend",
        "sha256": "29028bfa4b201561e5a93cdc89668daa0dab62ad631502421c8d4d14cc074b10",
        "report": "261006-PCG.two-layers.validation-r2.json",
        "confirmation": "261006-PCG.two-layers.formal-confirmation.json",
        "profile_to_recipe": {0: 0, 1: 1, 2: 3, 3: 4, 4: 8, 5: 10},
        "image_count": 24,
        "scope": "Six first-batch recipes: isolated surface and middle seed rows, each in material and gray. First References is a surface study, not this middle baseline.",
    },
    {
        "key": "batch2_middle_v2",
        "preview": "batch2-middle-v2-r3",
        "binding": "references/261011-PCG-References.blend",
        "sha256": "0ebbc175c6694f9f5abceedc8f000133767cec07827e9b88eb89a185e27c9329",
        "report": "261011-PCG.middle-v2.validation-r3.json",
        "confirmation": "261011-PCG.middle-v2.formal-confirmation.json",
        "profile_to_recipe": {0: 5, 1: 6, 2: 11, 3: 2, 4: 7, 5: 9},
        "image_count": 24,
        "scope": "Six second-batch recipes: three representative legal middle states and isolated surface seed rows, material and gray. Rear/interior galleries, stairs and hidden contacts are partly occluded.",
    },
    {
        "key": "unified_classification",
        "preview": "type-style-r2",
        "binding": "261006-PCG.blend",
        "sha256": "5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d",
        "report": "261006-PCG.type-style.validation-r2.json",
        "confirmation": "261006-PCG.type-style.formal-confirmation.json",
        "profile_to_recipe": {},
        "image_count": 8,
        "scope": "Twelve saved default classification specimens, three category rows plus overview, material and gray. This set does not newly certify all middle/surface combinations.",
    },
)


def read_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def reference(relative: str) -> dict:
    path = ROOT / relative
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"path": relative, "sha256": digest.hexdigest(), "size_bytes": path.stat().st_size}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def review_pointers(review: dict, image_path: str) -> list[str]:
    pointers = []
    if image_path in review.get("observed", []):
        pointers.append("/observed")
    nested = review.get("reviews", [])
    entries = nested.items() if isinstance(nested, dict) else enumerate(nested)
    for key, item in entries:
        if image_path in item.get("observed", []):
            require(item.get("passed") is True, f"Unaccepted nested review: {image_path}")
            pointers.append(f"/reviews/{key}/observed")
    return pointers


def collect_set(spec: dict) -> dict:
    prefix = f"{PACKAGE}/previews/{spec['preview']}"
    manifest_path = f"{prefix}/views.json"
    review_path = f"{prefix}/visual-review.json"
    report_path = f"{PACKAGE}/reports/{spec['report']}"
    confirmation_path = f"{PACKAGE}/reports/{spec['confirmation']}"
    manifest = read_json(manifest_path)
    review = read_json(review_path)
    report = read_json(report_path)
    confirmation = read_json(confirmation_path)
    expected_sha = spec["sha256"]
    source = reference(manifest["source"])
    binding = reference(f"{PACKAGE}/{spec['binding']}")
    require(source["sha256"] == expected_sha == binding["sha256"], f"Source changed: {spec['key']}")
    for label, document in (("manifest", manifest), ("review", review), ("report", report), ("confirmation", confirmation)):
        require(document["source_sha256"] == expected_sha, f"Wrong {label} source: {spec['key']}")
    for label, document in (("review", review), ("report", report), ("confirmation", confirmation)):
        require(document.get("passed") is True, f"Unaccepted {label}: {spec['key']}")
    require(len(manifest["views"]) == spec["image_count"], f"Wrong image count: {spec['key']}")
    views = []
    for index, view in enumerate(manifest["views"]):
        image = reference(view["file"])
        require(view["source_sha256"] == expected_sha, f"Wrong image source: {view['file']}")
        require(review["image_sha256"].get(image["path"]) == image["sha256"], f"Image changed: {view['file']}")
        if "file_sha256" in view:
            require(view["file_sha256"] == image["sha256"], f"View hash mismatch: {view['file']}")
        pointers = review_pointers(review, image["path"])
        require(bool(pointers), f"Image not actually observed in accepted review: {image['path']}")
        recipes = ([spec["profile_to_recipe"][view["profile"]]] if "profile" in view else view["ids"])
        views.append({
            **image,
            "source_view_pointer": f"/views/{index}",
            "source_review_pointers": pointers,
            "recipe_ids": recipes,
            "layer": view.get("layer", "saved_classification_defaults"),
            "mode": view["mode"],
            "sample_count": len(view["samples"]),
            "sample_seeds": [sample["seed"] for sample in view["samples"] if "seed" in sample],
            "source_sha256": expected_sha,
        })
    require(len({view["path"] for view in views}) == len(views), f"Duplicate image: {spec['key']}")
    original = {
        "passed": review["passed"],
        "timestamp": review.get("reviewed_at", review.get("at")),
        "method": review.get("review_method", review.get("method", "Original per-reviewer actual image inspection; see source review.")),
        "limitations": review.get("limitations", []),
    }
    if original["timestamp"] is None:
        original["timestamp_status"] = "not_recorded_in_original_aggregate"
    return {
        "key": spec["key"],
        "source": source,
        "source_binding": binding,
        "view_manifest": reference(manifest_path),
        "visual_review": reference(review_path),
        "geometry_report": reference(report_path),
        "formal_confirmation": reference(confirmation_path),
        "coverage": {
            "image_count": len(views),
            "recipe_ids": sorted({recipe for view in views for recipe in view["recipe_ids"]}),
            "scope": spec["scope"],
            "exhaustive": False,
            "fresh_visual_inspection": False,
        },
        "original_review": original,
        "views": views,
    }


def collect() -> dict:
    return {
        "schema": "pcg.refactor.observation-baseline/v1",
        "date": "2026-10-12",
        "mode": "existing_accepted_evidence_inventory",
        "saved_blend": False,
        "fresh_visual_inspection": False,
        "scope": "Reuse exact accepted source/image bytes and original visual decisions; JSON pointers retain full view parameters, states, cameras and review findings without copying historical reports.",
        "total_images": sum(spec["image_count"] for spec in SETS),
        "evidence_sets": [collect_set(spec) for spec in SETS],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Project-relative JSON path within the PCG baselines directory")
    args = parser.parse_args()
    target = (ROOT / args.output).resolve()
    require(target.is_relative_to(ROOT / PACKAGE / "baselines"), "Output must remain inside the PCG baselines directory")
    require(target.suffix.lower() == ".json", "Output must be a JSON index")
    result = collect()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": target.relative_to(ROOT).as_posix(), "total_images": result["total_images"], "fresh_visual_inspection": False}))


if __name__ == "__main__":
    main()
