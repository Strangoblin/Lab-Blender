"""Independently reopen/compare restored source assets and render review images.

Never saves a blend. Writes only a new report plus a new preview directory.
Numerical preservation does not certify a Blender 4.1/5.2 visual match.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters, parameters
from pcg.core.signatures import tree_signature


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mesh_fingerprint(mesh):
    result = hashlib.sha256()
    for collection, key, width, kind in [(mesh.vertices, 'co', 3, np.float32),
                                          (mesh.loops, 'vertex_index', 1, np.int32),
                                          (mesh.polygons, 'loop_total', 1, np.int32)]:
        values = np.empty(len(collection) * width, dtype=kind)
        collection.foreach_get(key, values)
        result.update(values.tobytes())
    for uv in mesh.uv_layers:
        values = np.empty(len(uv.data) * 2, dtype=np.float32)
        uv.data.foreach_get('uv', values)
        result.update(values.tobytes())
    for attr in sorted(mesh.attributes, key=lambda a: a.name):
        if attr.data_type != 'FLOAT_VECTOR' or attr.name == 'position':
            continue
        values = np.empty(len(attr.data) * 3, dtype=np.float32)
        attr.data.foreach_get('vector', values)
        result.update(attr.name.encode('utf-8'))
        result.update(values.tobytes())
    return result.hexdigest()


def evaluated_signature(obj):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    try:
        values = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get('co', values)
        mesh.calc_loop_triangles()
        topology = np.empty(len(mesh.loops), dtype=np.int32)
        mesh.loops.foreach_get('vertex_index', topology)
        return {'vertices': len(mesh.vertices), 'triangles': len(mesh.loop_triangles),
                'signature': hashlib.sha256(values.tobytes() + topology.tobytes()).hexdigest(),
                'finite': bool(np.isfinite(values).all())}
    finally:
        evaluated.to_mesh_clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--size', type=int, default=640)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report, previews = (PROJECT_ROOT / args.report).resolve(), (PROJECT_ROOT / args.output_dir).resolve()
    if (not report.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/reports') or report.exists()
            or not previews.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/previews') or previews.exists()):
        raise ValueError('Report and previews must use new plant output paths')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Open candidate in a fresh background process with disabled autoexec')
    candidate = Path(bpy.data.filepath)
    before = sha(candidate)
    registry = json.loads(bpy.data.texts['PCGR_Registry.json'].as_string())
    source = Path(registry['source'])
    source_sha = sha(source)
    checks, images = [], []

    def check(name, condition, evidence=None):
        checks.append({'name': name, 'passed': bool(condition), 'evidence': evidence})

    check('source.identity', source_sha == registry['source_sha256'])
    # Load independent original source objects, not builder-produced evidence.
    names = [row[k] for row in registry['assets'] for k in ('source_foliage', 'source_wood')]
    with bpy.data.libraries.load(str(source), link=False) as (src, dst):
        dst.objects = list(names)
    independent = dict(zip(names, dst.objects))
    previews.mkdir(parents=True, exist_ok=False)
    for row in registry['assets']:
        scene = bpy.data.scenes[row['scene']]
        bpy.context.window.scene = scene
        leaf = bpy.data.objects[row['foliage']]
        wood = bpy.data.objects[row['wood']]
        for tag, obj in [('foliage', leaf), ('wood', wood)]:
            original = independent[row['source_' + tag]]
            check(row['key'] + '.' + tag + '.mesh_uv_normals_exact', mesh_fingerprint(obj.data) == mesh_fingerprint(original.data))
            # Newly appended objects have no evaluated world matrix until linked.
            # These supplied static objects are unparented; compare their RNA
            # basis transform directly instead of the unlinked cache matrix.
            check(row['key'] + '.' + tag + '.transform_exact',
                  obj.parent is None and original.parent is None
                  and obj.location == original.location and obj.rotation_euler == original.rotation_euler
                  and obj.scale == original.scale)
        native = bpy.data.materials[row['source_material']]
        check(row['key'] + '.native_material_signature', tree_signature(native.node_tree) == row['source_material_signature'])
        original_mat = independent[row['source_foliage']].active_material
        original_tex = next(n for n in original_mat.node_tree.nodes if n.type == 'TEX_IMAGE')
        source_texture_sha = hashlib.sha256(bytes(original_tex.image.packed_file.data)).hexdigest()
        image = bpy.data.images[row['atlas']['name']]
        check(row['key'] + '.atlas_bytes_exact_to_external_source',
              image.packed_file and hashlib.sha256(bytes(image.packed_file.data)).hexdigest() == source_texture_sha)
        modifier = leaf.modifiers['Reference Foliage Debug']
        saved = parameters(modifier)
        snapshots = []
        for label in registry['debug_views']:
            assign_parameters(modifier, {'Foliage Debug': label}, defaults=False)
            leaf.update_tag()
            snapshots.append(evaluated_signature(leaf))
        check(row['key'] + '.debug_preserves_geometry', len({s['signature'] for s in snapshots}) == 1)
        check(row['key'] + '.geometry_finite', all(s['finite'] for s in snapshots))
        check(row['key'] + '.triangle_count', snapshots[0]['triangles'] == row['foliage_triangles'])
        assign_parameters(modifier, {'Show Foliage': False}, defaults=False)
        leaf.update_tag()
        check(row['key'] + '.foliage_toggle', evaluated_signature(leaf)['vertices'] == 0)
        assign_parameters(modifier, saved, defaults=False)
        scene.render.resolution_x = scene.render.resolution_y = args.size
        for label, camera_suffix in [('Asset', 'Front'), ('Asset', 'Back'), ('Original Shader', 'Front'),
                                     ('Flat Color', 'Front'), ('Carrier', 'Front')]:
            assign_parameters(modifier, {'Foliage Debug': label}, defaults=False)
            leaf.update_tag()
            camera_name = next(n for n in row['studio']['cameras'] if n.endswith('_' + camera_suffix))
            scene.camera = bpy.data.objects[camera_name]
            path = previews / (row['key'] + '-' + label.replace(' ', '-') + '-' + camera_suffix + '.png')
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=scene.name)
            images.append({'asset': row['key'], 'mode': label, 'camera': camera_name,
                           'path': str(path.relative_to(PROJECT_ROOT)).replace('\\', '/'), 'sha256': sha(path),
                           'parameters': parameters(modifier), 'visual_status': 'pending_observation'})
        assign_parameters(modifier, saved, defaults=False)
    check('candidate.unchanged', sha(candidate) == before)
    check('external_source.unchanged', sha(source) == source_sha)
    payload = {'schema': 'pcg-plants.reference-review.v1', 'candidate': str(candidate), 'candidate_sha256': before,
               'reader_sha256': sha(__file__), 'source_sha256': source_sha, 'saved_blend': False,
               'blender': bpy.app.version_string, 'passed': all(c['passed'] for c in checks),
               'checks': checks, 'images': images, 'visual_status': 'pending_observation',
               'scope': 'Exact source geometry/UV/normal attributes/atlas preservation and debug mode evaluation; manual art/4.1 parity approval pending.'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'passed': payload['passed'], 'checks': len(checks), 'images': len(images)}, ensure_ascii=False))
    if not payload['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
