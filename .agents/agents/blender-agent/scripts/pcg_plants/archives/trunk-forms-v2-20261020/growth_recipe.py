"""Semantic growth metadata layered over the accepted reverse tree recipes.

This module never saves a .blend or changes measured coordinates.  The old
``pcr_*`` attributes remain intact so the mature, zero-variation reconstruction
still has an independently testable reference.  ``pg_*`` attributes describe
axis ancestry and crown clusters for the new native growth graph.
"""
from __future__ import annotations

from collections import Counter
import colorsys


ROLE_NAMES = {0: 'trunk', 1: 'scaffold', 2: 'twig'}
# These are reference-specific measured leader interpretations, not species
# identifications.  A broadleaf leader may turn onto a separate recovered tube.
LEADERS = {'Mondstadt': [0, 3], 'Fontaine_Pine': [0],
           'Ginkgo': [0, 3], 'Chenyu_B': [0, 21]}


def _attribute(mesh, name, values, kind='FLOAT'):
    attribute = mesh.attributes.get(name)
    if attribute is not None:
        mesh.attributes.remove(attribute)
    attribute = mesh.attributes.new(name=name, type=kind, domain='POINT')
    if kind == 'FLOAT_VECTOR':
        attribute.data.foreach_set('vector', [float(v) for row in values for v in row])
    else:
        attribute.data.foreach_set('value', values)
    return attribute


def _values(mesh, name):
    attribute = mesh.attributes[name]
    if attribute.data_type == 'FLOAT_VECTOR':
        return [tuple(value.vector) for value in attribute.data]
    return [value.value for value in attribute.data]


def persistent_id(namespace, path):
    """Stable positive 31-bit FNV-1a identity, independent of evaluation index."""
    value = 2166136261
    for byte in (str(namespace) + ':' + '/'.join(map(str, path))).encode('utf-8'):
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value & 0x7fffffff


def axis_parameters(points):
    from mathutils import Vector
    lengths = [(Vector(b[:3]) - Vector(a[:3])).length
               for a, b in zip(points, points[1:])]
    total = sum(lengths)
    if total <= 1e-12:
        raise ValueError('Zero-length growth axis')
    result, walked = [0.0], 0.0
    for length in lengths:
        walked += length
        result.append(walked / total)
    return result, total


def classify_axes(recipe):
    """Add explicit leader/scaffold/twig roles and parent-safe growth times."""
    axes = {int(axis['id']): axis for axis in recipe['axes']}
    if sorted(axes) != list(range(len(axes))):
        raise ValueError('Growth Sample Curve contract requires dense axis IDs')
    roots = sorted(identity for identity, axis in axes.items() if int(axis['parent']) < 0)
    key = recipe['key']
    leader = list(LEADERS.get(key, roots))
    for index, identity in enumerate(leader):
        if identity not in axes or (index and int(axes[identity]['parent']) != leader[index - 1]):
            raise ValueError('Reference leader interpretation no longer matches measured hierarchy')
    root_radius = max(float(axes[i]['world_points'][0][3]) for i in roots)
    height = float(recipe['height'])
    visiting = set()

    def visit(identity):
        axis = axes[identity]
        if 'growth' in axis:
            return axis['growth']
        if identity in visiting:
            raise ValueError('Cycle in growth hierarchy')
        visiting.add(identity)
        parent = int(axis['parent'])
        us, length = axis_parameters(axis['world_points'])
        if identity in leader:
            role = 0
            basis = 'reference leader continuation: attachment height and upward extent'
        elif (float(axis['world_points'][0][3]) >= root_radius * .13
              and length >= height * .10):
            role = 1
            basis = 'measured root radius >= 13% of root axis and length >= 10% of wood height'
        else:
            role = 2
            basis = 'remaining measured woody axis; finer twigs may already be baked in leaf cards'
        if parent < 0:
            path, birth, end = [identity], 0.0, .62
        else:
            pg = visit(parent)
            path = pg['path'] + [identity]
            reached = pg['birth'] + (pg['end'] - pg['birth']) * float(axis['parent_u'])
            minimum = 0.0 if role == 0 else .08 if role == 1 else .18
            birth = max(reached, minimum)
            end = max(.82 if role == 0 else .90 if role == 1 else 1.0,
                      birth + (.12 if role == 0 else .09))
            end = min(1.0, end)
            if birth >= end:
                raise ValueError('Measured child has no available growth interval')
        next_leader = leader[leader.index(identity) + 1] if identity in leader[:-1] else None
        growth = dict(role=role, role_name=ROLE_NAMES[role], role_basis=basis,
                      part_id=persistent_id(key + '/axis', path), path=path,
                      birth=birth, end=end, length=length, sample_u=us,
                      leader_to=next_leader,
                      leader_until_u=(float(axes[next_leader]['parent_u']) if next_leader is not None else 1.0),
                      confidence=('reference-specific inferred leader' if role == 0 else 'measured size heuristic'),
                      source_parent_method=axis.get('attachment_method', 'unspecified'))
        axis['growth'] = growth
        visiting.remove(identity)
        return growth

    for identity in sorted(axes):
        visit(identity)
    return axes, leader


def path_attributes(recipe, axis_id, u, extra_offset=(0., 0., 0.)):
    """One host's native Sample Curve ancestry; final offset follows its axis.

    Contributions are ``sample(axis,u)-axis_root+root_offset``.  A non-root
    ``root_offset`` is measured axis-root minus measured parent attachment.
    All ancestors sample the next child's original parent_u. The optional
    explicit extra offset is for direct sampling utilities; crown hosts keep
    that offset separately in pg_attach_offset for age-dependent extent.
    """
    from mathutils import Vector
    from pcg_plants.reverse_native_wood import arc_position
    axes = {int(axis['id']): axis for axis in recipe['axes']}
    current = axes[int(axis_id)]
    path = current['growth']['path']
    result = []
    for level, identity in enumerate(path):
        axis = axes[identity]
        parent = int(axis['parent'])
        root = Vector(axis['world_points'][0][:3])
        if parent < 0:
            offset = root.copy()
        else:
            parent_anchor = arc_position(axes[parent]['world_points'], float(axis['parent_u']))[0]
            offset = root - parent_anchor
        final = level == len(path) - 1
        if final:
            offset += Vector(extra_offset)
        sample_u = float(u) if final else float(axes[path[level + 1]]['parent_u'])
        growth = axis['growth']
        result.append(dict(axis=identity, u=sample_u, root_offset=tuple(offset),
                           axis_root=tuple(root), role=growth['role'],
                           birth=growth['birth'], end=growth['end'], part=growth['part_id']))
    return result


def _write_paths(mesh, rows, depth):
    types = {'axis': 'INT', 'u': 'FLOAT', 'root_offset': 'FLOAT_VECTOR',
             'axis_root': 'FLOAT_VECTOR', 'role': 'INT', 'birth': 'FLOAT',
             'end': 'FLOAT', 'part': 'INT'}
    padding = {'axis': -1, 'u': 0., 'root_offset': (0., 0., 0.),
               'axis_root': (0., 0., 0.), 'role': -1, 'birth': 0., 'end': 1., 'part': -1}
    for level in range(depth):
        for name, kind in types.items():
            _attribute(mesh, 'pg_' + name + str(level),
                       [row[level][name] if level < len(row) else padding[name] for row in rows], kind)


def cluster_groups(recipe, leaf_metadata):
    """Partition coherent cards into bounded, axis-owned crown neighborhoods.

    Membership depends on a common measured axis, local spatial adjacency,
    compatible radial direction and a bounded attachment arc interval.  A
    shared geometry/UV seam group is indivisible.  This conservative first
    recipe does not infer connectivity across different woody axes.
    """
    from mathutils import Vector
    from pcg_plants.reverse_native_wood import nearest_attachment
    axes = {int(axis['id']): axis for axis in recipe['axes']}
    groups = sorted(leaf_metadata['groups'], key=lambda group: int(group['id']))
    radius = float(recipe['height']) * (.115 if recipe['key'] == 'Fontaine_Pine' else .14)
    remaining = {int(group['id']): group for group in groups}
    clusters = []
    while remaining:
        seed_id = min(remaining)
        seed = remaining.pop(seed_id)
        axis_id = int(seed['axis'])
        axis_length = axes[axis_id]['growth']['length']
        members = [seed]
        # Geodesic locality comes from axis arc plus spatial locality.  A
        # deterministic stable-ID pass avoids dependence on evaluated Index.
        for identity in sorted(list(remaining)):
            item = remaining[identity]
            if int(item['axis']) != axis_id:
                continue
            if abs(float(item['u']) - float(seed['u'])) * axis_length > radius * 1.7:
                continue
            pivot = Vector(item['pivot'])
            if any((pivot - Vector(other['pivot'])).length > radius * 2.0 for other in members):
                continue
            normal, reference = Vector(item['offset']), Vector(seed['offset'])
            if normal.length > radius * .3 and reference.length > radius * .3:
                if normal.normalized().dot(reference.normalized()) < -.15:
                    continue
            members.append(remaining.pop(identity))
        pivot = sum((Vector(item['pivot']) for item in members), Vector()) / len(members)
        # Select the already established owner axis, not a new nearest axis
        # after clustering.  This keeps ownership explicit around close forks.
        attachment = nearest_attachment({'axes': [axes[axis_id]]}, pivot)
        growth = axes[axis_id]['growth']
        birth = growth['birth'] + (growth['end'] - growth['birth']) * float(attachment['u'])
        member_ids = sorted(int(item['id']) for item in members)
        extent = max((Vector(item['pivot']) - pivot).length for item in members)
        cluster = dict(id=len(clusters), persistent_id=persistent_id(recipe['key'] + '/crown', member_ids),
                       axis=axis_id, u=float(attachment['u']), pivot=list(pivot),
                       anchor=list(attachment['position']), offset=list(attachment['offset']),
                       tangent=list(attachment['tangent']), role=growth['role'],
                       birth=min(1.0, birth), end=1.0,
                       members=member_ids, coherent_group_count=len(members),
                       extent=extent, allowed_radius=radius,
                       u_range=[min(float(item['u']) for item in members), max(float(item['u']) for item in members)],
                       grouping='common axis + arc interval + bounded diameter + radial direction')
        clusters.append(cluster)
    return clusters


def enrich_recipe(recipe, wood_mesh, hosts, leaf_metadata):
    """Add semantic growth attributes and return JSON-serializable metadata.

    ``prepare_wood`` returns ``(wood_mesh, recipe)``.  ``hosts`` is the object
    from ``prepare_foliage``.  Their existing positions, UVs and pcr attributes
    remain unchanged.  New deformation reads cluster ancestry, and restores a
    component's exact mature offset with ``pg_cluster_delta + pcr_offset``.
    """
    from mathutils import Vector
    axes, leader = classify_axes(recipe)
    depth = int(recipe['max_depth'])
    scaffold_axes = _values(wood_mesh, 'pcr_axis')
    scaffold_nodes = _values(wood_mesh, 'pcr_node')
    rows, own_u, previous_u, roles, births, ends, parts = [], [], [], [], [], [], []
    for axis_id, node in zip(scaffold_axes, scaffold_nodes):
        growth = axes[int(axis_id)]['growth']
        u = growth['sample_u'][int(node)]
        own_u.append(u)
        previous_u.append(growth['sample_u'][int(node) - 1] if int(node) else -1.)
        roles.append(growth['role'])
        births.append(growth['birth'])
        ends.append(growth['end'])
        parts.append(growth['part_id'])
        rows.append(path_attributes(recipe, int(axis_id), u))
    _write_paths(wood_mesh, rows, depth)
    for name, values, kind in [('pg_axis', scaffold_axes, 'INT'), ('pg_u', own_u, 'FLOAT'),
                                ('pg_prev_u', previous_u, 'FLOAT'), ('pg_role', roles, 'INT'),
                                ('pg_birth', births, 'FLOAT'), ('pg_end', ends, 'FLOAT'),
                                ('pg_part', parts, 'INT')]:
        _attribute(wood_mesh, name, values, kind)

    clusters = cluster_groups(recipe, leaf_metadata)
    by_group = {identity: cluster for cluster in clusters for identity in cluster['members']}
    original_groups = {int(group['id']): group for group in leaf_metadata['groups']}
    group_ids = _values(hosts.data, 'pcr_host_id')
    host_rows, columns = [], {name: [] for name in (
        'pg_cluster', 'pg_cluster_part', 'pg_cluster_pivot', 'pg_cluster_delta',
        'pg_attach_offset', 'pg_axis', 'pg_u', 'pg_prev_u', 'pg_role', 'pg_birth',
        'pg_end', 'pg_part', 'pg_cluster_extent')}
    for identity in group_ids:
        cluster = by_group[int(identity)]
        group = original_groups[int(identity)]
        axis_growth = axes[cluster['axis']]['growth']
        host_rows.append(path_attributes(recipe, cluster['axis'], cluster['u']))
        values = dict(pg_cluster=cluster['id'], pg_cluster_part=cluster['persistent_id'],
                      pg_cluster_pivot=cluster['pivot'],
                      pg_cluster_delta=tuple(Vector(group['pivot']) - Vector(cluster['pivot'])),
                      pg_attach_offset=cluster['offset'], pg_axis=cluster['axis'], pg_u=cluster['u'],
                      pg_prev_u=-1., pg_role=cluster['role'], pg_birth=cluster['birth'],
                      pg_end=cluster['end'], pg_part=axis_growth['part_id'],
                      pg_cluster_extent=max(cluster['extent'], float(recipe['height']) * .025))
        for name, value in values.items():
            columns[name].append(value)
    _write_paths(hosts.data, host_rows, depth)
    integer = {'pg_cluster', 'pg_cluster_part', 'pg_axis', 'pg_role', 'pg_part'}
    vector = {'pg_cluster_pivot', 'pg_cluster_delta', 'pg_attach_offset'}
    for name, values in columns.items():
        _attribute(hosts.data, name, values, 'INT' if name in integer else 'FLOAT_VECTOR' if name in vector else 'FLOAT')
    for component in leaf_metadata['components']:
        component['cluster'] = by_group[int(component['group'])]['id']
    counts = Counter(axis['growth']['role_name'] for axis in axes.values())
    component_counts = Counter(columns['pg_cluster'])
    for cluster in clusters:
        cluster['component_count'] = component_counts[cluster['id']]
    # A small leaf group may be deliberately hosted on the growing leader tip
    # before the regular source crown reaches its measured attachments.  The
    # builder owns the transition; this records a bounded source group only.
    terminal = axes[leader[-1]]
    terminal_tip = Vector(terminal['world_points'][-1][:3])
    nursery = min(original_groups.values(), key=lambda group: (Vector(group['pivot']) - terminal_tip).length)
    metadata = dict(schema='pcg-plants.semantic-growth.v1', key=recipe['key'],
                    roles=ROLE_NAMES, leader_axes=leader, role_counts=dict(counts),
                    axes=[dict(id=axis['id'], parent=axis['parent'], parent_u=axis['parent_u'],
                               root=axis['world_points'][0][:3], points=axis['world_points'],
                               **axis['growth']) for axis in axes.values()],
                    crown_clusters=clusters, crown_cluster_count=len(clusters),
                    coherent_group_count=len(original_groups),
                    nursery=dict(group=int(nursery['id']), axis=int(leader[-1]),
                                 source_pivot=list(nursery['pivot']),
                                 reason='one coherent measured leaf group for an explicitly separate juvenile leader-tip host'),
                    growth_contract='parent attachment reached before child birth; fixed measured capacity; maturity 1 restores source',
                    seed_contract='stable recipe paths and cluster member IDs; age and evaluated Index never enter random identities',
                    limits=['Leader interpretation is inferred from this asset, not botanical species identification.',
                            'Roles apply to recovered axes. At a connected fork one source axis can span trunk and lateral continuation.',
                            'Crown clusters are conservative same-axis neighborhoods; inferred woody parents remain subject to visual review.',
                            'The measured woody scaffold does not recreate finer twigs already baked into leaf cards.',
                            'Growth enables existing capacity; no additional branch topology is inserted.'])
    recipe['growth'] = metadata
    leaf_metadata['growth_clusters'] = clusters
    hosts['role'] = 'Shared family component hosts; pg_cluster is crown motion identity; pcr_host_id remains indivisible UV group'
    return metadata


def write_semantic_preview(metadata, output, size=1000):
    """Write a projected measurement diagram using Pillow in normal Python.

    Import Pillow only here, so the Blender builder does not require it.  The
    visual is a semantic scaffold plot, never a rendered appearance approval.
    """
    from PIL import Image, ImageDraw
    image = Image.new('RGB', (size, size), '#182029')
    draw = ImageDraw.Draw(image)
    axes, clusters = metadata['axes'], metadata['crown_clusters']
    points = [point for axis in axes for point in axis['points']]
    points += [cluster['pivot'] for cluster in clusters]
    projected = [(point[0] - point[1] * .45, point[2]) for point in points]
    xmin, xmax = min(p[0] for p in projected), max(p[0] for p in projected)
    zmin, zmax = min(p[1] for p in projected), max(p[1] for p in projected)
    scale = (size - 180) / max(xmax - xmin, zmax - zmin, .01)

    def project(point):
        x, z = point[0] - point[1] * .45, point[2]
        return ((size - (xmax - xmin) * scale) * .5 + (x - xmin) * scale,
                size - 95 - (z - zmin) * scale)

    colors = {0: '#efb96e', 1: '#77cfe0', 2: '#a78fe9'}
    for axis in axes:
        xy = [project(point) for point in axis['points']]
        draw.line(xy, fill=colors[axis['role']], width=6 if axis['role'] == 0 else 4 if axis['role'] == 1 else 2)
        middle = xy[len(xy) // 2]
        draw.text(middle, str(axis['id']), fill='white')
    for cluster in clusters:
        color = tuple(int(v * 255) for v in colorsys.hsv_to_rgb((cluster['id'] * .6180339) % 1, .55, .92))
        x, y = project(cluster['pivot'])
        radius = max(3, min(22, cluster['extent'] * scale * .45))
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=color, width=2)
    draw.text((25, 20), metadata['key'] + ' / inferred semantic scaffold', fill='white')
    draw.text((25, 42), 'Trunk: amber   Scaffold: cyan   Twig: purple   Circles: axis-owned crown clusters', fill='white')
    draw.text((25, 64), 'Leader ' + ' -> '.join(map(str, metadata['leader_axes'])) + ' / ' +
              str(metadata['role_counts']) + ' / clusters ' + str(metadata['crown_cluster_count']), fill='white')
    draw.text((25, size - 35), 'Classification diagram only. Source measured geometry is unchanged.', fill='white')
    image.save(str(output))

