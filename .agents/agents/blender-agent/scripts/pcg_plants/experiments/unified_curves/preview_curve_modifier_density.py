"""Read-only representative curve density and direct Apply render evidence."""
from pathlib import Path
import hashlib
import json
import sys

import bpy

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[3]))
sys.dont_write_bytecode = True
from pcg.core.rna import assign_parameters

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
OUTPUT = BASE / 'previews/curve-modifier-density-20261025'


def main():
    if not bpy.app.background or OUTPUT.exists():
        raise RuntimeError('Background and fresh preview folder required')
    OUTPUT.mkdir(parents=True)
    candidate = Path(bpy.data.filepath).resolve()
    identity = hashlib.sha256(candidate.read_bytes()).hexdigest()
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    row = manifest['recipes']['Mondstadt']
    scene = bpy.data.scenes[row['scene']]
    bpy.context.window.scene = scene
    source, host = (bpy.data.objects[row[key]] for key in ('curve_object', 'surface_object'))
    generator = source.modifiers[row['curve_modifier']]
    scene.render.resolution_x, scene.render.resolution_y = 768, 672
    scene.render.resolution_percentage = 100
    scene.camera.data.ortho_scale *= (768. / 672.) / 1.5
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_depth = '8'
    records = []

    def render(label):
        source.update_tag(refresh={'OBJECT', 'DATA'})
        host.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        evaluated = host.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        try:
            count = len(mesh.polygons)
        finally:
            evaluated.to_mesh_clear()
        name = label + '.png'
        scene.render.filepath = str(OUTPUT / name)
        bpy.ops.render.render(write_still=True)
        records.append({'mode': label, 'faces': count, 'file': name})

    for density in (1., 8., 4.):
        assign_parameters(generator, {'Curve Segments per Unit': density}, defaults=False)
        render('Mondstadt-curve-density-' + str(int(density)))
    # Execute the actual self-contained Text Editor tool, not a helper imitation.
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    source.hide_set(False)
    source.select_set(True)
    bpy.context.view_layer.objects.active = source
    content = (BASE / 'tools/Apply_Editable_Curve.py').read_text(encoding='utf-8')
    exec(compile(content, 'Apply_Editable_Curve.py', 'exec'), {'__name__': '__main__'})
    render('Mondstadt-curve-density-4-applied')
    if hashlib.sha256(candidate.read_bytes()).hexdigest() != identity:
        raise RuntimeError('Preview modified candidate disk')
    (OUTPUT / 'manifest.json').write_text(json.dumps({'candidate': str(candidate), 'sha256': identity,
         'surface_quality': 4, 'records': records}, indent=2), encoding='utf-8')
    cards = ''.join('<figure><figcaption>' + r['mode'] + ' / ' + str(r['faces']) +
            ' faces</figcaption><img src="' + r['file'] + '"></figure>' for r in records)
    (OUTPUT / 'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Curve modifier density</title>'
        '<style>body{background:#222a32;color:#eee;font:15px system-ui;padding:24px}'
        'main{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}figure{margin:0}img{width:100%}</style>'
        '<h1>Curve modifier density</h1><p>Surface Quality stays at 4. Apply freezes the current curve result.</p>'
        '<main>' + cards + '</main>', encoding='utf-8')
    print('PREVIEW', OUTPUT, flush=True)


if __name__ == '__main__':
    main()
