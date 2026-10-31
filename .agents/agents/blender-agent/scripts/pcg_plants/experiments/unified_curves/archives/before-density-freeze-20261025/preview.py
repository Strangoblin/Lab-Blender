"""Render bounded visual evidence from a saved unified candidate, without saving."""
from pathlib import Path
import argparse
import hashlib
import html
import json
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    directory = Path(args.output_dir).resolve()
    if directory.exists() or not directory.is_relative_to(BASE.resolve()):
        raise RuntimeError('Use a fresh preview directory inside this experiment')
    directory.mkdir(parents=True)
    filepath = Path(bpy.data.filepath)
    identity = hashlib.sha256(filepath.read_bytes()).hexdigest()
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    evidence = {'blend': str(filepath), 'sha256': identity, 'renders': []}
    entries = [(key, row, False) for key, row in manifest['recipes'].items()]
    entries += [('Handdrawn', manifest['handdrawn'], False)]
    entries += [(key + '_Seeds', row, True) for key, row in manifest['labs'].items()]
    for key, row, lab in entries:
        scene = bpy.data.scenes[row['scene']]
        bpy.context.window.scene = scene
        scene.render.resolution_x = 1200
        scene.render.resolution_y = 800 if not lab else 600
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_depth = '8'
        low, high = [Vector(row['bounds'][name]) for name in ('low', 'high')]
        center = (low + high) * .5
        extent = max((high - low).length, 1.)
        camera = scene.camera
        for view in (('front',) if lab else ('front', 'side')):
            direction = Vector((0., -1., 0.)) if view == 'front' else Vector((1., 0., 0.))
            camera.location = center + direction * extent * 3.
            camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
            horizontal = high.x - low.x if view == 'front' else high.y - low.y
            camera.data.ortho_scale = max(horizontal,
                (high.z - low.z) * scene.render.resolution_x / scene.render.resolution_y) * 1.12
            name = key + '-' + view + '.png'
            scene.render.filepath = str(directory / name)
            bpy.ops.render.render(write_still=True)
            evidence['renders'].append({'key': key, 'scene': scene.name, 'view': view,
                'file': name, 'camera_matrix': [list(r) for r in camera.matrix_world]})
            print('PREVIEW', name, flush=True)
    if hashlib.sha256(filepath.read_bytes()).hexdigest() != identity:
        raise RuntimeError('Read-only preview changed input')
    (directory / 'manifest.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    cards = '\n'.join('<figure><figcaption>' + html.escape(r['key'] + ' / ' + r['view']) +
        '</figcaption><img src="' + html.escape(r['file']) + '" loading="lazy"></figure>'
        for r in evidence['renders'])
    (directory / 'index.html').write_text('<!doctype html><meta charset="utf-8">'
        '<title>PCG Unified Curve Review</title><style>body{background:#182028;color:#e6e9ed;'
        'font:16px system-ui;padding:24px}main{display:grid;grid-template-columns:repeat(2,1fr);'
        'gap:16px}figure{margin:0}img{width:100%}figcaption{padding:10px}</style>'
        '<h1>Unified curves / surface</h1><p>Base curves, world-space surface, independent '
        'editable sources. Seed labs: 7 / 19 / 53; strength .65 / .35 / .5.</p><main>' +
        cards + '</main>', encoding='utf-8')


if __name__ == '__main__':
    main()
