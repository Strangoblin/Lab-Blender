"""Fixed third-batch shop-and-apartment studies, measured in metres.

These are original stylised research models, not surveyed reproductions.  The
British example deliberately straightens a repeatable stretch of Abbot's Court;
the Hong Kong example takes three regular pre-war shop-house units rather than
combining the whole conservation group into one fictitious historic building.
"""


def _front_panel(s, role, x, y, z, width, height, material, depth=0.08):
    s.part(role).box((x, y, z + height / 2), (width, depth, height), material)


def _shopfront(s, x, y, width, height, *, frame="metal_light", sill=0.18):
    """A large display window and narrower glazed shop door, behind the street."""
    p = s.part("windows")
    door_width = min(0.96, width * 0.3)
    left = x - width / 2
    split = x + width / 2 - door_width
    p.box((x, y, sill + height / 2), (width, 0.065, height), "glass")
    for xx in (left, split, x + width / 2):
        p.box((xx, y - 0.045, sill + height / 2), (0.075, 0.12, height), frame)
    for zz in (sill, sill + height, sill + height * 0.76):
        p.box((x, y - 0.045, zz), (width + 0.075, 0.12, 0.075), frame)
    p.box((left + (split - left) / 2, y - 0.045, sill + height * 0.44),
          (split - left, 0.10, 0.065), frame)
    s.part("doors").box((split + 0.12, y - 0.12, sill + 1.08),
                        (0.035, 0.065, 0.31), "metal")
    s.part("base").box((x, y + 0.025, sill / 2),
                       (width + 0.10, 0.19, sill), "stone_dark")


def _window_surround(s, x, y, sill, width, height, material="terracotta"):
    p = s.part("ornament")
    for xx in (x - width / 2 - 0.095, x + width / 2 + 0.095):
        p.box((xx, y, sill + height / 2), (0.16, 0.16, height + 0.22), material)
    p.box((x, y - 0.025, sill - 0.075), (width + 0.43, 0.24, 0.15), material)
    p.box((x, y, sill + height + 0.10), (width + 0.36, 0.18, 0.20), material)
    p.box((x, y - 0.035, sill + height + 0.25), (0.20, 0.23, 0.14), "ivory")


def build_british(s):
    """B3-BR-A: granite shop base, separate residential entrance, brick upper."""
    width, depth, ground_height, body_top = 18.0, 10.0, 3.8, 16.6
    # All lower perimeter faces follow the recessed shop/entrance boundary.
    # There is no full-height front wall hidden behind the granite pilasters.
    xs = [-9.0, -1.5, 1.5, 9.0]
    ys = [-5.0, -3.7, -3.3, 5.0]
    zs = [0.0, ground_height, body_top]

    def occupied(i, j, k):
        return k == 1 or (j >= (2 if i == 1 else 1))

    s.solid_grid(xs, ys, zs, occupied, role="body", mat="brick")
    base = s.part("base")
    essential = s.part("essential")
    ornament = s.part("ornament")
    roof = s.part("roof")

    # A continuous base and shop beam tie the six granite supports to the upper.
    # The strip behind the piers remains genuinely open up to the store fronts.
    essential.box((0, -4.83, 3.74), (18.1, 0.52, 0.36), "stone_dark")
    for x in (-8.84, -5.5, -1.5, 1.5, 5.5, 8.84):
        essential.box((x, -4.83, 1.87), (0.38, 0.52, 3.74), "stone_dark")
        base.box((x, -4.83, 0.19), (0.52, 0.64, 0.38), "stone_dark")
        ornament.box((x, -4.83, 3.47), (0.55, 0.64, 0.20), "stone")
        ornament.box((x, -5.11, 1.9), (0.20, 0.035, 2.72), "stone")

    shop_bays = ((-7.17, 2.95), (-3.5, 3.46), (3.5, 3.46), (7.17, 2.95))
    for x, bay_width in shop_bays:
        _shopfront(s, x, -3.78, bay_width, 2.72)
        ornament.box((x, -4.10, 3.18), (bay_width + 0.12, 0.25, 0.43), "sign")
        for z in (3.02, 3.34):
            ornament.box((x, -4.24, z), (bay_width - 0.12, 0.035, 0.035),
                         "wood_light")
        # A modest canopy edge marks the plane of the recessed glazed shopfront.
        ornament.box((x, -3.94, 2.96), (bay_width + 0.14, 0.42, 0.12), "stone")

    # The central entrance belongs to the dwellings, independently of the shops.
    s.door(0, -3.39, 0.08, 1.52, 2.45, mat="wood")
    for x in (-0.95, 0.95):
        base.box((x, -3.43, 1.41), (0.22, 0.36, 2.82), "stone")
    _front_panel(s, "windows", 0, -3.48, 2.56, 1.53, 0.51, "glass")
    ornament.box((0, -3.54, 3.14), (2.36, 0.54, 0.25), "terracotta")
    ornament.prism_x([(-3.80, 3.27), (-3.28, 3.27), (-3.54, 3.57)],
                     -1.18, 1.18, "terracotta")
    essential.box((0, -3.85, 0.06), (2.62, 1.10, 0.12), "stone")

    # Terracotta string courses and paired windows give the repeatable frontage
    # its Edwardian identity without borrowing the original corner/tower shape.
    for z, height, projection in ((3.99, 0.25, 0.25), (7.04, 0.16, 0.14),
                                  (10.24, 0.12, 0.11), (13.44, 0.12, 0.11),
                                  (16.40, 0.24, 0.28)):
        ornament.box((0, -5.0 - projection / 2, z),
                     (18.14, projection, height), "terracotta")
        for x in (-9.02, 9.02):
            ornament.box((x, 0, z), (0.13, 10.0, height), "terracotta")
        ornament.box((0, 5.04, z), (18.12, 0.12, height), "terracotta")

    window_axes = (-7.45, -5.95, -3.55, -2.05, 0.0, 2.05, 3.55, 5.95, 7.45)
    for floor in range(4):
        sill = 4.32 + floor * 3.2
        height = 2.06 if floor == 0 else 1.92
        for x in window_axes:
            s.window(x, -5.065, sill, 1.03, height, frame="ivory", sash=True)
            _window_surround(s, x, -5.10, sill, 1.03, height)
        for x in (-7.2, -3.6, 0.0, 3.6, 7.2):
            s.window(x, 5.055, sill, 1.35, 1.88, facade="back", frame="ivory")
        # Side windows are box-constructed because the helper only addresses Y.
        for side in (-1, 1):
            side_x = side * 9.055
            for y in (-2.1, 1.0, 3.6):
                s.part("windows").box((side_x, y, sill + 0.93),
                                       (0.07, 1.22, 1.86), "glass")
                for yy in (y - 0.66, y + 0.66):
                    ornament.box((side_x, yy, sill + 0.93),
                                 (0.13, 0.11, 2.04), "terracotta")
                for z in (sill - 0.04, sill + 0.93, sill + 1.92):
                    ornament.box((side_x, y, z), (0.13, 1.42, 0.11), "ivory")

    # The brick piers between window pairs carry inset terracotta panels.
    for x in (-8.48, -4.74, -1.07, 1.07, 4.74, 8.48):
        ornament.box((x, -5.07, 10.0), (0.18, 0.12, 11.58), "terracotta")
        for z in (7.67, 10.87, 14.07):
            ornament.box((x, -5.16, z), (0.37, 0.12, 0.51), "brick_dark")

    roof.box((0, 0, 16.74), (18.48, 10.40, 0.25), "terracotta")
    roof.box((0, 0, 16.94), (18.18, 10.16, 0.15), "stone")
    roof.box((0, -4.92, 17.28), (18.12, 0.22, 0.62), "brick")
    roof.box((0, 4.92, 17.28), (18.12, 0.22, 0.62), "brick")
    for x in (-8.96, 8.96):
        roof.box((x, 0, 17.28), (0.22, 9.9, 0.62), "brick")
    for y in (-4.92, 4.92):
        roof.box((0, y, 17.63), (18.27, 0.35, 0.12), "stone")
    for x in (-8.96, 8.96):
        roof.box((x, 0, 17.63), (0.35, 10.14, 0.12), "stone")
    # Low ridge and brick chimneys are visible roof features, with no roof rooms.
    roof.prism_x([(-4.72, 17.01), (0.0, 18.15), (4.72, 17.01)],
                 -8.70, 8.70, "roof")
    for x in (-6.2, 6.2):
        roof.box((x, 1.1, 18.1), (0.80, 1.15, 1.6), "brick")
        roof.box((x, 1.1, 18.94), (0.97, 1.32, 0.17), "stone")
        for y in (0.80, 1.39):
            roof.cylinder((x, y, 19.19), 0.14, 0.39, "terracotta", segments=10)

    s.meta.update({
        "study_id": "B3-BR-A",
        "reference_name": "Abbot's Court, London, 1901-02",
        "adaptation": "Original stylised straight repeatable frontage; not the original curved block.",
        "dimensions_are_estimates": True,
        "estimated_dimensions_m": {"width": width, "depth": depth,
                                    "ground_storey": ground_height,
                                    "upper_storeys": 4, "top": 19.385},
        "ground_floor_family": "granite-piers / recessed-shops / independent-residential-entry",
        "clear_ground_strip_y": [-4.51, -4.31],
        "features": ["granite shop pilasters", "four separately glazed shop bays",
                     "independent central residential entrance", "terracotta paired-window rhythm",
                     "red-brick upper storeys", "continuous cornice and brick parapet"],
    })
    s.probes.append({"name": "british-apartment-recessed-frontage-continuity",
                     "origin": [-8.45, -4.40, 1.60], "direction": [1, 0, 0],
                     "distance": 16.9, "expect": "clear", "roles": ["body", "essential", "base"]})
    s.probes.append({"name": "british-apartment-shop-enclosure",
                     "origin": [-7.15, -4.40, 1.60], "direction": [0, 1, 0],
                     "distance": 1.1, "expect": "hit", "roles": ["body"]})


def build_eastasia(s):
    """B3-EA-A: three pre-war Hong Kong shop-house bays and a true arcade."""
    unit_centres = (-5.0, 0.0, 5.0)
    # The three staircase envelopes project on the rear.  They are closed
    # exterior shells only, not unseen interior stairs or full building floors.
    xs = [-7.5, -3.9, -2.65, 1.1, 2.35, 6.1, 7.35, 7.5]
    ys = [-4.8, -3.4, -2.8, 4.8, 5.55]
    zs = [0.0, 3.6, 12.6]

    def occupied(i, j, k):
        if j == 3:
            return i in (1, 3, 5)
        return j >= (1 if k == 1 else 2)

    s.solid_grid(xs, ys, zs, occupied, role="body", mat="plaster")
    essential = s.part("essential")
    base = s.part("base")
    ornament = s.part("ornament")
    roof = s.part("roof")

    # Piers lie at the street edge; the continuous corridor runs behind them.
    # Every support touches the visible balcony slab/beam above and the pavement.
    for x in (-7.28, -2.5, 2.5, 7.28):
        essential.box((x, -4.61, 1.71), (0.45, 0.48, 3.42), "plaster")
        base.box((x, -4.61, 0.58), (0.49, 0.52, 1.16), "stone")
        base.box((x, -4.61, 0.10), (0.58, 0.61, 0.20), "stone_dark")
        ornament.box((x, -4.61, 3.34), (0.60, 0.62, 0.19), "ivory")
    essential.box((0, -4.58, 3.47), (15.1, 0.58, 0.26), "plaster")
    essential.box((0, -4.08, 3.60), (15.18, 1.65, 0.18), "concrete")
    base.box((0, -3.83, 0.045), (15.15, 2.03, 0.09), "stone")

    for centre in unit_centres:
        # A shop door and residential door remain independently legible.
        _shopfront(s, centre - 0.54, -2.89, 3.53, 2.67, frame="wood", sill=0.17)
        s.door(centre + 1.82, -2.90, 0.08, 0.86, 2.37, mat="wood")
        base.box((centre + 1.82, -2.89, 2.68), (1.10, 0.17, 0.41), "stone")
        _front_panel(s, "windows", centre + 1.82, -3.00, 2.51, 0.66, 0.22, "glass")
        ornament.box((centre, -4.92, 3.29), (4.44, 0.14, 0.48), "sign")
        # Blank framed signboards establish old shop scale without trademarks.
        for z in (3.10, 3.49):
            ornament.box((centre, -5.00, z), (4.29, 0.035, 0.035), "wood_light")
        for x in (centre - 2.11, centre + 2.11):
            ornament.box((x, -5.00, 3.29), (0.035, 0.035, 0.39), "wood_light")

    # Three upper residential levels have open verandahs.  Only visible balcony
    # decks are made; there are no hidden floor plates behind the upper walls.
    for floor in range(3):
        deck = 3.6 + floor * 3.0
        if floor:
            essential.box((0, -4.08, deck), (15.18, 1.65, 0.16), "concrete")
        for centre in unit_centres:
            for x in (centre - 1.15, centre + 0.35):
                s.window(x, -3.47, deck + 0.61, 1.05, 1.75, frame="wood", sash=True)
                ornament.box((x, -3.55, deck + 2.47), (1.30, 0.19, 0.17), "ivory")
                ornament.box((x, -3.53, deck + 0.49), (1.30, 0.18, 0.17), "stone")
            s.door(centre + 1.78, -3.47, deck + 0.10, 0.82, 2.21, mat="wood")
            # Slender open rails sit atop a low tiled wall, not a solid balcony.
            base.box((centre, -4.78, deck + 0.24), (4.48, 0.13, 0.35), "stone")
            for rail_z in (deck + 0.46, deck + 1.02):
                ornament.box((centre, -4.79, rail_z), (4.48, 0.07, 0.065), "metal")
            for n in range(14):
                x = centre - 2.16 + n * (4.32 / 13)
                ornament.box((x, -4.79, deck + 0.73), (0.035, 0.045, 0.56), "metal")
            # Rear stair landings register as small high slit windows.
            s.window(centre + 1.7, 5.61, deck + 1.08, 0.57, 1.13,
                     facade="back", frame="wood")
            s.window(centre - 0.85, 4.86, deck + 0.66, 1.45, 1.70,
                     facade="back", frame="wood")
        for x in (-7.28, -2.5, 2.5, 7.28):
            # Visible verandah posts line up with the ground-level arcade piers.
            essential.box((x, -4.61, deck + 1.51), (0.23, 0.28, 2.96), "plaster")
            ornament.box((x, -4.61, deck + 0.20), (0.34, 0.37, 0.25), "stone")
            ornament.box((x, -4.61, deck + 2.78), (0.34, 0.38, 0.20), "ivory")
        # Narrow party-wall fins close the two outside balcony ends while the
        # three street-facing bays and their railings remain visibly open.
        for x in (-7.43, 7.43):
            essential.box((x, -4.07, deck + 1.47), (0.14, 1.47, 2.95), "plaster")

    essential.box((0, -4.08, 12.61), (15.22, 1.70, 0.19), "concrete")
    roof.box((0, 0.7, 12.67), (15.10, 8.30, 0.17), "roof")
    for centre in unit_centres:
        roof.box((centre + 1.725, 5.16, 12.68), (1.37, 0.89, 0.20), "roof")
        # The stepped parapet belongs to each five-metre shop-house unit.
        roof.box((centre, -4.71, 13.06), (4.87, 0.24, 0.73), "plaster")
        roof.box((centre, -4.72, 13.51), (2.05, 0.26, 0.32), "ivory")
        roof.box((centre, -4.75, 13.72), (2.25, 0.34, 0.12), "stone")
        ornament.box((centre, -4.86, 13.07), (1.28, 0.06, 0.34), "stone")
        roof.box((centre, -4.73, 13.45), (4.93, 0.37, 0.13), "stone")
    roof.box((0, 4.73, 13.02), (15.1, 0.22, 0.62), "plaster")
    for x in (-7.44, 7.44):
        roof.box((x, 0.0, 13.02), (0.20, 9.58, 0.62), "plaster")

    # Side elevations retain doors/windows only where an actual exterior wall
    # exists.  The upper body starts behind the verandah at Y=-3.4.
    for side in (-1, 1):
        for level in range(3):
            sill = 4.25 + level * 3.0
            for y in (-1.4, 1.4, 3.8):
                x = side * 7.55
                s.part("windows").box((x, y, sill + 0.78), (0.07, 0.98, 1.56), "glass")
                for yy in (y - 0.55, y + 0.55):
                    ornament.box((x, yy, sill + 0.78), (0.13, 0.09, 1.74), "wood")
                for z in (sill - 0.04, sill + 0.78, sill + 1.61):
                    ornament.box((x, y, z), (0.13, 1.18, 0.09), "wood")

    s.meta.update({
        "study_id": "B3-EA-A",
        "reference_name": "Regular pre-war units, 620-626 Shanghai Street, Hong Kong",
        "adaptation": "Three estimated regular shop-house units; excludes post-war and renewal additions.",
        "dimensions_are_estimates": True,
        "estimated_dimensions_m": {"width": 15.0, "depth_including_stair_envelopes": 10.35,
                                    "ground_storey": 3.6, "upper_storeys": 3, "top": 13.78},
        "ground_floor_family": "continuous-arcade / recessed-shops / separate-residential-doors",
        "clear_arcade_strip_y": [-4.20, -3.25],
        "features": ["three linked shop-house units", "uninterrupted ground arcade",
                     "recessed shopfronts and residential doors", "exterior stair envelopes",
                     "open metal-railed upper verandahs", "stepped plaster parapets",
                     "blank historic-scale signboard bands"],
    })
    s.probes.append({"name": "eastasia-apartment-arcade-continuity",
                     "origin": [-7.22, -3.80, 1.65], "direction": [1, 0, 0],
                     "distance": 14.44, "expect": "clear", "roles": ["body", "essential", "base"]})
    s.probes.append({"name": "eastasia-apartment-shop-enclosure",
                     "origin": [-5.0, -3.8, 1.65], "direction": [0, 1, 0],
                     "distance": 1.2, "expect": "hit", "roles": ["body"]})
