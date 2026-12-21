"""Run in background without saving. Compare B's fringe against the aligned head and REF."""
import bpy
import bmesh
from mathutils import Matrix
from mathutils.bvhtree import BVHTree as BV
import numpy as np

assert bpy.app.background
scene = bpy.context.scene
graph = bpy.context.evaluated_depsgraph_get()


def evaluated(obj):
    geometry = obj.evaluated_get(graph).evaluated_geometry()
    return geometry.mesh.copy()


def triangles(obj, origin):
    me = evaluated(obj)
    me.transform(origin.inverted() @ obj.matrix_world)
    v = np.empty((len(me.vertices), 3), np.float32)
    f = np.empty((len(me.loop_triangles), 3), np.int32)
    me.vertices.foreach_get('co', v.ravel())
    me.loop_triangles.foreach_get('vertices', f.ravel())
    return me, v * 1000, f


def collisions(obj, head=None):
    # Give each independent spline its own ID. Joined members share one ID.
    data = obj.data
    assert 'diag' not in data.attributes
    data.attributes.new('diag', 'INT', 'CURVE')
    for i, g in enumerate(data.attributes['合纵组'].data):
        data.attributes['diag'].data[i].value = -g.value if g.value else i
    data.update_tag()
    obj.update_tag()
    graph.update()
    me, v, f = triangles(obj, obj.matrix_world)
    ids = np.array([a.value for a in me.attributes['diag'].data])
    assert np.all(ids[f] == ids[f[:, :1]])
    lock = ids[f[:, 0]]
    tree = BV.FromPolygons(v, f, all_triangles=True)
    face_hits = []
    if head is not None:
        _, hv, hf = triangles(head, obj.matrix_world)
        face_hits = tree.overlap(BV.FromPolygons(hv, hf, all_triangles=True))
    centers = v[f].mean(1)
    pairs, forehead = set(), set()
    for i, j in tree.overlap(tree):
        if i >= j or lock[i] == lock[j]:
            continue
        pair = tuple(sorted((lock[i], lock[j])))
        pairs.add(pair)
        x, y, z = (centers[i] + centers[j]) / 2
        if abs(x) < 65 and y < -55 and -25 < z < 90:
            forehead.add(pair)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    surface = BV.FromBMesh(bm)
    self_hits = 0
    for i, j in surface.overlap(surface):
        if i >= j:
            continue
        a, b = bm.faces[i], bm.faces[j]
        if ids[a.verts[0].index] == ids[b.verts[0].index] and not set(a.verts).intersection(b.verts):
            self_hits += 1
    bm.free()
    return len(pairs), len(forehead), len({lock[i] for i, j in face_hits}), self_hits


def model(style, column, root):
    # Align the two columns horizontally, retaining depth and height.
    layers = []
    for o in scene.objects:
        if o.type in ('MESH', 'CURVES') and o.name.startswith(f'{style} · {column} | '):
            origin = root.copy()
            origin.translation.x = o.matrix_world.translation.x
            _, v, f = triangles(o, origin)
            layers.append((v, f, not o.name.endswith(' | 脸模')))
    return layers


z, x = np.mgrid[-60:120, -105:105].reshape(2, -1)
eye = (abs(x) <= 80) & (z >= -36) & (z <= 42)


def scan(layers, angle):
    rotation = np.array(Matrix.Rotation(np.radians(angle), 3, 'Z'))
    vertices, faces, hair = [], [], []
    for v, f, is_hair in layers:
        faces.extend(f + len(vertices))
        vertices.extend(v @ rotation.T)
        hair.extend([is_hair] * len(f))
    tree = BV.FromPolygons(vertices, faces, all_triangles=True)
    mask = np.zeros(len(x), bool)
    depth = np.zeros(len(x))
    for k, (px, pz) in enumerate(zip(x, z)):
        p, _, i, _ = tree.ray_cast((px, -500, pz), (0, 1, 0))
        if i is not None:
            mask[k], depth[k] = hair[i], p.y
    return mask, depth


if __name__ == '__main__':
    for style in ('Chen', 'Pelica'):
        obj = scene.objects[style + ' · B | 前刘海']
        if scene.get('curves_only'):
            pairs, forehead, _, self_hits = collisions(obj)
            print(style, 'pairs / forehead / self-intersections', pairs, forehead, self_hits)
            print('No head or REF in the editable edition. Skipping face and silhouette checks.')
            continue
        ref, fit = (model(style, col, obj.matrix_world) for col in ('REF', 'B'))
        counts = collisions(obj, scene.objects[style + ' · B | 脸模'])
        print(style, 'pairs / forehead / face locks / self-intersections', counts)
        for angle in (0, -45, 45, -75, 75, -90, 90):
            a, y = scan(ref, angle)
            b, q = scan(fit, angle)
            common = a & b & (y < 0)
            print(f'{style} {angle:+d}  IoU {100*(a & b).sum()/(a | b).sum():.2f}%  '
                  f'eye mismatch {100*(a ^ b)[eye].mean():.2f}%  '
                  f'depth MAE {abs(y - q)[common].mean():.2f} mm')
