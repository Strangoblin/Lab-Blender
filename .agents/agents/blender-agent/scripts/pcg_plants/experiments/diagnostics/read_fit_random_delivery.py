"""Fresh read of the original path after same-byte fit/random promotion."""
import hashlib
import json
from pathlib import Path
import sys

import bpy

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[3]))
from pcg.core.rna import parameters, interface_sockets


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    base = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
    reports = base / 'reports/fit-random-v1'
    output = reports / 'final-readback.json'
    if output.exists() or not bpy.app.background:
        raise RuntimeError('Fresh report and background reader required')
    load = lambda name: json.loads((reports / name).read_text(encoding='utf-8'))
    promotion = load('promotion.json')
    identity = load(promotion['identity_report'])
    qa = load(promotion['geometry_report'])
    target = (ROOT / promotion['target']).resolve()
    checks = {
        'original_path_opened': Path(bpy.data.filepath).resolve() == target,
        'exact_final_bytes': sha(target) == promotion['target_after_sha256'] == identity['final_sha256'],
        'validated_working_link': identity['working_sha256'] == qa['candidate_sha256'],
        'independent_identity_passed': identity['passed'] and all(identity['checks'].values()),
        'geometry_checks_passed': qa['passed'] == qa['total'] == 611 and not qa['failed'],
        'same_byte_recovery': sha(ROOT / promotion['recovery']) == sha(target),
        'user_snapshot_unchanged': sha(ROOT / promotion['user_snapshot']) == promotion['user_snapshot_sha256'],
        'autoexec_disabled': not bpy.context.preferences.filepaths.use_scripts_auto_execute,
        'default_live_scene': bpy.context.scene.name == 'PCE_Mondstadt_Live',
    }
    meta = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    checks['metadata_revision'] = meta['revision'] == 'fit-random-v1'
    checks['all_121_axes'] = sum(len(r['axes']) for r in meta['recipes'].values()) == 121
    checks['all_117_nonroots'] = sum(a['parent'] >= 0 for r in meta['recipes'].values() for a in r['axes']) == 117
    records = {}
    for key, recipe in meta['recipes'].items():
        obj = bpy.data.objects[recipe['live_object']]
        mod = obj.modifiers[recipe['modifier']]
        values = parameters(mod)
        checks[key + '.saved_parameters'] = values == recipe['fit_random_saved_values']
        checks[key + '.saved_mode'] = values['Curve Mode'] == 'Fitted Bezier'
        checks[key + '.default_mode'] = interface_sockets(mod.node_group)['Curve Mode'].default_value == 'Fitted Bezier'
        checks[key + '.zero_baseline'] = values['Control Variation'] == values['Surface Variation'] == 0.
        lab = recipe['fit_random_lab']
        scene = bpy.data.scenes[lab['scene']]
        checks[key + '.nine_saved_lab_specimens'] = len(lab['specimens']) == 9 and all(
            row['object'] in scene.objects for row in lab['specimens'])
        checks[key + '.fit_controls'] = len(recipe['asset_fits']) == len(recipe['axes']) and all(
            len(row['controls']) == 4 for row in recipe['asset_fits'])
        records[key] = {'object': obj.name, 'group': mod.node_group.name, 'parameters': values, 'lab': scene.name}
    values = records['Mondstadt']['parameters']
    checks['mondstadt_6_by_8'] = values['Longitudinal Samples'] == 6 and values['Radial Segments'] == 8
    checks['shared_random_groups'] = all(meta['modules'][name] in bpy.data.node_groups for name in ('control_random', 'surface_radius_random'))
    checks['smooth_normal_preserved'] = meta['smooth_normal_reference']['group'] in bpy.data.node_groups
    checks['current_help'] = 'FITTED CUBIC' in bpy.data.texts['PCE_README.txt'].as_string()
    checks['unchanged_on_disk'] = sha(target) == promotion['target_after_sha256']
    result = {'schema': 'pcg-plants.fit-random-original-path-readback.v1',
              'path': target.as_posix(), 'sha256': sha(target),
              'reader': SCRIPT.relative_to(ROOT).as_posix(), 'reader_sha256': sha(SCRIPT),
              'checks': checks, 'passed': sum(checks.values()), 'total': len(checks), 'records': records,
              'geometry_evidence': promotion['geometry_report'], 'identity_evidence': promotion['identity_report'],
              'basis': 'Fresh original-path open; exact bytes and independent unchanged-geometry chain reuse 611 checks.'}
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'report': output.as_posix(), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if not all(checks.values()):
        raise RuntimeError('Final path identity check failed')


if __name__ == '__main__':
    main()
