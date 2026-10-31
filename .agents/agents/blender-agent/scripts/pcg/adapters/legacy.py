"""Validate build/QA mappings without importing Blender or frozen generators.

These immutable records describe what a graph builder must explicitly wire.
They are not runtime packets: Geometry Nodes uses sockets/named attributes.
The legacy projection remains exact; new attributes live in ``pcg_core_*``.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Mapping


REGISTRY_DIR = Path(__file__).resolve().parents[1] / "registry"
ADDRESS_KEYS = ("recipe_id", "wing", "facade", "unit", "floor", "semantic_slot", "role")
PARAMETER_NAMES = ("Width", "Depth", "Floors", "Floor Height", "Roof Height", "Units",
                   "Surface Seed", "Structure Seed")


class ContractError(ValueError):
    """An offline mapping cannot satisfy an explicitly declared contract."""


@dataclass(frozen=True)
class HostProjection:
    """Offline attribute plan, preserving all supplied source values exactly."""

    core: tuple
    legacy: tuple
    unknown: tuple

    @property
    def address(self):
        fields = dict(self.core)
        return tuple(fields["pcg_core_" + key] for key in ADDRESS_KEYS)

    @property
    def address_valid(self):
        return dict(self.core)["pcg_core_address_valid"]


def load_contracts(path=None):
    data = json.loads(Path(path or REGISTRY_DIR / "contracts.v1.json").read_text(encoding="utf-8"))
    if data.get("schema") != "lab-b.pcg.module-contracts" or data.get("schema_version") != 1:
        raise ContractError("Unsupported module contract schema")
    return data


def load_registry(path=None):
    data = json.loads(Path(path or REGISTRY_DIR / "recipes.v1.json").read_text(encoding="utf-8"))
    if data.get("schema") != "lab-b.pcg.recipe-registry-draft" or data.get("schema_version") != 1:
        raise ContractError("Unsupported observed recipe registry")
    return data


def _integer(value, name, minimum=None):
    if not isinstance(value, int) or isinstance(value, bool) or not -(2 ** 31) <= value < 2 ** 31:
        raise ContractError(f"{name} requires a signed 32-bit INT")
    if minimum is not None and value < minimum:
        raise ContractError(f"{name} must be >= {minimum}")
    return value


def _vector(value, name):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ContractError(f"{name} requires three finite numbers")
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in value):
        raise ContractError(f"{name} requires three finite numbers")
    return tuple(value)


def recipe(recipe_id, registry=None):
    _integer(recipe_id, "recipe_id", 0)
    matches = [r for r in (registry or load_registry())["recipes"] if r["id"] == recipe_id]
    if len(matches) != 1:
        raise ContractError(f"Unknown or ambiguous recipe_id {recipe_id}")
    return matches[0]


def source_parameters(recipe_id, requested, registry=None):
    """Map unchanged public requests to the legacy batch engine, without clamps.

    Effective dimensions belong to the native recipe resolver. Applying generic
    clamps here would bypass original post-core capacity and dimension rules.
    """
    item = recipe(recipe_id, registry)
    absent = [name for name in PARAMETER_NAMES if name not in requested]
    if absent:
        raise ContractError("Missing public parameters: " + ", ".join(absent))
    result = {}
    for name in PARAMETER_NAMES:
        value = requested[name]
        if name in ("Floors", "Units", "Surface Seed", "Structure Seed"):
            _integer(value, name)
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ContractError(f"{name} requires a finite FLOAT")
        source_name = "Footprint " + name if item["batch"] == 2 and name in ("Width", "Depth") else name
        result[source_name] = value
    result["Building Type"] = item["source_id"]
    return result


def random_identity(recipe_id, layer, channel=None, registry=None):
    """Return an observed original ID, never an ID derived from classified id.

    First-batch surface channels use the recorded channel number. Second-batch
    surface channels supply an original literal ID from the observed source.
    Range/type/candidate ordering is outside this adapter and must stay intact.
    """
    item = recipe(recipe_id, registry)
    source_id = item["source_id"]
    if layer not in ("structure", "surface"):
        raise ContractError("Random layer must be structure or surface")
    if layer == "structure":
        if channel is not None:
            raise ContractError("Structure identity has no channel argument")
        expected = 200000 + source_id * 1000 + 17 if item["batch"] == 1 else 8100 + source_id
    else:
        _integer(channel, "surface channel", 0)
        expected = 10000 + source_id * 1000 + channel * 37 if item["batch"] == 1 else channel
    seed_name = "Structure Seed" if layer == "structure" else "Seed" if item["batch"] == 1 else "Surface Seed"
    declared = set()
    for node in item["random_contract"]["nodes"]:
        inputs = node["inputs"]
        if not any(link.get("socket") == seed_name for link in inputs.get("Seed", {}).get("links", [])):
            continue
        declared.update(link["constant_int"] for link in inputs.get("ID", {}).get("links", []) if "constant_int" in link)
    if expected not in declared:
        raise ContractError(f"Unregistered {layer} identity {expected} for recipe {recipe_id}")
    return expected


def adapt_host(recipe_id, source: Mapping, layout: Mapping | None = None, *,
               unknown_policy="reject", full_host=False, registry=None, contracts=None):
    """Prepare a typed attribute mapping with no fabricated semantic values.

    ``layout`` supplies only explicit missing semantic information. Missing
    address fields may be marked -1/invalid for inspection, never installation.
    Full host capabilities additionally require reference/clearance/family
    fields. A legacy final Index is copied but never decoded into an address.
    """
    if unknown_policy not in ("reject", "mark"):
        raise ContractError("unknown_policy must be reject or mark")
    item = recipe(recipe_id, registry)
    contract = contracts or load_contracts()
    adapters = contract["legacy_adapters"]
    scope = next((r for r in adapters["recipe_scopes"] if r["recipe_id"] == recipe_id), None)
    if scope is None or (scope["batch"], scope["source_id"], scope["host_schema"]) != (item["batch"], item["source_id"], item["host_schema"]):
        raise ContractError("Recipe scope disagrees with observed registry")
    schema = adapters[item["host_schema"]]
    layout = dict(layout or {})
    core = {"schema_version": 1, "recipe_id": recipe_id}
    unknown = []
    role_name = schema["role_attribute"]
    if role_name not in source:
        raise ContractError(f"Missing legacy role attribute {role_name}")
    identity_name = schema["legacy_id_attribute"]
    if identity_name not in source:
        raise ContractError(f"Missing legacy identity attribute {identity_name}")
    _integer(source[identity_name], identity_name)
    legacy_role = _integer(source[role_name], role_name, 0)
    if str(legacy_role) not in scope["role_map"]:
        raise ContractError(f"Unregistered role {legacy_role} in recipe {recipe_id}")
    core["role"] = scope["role_map"][str(legacy_role)]
    for old_name, new_name in schema["attribute_map"].items():
        if old_name in source:
            core[new_name] = source[old_name]
    if item["batch"] == 1 and "clearance" in source:
        clearance = source["clearance"]
        if isinstance(clearance, bool) or not isinstance(clearance, (int, float)) or not math.isfinite(clearance) or clearance < 0:
            raise ContractError("Legacy clearance requires a finite nonnegative scalar")
        core["clearance"] = (clearance,) * 3
    allowed = set(ADDRESS_KEYS) | {"rotation", "nominal_size", "support_slot", "opening_slot", "roof_slot", "clearance", "family_id"}
    for key, value in layout.items():
        if key not in allowed:
            raise ContractError(f"Unknown explicit layout field {key}")
        if key in core and core[key] != value:
            raise ContractError(f"Layout cannot overwrite known legacy/recipe field {key}")
        core[key] = value
    for key in ADDRESS_KEYS:
        if key not in core:
            unknown.append(key)
            core[key] = -1
        else:
            _integer(core[key], key, 0)
    for key in ("rotation", "nominal_size"):
        if key not in core:
            raise ContractError(f"Missing host geometry field {key}")
        core[key] = _vector(core[key], key)
    if any(x < 0 for x in core["nominal_size"]):
        raise ContractError("nominal_size cannot contain negative lengths")
    if full_host:
        for key in ("support_slot", "opening_slot", "roof_slot", "clearance", "family_id"):
            if key not in core:
                raise ContractError(f"Full host requires explicit source/layout {key}")
    for key in ("support_slot", "opening_slot", "roof_slot"):
        if key in core:
            _integer(core[key], key, -1)
    if "family_id" in core:
        # -1 explicitly means a necessary/diagnostic host has no Surface family.
        # It is not substituted when family information is missing.
        _integer(core["family_id"], "family_id", -1)
    if "clearance" in core:
        core["clearance"] = _vector(core["clearance"], "clearance")
        if any(x < 0 for x in core["clearance"]):
            raise ContractError("clearance cannot contain negative lengths")
    if unknown and unknown_policy == "reject":
        raise ContractError("Explicit layout mapping required: " + ", ".join(unknown))
    core["address_valid"] = not unknown
    return HostProjection(tuple(("pcg_core_" + key, value) for key, value in core.items()),
                          tuple(source.items()), tuple(unknown))


def validate_unique_addresses(hosts):
    """Reject unknown/duplicate addresses before building installation graphs."""
    seen = set()
    for host in hosts:
        if not host.address_valid:
            raise ContractError("Unknown address cannot install a component")
        if host.address in seen:
            raise ContractError(f"Duplicate semantic address {host.address}")
        seen.add(host.address)
    return len(seen)
