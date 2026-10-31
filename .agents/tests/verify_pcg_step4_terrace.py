"""Verify the byte-bound terrace milestone without opening or writing Blender.

--write exclusively creates its first receipt; normal execution verifies it.
--self-test exercises rejected report mutations without changing evidence.
This reader checks provenance and recorded relationships. It does not replace
the bound native geometry reader or the explicitly recorded visual observation.
"""
import argparse
import copy
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PCG = ROOT / '.agents/agents/blender-agent/scripts/pcg'
sys.path.insert(0, str(PCG.parent))
from pcg.core.io import file_record, read_json, verify_file, write_json
from verify_pcg_history import ACCEPTED_COMMIT, HistoricalEvidence
from test_pcg_dependencies_v3 import audit_current

REPORTS = ROOT / 'Data/261006-PCG/reports/refactor-step4'
MANIFEST = REPORTS / 'step4-terrace-evidence.json'
OUTPUTS = frozenset(('Geometry', 'Shell', 'Details', 'Body Shell',
                     'Essential Structure', 'Surface', 'Hosts', 'Resolved State'))
VIEWS = {(bay, seed) for bay in (1, 2) for seed in (7, 41)}
REPORT_NAMES = (
    'terrace-build-v1.json', 'terrace-source-graph.json', 'terrace-address-plan.json',
    'terrace-source-controls-v1.json', 'terrace-validation-v1.json',
    'terrace-preview-v1.json', 'terrace-visual-review.json',
    'history-validation.json', 'dependency-controls-v4.json',
    'dogleg-source-graph.json', 'dogleg-source-audit.json', 'dogleg-cut-analysis.json',
    'slab-source-graph.json', 'slab-domain-audit.json',
)
# Logical roles stay fixed while fresh accepted runs receive new filenames.
# Earlier v1 artifacts remain development evidence and are never rewritten.
REPORT_FILES = {name: name for name in REPORT_NAMES}
REPORT_FILES.update({
    'terrace-build-v1.json': 'terrace-build-v2.json',
    'terrace-validation-v1.json': 'terrace-validation-v2.json',
    'terrace-preview-v1.json': 'terrace-preview-v2.json',
    'terrace-visual-review.json': 'terrace-visual-review-v2.json',
    'dependency-controls-v4.json': 'dependency-controls-v5.json',
})
DOCS = (
    '.agents/agents/blender-agent/references/pcg/terrace-step4.md',
    '.agents/agents/blender-agent/workflows/building-pcg-development.md',
    '.agents/agents/blender-agent/references/building-pcg-refactor-plan.md',
    '.agents/agents/blender-agent/memory/building-pcg.md',
    '.agents/agents/blender-agent/memory/MEMORY.md',
    '.agents/knowledge/blender/README.md',
)
TESTS = ('verify_pcg_history.py', 'test_pcg_history.py',
         'test_pcg_dependencies_v3.py', 'verify_pcg_step4_terrace.py')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bound(record):
    require(verify_file(record), 'Stale or missing byte binding: ' + record['path'])


def bindings(value):
    if isinstance(value, dict):
        if isinstance(value.get('path'), str) and 'sha256' in value:
            yield value
        for child in value.values():
            yield from bindings(child)
    elif isinstance(value, list):
        for child in value:
            yield from bindings(child)


def fixture_map(rows):
    require(len(rows) == 61, 'Incomplete terrace fixture count')
    result = {row['id']: row for row in rows}
    require(len(result) == len(rows), 'Duplicate fixture identity')
    expected = {'frozen/0/' + suffix for suffix in (
        'default', 'Surface_Seed/0', 'Surface_Seed/19', 'Structure_Seed/0',
        'Structure_Seed/19', 'dimensions', 'forced/0', 'forced/1')}
    expected |= {f'grid/bay{bay}/F{floor}/U{units}'
                 for bay in (0, 1) for floor in (1, 2, 3, 4) for units in (1, 3, 8)}
    expected |= {f'dimensions/bay{bay}/{case}' for bay in (0, 1) for case in (
        'minimum', 'maximum', 'below', 'above', 'coupled_min_frontage', 'coupled_max_frontage')}
    expected |= {f'isolation/bay{bay}/surface{seed}'
                 for bay in (0, 1) for seed in (0, 7, 19, 41)}
    expected |= {f'options/bay{bay}/{case}' for bay in (0, 1)
                 for case in ('details_off', 'variation_off')}
    expected |= {'invalid/roof_hip', 'invalid/unsupported_bay', 'invalid/wing_on',
                 'freeze/structure0', 'freeze/structure100000'}
    require(set(result) == expected, 'Fixture coverage differs from accepted finite matrix')
    return result


def check_totals(report, total):
    require(report['passed'] is True and report['saved_blend'] is False,
            'Independent reader failed or saved Blender')
    require(report['total'] == report['pass_count'] == len(report['checks']) == total
            and report['fail_count'] == 0
            and all(row['passed'] is True for row in report['checks']), 'Invalid QA totals')


def verify_semantics(reports):
    build = reports['terrace-build-v1.json']
    require(build['saved'] is True and build['protected_before'] == build['protected_after'],
            'Build not saved or protected sources changed')
    require(build['candidate']['sha256'] == build['recovery']['sha256']
            and build['candidate']['bytes'] == build['recovery']['bytes'], 'Recovery mismatch')
    require(build['metadata']['recipe_id'] == build['metadata']['source_id'] == 0
            and build['metadata']['domain_count'] == 37
            and set(build['metadata']['stages']) == {
                'Resolve', 'Layout', 'Boundary', 'Essential', 'Hosts', 'Surface', 'Material', 'Assembly'},
            'Different recipe or incomplete native stages')
    trial = build['trial']
    expected_trials = {(case, output) for case in (
        'bay1_surface7', 'bay1_surface41', 'bay2_surface7', 'bay2_surface41', 'invalid_hip_roof')
        for output in OUTPUTS}
    require(trial['checks'] == len(trial['rows']) == 40 and not trial['failures']
            and {(row['case'], row['output']) for row in trial['rows']} == expected_trials
            and all(not row['differences'] for row in trial['rows']), 'Native trial incomplete or unequal')
    for row in trial['rows']:
        require(all(row['source'][key] == row['candidate'][key] for key in (
            'geometry_sha256', 'nonmaterial_sha256', 'semantic_sha256')), 'Trial fingerprints differ')
    qa = reports['terrace-validation-v1.json']
    controls = reports['terrace-source-controls-v1.json']
    check_totals(qa, 22026)
    check_totals(controls, 8967)
    require(qa['source_controls_only'] is False and controls['source_controls_only'] is True
            and controls['candidate'] is None, 'Source controls substituted for full candidate QA')
    require(qa['source'] == controls['source'] == build['source']
            and qa['candidate'] == build['candidate']
            and qa['validator'] == controls['validator']
            and qa['dependencies'] == controls['dependencies']
            and qa['accepted_behavior'] == controls['accepted_behavior'], 'Independent QA bindings differ')
    source = fixture_map(qa['fixtures']['source'])
    candidate = fixture_map(qa['fixtures']['candidate'])
    require(controls['fixtures']['source'] == qa['fixtures']['source'], 'Source controls fixture values differ')
    for identity, before in source.items():
        after = candidate[identity]
        require(set(before['outputs']) == set(after['outputs']) == OUTPUTS,
                'Missing public output: ' + identity)
        for output in OUTPUTS:
            left, right = before['outputs'][output], after['outputs'][output]
            require(all(left['record'][key] == right['record'][key] for key in (
                'vertices', 'edges', 'faces', 'geometry_sha256', 'nonmaterial_sha256',
                'semantic_sha256', 'material_slots')), 'Geometry/material/legacy difference: ' + identity + '/' + output)
            require(left['all_legacy_attributes_sha256'] == right['all_legacy_attributes_sha256'],
                    'Complete old attributes differ: ' + identity + '/' + output)
            if identity.startswith('invalid/'):
                require(right['record']['vertices'] == (1 if output == 'Resolved State' else 0),
                        'Invalid lock must leave only error state')
        if not identity.startswith('invalid/'):
            quality = after['outputs']['Body Shell']['coordinate_quality']
            require(quality['closed_outward'] is True and quality['component_count'] == 1
                    and quality['duplicate_faces'] == 0, 'Body shell quality failed: ' + identity)
    preview = reports['terrace-preview-v1.json']
    require(preview['saved_blend'] is False and preview['protected_before'] == preview['protected_after']
            == [build['source'], build['candidate']], 'Preview targets or write safety differ')
    pairs = preview['equivalence_pairs']
    require(len(pairs) == 4 and {(row['bay'], row['surface_seed']) for row in pairs} == VIEWS,
            'Incomplete fixed preview pairs')
    require(all(row['nonmaterial_geometry_exact'] is True and row['legacy_semantics_exact'] is True
                and row['pixels']['rgb_exact'] is True and row['pixels']['changed_pixels'] == 0
                for row in pairs), 'Preview geometry/semantic/RGB difference')
    require(len(preview['images']) == 8 and {
        (row['tag'], row['bay'], row['surface_seed']) for row in preview['images']
    } == {(tag, bay, seed) for tag in ('source', 'candidate') for bay, seed in VIEWS},
            'Incomplete preview images')
    review = reports['terrace-visual-review.json']
    require(review['passed'] is True and review['actually_viewed'] is True
            and review['candidate'] == build['candidate'] and review['images'] == preview['images'],
            'Visual review candidate or images differ')
    require(len(review['observed_views']) == 4 and {
        (row['bay'], row['surface_seed']) for row in review['observed_views']} == VIEWS
        and all(row['actually_viewed'] is True and row['passed'] is True and row['observations']
                for row in review['observed_views']), 'Actual observation incomplete')
    images = {row['path']: row for row in preview['images']}
    for row in review['observed_views']:
        image = images[row['image']['path']]
        require(image['tag'] == 'candidate' and image['bay'] == row['bay']
                and image['surface_seed'] == row['surface_seed']
                and all(image[key] == row['image'][key] for key in ('path', 'sha256', 'bytes')),
                'Observed image does not identify the declared view')
    dependency = reports['dependency-controls-v4.json']
    require(dependency['passed'] is True and not dependency['violations']
            and dependency['controls'] == {'passed': True, 'total': 24, 'failed': []}
            and dependency['total'] == len(dependency['files']) == 43, 'Dependency controls failed')
    history = reports['history-validation.json']
    require(history['passed'] is True and history['accepted_commit'] == ACCEPTED_COMMIT
            and history['frozen_business_sources'] == 44 and len(history['historical_records']) == 146,
            'Historical commit or frozen coverage differs')
    for name in ('terrace-source-graph.json', 'dogleg-source-graph.json', 'slab-source-graph.json',
                 'dogleg-source-audit.json', 'slab-domain-audit.json'):
        report = reports[name]
        require(report['saved_blend'] is False and report['source_unchanged'] is True
                and report['source'] == build['source'], 'Source audit modified bytes: ' + name)
    require(reports['dogleg-cut-analysis.json']['compiler_plan']['recipe_id'] == 7
            and reports['slab-domain-audit.json']['native_extraction_proposal']['recipe_id'] == 9
            and reports['slab-domain-audit.json']['native_extraction_proposal']['status']
            == 'proposal; no native groups compiled', 'Read-only next-recipe scope differs')


def run_verify():
    reports = {name: read_json(REPORTS / REPORT_FILES[name]) for name in REPORT_NAMES}
    verify_semantics(reports)
    controls = self_test(reports)
    records = {}
    for name, report in reports.items():
        if name == 'history-validation.json':
            # Evolving documentation snapshots are intentionally historical.
            bound(report['validator_source'])
            continue
        for record in bindings(report):
            bound(record)
            records[record['path']] = file_record(ROOT / record['path'])
    history = HistoricalEvidence().verify()
    recorded = reports['history-validation.json']
    for key in ('accepted_commit', 'steps', 'frozen_business_sources', 'historical_records',
                'protected_current_count'):
        require(recorded[key] == history[key], 'Historical evidence anchors differ: ' + key)
    current = audit_current()
    for key in ('files', 'total', 'violations', 'excluded_frozen_qa'):
        require(current[key] == reports['dependency-controls-v4.json'][key],
                'Current dependency audit coverage differs: ' + key)
    require(reports['terrace-visual-review.json']['preview'] == file_record(REPORTS / REPORT_FILES['terrace-preview-v1.json']),
            'Visual review binds a different preview report')
    extras = [*(REPORTS / REPORT_FILES[name] for name in REPORT_NAMES), *(ROOT / path for path in DOCS),
              *(ROOT / '.agents/tests' / name for name in TESTS),
              ROOT / 'Data/261006-PCG/reports/refactor-step2/step2-evidence.json',
              ROOT / 'Data/261006-PCG/reports/refactor-step3/step3-evidence.json']
    for path in extras:
        record = file_record(path)
        records[record['path']] = record
    return {'schema': 'pcg.refactor.step4-terrace-evidence/v1',
            'created_at': datetime.now(timezone.utc).isoformat(), 'passed': True,
            'records': [records[path] for path in sorted(records)],
            'results': {'fixtures': 61, 'outputs_per_fixture': 8, 'exact_pairs': 488,
                        'recipe_qa': 22026, 'source_controls': 8967, 'build_trial': 40,
                        'visual_pairs': 4, 'actually_observed_views': 4,
                        'dependency_controls': 24, 'scanned_modules': 43,
                        'historical_records': 146, 'frozen_business_sources': 44,
                        'evidence_controls': controls},
            'next_recipe_audits': {'dogleg': 'Source construction/cut audit only; no refactored candidate.',
                                   'slab': 'Source domains/addresses proposal only; no refactored candidate.'},
            'scope': 'One saved British terrace pilot with eight native stages and exact finite-case legacy behavior. Independent reader and actual four-view observation are byte-bound. Production and historical assets remain unchanged. No performance claim or L/slab migration certification.'}


def self_test(reports=None):
    if reports is None:
        reports = {name: read_json(REPORTS / REPORT_FILES[name]) for name in REPORT_NAMES}
    verify_semantics(reports)
    mutations = (
        lambda r: r['terrace-build-v1.json']['trial']['rows'].pop(),
        lambda r: r['terrace-build-v1.json']['recovery'].update(sha256='0' * 64),
        lambda r: r['terrace-validation-v1.json'].update(source_controls_only=True),
        lambda r: r['terrace-validation-v1.json']['checks'][0].update(passed=False),
        lambda r: r['terrace-validation-v1.json']['fixtures']['candidate'].pop(),
        lambda r: r['terrace-validation-v1.json']['fixtures']['candidate'][0]['outputs']['Hosts']
                    .update(all_legacy_attributes_sha256='0' * 64),
        lambda r: r['terrace-validation-v1.json']['fixtures']['candidate'][0]['outputs']['Geometry']['record']
                    .update(geometry_sha256='0' * 64),
        lambda r: r['terrace-preview-v1.json']['equivalence_pairs'][0]['pixels'].update(changed_pixels=1),
        lambda r: r['terrace-visual-review.json']['observed_views'][0].update(actually_viewed=False),
        lambda r: r['dependency-controls-v4.json']['controls'].update(total=23),
        lambda r: r['history-validation.json'].update(accepted_commit='0' * 40),
        lambda r: r['slab-domain-audit.json'].update(saved_blend=True),
    )
    for mutation in mutations:
        changed = copy.deepcopy(reports)
        mutation(changed)
        try:
            verify_semantics(changed)
        except ValueError:
            continue
        raise AssertionError('Invalid report mutation was accepted: ' + str(mutation))
    print('Terrace evidence controls passed: 1 positive and ' + str(len(mutations)) + ' rejected mutations')
    return len(mutations) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    current = run_verify()
    if args.write:
        write_json(MANIFEST, current)
    saved = read_json(MANIFEST)
    for key in ('schema', 'passed', 'results', 'next_recipe_audits', 'scope'):
        require(saved[key] == current[key], 'Receipt differs: ' + key)
    require(saved['records'] == current['records'], 'Receipt byte bindings or file coverage changed')
    for record in saved['records']:
        bound(record)
    print('PCG step 4 terrace evidence passed: ' + str(saved['results']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
