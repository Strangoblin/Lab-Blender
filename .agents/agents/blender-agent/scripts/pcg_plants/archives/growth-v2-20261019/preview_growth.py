"""Read-only growth, seed-layer and semantic previews with fixed scene cameras.

This reader never saves a blend.  It renders the saved candidate's studio scene
without auto-framing each parameter state, so differences remain observable.
The images establish evidence for human review, not automated art acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import assign_parameters, parameters
from pcg_plants.preview_clusters import contact_sheet

ROWS = (
    ('growth020', 'Growth 0.20', {'Growth': .2}),
    ('growth045', 'Growth 0.45', {'Growth': .45}),
    ('growth070', 'Growth 0.70', {'Growth': .7}),
    ('growth100', 'Growth 1.00 / reference recipe', {'Growth': 1.}),
    ('trunk', 'Trunk seed only', {'Trunk Seed': 19, 'Trunk Variation': .6}),
    ('branch', 'Branch seed only', {'Branch Seed': 23, 'Branch Variation': .6}),
    ('foliage', 'Crown seed only', {'Foliage Seed': 29, 'Foliage Variation': .6}),
    ('combined', 'Three layers together', {'Trunk Seed': 19, 'Trunk Variation': .45,
        'Branch Seed': 23, 'Branch Variation': .6, 'Foliage Seed': 29, 'Foliage Variation': .5}),
    ('wood', 'Wood / three layers', {'Show Foliage': False,
        'Trunk Seed': 19, 'Trunk Variation': .45, 'Branch Seed': 23, 'Branch Variation': .6}),
    ('semantic', 'Crown semantic groups / reference', {'Structure View': 'Crown Groups'}),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--size', type=int, default=384)
    parser.add_argument('--samples', type=int, default=8)
    parser.add_argument('--rows', default=','.join(r[0] for r in ROWS))
    parser.add_argument('--asset', action='append')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    selected = args.rows.split(',')
    choices = {r[0] for r in ROWS}
    if not selected or len(selected) != len(set(selected)) or set(selected) - choices:
        raise ValueError('Select unique --rows from ' + ','.join(sorted(choices)))
    if not 64 <= args.size <= 1024 or not 1 <= args.samples <= 256:
        raise ValueError('Use size 64..1024 and samples 1..256')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Open candidate in background with --disable-autoexec')
    output = (ROOT / args.output_dir).resolve()
    if not output.is_relative_to(ROOT / 'Data/261018-PCG-Plants/previews') or output.exists():
        raise ValueError('Fresh plant preview directory required')
    output.mkdir(parents=True)
    candidate = Path(bpy.data.filepath)
    before = hashlib.sha256(candidate.read_bytes()).hexdigest()
    registry = json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    recipes = registry['recipes']
    if isinstance(recipes, list):
        recipes = {r['key']: r for r in recipes}
    keys = [key for key in recipes if not args.asset or key in args.asset]
    rows = [(name, label, index) for index, (name, label, _) in enumerate(ROWS) if name in selected]
    states = {name: state for name, _, state in ROWS}
    cells, records = {}, []
    for key in keys:
        recipe = recipes[key]
        scene = bpy.data.scenes[recipe.get('scene', 'PG_' + key)]
        bpy.context.window.scene = scene
        obj = bpy.data.objects[recipe.get('object', 'PG_' + key)]
        modifier = obj.modifiers['Growth Tree']
        defaults = parameters(modifier)
        baseline = {'Growth': 1., 'Height Scale': 1., 'Width Scale': 1., 'Trunk Scale': 1.,
                    'Trunk Seed': 7, 'Branch Seed': 7, 'Foliage Seed': 7,
                    'Trunk Variation': 0., 'Branch Variation': 0., 'Foliage Variation': 0.,
                    'Branch Density': 1., 'Foliage Density': 1., 'Foliage Scale': 1.,
                    'Show Trunk': True, 'Show Boughs': True, 'Show Twigs': True,
                    'Show Foliage': True, 'Debug View': 'Shaded', 'Structure View': 'All'}
        for name, _, _ in rows:
            assign_parameters(modifier, defaults, defaults=False)
            assign_parameters(modifier, baseline, defaults=False)
            changes = dict(states[name])
            assign_parameters(modifier, changes, defaults=False)
            obj.update_tag(refresh={'OBJECT', 'DATA'})
            bpy.context.view_layer.update()
            scene.render.resolution_x = scene.render.resolution_y = args.size
            scene.render.resolution_percentage = 100
            scene.eevee.taa_render_samples = args.samples
            scene.render.image_settings.file_format = 'PNG'
            scene.render.image_settings.color_mode = 'RGB'
            scene.render.image_settings.color_depth = '8'
            scene.render.film_transparent = False
            scene.render.use_compositing = False
            scene.render.use_sequencer = False
            path = output / (key + '-' + name + '.png')
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            cells[(name, key)] = path
            camera = scene.camera
            records.append({'key': key, 'row': name, 'scene': scene.name,
                            'image': str(path.relative_to(ROOT)), 'changes': changes,
                            'parameters': parameters(modifier),
                            'camera': camera.name,
                            'camera_matrix': [list(row) for row in camera.matrix_world],
                            'ortho_scale': camera.data.ortho_scale})
            print('__PGR_PREVIEW__ ' + key + ' ' + name, flush=True)
        assign_parameters(modifier, defaults, defaults=False)
    columns = [{'key': key} for key in keys]
    sheets = {'overview': contact_sheet(output / 'overview.png', rows, columns, cells, args.size)}
    for label, names in [('growth', ('growth020', 'growth045', 'growth070', 'growth100')),
                         ('random', ('growth100', 'trunk', 'branch', 'foliage', 'combined', 'wood', 'semantic'))]:
        subset = [row for row in rows if row[0] in names]
        if len(subset) > 1 and len(subset) < len(rows):
            sheets[label] = contact_sheet(output / (label + '.png'), subset, columns, cells, args.size)
    unchanged = hashlib.sha256(candidate.read_bytes()).hexdigest() == before
    (output / 'receipt.json').write_text(json.dumps(
        {'schema': 'pcg-plants.growth-preview.v1', 'candidate': str(candidate), 'candidate_sha256': before,
         'reader_sha256': hashlib.sha256(SCRIPT.read_bytes()).hexdigest(), 'input_unchanged': unchanged,
         'saved_blend': False, 'rows': [r[1] for r in rows], 'columns': keys,
         'renders': records, 'sheets': sheets, 'visual_status': 'pending actual observation',
         'scope': 'Fixed saved studio camera across parameter states; no per-stage auto-framing.'}, indent=2), encoding='utf-8')
    if not unchanged:
        raise RuntimeError('Candidate changed during preview')


if __name__ == '__main__':
    main()
