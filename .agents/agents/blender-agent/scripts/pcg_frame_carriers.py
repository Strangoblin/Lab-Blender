"""Finite, editable orthogonal building frames, independent of Blender.

Coordinates are coefficients, not frozen metres.  ``COORDINATE_NAMES`` is the
contract with the native Geometry Nodes deformation graph.  Sparse cells are
cut at declared mass boundaries; only occupied--empty interfaces become mesh
faces.  The ring has a real ground passage below an intact upper bridge.

The pitched roof is an original stylized construction study, not a survey of a
particular real building.  Its continuous triangulated envelope joins the
declared arm roof fields and closes gables / lower-wing abutments in the same
shell.  It never joins complete decorated buildings.
"""
from itertools import product
from math import isclose

SCHEMA_VERSION = 2
COORDINATE_NAMES = ('xw', 'xt', 'yd', 'yt', 'zmain', 'zwing', 'zpodium',
                    'zfixed', 'zroof')
TOPOLOGIES = ('Rectangle', 'LApartment', 'MainLowWing', 'CornerTerrace',
              'UCourtyard', 'ClosedRing', 'PodiumSingleTower')
NORMALS = ((-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0),
           (0, 0, -1), (0, 0, 1))


def coord(x=(0., 0.), y=(0., 0.), z=(0., 0., 0., 0.), roof=0.):
    return tuple(float(v) for v in (*x, *y, *z, roof))


def _mid(a, b):
    return tuple((x + y) * .5 for x, y in zip(a, b))


def _xyvalue(a, ratio=.3):
    return a[0] + a[1] * ratio


def _zvalue(a, floors=8., wing_floors=5., podium_floors=2.):
    return a[0] * floors + a[1] * wing_floors + a[2] * podium_floors + a[3]


ZERO = (0., 0., 0., 0.)
MAIN = (1., 0., 0., 0.)
WING = (0., 1., 0., 0.)
PODIUM = (0., 0., 1., 0.)
ONE = (0., 0., 0., 1.)


def _mass(identity, x0, x1, y0, y1, lo=ZERO, hi=MAIN, ridge_axis='x'):
    return {'mass_id': identity, 'arm_id': identity, 'bounds':
            (x0, x1, y0, y1, lo, hi), 'ridge_axis': ridge_axis}


def _masses(topology, height_mode):
    left, right = (-.5, 0.), (.5, 0.)
    innerleft, innerright = (-.5, 1.), (.5, -1.)
    front, back = (-.5, 0.), (.5, 0.)
    innerfront, innerback = (-.5, 1.), (.5, -1.)
    secondary = WING if height_mode else MAIN
    if topology == 0:
        return [_mass(1, left, right, front, back)]
    if topology in (1, 3):
        return [_mass(1, left, right, front, innerfront),
                _mass(2, left, innerleft, front, back, hi=secondary,
                      ridge_axis='y')]
    if topology == 2:
        # The main house and the lower arm meet by a face, rather than a point.
        seam = (.12, 0.)
        return [_mass(1, left, seam, front, back, ridge_axis='y'),
                _mass(2, seam, right, front, innerfront, hi=WING)]
    if topology == 4:
        return [_mass(1, left, right, front, innerfront),
                _mass(2, left, innerleft, front, back, hi=secondary,
                      ridge_axis='y'),
                _mass(3, innerright, right, front, back, hi=secondary,
                      ridge_axis='y')]
    if topology == 5:
        # Front arm is split at the passage.  Only the central bridge starts
        # above ground; all its upper storeys remain connected to both sides.
        # .8 arm-thickness clear width keeps the passage boundaries inside
        # the courtyard-width cut order throughout the certified .18--.35
        # arm ratios; a full arm-thickness passage would cross at ratio >1/3.
        passageleft, passageright = (0., -.4), (0., .4)
        return [_mass(1, left, passageleft, front, innerfront),
                _mass(1, passageright, right, front, innerfront),
                _mass(1, passageleft, passageright, front, innerfront,
                      lo=ONE),
                _mass(2, left, innerleft, front, back, ridge_axis='y'),
                _mass(3, innerright, right, front, back, ridge_axis='y'),
                _mass(4, left, right, innerback, back)]
    if topology == 6:
        return [_mass(1, left, right, front, back, hi=PODIUM),
                _mass(2, (-.26, 0.), (.26, 0.), (-.18, 0.), (.32, 0.),
                      lo=PODIUM)]
    raise ValueError('Unknown frame topology: ' + str(topology))


def _roof_masses(topology, masses):
    # The passage splits occupancy, not the front roof ridge responsibility.
    if topology == 5:
        return [_mass(1, (-.5, 0.), (.5, 0.), (-.5, 0.), (-.5, 1.)),
                masses[3], masses[4], masses[5]]
    return masses


def _sorted(values, axis):
    evaluate = _xyvalue if axis < 2 else _zvalue
    return sorted(set(values), key=evaluate)


def _inside(mass, x, y, z):
    b = mass['bounds']
    return (_xyvalue(b[0]) < x < _xyvalue(b[1]) and
            _xyvalue(b[2]) < y < _xyvalue(b[3]) and
            _zvalue(b[4]) < z < _zvalue(b[5]))


def _roof_value(x, y, level, masses, roof_mode):
    if roof_mode == 3:
        return 0.
    xx, yy = _xyvalue(x), _xyvalue(y)
    value = 0.
    for mass in masses:
        x0, x1, y0, y1, lo, hi = mass['bounds']
        if hi != level:
            continue
        xa, xb, ya, yb = map(_xyvalue, (x0, x1, y0, y1))
        if not (xa - 1e-9 <= xx <= xb + 1e-9 and
                ya - 1e-9 <= yy <= yb + 1e-9):
            continue
        u = max(0., min(1., (xx - xa) / (xb - xa)))
        v = max(0., min(1., (yy - ya) / (yb - ya)))
        cross = 2. * min(v, 1. - v) if mass['ridge_axis'] == 'x' else 2. * min(u, 1. - u)
        if roof_mode == 2:
            # End hips use the same arm half-thickness as the eave slope.
            if mass['ridge_axis'] == 'x':
                cross = min(cross, 2. * min(xx - xa, xb - xx) / (yb - ya))
            else:
                cross = min(cross, 2. * min(yy - ya, yb - yy) / (xb - xa))
        value = max(value, cross)
    return round(max(0., min(1., value)), 12)


def _role(topology, normal, x, y, zlo):
    xx, yy = _xyvalue(x), _xyvalue(y)
    if topology == 5 and abs(xx) < .15 + 1e-8 and yy < -.2 + 1e-8 and zlo == ZERO:
        return 'tunnel'
    if topology in (1, 2, 3, 4, 5):
        if ((normal[0] == 1 and xx < 0.) or
                (normal[0] == -1 and xx > 0.) or
                (normal[1] == 1 and yy < 0.) or
                (topology == 5 and normal[1] == -1 and yy > 0.)):
            return 'courtyard'
    if normal == (0, -1, 0):
        return 'street'
    if normal == (0, 1, 0):
        return 'service'
    return 'end'


def _vertex(x, y, z, roof=0.):
    return coord(x, y, z, roof)


def _poly_normal(points):
    xyz = [(p[0] + p[1] * .3, p[2] + p[3] * .3,
            (p[4] * 8. + p[5] * 5. + p[6] * 2. + p[7]) * 3.2 + p[8] * 2.)
           for p in points]
    n = [0., 0., 0.]
    for a, b in zip(xyz, xyz[1:] + xyz[:1]):
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return n


def build_carrier(topology, height_mode=0, mirror=False, roof_mode=3):
    """Return a small closed shell and semantic domains with coefficient XY/Z.

    ``height_mode=0`` means equal-height arms; 1 means lower secondary arms.
    MainLowWing always has a lower secondary arm.  Ring roofs are same-height;
    passing height_mode=1 there is a rejected manual lock, not a quiet fallback.
    roof_mode: 1 joined gable envelope, 2 joined hip envelope, 3 flat.
    """
    topology, height_mode, roof_mode = map(int, (topology, height_mode, roof_mode))
    if topology not in range(7) or height_mode not in (0, 1) or roof_mode not in (1, 2, 3):
        raise ValueError('Unsupported frame / height / roof lock')
    if topology in (0, 3, 5, 6) and height_mode:
        raise ValueError(TOPOLOGIES[topology] + ' requires the registered height baseline')
    masses = _masses(topology, height_mode)
    roof_masses = _roof_masses(topology, masses)
    xs = _sorted([a for m in masses for a in m['bounds'][:2]], 0)
    ys = _sorted([a for m in masses for a in m['bounds'][2:4]], 1)
    zs = _sorted([a for m in masses for a in m['bounds'][4:6]], 2)
    if roof_mode != 3:
        # Every declared ridge is a symbolic cut.  Half cuts also conform roof
        # valleys to the vertical shell without Boolean face order identities.
        xs = _sorted(xs + [_mid(m['bounds'][0], m['bounds'][1]) for m in roof_masses], 0)
        ys = _sorted(ys + [_mid(m['bounds'][2], m['bounds'][3]) for m in roof_masses], 1)
    occupied_grid = {}
    for i, j, k in product(range(len(xs) - 1), range(len(ys) - 1), range(len(zs) - 1)):
        x, y, z = _xyvalue(_mid(xs[i], xs[i + 1])), _xyvalue(_mid(ys[j], ys[j + 1])), _zvalue(_mid(zs[k], zs[k + 1]))
        owners = [m for m in masses if _inside(m, x, y, z)]
        if owners:
            occupied_grid[i, j, k] = owners[0]
    result = {'schema_version': SCHEMA_VERSION, 'topology': topology,
              'height_mode': height_mode, 'mirror': bool(mirror), 'roof_mode': roof_mode,
              'vertices': [], 'faces': [], 'face_records': [],
              'facade_segments': [], 'roof_patches': [], 'junctions': [],
              'access': [], 'occupancy_cells': [], 'masses': masses,
              'coordinate_names': COORDINATE_NAMES, 'metadata': {}}
    vertex_ids = {}

    def append_face(points, record):
        # Remove coincident consecutive corners after roof abutment lifting.
        points = [p for i, p in enumerate(points) if p != points[i - 1]]
        if len(points) < 3:
            return None
        n = _poly_normal(points)
        if sum(v * v for v in n) < 1e-15:
            return None
        face = []
        for point in points:
            if point not in vertex_ids:
                vertex_ids[point] = len(result['vertices'])
                result['vertices'].append(point)
            face.append(vertex_ids[point])
        index = len(result['faces'])
        result['faces'].append(tuple(face))
        result['face_records'].append(dict(record, face_index=index))
        return index

    for (i, j, k), owner in occupied_grid.items():
        x0, x1, y0, y1, z0, z1 = xs[i], xs[i + 1], ys[j], ys[j + 1], zs[k], zs[k + 1]
        cell_id = (i + 1) * 10000 + (j + 1) * 100 + k + 1
        below=occupied_grid.get((i,j,k-1))
        below_id=(i+1)*10000+(j+1)*100+k if below else -1
        # The upper passage interval is a registered supported bridge carried
        # by the two flanking front-arm pieces, rather than a ground cell.
        bridge=(topology==5 and k>0 and below is None)
        support_a=(i)*10000+(j+1)*100+k if bridge and (i-1,j,k-1) in occupied_grid else -1
        support_b=(i+2)*10000+(j+1)*100+k if bridge and (i+1,j,k-1) in occupied_grid else -1
        result['occupancy_cells'].append({'id': cell_id,'cell_id':cell_id,'level_segment_id':k+1,
                                         'support_id':-2 if bridge else below_id,'support_kind':2 if bridge else 1 if below else 0,
                                         'support_a_id':support_a,'support_b_id':support_b,
                                         'mass_id': owner['mass_id'],
                                         'arm_id': owner['arm_id'], 'min': coord(x0, y0, z0),
                                         'max': coord(x1, y1, z1)})
        for side, normal in enumerate(NORMALS):
            di, dj, dk = normal
            if (i + di, j + dj, k + dk) in occupied_grid:
                continue
            record = {'mass_id': owner['mass_id'], 'arm_id': owner['arm_id'],
                      'normal': normal, 'level_segment_id': k + 1,
                      'cell_id': cell_id, 'kind': 'facade' if side < 4 else
                      ('bottom' if side == 4 else 'roof')}
            if side < 4:
                # tangent cross up is the declared outward normal.
                endpoints = (((x0, y1), (x0, y0)), ((x1, y0), (x1, y1)),
                             ((x0, y0), (x1, y0)), ((x1, y1), (x0, y1)))
                axy, bxy = endpoints[side]
                atop = _roof_value(*axy, z1, roof_masses, roof_mode) if k == len(zs) - 2 or (i, j, k + 1) not in occupied_grid else 0.
                btop = _roof_value(*bxy, z1, roof_masses, roof_mode) if k == len(zs) - 2 or (i, j, k + 1) not in occupied_grid else 0.
                # A lower adjacent arm roof replaces the hidden shared wall
                # above its old eave.  The abutment belongs to this shell once.
                below_neighbor = occupied_grid.get((i + di, j + dj, k - 1)) if k else None
                abase = _roof_value(*axy, z0, roof_masses, roof_mode) if below_neighbor else 0.
                bbase = _roof_value(*bxy, z0, roof_masses, roof_mode) if below_neighbor else 0.
                a, b = _vertex(*axy, z0, abase), _vertex(*bxy, z0, bbase)
                at, bt = _vertex(*axy, z1, atop), _vertex(*bxy, z1, btop)
                role = _role(topology, normal, _mid(axy[0], bxy[0]), _mid(axy[1], bxy[1]), z0)
                record['role'] = role
                if abase or bbase:
                    record['kind'] = 'roof_abutment'
                # A gable is its own roof closure above the ordinary eave
                # facade, rather than classifying the whole wall as a roof.
                ae, be = _vertex(*axy, z1), _vertex(*bxy, z1)
                face_index = append_face([a, b, be, ae], record)
                if atop or btop:
                    append_face([ae, be, bt, at], dict(record, kind='roof_gable'))
                if record['kind'] == 'facade' and face_index is not None:
                    # A safe native float arithmetic random-key component.
                    # Topology is another field, not packed into this ID.
                    segment_id = side * 128 + k * 64 + i * 8 + j + 1
                    result['facade_segments'].append({
                        'id': segment_id, 'facade_segment_id': segment_id,
                        'facade_id': side, 'orientation': side, 'face_index': face_index,
                        'mass_id': owner['mass_id'], 'arm_id': owner['arm_id'],
                        'level_segment_id': k + 1,
                        'role': role, 'normal': normal, 'a': a, 'b': b,
                        'a_top': ae, 'b_top': be, 'zbase': coord(z=z0), 'ztop': coord(z=z1),
                        'zmin': coord(z=z0), 'zmax': coord(z=z1),
                        'floor_start': z0, 'floor_end': z1,
                        'concave_start': False, 'concave_end': False, 'access_ids': [],
                        'roof_edge': (i, j, k + 1) not in occupied_grid and not (atop or btop)})
            else:
                # Bottom faces include only the actual ring band.  Passage
                # ceilings are downward-facing upper-bridge boundary faces.
                corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                z = z0 if side == 4 else z1
                heights = [0. if side == 4 else _roof_value(x, y, z, roof_masses, roof_mode)
                           for x, y in corners]
                points = [_vertex(x, y, z, h) for (x, y), h in zip(corners, heights)]
                if side == 4:
                    points.reverse()
                    append_face(points, record)
                elif roof_mode == 3:
                    face_index = append_face(points, record)
                    result['roof_patches'].append({'id': cell_id, 'roof_patch_id': cell_id,
                                                  'mass_id': owner['mass_id'], 'arm_id': owner['arm_id'],
                                                  'points': points, 'face_indices': [face_index],
                                                  'kind': 'flat', 'level': z})
                else:
                    # Alternating triangulation is stable by declared cell ID.
                    faces = ((0, 1, 2), (0, 2, 3)) if (i + j) % 2 == 0 else ((0, 1, 3), (1, 2, 3))
                    indices = [append_face([points[n] for n in f], record) for f in faces]
                    result['roof_patches'].append({'id': cell_id, 'roof_patch_id': cell_id,
                                                  'mass_id': owner['mass_id'], 'arm_id': owner['arm_id'],
                                                  'points': points, 'face_indices': indices,
                                                  'kind': 'gable' if roof_mode == 1 else 'hip', 'level': z})
    _annotate(result, xs, ys, zs, occupied_grid)
    if mirror:
        _mirror(result)
    return result


def _annotate(result, xs, ys, zs, occupied_grid):
    """Semantic corners and one shared entry responsibility for connected arms."""
    topology = result['topology']
    segments = result['facade_segments']
    at_level = {}
    for segment in segments:
        for field in ('a', 'b'):
            at_level.setdefault(segment[field], []).append(segment)
    for segment in segments:
        for endpoint, field in (('a', 'concave_start'), ('b', 'concave_end')):
            adjacent = [s for s in at_level.get(segment[endpoint], [])
                        if s['normal'] != segment['normal']]
            # Concave corners belong to an interior-facing courtyard role;
            # parallel cuts along the same plane do not create false corners.
            segment[field] = bool(adjacent and segment['role'] == 'courtyard' and
                                  any(s['role'] == 'courtyard' for s in adjacent))
    candidates = [s for s in segments if s['normal'] == (0, -1, 0) and
                  s['a'][4:8] == ZERO and s['role'] != 'tunnel']
    if not candidates:
        raise ValueError('Registered frame has no street entrance responsibility')
    # Left-most eligible street panel has a fixed declaration-based identity.
    entrance = min(candidates, key=lambda s: _xyvalue((s['a'][0], s['a'][1])))
    point = _mid(entrance['a'], entrance['b'])
    access_id = 100 * topology + 1
    entrance['access_ids'].append(access_id)
    result['access'].append({'id': access_id, 'access_id': access_id,
                             'kind': 'entrance', 'segment_id': entrance['id'],
                             'point': point, 'normal': entrance['normal'],
                             'serves_arms': sorted({m['arm_id'] for m in result['masses']}),
                             'clearance_height': ONE})
    if topology in (1, 2, 3, 4, 5):
        count = 1 if topology in (1, 2, 3) else (2 if topology == 4 else 4)
        for i in range(count):
            result['junctions'].append({'id': topology * 100 + i + 1,
                                        'junction_id': topology * 100 + i + 1,
                                        'kind': 'fused_orthogonal', 'owner_arm_id': i + 1,
                                        'unique_owner': True, 'roof_mode': result['roof_mode']})
    if topology == 6:
        result['junctions'].append({'id': 601, 'junction_id': 601,
                                    'kind': 'supported_tower', 'owner_arm_id': 1,
                                    'unique_owner': True, 'roof_mode': result['roof_mode']})
    meta = result['metadata']
    meta.update({'minimum_ratio': .18, 'maximum_ratio': .35,
                 'street_normal': (0, -1, 0), 'typology': TOPOLOGIES[topology],
                 'has_courtyard': topology in (4, 5), 'has_passage': topology == 5,
                 'roof_construction': 'Original joined stylized arm envelope; not measured survey',
                 'requires_lower_roof_clearance': result['roof_mode'] != 3 and
                    (result['height_mode'] == 1 or topology == 2)})
    if topology in (4, 5):
        meta['courtyard_bounds'] = (coord((-.5, 1.), (-.5, 1.)),
                                    coord((.5, -1.), (.5, 0.) if topology == 4 else (.5, -1.)))
    if topology == 5:
        bounds = (coord((0., -.4), (-.5, 0.)),
                  coord((0., .4), (-.5, 1.), ONE))
        meta['passage_bounds'] = bounds
        result['access'].append({'id': 502, 'access_id': 502, 'kind': 'passage',
                                 'point': coord(y=(-.5, .5), z=(0., 0., 0., .5)),
                                 'bounds': bounds, 'street_to_courtyard': True,
                                 'upper_bridge_level': ONE})


def _mirror(result):
    def flip(point):
        return (-point[0], -point[1], *point[2:])
    result['vertices'] = [flip(p) for p in result['vertices']]
    result['faces'] = [tuple(reversed(f)) for f in result['faces']]
    for record in result['face_records']:
        n = record['normal']
        record['normal'] = (-n[0], n[1], n[2])
    for segment in result['facade_segments']:
        a, b, at, bt = segment['a'], segment['b'], segment['a_top'], segment['b_top']
        segment['a'], segment['b'] = flip(b), flip(a)
        segment['a_top'], segment['b_top'] = flip(bt), flip(at)
        n = segment['normal']
        segment['normal'] = (-n[0], n[1], n[2])
        segment['concave_start'], segment['concave_end'] = segment['concave_end'], segment['concave_start']
    for patch in result['roof_patches']:
        patch['points'] = [flip(p) for p in reversed(patch['points'])]
    for access in result['access']:
        access['point'] = flip(access['point'])
        if 'normal' in access:
            n = access['normal']; access['normal'] = (-n[0], n[1], n[2])
        if 'bounds' in access:
            a, b = access['bounds']; af, bf = flip(a), flip(b)
            access['bounds'] = ((bf[0], bf[1], *af[2:]), (af[0], af[1], *bf[2:]))
    for cell in result['occupancy_cells']:
        a, b = cell['min'], cell['max']
        af, bf = flip(a), flip(b)
        cell['min'] = (bf[0], bf[1], *af[2:])
        cell['max'] = (af[0], af[1], *bf[2:])
    for key in ('courtyard_bounds', 'passage_bounds'):
        if key in result['metadata']:
            a, b = result['metadata'][key]; af, bf = flip(a), flip(b)
            result['metadata'][key] = ((bf[0], bf[1], *af[2:]), (af[0], af[1], *bf[2:]))


def evaluate_vertex(point, width=24., depth=20., thickness_x=None, thickness_y=None,
                    floors=8, wing_floors=None, podium_floors=2,
                    floor_height=3.2, roof_height=2.):
    tx = width * .3 if thickness_x is None else thickness_x
    ty = depth * .3 if thickness_y is None else thickness_y
    wf = max(1, int(floors * .625)) if wing_floors is None else wing_floors
    return (point[0] * width + point[1] * tx,
            point[2] * depth + point[3] * ty,
            (point[4] * floors + point[5] * wf + point[6] * podium_floors + point[7]) * floor_height + point[8] * roof_height)


def evaluate_carrier(carrier, **parameters):
    """Evaluate coefficient data to physical XYZ without importing bpy."""
    ev = lambda p: evaluate_vertex(p, **parameters)
    result = dict(carrier, vertices=[ev(p) for p in carrier['vertices']])
    result['facade_segments'] = [dict(s, **{key: ev(s[key]) for key in
                                            ('a', 'b', 'a_top', 'b_top', 'zbase', 'ztop', 'zmin', 'zmax')})
                                 for s in carrier['facade_segments']]
    result['roof_patches'] = [dict(p, points=[ev(v) for v in p['points']]) for p in carrier['roof_patches']]
    result['occupancy_cells'] = [dict(c, min=ev(c['min']), max=ev(c['max'])) for c in carrier['occupancy_cells']]
    result['access'] = [dict(a, point=ev(a['point']), **({'bounds': tuple(ev(p) for p in a['bounds'])} if 'bounds' in a else {}))
                        for a in carrier['access']]
    result['metadata'] = dict(carrier['metadata'])
    for key in ('courtyard_bounds', 'passage_bounds'):
        if key in result['metadata']:
            result['metadata'][key] = tuple(ev(p) for p in result['metadata'][key])
    return result


def _triangle_height(x, y, a, b, c):
    den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(den) < 1e-12:
        return None
    u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
    v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
    w = 1. - u - v
    if min(u, v, w) < -1e-8:
        return None
    return u * a[2] + v * b[2] + w * c[2]


def occupied(carrier, point, **parameters):
    """Physical sparse solid membership, including the triangulated roof.

    This is useful for diagnostics; topology validation should additionally
    inspect the evaluated shell itself rather than accepting this predicate.
    """
    evaluated = evaluate_carrier(carrier, **parameters)
    x, y, z = point
    for cell in evaluated['occupancy_cells']:
        a, b = cell['min'], cell['max']
        if a[0] - 1e-9 <= x <= b[0] + 1e-9 and a[1] - 1e-9 <= y <= b[1] + 1e-9 and a[2] - 1e-9 <= z <= b[2] + 1e-9:
            return True
    for patch in evaluated['roof_patches']:
        base = evaluate_vertex(coord(z=patch['level']), **parameters)[2]
        if z < base - 1e-9:
            continue
        for face_index in patch['face_indices']:
            face = evaluated['faces'][face_index]
            points = [evaluated['vertices'][i] for i in face]
            for i in range(1, len(points) - 1):
                top = _triangle_height(x, y, points[0], points[i], points[i + 1])
                if top is not None and z <= top + 1e-9:
                    return True
    return False


def self_check():
    """Meaningful finite grammar checks, not a mirror of GN implementation."""
    checked = 0
    for topology in range(7):
        modes = (0, 1) if topology in (1, 2, 4) else (0,)
        for height_mode, mirror, roof_mode in product(modes, (False, True), (1, 2, 3)):
            c = build_carrier(topology, height_mode, mirror, roof_mode)
            e = evaluate_carrier(c)
            edges = {}
            volume = 0.
            for f in e['faces']:
                for a, b in zip(f, f[1:] + f[:1]):
                    key = tuple(sorted((a, b)))
                    edges.setdefault(key, []).append((a, b))
                a = e['vertices'][f[0]]
                for i in range(1, len(f) - 1):
                    b, d = e['vertices'][f[i]], e['vertices'][f[i + 1]]
                    volume += (a[0] * (b[1] * d[2] - b[2] * d[1]) +
                               a[1] * (b[2] * d[0] - b[0] * d[2]) +
                               a[2] * (b[0] * d[1] - b[1] * d[0])) / 6.
            bad = [k for k, uses in edges.items() if len(uses) != 2 or uses[0] != uses[1][::-1]]
            if bad:
                raise AssertionError((topology, height_mode, mirror, roof_mode,
                                      'non-manifold / inconsistent edges', len(bad), bad[:8]))
            if volume <= 0:
                raise AssertionError('Non-positive frame volume')
            if topology == 5:
                if occupied(c, (0., 0., 10.)) or occupied(c, (0., -7., 1.6)):
                    raise AssertionError('Courtyard or ground passage filled')
                if not occupied(c, (0., -7., 5.)):
                    raise AssertionError('Passage upper bridge missing')
            if not c['access'] or not any(a['kind'] == 'entrance' for a in c['access']):
                raise AssertionError('Missing real entrance responsibility')
            checked += 1
    return {'carriers': checked, 'closed_positive_shells': checked,
            'roof_modes': (1, 2, 3), 'passage_upper_bridge': True}


if __name__ == '__main__':
    import json
    print(json.dumps(self_check(), ensure_ascii=False))
