"""Add native curve-layer sampling to cloned groups in a fresh working file."""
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
from pcg.core.rna import assign_parameters, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.experiments.unified_curves.build import embed_tools

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
SOURCE = BASE / 'sources/accepted-before-curve-modifier-density-20261025.blend'
DENSITY_INPUT = 'Curve Segments per Unit'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(BASE / 'working/PCGU-Curve-Modifier-Density-Working.blend'))
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    output = Path(args.output).resolve()
    receipt = output.with_suffix('.build.json')
    if output.exists() or receipt.exists() or not output.is_relative_to(BASE):
        raise RuntimeError('Fresh working output required')
    if not bpy.app.background:
        raise RuntimeError('Factory background process required')
    source_sha = sha(SOURCE)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE), use_scripts=False)
    scene_name = bpy.context.window.scene.name
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    protected_groups = {g.name: tree_signature(g) for g in bpy.data.node_groups}
    surface_inputs = {obj.name: {mod.name: parameters(mod) for mod in obj.modifiers
                      if mod.type == 'NODES' and mod.node_group
                      and mod.node_group.name == manifest['surface_group']}
                      for obj in bpy.data.objects}
    from pcg_plants.experiments.unified_curves.curve_sampling import clone_with_curve_density
    remap = {}
    migrated = []
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type != 'NODES' or not mod.node_group:
                continue
            original = mod.node_group
            if original.get('pcgu_stage') != 'unified-curve-engine.v1' or not original.get('pcgu_recipe'):
                continue
            old_values = parameters(mod)
            if original.name not in remap:
                original.use_fake_user = True
                remap[original.name] = clone_with_curve_density(original)
            new_group = remap[original.name]
            mod.node_group = new_group
            assign_parameters(mod, dict(old_values, **{DENSITY_INPUT: 4.}), defaults=True)
            migrated.append({'object': obj.name, 'modifier': mod.name,
                             'original_group': original.name, 'group': new_group.name,
                             'before': old_values, 'after': parameters(mod)})
    if not migrated:
        raise RuntimeError('No live PCG curve generators found')
    for key, row in manifest['recipes'].items():
        obj = bpy.data.objects[row['curve_object']]
        mod = obj.modifiers[row['curve_modifier']]
        original = row['engine_group']
        row['original_engine_group'] = original
        row['reference_engine_group'] = original
        row['engine_group'] = mod.node_group.name
        row['reference_output'] = 'Reference Curves'
    for name, signature in protected_groups.items():
        if tree_signature(bpy.data.node_groups[name]) != signature:
            raise RuntimeError('Accepted group content changed: ' + name)
    for object_name, rows in surface_inputs.items():
        for modifier_name, values in rows.items():
            if parameters(bpy.data.objects[object_name].modifiers[modifier_name]) != values:
                raise RuntimeError('Surface parameters changed')
    manifest['revision'] = 'curve-modifier-density-20261025'
    manifest['curve_sampling'] = {'location': 'Curve Generator modifier',
        'input': DENSITY_INPUT, 'default': 4., 'surface_quality_linked': False,
        'formula': 'max(2,ceil(reference_world_length*density)+1)',
        'internal_reference_points': 65, 'reference_output': 'Reference Curves',
        'script_resamples': False}
    manifest['curve_modifier_upgrade_source'] = {'path': SOURCE.relative_to(ROOT).as_posix(),
        'sha256': source_sha, 'original_group_signatures': protected_groups}
    block = bpy.data.texts['PCGU_Manifest.json']
    block.clear()
    block.write(json.dumps(manifest, ensure_ascii=False, indent=2))
    embed_tools()
    # The external direct scripts are also ready-to-run Texts, without N-panel registration.
    for name in ('Apply_Editable_Curve.py', 'Restore_Program_Curve.py'):
        target = bpy.data.texts.get(name) or bpy.data.texts.new(name)
        target.clear()
        target.write((BASE / 'tools' / name).read_text(encoding='utf-8-sig'))
    readme = bpy.data.texts['PCGU_README.txt']
    readme.clear()
    readme.write('CURVE MODIFIER DENSITY\n'
        'Select ProgramCurves > PCG Curve Generator > Curve Segments per Unit.\n'
        'This setting controls live curve points per WORLD unit and is independent of Surface Quality.\n'
        'The four Trunk/Branch random controls remain unchanged.\n'
        'The internal structure still uses its 65-point reference.\n'
        'Run Apply_Editable_Curve.py to freeze exactly the current result; no script sampling parameters.\n'
        'Run Restore_Program_Curve.py to reconnect the live backup.\n'
        'Native Blender Apply remains unsupported on constructive Curve modifiers.\n')
    bpy.context.window.scene = bpy.data.scenes[scene_name]
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    if sha(SOURCE) != source_sha:
        raise RuntimeError('Source snapshot changed')
    result = {'schema': 'pcgu-curve-modifier-build.v1', 'source': str(SOURCE),
        'source_sha256': source_sha, 'output': str(output), 'sha256': sha(output),
        'migrated': migrated, 'groups': {k: v.name for k, v in remap.items()},
        'protected_groups': len(protected_groups), 'surfaces_preserved': True,
        'code': {p.name: sha(p) for p in HERE.parent.glob('*.py')}}
    receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(output), 'generators': len(migrated), 'groups': result['groups']}), flush=True)


if __name__ == '__main__':
    main()
