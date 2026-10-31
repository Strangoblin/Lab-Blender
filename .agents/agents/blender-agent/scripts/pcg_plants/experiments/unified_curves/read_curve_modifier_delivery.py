"""Fresh formal artifact readback for curve-modifier density delivery."""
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
from pcg.core.signatures import tree_signature

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1'
REPORTS = BASE / 'reports/curve-modifier-density-20261025'
PORT = 'Curve Segments per Unit'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Fresh saved background process required')
    report = REPORTS / 'formal-readback.json'
    if report.exists():
        raise RuntimeError('Fresh report required')
    path = Path(bpy.data.filepath).resolve()
    qa = json.loads((REPORTS / 'validation.json').read_text(encoding='utf-8'))
    receipt = json.loads((BASE / 'working/PCGU-Curve-Modifier-Density-Working.build.json').read_text(encoding='utf-8'))
    tools = json.loads((BASE / 'tools/manifest.json').read_text(encoding='utf-8'))
    manifest = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    checks = []

    def check(name, passed):
        checks.append({'name': name, 'passed': bool(passed)})
        if not passed:
            raise RuntimeError(name)

    expected = qa['candidate_sha256']
    check('formal_same_tested_working_bytes', sha(path) == expected == receipt['sha256'])
    check('recovery_same_tested_bytes', sha(BASE / 'recovery/PCG-Unified-Curves.blend') == expected)
    check('all_current_qa_passed', qa['passed'] == qa['total'] and qa['total'] > 0)
    check('protected_preupgrade_snapshot', sha(Path(receipt['source'])) == receipt['source_sha256'])
    check('modifier_revision', manifest['revision'] == 'curve-modifier-density-20261025')
    check('curve_density_independent_of_surface', manifest['curve_sampling']['surface_quality_linked'] is False)
    check('script_does_not_sample', manifest['curve_sampling']['script_resamples'] is False)
    check('sixteen_generators_four_groups', len(receipt['migrated']) == 16 and len(receipt['groups']) == 4)
    check('all_previous_group_content_preserved', all(tree_signature(bpy.data.node_groups[name]) == signature
          for name, signature in manifest['curve_modifier_upgrade_source']['original_group_signatures'].items()))
    check('previous_surface_values_preserved_at_migration', receipt['surfaces_preserved'])
    counts = {}
    for key, row in manifest['recipes'].items():
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        source, host = (bpy.data.objects[row[name]] for name in ('curve_object', 'surface_object'))
        generator = source.modifiers[row['curve_modifier']]
        inputs = parameters(generator)
        check(key + '.five_curve_inputs', set(inputs) == {'Trunk Seed', 'Trunk Strength', 'Branch Seed', 'Branch Strength', PORT})
        check(key + '.density_default4', inputs[PORT] == 4.)
        check(key + '.unchanged_four_random_values', all(inputs[name] == value
              for name, value in next(r['before'] for r in receipt['migrated'] if r['object'] == source.name).items()))
        outputs = {s.name for s in generator.node_group.interface.items_tree
                   if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT'}
        check(key + '.reference_output_kept', {'Curves', 'Reference Curves'}.issubset(outputs))
        surface = parameters(host.modifiers[row['surface_modifier']])
        check(key + '.same_surface_curve_reference', surface['Curve']['datablock'] == source.name)
        check(key + '.surface_quality_independent_float4', surface['Quality'] == 4. and surface['Radial Segments'] == 8)
        source.update_tag(refresh={'OBJECT', 'DATA'})
        host.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        evaluated = host.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        try:
            counts[key] = len(mesh.polygons)
            check(key + '.actual_surface_nonempty', len(mesh.polygons) > 0)
        finally:
            evaluated.to_mesh_clear()
    for name in ('Apply_Editable_Curve.py', 'Restore_Program_Curve.py'):
        content = bpy.data.texts[name].as_string()
        compile(content, name, 'exec')
        external = BASE / 'tools' / name
        check(name + '.embedded_matches_external', content == external.read_text(encoding='utf-8'))
        check(name + '.external_matches_manifest', sha(external) == tools['scripts'][name]['sha256'])
    check('embedded_runtime_current', bpy.data.texts['PCGU_Runtime_CurveIO.py'].as_string() == (HERE.parent / 'curve_io.py').read_text(encoding='utf-8-sig'))
    check('tools_no_density_constant', 'CURVE_SEGMENTS_PER_UNIT' not in bpy.data.texts['Apply_Editable_Curve.py'].as_string())
    check('older_source_files_preserved', all(sha(ROOT / r['path']) == r['sha256'] for r in manifest['sources'].values()))
    check('production_scripts_same_as_built', all(sha(HERE.parent / name) == receipt['code'][name]
          for name in ('curve_sampling.py', 'curve_io.py', 'direct_scripts.py', 'bundle_direct_scripts.py', 'upgrade_curve_modifier_density.py')))
    check('formal_disk_unchanged', sha(path) == expected)
    result = {'schema': 'pcgu-curve-modifier-formal-readback.v1', 'path': str(path), 'sha256': expected,
              'passed': len(checks), 'total': len(checks), 'checks': checks, 'face_counts': counts,
              'four_tree_faces': sum(counts.values()), 'scope': 'Fresh formal process, current modifier and self-contained tools; no save'}
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': len(checks), 'total': len(checks), 'faces': counts}))


if __name__ == '__main__':
    main()
