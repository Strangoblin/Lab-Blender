"""Deterministic British apartment base plans and reusable detail assets.

No bpy import or scene writes occur here. The shell belongs to the GN boundary
stage; this module supplies its occupied domains and separately anchored details.
"""
from .apartments import build_british
from .mesh import Study


COLUMN_X = (-8.84, -5.5, -1.5, 1.5, 5.5, 8.84)
SHOP_BAYS = ((-7.17, 2.95), (-3.5, 3.46), (3.5, 3.46), (7.17, 2.95))
MODES = {
    0: ("street-shop", -4.50, -3.30),
    1: ("arcade", -3.30, -3.30),
    2: ("deep-porch", -3.70, -2.10),
}
UPPER_Z, UPPER_TOP, ROOF_TOP = 3.8, 16.6, 19.385
SOURCE_SHOP_Y, SOURCE_ENTRY_Y = -3.78, -3.39
SHOP_BODY_OFFSET, ENTRY_BODY_OFFSET = 0.08, 0.09


def plan(mode):
    """Return one finite resolved layout, with no random draw or Blender state.

    Shop/entry Y is the actual source storefront/door helper anchor. The body
    front lies 0.08/0.09m behind it, preserving the reference's original offsets.
    Upper/fixed assets retain global coordinates and receive no translation.
    """
    if type(mode) is not int or mode not in MODES:
        raise ValueError("British apartment mode must be integer 0, 1 or 2")
    name, shop_y, entry_y = MODES[mode]
    shop_body_y, entry_body_y = shop_y + SHOP_BODY_OFFSET, entry_y + ENTRY_BODY_OFFSET
    xs = [-9.0, -1.5, 1.5, 9.0]
    ys = sorted(set((-5.0, shop_body_y, entry_body_y, 5.0)))
    zs = [0.0, UPPER_Z, UPPER_TOP]
    occupied = []
    for i in range(len(xs) - 1):
        front_y = entry_body_y if i == 1 else shop_body_y
        for j in range(len(ys) - 1):
            for k in range(2):
                if k == 1 or (ys[j] + ys[j + 1]) / 2 >= front_y:
                    occupied.append([i, j, k])
    shops = [{"index": n, "asset_prefix": "shop" + str(n),
              "center_x": x, "width": width, "anchor_y": shop_y,
              "enclosure_y": shop_body_y,
              "translation": [x, shop_y, 0.0]}
             for n, (x, width) in enumerate(SHOP_BAYS)]
    probes = [{"name": name + "-entrance-approach",
               "origin": [0.0, -5.4, 1.6], "direction": [0, 1, 0],
               "distance": entry_y - 0.35 + 5.4, "expect": "clear",
               "roles": ["body", "base", "essential", "windows", "doors", "ornament"]},
              {"name": name + "-entrance-enclosure",
               "origin": [0.0, -5.4, 1.6], "direction": [0, 1, 0],
               "distance": entry_body_y + 5.5, "expect": "hit", "roles": ["body"]}]
    for n, (x, _width) in enumerate(SHOP_BAYS):
        probes.append({"name": name + "-shop" + str(n) + "-front-space",
                       "origin": [x, -5.4, 1.6], "direction": [0, 1, 0],
                       "distance": shop_y - 0.25 + 5.4, "expect": "clear",
                       "roles": ["body", "base", "essential", "windows", "doors", "ornament"]})
        probes.append({"name": name + "-shop" + str(n) + "-enclosure",
                       "origin": [x, -5.4, 1.6], "direction": [0, 1, 0],
                       "distance": shop_body_y + 5.5, "expect": "hit", "roles": ["body"]})
    if mode in (1, 2):
        probes.append({"name": name + "-continuous-front-strip",
                       "origin": [-8.45, -4.4, 1.6], "direction": [1, 0, 0],
                       "distance": 16.9, "expect": "clear",
                       "roles": ["body", "base", "essential", "windows", "doors", "ornament"]})
    lower_domains = [
        {"name": "left-shop-bank", "min": [-9.0, shop_body_y, 0.0], "max": [-1.5, 5.0, UPPER_Z]},
        {"name": "residential-entry", "min": [-1.5, entry_body_y, 0.0], "max": [1.5, 5.0, UPPER_Z]},
        {"name": "right-shop-bank", "min": [1.5, shop_body_y, 0.0], "max": [9.0, 5.0, UPPER_Z]},
    ]
    upper_domain = {"name": "upper", "min": [-9.0, -5.0, UPPER_Z],
                    "max": [9.0, 5.0, UPPER_TOP]}
    body_boxes = [{"name": domain["name"],
                   "center": [(a + b) / 2 for a, b in zip(domain["min"], domain["max"])],
                   "size": [b - a for a, b in zip(domain["min"], domain["max"])],
                   "role": "body", "material": "brick"}
                  for domain in [upper_domain] + lower_domains]
    opening_hosts = [{"slot": n, "asset_prefix": "shop" + str(n),
                      "position": [x, shop_y, 0.0], "host_kind": "shop"}
                     for n, (x, _width) in enumerate(SHOP_BAYS)]
    opening_hosts.append({"slot": 4, "asset_prefix": "entry",
                          "position": [0.0, entry_y, 0.0], "host_kind": "residential-entry"})
    return {
        "schema": "pcg.batch3-british-apartment-layout/v1",
        "mode": mode, "mode_name": name,
        "dimensions": {"width": 18.0, "depth": 10.0, "ground_z": 0.0,
                       "upper_start_z": UPPER_Z, "upper_top_z": UPPER_TOP,
                       "roof_top_z": ROOF_TOP},
        "body_grid": {"xs": xs, "ys": ys, "zs": zs, "occupied": occupied,
                      "material": "brick", "role": "body"},
        "body_boxes": body_boxes,
        "opening_hosts": opening_hosts,
        "lower_domains": lower_domains,
        "upper_domain": upper_domain,
        "fixed": {"asset_prefix": "fixed", "translation": [0.0, 0.0, 0.0],
                  "column_x": list(COLUMN_X), "column_y": -4.83,
                  "column_size": [0.38, 0.52, 3.74],
                  "column_center_z": 1.87,
                  "beam_center": [0.0, -4.83, 3.74], "beam_size": [18.1, 0.52, 0.36]},
        "upper": {"asset_prefix": "upper", "translation": [0.0, 0.0, 0.0]},
        "shops": shops,
        "entry": {"asset_prefix": "entry", "anchor_y": entry_y,
                  "enclosure_y": entry_body_y,
                  "translation": [0.0, entry_y, 0.0], "clear_width": 1.52,
                  "door_top": 2.53, "canopy_top": 3.57},
        "probes": probes,
        "constraints": {"closed_body_components": 1, "independent_residential_entry": True,
                        "continuous_arcade_required": mode == 1,
                        "upper_geometry_changes": False,
                        "body_boundary_must_be_rebuilt": True,
                        "dimensions_are_estimates": True},
    }


def _box_bounds(center, size):
    return [[center[k] - size[k] / 2 for k in range(3)],
            [center[k] + size[k] / 2 for k in range(3)]]


def _bounds(points):
    return [[min(p[k] for p in points) for k in range(3)],
            [max(p[k] for p in points) for k in range(3)]]


class _PartRouter:
    def __init__(self, owner, role):
        self.owner, self.role = owner, role

    def _route(self, bounds, mat):
        prefix, dx, dy = self.owner.classify(self.role, bounds)
        role = prefix + "_" + self.role
        record = self.owner.records.setdefault(role, {"primitives": 0, "materials": set(),
                                                       "bounds": None})
        record["primitives"] += 1
        record["materials"].add(mat)
        local = [[p[0] + dx, p[1] + dy, p[2]] for p in bounds]
        if record["bounds"] is None:
            record["bounds"] = local
        else:
            record["bounds"] = _bounds(record["bounds"] + local)
        return self.owner.target.part(role), dx, dy

    def box(self, center, size, mat):
        target, dx, dy = self._route(_box_bounds(center, size), mat)
        target.box((center[0] + dx, center[1] + dy, center[2]), size, mat)

    def cylinder(self, center, radius, height, mat, segments=12):
        target, dx, dy = self._route(_box_bounds(center, (2 * radius, 2 * radius, height)), mat)
        target.cylinder((center[0] + dx, center[1] + dy, center[2]), radius, height,
                        mat, segments=segments)

    def prism_x(self, profile_yz, x0, x1, mat):
        bounds = _bounds([(x, y, z) for x in (x0, x1) for y, z in profile_yz])
        target, dx, dy = self._route(bounds, mat)
        target.prism_x([(y + dy, z) for y, z in profile_yz], x0 + dx, x1 + dx, mat)

    def prism_z(self, profile_xy, z0, z1, mat):
        bounds = _bounds([(x, y, z) for x, y in profile_xy for z in (z0, z1)])
        target, dx, dy = self._route(bounds, mat)
        target.prism_z([(x + dx, y + dy) for x, y in profile_xy], z0, z1, mat)


class _AssetExtraction(Study):
    """Route explicit source primitives, never indices of an assembled mesh.

    The fixed reference has only closed boxes/cylinders/prisms in these groups.
    Unexpected geometry fails instead of silently entering a wrong instance.
    """
    def __init__(self, target):
        super().__init__("B3-BR-A-assets", "British apartment details", "apartment", "British")
        self.target, self.records, self.skipped_shells = target, {}, 0

    def part(self, role):
        return _PartRouter(self, role)

    def solid_grid(self, xs, ys, zs, occupied, role="body", mat="brick"):
        if role != "body":
            raise ValueError("Unexpected non-body domain in apartment extraction")
        self.skipped_shells += 1

    def classify(self, role, bounds):
        low, high = bounds
        x = (low[0] + high[0]) / 2
        if role == "roof" or low[2] >= UPPER_Z - 1e-6:
            return "upper", 0.0, 0.0
        if role in ("essential", "base", "ornament") and (
                any(abs(x - column) < 1e-6 for column in COLUMN_X)
                or (role == "essential" and high[0] - low[0] >= 17.0)):
            return "fixed", 0.0, 0.0
        if low[0] >= -1.35 and high[0] <= 1.35:
            return "entry", 0.0, -SOURCE_ENTRY_Y
        for n, (centre, width) in enumerate(SHOP_BAYS):
            if (low[0] >= centre - width / 2 - 0.13
                    and high[0] <= centre + width / 2 + 0.13):
                return "shop" + str(n), -centre, -SOURCE_SHOP_Y
        raise ValueError("Unclassified apartment component: " + repr((role, bounds)))


def build_assets(s):
    """Populate Study-like ``s`` with static and local-origin detail groups.

    Group names are ``upper_<role>``, ``fixed_<role>``, ``shopN_<role>`` and
    ``entry_<role>``. Translate shopN/entry by their plan anchors; use the suffix
    for the final semantic output. Do not also instance the reference Body.
    """
    extraction = _AssetExtraction(s)
    build_british(extraction)
    if extraction.skipped_shells != 1:
        raise ValueError("Expected exactly one excluded reference body shell")
    records = {key: dict(value, materials=sorted(value["materials"]))
               for key, value in sorted(extraction.records.items())}
    required = {"upper_roof", "upper_windows", "upper_ornament", "fixed_essential",
                "fixed_base", "entry_doors", "entry_base"}
    if not required <= records.keys():
        raise ValueError("Apartment asset families incomplete: " + repr(sorted(required - records.keys())))
    result = {
        "schema": "pcg.batch3-british-apartment-assets/v1",
        "source": "apartments.build_british",
        "body_generated": False,
        "asset_groups": records,
        "source_shop_anchor_y": SOURCE_SHOP_Y,
        "source_entry_anchor_y": SOURCE_ENTRY_Y,
        "classification": [
            "The source solid_grid Body is explicitly excluded, including the upper shell.",
            "Explicit roof primitives and details wholly at/above Z=3.8 remain global upper assets.",
            "Ground piers match the declared fixed X grid; the full-width ground beam is fixed.",
            "The central doorway components fit X=[-1.35,1.35]; all others fit declared shop bays.",
            "Classification occurs per source primitive before mesh assembly; unknown components fail.",
        ],
    }
    s.meta["british_apartment_detail_assets"] = result
    return result
