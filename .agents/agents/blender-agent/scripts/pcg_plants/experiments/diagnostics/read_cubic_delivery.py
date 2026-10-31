"""Read the original delivery path after same-byte promotion; never save a blend."""
import hashlib
import json
from pathlib import Path
import sys

import bpy

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[3]))
from pcg.core.rna import parameters


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    base = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
    reports = base / 'reports/cubic-radii-v3'
    output = reports / 'final-readback.json'
    if output.exists() or not bpy.app.background:
        raise RuntimeError('Fresh report and background reader required')
    promotion = json.loads((reports / 'promotion.json').read_text(encoding='utf-8'))
    qa = json.loads((ROOT / promotion['qa_report']).read_text(encoding='utf-8'))
    target = (ROOT / promotion['target']).resolve()
    loaded = Path(bpy.data.filepath).resolve()
    checks = {}
    checks['original_delivery_path'] = loaded == target
    checks['exact_validated_bytes'] = sha(target) == promotion['target_after_sha256'] == qa['candidate_sha256']
    checks['qa_complete'] = qa['passed'] == qa['total'] == 226 and not qa['failed']
    checks['same_byte_recovery'] = sha(ROOT / promotion['upgraded_recovery']) == sha(target)
    checks['user_snapshot_unchanged'] = sha(ROOT / promotion['user_snapshot']) == promotion['user_snapshot_sha256']
    checks['autoexec_disabled'] = not bpy.context.preferences.filepaths.use_scripts_auto_execute
    checks['default_live_scene'] = bpy.context.scene.name == 'PCE_Mondstadt_Live'
    meta = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    checks['all_axes'] = sum(len(r['axes']) for r in meta['recipes'].values()) == 121
    checks['all_nonroots'] = sum(a['parent'] >= 0 for r in meta['recipes'].values() for a in r['axes']) == 117
    records = {}
    for key, recipe in meta['recipes'].items():
        obj = bpy.data.objects[recipe['live_object']]
        mod = obj.modifiers[recipe['modifier']]
        values = parameters(mod)
        expected = recipe['upgraded_modifier_values']
        checks[key + '.saved_parameters'] = all(
            values[name] == value or (
                isinstance(value, float) and abs(values[name] - value) < 1e-6)
            for name, value in expected.items())
        checks[key + '.four_controls'] = all(len(a['controls']) == 4 for a in recipe['axes'])
        checks[key + '.comparison_sampling'] = all(
            row['longitudinal_samples'] == 65 and row['radial_segments'] == 32
            for row in recipe['comparison'])
        records[key] = {'object': obj.name, 'group': mod.node_group.name, 'parameters': values}
    values = records['Mondstadt']['parameters']
    checks['user_6_by_8_preserved'] = values['Longitudinal Samples'] == 6 and values['Radial Segments'] == 8
    native = [n for n in bpy.data.node_groups['PCE_AxisCurve'].nodes
              if n.bl_idname == 'GeometryNodeCurvePrimitiveBezierSegment']
    checks['native_absolute_cubic'] = len(native) == 1 and native[0].mode == 'POSITION'
    checks['smooth_normal_retained'] = meta['smooth_normal_reference']['group'] in bpy.data.node_groups
    checks['disk_not_modified'] = sha(target) == promotion['target_after_sha256']
    result = {'schema': 'pcg-plants.cubic-radii-final-path-readback.v1',
              'path': loaded.as_posix(), 'sha256': sha(target),
              'reader': SCRIPT.relative_to(ROOT).as_posix(), 'reader_sha256': sha(SCRIPT),
              'checks': checks, 'passed': sum(checks.values()), 'total': len(checks),
              'records': records, 'geometry_evidence': promotion['qa_report'],
              'basis': 'Fresh process opens original path; exact bytes match independently validated staging. No geometry change after QA.'}
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'report': output.as_posix(), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if not all(checks.values()):
        raise RuntimeError('Final delivery identity check failed')


if __name__ == '__main__':
    main()
