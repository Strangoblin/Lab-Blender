"""Read-only classification previews of twelve saved live building recipes.

Run in a fresh background process with the candidate .blend already open and
pass --catalog FILE --output-dir DIR.  This script checks the exact candidate
bytes and the saved sample parameters, then writes three category rows and one
classified overview in material and gray modes.  It never saves a .blend.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import textwrap

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import build_building_pcg as base
import pcg_type_style as catalog_core
from render_modular_pcg import _camera, _gray, _lighting, _render, _text
from validate_building_pcg import interface_sockets, modifier_value, refresh
from validate_pcg_variation import _geometry_hash

ROOT = base.ROOT
MASTER = catalog_core.MASTER
INPUTS = catalog_core.INPUT_NAMES
TYPE_CAPTIONS = ('House', 'Apartment', 'Tower')
STYLE_CAPTIONS = ('British', 'East Asian')
DISPLAY_HEIGHT = 12.0


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def path(value):
    item = Path(value)
    return item.resolve() if item.is_absolute() else (ROOT / item).resolve()


def relative(item):
    return Path(item).resolve().relative_to(ROOT).as_posix()


def slug(value):
    result = re.sub(r'[^a-z0-9]+', '_', str(value).lower()).strip('_')
    return result or 'category'


def mesh_bounds(mesh):
    if not mesh.vertices or not mesh.polygons:
        raise RuntimeError('A live classified sample has empty geometry')
    return (Vector(tuple(min(vertex.co[axis] for vertex in mesh.vertices)
                         for axis in range(3))),
            Vector(tuple(max(vertex.co[axis] for vertex in mesh.vertices)
                         for axis in range(3))))


def saved_mesh(record, tree):
    scene = bpy.data.scenes[record['scene']]
    bpy.context.window.scene = scene
    obj = scene.objects.get(record['object'])
    if obj is None:
        raise RuntimeError('Sample object is absent from its catalog scene')
    mod = obj.modifiers.get(record['modifier'])
    if mod is None or mod.type != 'NODES' or mod.node_group != tree:
        raise RuntimeError('Sample modifier is not the classified live wrapper')
    sockets = interface_sockets(tree)
    actual = catalog_core.values(mod)
    if actual != record['parameters']:
        raise RuntimeError('Saved sample differs from exact catalog parameters: '
                           + str(record['recipe_id']) + '\n'
                           + json.dumps({'saved': actual, 'expected': record['parameters']}))
    type_id, style_id = int(record['type']), int(record['style'])
    if (actual['Building Type'] != catalog_core.TYPE_NAMES[type_id]
            or actual['Style'] != catalog_core.STYLE_NAMES[style_id]):
        raise RuntimeError('Sample classification metadata disagrees with saved menus')
    deps = refresh(obj)
    evaluated = obj.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True,
                                          depsgraph=deps)
    low, high = mesh_bounds(mesh)
    return dict(record=record, mesh=mesh, low=low, high=high,
                geometry_sha256=_geometry_hash(mesh),
                category=TYPE_CAPTIONS[type_id], type=type_id,
                style=STYLE_CAPTIONS[style_id], style_id=style_id,
                typology=int(actual['Typology']))


def category_layout(entries):
    """Use one scale and local datum for every recipe of the same Type."""
    low = Vector(tuple(min(entry['low'][axis] for entry in entries) for axis in range(3)))
    high = Vector(tuple(max(entry['high'][axis] for entry in entries) for axis in range(3)))
    scale = DISPLAY_HEIGHT / max(high.z - low.z, .01)
    center = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    spacing = max((high.x - low.x) * scale + 7.0, 20.0)
    return dict(low=low, high=high, scale=scale, datum=center, spacing=spacing,
                depth=(high.y - low.y) * scale)


def ordered_entries(entries):
    # Keep the two regional families together.  Integer typology slots sort
    # within a family; the recipe ID remains the independent identity.
    return sorted(entries, key=lambda entry: (entry['style_id'],
                                              entry['typology'],
                                              str(entry['record']['recipe_id'])))


def caption(entry):
    record = entry['record']
    label = str(record['label'])
    return (f"{entry['category']} / {entry['style']}\n"
            f"Typology {entry['typology']}\n" + textwrap.fill(label, width=28))


def make_row(scene, category, entries, layout, y=0.0):
    entries = ordered_entries(entries)
    raw_positions = []
    previous_style = None
    cursor = 0.0
    for entry in entries:
        if previous_style is not None:
            cursor += layout['spacing']
            if previous_style != entry['style']:
                cursor += layout['spacing'] * .35
        raw_positions.append(cursor)
        previous_style = entry['style']
    midpoint = (raw_positions[0] + raw_positions[-1]) / 2
    models, captions, records = [], [], []
    for entry, xpos in zip(entries, raw_positions):
        origin = Vector((xpos - midpoint, y, 0.0))
        # Work on independent evaluated meshes.  Materials remain pointers to
        # the source datablocks, whose gray override is restored in memory.
        mesh = entry['mesh'].copy()
        model = bpy.data.objects.new('__PCG_Classified_' + str(entry['record']['recipe_id']), mesh)
        scene.collection.objects.link(model)
        model.scale = (layout['scale'],) * 3
        model.location = origin - layout['datum'] * layout['scale']
        models.append(model)
        text = _text(scene, caption(entry), origin + Vector((0.0,
                     (layout['low'].y - layout['datum'].y) * layout['scale'] - 4.0,
                     .20)), .55)
        text.data.align_y = 'TOP'
        captions.append(text)
        records.append(dict(recipe_id=entry['record']['recipe_id'],
                            source_scene=entry['record']['scene'],
                            source_object=entry['record']['object'],
                            source_modifier=entry['record']['modifier'],
                            label=entry['record']['label'],
                            type=entry['type'], style=entry['style_id'],
                            parameters=entry['record']['parameters'],
                            geometry_sha256=entry['geometry_sha256'],
                            display_scale=layout['scale'],
                            display_origin=list(origin),
                            shared_local_bounds=[list(layout['low']), list(layout['high'])],
                            shared_local_datum=list(layout['datum'])))
    return models, captions, records


def brighten_labels():
    material = bpy.data.materials.get('PCGR_Render_LabelMaterial')
    if material is None:
        return
    material.diffuse_color = (.85, .89, .95, 1.0)
    if material.use_nodes:
        for node in material.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                node.inputs['Base Color'].default_value = (.85, .89, .95, 1.0)
                if node.inputs.get('Emission Color'):
                    node.inputs['Emission Color'].default_value = (.85, .89, .95, 1.0)
                    node.inputs['Emission Strength'].default_value = .3


def render_view(categories, layouts, dest, digest, views, overview=False):
    name = 'classified_overview' if overview else 'category_' + slug(categories[0][0])
    scene = bpy.data.scenes.new('__PCG_Type_Style_Render_' + name)
    bpy.context.window.scene = scene
    # Category rows remain at the same group scale in the overview.  Extra
    # spacing counteracts projection of the rear buildings above the front
    # buildings; captions participate in final camera fitting.
    row_step = max(layout['depth'] for layout in layouts.values()) + DISPLAY_HEIGHT + 13.0
    models, captions, samples = [], [], []
    for row_index, (category, entries) in enumerate(categories):
        row_models, row_captions, row_samples = make_row(
            scene, category, entries, layouts[category], row_index * row_step)
        models.extend(row_models)
        captions.extend(row_captions)
        samples.extend(row_samples)
    _lighting(scene, models)
    brighten_labels()
    resolution = (3000, 2200) if overview else (
        (3000, 1250) if len(samples) >= 5 else (2400, 1250) if len(samples) >= 3 else (1700, 1250))
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    camera = _camera(scene, models + captions, name,
                     (.05, -3.2, 3.5) if overview else (.12, -3.2, 1.9))
    for text in captions:
        text.rotation_euler = camera.rotation_euler
    bpy.context.view_layer.update()
    base.fit_camera(scene, camera, models + captions, margin=.08)
    for gray in (False, True):
        mode = 'gray' if gray else 'material'
        target = dest / f'{name}_{mode}.png'
        if target.exists():
            raise RuntimeError('Refusing to overwrite an existing preview: ' + str(target))
        if gray:
            with _gray():
                _render(scene, target, resolution)
        else:
            _render(scene, target, resolution)
        views.append(dict(file=relative(target), file_sha256=sha(target),
                          category='all' if overview else categories[0][0],
                          categories=[category for category, _ in categories],
                          ids=[sample['recipe_id'] for sample in samples],
                          view='classified_overview' if overview else 'category_row',
                          mode=mode, camera=camera.name,
                          direction=list((.05, -3.2, 3.5) if overview else (.12, -3.2, 1.9)),
                          resolution=list(resolution), source_sha256=digest,
                          scale_policy='One scale and shared local datum per Type; styles and typologies are never individually enlarged. Category scale remains the same in the overview.',
                          samples=samples))
        print('__PCG_TYPE_STYLE_VIEW__' + target.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', required=True)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Open a saved candidate in a fresh factory background process')
    source = Path(bpy.data.filepath).resolve()
    before = sha(source)
    catalog = json.loads(path(args.catalog).read_text(encoding='utf-8'))
    if before != catalog['candidate_sha256']:
        raise RuntimeError('The open file does not match the exact catalog candidate bytes')
    dest = path(args.output_dir)
    if not dest.is_relative_to((base.PCG_ROOT / 'previews').resolve()):
        raise RuntimeError('Preview output must stay in the PCG previews directory')
    if dest.exists() and any(dest.iterdir()):
        raise RuntimeError('A new empty preview directory is required')
    dest.mkdir(parents=True, exist_ok=True)
    tree = bpy.data.node_groups[MASTER]
    if tuple(interface_sockets(tree)) != INPUTS:
        raise RuntimeError('Expected the eleven-input Type/Style/Typology wrapper')
    samples = catalog['samples']
    if len(samples) != 12 or len({record['recipe_id'] for record in samples}) != 12:
        raise RuntimeError('Expected twelve unique saved recipe samples')
    original_scene = bpy.context.window.scene
    entries = [saved_mesh(record, tree) for record in samples]
    groups = defaultdict(list)
    for entry in entries:
        groups[entry['category']].append(entry)
    if len(groups) != 3 or sorted(map(len, groups.values())) != [2, 4, 6]:
        raise RuntimeError('Expected House / Apartment / Tower category counts 6 / 2 / 4')
    # Use the saved catalog order of categories, usually House, Apartment,
    # Tower.  Do not infer an unrelated architectural category from a label.
    category_order = list(dict.fromkeys(entry['category'] for entry in entries))
    categories = [(category, groups[category]) for category in category_order]
    layouts = {category: category_layout(group) for category, group in categories}
    views = []
    try:
        for category, group in categories:
            render_view([(category, group)], layouts, dest, before, views)
        render_view(categories, layouts, dest, before, views, overview=True)
    finally:
        bpy.context.window.scene = original_scene
    if sha(source) != before:
        raise RuntimeError('Source .blend bytes changed during read-only rendering')
    if len(views) != 8:
        raise RuntimeError('Classification preview requires exactly eight images')
    report = dict(source=relative(source), source_sha256=before,
                  catalog=relative(path(args.catalog)), read_only=True,
                  saved_blend=False, file_unchanged=True, views=views,
                  scope='Saved default recipes, classification and staging only; mature engines have separate dynamic equivalence checks.',
                  categories=[dict(category=category, recipe_ids=[entry['record']['recipe_id'] for entry in ordered_entries(group)],
                                   count=len(group), display_scale=layouts[category]['scale'],
                                   shared_local_bounds=[list(layouts[category]['low']), list(layouts[category]['high'])],
                                   shared_local_datum=list(layouts[category]['datum']))
                              for category, group in categories])
    (dest / 'views.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCG_TYPE_STYLE_RENDER__' + json.dumps(dict(views=len(views),
                                                     source_sha256=before,
                                                     file_unchanged=True)), flush=True)


if __name__ == '__main__':
    main()
