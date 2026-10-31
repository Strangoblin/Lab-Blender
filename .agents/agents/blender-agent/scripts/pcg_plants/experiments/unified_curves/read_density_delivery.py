"""Fresh formal-path checks after world-density and Curve-freeze validation."""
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
from pcg.core.rna import parameters
from pcg.core.signatures import tree_signature

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
REPORTS = BASE / 'reports/density-freeze-20261025'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--qa', default=str(REPORTS / 'validation-working-2.json'))
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    path = Path(bpy.data.filepath).resolve()
    qa = json.loads(Path(args.qa).read_text(encoding='utf-8'))
    receipt = json.loads((BASE / 'working/PCGU-Density-Freeze-Working.build.json').read_text(encoding='utf-8'))
    report = REPORTS / 'formal-readback.json'
    if report.exists():
        raise RuntimeError('Formal report exists')
    checks = []

    def check(name, value):
        checks.append({'name': name, 'passed': bool(value)})
        if not value:
            raise RuntimeError(name)

    expected = qa.get('candidate_sha256', qa.get('sha256'))
    check('final_same_bytes_as_tested_working', sha(path) == expected == receipt['sha256'])
    check('incremental_checks_passed', qa['passed'] == qa['total'] and qa['total'] > 0)
    check('recovery_same_bytes', sha(BASE / 'recovery/PCG-Unified-Curves.blend') == expected)
    check('before_upgrade_snapshot_preserved', sha(BASE / 'sources/accepted-before-density-freeze-20261025.blend') == receipt['source_sha256'])
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    check('density_freeze_revision', manifest['revision'] == 'density-freeze-20261025')
    check('density_world_units', manifest['sampling']['mode'] == 'segments-per-world-unit')
    totals = 0
    for key, row in list(manifest['recipes'].items()) + [('Handdrawn', manifest['handdrawn'])]:
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        source = bpy.data.objects[row['curve_object']]
        host = bpy.data.objects[row['surface_object']]
        mod = host.modifiers[row['surface_modifier']]
        values = parameters(mod)
        check(key + '.new_surface_inputs', 'Radial Segments' in values and values['Radial Segments'] == 8)
        check(key + '.source_reference_kept', values['Curve']['datablock'] == source.name)
        check(key + '.saved_curve_still_procedural_or_author', source.type == 'CURVE' and
              (row['curve_modifier'] is None or source.modifiers.get(row['curve_modifier']) is not None))
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        evaluated = host.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        try:
            count = len(mesh.polygons)
            check(key + '.actual_surface_nonempty', count > 0)
            if key != 'Handdrawn':
                totals += count
                check(key + '.actual_faces_match_validated_upgrade', count == receipt['face_counts']['after'][key]['faces'])
        finally:
            evaluated.to_mesh_clear()
    for name in ('PCGU_Tools.py', 'PCGU_Runtime_CurveIO.py'):
        compile(bpy.data.texts[name].as_string(), name, 'exec')
        check(name + '.embedded_compiles', True)
    check('apply_operator_embedded', 'pcgu.apply_curve' in bpy.data.texts['PCGU_Tools.py'].as_string())
    check('freeze_api_embedded', 'def freeze_curve_in_place' in bpy.data.texts['PCGU_Runtime_CurveIO.py'].as_string())
    check('old_source_files_preserved', all(sha(ROOT / r['path']) == r['sha256'] for r in manifest['sources'].values()))
    result = {'schema': 'pcgu-density-formal-readback.v1', 'path': str(path), 'sha256': sha(path),
        'passed': len(checks), 'total': len(checks), 'checks': checks,
        'four_tree_faces': totals, 'scope': 'Fresh formal artifact, no save'}
    report.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'passed': len(checks), 'total': len(checks), 'faces': totals, 'sha256': sha(path)}))


if __name__ == '__main__':
    main()
