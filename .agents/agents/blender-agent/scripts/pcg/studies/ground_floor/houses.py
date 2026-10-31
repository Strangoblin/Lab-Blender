"""Fixed street-house studies for batch 3, built from original simple geometry.

These are feature studies after the cited buildings, not measured reconstructions.
Coordinates are metres; street/front is -Y and pavement level is Z=0.
"""


def _surround(s, x, y, sill, width, height, mat="stone", depth=0.13):
    """A modest sill and lintel, separate from the window's own frame."""
    trim = s.part("ornament")
    trim.box((x, y, sill - 0.075), (width + 0.22, depth, 0.15), mat)
    trim.box((x, y + 0.01, sill + height + 0.065),
             (width + 0.20, depth - 0.015, 0.13), mat)


def _railing(s, a, b, bottom, height=1.03, spacing=0.19):
    """Straight street-area railing; a/b are XY points, bottom is pavement Z."""
    rail = s.part("essential")
    if not hasattr(s,'_railing_posts'):
        s._railing_posts=set()
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = (dx * dx + dy * dy) ** 0.5
    count = max(1, int(length / spacing))
    rail.beam((a[0], a[1], bottom + height),
              (b[0], b[1], bottom + height), 0.055, 0.055, "metal")
    rail.beam((a[0], a[1], bottom + 0.31),
              (b[0], b[1], bottom + 0.31), 0.035, 0.035, "metal")
    for index in range(count + 1):
        t = index / count
        x, y = a[0] + dx * t, a[1] + dy * t
        key=tuple(round(v,6) for v in (x,y,bottom,height))
        if key not in s._railing_posts:
            s._railing_posts.add(key)
            rail.box((x, y, bottom + height / 2),
                     (0.032, 0.032, height), "metal")


def build_british(s):
    """Three contiguous Georgian street-house bays with real entrance recesses."""
    centres = (-5.8, 0.0, 5.8)
    half_w, front, back = 8.7, -4.7, 4.7
    ground_top, cornice = 3.75, 10.65
    s.meta.update({
        "study_id": "B3-BR-H",
        "reference": "Gower Street 1–7, London; characteristic regular terrace bays",
        "source": "https://historicengland.org.uk/listing/the-list/list-entry/1322171",
        "scope": "Three contiguous street-house units, rusticated ground floor, "
                 "brick upper walls, sash axes, recessed doors, raised bridges, "
                 "enclosed sunken front areas, mansard dormers and chimney stacks.",
        "adaptation": "Original feature study, not a survey or exact address replica; "
                      "mansard and repeated intermediate bays are a regularized adaptation.",
        "estimated_dimensions_m": {"width": 17.4, "depth": 9.4,
                                   "cornice_height": 10.65, "maximum_height": 14.5,
                                   "front_area_depth": 2.2, "front_area_floor": -1.0},
        "ground_floor_boundary_z": ground_top,
        "door_threshold_z": 0.66,
        "necessary_relations": ["Door recess remains clear in front of the door leaf",
                                "Stairs end at the raised door bridge",
                                "Area floor, retaining sides and guard rails are present",
                                "Upper sash axes and continuous cornice span all three units"],
        "excluded": "Basement rooms, room partitions, furniture, measured detailing, "
                    "corner blind windows and address-specific plaques.",
    })

    # All body pieces are closed solids. The doorway is an omitted front cell,
    # with its back and reveals supplied by the occupied neighbouring cells.
    door_centres = [c - 1.70 for c in centres]
    xs = sorted({-half_w, half_w,
                 *[value for d in door_centres for value in (d - 0.67, d + 0.67)]})
    ys = [front, front + 0.58, back]
    zs = [0.66, 3.12, ground_top]

    def occupied(i, j, k):
        midpoint = (xs[i] + xs[i + 1]) * 0.5
        door_cell = any(abs(midpoint - d) < 0.66 for d in door_centres)
        return not (j == 0 and k == 0 and door_cell)

    s.solid_grid(xs, ys, zs, occupied, role="base", mat="ivory")
    s.part("base").box((0, 0, -0.17), (17.4, 9.4, 1.66), "brick_dark")
    s.part("body").box((0, 0, (ground_top + cornice) / 2),
                        (17.4, 9.4, cornice - ground_top), "brick")

    # Continuous street and real downstands enclose the external sunken areas.
    site = s.part("site")
    site.box((0, -7.35, -0.075), (18.1, 1.1, 0.15), "stone")
    site.box((0, -5.80, -1.09), (17.85, 2.20, 0.18), "stone_dark")
    site.box((0, -6.91, -0.54), (17.85, 0.18, 1.08), "stone")
    for x in (-8.83, 8.83):
        site.box((x, -5.80, -0.54), (0.18, 2.40, 1.08), "stone")
    for x in (-2.9, 2.9):
        site.box((x, -5.80, -0.54), (0.14, 2.18, 1.08), "stone_dark")
    site.box((0, 4.97, -0.08), (18.0, 0.54, 0.16), "stone")

    essential = s.part("essential")
    ornament = s.part("ornament")
    for centre, door_x in zip(centres, door_centres):
        # The bridge occupies only the doorway lane; adjacent basement wells
        # remain open below street level and are not hidden by a ground slab.
        essential.box((door_x, -4.94, 0.58), (1.50, 1.54, 0.16), "stone")
        for step in range(3):
            h = (step + 1) * 0.22
            essential.box((door_x, -6.58 + step * 0.35, h / 2),
                          (1.50, 0.35, h), "stone")
        # Final landing meets the last stair and continues to the recessed leaf.
        essential.box((door_x, -5.56, 0.58), (1.50, 0.40, 0.16), "stone")
        for side in (-1, 1):
            x = door_x + side * 0.72
            essential.beam((x, -6.76, 1.02), (x, -5.70, 1.67),
                           0.045, 0.045, "metal")
            essential.beam((x, -5.70, 1.67), (x, -4.27, 1.67),
                           0.045, 0.045, "metal")
            for y, zbase in ((-6.67, 0.0), (-6.06, 0.44), (-5.55, 0.66),
                             (-4.42, 0.66)):
                top = 1.67 if y >= -5.70 else 1.02 + (y + 6.76) * 0.65 / 1.06
                essential.box((x, y, (zbase + top) / 2),
                              (0.037, 0.037, top - zbase), "metal")
        # Independent entrance architrave and transom; the door is really set back.
        s.door(door_x, -4.125, 0.66, 1.10, 2.20, mat="wood")
        for x in (door_x - 0.62, door_x + 0.62):
            ornament.box((x, -4.73, 1.88), (0.15, 0.18, 2.44), "stone")
        ornament.box((door_x, -4.74, 3.10), (1.48, 0.25, 0.18), "stone")
        s.part("windows").box((door_x, -4.13, 2.99), (1.10, 0.035, 0.23), "glass")
        for x in (door_x - 0.37, door_x, door_x + 0.37):
            s.part("windows").box((x, -4.16, 2.99), (0.025, 0.04, 0.23), "ivory")

        for offset in (0.15, 1.82):
            x = centre + offset
            s.window(x, -4.735, 1.23, 1.13, 1.72,
                     frame="ivory", glazing="glass")
            _surround(s, x, -4.77, 1.23, 1.13, 1.72)
            s.window(x, -4.735, -0.78, 1.08, 0.90,
                     frame="ivory", glazing="glass")
        for sill, height in ((4.28, 1.76), (6.95, 1.56), (9.15, 1.08)):
            for offset in (-1.70, 0.0, 1.70):
                x = centre + offset
                s.window(x, -4.735, sill, 1.10, height)
                _surround(s, x, -4.77, sill, 1.10, height)
                # Back is intentionally complete, but simpler than the street face.
                s.window(x, 4.735, sill, 1.05, height,
                         facade="back", frame="ivory", glazing="glass")

        # Rustication lines only follow existing ground wall spans.
        for z in (1.05, 1.48, 1.91, 2.34, 2.77, 3.20, 3.59):
            intervals = [(centre - 2.9, centre + 2.9)]
            if z < 3.12:
                intervals = [(centre - 2.9, door_x - 0.69),
                             (door_x + 0.69, centre + 2.9)]
            for left, right in intervals:
                ornament.box(((left + right) / 2, -4.705, z),
                             (right - left, 0.018, 0.022), "stone_dark")
        # Front boundary is interrupted at each staircase instead of fencing doors shut.
        left, right = centre - 2.9, centre + 2.9
        _railing(s, (left, -6.98), (door_x - 0.82, -6.98), 0.0)
        _railing(s, (door_x + 0.82, -6.98), (right, -6.98), 0.0)
        # Dormers are solid projections attached to the roof, with their own caps.
        for offset in (-1.15, 1.15):
            x = centre + offset
            essential.box((x, -4.16, 11.78), (1.23, 1.15, 1.43), "ivory")
            s.window(x, -4.755, 11.28, 0.90, 1.05,
                     frame="ivory", glazing="glass")
            s.part("roof").prism_x(
                [(-4.84, 12.48), (-4.84, 12.61), (-3.52, 12.84),
                 (-3.52, 12.70)], x - 0.70, x + 0.70, "roof")

    # Continuous moulded sill line and cornice make the terrace read as one row.
    for z, height, depth in ((3.75, 0.20, 0.19), (10.47, 0.16, 0.20),
                             (10.65, 0.20, 0.32)):
        ornament.box((0, -4.73, z), (17.50, depth, height), "ivory")
        ornament.box((0, 4.73, z), (17.50, depth, height), "ivory")
    for x in (-8.71, 8.71):
        ornament.box((x, 0, 10.65), (0.26, 9.72, 0.20), "ivory")
    s.part("roof").prism_x(
        [(-4.91, 10.75), (-3.63, 12.86), (0.0, 13.30),
         (3.63, 12.86), (4.91, 10.75)], -8.78, 8.78, "roof")
    for x in (-8.06, -2.90, 2.90, 8.06):
        essential.box((x, 2.65, 13.40), (0.82, 0.95, 1.38), "brick_dark")
        ornament.box((x, 2.65, 14.07), (0.96, 1.09, 0.16), "stone")
        for y in (2.40, 2.86):
            ornament.cylinder((x, y, 14.33), 0.135, 0.38, "terracotta", segments=12)
    _railing(s, (-8.82, -6.98), (-8.82, -4.76), 0.0)
    _railing(s, (8.82, -6.98), (8.82, -4.76), 0.0)
    s.probes.extend([
        {"name": "central_door_recess_is_real", "origin": [-1.70, -4.64, 1.60],
         "direction": [0, 1, 0], "distance": 0.36, "expect": "clear",
         "roles": ["body", "base"]},
        {"name": "central_recess_ends_at_door", "origin": [-1.70, -4.64, 1.60],
         "direction": [0, 1, 0], "distance": 0.80, "expect": "hit",
         "roles": ["doors"]},
        {"name": "central_front_area_has_open_air", "origin": [0.20, -5.80, 0.40],
         "direction": [0, 0, -1], "distance": 1.10, "expect": "clear",
         "roles": ["body", "base", "essential", "site"]},
        {"name": "central_front_area_has_floor", "origin": [0.20, -5.80, -0.65],
         "direction": [0, 0, -1], "distance": 0.60, "expect": "hit",
         "roles": ["site"]},
    ])


def build_eastasia(s):
    """A low two-storey Kyoto street unit, rather than a miniature merchant estate."""
    s.meta.update({
        "study_id": "B3-EA-H",
        "reference": "Sugimoto Residence, Kyoto; adapted street-facing omoteya unit",
        "source": "https://www.sugimotoke.or.jp/about/introduction/",
        "scope": "Low second storey with mushiko-style slit windows, deep continuous "
                 "eaves, timber koshi, projecting de-goshi, large sliding door and "
                 "localized recessed entry.",
        "adaptation": "Original feature study, not a survey; one regularized street unit, "
                      "not the full roughly 30x52m merchant compound.",
        "estimated_dimensions_m": {"width": 12.0, "depth": 8.8,
                                   "second_floor_start": 2.65, "eaves_height": 4.12,
                                   "maximum_height": 6.32},
        "ground_floor_boundary_z": 2.65,
        "door_threshold_z": 0.18,
        "necessary_relations": ["Low upper-storey proportions",
                                "Continuous lean-to eave covers the timber street facade",
                                "Projecting lattice bay stays outside the original wall plane",
                                "Recessed large door remains behind an open entrance reveal"],
        "excluded": "Rear storehouses, gardens, courtyard plan, internal rooms, furniture "
                    "and contemporary concrete pilotis.",
    })
    front, back = -4.4, 4.4
    xs, ys, zs = [-6.0, 2.85, 4.85, 6.0], [front, -3.72, back], [0.18, 2.46, 2.65]

    def occupied(i, j, k):
        return not (i == 1 and j == 0 and k == 0)

    s.solid_grid(xs, ys, zs, occupied, role="base", mat="plaster")
    s.part("body").prism_x([(-4.4, 2.65), (4.4, 2.65), (4.4, 4.25),
                            (0.0, 5.96), (-4.4, 4.25)], -6.0, 6.0, "plaster")
    s.part("base").box((0, 0, 0.09), (12.0, 8.8, 0.18), "stone_dark")
    site = s.part("site")
    site.box((0, -5.16, -0.06), (12.8, 1.55, 0.12), "stone")
    site.box((3.85, -4.37, 0.09), (2.0, 1.35, 0.18), "stone_dark")
    site.box((0, 4.68, -0.045), (12.6, 0.60, 0.09), "stone")

    essential, ornament = s.part("essential"), s.part("ornament")
    # Timber structure is a necessary visible first-storey frame, not random trim.
    for x in (-5.90, -3.65, -1.40, 0.78, 2.72, 4.98, 5.90):
        essential.box((x, -4.46, 1.40), (0.16, 0.18, 2.48), "wood")
        essential.box((x, -4.46, 0.21), (0.25, 0.25, 0.18), "stone_dark")
    for z, height in ((0.34, 0.18), (2.39, 0.22), (2.68, 0.16)):
        # Sill beam is interrupted at the full-height entrance.
        intervals = [(-6.0, 2.85), (4.85, 6.0)] if z < 0.6 else [(-6.0, 6.0)]
        for left, right in intervals:
            essential.box(((left + right) / 2, -4.47, z),
                          (right - left, 0.20, height), "wood")
    s.door(3.85, -3.745, 0.18, 1.76, 2.20, mat="wood")
    for index in range(10):
        x = 3.05 + index * 0.178
        ornament.box((x, -3.785, 1.28), (0.028, 0.025, 2.04), "wood_light")
    ornament.box((3.85, -3.81, 1.28), (0.05, 0.035, 0.36), "metal")

    # A genuine projecting volume with a dark glazed face and finely spaced koshi.
    essential.box((-3.30, -4.64, 1.35), (4.25, 0.55, 2.02), "wood")
    s.part("windows").box((-3.30, -4.93, 1.45), (4.0, 0.045, 1.62), "glass")
    for x in (-5.48, -1.12):
        essential.box((x, -4.68, 1.38), (0.13, 0.67, 2.08), "wood")
    for index in range(29):
        x = -5.31 + index * (4.02 / 28)
        ornament.box((x, -4.975, 1.45), (0.031, 0.055, 1.78), "wood_light")
    for z in (0.57, 1.04, 1.64, 2.31):
        ornament.box((-3.30, -4.985, z), (4.18, 0.075, 0.055), "wood")
    essential.box((-3.30, -4.74, 0.37), (4.52, 0.83, 0.18), "wood")
    # Two flatter shop/room lattice panels distinguish the projecting bay.
    for centre, width in ((-0.30, 1.56), (1.65, 1.48)):
        s.part("windows").box((centre, -4.425, 1.36), (width, 0.04, 1.68), "glass")
        for index in range(11):
            x = centre - width / 2 + index * width / 10
            ornament.box((x, -4.49, 1.36), (0.029, 0.045, 1.77), "wood_light")
        for z in (0.48, 1.08, 1.65, 2.24):
            ornament.box((centre, -4.50, z), (width + 0.12, 0.06, 0.055), "wood")
    essential.box((5.48, -4.44, 1.35), (0.78, 0.12, 1.94), "wood")

    # Plaster-framed mushiko windows read as dense light fins over dark slits.
    for centre, width in ((-4.65, 1.35), (-2.65, 1.35), (-0.65, 1.35),
                          (1.35, 1.35), (3.35, 1.35), (5.02, 0.90)):
        s.part("windows").box((centre, -4.43, 3.61), (width, 0.055, 0.66), "glass")
        count = 11 if width > 1.0 else 8
        for index in range(count + 1):
            x = centre - width / 2 + index * width / count
            ornament.box((x, -4.485, 3.61), (0.045, 0.09, 0.70), "ivory")
        for z in (3.255, 3.965):
            ornament.box((centre, -4.475, z), (width + 0.12, 0.11, 0.085), "ivory")

    # A tiled gable roof with shallow verge/ridge caps: no imported model assets.
    roof = s.part("roof")
    roof.prism_x([(-5.13, 4.12), (0.0, 6.13), (0.0, 5.98), (-5.13, 3.97)],
                 -6.22, 6.22, "roof")
    roof.prism_x([(0.0, 6.13), (5.13, 4.12), (5.13, 3.97), (0.0, 5.98)],
                 -6.22, 6.22, "roof")
    roof.box((0, 0, 6.20), (12.55, 0.30, 0.24), "roof")
    for index in range(40):
        x = -6.14 + index * 12.28 / 39
        for sign in (-1, 1):
            roof.beam((x, 0.06 * sign, 6.14), (x, 5.12 * sign, 4.16),
                      0.035, 0.032, "stone_dark")
    for x in (-6.24, 6.24):
        for sign in (-1, 1):
            roof.beam((x, 0, 6.19), (x, 5.16 * sign, 4.16),
                      0.115, 0.10, "roof")
    # Continuous front canopy is lower and shallower than the main roof.
    roof.prism_x([(-5.22, 2.67), (-5.22, 2.81), (-4.14, 3.08), (-4.14, 2.94)],
                 -6.25, 6.25, "roof")
    essential.box((0, -5.15, 2.67), (12.50, 0.12, 0.12), "wood")
    for x in (-5.88, -3.65, -1.40, 0.78, 2.72, 4.98, 5.88):
        essential.beam((x, -4.47, 2.39), (x, -5.12, 2.65),
                       0.085, 0.095, "wood")
    for index in range(40):
        x = -6.14 + index * 12.28 / 39
        roof.beam((x, -5.22, 2.83), (x, -4.14, 3.10),
                  0.035, 0.032, "stone_dark")
    # Rear is finished but deliberately quieter: regular timber-framed openings.
    for x in (-4.20, -1.40, 1.40, 4.20):
        s.window(x, 4.435, 0.65, 1.55, 1.45,
                 facade="back", frame="wood", glazing="glass", sash=False)
        s.window(x, 4.435, 3.12, 1.35, 0.73,
                 facade="back", frame="wood", glazing="glass", sash=False)
    s.probes.extend([
        {"name": "kyoto_door_recess_is_real", "origin": [3.85, -4.35, 1.35],
         "direction": [0, 1, 0], "distance": 0.43, "expect": "clear",
         "roles": ["body", "base"]},
        {"name": "kyoto_entry_ends_at_large_door", "origin": [3.85, -4.35, 1.35],
         "direction": [0, 1, 0], "distance": 0.85, "expect": "hit",
         "roles": ["doors"]},
        {"name": "kyoto_projecting_bay_is_present", "origin": [-3.30, -5.30, 1.35],
         "direction": [0, 1, 0], "distance": 0.60, "expect": "hit",
         "roles": ["essential", "windows", "ornament"]},
    ])
