"""Deterministic lower enclosures for the three-unit Hong Kong arcade study.

Dimensions are estimated design values, not a measured historical survey.  All
three states retain the accepted upper verandahs and the street-edge arcade.
Only the shop and independent residential-door enclosures retreat.  Source
upper details are routed as complete construction primitives, never selected
using final mesh vertex indices or whole-building variant meshes.
"""
from .apartments import _front_panel, _shopfront, build_eastasia
from .mesh import Study


UNITS = (-5.0, 0.0, 5.0)
COLUMNS = (-7.28, -2.5, 2.5, 7.28)
UPPER_Z = 3.6
MODES = {
    0: ("shallow-recessed-shopfronts", -2.80, -2.80),
    1: ("deep-continuous-arcade", -1.85, -1.85),
    2: ("deep-independent-residential-porches", -1.85, -0.35),
}
CONFIG = {
    "id": "EA-A", "group": "PCG_B3_EA_Apartment_Study",
    "prefix": "B3.EA.A.", "title": "Hong Kong arcade shop-house apartments",
    "style": "EA", "category": "apartments", "upper_z": UPPER_Z,
    "bounds": [[-7.615, -5.0175, -0.09], [7.615, 5.87, 13.78]],
    "closeup": 5.5,
    "supports": [{"xy": [x, -4.61], "bottom_z": 0.0,
                  "top_z": 3.435, "slab_z": 3.34,
                  "segments": [[0.0, 0.20], [0.0, 1.16], [0.0, 3.42], [3.245, 3.435]]}
                 for x in COLUMNS],
    "design_basis": "Three estimated regular pre-war Shanghai Street shop-house units; lower-depth states are original PCG design studies",
    "reference_url": "https://www.gohk.gov.hk/en/spots/spot_detail.php?spot=618+Shanghai+Street",
}


def _box(key, x0, x1, y0, y1, z0=0.0, z1=UPPER_Z):
    return {"key": key, "center": [(x0+x1)/2, (y0+y1)/2, (z0+z1)/2],
            "size": [x1-x0, y1-y0, z1-z0], "material": "plaster"}


def plan(mode):
    """Resolve six stable hosts and nine occupied lower enclosure regions."""
    if type(mode) is not int or mode not in MODES:
        raise ValueError("East Asian apartment Base Mode must be integer 0, 1 or 2")
    name, shop_y, door_y = MODES[mode]
    boxes, hosts, probes = [], [], []
    for unit, centre in enumerate(UNITS):
        boxes.extend([
            _box("shop-" + str(unit), centre-2.5, centre+1.1, shop_y, 4.8),
            _box("residence-" + str(unit), centre+1.1, centre+2.5, door_y, 4.8),
            _box("rear-stair-" + str(unit), centre+1.1, centre+2.35, 4.8, 5.55),
        ])
        shop_x, door_x = centre-0.54, centre+1.82
        hosts.extend([
            {"slot": unit*2, "position": [shop_x, shop_y-0.09, 0.0], "kind": "shopfront"},
            {"slot": unit*2+1, "position": [door_x, door_y-0.10, 0.0], "kind": "residential-entry"},
        ])
        for kind, x, front, anchor in (("shop", shop_x, shop_y, shop_y-0.09),
                                       ("residence", door_x, door_y, door_y-0.10)):
            # Stop before handles / door relief, then independently hit the
            # actual occupied shell. This tests open approach and real retreat.
            probes.extend([
                {"name": "unit%d-%s-open-approach" % (unit, kind),
                 "origin": [x, -4.1, 1.60], "direction": [0, 1, 0],
                 "distance": anchor+4.1-0.30, "expect": "clear", "output": "Geometry"},
                {"name": "unit%d-%s-enclosure" % (unit, kind),
                 "origin": [x, -4.1, 1.60], "direction": [0, 1, 0],
                 "distance": front+4.1+0.10, "expect": "hit", "output": "Body Shell",
                 "expected_position": [x, front, 1.60]},
            ])
    probes.append({"name": "continuous-arcade-cross-passage",
                   "origin": [-7.22, -3.80, 1.65], "direction": [1, 0, 0],
                   "distance": 14.44, "expect": "clear", "output": "Geometry"})
    # The rear staircase envelopes remain connected to the lower and upper
    # occupied domains, independently of the increasingly deep front recess.
    return {"mode": mode, "mode_name": name, "body_boxes": boxes,
            "opening_hosts": hosts, "probes": probes,
            "shop_enclosure_y": shop_y, "residential_enclosure_y": door_y,
            "constraints": {"continuous_arcade": True, "residential_doors": 3,
                            "upper_unchanged": True, "dimensions_are_estimates": True}}


class _UpperPart:
    """Route complete source primitives at creation time, preserving topology."""
    def __init__(self, mesh):
        self.mesh = mesh

    def box(self, center, size, material):
        # The accepted first verandah deck is centred on Z=3.6 and straddles
        # that datum. Retain the whole deck, not clipped per-vertex geometry.
        # Every source lower storefront/sign/beam has its centre below 3.6.
        if center[2] >= UPPER_Z-1e-9:
            self.mesh.box(center, size, material)
        return self


class _UpperStudy(Study):
    def __init__(self, target):
        super().__init__("EA-A-upper-construction", "Fixed upper construction", "apartments", "EA")
        self.target = target

    def part(self, role):
        return _UpperPart(self.target.part("upper_" + role))

    def solid_grid(self, xs, ys, zs, occupied, role="body", mat="plaster"):
        # Rebuild a closed upper occupied domain. The source lower envelope is
        # deliberately excluded; variable lower boxes belong to Layout.
        cells = {(i, j, k) for i in range(len(xs)-1)
                 for j in range(len(ys)-1) for k in range(len(zs)-1)
                 if zs[k] >= UPPER_Z-1e-9 and occupied(i, j, k)}
        self.target.solid_grid(xs, ys, zs, cells, role="upper_body", mat=mat)


def build_assets(s):
    """Create local storefront/door assets and fixed upper/support construction.

    ``Body`` contains only the closed upper occupied domain. Lower enclosures
    are generated from ``plan.body_boxes`` and must be unioned with that domain.
    All six hosts are mandatory in every mode, including all three residence
    doors. Their local geometry is shared; only resolved host positions vary.
    """
    build_eastasia(_UpperStudy(s))
    specs = {}
    for key, mesh in list(s.parts.items()):
        if not key.startswith("upper_") or not mesh.faces:
            if key.startswith("upper_") and not mesh.faces:
                del s.parts[key]
            continue
        stream = "Body" if key == "upper_body" else (
            "Essential" if key == "upper_essential" else "Surface")
        specs[key] = {"stream": stream, "domain": "fixed", "slot": None, "modes": [0, 1, 2]}

    def part(key, stream, domain="fixed", slot=None):
        specs[key] = {"stream": stream, "domain": domain, "slot": slot, "modes": [0, 1, 2]}
        return s.part(key)

    support = part("arcade_supports", "Essential")
    for x in COLUMNS:
        support.box((x, -4.61, 1.71), (0.45, 0.48, 3.42), "plaster")
        support.box((x, -4.61, 0.58), (0.49, 0.52, 1.16), "stone")
        support.box((x, -4.61, 0.10), (0.58, 0.61, 0.20), "stone_dark")
        support.box((x, -4.61, 3.34), (0.60, 0.62, 0.19), "ivory")
    support.box((0, -4.58, 3.47), (15.1, 0.58, 0.26), "plaster")
    # Top Z=0: the pavement supports columns without closing door approaches
    # at ankle height or creating a raised wall across a deeply recessed bay.
    part("arcade_pavement", "Essential").box((0, -0.0225, -0.045),
                                               (15.15, 9.645, 0.09), "stone")
    signs = part("fixed_shop_signs", "Surface")
    for centre in UNITS:
        signs.box((centre, -4.92, 3.29), (4.44, 0.14, 0.48), "sign")
        for z in (3.10, 3.49):
            signs.box((centre, -5.00, z), (4.29, 0.035, 0.035), "wood_light")
        for x in (centre-2.11, centre+2.11):
            signs.box((x, -5.00, 3.29), (0.035, 0.035, 0.39), "wood_light")

    for unit in range(3):
        for offset, role in ((0, "shop"), (1, "residence")):
            slot = unit*2+offset
            local = Study("EA-A-local-host", "Local arcade opening", "apartments", "EA")
            if role == "shop":
                _shopfront(local, 0, 0, 3.53, 2.67, frame="wood", sill=0.17)
            else:
                local.door(0, 0, 0.08, 0.86, 2.37, mat="wood")
                local.part("base").box((0, 0.01, 2.68), (1.10, 0.17, 0.41), "stone")
                _front_panel(local, "windows", 0, -0.10, 2.51, 0.66, 0.22, "glass")
            target = part("host%d_%s" % (slot, role), "Surface", "host", slot)
            for mesh in local.parts.values():
                index = len(target.vertices)
                target.vertices.extend(mesh.vertices)
                target.faces.extend(tuple(index+v for v in face) for face in mesh.faces)
                target.materials.extend(mesh.materials)

    s.meta["arcade_apartment_assets"] = {
        "schema": "pcg.batch3-arcade-apartment-assets/v1",
        "upper_source": "apartments.build_eastasia; whole construction primitive routing",
        "upper_body_only": True, "ground_enclosure_from_layout": True,
        "residential_host_slots": [1, 3, 5], "shop_host_slots": [0, 2, 4],
        "upper_cutoff_z": UPPER_Z, "host_coordinates": "local",
    }
    return specs
