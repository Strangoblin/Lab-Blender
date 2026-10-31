"""Fort Tower vocabulary with three explicit south-lobby enclosure layouts.

The accepted reference is unchanged.  This study retains its upper tower and
ground-floor structural grid, while the southern occupied wing changes depth.
All dimensions and the three alternatives are original modelling estimates.
No bpy, scene writes or random selection occur in this module.
"""

from .mesh import Study


FRONTS = (-12.05, -9.80, -7.40)
MODES = ("stone-street-base", "recessed-glass-lobby", "deep-galleria-colonnade")
HOST_X = (-13.0, -6.5, 0.0, 6.5, 13.0)
STRUCTURAL_X = (-13.8, -7.0, 0.0, 7.0, 13.8)
FRONT_PIER_X = (-16.25, -9.75, -3.25, 3.25, 9.75, 16.25)
UPPER_Z = 9.0


CONFIG = {
    "id": "EA-T",
    "group": "PCG_B3_EA_Tower_Study",
    "prefix": "B3.EA.T.",
    "title": "Fort Tower — galleria ground-floor study",
    "style": "EA",
    "category": "towers",
    "upper_z": UPPER_Z,
    "bounds": [[-17.8, -14.2, -0.24], [17.8, 13.6, 140.0]],
    "closeup": 12,
    "supports": [
        {"xy": [x, y], "bottom_z": 0.0, "top_z": 8.6, "slab_z": 8.6}
        for y in (-4.8, 4.8) for x in STRUCTURAL_X
    ] + [
        {"xy": [x, -12.4], "bottom_z": 0.0, "top_z": 8.6, "slab_z": 8.6}
        for x in FRONT_PIER_X
    ],
    "entry_slot": 2,
    "mode_names": list(MODES),
    "reference": "Tokyo Hibiya Fort Tower, 2021; accepted B3-EA-T upper vocabulary",
    "adaptation": [
        "Upper body, fins, floor bands and roof use the accepted reference coordinates",
        "Original ten inner supports, north core, 8.6 m soffit and 8.1 m end portals remain fixed",
        "South stone base / recessed glass lobby / deep colonnade are project-designed alternatives",
        "Closed occupied north/south wings replace the reference's thin lower enclosure skins",
    ],
}


def plan(mode):
    """Return two real occupied wings and five south-facing opening hosts."""
    if type(mode) is not int or mode not in (0, 1, 2):
        raise ValueError("Fort Tower mode must be integer 0, 1 or 2")
    front = FRONTS[mode]
    anchor = front - 0.08
    boxes = [
        {"key": "south-wing", "center": [0.0, (front - 4.0) / 2, 4.5],
         "size": [34.0, -4.0 - front, 9.0], "material": "stone"},
        {"key": "north-wing", "center": [0.0, 8.025, 4.5],
         "size": [34.0, 8.05, 9.0], "material": "stone"},
    ]
    hosts = [
        {"slot": slot, "position": [x, anchor, 0.0],
         "kind": "office-entry" if slot == 2 else "office-window"}
        for slot, x in enumerate(HOST_X)
    ]
    probes = []
    # Test all three clear circulation lanes at pedestrian and near-soffit
    # height.  These rays span both external portals, not just the centre bay.
    for y in (-3.55, -2.6, 0.0, 2.6, 3.55):
        for z in (1.8, 7.9):
            probes.append({
                "name": f"east-west-lane-y{y:g}-z{z:g}",
                "origin": [-20.0, y, z], "direction": [1, 0, 0],
                "distance": 40.0, "expect": "clear", "output": "Geometry",
            })
    for x in (-16.85, 16.85):
        probes.append({
            "name": f"end-portal-x{x:g}-headroom", "origin": [x, 0.0, 1.8],
            "direction": [0, 0, 1], "distance": 8.0,
            "expect": "hit", "expected_hit_z": 8.1, "output": "Geometry",
        })
    probes.extend([
        {"name": "galleria-exposed-soffit", "origin": [0.0, 0.0, 2.0],
         "direction": [0, 0, 1], "distance": 8.0,
         "expect": "hit", "expected_hit_z": 8.6, "output": "Essential Structure"},
        {"name": "north-core-grounded", "origin": [-1.0, 4.1, 1.8],
         "direction": [0, 1, 0], "distance": 8.0,
         "expect": "hit", "expected_position": [-1.0, 5.1, 1.8],
         "output": "Essential Structure"},
        {"name": "south-entry-occupied-boundary", "origin": [0.0, -15.0, 1.8],
         "direction": [0, 1, 0], "distance": front + 15.1,
         "expect": "hit", "expected_position": [0.0, front, 1.8],
         "output": "Body Shell"},
        {"name": "south-entry-clear-approach", "origin": [0.0, -15.0, 1.8],
         "direction": [0, 1, 0], "distance": front + 14.55,
         "expect": "clear", "output": "Geometry"},
        {"name": "south-entry-door-leaf", "origin": [0.0, front - 0.4, 1.8],
         "direction": [0, 1, 0], "distance": 0.38,
         "expect": "hit", "output": "Geometry"},
    ])
    if mode != 0:
        probes.append({
            "name": "south-exterior-colonnade-cross-passage",
            "origin": [-18.0, (front - 12.4) / 2, 1.8],
            "direction": [1, 0, 0], "distance": 36.0,
            "expect": "clear", "output": "Geometry",
        })
    return {
        "schema": "pcg.batch3-fort-galleria-layout/v1", "mode": mode,
        "mode_name": MODES[mode], "body_boxes": boxes,
        "opening_hosts": hosts, "probes": probes,
        "entry": {"slot": 2, "anchor_y": anchor, "enclosure_y": front},
        "passage": {"axis": "X", "reserved_y": [-3.6, 3.6],
                    "end_clear_height": 8.1, "interior_soffit_z": 8.6},
    }


def _glazing(surface, essential, axis, coordinate, lo, hi, bottom, top, spacing=2.7):
    """Original fixed glazing dimensions; whole closed panels and mullions."""
    horizontal = axis == "x"
    center, length, z = (lo + hi) / 2, hi - lo, (bottom + top) / 2
    surface.box((center, coordinate, z) if horizontal else (coordinate, center, z),
                (length, 0.075, top - bottom) if horizontal else (0.075, length, top - bottom), "glass")
    count = max(1, round(length / spacing))
    for i in range(count + 1):
        p = lo + length * i / count
        essential.box((p, coordinate, z) if horizontal else (coordinate, p, z),
                      (0.065, 0.12, top - bottom) if horizontal else (0.12, 0.065, top - bottom), "metal")
    for height in (bottom, top):
        essential.box((center, coordinate, height) if horizontal else (coordinate, center, height),
                      (length, 0.12, 0.075) if horizontal else (0.12, length, 0.075), "metal")


def _upper(body, surface, roof):
    """Keep every accepted upper-tower primitive and its material unchanged."""
    body.box((0, 0, 74.0), (32.0, 25.0, 130.0), "glass")
    for i in range(17):
        x = -16.0 + i * 2.0
        for y in (-12.68, 12.68):
            surface.box((x, y, 74.0), (0.16, 0.38, 130.0), "metal_light")
    for i in range(11):
        y = -12.5 + i * 2.5
        for x in (-16.18, 16.18):
            surface.box((x, y, 74.0), (0.38, 0.16, 130.0), "metal_light")
    for floor in range(26):
        z = UPPER_Z + floor * 5.2
        for y in (-12.57, 12.57):
            surface.box((0, y, z), (32.1, 0.15, 0.16), "metal")
        for x in (-16.07, 16.07):
            surface.box((x, 0, z), (0.15, 25.1, 0.16), "metal")
    roof.box((0, 0, 139.5), (32.2, 25.2, 1.0), "stone_dark")
    for y in (-12.7, 12.7):
        roof.box((0, y, 139.94), (32.6, 0.26, 0.12), "metal_light")
    for x in (-16.3, 16.3):
        roof.box((x, 0, 139.94), (0.26, 25.6, 0.12), "metal_light")


def _fixed(essential, surface):
    for y in (-4.8, 4.8):
        for x in STRUCTURAL_X:
            essential.box((x, y, 4.30), (1.40, 1.50, 8.60), "concrete")
            surface.box((x, y, 0.30), (1.58, 1.68, 0.60), "stone_dark")
            for z in (1.5, 3.1, 4.7, 6.3):
                face_y = y - 0.765 if y < 0 else y + 0.765
                surface.box((x, face_y, z), (1.42, 0.045, 0.045), "stone_dark")
    # Retained outer stone vocabulary becomes an explicit regular pier row.
    # The opening hosts fill or expose this fixed row as the enclosure retreats.
    for x in FRONT_PIER_X:
        essential.box((x, -12.4, 4.3), (1.10, 1.20, 8.60), "stone")
        surface.box((x, -12.4, 0.30), (1.26, 1.36, 0.60), "stone_dark")
        for z in (1.5, 3.1, 4.7, 6.3):
            surface.box((x, -13.0125, z), (1.12, 0.025, 0.045), "stone_dark")
    essential.box((-1.0, 8.0, 4.30), (7.0, 5.8, 8.60), "stone_dark")
    essential.box((0, 0, 8.80), (34.0, 26.0, 0.40), "concrete")
    for x in (-16.85, 16.85):
        essential.box((x, 0, 8.35), (0.30, 7.2, 0.50), "stone_dark")
    for y in (-12.92, 12.92):
        surface.box((0, y, 8.47), (34.3, 0.28, 0.38), "stone_dark")
    for y in (-4.0, 4.0):
        _glazing(surface, essential, "x", y, -15.4, 15.4, 0.10, 7.80, 3.08)
    _glazing(surface, essential, "x", 12.05, -15.4, 15.4, 0.15, 7.80, 2.4)


def _host(surface, essential, slot, family):
    entry = slot == 2
    if family == "stone":
        surface.box((0, 0.07, 4.3), (6.5, 0.12, 8.6), "stone")
        for z in (0.7, 1.8, 2.9, 4.0, 5.1, 6.2, 7.3):
            surface.box((0, -0.005, z), (6.5, 0.035, 0.045), "stone_dark")
        bottom, top, width = (0.0, 5.2, 3.0) if entry else (1.0, 6.6, 4.5)
        frame = "stone_dark"
    else:
        bottom, top, width, frame = 0.15, 8.15, 6.18, "metal"
    _glazing(surface, essential, "x", -0.045, -width / 2, width / 2, bottom, top, 1.55)
    if entry:
        # The entry is a real external glazed leaf, on its own resolved host.
        surface.box((0, -0.105, 2.6), (3.0, 0.08, 5.2), "glass")
        for x in (-1.55, 0.0, 1.55):
            essential.box((x, -0.16, 2.6), (0.10, 0.16, 5.2), frame)
        essential.box((0, -0.16, 5.25), (3.2, 0.18, 0.10), frame)
        for x in (-0.22, 0.22):
            surface.box((x, -0.25, 1.6), (0.045, 0.10, 0.65), "metal_light")
        # Two-level transom keeps the ground storey visibly taller than a shop.
        essential.box((0, -0.16, 6.75), (5.8, 0.16, 0.12), frame)
        surface.box((0, -0.07, 7.35), (5.8, 0.075, 1.05), "glass")
        depth = 1.4 if family == "stone" else 2.0
        essential.box((0, -depth / 2, 5.65), (5.8, depth, 0.25), "stone_dark")
        surface.box((0, -depth, 5.65), (5.8, 0.08, 0.18), "metal_light")


def build_assets(s):
    """Declare explicit fixed/host components; Body union excludes attachments."""
    specs = {}

    def part(key, stream, domain="fixed", slot=None, modes=(0, 1, 2)):
        specs[key] = {"stream": stream, "domain": domain, "slot": slot, "modes": list(modes)}
        return s.part(key)

    _upper(part("upper_body", "Body"), part("upper_surface", "Surface"),
           part("roof_surface", "Surface"))
    _fixed(part("fixed_essential", "Essential"), part("fixed_surface", "Surface"))
    # The whole galleria and every support stand on this local ground datum.
    # Its top is exactly Z=0, leaving the reserved above-ground passage clear.
    part("fixed_site", "Essential").box((0.0, -0.3, -0.12),
                                         (35.6, 27.8, 0.24), "stone")
    for family, modes in (("stone", (0,)), ("glass", (1, 2))):
        for slot in range(5):
            stem = f"{family}_host{slot}"
            _host(part(stem + "_surface", "Surface", "host", slot, modes),
                  part(stem + "_essential", "Essential", "host", slot, modes), slot, family)
    s.meta.update({
        "geometry_contract": "pcg.batch3-fort-galleria-assets/v1",
        "body_generated": "lower-wings", "fixed_body": "upper-tower-only",
        "reference": CONFIG["reference"], "adaptation": CONFIG["adaptation"],
        "entry_slot": 2, "host_coordinates": "local; translate by resolved opening host",
        "fixed_coordinates": "absolute", "asset_groups": len(specs),
    })
    return specs


def study_assets():
    """Convenience for pure-Python inspection; does not create a .blend."""
    study = Study("B3-EA-T-assets", CONFIG["title"], "towers", "EA")
    return study, build_assets(study)
