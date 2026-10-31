"""Classic British office study and explicit ground-floor detail families.

Pure construction data: no bpy, random selection, scene writes or static Body
asset. Adelaide House supplies a material and facade vocabulary, not a surveyed
replica. The flat-site twelve-storey rectangular building is an original PCG
adaptation; the three lower enclosure depths are project design choices.
"""
from .mesh import Study


W, D, BASE, UPPER, ROOF_TOP = 24.0, 18.0, 5.4, 41.7, 43.2
WINDOW_X = (-8.8, -4.4, 0.0, 4.4, 8.8)
COLUMN_X = (-11.0, -6.6, -2.2, 2.2, 6.6, 11.0)
COLUMN_Y = -8.25
MODES = {
    0: ("closed-stone-base", -8.6, "stone"),
    1: ("recessed-glass-lobby", -6.0, "glass"),
    2: ("deep-stone-colonnade", -2.4, "glass"),
}
REFERENCE_URL = "https://historicengland.org.uk/listing/the-list/list-entry/1064621"


def plan(mode):
    """Resolve one fixed base assembly; central entrance is always host slot 2."""
    if type(mode) is not int or mode not in MODES:
        raise ValueError("Classic British tower mode must be integer 0, 1 or 2")
    name, front, family = MODES[mode]
    anchor = front - 0.08
    xs, ys, zs = [-W / 2, W / 2], [-D / 2, front, D / 2], [0.0, BASE, UPPER]
    occupied = [[0, j, k] for j in range(2) for k in range(2) if k == 1 or j == 1]
    hosts = [{"slot": slot, "position": [x, anchor, 0.0],
              "host_kind": "office-entry" if slot == 2 else "office-window",
              "family": family, "enclosure_y": front}
             for slot, x in enumerate(WINDOW_X)]
    domains = [
        {"name": "upper", "min": [-12.0, -9.0, BASE], "max": [12.0, 9.0, UPPER]},
        {"name": "lower-rear", "min": [-12.0, front, 0.0], "max": [12.0, 9.0, BASE]},
    ]
    boxes = [{"name": domain["name"], "role": "body", "material": "ivory",
              "center": [(a + b) / 2 for a, b in zip(domain["min"], domain["max"])],
              "size": [b - a for a, b in zip(domain["min"], domain["max"])]}
             for domain in domains]
    probes = [
        {"name": name + "-entrance-enclosure", "origin": [0.0, -10.0, 1.8],
         "direction": [0, 1, 0], "distance": front + 10.1,
         "expect": "hit", "roles": ["body"]},
        {"name": name + "-entrance-approach", "origin": [0.0, -10.0, 1.8],
         "direction": [0, 1, 0], "distance": anchor + 9.65,
         "expect": "clear", "roles": ["body", "essential", "windows", "ornament", "roof"]},
    ]
    if mode != 0:
        probes.append({"name": name + "-front-cross-passage", "origin": [-11.5, -7.0, 1.8],
                       "direction": [1, 0, 0], "distance": 23.0,
                       "expect": "clear", "roles": ["body", "essential", "windows", "ornament", "roof"]})
    return {
        "schema": "pcg.batch3-classic-british-tower-layout/v1", "mode": mode,
        "mode_name": name, "family": family,
        "dimensions": {"width": W, "depth": D, "ground_z": 0.0,
                       "upper_start_z": BASE, "upper_top_z": UPPER,
                       "roof_top_z": ROOF_TOP, "upper_storeys": 11},
        "body_grid": {"xs": xs, "ys": ys, "zs": zs, "occupied": occupied,
                      "role": "body", "material": "ivory"},
        "body_boxes": boxes, "upper_domain": domains[0], "lower_domains": domains[1:],
        "opening_hosts": hosts,
        "fixed": {"translation": [0.0, 0.0, 0.0], "column_x": list(COLUMN_X),
                  "column_y": COLUMN_Y, "soffit_bottom_z": 5.0, "soffit_top_z": BASE,
                  "core_bounds": [-3.0, 3.0, 3.0, 8.0, 0.0, BASE]},
        "entry": {"slot": 2, "translation": [0.0, anchor, 0.0],
                  "anchor_y": anchor, "enclosure_y": front, "clear_width": 2.1,
                  "door_top": 3.95 if family == "stone" else 4.55},
        "probes": probes,
        "constraints": {"closed_body_components": 1, "upper_geometry_changes": False,
                        "fixed_column_grid": True, "core_grounded": True,
                        "body_boundary_must_be_rebuilt": True, "dimensions_are_estimates": True,
                        "podium_or_landmark_tower": False},
    }


def _window(mesh, x, y, sill, width, height, *, facade="front", frame="ivory"):
    """Closed external panels; side facades use X as outward coordinate."""
    sign = -1.0 if facade in ("front", "left") else 1.0
    side = facade in ("left", "right")

    def box(u, depth, z, w, thick, h, mat):
        if side:
            mesh.box((x + sign * depth, u, z), (thick, w, h), mat)
        else:
            mesh.box((u, y + sign * depth, z), (w, thick, h), mat)

    center = y if side else x
    box(center, 0.035, sill + height / 2, width, 0.065, height, "glass")
    for u in (center - width / 2, center + width / 2):
        box(u, 0.10, sill + height / 2, 0.11, 0.14, height + 0.11, frame)
    for z in (sill, sill + height):
        box(center, 0.10, z, width + 0.11, 0.14, 0.11, frame)
    box(center, 0.12, sill + height * 0.52, width, 0.075, 0.065, "metal")
    box(center, 0.12, sill + height / 2, 0.055, 0.075, height, "metal")
    box(center, 0.16, sill - 0.10, width + 0.32, 0.30, 0.16, frame)


def _upper(mesh):
    for floor in range(11):
        z = BASE + floor * 3.3
        for x in WINDOW_X:
            _window(mesh, x, -9.0, z + 0.73, 1.82, 2.05)
            _window(mesh, x, 9.0, z + 0.73, 1.82, 2.05, facade="back")
        for y in (-6.6, -2.2, 2.2, 6.6):
            _window(mesh, -12.0, y, z + 0.73, 1.82, 2.05, facade="left")
            _window(mesh, 12.0, y, z + 0.73, 1.82, 2.05, facade="right")
    # Continuous narrow pilasters align with the retained ground supports in X.
    for x in COLUMN_X:
        for y in (-9.10, 9.10):
            mesh.box((x, y, (BASE + UPPER) / 2), (0.48, 0.24, UPPER - BASE), "stone")
    for y in (-8.8, -4.4, 0.0, 4.4, 8.8):
        for x in (-12.10, 12.10):
            mesh.box((x, y, (BASE + UPPER) / 2), (0.24, 0.48, UPPER - BASE), "stone")
    for center, size, mat in (
        ((0, 0, 5.60), (24.35, 18.35, 0.32), "stone"),
        ((0, 0, 41.35), (24.40, 18.40, 0.20), "stone"),
        ((0, 0, 41.60), (24.80, 18.80, 0.30), "ivory"),
        ((0, 0, 41.875), (25.0, 19.0, 0.25), "stone"),
    ):
        mesh.box(center, size, mat)


def _roof(mesh):
    mesh.box((0, 0, 42.04), (24.2, 18.2, 0.08), "roof")
    for y in (-9.1, 9.1):
        mesh.box((0, y, 42.32), (24.4, 0.24, 0.64), "ivory")
    for x in (-12.1, 12.1):
        mesh.box((x, 0, 42.32), (0.24, 18.0, 0.64), "ivory")
    mesh.box((2.8, 2.0, 42.60), (4.8, 3.6, 1.20), "stone_dark")
    for x in (1.5, 4.1):
        for z in (42.34, 42.58, 42.82):
            mesh.box((x, 0.17, z), (1.0, 0.08, 0.08), "metal_light")


def _fixed(mesh):
    mesh.box((0, 0, 5.20), (W, D, 0.40), "stone")
    mesh.box((0, 5.5, BASE / 2), (6.0, 5.0, BASE), "stone_dark")
    for x in COLUMN_X:
        mesh.box((x, COLUMN_Y, 0.125), (1.16, 1.24, 0.25), "stone_dark")
        mesh.box((x, COLUMN_Y, 2.65), (0.94, 1.02, 4.80), "stone")
        mesh.box((x, COLUMN_Y, 5.225), (1.16, 1.24, 0.35), "ivory")


def _host(surface, essential, slot, family):
    """Construct one local-origin bay; source Y=0 is the facade helper anchor."""
    entry = slot == 2
    if family == "stone":
        # Backing cladding lies behind the visible opening panel. The actual
        # occupied shell belongs solely to the rebuilt Body stage.
        surface.box((0, 0.065, 2.5), (4.4, 0.12, 5.0), "stone_dark")
        for z in (0.38, 1.08, 1.78, 2.48, 3.18, 3.88, 4.58):
            surface.box((0, -0.005, z), (4.4, 0.035, 0.035), "stone")
        if not entry:
            _window(surface, 0.0, 0.0, 1.08, 1.65, 2.82, frame="stone")
            return
        width, top = 2.1, 3.95
        for x in (-1.37, 1.37):
            essential.box((x, -0.16, 2.13), (0.36, 0.36, 4.26), "ivory")
        essential.box((0, -0.16, 4.25), (3.13, 0.40, 0.30), "ivory")
        surface.box((0, -0.20, 4.49), (3.45, 0.58, 0.18), "stone")
    else:
        width, top = (2.1, 4.55) if entry else (3.45, 4.60)
        for x in (-2.10, 2.10):
            essential.box((x, 0.01, 2.5), (0.12, 0.18, 5.0), "metal")
        surface.box((0, 0.01, 0.12), (4.4, 0.20, 0.24), "stone_dark")
        surface.box((0, 0.01, 4.85), (4.4, 0.18, 0.30), "stone_dark")
        if not entry:
            _window(surface, 0.0, 0.0, 0.25, width, top - 0.25, frame="metal")
            return
        # Glass sidelights and their closed mullions frame the main entry.
        for x in (-1.68, 1.68):
            _window(surface, x, 0.0, 0.25, 0.75, 4.30, frame="metal")
    surface.box((0, -0.045, top / 2), (width, 0.08, top), "glass")
    for x in (-width / 2, 0.0, width / 2):
        essential.box((x, -0.10, top / 2), (0.09, 0.14, top), "metal")
    for z in (0.045, top, top * 0.76):
        essential.box((0, -0.10, z), (width + 0.09, 0.14, 0.09), "metal")
    for x in (-0.16, 0.16):
        surface.box((x, -0.20, 1.48), (0.035, 0.09, 0.50), "metal_light")
    surface.box((0, -0.18, 0.035), (width + 0.18, 0.45, 0.07), "stone")


def build_assets(s):
    """Return explicit per-mesh assembly specifications; Body is never an asset.

    Every fixed group uses absolute building coordinates. Host groups use local
    coordinates and translate only by their matching ``plan.opening_hosts``.
    A mode assembles all family='all' parts plus its selected stone/glass family.
    """
    specs = {}

    def part(key, stream, domain="fixed", slot=None, family="all"):
        specs[key] = {"stream": stream, "domain": domain, "slot": slot, "family": family}
        return s.part(key)

    _fixed(part("fixed_essential", "Essential"))
    _upper(part("upper_surface", "Surface"))
    _roof(part("roof_surface", "Surface"))
    for family in ("stone", "glass"):
        for slot in range(5):
            stem = family + "_host" + str(slot)
            surface = part(stem + "_surface", "Surface", "host", slot, family)
            # Some window bays do not need additional essential pieces. Do not
            # declare empty asset meshes: only entry and glass bays create them.
            if slot == 2 or family == "glass":
                essential = part(stem + "_essential", "Essential", "host", slot, family)
            else:
                essential = None
            _host(surface, essential, slot, family)
    s.meta["classic_tower_assets"] = {
        "schema": "pcg.batch3-classic-british-tower-assets/v1", "body_generated": False,
        "reference_url": REFERENCE_URL, "host_coordinates": "local: translate by resolved host position",
        "fixed_coordinates": "absolute", "central_entry_slot": 2, "asset_groups": len(specs),
    }
    return specs


def build_reference(s):
    """Build the complete mode-0 reference from the same declared detail assets."""
    resolved = plan(0)
    grid = resolved["body_grid"]
    s.solid_grid(grid["xs"], grid["ys"], grid["zs"],
                 {tuple(cell) for cell in grid["occupied"]}, role="body", mat="ivory")
    assets = Study("B3-BR-T-classic-assets", "Classic stone office components", "tower", "BR")
    specs = build_assets(assets)
    for key, spec in specs.items():
        if spec["family"] not in ("all", "stone"):
            continue
        offset = (resolved["opening_hosts"][spec["slot"]]["position"]
                  if spec["domain"] == "host" else (0.0, 0.0, 0.0))
        role = "essential" if spec["stream"] == "Essential" else (
            "roof" if key == "roof_surface" else "windows" if spec["domain"] == "host" else "ornament")
        source, target = assets.parts[key], s.part(role)
        index = len(target.vertices)
        target.vertices.extend(tuple(p[axis] + offset[axis] for axis in range(3)) for p in source.vertices)
        target.faces.extend(tuple(index + v for v in face) for face in source.faces)
        target.materials.extend(source.materials)
    s.meta.update({
        "geometry_contract": "pcg.batch3-classic-office-reference/v1",
        "reference": "Adelaide House facade vocabulary, London, 1924-25",
        "reference_url": REFERENCE_URL,
        "documented_facts": ["Burnet and Tait, 1924-25; steel-framed building",
                             "11 storeys, two below the London Bridge approach entrance",
                             "Portland stone and grey granite; vertical emphasis and deep cornice"],
        "modelling_basis": "Original twelve-storey flat-site rectangular PCG adaptation; all dimensions estimated, not surveyed",
        "adaptation": ["One continuous rectangular body, no tower-podium or bridge-level entrance",
                       "Eleven repeated upper floors above one fixed-height ground floor",
                       "Closed stone base / recessed glass lobby / deep colonnade are project-designed states, not surveyed alternatives"],
        "estimated_dimensions_m": {"body": [W, D, UPPER], "height": ROOF_TOP},
        "ground_floor": {"height": BASE, "reference_mode": 0,
                         "enclosure_bounds_xy": [-12.0, 12.0, -8.6, 9.0],
                         "column_y": COLUMN_Y, "entry_slot": 2},
        "support_contacts": [{"center_xy": [x, COLUMN_Y], "bottom_z": 0.0, "top_z": BASE,
                              "segments": [[0.0, 0.25], [0.25, 5.05], [5.05, BASE]],
                              "slab_bottom_z": 5.0}
                             for x in COLUMN_X],
        "core_bounds": [-3.0, 3.0, 3.0, 8.0, 0.0, BASE],
        "suggested_closeup": {"target": [0.0, -6.5, 2.8], "from": [28.0, -37.0, 15.0]},
        "reference_relations": ["continuous classic stone office mass", "repeated vertical window axes",
                                "granite-like ground base", "fixed stone support grid", "deep cornice", "grounded rear core"],
    })
    s.probes.extend(resolved["probes"])
    s.probes.extend([
        {"name": "classic-stone-reference-front-door-hit", "origin": [0, -10.0, 1.8],
         "direction": [0, 1, 0], "distance": 1.7, "expect": "hit", "roles": ["windows"]},
        {"name": "classic-stone-reference-column-foot-hit", "origin": [-11.0, COLUMN_Y, -0.1],
         "direction": [0, 0, 1], "distance": 0.5, "expect": "hit", "roles": ["essential"]},
    ])
