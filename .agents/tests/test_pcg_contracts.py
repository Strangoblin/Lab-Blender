"""Offline contract checks; native field/material behavior has separate lab QA."""
import ast
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
PCG = ROOT / ".agents/agents/blender-agent/scripts/pcg"
SPEC = importlib.util.spec_from_file_location("pcg_legacy_contract_test", PCG / "adapters/legacy.py")
LEGACY = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = LEGACY
SPEC.loader.exec_module(LEGACY)


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = LEGACY.load_contracts()
        cls.registry = LEGACY.load_registry()

    def old_host(self):
        return {"host_id": 101, "host_role": 1, "unit_id": 2, "floor_id": 1,
                "facade_id": 0, "semantic_slot": 4, "orientation": (0, 0, 1.57),
                "nominal_size": (1.2, 0.2, 1.6), "support_id": -1, "opening_id": 7,
                "roof_plane_id": -1, "clearance": 0.15, "allowed_family": 2,
                "pcg_role": 1, "pcgs_palette": 2, "pcgv_expression": 1}

    def new_host(self, role=1, identity=42):
        return {"pcg2_host_id": identity, "pcg2_host_role": role,
                "pcg2_orientation": (0, 0, 0), "pcg2_nominal_size": (1.4, 0.2, 1.8),
                "pcg2_position": (0, -4.0, 2.5)}

    def layout(self):
        return {"wing": 2, "facade": 3, "unit": 1, "floor": 0, "semantic_slot": 5}

    def test_public_output_membership_is_unchanged(self):
        self.assertEqual([s["name"] for s in self.contract["public_outputs"]],
                         ["Geometry", "Shell", "Details", "Body Shell", "Essential Structure", "Surface", "Hosts", "Resolved State"])
        self.assertEqual(self.contract["assembly_membership"]["Details"], ["Essential Structure", "Surface"])
        self.assertEqual(self.contract["assembly_membership"]["Surface"], ["Required Surface", "Optional Surface"])
        self.assertEqual(self.contract["material"]["explicit_socket_type"], "NodeSocketMaterial")
        self.assertTrue(self.contract["material"]["cap_material_required"])

    def test_descriptor_domains_and_integer_addresses(self):
        hosts = self.contract["descriptors"]["hosts.v1"]
        expected = ["pcg_core_" + name for name in ("recipe_id", "wing", "facade", "unit", "floor", "semantic_slot", "role")]
        self.assertEqual(hosts["address_fields"], expected)
        fields = {a["name"]: a for a in hosts["required_attributes"]}
        for name in expected:
            self.assertEqual(fields[name]["data_type"], "INT")
            self.assertEqual(fields[name]["domain"], "POINT")
            self.assertEqual(fields[name]["unknown_value"], -1)
        self.assertEqual(self.contract["descriptors"]["state.v1"]["domain"], "POINT")
        self.assertTrue(all(s["force_non_field"] for s in self.contract["parameter_sockets"]))
        self.assertFalse(self.contract["prototype_profile"]["production_migration"])

    def test_all_recipe_scopes_match_registry_and_observed_roles(self):
        scopes = self.contract["legacy_adapters"]["recipe_scopes"]
        self.assertEqual({s["recipe_id"] for s in scopes}, set(range(12)))
        for row, scope in zip(self.registry["recipes"], scopes):
            self.assertEqual((row["id"], row["batch"], row["source_id"], row["host_schema"]),
                             (scope["recipe_id"], scope["batch"], scope["source_id"], scope["host_schema"]))
            observed = {str(n["value"]["default"]) for n in row["host_contract"]["observed_role_attribute_nodes"] if "default" in n["value"]}
            self.assertTrue(observed.issubset(scope["role_map"]))
        self.assertEqual(scopes[7]["role_map"]["4"], 9)  # dogleg stairs; first-batch 4 is balcony rail
        self.assertEqual(scopes[11]["role_map"]["6"], 10)  # podium terrace; first-batch 6 is roof service

    def test_adapter_has_no_frozen_business_or_blender_imports(self):
        tree = ast.parse((PCG / "adapters/legacy.py").read_text(encoding="utf-8"))
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(n.name for n in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.append(node.module)
        self.assertEqual(set(imports), {"dataclasses", "json", "math", "pathlib", "typing"})

    def test_public_parameters_map_without_clamping_or_resetting(self):
        requested = {"Width": 123.0, "Depth": 99.0, "Floors": 1, "Floor Height": 3.200000047683716,
                     "Roof Height": 0.1, "Units": 8, "Surface Seed": 7, "Structure Seed": 2}
        batch2 = LEGACY.source_parameters(2, requested)
        self.assertEqual(batch2["Building Type"], 3)
        self.assertEqual(batch2["Footprint Width"], 123.0)
        self.assertEqual(batch2["Floor Height"], requested["Floor Height"])
        self.assertEqual(batch2["Units"], 8)  # recipe later fixes household count; mapping must not do that
        self.assertEqual(LEGACY.source_parameters(0, requested)["Width"], 123.0)
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.source_parameters(0, {"Width": 15.0})

    def test_legacy_random_id_is_not_classified_recipe_id(self):
        self.assertEqual(LEGACY.random_identity(2, "structure"), 8103)
        self.assertEqual(LEGACY.random_identity(6, "structure"), 8101)
        self.assertEqual(LEGACY.random_identity(4, "structure"), 203017)
        self.assertEqual(LEGACY.random_identity(0, "surface", 8), 10296)
        self.assertEqual(LEGACY.random_identity(2, "surface", 3200), 3200)
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.random_identity(2, "surface", 10296)
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.random_identity(0, "surface", 9999)

    def test_first_host_requires_explicit_wing_and_preserves_projection(self):
        original = self.old_host()
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(0, original)
        host = LEGACY.adapt_host(0, original, {"wing": 0}, full_host=True)
        self.assertEqual(host.address, (0, 0, 0, 2, 1, 4, 1))
        self.assertEqual(dict(host.legacy), original)
        self.assertEqual(dict(host.core)["pcg_core_clearance"], (0.15, 0.15, 0.15))
        self.assertEqual(dict(host.core)["pcg_core_opening_slot"], 7)
        self.assertTrue(host.address_valid)

    def test_second_index_is_legacy_only_and_missing_address_is_unknown(self):
        source = self.new_host()
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(2, source)
        host = LEGACY.adapt_host(2, source, unknown_policy="mark")
        self.assertEqual(host.address, (2, -1, -1, -1, -1, -1, 1))
        self.assertFalse(host.address_valid)
        self.assertEqual(dict(host.legacy)["pcg2_host_id"], 42)
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.validate_unique_addresses([host])
        known = LEGACY.adapt_host(2, source, self.layout())
        reordered = LEGACY.adapt_host(2, self.new_host(identity=999), self.layout())
        self.assertEqual(known.address, reordered.address)
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.validate_unique_addresses([known, reordered])

    def test_second_full_host_cannot_fabricate_support_clearance_or_family(self):
        source = self.new_host()
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(2, source, self.layout(), full_host=True)
        explicit = dict(self.layout(), support_slot=-1, opening_slot=15, roof_slot=-1,
                        clearance=(0.2, 0.3, 0.4), family_id=4)
        host = LEGACY.adapt_host(2, source, explicit, full_host=True)
        self.assertEqual(dict(host.core)["pcg_core_support_slot"], -1)
        self.assertEqual(dict(host.core)["pcg_core_clearance"], (0.2, 0.3, 0.4))

    def test_explicit_no_surface_family_is_distinct_from_missing(self):
        explicit = dict(self.layout(), support_slot=42, opening_slot=-1, roof_slot=20,
                        clearance=(0.2, 0.3, 0.4), family_id=-1)
        equipment = LEGACY.adapt_host(11, self.new_host(role=5), explicit, full_host=True)
        self.assertTrue(equipment.address_valid)
        self.assertEqual(dict(equipment.core)["pcg_core_family_id"], -1)
        del explicit["family_id"]
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(11, self.new_host(role=5), explicit, full_host=True)
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(11, self.new_host(role=5), dict(explicit, family_id=-2), full_host=True)

    def test_experimental_layout_is_distinct_from_future_full_domains(self):
        lab = self.contract["prototype_profile"]
        self.assertEqual(lab["experimental_recipe_id"], 1000)
        self.assertEqual(lab["layout_profile"]["domains"]["Roof Domain"], "POINT")
        self.assertEqual(self.contract["descriptors"]["layout.planned"]["domains"]["Roof Domain"], "FACE")
        self.assertIn("requested_height", lab["state_profile"]["extensions"])
        self.assertIn("requested_roof_height", lab["state_profile"]["omitted_production_fields"])
        self.assertEqual(lab["host_profile"]["family_scope"]["-1"], "explicitly no surface family for necessary attachment hosts")

    def test_recipe_scoped_role_mapping_and_typed_rejection(self):
        stairs = LEGACY.adapt_host(7, self.new_host(role=4), self.layout())
        self.assertEqual(stairs.address[-1], 9)
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(2, self.new_host(role=4), self.layout())
        for value in (True, 1.0, 2 ** 31, -1):
            with self.assertRaises(LEGACY.ContractError):
                LEGACY.adapt_host(2, self.new_host(), dict(self.layout(), floor=value))
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(0, self.old_host(), {"wing": 0, "unit": 99})
        with self.assertRaises(LEGACY.ContractError):
            LEGACY.adapt_host(2, self.new_host(), dict(self.layout(), clearance=(float("nan"), 0.2, 0.2)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    if args.report:
        sys.path.insert(0, str(PCG.parent))
        from pcg.core.io import file_record, write_json
        write_json(args.report, dict(schema='pcg.contracts.offline-controls/v1', passed=result.wasSuccessful(),
            total=result.testsRun, failed=[str(test) for test,_ in result.errors+result.failures],
            sources=[file_record(p) for p in (Path(__file__),PCG/'adapters/legacy.py',PCG/'registry/contracts.v1.json',PCG/'registry/recipes.v1.json')]))
    raise SystemExit(0 if result.wasSuccessful() else 1)
