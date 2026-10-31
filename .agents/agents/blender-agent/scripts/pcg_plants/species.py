"""Deterministic, species-specific curve skeletons for the first tree pilot.

This module intentionally has no bpy dependency.  Its numbers are art-direction
parameters, not measured botanical distributions or a growth simulation.  The
species traits are documented in references/pcg-plants/species-reference-cards.md.

Every axis is a root-relative polyline in the object's fixed coordinate frame;
its first XYZ is exactly zero.  ``parent_u`` is NORMALIZED PARENT ARC LENGTH in
this unscaled source space, never a point index or a Bezier control parameter.
Radii are multipliers of the recipe's global ``trunk_radius`` in metres.  Width
and height are independent physical scales applied by the Geometry Nodes layer.
Hosts on the pine are positions for short-shoot instances containing six
TWO-NEEDLE FASCICLES, not single needles, whorls, or arbitrary crown points.
Oak hosts form an alternate sequence
on terminal twigs; their side flag does not assert a measured phyllotactic angle.
"""

from __future__ import annotations

import math
from typing import Any


_TAU = 2.0 * math.pi
_POINT_COUNT = 9


def _length(a: tuple, b: tuple) -> float:
    return math.sqrt(sum((b[i] - a[i]) ** 2 for i in range(3)))


def _sample(points: list[tuple], u: float) -> tuple:
    """Sample XYZ and radius at a normalized polyline arc-length position."""
    lengths = [_length(a, b) for a, b in zip(points, points[1:])]
    total = sum(lengths)
    if total <= 1e-12:
        raise ValueError("A parent axis must have positive length")
    target = min(1.0, max(0.0, u)) * total
    walked = 0.0
    for i, segment in enumerate(lengths):
        if target <= walked + segment or i == len(lengths) - 1:
            t = (target - walked) / segment if segment > 1e-12 else 0.0
            t = min(1.0, max(0.0, t))
            return tuple(points[i][j] * (1.0 - t) + points[i + 1][j] * t for j in range(4))
        walked += segment
    raise AssertionError("Unreachable arc-length sample")


def _segment_at(points: list[tuple], u: float) -> tuple[int, float]:
    lengths = [_length(a, b) for a, b in zip(points, points[1:])]
    target = min(1.0, max(0.0, u)) * sum(lengths)
    walked = 0.0
    for i, segment in enumerate(lengths):
        if target <= walked + segment or i == len(lengths) - 1:
            return i, min(1.0, max(0.0, (target - walked) / max(segment, 1e-12)))
        walked += segment
    raise AssertionError("Unreachable arc-length segment")


def _u_at_segment(points: list[tuple], segment: int, t: float) -> float:
    lengths = [_length(a, b) for a, b in zip(points, points[1:])]
    return (sum(lengths[:segment]) + lengths[segment] * t) / sum(lengths)


def _hosts(count: int, start: float, end: float, phase: int = 0) -> list[dict]:
    return [
        {"u": start + (end - start) * i / max(1, count - 1),
         "slot": i, "side": 1 if (i + phase) % 2 == 0 else -1}
        for i in range(count)
    ]


def _points(
    angle: float, reach: float, rise: float, radius: float, *,
    droop: float = 0.0, lateral: float = 0.0,
    outward_power: float = 1.0, tip_ratio: float = 0.08,
    taper_power: float = 0.9, phase: float = 0.0,
) -> list[tuple[float, float, float, float]]:
    """A bent axis; the angle is global, independent of its parent's frame."""
    ca, sa = math.cos(angle), math.sin(angle)
    result = []
    for i in range(_POINT_COUNT):
        t = i / (_POINT_COUNT - 1)
        along = reach * t ** outward_power
        sideways = lateral * math.sin(math.pi * t) * (
            0.75 + 0.25 * math.cos(_TAU * t + phase))
        x = ca * along - sa * sideways
        y = sa * along + ca * sideways
        z = rise * (0.85 * t + 0.15 * t * t) - droop * math.sin(math.pi * t)
        r = radius * (tip_ratio + (1.0 - tip_ratio) * (1.0 - t) ** taper_power)
        result.append((x, y, z, r))
    # Avoid even negative-zero ambiguity at attachment points.
    result[0] = (0.0, 0.0, 0.0, radius)
    return result


def _axis(
    axis_id: int, parent: int, parent_u: float, order: int,
    points: list[tuple], *, whorl_id: int = -1,
    terminal: bool = False, hosts: list[dict] | None = None,
) -> dict:
    return {"id": axis_id, "parent": parent, "parent_u": float(parent_u),
            "order": order, "whorl_id": whorl_id, "points": points,
            "terminal": terminal, "hosts": hosts or []}


def _world_roots(axes: list[dict]) -> dict[int, tuple]:
    """The compiler uses the same parent-chain rule; useful for pure QA too."""
    roots: dict[int, tuple] = {}
    by_id: dict[int, dict] = {}
    for axis in axes:
        if axis["parent"] == -1:
            roots[axis["id"]] = (0.0, 0.0, 0.0)
        else:
            parent = by_id[axis["parent"]]
            attach = _sample(parent["points"], axis["parent_u"])
            roots[axis["id"]] = tuple(
                roots[parent["id"]][i] + attach[i] for i in range(3))
        by_id[axis["id"]] = axis
    return roots


def _normalize_envelope(axes: list[dict]) -> None:
    """Fit XY to +/-0.5 and the highest skeleton point to Z=1.

    Anisotropic normalization changes arc-length fractions.  Remember the old
    attachment segment and interpolation, and update parent_u after scaling so
    every attachment preserves its exact physical position.  Hosts receive the
    same treatment; their semantic slot does not depend on source resolution.
    """
    by_id = {axis["id"]: axis for axis in axes}
    roots = _world_roots(axes)
    attachments = {
        axis["id"]: _segment_at(by_id[axis["parent"]]["points"], axis["parent_u"])
        for axis in axes if axis["parent"] != -1
    }
    organ_locations = {
        axis["id"]: [_segment_at(axis["points"], host["u"]) for host in axis["hosts"]]
        for axis in axes
    }
    world = [tuple(roots[axis["id"]][i] + point[i] for i in range(3))
             for axis in axes for point in axis["points"]]
    xy_max = max(max(abs(p[0]), abs(p[1])) for p in world)
    z_max = max(p[2] for p in world)
    sx, sz = 0.5 / max(xy_max, 1e-12), 1.0 / max(z_max, 1e-12)
    for axis in axes:
        axis["points"] = [(x * sx, y * sx, z * sz, r) for x, y, z, r in axis["points"]]
    for axis in axes:
        if axis["parent"] != -1:
            segment, t = attachments[axis["id"]]
            axis["parent_u"] = _u_at_segment(by_id[axis["parent"]]["points"], segment, t)
        for host, (segment, t) in zip(axis["hosts"], organ_locations[axis["id"]]):
            host["u"] = _u_at_segment(axis["points"], segment, t)


def _pine() -> dict[str, Any]:
    """Young, unpruned Scots pine; seven designed crown whorls, not age data."""
    trunk = [
        (0.011 * math.sin(t * 4.7) * t,
         0.008 * (math.cos(t * 5.4) - 1.0) * t,
         t, 0.075 + 0.925 * (1.0 - t) ** 0.88)
        for t in (i / (_POINT_COUNT - 1) for i in range(_POINT_COUNT))
    ]
    trunk[0] = (0.0, 0.0, 0.0, 1.0)
    axes = [_axis(0, -1, 0.0, 0, trunk)]
    # Branch counts and spacings are deliberately art-directed and unequal.
    # The essential species rule is repeated groups of primary branches at the
    # SAME parent arc position, with empty internodes between those groups.
    levels = ((0.27, 5, 0.36), (0.375, 6, 0.37), (0.485, 6, 0.32),
              (0.59, 5, 0.275), (0.69, 5, 0.225),
              (0.785, 4, 0.175), (0.875, 3, 0.105))
    for whorl, (parent_u, count, base_reach) in enumerate(levels):
        # A whole whorl rotates between levels.  Within a whorl the subtle
        # offsets avoid an exact regular polygon while retaining grouped roots.
        phase = 0.36 + whorl * 0.61 + 0.18 * math.sin(whorl * 1.8)
        for slot in range(count):
            angle = phase + _TAU * slot / count + 0.11 * math.sin(slot * 2.7 + whorl)
            reach = base_reach * (0.9 + 0.14 * math.sin(slot * 2.2 + whorl * 1.3))
            primary_id = 1000 + whorl * 100 + slot
            parent_r = _sample(trunk, parent_u)[3]
            primary = _axis(
                primary_id, 0, parent_u, 1,
                _points(angle, reach, 0.04 + 0.025 * (whorl / 6),
                        parent_r * 0.40, droop=0.024 * (1.0 - whorl / 9),
                        lateral=0.018 * math.sin(slot + 0.8 * whorl),
                        outward_power=0.95, tip_ratio=0.13), whorl_id=whorl)
            axes.append(primary)
            for twig_slot, attach_u in enumerate((0.44, 0.65, 0.84)):
                side = 1 if (twig_slot + slot) % 2 == 0 else -1
                twig_angle = angle + side * (0.46 + 0.1 * math.sin(slot + whorl))
                twig_reach = reach * (0.34 + 0.03 * math.sin(twig_slot + whorl))
                secondary_id = 100000 + whorl * 1000 + slot * 10 + twig_slot
                secondary_r = _sample(primary["points"], attach_u)[3] * 0.43
                secondary = _axis(
                    secondary_id, primary_id, attach_u, 2,
                    _points(twig_angle, twig_reach, 0.035 + 0.01 * twig_slot,
                            secondary_r, droop=0.006, lateral=0.006 * side,
                            tip_ratio=0.10), whorl_id=whorl,
                    terminal=twig_slot == 0,
                    hosts=_hosts(5, 0.46, 0.98, phase=slot))
                axes.append(secondary)
                # Fine terminal shoots create broken needle masses at branch
                # ends, rather than foliage uniformly filling the crown volume.
                if twig_slot in (1, 2):
                    terminal_u = 0.61 if twig_slot == 1 else 0.73
                    terminal_r = _sample(secondary["points"], terminal_u)[3] * 0.60
                    terminal_id = 1000000 + whorl * 10000 + slot * 100 + twig_slot * 10
                    axes.append(_axis(
                        terminal_id, secondary_id, terminal_u, 3,
                        _points(twig_angle - side * 0.62, twig_reach * 0.64,
                                0.032, terminal_r, lateral=-side * 0.003,
                                tip_ratio=0.08), whorl_id=whorl, terminal=True,
                        hosts=_hosts(9, 0.12, 0.99, phase=twig_slot)))
    _normalize_envelope(axes)
    return {"species_id": "PSYL", "latin_name": "Pinus sylvestris",
            "label": "欧洲赤松 · 年轻树 / 开阔生长", "height": 7.6,
            "width": 5.3, "trunk_radius": 0.18, "axes": axes,
            "metadata": {
                "schema": "pcg-plants.species-skeleton.v1", "age_context": "young",
                "season": "evergreen", "growth_context": "open-grown, unpruned",
                "organ_kind": "short_shoot_with_six_paired_needle_fascicles", "whorl_count": len(levels),
                "identified_traits": ["dominant leader", "grouped primary branch whorls",
                                      "clear internodes", "two-needle fascicles",
                                      "unequal lower-wide crown with visible gaps"],
                "id_rule": "root=0; primary=1000+w*100+s; secondary=100000+w*1000+s*10+t; terminal=1000000+w*10000+s*100+t*10",
                "limitations": ["Seven crown whorls are a design choice, not an inferred age.",
                                "Branch counts, angles, dimensions and needle spacing are not field calibrated.",
                                "No growth, competition, annual extension or self-pruning simulation."]}}


def _oak_points(
    angle: float, reach: float, rise: float, radius: float, *,
    lateral: float, bend: float = 0.0, phase: float = 0.0,
    outward_power: float = 1.3, tip_ratio: float = 0.025,
) -> list[tuple[float, float, float, float]]:
    """Bent oak axes: early rise, later spread, and a few coherent turns.

    Large-scale bends are intentional scaffold/branch shape.  The Geometry
    Nodes seed deformation adds small variation after this structural design;
    it is not expected to turn a straight radial scaffold into an oak crown.
    """
    ca, sa = math.cos(angle), math.sin(angle)
    points = []
    for i in range(_POINT_COUNT):
        t = i / (_POINT_COUNT - 1)
        along = reach * (0.12 * t + 0.88 * t ** outward_power)
        sideways = lateral * (
            math.sin(math.pi * t) + 0.28 * math.sin(_TAU * t)
            + 0.15 * math.sin(3.0 * math.pi * t) * math.sin(phase))
        z = rise * (0.22 * t + 0.78 * math.sin(0.5 * math.pi * t))
        z += bend * math.sin(math.pi * t)
        z += 0.08 * lateral * math.sin(_TAU * t + phase) * math.sin(math.pi * t)
        r = radius * (tip_ratio + (1.0 - tip_ratio) * (1.0 - t) ** 1.08)
        points.append((ca * along - sa * sideways,
                       sa * along + ca * sideways, z, r))
    points[0] = (0.0, 0.0, 0.0, radius)
    return points


def _oak() -> dict[str, Any]:
    """Open-grown summer pedunculate oak with competing scaffold branches."""
    trunk = [
        (0.018 * math.sin(t * 3.0) * t,
         0.014 * math.sin(t * 4.2) * t,
         0.34 * t, 0.02 + 0.98 * (1.0 - t ** 2.25))
        for t in (i / (_POINT_COUNT - 1) for i in range(_POINT_COUNT))
    ]
    trunk[0] = (0.0, 0.0, 0.0, 1.0)
    axes = [_axis(0, -1, 0.0, 0, trunk)]
    # Several substantial leaders leave a SHORT common trunk at unequal
    # heights.  There is deliberately no pine-like crown-length master axis.
    leaders = ((0.48, 0.28, 0.35, 0.52), (0.57, 1.54, 0.31, 0.61),
               (0.65, 2.74, 0.39, 0.43), (0.74, 3.89, 0.33, 0.56),
               (0.81, 5.15, 0.30, 0.48))
    for leader_slot, (attach_u, angle, reach, rise) in enumerate(leaders):
        leader_id = 1000 + leader_slot
        leader_r = _sample(trunk, attach_u)[3] * (0.78 + 0.025 * math.sin(leader_slot))
        leader = _axis(
            leader_id, 0, attach_u, 1,
            _oak_points(angle, reach, rise, leader_r,
                        bend=0.025 * math.sin(leader_slot * 1.7 + 0.8),
                        lateral=0.060 * math.sin(leader_slot * 2.0 + 0.6),
                        outward_power=1.60, tip_ratio=0.022,
                        phase=leader_slot * 1.7), terminal=False)
        axes.append(leader)
        for branch_slot, branch_u in enumerate((0.27, 0.39, 0.51, 0.64, 0.76, 0.88)):
            side = 1 if (branch_slot + leader_slot) % 2 == 0 else -1
            secondary_angle = angle + side * (0.82 + 0.25 * math.sin(branch_slot * 1.9 + leader_slot))
            secondary_reach = (0.225 - 0.014 * branch_slot) * (
                0.92 + 0.18 * math.sin(branch_slot * 2.4 + leader_slot * 1.8))
            # Lower secondary branches spread near-horizontally, while upper
            # ones fill the crown roof.  This distributes terminal foliage over
            # crown depth rather than drawing five long upward V silhouettes.
            secondary_rise = (0.045, 0.10, 0.075, 0.135, 0.10, 0.11)[branch_slot]
            secondary_rise += 0.025 * math.cos(branch_slot * 1.4 + leader_slot)
            secondary_id = 100000 + leader_slot * 100 + branch_slot
            secondary_r = _sample(leader["points"], branch_u)[3] * (
                0.52 + 0.05 * math.sin(branch_slot + leader_slot))
            secondary = _axis(
                secondary_id, leader_id, branch_u, 2,
                _oak_points(secondary_angle, secondary_reach, secondary_rise,
                            secondary_r, bend=0.018 * math.sin(branch_slot + 0.7),
                            lateral=side * 0.030, outward_power=1.20,
                            tip_ratio=0.018, phase=leader_slot + branch_slot),
                terminal=False)
            axes.append(secondary)
            terminal_count = 7 + (leader_slot + branch_slot) % 2
            for twig_slot in range(terminal_count):
                terminal_u = 0.24 + 0.70 * twig_slot / (terminal_count - 1)
                twig_side = 1 if (twig_slot + branch_slot) % 2 == 0 else -1
                terminal_angle = secondary_angle + twig_side * (
                    0.77 + 0.24 * math.sin(twig_slot * 1.3 + leader_slot))
                terminal_reach = (0.082 + 0.025 * math.sin(
                    twig_slot * 1.7 + branch_slot + leader_slot * 0.9))
                terminal_rise = 0.038 + 0.058 * math.cos(
                    twig_slot * 2.1 + branch_slot * 0.7)
                terminal_id = 1000000 + leader_slot * 10000 + branch_slot * 100 + twig_slot
                terminal_r = _sample(secondary["points"], terminal_u)[3] * 0.42
                axes.append(_axis(
                    terminal_id, secondary_id, terminal_u, 3,
                    _oak_points(terminal_angle, terminal_reach, terminal_rise,
                                terminal_r, lateral=twig_side * 0.012,
                                bend=0.009 * math.sin(twig_slot + branch_slot),
                                outward_power=1.12, tip_ratio=0.025,
                                phase=twig_slot * 1.3 + leader_slot),
                    terminal=True,
                    hosts=_hosts(12 + (twig_slot % 2), 0.12, 0.99,
                                 phase=leader_slot + branch_slot + twig_slot)))
    _normalize_envelope(axes)
    return {"species_id": "QROB", "latin_name": "Quercus robur",
            "label": "夏栎 · 健康成树 / 开阔夏季", "height": 10.5,
            "width": 12.0, "trunk_radius": 0.47, "axes": axes,
            "metadata": {
                "schema": "pcg-plants.species-skeleton.v1", "age_context": "mature",
                "season": "summer, in leaf", "growth_context": "open-grown, unpruned",
                "organ_kind": "alternate_lobed_leaf", "scaffold_count": len(leaders),
                "design_revision": "oak-crown-r2",
                "identified_traits": ["short thick shared trunk", "several competing scaffolds",
                                      "ascending then spreading axes", "unequal broad crown",
                                      "alternate terminal-twig leaf hosts"],
                "id_rule": "root=0; scaffold=1000+l; secondary=100000+l*100+s; terminal=1000000+l*10000+s*100+t",
                "limitations": ["Scaffold count, branching angles and dimensions are design parameters, not field measurements.",
                                "The alternate side flag is not a claim of fixed distichous leaf geometry.",
                                "No growth, management, damage or canopy competition simulation."]}}


def make_species(species_id: str) -> dict[str, Any]:
    """Return a fresh source record; IDs and topology are stable for this v1."""
    species_id = str(species_id).strip().upper()
    if species_id == "PSYL":
        result = _pine()
    elif species_id == "QROB":
        result = _oak()
    else:
        raise ValueError(f"Unknown species {species_id!r}; expected PSYL or QROB")
    result["metadata"].update({
        "axis_count": len(result["axes"]),
        "host_count": sum(len(axis["hosts"]) for axis in result["axes"]),
        "source_points_per_axis": _POINT_COUNT,
        "source_coordinates": "object-space axis offsets; XY envelope +/-0.5, highest Z=1; root Z=0",
        "parent_u_space": "normalized polyline arc length before user width/height transforms",
        "radius_space": "multiplier of global trunk_radius in metres",
        "topology": "fixed deterministic v1; seeds deform existing axes and organs in Geometry Nodes",
        "botanical_source": ".agents/agents/blender-agent/references/pcg-plants/species-reference-cards.md",
    })
    return result
