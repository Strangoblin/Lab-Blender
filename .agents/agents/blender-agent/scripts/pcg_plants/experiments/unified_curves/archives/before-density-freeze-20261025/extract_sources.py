"""Read accepted snapshots into detached, surface-free centerline evidence."""
from pathlib import Path
import hashlib
import json
import sys

import bpy

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[3]))
sys.dont_write_bytecode = True
from pcg_plants.experiments.validate_bezier_cone import ExperimentProbe, axis_points
from pcg_plants.experiments.macro_random.helpers import compile_reference

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(record, world=None):
    result = {}
    for identity, row in axis_points(record).items():
        indices = row['index']
        if world is None:
            points = row['co'].tolist()
        else:
            from mathutils import Vector
            points = [list(world @ Vector(p)) for p in row['co']]
        result[str(identity)] = {
            'points': points,
            'radii': record['attrs']['pgx_radius'][indices].tolist(),
            'u': row['u'].tolist(),
        }
    return result


def main():
    target = BASE / 'reports/source-baselines.json'
    if target.exists():
        raise RuntimeError('Baseline evidence exists')
    sources = {'random': BASE / 'sources/accepted-random.blend',
               'handdrawn': BASE / 'sources/accepted-handdrawn.blend'}
    result = {'schema': 'unified-source-baselines.v1', 'sources': {}, 'recipes': {}}
    for key, path in sources.items():
        result['sources'][key] = {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha(path)}
    bpy.ops.wm.open_mainfile(filepath=str(sources['random']), use_scripts=False)
    manifest = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    result['random_manifest'] = manifest
    for key, recipe in manifest['recipes'].items():
        bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
        host = bpy.data.objects[recipe['live_object']]
        probe = ExperimentProbe(host, recipe['modifier'])
        changes = {'Macro Variation': 0., 'Control Variation': 0., 'Surface Variation': 0.,
                   'Longitudinal Samples': 65, 'Radius Scale': 1.,
                   'Curve Mode': 'Fitted Bezier', 'Radius Mode': 'Measured Profile',
                   'Trunk Prototype': 'Asset Fit', 'S Bend': 0.}
        # Menu labels differ between historical revisions; read actual interface.
        for name in ('Radius Mode',):
            changes[name] = probe.defaults[name]
        record = probe.take('surface-free-baseline', 'Skeleton Curves', changes)
        result['recipes'][key] = {'recipe': recipe, 'reference': compile_reference(key, recipe),
            'axes': rows(record), 'changes': changes,
            'source_world_matrix': [list(r) for r in host.matrix_world]}
        print('EXTRACTED', key, len(result['recipes'][key]['axes']), flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(sources['handdrawn']), use_scripts=False)
    manifest = json.loads(bpy.data.texts['PCH_Manifest.json'].as_string())
    bpy.context.window.scene = bpy.data.scenes[manifest['scene']]
    host = bpy.data.objects[manifest['object']]
    probe = ExperimentProbe(host, manifest['modifier'])
    record = probe.take('accepted-world-handdrawn', 'Skeleton Curves')
    result['handdrawn'] = {'manifest': manifest, 'axes': rows(record, host.matrix_world.copy())}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    if any(sha(sources[key]) != row['sha256'] for key, row in result['sources'].items()):
        raise RuntimeError('Read-only snapshot changed')
    print('BASELINES', target, flush=True)


if __name__ == '__main__':
    main()
