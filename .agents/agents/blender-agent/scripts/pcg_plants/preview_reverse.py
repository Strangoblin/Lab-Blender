"""Read-only matching-camera reference/generated/variation renders."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters, parameters
from pcg_plants.preview_clusters import contact_sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--size', type=int, default=512)
    parser.add_argument('--samples', type=int, default=8)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Open candidate in background with --disable-autoexec')
    output = (PROJECT_ROOT / args.output_dir).resolve()
    if not output.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/previews') or output.exists():
        raise ValueError('Fresh plant preview directory required')
    output.mkdir(parents=True)
    candidate = Path(bpy.data.filepath)
    before = hashlib.sha256(candidate.read_bytes()).hexdigest()
    registry = json.loads(bpy.data.texts['PCR_Registry.json'].as_string())
    rows = [('reference', 'Accepted reference', 0), ('generated', 'Measured recipe', 1),
            ('wood', 'Generated wood', 2), ('variation', 'Controlled variation', 3)]
    cells, records = {}, []
    for key, recipe in registry['recipes'].items():
        obj = bpy.data.objects[recipe['object']]
        modifier = obj.modifiers['Reverse Tree']
        defaults = parameters(modifier)
        for mode, label, _ in rows:
            scene = bpy.data.scenes[recipe['reference_scene'] if mode == 'reference' else recipe['scene']]
            bpy.context.window.scene = scene
            assign_parameters(modifier, defaults, defaults=False)
            changes = {'Show Foliage': False} if mode == 'wood' else (
                {'Structure Variation': .65, 'Structure Seed': 21,
                 'Foliage Variation': .5, 'Foliage Seed': 31} if mode == 'variation' else {})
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
            path = output / (key + '-' + mode + '.png')
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            cells[(mode, key)] = path
            records.append({'key': key, 'mode': mode, 'scene': scene.name,
                            'image': str(path.relative_to(PROJECT_ROOT)), 'changes': changes,
                            'camera': scene.camera.name})
            print('__PCR_PREVIEW__ ' + key + ' ' + mode, flush=True)
        assign_parameters(modifier, defaults, defaults=False)
    columns = [{'key': key} for key in registry['recipes']]
    sheet = contact_sheet(output / 'overview.png', rows, columns, cells, args.size)
    unchanged = hashlib.sha256(candidate.read_bytes()).hexdigest() == before
    (output / 'receipt.json').write_text(json.dumps(
        {'candidate': str(candidate), 'candidate_sha256': before, 'input_unchanged': unchanged,
         'saved_blend': False, 'rows': [r[1] for r in rows], 'columns': list(registry['recipes']),
         'renders': records, 'sheet': sheet, 'visual_status': 'pending actual observation'}, indent=2), encoding='utf-8')
    if not unchanged:
        raise RuntimeError('Candidate changed during preview')


if __name__ == '__main__':
    main()
