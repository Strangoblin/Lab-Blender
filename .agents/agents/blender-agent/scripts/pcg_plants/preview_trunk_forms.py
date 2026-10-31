"""Read-only fixed-camera comparison of trunk seeds and named form families.

Default: four asset rows by twelve Auto-seed columns, whole tree and bare wood
in separate contact sheets. A previous Growth-v2 candidate without Trunk Form
is supported, with the input omitted. Explicit --forms supports family studies;
--camera Front,Side,Back renders all requested views with common saved scale.
Nothing is saved to the opened blend.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import assign_parameters, parameters
from pcg_plants.preview_clusters import contact_sheet

SEEDS = (7, 19, 37, 53, 71, 101, 131, 173, 211, 257, 307, 353)
FORMS = ('Auto', 'Reference', 'Upright', 'Swept', 'S-Curve', 'Low Fork', 'High Fork')
VIEWS = {'Front': 0., 'Side': 90., 'Back': 180.}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def slug(text):
    return text.lower().replace(' ', '-').replace('_', '-')


def labelled_html(output, sheets, records):
    sections = []
    for name, sheet in sheets.items():
        rows, cols = sheet['rows'], sheet['columns']
        cells = {(r['row'], r['column']): r['image'] for r in sheet['cells']}
        table = '<table><thead><tr><th>Asset / state</th>' + ''.join('<th>' + html.escape(col.get('label', col['key'])) + '</th>' for col in cols) + '</tr></thead><tbody>'
        for row in rows:
            table += '<tr><th>' + html.escape(row['mode']) + '</th>'
            for col in cols:
                path = cells[(row['index'], col['index'])]
                table += '<td><a href="' + html.escape(path) + '"><img loading="lazy" src="' + html.escape(path) + '"></a></td>'
            table += '</tr>'
        sections.append('<h2>' + html.escape(name) + '</h2>' + table + '</tbody></table>')
    body = '<!doctype html><meta charset="utf-8"><title>PCG trunk form review</title><style>body{font:14px sans-serif;background:#242424;color:#eee;margin:24px}table{border-collapse:collapse}th,td{padding:4px;border:1px solid #555}th{position:sticky;top:0;background:#333}img{width:200px;display:block}h2{margin-top:32px}</style><h1>PCG trunk form review</h1><p>Rows: named assets. Columns: form and trunk seed. Other seeds and all dimensions remain fixed. Camera and scale are fixed for each asset across parameter states.</p>' + ''.join(sections)
    (output / 'index.html').write_text(body, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--size', type=int, default=320)
    parser.add_argument('--samples', type=int, default=8)
    parser.add_argument('--seeds', default=','.join(map(str, SEEDS)))
    parser.add_argument('--forms', default='Auto')
    parser.add_argument('--camera', default='Front', help='Comma-separated Front,Side,Back')
    parser.add_argument('--scopes', default='wood,whole')
    parser.add_argument('--variation', type=float, default=.8)
    parser.add_argument('--margin', type=float, default=1.25)
    parser.add_argument('--asset', action='append')
    parser.add_argument('--prototype-slots', default='', help='Optional comma-separated 1-based pinned prototype slots; requires a prototype candidate')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    seeds = tuple(int(part) for part in args.seeds.split(','))
    prototype_slots = tuple(int(part) for part in args.prototype_slots.split(',') if part)
    if prototype_slots and (len(prototype_slots) != len(set(prototype_slots)) or min(prototype_slots) < 1):
        raise ValueError('Prototype slots must be unique positive integers')
    forms, views, scopes = tuple(args.forms.split(',')), tuple(args.camera.split(',')), tuple(args.scopes.split(','))
    if not seeds or len(seeds) != len(set(seeds)):
        raise ValueError('Use unique integer --seeds')
    for label, chosen, available in [('forms', forms, FORMS), ('camera', views, VIEWS), ('scopes', scopes, ('wood', 'whole'))]:
        if not chosen or len(chosen) != len(set(chosen)) or set(chosen) - set(available):
            raise ValueError('Invalid --' + label)
    if not 64 <= args.size <= 1024 or not 1 <= args.samples <= 256 or not 0. <= args.variation <= 1. or not 1. <= args.margin <= 2.:
        raise ValueError('Invalid size, samples, variation or margin')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Open saved candidate in background with --disable-autoexec')
    output = (ROOT / args.output_dir).resolve()
    if not output.is_relative_to(ROOT / 'Data/261018-PCG-Plants/previews') or output.exists():
        raise ValueError('Use a fresh plant preview directory')
    output.mkdir(parents=True)
    candidate, before = Path(bpy.data.filepath), sha(bpy.data.filepath)
    registry = json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    prototype_registry = json.loads(bpy.data.texts['PGP_Prototypes.json'].as_string()) if prototype_slots else None
    recipes = registry['recipes']
    if isinstance(recipes, list):
        recipes = {r['key']: r for r in recipes}
    keys = [key for key in recipes if not args.asset or key in args.asset]
    if not keys:
        raise ValueError('No selected asset')
    columns = [{'key': slug(form) + '-seed' + str(seed), 'label': form + ' / Seed ' + str(seed), 'form': form, 'seed': seed}
               for form in forms for seed in seeds]
    if prototype_slots:
        if forms != ('Auto',):
            raise ValueError('Pinned prototype columns require --forms Auto')
        columns = [{'key': 'prototype' + str(slot) + '-seed' + str(seed),
                    'label': 'Prototype ' + str(slot) + ' / Seed ' + str(seed),
                    'form': 'Auto', 'seed': seed, 'prototype_slot': slot}
                   for slot in prototype_slots for seed in seeds]
    rows = [(key, key, i) for i, key in enumerate(keys)]
    cells, records = {}, []
    for key in keys:
        recipe = recipes[key]
        scene = bpy.data.scenes[recipe.get('scene', 'PG_' + key)]
        bpy.context.window.scene = scene
        obj = bpy.data.objects[recipe.get('object', 'PG_' + key)]
        modifier = obj.modifiers['Growth Tree']
        defaults = parameters(modifier)
        has_form = 'Trunk Form' in defaults
        if not has_form and forms != ('Auto',):
            raise ValueError('Legacy candidate only supports --forms Auto')
        baseline = {'Growth': 1., 'Height Scale': 1., 'Width Scale': 1., 'Trunk Scale': 1.,
                    'Trunk Seed': 7, 'Branch Seed': 7, 'Foliage Seed': 7,
                    'Trunk Variation': 0., 'Branch Variation': 0., 'Foliage Variation': 0.,
                    'Branch Density': 1., 'Foliage Density': 1., 'Foliage Scale': 1.,
                    'Source Profile': 1., 'Source Shape': 1., 'Smooth Normal': False,
                    'Show Trunk': True, 'Show Boughs': True, 'Show Twigs': True,
                    'Show Foliage': True, 'Debug View': 'Shaded', 'Structure View': 'All'}
        if has_form:
            baseline['Trunk Form'] = 'Auto'
        assign_parameters(modifier, baseline, defaults=False)
        obj.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(graph)
        corners = [obj.matrix_world @ Vector(corner) for corner in evaluated.bound_box]
        target = Vector(tuple((min(p[i] for p in corners) + max(p[i] for p in corners)) * .5 for i in range(3)))
        camera = scene.camera
        original_matrix = camera.matrix_world.copy()
        original_scale = camera.data.ortho_scale
        original_render = (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage)
        camera.data.ortho_scale = original_scale * args.margin
        scene.render.resolution_x = scene.render.resolution_y = args.size
        scene.render.resolution_percentage = 100
        scene.eevee.taa_render_samples = args.samples
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.color_depth = '8'
        scene.render.film_transparent = False
        scene.render.use_compositing = False
        scene.render.use_sequencer = False
        try:
            for view in views:
                angle = math.radians(VIEWS[view])
                camera.matrix_world = Matrix.Translation(target) @ Matrix.Rotation(angle, 4, 'Z') @ Matrix.Translation(-target) @ original_matrix
                for scope in scopes:
                    for column in columns:
                        assign_parameters(modifier, defaults, defaults=False)
                        assign_parameters(modifier, baseline, defaults=False)
                        changes = {'Trunk Seed': column['seed'], 'Trunk Variation': args.variation, 'Show Foliage': scope == 'whole'}
                        if has_form:
                            changes['Trunk Form'] = column['form']
                        if prototype_slots:
                            labels = prototype_registry['recipes'][key]['menu_labels']
                            slot = column['prototype_slot']
                            if slot >= len(labels):
                                raise ValueError('Prototype slot out of range for ' + key)
                            changes['Trunk Prototype'] = labels[slot]
                        assign_parameters(modifier, changes, defaults=False)
                        obj.update_tag(refresh={'OBJECT', 'DATA'})
                        bpy.context.view_layer.update()
                        path = output / (key + '-' + view.lower() + '-' + scope + '-' + column['key'] + '.png')
                        scene.render.filepath = str(path)
                        bpy.ops.render.render(write_still=True)
                        cells[(view, scope, key, column['key'])] = path
                        records.append({'key': key, 'form': column['form'], 'seed': column['seed'], 'scope': scope,
                                        'view': view, 'image': str(path.relative_to(ROOT)),
                                        'parameters': parameters(modifier), 'has_trunk_form_interface': has_form,
                                        'camera': camera.name, 'camera_matrix': [list(row) for row in camera.matrix_world],
                                        'ortho_scale': camera.data.ortho_scale,
                                        'baseline_target': list(target), 'baseline_ortho_scale': original_scale})
                        print('__PGT_PREVIEW__ ' + key + ' ' + view + ' ' + scope + ' ' + column['key'], flush=True)
        finally:
            assign_parameters(modifier, defaults, defaults=False)
            camera.matrix_world = original_matrix
            camera.data.ortho_scale = original_scale
            scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = original_render
    sheets = {}
    for view in views:
        for scope in scopes:
            name = view.lower() + '-' + scope
            sheet_cells = {(key, column['key']): cells[(view, scope, key, column['key'])] for key in keys for column in columns}
            sheets[name] = contact_sheet(output / (name + '.png'), rows, columns, sheet_cells, args.size)
    labelled_html(output, sheets, records)
    unchanged = sha(candidate) == before
    receipt = {'schema': 'pcg-plants.trunk-forms-preview.v1', 'candidate': str(candidate), 'candidate_sha256': before,
               'reader_sha256': sha(SCRIPT), 'input_unchanged': unchanged, 'saved_blend': False,
               'rows': [row[1] for row in rows], 'columns': columns, 'renders': records, 'sheets': sheets,
               'labelled_contact_sheet': str((output / 'index.html').relative_to(ROOT)),
               'visual_status': 'pending actual observation',
               'scope': 'Fixed source studio camera and scale per asset across all states; margin is constant, no per-state reframing. Non-trunk dimensions and seed layers stay fixed.'}
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    if not unchanged:
        raise RuntimeError('Candidate changed during preview')


if __name__ == '__main__':
    main()
