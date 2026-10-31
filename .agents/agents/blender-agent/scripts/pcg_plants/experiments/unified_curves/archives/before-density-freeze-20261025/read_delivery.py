"""Read the final copied artifact in a fresh process; never save a blend."""
from pathlib import Path
import hashlib
import json
import sys

import bpy

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[3]))
sys.dont_write_bytecode = True
from pcg.core.rna import parameters

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    path = Path(bpy.data.filepath).resolve()
    qa = json.loads((BASE / 'reports/validation-working-2.json').read_text(encoding='utf-8'))
    report = BASE / 'reports/formal-readback.json'
    if report.exists():
        raise RuntimeError('Fresh evidence path required')
    checks = []

    def check(name, value):
        checks.append({'name': name, 'passed': bool(value)})
        if not value:
            raise RuntimeError(name)

    check('final_identity_matches_independent_qa', sha(path) == qa['candidate_sha256'])
    check('qa_complete', qa['passed'] == qa['total'] == 265)
    check('recovery_same_bytes', sha(BASE / 'recovery/PCG-Unified-Curves.blend') == sha(path))
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    check('four_recipes', len(manifest['recipes']) == 4)
    entries = list(manifest['recipes'].items()) + [('Handdrawn', manifest['handdrawn'])]
    observations = {}
    for key, row in entries:
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        source = bpy.data.objects[row['curve_object']]
        host = bpy.data.objects[row['surface_object']]
        check(key + '.native_curve_source', source.type == 'CURVE')
        values = parameters(host.modifiers[row['surface_modifier']])
        check(key + '.surface_two_random_controls',
              all(n in values for n in ('Surface Seed', 'Surface Strength')))
        if row['curve_modifier']:
            values = parameters(source.modifiers[row['curve_modifier']])
            check(key + '.only_four_curve_controls', set(values) == {
                'Trunk Seed', 'Trunk Strength', 'Branch Seed', 'Branch Strength'})
        else:
            check('Handdrawn.single_source_seven_splines', len(source.data.splines) == 7)
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        depsgraph.update()
        evaluated = host.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            check(key + '.evaluated_mesh_nonempty', len(mesh.vertices) > 0 and len(mesh.polygons) > 0)
            observations[key] = {'vertices': len(mesh.vertices), 'faces': len(mesh.polygons)}
        finally:
            evaluated.to_mesh_clear()
    original_paths = {
        'random': ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1/PCG-Bezier-Cone-Experiment-v2.blend',
        'handdrawn': ROOT / 'Data/261018-PCG-Plants/experiments/handdrawn-curves-v1/PCG-Handdrawn-Curves.blend'}
    for key, row in manifest['sources'].items():
        check(key + '.accepted_original_unchanged', sha(original_paths[key]) == row['sha256'])
        check(key + '.protected_snapshot_unchanged', sha(ROOT / row['path']) == row['sha256'])
    for name in ('PCGU_Tools.py', 'PCGU_Runtime_CurveIO.py'):
        compile(bpy.data.texts[name].as_string(), name, 'exec')
        check(name + '.embedded_compiles', True)
    check('candidate_still_same_bytes', sha(path) == qa['candidate_sha256'])
    result = {'schema': 'pcg-unified-formal-readback.v1', 'path': str(path),
        'sha256': sha(path), 'qa_report': 'reports/validation-working-2.json',
        'checks': checks, 'passed': len(checks), 'total': len(checks),
        'observations': observations, 'scope': 'Fresh formal path readback, no save'}
    report.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'passed': len(checks), 'total': len(checks), 'sha256': sha(path)}))


if __name__ == '__main__':
    main()
