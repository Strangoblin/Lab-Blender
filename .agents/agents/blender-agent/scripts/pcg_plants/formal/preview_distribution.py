"""Read-only seed/coverage evidence for generic and bound foliage distributions."""
import argparse
import json
from pathlib import Path
import sys
import types
import bpy

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2]))
from pcg_plants.formal.preview import Preview, objects, inputs, write_index, sha


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    path, directory = Path(bpy.data.filepath), Path(args.output_dir).resolve()
    if not bpy.app.background or directory.exists(): raise ValueError('Saved background file and fresh preview directory required')
    directory.mkdir(parents=True)
    identity = sha(path)
    manifest = json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string())
    preview = Preview(manifest, directory, types.SimpleNamespace(samples=32, width=960, height=1080))
    row = manifest['handdrawn']
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    fm = objects(row)['foliage'].modifiers[row['foliage_modifier']]
    for strength, seed in ((0., 7), (1., 7), (1., 53)):
        with inputs(fm, {'Foliage Strength': strength, 'Foliage Seed': seed}):
            for view in ('front', 'side'):
                preview.render('Handdrawn', row, 'Handdrawn-s%s-seed%s-%s' % (int(strength), seed, view), view=view)
    with inputs(fm, {'Foliage Strength': 1., 'Foliage Seed': 53, 'Debug View': 1}):
        preview.render('Handdrawn', row, 'Handdrawn-volume-anchors', visible=('foliage',))
    with inputs(fm, {'Foliage Strength': 1., 'Foliage Seed': 53, 'Density': .55}):
        preview.render('Handdrawn', row, 'Handdrawn-density055')
    row = manifest['recipes']['Mondstadt']
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    obs = objects(row)
    fm, cm = obs['foliage'].modifiers[row['foliage_modifier']], obs['curve'].modifiers[row['curve_modifier']]
    for seed in (7, 53):
        with inputs(fm, {'Foliage Strength': 1., 'Foliage Seed': seed}), inputs(cm, {'Trunk Strength': .6, 'Trunk Seed': 19, 'Branch Strength': .7, 'Branch Seed': 53}):
            preview.render('Mondstadt', row, 'Mondstadt-volume-seed%s' % seed)
    for density in (0, 4):
        with inputs(cm, {'Curve Segments per Unit': density, 'Trunk Strength': 1., 'Trunk Seed': 53}):
            preview.render('Mondstadt', row, 'Mondstadt-root-curve-density%s' % density, visible=('surface',))
    assert sha(path) == identity
    (directory / 'manifest.json').write_text(json.dumps({'schema': 'pcgp-distribution-preview.v2', 'candidate': str(path),
        'candidate_sha256': identity, 'status': 'complete', 'blend_saved': False, 'records': preview.records}, indent=2), encoding='utf-8')
    write_index(directory, preview.records)


if __name__ == '__main__': main()
