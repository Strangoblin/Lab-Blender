"""Bounded, species-informed skeletons for the reference-style generators.

This module has no Blender dependency.  Coordinates and radius multipliers use
the original ``species.py`` scaffold contract: nine root-relative points per
axis, normalized parent *arc length*, and branch orders zero through three.
All real axes remain visible wood; a cluster host starts an additional foliar
short shoot.  The atlas therefore does not claim ownership of an existing axis.

The shapes are art-directed structural presets, not measured distributions or
a growth model.  QROB is a broad, competing-leader oak; PABI is a narrow-leader,
conical spruce with hanging side sprays.  In particular, PABI is not PSYL with
different needles, and none of the legacy pilot presets are modified here.
"""

from __future__ import annotations

import math
from typing import Any

from .species import _axis, _normalize_envelope, _sample, _world_roots


_TAU = math.tau
_POINTS = 9


def _bent_axis(
    angle: float, reach: float, rise: float, radius: float, *,
    bend: float = 0.0, lateral: float = 0.0, phase: float = 0.0,
    spread_power: float = 1.2, tip_ratio: float = 0.06,
    droop: float = 0.0, tip_up: float = 0.0,
) -> list[tuple[float, float, float, float]]:
    """Coherent curved branch; horizontal bend and terminal uplift are distinct."""
    ca, sa = math.cos(angle), math.sin(angle)
    result = []
    for index in range(_POINTS):
        t = index / (_POINTS - 1)
        forward = reach * (0.16 * t + 0.84 * t**spread_power)
        sideways = lateral * (
            math.sin(math.pi * t) + 0.23 * math.sin(2 * math.pi * t + phase)
            * math.sin(math.pi * t))
        z = rise * (0.27 * t + 0.73 * math.sin(0.5 * math.pi * t))
        z += bend * math.sin(math.pi * t)
        z -= droop * math.sin(math.pi * t)**1.12
        z += tip_up * t**4
        r = radius * (tip_ratio + (1 - tip_ratio) * (1 - t)**1.04)
        result.append((ca * forward - sa * sideways,
                       sa * forward + ca * sideways, z, r))
    result[0] = (0.0, 0.0, 0.0, radius)
    return result


def _cluster_hosts(
    count: int, start: float, end: float, *, phase: int, length: float,
    width_ratio: float, kind: str, lobe: int, roll_span: float,
) -> list[dict[str, Any]]:
    """Modules follow their own supporting axis, never a canopy-volume cloud.

    Length/width are nominal metres at the default recipe dimensions.  The
    consumer applies the cluster scale and optional user controls explicitly.
    Roll is radians about the module's root-to-tip local +Y direction.
    """
    result = []
    for slot in range(count):
        wave = math.sin(phase * 1.71 + slot * 2.16)
        result.append({
            "slot": slot,
            "u": start + (end - start) * slot / max(1, count - 1),
            "side": 1 if (slot + phase) % 2 == 0 else -1,
            "cluster_scale": 0.94 + 0.15 * wave,
            "cluster_length": length * (0.94 + 0.10 * math.cos(phase + slot)),
            "cluster_width": length * width_ratio,
            "cluster_roll": roll_span * math.sin(phase * 2.13 + slot * 1.87),
            "module_kind": kind,
            "orientation": "shoot_tangent",
            "lobe_id": lobe,
        })
    return result


def _oak() -> dict[str, Any]:
    """Six unequal crown lobes fed by competing, rising-then-spreading leaders."""
    trunk = []
    for index in range(_POINTS):
        t = index / (_POINTS - 1)
        trunk.append((0.025 * math.sin(t * 3.7) * t,
                      0.018 * math.sin(t * 5.3) * t,
                      0.39 * t,
                      0.18 + 0.82 * (1 - t)**0.74))
    trunk[0] = (0.0, 0.0, 0.0, 1.0)
    axes = [_axis(0, -1, 0.0, 0, trunk)]
    # These unequal leaders define the crown lobes.  They are a bounded art
    # preset; the exact count, dimensions and angles are not botanical facts.
    leaders = (
        (0.47, 0.12, 0.205, 0.420),
        (0.60, 1.20, 0.245, 0.380),
        (0.73, 2.32, 0.270, 0.325),
        (0.56, 3.47, 0.195, 0.465),
        (0.81, 4.50, 0.250, 0.365),
        (0.90, 5.36, 0.170, 0.385),
    )
    for leader_slot, (parent_u, angle, reach, rise) in enumerate(leaders):
        leader_id = 100 + leader_slot
        leader_radius = _sample(trunk, parent_u)[3] * (
            0.63 + 0.035 * math.sin(leader_slot * 1.7))
        leader = _axis(
            leader_id, 0, parent_u, 1,
            _bent_axis(angle, reach, rise, leader_radius,
                       bend=0.014 * math.sin(leader_slot * 1.8),
                       lateral=0.032 * math.sin(leader_slot * 1.6 + 0.7),
                       phase=leader_slot * 1.1, spread_power=1.72,
                       tip_ratio=0.13))
        leader["lobe_id"] = leader_slot
        axes.append(leader)
        # Opposite sides are not coplanar: branch rise, insertion and azimuth
        # differ at every division.  The outer branches fold back slightly
        # toward their own leader's lobe instead of continuing a radial fan.
        for secondary_slot, attach_u in enumerate((0.28, 0.50, 0.73, 0.94)):
            side = 1 if (secondary_slot + leader_slot) % 2 == 0 else -1
            turn = (0.92, 1.14, 0.80, 1.25)[secondary_slot]
            secondary_angle = angle + side * turn + 0.16 * math.sin(leader_slot * 1.3)
            secondary_reach = (0.122, 0.133, 0.112, 0.085)[secondary_slot]
            secondary_reach *= 0.91 + 0.10 * math.sin(leader_slot * 2.1 + secondary_slot)
            secondary_rise = (0.075, 0.105, 0.086, 0.048)[secondary_slot]
            rise_variance = 0.032 if secondary_slot < 2 else 0.020
            secondary_rise += rise_variance * math.sin(leader_slot * 1.4 + secondary_slot * 1.8)
            secondary_id = 1000 + leader_slot * 10 + secondary_slot
            secondary = _axis(
                secondary_id, leader_id, attach_u, 2,
                _bent_axis(secondary_angle, secondary_reach, secondary_rise,
                           _sample(leader["points"], attach_u)[3] * 0.52,
                           lateral=side * 0.018, bend=0.010 * side,
                           phase=leader_slot + secondary_slot,
                           spread_power=1.15, tip_ratio=0.12))
            secondary["lobe_id"] = leader_slot
            if leader_slot in (0, 3) and secondary_slot in (0, 1):
                # Fill the two lower, inner crown lobes on real side branches;
                # these are additional foliar shoots, not loose volume points.
                secondary["hosts"] = _cluster_hosts(
                    3, 0.30, 0.90,
                    phase=leader_slot * 31 + secondary_slot * 7,
                    length=0.60, width_ratio=7 / 6,
                    kind="oak_foliar_short_shoot", lobe=leader_slot,
                    roll_span=1.05)
                for host in secondary["hosts"]:
                    host["cluster_length"] = 0.60
                    host["cluster_width"] = 0.70
            axes.append(secondary)
            for terminal_slot, terminal_u in enumerate((0.43, 0.72, 0.97)):
                terminal_side = 1 if (terminal_slot + secondary_slot) % 2 == 0 else -1
                # One terminal continues; two diverge by different angles and
                # rises.  This avoids repeated parallel three-pronged feathers.
                offset = (0.88 * terminal_side, -0.64 * terminal_side, 0.16)[terminal_slot]
                terminal_angle = secondary_angle + offset + 0.19 * math.sin(
                    leader_slot * 1.9 + secondary_slot * 1.1 + terminal_slot)
                terminal_reach = (0.076, 0.094, 0.080)[terminal_slot]
                terminal_reach *= 0.88 + 0.18 * math.cos(leader_slot + secondary_slot * 1.7)
                terminal_rise = (0.070, 0.035, 0.056)[terminal_slot]
                terminal_rise += 0.024 * math.sin(leader_slot * 2.1 + terminal_slot * 1.9)
                terminal_id = 10000 + leader_slot * 100 + secondary_slot * 10 + terminal_slot
                count = 2 + ((leader_slot + secondary_slot + terminal_slot) % 2)
                hosts = _cluster_hosts(
                    count, 0.48 if count == 2 else 0.30, 0.98,
                    phase=leader_slot * 17 + secondary_slot * 5 + terminal_slot,
                    length=0.65 + 0.035 * math.sin(secondary_slot * 1.2 + leader_slot),
                    width_ratio=1.02, kind="oak_foliar_short_shoot",
                    lobe=leader_slot, roll_span=1.35)
                terminal = _axis(
                    terminal_id, secondary_id, terminal_u, 3,
                    _bent_axis(terminal_angle, terminal_reach, terminal_rise,
                               _sample(secondary["points"], terminal_u)[3] * 0.57,
                               lateral=0.012 * terminal_side,
                               bend=0.008 * math.sin(terminal_id),
                               spread_power=1.10, tip_ratio=0.035),
                    terminal=True, hosts=hosts)
                terminal["lobe_id"] = leader_slot
                axes.append(terminal)
    _normalize_envelope(axes)
    return {
        "species_id": "QROB", "latin_name": "Quercus robur",
        "label": "夏栎 · 紧凑不对称宽冠", "height": 5.0,
        "width": 3.6, "trunk_radius": 0.16, "axes": axes,
        "metadata": {
            "reference_asset": "RARA Mondstadt: clustered crown organization only",
            "season": "summer foliage", "growth_context": "open-grown, unpruned structural abstraction",
            "identified_traits": [
                "weak apical dominance and competing substantial leaders",
                "scaffold branches ascend before spreading outward",
                "unequal rounded crown lobes with internal gaps",
                "alternate lobed leaves represented inside foliar modules"],
            "lobe_count": len(leaders),
            "lower_crown_fill": {"leader_ids": [100, 103],
                                 "secondary_slots": [0, 1],
                                 "additional_hosts": 12},
            "id_rule": "root=0; primary=100+l; secondary=1000+l*10+s; terminal=10000+l*100+s*10+t",
            "structural_sources": [
                "https://www.forestresearch.gov.uk/tools-and-resources/tree-species-database/131559-pedunculate-oak-pok-2/",
                "https://plantdatabase.uconn.edu/detail.php?pid=379",
                "https://dendro.cnre.vt.edu/dendrology/syllabus/factsheet.cfm?ID=551"],
        },
    }


def _spruce() -> dict[str, Any]:
    """Norway spruce abstraction: leader, broken whorls and pendant sprays."""
    trunk = []
    for index in range(_POINTS):
        t = index / (_POINTS - 1)
        trunk.append((0.008 * math.sin(4.6 * t) * t,
                      0.006 * math.sin(6.2 * t) * t,
                      t, 0.045 + 0.955 * (1 - t)**0.93))
    trunk[0] = (0.0, 0.0, 0.0, 1.0)
    leader_hosts = _cluster_hosts(
        14, 0.55, 0.985, phase=43, length=0.35,
        width_ratio=0.80, kind="spruce_leader_needle_shoot",
        lobe=-1, roll_span=0.0)
    for index, host in enumerate(leader_hosts):
        fraction = index / (len(leader_hosts) - 1)
        host["cluster_length"] = 0.35 * (1 - fraction) + 0.12 * fraction
        host["cluster_width"] = host["cluster_length"] * 0.80
        host["cluster_roll"] = (index * 2.399963229728653) % _TAU
        host["orientation"] = "leader_tangent"
    axes = [_axis(0, -1, 0.0, 0, trunk, hosts=leader_hosts)]
    # Unequal groups remain recognizable; slight insertion stagger and unequal
    # lengths break stacked flat wheels without erasing the whorl organization.
    primary_levels = (
        (0.18, 6, 0.385), (0.285, 5, 0.375),
        (0.405, 5, 0.330), (0.515, 4, 0.285),
        (0.625, 4, 0.235), (0.735, 3, 0.183),
        (0.835, 3, 0.125), (0.915, 2, 0.067),
    )
    # Add sparse intermediate groups into the two conspicuous upper-crown
    # gaps.  Existing whorl IDs do not change when inserting these groups.
    # Shape level is separate from identity so the new IDs do not create an
    # artificially upright or oversized branch near the top of the tree.
    interwhorl_levels = (
        (8, 0.570, 3, (0.285 + 0.235) * 0.5 * 0.85, 3.5),
        (9, 0.790, 3, (0.183 + 0.125) * 0.5 * 0.85, 5.55),
    )
    levels = [(index, u, count, reach, float(index), False)
              for index, (u, count, reach) in enumerate(primary_levels)]
    levels.extend((*level, True) for level in interwhorl_levels)
    levels.sort(key=lambda level: level[1])
    for whorl, parent_u, count, base_reach, shape_level, interwhorl in levels:
        phase = 0.27 + whorl * 0.91 + 0.19 * math.sin(whorl * 1.4)
        for slot in range(count):
            angle = phase + _TAU * slot / count + 0.10 * math.sin(slot * 2.2 + whorl)
            attach_u = parent_u + 0.008 * math.sin(slot * 2.7 + whorl * 1.1)
            reach = base_reach * (0.89 + 0.15 * math.sin(slot * 1.9 + whorl * 1.3))
            primary_id = 200 + whorl * 10 + slot
            droop = (0.012 - 0.0006 * shape_level) * (
                0.88 + 0.15 * math.sin(slot * 1.7 + whorl))
            primary_hosts = _cluster_hosts(
                5, 0.18, 0.88, phase=whorl * 29 + slot * 7,
                length=0.55 + 0.25 * min(1.0, reach / 0.33),
                width_ratio=0.87, kind="spruce_pendant_needle_spray",
                lobe=whorl, roll_span=0.43)
            primary = _axis(
                primary_id, 0, attach_u, 1,
                _bent_axis(angle, reach, -0.010 + 0.0015 * shape_level,
                           _sample(trunk, attach_u)[3] * 0.38,
                           lateral=0.012 * math.sin(slot * 1.4 + whorl),
                           spread_power=0.96, droop=droop,
                           tip_up=0.007 - 0.0002 * shape_level,
                           tip_ratio=0.10), whorl_id=whorl,
                hosts=primary_hosts)
            primary["group_kind"] = "interwhorl" if interwhorl else "primary_whorl"
            axes.append(primary)
            for secondary_slot, secondary_u in enumerate((0.38, 0.72)):
                side = 1 if (secondary_slot + slot) % 2 == 0 else -1
                secondary_angle = angle + side * (0.61 + 0.10 * math.sin(slot + whorl))
                secondary_reach = reach * (0.47 if secondary_slot == 0 else 0.32)
                secondary_id = 2000 + whorl * 100 + slot * 10 + secondary_slot
                # The lower crowns have larger foliar sprays.  Upper sprays
                # shrink with branch length rather than inflating the leader.
                module_length = 0.34 + 0.34 * min(1.0, reach / 0.32)
                lateral_size = min(1.0, reach / 0.32)
                hosts = _cluster_hosts(
                    4, 0.12, 0.85,
                    phase=whorl * 19 + slot * 3 + secondary_slot,
                    length=module_length,
                    width_ratio=0.83, kind="spruce_pendant_needle_spray",
                    lobe=whorl, roll_span=0.40)
                secondary = _axis(
                    secondary_id, primary_id, secondary_u, 2,
                    _bent_axis(secondary_angle, secondary_reach,
                               (-0.025 + shape_level * 0.001) * lateral_size,
                               _sample(primary["points"], secondary_u)[3] * 0.47,
                               droop=0.007 * lateral_size,
                               tip_up=0.003 * lateral_size,
                               lateral=side * 0.008 * lateral_size,
                               spread_power=1.0, tip_ratio=0.08),
                    whorl_id=whorl, terminal=secondary_slot == 0, hosts=hosts)
                axes.append(secondary)
                if secondary_slot == 1:
                    terminal_u = 0.69
                    terminal_id = 20000 + whorl * 100 + slot * 10
                    terminals = _cluster_hosts(
                        3, 0.18, 0.78,
                        phase=whorl * 23 + slot * 5,
                        length=module_length * 0.77,
                        width_ratio=0.83, kind="spruce_pendant_needle_spray",
                        lobe=whorl, roll_span=0.50)
                    axes.append(_axis(
                        terminal_id, secondary_id, terminal_u, 3,
                        _bent_axis(secondary_angle - side * 0.71,
                                   secondary_reach * 0.67, -0.014 * lateral_size,
                                   _sample(secondary["points"], terminal_u)[3] * 0.56,
                                   droop=0.003 * lateral_size,
                                   tip_up=0.002 * lateral_size,
                                   lateral=-side * 0.004 * lateral_size,
                                   tip_ratio=0.035),
                        whorl_id=whorl, terminal=True, hosts=terminals))
    _normalize_envelope(axes)
    return {
        "species_id": "PABI", "latin_name": "Picea abies",
        "label": "挪威云杉 · 悬垂侧枝圆锥冠", "height": 6.0,
        "width": 3.0, "trunk_radius": 0.13, "axes": axes,
        "metadata": {
            "reference_asset": "RARA Fontaine pine: directional folded-card organization only",
            "season": "evergreen", "growth_context": "unpruned conical structural abstraction",
            "identified_traits": [
                "persistent dominant leader and conical crown",
                "grouped primary branches with irregular length and orientation",
                "spreading branches with drooping lateral sprays and upturned tips",
                "needles attached singly; no Scots-pine paired fascicle claim"],
            "whorl_count": len(primary_levels),
            "interwhorl_group_count": len(interwhorl_levels),
            "branch_group_count": len(levels),
            "leader_foliage": {"axis_id": 0, "hosts": len(leader_hosts),
                               "source_u_range": [leader_hosts[0]["u"], leader_hosts[-1]["u"]],
                               "authored_u_range": [0.55, 0.985],
                               "length_range_metres": [0.35, 0.12],
                               "roll_rule": "137.508-degree art-directed sequence, not measured leaf phyllotaxy"},
            "id_rule": "root=0; primary=200+w*10+s; secondary=2000+w*100+s*10+b; terminal=20000+w*100+s*10",
            "structural_sources": [
                "https://landscapeplants.oregonstate.edu/plants/picea-abies"],
            "source_traits": [
                "OSU: pyramidal crown and drooping secondary branches",
                "OSU: stiff four-sided needles arranged all around the stem"],
        },
    }


def make_generator_species(species_id: str) -> dict[str, Any]:
    """Return a new recipe; callers may annotate it without shared-state leaks."""
    makers = {"QROB": _oak, "PABI": _spruce}
    if species_id not in makers:
        raise ValueError(f"Unsupported generator species {species_id!r}; choose QROB or PABI")
    recipe = makers[species_id]()
    metadata = recipe["metadata"]
    metadata.update({
        "schema": "pcg-plants.generator-species.v1",
        "structural_revision": 3,
        "topology": "bounded fixed structural preset with live inherited axis deformation",
        "age_parameter": False,
        "host_semantics": "additional foliar short-shoot root on a supporting real wood axis; no existing axis replacement",
        "host_namespace": f"pcg-plants.generator.v1/{species_id}/cluster",
        "host_integer_rule": "axis_id * 100 + slot; local to species namespace; slots 0..99",
        "host_size_units": "cluster_length/cluster_width: metres at default dimensions; cluster_scale: dimensionless; cluster_roll: radians about local +Y",
        "module_axes": "+Y: root to shoot tip; +Z: preferred card front; +X: lateral",
        "recommended_wood_profile_sides": 4,
        "visible_wood_orders": [0, 1, 2, 3],
        "limitations": [
            "Branch counts, insertion angles, lobe and whorl counts are art-direction choices, not measured species distributions.",
            "No age, annual extension, growth, competition, pruning, wind or ecological simulation.",
            "Reference game-asset names are not botanical identifications.",
            "Source arc coordinates precede live anisotropic scale and seeded deformation.",
            "Foliage module occupancy is not individual-leaf density or canopy-coverage percentage.",
            "Overlapping tubular wood joints remain intentional; no watertight union is claimed.",
        ],
    })
    for axis in recipe["axes"]:
        for host in axis["hosts"]:
            host["cluster_id"] = f"{species_id}:{axis['id']}:{host['slot']}"
            host["host_id"] = axis["id"] * 100 + host["slot"]
    recipe["axis_count_by_order"] = {
        str(order): sum(axis["order"] == order for axis in recipe["axes"])
        for order in range(4)
    }
    recipe["host_count"] = sum(len(axis["hosts"]) for axis in recipe["axes"])
    metadata["axis_counts_by_order"] = dict(recipe["axis_count_by_order"])
    metadata["candidate_cluster_count"] = recipe["host_count"]
    validate_generator_species(recipe)
    return recipe


def validate_generator_species(recipe: dict[str, Any]) -> dict[str, Any]:
    """Pure, bounded schema/attachment checks; visual approval is separate."""
    axes = recipe["axes"]
    by_id: dict[int, dict[str, Any]] = {}
    host_ids: set[int] = set()
    cluster_ids: set[str] = set()
    root_count = 0
    for axis in axes:
        axis_id = axis["id"]
        if not isinstance(axis_id, int) or axis_id < 0 or axis_id in by_id:
            raise ValueError("Axis IDs must be unique non-negative integers")
        if len(axis["points"]) != _POINTS or axis["points"][0][:3] != (0.0, 0.0, 0.0):
            raise ValueError("Every axis requires nine root-relative points")
        if not all(len(point) == 4 and all(math.isfinite(v) for v in point)
                   and point[3] > 0 for point in axis["points"]):
            raise ValueError("Axis coordinates and positive radius must be finite")
        length = sum(math.dist(a[:3], b[:3]) for a, b in zip(axis["points"], axis["points"][1:]))
        if length <= 1e-9:
            raise ValueError("Zero length axis")
        if axis["parent"] == -1:
            root_count += 1
            if axis_id != 0 or axis["order"] != 0:
                raise ValueError("Only axis zero may be the order-zero root")
        else:
            if axis["parent"] not in by_id:
                raise ValueError("Parents must precede their children")
            parent = by_id[axis["parent"]]
            if axis["order"] != parent["order"] + 1 or not 0 <= axis["parent_u"] <= 1:
                raise ValueError("Invalid branch order or parent arc coordinate")
            if _sample(parent["points"], axis["parent_u"])[3] + 1e-12 < axis["points"][0][3]:
                raise ValueError("A child axis must not be thicker than its parent at attachment")
        if axis["order"] not in range(4):
            raise ValueError("Only four structural levels are supported")
        for host in axis["hosts"]:
            identity = axis_id * 100 + host["slot"]
            if not 0 <= host["slot"] < 100 or identity in host_ids or identity > 2**31 - 1:
                raise ValueError("Cluster integer ID collision or overflow")
            host_ids.add(identity)
            if host["cluster_id"] in cluster_ids:
                raise ValueError("Cluster namespace ID collision")
            cluster_ids.add(host["cluster_id"])
            if not 0 <= host["u"] <= 1 or host["side"] not in (-1, 1):
                raise ValueError("Invalid host arc coordinate or side")
            if not all(math.isfinite(host[key]) for key in
                       ("u", "cluster_scale", "cluster_length", "cluster_width", "cluster_roll")):
                raise ValueError("Non-finite cluster hint")
            if min(host["cluster_scale"], host["cluster_length"], host["cluster_width"]) <= 0:
                raise ValueError("Cluster dimensions must be positive")
        by_id[axis_id] = axis
    if root_count != 1:
        raise ValueError("Exactly one root axis is required")
    roots = _world_roots(axes)
    world = [tuple(roots[axis["id"]][i] + point[i] for i in range(3))
             for axis in axes for point in axis["points"]]
    if not all(math.isfinite(v) for point in world for v in point):
        raise ValueError("Non-finite world skeleton")
    return {
        "species_id": recipe["species_id"], "axes": len(axes),
        "hosts": len(host_ids), "axis_zero_present": 0 in by_id,
        "axis_count_by_order": {str(order): sum(a["order"] == order for a in axes)
                                for order in range(4)},
        "normalized_bounds": {
            "min": [min(point[i] for point in world) for i in range(3)],
            "max": [max(point[i] for point in world) for i in range(3)],
        },
    }
