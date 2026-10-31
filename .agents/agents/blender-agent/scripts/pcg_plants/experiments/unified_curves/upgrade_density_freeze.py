"""Upgrade an accepted snapshot in a new working file, preserving user state."""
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
from pcg.core.rna import assign_parameters, interface_sockets, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.experiments.unified_curves.build import embed_tools

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
SOURCE = BASE / 'sources/accepted-before-density-freeze-20261025.blend'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode(values):
    collections = {'Object': bpy.data.objects, 'Material': bpy.data.materials}
    return {key: (collections[value['type']].get(value['datablock'])
                  if isinstance(value, dict) and 'datablock' in value else value)
            for key, value in values.items()}


def mesh_counts(host, scene):
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    evaluated = host.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        return {'vertices': len(mesh.vertices), 'faces': len(mesh.polygons)}
    finally:
        evaluated.to_mesh_clear()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(BASE / 'working/PCGU-Density-Freeze-Working.blend'))
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    output = Path(args.output).resolve()
    receipt = output.with_suffix('.build.json')
    if output.exists() or receipt.exists() or not output.is_relative_to(BASE):
        raise RuntimeError('Fresh working output required')
    if not bpy.app.background:
        raise RuntimeError('Factory background process required')
    source_sha = sha(SOURCE)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE), use_scripts=False)
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    old_group = bpy.data.node_groups[manifest['surface_group']]
    old_signature = tree_signature(old_group)
    scene_name = bpy.context.window.scene.name
    old_group.use_fake_user = True
    before = {key: mesh_counts(bpy.data.objects[row['surface_object']], bpy.data.scenes[row['scene']])
              for key, row in manifest['recipes'].items()}
    curves = {row['curve_object']: {
        'data': bpy.data.objects[row['curve_object']].data.name,
        'matrix': [list(r) for r in bpy.data.objects[row['curve_object']].matrix_world],
        'groups': {m.name: tree_signature(m.node_group) for m in bpy.data.objects[row['curve_object']].modifiers
                   if m.type == 'NODES' and m.node_group}}
        for row in manifest['recipes'].values()}
    from pcg_plants.experiments.unified_curves.surface import build_surface_group
    group = build_surface_group('PCGU_Surface_WorldDensity')
    group['pcgu_revision'] = 'density-freeze-20261025'
    migration = []
    for obj in bpy.data.objects:
        for modifier in obj.modifiers:
            if modifier.type != 'NODES' or modifier.node_group is not old_group:
                continue
            old_values = parameters(modifier)
            new_values = decode(old_values)
            # Translate the old three presets once. The new float is a physical
            # density, not a preset; future assignments use its value directly.
            old_quality = int(old_values['Quality'])
            new_values['Quality'] = (1., 4., 8.)[max(0, min(2, old_quality))]
            new_values['Radial Segments'] = 8
            modifier.node_group = group
            assign_parameters(modifier, new_values, defaults=True)
            migration.append({'object': obj.name, 'modifier': modifier.name,
                              'before': old_values, 'after': parameters(modifier)})
    after = {key: mesh_counts(bpy.data.objects[row['surface_object']], bpy.data.scenes[row['scene']])
             for key, row in manifest['recipes'].items()}
    for row in list(manifest['recipes'].values()) + [manifest['handdrawn']]:
        row['surface_group'] = group.name
    manifest['surface_group'] = group.name
    manifest['revision'] = 'density-freeze-20261025'
    manifest['sampling'] = {'mode': 'segments-per-world-unit', 'input': 'Quality',
        'formula': 'count=max(2,ceil(world_spline_length*max(Quality,0))+1)',
        'radial_input': 'Radial Segments', 'radial_default': 8,
        'zero_quality': 'one segment per valid open spline'}
    manifest['freeze'] = {'api': 'freeze_curve_in_place', 'operator': 'pcgu.apply_curve',
        'native_apply_supported': False, 'preserves': ['Object ID', 'Radius multiplier', 'surface references'],
        'restore': 'original generator is retained as an independent hidden backup'}
    for name, row in curves.items():
        obj = bpy.data.objects[name]
        if obj.data.name != row['data'] or [list(r) for r in obj.matrix_world] != row['matrix']:
            raise RuntimeError('Curve author data or transform changed during surface upgrade')
        if any(tree_signature(obj.modifiers[n].node_group) != sig for n, sig in row['groups'].items()):
            raise RuntimeError('Program curve graph changed')
    if tree_signature(old_group) != old_signature:
        raise RuntimeError('Accepted shared group content was changed')
    manifest['density_upgrade_source'] = {'path': SOURCE.relative_to(ROOT).as_posix(), 'sha256': source_sha}
    block = bpy.data.texts['PCGU_Manifest.json']
    block.clear()
    block.write(json.dumps(manifest, ensure_ascii=False, indent=2))
    embed_tools()
    readme = bpy.data.texts['PCGU_README.txt']
    readme.clear()
    readme.write('UNIFIED CURVES - WORLD DENSITY / APPLY AS CURVE\n'
        'Quality = longitudinal segments per WORLD unit, now a float.\n'
        'Count per spline = max(2, ceil(world length * Quality) + 1).\n'
        'Quality 0 is one segment per spline; Radial Segments is independent (default 8).\n'
        'Run PCGU_Tools.py once. N > PCG Curves > Apply as Editable Curve freezes in place.\n'
        'The native Blender Apply command is still unsupported on constructive Curve modifiers.\n'
        'Use the custom button instead of Convert to Mesh; native Radius is preserved.\n'
        'The same Curve object stays connected to the surface. Tab edits, Alt+S changes Radius.\n'
        'A hidden independent live backup supports Restore Program Curve without deleting author edits.\n'
        'Export and Use Editable Curve remains available for separate copies.\n')
    bpy.context.window.scene = bpy.data.scenes[scene_name]
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    if sha(SOURCE) != source_sha:
        raise RuntimeError('Accepted source snapshot changed')
    result = {'schema': 'pcgu-density-freeze-build.v1', 'source_sha256': source_sha,
        'source': str(SOURCE), 'output': str(output), 'sha256': sha(output),
        'old_surface_group': old_group.name, 'new_surface_group': group.name,
        'surfaces': migration, 'face_counts': {'before': before, 'after': after},
        'engine_graphs_preserved': True,
        'code': {p.name: sha(p) for p in HERE.parent.glob('*.py')}}
    receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(output), 'surfaces': len(migration), 'counts': result['face_counts']}), flush=True)


if __name__ == '__main__':
    main()
