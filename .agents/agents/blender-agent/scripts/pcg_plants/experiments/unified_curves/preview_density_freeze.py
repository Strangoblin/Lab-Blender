"""Read-only density / in-place native Curve visual evidence."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import bpy

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[3]))
sys.dont_write_bytecode = True
from pcg.core.rna import assign_parameters
from pcg_plants.experiments.unified_curves.curve_io import freeze_curve_in_place

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'


def faces(obj):
    obj.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        return len(mesh.polygons)
    finally:
        evaluated.to_mesh_clear()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    directory = Path(args.output_dir).resolve()
    if directory.exists() or not directory.is_relative_to(BASE):
        raise RuntimeError('Fresh evidence folder required')
    directory.mkdir(parents=True)
    source = Path(bpy.data.filepath)
    identity = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    rows = []
    for key, entry in manifest['recipes'].items():
        scene = bpy.data.scenes[entry['scene']]
        bpy.context.window.scene = scene
        host = bpy.data.objects[entry['surface_object']]
        modifier = host.modifiers[entry['surface_modifier']]
        scene.render.resolution_x = 768
        scene.render.resolution_y = 672
        scene.render.resolution_percentage = 100
        # Keep the existing camera pose; fit width for the revised image aspect.
        camera = scene.camera
        original_aspect = 1200. / 800.
        camera.data.ortho_scale *= (768. / 672.) / original_aspect
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_depth = '8'
        for density in (0., 1., 4., 8.):
            assign_parameters(modifier, {'Quality': density, 'Radial Segments': 8}, defaults=False)
            count = faces(host)
            name = key + '-q' + str(int(density)) + '.png'
            scene.render.filepath = str(directory / name)
            bpy.ops.render.render(write_still=True)
            rows.append({'tree': key, 'quality': density, 'radial': 8,
                         'faces': count, 'file': name})
        assign_parameters(modifier, {'Quality': 4.}, defaults=False)
        if key == 'Mondstadt':
            curve = bpy.data.objects[entry['curve_object']]
            freeze_curve_in_place(curve)
            name = 'Mondstadt-applied-native-curve.png'
            scene.render.filepath = str(directory / name)
            bpy.ops.render.render(write_still=True)
            rows.append({'tree': key, 'mode': 'in-place applied native Curve',
                         'faces': faces(host), 'file': name,
                         'splines': len(curve.data.splines),
                         'points': sum(len(s.points) for s in curve.data.splines)})
    if hashlib.sha256(source.read_bytes()).hexdigest() != identity:
        raise RuntimeError('Read-only preview changed saved artifact')
    (directory / 'manifest.json').write_text(json.dumps({
        'candidate': str(source), 'sha256': identity, 'rows': rows}, indent=2), encoding='utf-8')
    cards = '\n'.join('<figure><figcaption>' + r['tree'] + ' / ' +
        (('Q=' + str(r['quality']) + ' per world unit') if 'quality' in r else r['mode']) +
        ' / ' + str(r['faces']) + ' faces</figcaption><img loading="lazy" src="' +
        r['file'] + '"></figure>' for r in rows)
    (directory / 'index.html').write_text('<!doctype html><meta charset="utf-8">'
        '<title>World density and native Curve apply</title><style>body{background:#1e252d;'
        'color:#eee;font:15px system-ui;padding:24px}main{display:grid;'
        'grid-template-columns:repeat(4,1fr);gap:12px}figure{margin:0}img{width:100%}'
        'figcaption{min-height:40px}</style><h1>World-length density</h1>'
        '<p>Quality = segments per world unit; radial resolution is independently 8. '
        'Q=0 is the one-segment approximation of each spline. Applied Curve retains Radius.</p>'
        '<main>' + cards + '</main>', encoding='utf-8')
    print('PREVIEW', directory, flush=True)


if __name__ == '__main__':
    main()
