"""Meaningful negative controls for the offline PCG baseline verifier.

Mutations affect in-memory copies only. No Blender process or source rewrite.
Run with --report to record which tampering was rejected.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parents[2]
VERIFIER = ROOT / ".agents/agents/blender-agent/scripts/pcg/qa/verify_baseline.py"
spec = importlib.util.spec_from_file_location("pcg_verify_baseline", VERIFIER)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
BASELINE = module.DEFAULT_BASELINE


class EditedDocuments(module.Verification):
    def __init__(self, relative, mutate):
        super().__init__(ROOT)
        self.relative, self.mutate = relative, mutate

    def read(self, relative):
        document = super().read(relative)
        if relative == self.relative:
            document = deepcopy(document)
            self.mutate(document)
        return document


def run_controls() -> dict:
    registry = json.loads((ROOT / module.DEFAULT_REGISTRY).read_text(encoding="utf-8"))
    behavior = json.loads((ROOT / BASELINE / "behavior.json").read_text(encoding="utf-8"))
    results = []

    def reject(name, relative, mutate, operation, expected_failure):
        verification = EditedDocuments(relative, mutate)
        verification.section(name, lambda: operation(verification))
        failed = [record["name"] for record in verification.checks if not record["passed"]]
        results.append({"name": name, "passed": expected_failure in failed,
                        "expected_failure": expected_failure, "actual_failures": failed})

    reject("reassigned_recipe_id", module.DEFAULT_REGISTRY,
           lambda document: document["recipes"][0].update(id=99),
           lambda verification: module.verify_registry(verification, module.DEFAULT_REGISTRY),
           "registry/12_stable_recipe_tuples")
    reject("removed_legal_state_fixture", BASELINE + "/behavior.json",
           lambda document: document["fixtures"].pop(),
           lambda verification: module.verify_behavior(verification, BASELINE, registry),
           "behavior/all_declared_states/batch1")
    reject("forged_default_geometry_fingerprint", BASELINE + "/behavior.json",
           lambda document: document["fixtures"][0]["outputs"]["Geometry"].update(geometry_sha256="0" * 64),
           lambda verification: module.verify_behavior(verification, BASELINE, registry),
           "behavior/fixture/0/default/accepted_exact/Geometry")

    def forge_host_attribute(document):
        hosts = document["fixtures"][0]["outputs"]["Hosts"]["attributes"]
        field = next(value for key, value in hosts.items() if key.startswith("pcg")
                     and not key.startswith("pcg_catalog_") and value["data_type"] == "INT")
        field["values"][0] += 1

    reject("forged_host_semantics", BASELINE + "/behavior.json", forge_host_attribute,
           lambda verification: module.verify_behavior(verification, BASELINE, registry),
           "behavior/fixture/0/default/Hosts/legacy_semantic_projection")
    reject("forged_performance_summary", BASELINE + "/performance.json",
           lambda document: document["recipes"][0]["timings"]["forced_same_parameters"].update(median=999),
           lambda verification: module.verify_performance(verification, BASELINE, registry, behavior),
           "performance/recipe/0/forced_same_parameters/statistics")
    reject("forged_observed_image_hash", BASELINE + "/observations.json",
           lambda document: document["evidence_sets"][0]["views"][0].update(sha256="0" * 64),
           lambda verification: module.verify_observations(verification, BASELINE),
           "observations/batch1_two_layers/image/0/bytes")
    with tempfile.TemporaryDirectory(prefix="pcg-baseline-verifier-") as directory:
        root = Path(directory)
        source = root / "frozen.py"
        source.write_bytes(b"raise RuntimeError('must not execute')\nROWS = ((1, 2),)\n")
        no_execution = module.literal_assignment(source, "ROWS") == ((1, 2),)
        binding = module.Verification(root)
        binding.binding("altered_file", {"path": "frozen.py", "sha256": "0" * 64})
        results.append({"name": "altered_frozen_file_bytes", "passed": binding.result()["passed"] is False})
        results.append({"name": "literal_source_read_does_not_execute", "passed": no_execution})
        rejected = []
        for path in ("../escape", "C:/outside", "/absolute", "nested\\windows.py"):
            try:
                module.repository_path(root, path)
            except ValueError:
                rejected.append(path)
        results.append({"name": "reject_path_escape", "passed": len(rejected) == 4})
    return {"schema": "pcg.refactor.baseline-negative-controls/v1",
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "scope": "In-memory tampering and temporary-file controls; accepted evidence unchanged.",
            "verifier": {"path": VERIFIER.relative_to(ROOT).as_posix(), "sha256": module.sha256(VERIFIER)},
            "passed": all(result["passed"] for result in results), "controls": results,
            "total": len(results), "pass_count": sum(result["passed"] for result in results)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    arguments = parser.parse_args()
    report = run_controls()
    if arguments.report:
        arguments.report.parent.mkdir(parents=True, exist_ok=True)
        arguments.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("passed", "total", "pass_count")}))
    if not report["passed"]:
        print(json.dumps(report["controls"], indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
