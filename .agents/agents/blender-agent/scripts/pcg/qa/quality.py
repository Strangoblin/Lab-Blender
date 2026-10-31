"""Independent mesh topology and coordinate-face diagnostics.

No generators are imported. The diagnostics distinguish edge topology from
coordinate coincidence: independently closed attachments may touch, but such
contacts are reported rather than silently welded or called valid.
"""
from collections import Counter, defaultdict
import math


def close(a, b, tolerance=3e-5):
    if isinstance(a, (tuple, list)):
        return isinstance(b, (tuple, list)) and len(a) == len(b) and all(
            close(x, y, tolerance) for x, y in zip(a, b))
    return abs(float(a) - float(b)) <= tolerance


def _cycle(vertices):
    return min(tuple(vertices[i:] + vertices[:i]) for i in range(len(vertices)))


def coordinate_faces(mesh, digits=6):
    """Multiplicity is retained, including opposing contact faces."""
    groups = defaultdict(list)
    for polygon in mesh.polygons:
        coords = [tuple(round(float(c), digits) for c in mesh.vertices[v].co)
                  for v in polygon.vertices]
        forward, backward = _cycle(coords), _cycle(coords[::-1])
        groups[min(forward, backward)].append((polygon.index, forward))
    duplicates = [dict(face_indices=[r[0] for r in rows],
                       same_orientation=any(count > 1 for count in
                           Counter(r[1] for r in rows).values()), coordinates=list(key))
                  for key, rows in groups.items() if len(rows) > 1]
    return dict(duplicate_faces=sum(len(r['face_indices']) - 1 for r in duplicates),
                duplicate_groups=len(duplicates),
                same_direction_groups=sum(r['same_orientation'] for r in duplicates),
                groups=duplicates, rounding_decimal_places=digits)


def audit_mesh(mesh):
    """Use actual directed edge incidence and signed volume per component."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    try:
        remaining = set(bm.verts)
        components = []
        while remaining:
            pending, visited = [min(remaining, key=lambda v: v.index)], set()
            while pending:
                vertex = pending.pop()
                if vertex in visited:
                    continue
                visited.add(vertex)
                pending.extend(edge.other_vert(vertex) for edge in vertex.link_edges
                               if edge.other_vert(vertex) not in visited)
            remaining -= visited
            faces = {face for vertex in visited for face in vertex.link_faces}
            edges = {edge for vertex in visited for edge in vertex.link_edges}
            volume = 0.0
            for face in sorted(faces,key=lambda f:f.index):
                anchor = face.verts[0].co
                for i in range(1, len(face.verts) - 1):
                    volume += float(anchor.dot(face.verts[i].co.cross(
                        face.verts[i + 1].co))) / 6.0
            row = dict(vertices=len(visited), edges=len(edges), faces=len(faces),
                bounds=[[min(float(v.co[k]) for v in visited) for k in range(3)],
                        [max(float(v.co[k]) for v in visited) for k in range(3)]],
                signed_volume=volume,
                nonmanifold=sum(not e.is_manifold for e in edges),
                nonmanifold_vertices=sum(not v.is_manifold for v in visited),
                inconsistent=sum(e.is_manifold and not e.is_contiguous for e in edges),
                degenerate=sum(f.calc_area() <= 1e-10 for f in faces),
                loose=sum(not v.link_faces for v in visited))
            row['closed_outward'] = bool(faces) and volume > 1e-11 and all(
                row[k] == 0 for k in ('nonmanifold','nonmanifold_vertices','inconsistent','degenerate','loose'))
            components.append(row)
        return dict(finite=all(math.isfinite(float(c)) for v in bm.verts for c in v.co),
            components=sorted(components, key=lambda row: tuple(
                round(v, 6) for side in row['bounds'] for v in side)),
            component_count=len(components),
            closed_outward=bool(components) and all(c['closed_outward'] for c in components),
            **coordinate_faces(mesh))
    finally:
        bm.free()


def ray(mesh, origin, direction, distance):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([v.co for v in mesh.vertices],
        [list(p.vertices) for p in mesh.polygons], all_triangles=False)
    hit, normal, face, length = tree.ray_cast(Vector(origin), Vector(direction), distance)
    return None if hit is None else dict(position=list(hit), normal=list(normal),
                                         face=int(face), distance=float(length))


def has_box(components, bounds, tolerance=3e-5):
    return [row for row in components if close(row['bounds'], bounds, tolerance)]


def supported(upper, lower, tolerance=.025):
    """AABB support diagnostic; caller also supplies construction-role checks."""
    a, b = upper['bounds'], lower['bounds']
    return abs(a[0][2] - b[1][2]) <= tolerance and all(
        min(a[1][k], b[1][k]) - max(a[0][k], b[0][k]) > 1e-5 for k in (0, 1))
