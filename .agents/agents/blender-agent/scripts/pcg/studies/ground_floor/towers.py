"""Fixed study towers for batch 3; all dimensions are modelling estimates.

These are original, simplified reference studies, not surveyed replicas.  The
ground floor is built around its real voids; the upper occupied envelope is
closed without modelling rooms or hidden intermediate floors.
"""


def _ribbon(s, width, depth, z, height, *, y_center=0.0, bays_x=8, bays_y=6):
    """A restrained post-war horizontal window band on four external faces."""
    windows = s.part("windows")
    trim = s.part("ornament")
    for sign in (-1, 1):
        y = y_center + sign * (depth / 2 + 0.035)
        windows.box((0, y, z + height / 2), (width - 0.22, 0.075, height), "glass")
        for i in range(1, bays_x):
            x = -width / 2 + width * i / bays_x
            trim.box((x, y + sign * 0.045, z + height / 2), (0.065, 0.08, height), "metal")
    for sign in (-1, 1):
        x = sign * (width / 2 + 0.035)
        windows.box((x, y_center, z + height / 2), (0.075, depth - 0.22, height), "glass")
        for i in range(1, bays_y):
            y = y_center - depth / 2 + depth * i / bays_y
            trim.box((x + sign * 0.045, y, z + height / 2), (0.08, 0.065, height), "metal")


def _glazed_wall(s, axis, coordinate, lo, hi, bottom, top, *, spacing=2.7):
    """Visible lobby enclosure; no full box is placed behind this wall."""
    windows, trim = s.part("windows"), s.part("essential")
    if axis == "x":
        windows.box(((lo + hi) / 2, coordinate, (bottom + top) / 2),
                    (hi - lo, 0.075, top - bottom), "glass")
    else:
        windows.box((coordinate, (lo + hi) / 2, (bottom + top) / 2),
                    (0.075, hi - lo, top - bottom), "glass")
    count = max(1, round((hi - lo) / spacing))
    for i in range(count + 1):
        position = lo + (hi - lo) * i / count
        if axis == "x":
            trim.box((position, coordinate, (bottom + top) / 2),
                     (0.065, 0.12, top - bottom), "metal")
        else:
            trim.box((coordinate, position, (bottom + top) / 2),
                     (0.12, 0.065, top - bottom), "metal")
    if axis == "x":
        for z in (bottom, top):
            trim.box(((lo + hi) / 2, coordinate, z), (hi - lo, 0.12, 0.075), "metal")
    else:
        for z in (bottom, top):
            trim.box((coordinate, (lo + hi) / 2, z), (0.12, hi - lo, 0.075), "metal")


def build_british(s):
    """New Zealand House: four-storey podium, ribbon tower, recessed lobby."""
    essential, base = s.part("essential"), s.part("base")
    ornament, roof = s.part("ornament"), s.part("roof")
    podium_top, tower_top = 15.6, 69.6

    # A single stepped exterior envelope joins the podium and tower exactly.
    s.solid_grid(
        [-18.0, -10.0, 10.0, 18.0], [-13.0, -6.2, 9.8, 13.0],
        [3.9, podium_top, tower_top],
        lambda i, j, k: k == 0 or (i == 1 and j == 1),
        role="body", mat="ivory",
    )
    # The exposed undercroft soffit is necessary, not an interior floor stack.
    essential.box((0, 0, 3.84), (36.0, 26.0, 0.24), "stone")

    contacts = []
    for y in (-11.8, 11.8):
        for x in (-15.0, -9.0, -3.0, 3.0, 9.0, 15.0):
            base.cylinder((x, y, 0.11), 0.42, 0.22, "stone_dark", segments=16)
            essential.cylinder((x, y, 1.97), 0.30, 3.72, "metal_light", segments=16)
            essential.cylinder((x, y, 3.78), 0.36, 0.16, "metal", segments=16)
            contacts.append({"center_xy": [x, y], "bottom_z": 0.11, "top_z": 3.83})
    for x in (-16.8, 16.8):
        for y in (-5.8, 0.0, 5.8):
            base.cylinder((x, y, 0.11), 0.42, 0.22, "stone_dark", segments=16)
            essential.cylinder((x, y, 1.97), 0.30, 3.72, "metal_light", segments=16)
            contacts.append({"center_xy": [x, y], "bottom_z": 0.11, "top_z": 3.83})

    # The dark plinth follows the set-back envelope instead of filling the arcade.
    for x in (-13.9, 13.9):
        base.box((x, 0, 0.23), (0.32, 16.6, 0.46), "stone_dark")
    base.box((0, 8.25, 0.23), (28.1, 0.32, 0.46), "stone_dark")
    for a, b in ((-14.05, -7.5), (-5.7, 14.05)):
        base.box(((a + b) / 2, -8.25, 0.23), (b - a, 0.32, 0.46), "stone_dark")
        _glazed_wall(s, "x", -8.25, a, b, 0.46, 3.72)
    _glazed_wall(s, "x", 8.25, -14.05, 14.05, 0.46, 3.72)
    for x in (-13.9, 13.9):
        _glazed_wall(s, "y", x, -8.25, 8.25, 0.46, 3.72)
    s.door(-6.6, -8.28, 0.0, 1.8, 3.0, mat="glass")
    essential.box((-6.6, -9.1, 3.08), (5.4, 3.4, 0.22), "stone_dark")
    ornament.box((-6.6, -10.81, 3.10), (5.4, 0.10, 0.16), "metal_light")
    # The core lands inside the enclosed lobby and meets the first exposed slab.
    essential.box((2.0, 3.7, 1.95), (6.4, 6.8, 3.9), "stone_dark")
    s.door(1.0, 0.27, 0.0, 1.4, 2.7, mat="metal")

    # Three upper podium floors + one ground storey = four fixed storeys.
    for floor in range(3):
        floor_z = 3.9 + floor * 3.9
        _ribbon(s, 36.0, 26.0, floor_z + 0.80, 2.05, bays_x=12, bays_y=8)
        for y in (-13.11, 13.11):
            ornament.box((0, y, floor_z + 3.35), (36.2, 0.18, 0.23), "stone")
        for x in (-18.11, 18.11):
            ornament.box((x, 0, floor_z + 3.35), (0.18, 26.2, 0.23), "stone")

    # The tower's low horizontal bands deliberately differ from Tokyo's fins.
    for floor in range(15):
        floor_z = podium_top + floor * 3.6
        _ribbon(s, 20.0, 16.0, floor_z + 0.68, 2.12,
                y_center=1.8, bays_x=8, bays_y=6)
        for y in (-6.30, 9.90):
            ornament.box((0, y, floor_z + 3.35), (20.25, 0.18, 0.18), "stone")
        for x in (-10.10, 10.10):
            ornament.box((x, 1.8, floor_z + 3.35), (0.18, 16.25, 0.18), "stone")
    roof.box((0, 1.8, tower_top + 0.15), (20.5, 16.5, 0.30), "ivory")
    roof.box((1.8, 3.0, tower_top + 0.85), (8.0, 6.0, 1.4), "stone_dark")
    for y in (-13.0, 13.0):
        roof.box((0, y, podium_top + 0.28), (36.2, 0.25, 0.56), "stone")
    for x in (-18.0, 18.0):
        roof.box((x, 0, podium_top + 0.28), (0.25, 26.2, 0.56), "stone")

    s.meta.update({
        "reference": "London New Zealand House, 1959–63",
        "modelling_basis": "Original stylized interpretation; all dimensions estimated, not a survey",
        "estimated_dimensions_m": {"podium": [36.0, 26.0, 15.6], "tower": [20.0, 16.0, 54.0], "height": 71.15},
        "ground_floor": {"height": 3.9, "podium_storeys": 4, "upper_tower_storeys": 15,
                         "enclosure_bounds_xy": [-14.05, 14.05, -8.25, 8.25],
                         "front_arcade_clear_strip_y": [-11.35, -9.0]},
        "reference_relations": ["fixed four-storey podium", "regular horizontal ribbon tower",
                                "round metal-clad columns", "set-back glass lobby",
                                "black stone plinth", "entrance canopy", "grounded core"],
        "support_contacts": contacts,
        "core_bounds": [-1.2, 5.2, 0.3, 7.1, 0.0, 3.9],
        "suggested_closeup": {"target": [0, -7.5, 2.9], "from": [29, -36, 15]},
    })
    common_roles = ["body", "base", "essential", "windows", "doors", "roof", "ornament"]
    s.probes.extend([
        {"name": "british_front_arcade_body_clear", "origin": [-20, -10.9, 1.8],
         "direction": [1, 0, 0], "distance": 40.0, "expect": "clear", "roles": ["body"]},
        {"name": "british_front_arcade_all_clear", "origin": [-20, -10.9, 1.8],
         "direction": [1, 0, 0], "distance": 40.0, "expect": "clear", "roles": common_roles},
        {"name": "british_grounded_core_hit", "origin": [2, -1, 1.8],
         "direction": [0, 1, 0], "distance": 8.0, "expect": "hit", "roles": ["essential"]},
        {"name": "british_arcade_soffit_hit", "origin": [5, -10.9, 1.8],
         "direction": [0, 0, 1], "distance": 3.0, "expect": "hit", "roles": ["essential"]},
    ])


def build_eastasia(s):
    """Hibiya Fort Tower: stone-like base around an actual E–W Galleria."""
    essential, base = s.part("essential"), s.part("base")
    ornament, windows, roof = s.part("ornament"), s.part("windows"), s.part("roof")
    base_top, tower_top = 9.0, 139.0

    # Fixed two-level base budget.  The central Y band stays empty across X;
    # only the overhead exposed ceiling occupies it above Z=8.6.
    xs = [-17.0, -15.4, -10.6, -8.8, -2.4, 0.0, 2.4, 8.8, 10.6, 15.4, 17.0]
    ys = [-13.0, -11.8, -4.0, -3.6, 3.6, 4.0, 11.8, 13.0]

    def base_cells(i, j, k):
        if k == 2:
            return False
        if k == 1:
            return j != 3
        return ((j in (0, 6) and i in (0, 2, 4, 5, 7, 9)) or
                (i in (0, 9) and j != 3))

    s.solid_grid(xs, ys, [0.0, 7.8, 8.6, base_top], base_cells, role="base", mat="stone")
    s.solid_grid([-16.0, 16.0], [-12.5, 12.5], [base_top, tower_top],
                 {(0, 0, 0)}, role="body", mat="glass")

    contacts = []
    for y in (-4.8, 4.8):
        for x in (-13.8, -7.0, 0.0, 7.0, 13.8):
            essential.box((x, y, 4.30), (1.40, 1.50, 8.60), "concrete")
            base.box((x, y, 0.30), (1.58, 1.68, 0.60), "stone_dark")
            contacts.append({"center_xy": [x, y], "bottom_z": 0.0, "top_z": 8.60})
            # Recessed PCa-like face joints read as a material system at close range.
            for z in (1.5, 3.1, 4.7, 6.3):
                face_y = y - 0.765 if y < 0 else y + 0.765
                ornament.box((x, face_y, z), (1.42, 0.045, 0.045), "stone_dark")

    # Glazing forms the inner edges of the passage; the supporting piers sit
    # behind it, outside the reserved |Y| <= 3.6 metre circulation band.
    for y in (-4.0, 4.0):
        _glazed_wall(s, "x", y, -15.4, 15.4, 0.10, 7.80, spacing=3.08)
    for y in (-12.05, 12.05):
        for left, right in ((-15.4, -10.6), (-8.8, -2.4), (2.4, 8.8), (10.6, 15.4)):
            wall_y = -11.60 if (y < 0 and left == 2.4) else y
            _glazed_wall(s, "x", wall_y, left, right, 0.15, 7.80, spacing=2.4)
    s.door(5.6, -11.64, 0.0, 2.4, 4.8, mat="glass")
    for x in (2.4, 8.8):
        essential.box((x, -11.9, 3.9), (0.14, 0.6, 7.8), "metal")
    essential.box((5.6, -12.0, 5.15), (7.2, 2.4, 0.25), "stone_dark")
    # A grounded service core is on the north side, never in the Galleria.
    essential.box((-1.0, 8.0, 4.30), (7.0, 5.8, 8.60), "stone_dark")
    s.door(-1.0, 5.05, 0.0, 2.0, 3.5, mat="metal")

    # A continuous top slab bridges the two base wings.  This is the visible
    # Galleria roof/soffit, rather than a deleted row of facade polygons.
    essential.box((0, 0, 8.80), (34.0, 26.0, 0.40), "concrete")
    for y in (-12.92, 12.92):
        base.box((0, y, 8.47), (34.3, 0.28, 0.38), "stone_dark")
    # Two end portals frame, but do not close, the East--West opening.
    for x in (-16.85, 16.85):
        essential.box((x, 0, 8.35), (0.30, 7.2, 0.50), "stone_dark")

    # Twenty-five regular upper storeys plus the two-storey base: 27 floors.
    # Closely spaced uninterrupted fins give a different reading to London.
    for i in range(17):
        x = -16.0 + i * 2.0
        for y in (-12.68, 12.68):
            ornament.box((x, y, 74.0), (0.16, 0.38, 130.0), "metal_light")
    for i in range(11):
        y = -12.5 + i * 2.5
        for x in (-16.18, 16.18):
            ornament.box((x, y, 74.0), (0.38, 0.16, 130.0), "metal_light")
    for floor in range(26):
        z = base_top + floor * 5.2
        for y in (-12.57, 12.57):
            ornament.box((0, y, z), (32.1, 0.15, 0.16), "metal")
        for x in (-16.07, 16.07):
            ornament.box((x, 0, z), (0.15, 25.1, 0.16), "metal")
    # Low parapet only; the reference's 11F sky lobby is deliberately omitted.
    roof.box((0, 0, 139.5), (32.2, 25.2, 1.0), "stone_dark")
    for y in (-12.7, 12.7):
        roof.box((0, y, 139.94), (32.6, 0.26, 0.12), "metal_light")
    for x in (-16.3, 16.3):
        roof.box((x, 0, 139.94), (0.26, 25.6, 0.12), "metal_light")

    s.meta.update({
        "reference": "Tokyo Hibiya Fort Tower, 2021",
        "modelling_basis": "Original stylized interpretation; dimensions estimated; PCa-like cladding, not all natural stone",
        "estimated_dimensions_m": {"base": [34.0, 26.0, 9.0], "tower": [32.0, 25.0, 130.0], "height": 140.0},
        "ground_floor": {"base_height": 9.0, "base_storeys": 2, "upper_storeys": 25,
                         "passage_axis": "X", "reserved_passage_y": [-3.6, 3.6],
                         "clear_passage_height": 8.10,
                         "north_core_is_outside_passage": True},
        "reference_relations": ["fixed regular modern tower", "heavy PCa-like base",
                                "two-level East–West Galleria", "recessed glazed entrance",
                                "support piers outside passage", "grounded north core"],
        "support_contacts": contacts,
        "core_bounds": [-4.5, 2.5, 5.1, 10.9, 0.0, 8.6],
        "suggested_closeup": {"target": [0, 0, 4.2], "from": [-34, -32, 17]},
    })
    common_roles = ["body", "base", "essential", "windows", "doors", "roof", "ornament"]
    for y in (-2.6, 0.0, 2.6):
        for suffix, roles in (("body", ["body"]), ("all", common_roles)):
            s.probes.append({"name": f"eastasia_x_galleria_{y:g}_{suffix}_clear",
                             "origin": [-20, y, 1.8], "direction": [1, 0, 0],
                             "distance": 40.0, "expect": "clear", "roles": roles})
        s.probes.append({"name": f"eastasia_x_galleria_{y:g}_upper_clear",
                         "origin": [-20,y,7.9],"direction":[1,0,0],
                         "distance":40.0,"expect":"clear","roles":common_roles})
    s.probes.extend([
        {"name": "eastasia_galleria_soffit_hit", "origin": [0, 0, 2.0],
         "direction": [0, 0, 1], "distance": 8.0, "expect": "hit", "roles": ["essential"]},
        {"name": "eastasia_north_core_grounded_hit", "origin": [-1, 4.1, 1.8],
         "direction": [0, 1, 0], "distance": 8.0, "expect": "hit", "roles": ["essential"]},
    ])
    for x in (-16.85,16.85):
        s.probes.append({"name":f"eastasia_end_portal_{x:g}_clear_height",
                         "origin":[x,0,1.8],"direction":[0,0,1],"distance":8,
                         "expect":"hit","roles":["essential"],"expected_hit_z":8.1})
