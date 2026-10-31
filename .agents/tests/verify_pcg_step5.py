"""Bind the twelve-recipe package and independent saved-file evidence."""
import argparse
import copy
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / '.agents/agents/blender-agent/scripts'))
from pcg.core.io import file_record, read_json, verify_file, write_json
from pcg.registry.runtime_v2 import load_registry, OUTPUTS

DIRECTORY = ROOT / 'Data/261006-PCG/reports/refactor-step5'
DOCS = (
    '.agents/agents/blender-agent/workflows/building-pcg-development.md',
    '.agents/agents/blender-agent/references/building-pcg-refactor-plan.md',
    '.agents/agents/blender-agent/memory/building-pcg.md',
    '.agents/agents/blender-agent/memory/MEMORY.md',
    '.agents/knowledge/blender/README.md',
    '.agents/agents/blender-agent/scripts/pcg/README.md',
    '.agents/agents/blender-agent/references/pcg/all-recipes-step5.md',
)


def require(condition, message):
    if not condition: raise ValueError(message)


def load(path):
    path = Path(path)
    if path.suffix == '.gz': return json.loads(gzip.decompress(path.read_bytes()).decode('utf-8'))
    return read_json(path)


def bindings(value):
    if isinstance(value,dict):
        if isinstance(value.get('path'),str) and 'sha256' in value:
            yield value
        for child in value.values(): yield from bindings(child)
    elif isinstance(value,list):
        for child in value: yield from bindings(child)


def check_pairs(rows, expected, label):
    require(len(rows) == expected, label + ': incomplete pair coverage')
    for row in rows:
        require(row['pixels']['rgb_exact'] is True and row['pixels']['changed_pixels'] == 0,
                label + ': RGB difference')


def family_summary(row, reports):
    build, qa, preview = (reports[key] for key in ('build','qa','preview'))
    require(build['saved'] is True and build['protected_before'] == build['protected_after'], 'Unsaved family or changed source')
    require(build['candidate'] == row['candidate'] and build['recovery'] == row['recovery'], 'Family target differs')
    require(qa['recipe_id'] == row['id'] and qa['saved_blend'] is False, 'Family QA identity differs')
    if qa['schema'] == 'pcg-b2-remaining-independent-qa/v1':
        counters = qa['summary']; cases = counters['cases']; checks = counters['checks']
        require(counters['failures'] == 0 and counters['passed'] == checks, 'Batch2 failures')
        require(len(qa['checks']) == checks and all(c['passed'] for c in qa['checks']), 'Batch2 check rows differ')
        require(qa['candidate'] == row['candidate'], 'Batch2 QA target differs')
    elif qa['schema'] == 'pcg-towers-validation/v1':
        cases, checks = qa['case_count'], qa['checks']
        require(qa['passed'] and not qa['failures'] and len(qa['check_rows']) == checks and all(c['passed'] for c in qa['check_rows']), 'Tower failures')
        require(qa['protected_before'] == qa['protected_after'] and qa['protected_before'][1] == row['candidate'], 'Tower target differs')
    else:
        cases, checks = qa['case_count'], qa['total']
        require(qa['passed'] and qa['fail_count'] == 0 and qa['pass_count'] == checks and len(qa['checks']) == checks and all(c['passed'] for c in qa['checks']), 'House failures')
        require(qa['candidate'] == row['candidate'], 'House QA target differs')
    pairs = preview['equivalence_pairs']
    expected = row.get('fixed_preview_pairs', row.get('front_rear_pixel_pairs', 6))
    check_pairs(pairs, expected, 'family ' + str(row['id']))
    require(all(p['nonmaterial_geometry_exact'] and p['legacy_semantics_exact'] for p in pairs), 'Family visual mesh differs')
    return {'recipe_id':row['id'], 'cases':cases, 'checks':checks, 'preview_pairs':len(pairs)}


def validate_package(build, qa, preview, review):
    require(build['schema'] == 'pcg.modular-package-build/v2' and build['saved'] is True, 'No saved registered package')
    require(build['protected_before'] == build['protected_after'], 'Package changed accepted sources')
    require(set(build['outputs']) == {'release','batch1-study','batch2-study'}, 'Three package scopes required')
    for binding in build['outputs'].values():
        require(binding['candidate']['sha256'] == binding['recovery']['sha256'], 'Package recovery mismatch')
    require(len(build['trials']) == 12 * len(OUTPUTS) and all(not r['differences'] for r in build['trials']), 'Build route trial differs')
    require({(r['recipe_id'],r['output']) for r in build['trials']} == {(rid,output) for rid in range(12) for output in OUTPUTS}, 'Build trial identities differ')
    require(qa['passed'] is True and qa['saved_blend'] is False, 'Independent assembly QA failed')
    require(qa['schema'] == 'pcg.modular-package-independent-qa/v1' and qa['source_fixture_count'] == 140
            and qa['clamp_count'] == 12 and qa['output_comparison_count'] == 3648,
            'Independent source fixture/clamp/output coverage differs')
    require(qa['registry'] == build['registry'] and qa['build_report'] == file_record(DIRECTORY / 'package-build-v1.json')
            and qa['source'] == build['protected_before'][1], 'Independent QA source/build/registry binding differs')
    require(qa['protected_before'] == qa['protected_after'] and qa['total'] == qa['pass_count'] == len(qa['checks'])
            and qa['fail_count'] == 0 and all(c['passed'] is True for c in qa['checks']), 'Independent QA counters/rows differ')
    source_cases = {r['id']:r for r in qa['source_fixtures']}
    require(len(source_cases) == len(qa['source_fixtures']) == 152, 'Source case matrix incomplete')
    frozen = read_json(ROOT / 'Data/261006-PCG/baselines/refactor-step1/behavior.json')
    require({r['id'] for r in qa['source_fixtures'] if r['kind'] == 'frozen'} == {r['id'] for r in frozen['fixtures']}, 'Frozen fixture identities differ')
    require(len({r['id'] for r in qa['source_fixtures'] if r['kind'] == 'family_clamp'}) == 12, 'Family clamp identities incomplete')
    require(set(qa['candidates']) == set(build['outputs']), 'QA package coverage differs')
    for scope, rows in qa['candidates'].items():
        require(rows['candidate'] == build['outputs'][scope]['candidate'] and rows['recovery'] == build['outputs'][scope]['recovery'], 'QA target binding differs')
        require(rows['fixture_count'] == 140 and rows['clamp_count'] == 12 and rows['case_count'] == 152
                and rows['output_comparison_count'] == 1216 and len(rows['fixtures']) == 152
                and {r['id'] for r in rows['fixtures']} == set(source_cases), 'Candidate matrix incomplete')
        for case in rows['fixtures']:
            require(set(case['outputs']) == set(OUTPUTS), 'Candidate output missing')
            for output, pair in case['outputs'].items():
                require(not pair['differences'] and pair['all_old_attributes_equal'] is True, 'Candidate output differs')
                require(pair['source'] == source_cases[case['id']]['outputs'][output], 'Different comparison source')
                require(pair['source']['all_legacy_attributes_sha256'] == pair['candidate']['all_legacy_attributes_sha256'], 'Old attributes differ')
                keys = ('vertices','edges','faces','geometry_sha256','nonmaterial_sha256','semantic_sha256',
                        'material_slots','finite','materials_valid','bounds','state','catalogue')
                require(all(pair['source']['record'].get(k) == pair['candidate']['record'].get(k) for k in keys), 'Recorded geometry/material/semantics differ')
    require(preview['passed'] is True and preview['saved_blend'] is False and preview['protected_before'] == preview['protected_after'], 'Preview failed or wrote source')
    check_pairs(preview['equivalence_pairs'], 12, 'public routing')
    require(preview['build_report'] == file_record(DIRECTORY / 'package-build-v1.json') and preview['registry'] == build['registry'], 'Preview implementation binding differs')
    expected_preview_paths = {qa['source']['path'], *(r['candidate']['path'] for r in build['outputs'].values())}
    require({r['path'] for r in preview['protected_before']} == expected_preview_paths, 'Preview file coverage differs')
    require(all(verify_file(r) for r in preview['protected_before']), 'Preview file bytes differ')
    for pair in preview['equivalence_pairs']:
        require(all(pair['source'][key] == pair['candidate'][key] for key in ('nonmaterial_sha256','semantic_sha256')), 'Preview mesh projection differs')
    require({r['recipe_id'] for r in preview['equivalence_pairs']} == set(range(12)), 'Preview route identity missing')
    require({r['scope']:r['sample_count'] for r in preview['overviews']} == {'release':12,'batch1-study':6,'batch2-study':6}, 'Package display scenes incomplete')
    require(review['actually_viewed'] is True and review['passed'] is True and len(review['observations']) > 0, 'Actual package visual observation absent')
    require(review['preview'] == file_record(DIRECTORY / 'package-preview-v1.json'), 'Different visual preview binding')
    require({r['recipe_id'] for r in review['observed_recipes']} == set(range(12)), 'Actual route view coverage missing')
    require({r['scope'] for r in review['observed_overviews']} == set(build['outputs']), 'Actual overview coverage missing')
    images = {r['recipe_id']:r for r in preview['images'] if r['tag'] == 'candidate'}
    require(all(r['image'] == images[r['recipe_id']] for r in review['observed_recipes']), 'Different observed route image')
    overviews = {r['scope']:r['image'] for r in preview['overviews']}
    require(all(r['image'] == overviews[r['scope']] for r in review['observed_overviews']), 'Different observed overview image')


def semantic_controls(reports):
    keys = ('build','qa','preview','review')
    validate_package(*(reports[k] for k in keys))
    mutations = (
        lambda r:r['build']['trials'].pop(),
        lambda r:r['build']['trials'].__setitem__(1,copy.deepcopy(r['build']['trials'][0])),
        lambda r:r['qa'].update(passed=False),
        lambda r:r['qa'].update(fail_count=1),
        lambda r:r['qa']['candidates'].pop('batch1-study'),
        lambda r:r['qa']['candidates']['release']['fixtures'].pop(),
        lambda r:r['qa']['candidates']['release']['fixtures'][0]['outputs']['Geometry']['differences'].append('geometry_sha256'),
        lambda r:r['qa']['candidates']['release']['fixtures'][0]['outputs']['Geometry']['candidate'].update(all_legacy_attributes_sha256='0'*64),
        lambda r:r['preview']['equivalence_pairs'][0]['pixels'].update(rgb_exact=False),
        lambda r:r['preview']['equivalence_pairs'][0]['candidate'].update(nonmaterial_sha256='0'*64),
        lambda r:r['review']['observed_recipes'].pop(),
        lambda r:r['review']['observed_overviews'].pop(),
    )
    for number, mutate in enumerate(mutations):
        changed = {key:copy.deepcopy(reports[key]) for key in keys}; mutate(changed)
        try: validate_package(*(changed[k] for k in keys))
        except (ValueError,KeyError): continue
        raise AssertionError('Invalid semantic evidence accepted: ' + str(number))
    return len(mutations) + 1


def run_verify():
    from verify_pcg_history_v3 import verify_all
    from test_pcg_dependencies_v5 import audit_current
    registry_path = ROOT / '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v2.json'
    registry = load_registry(registry_path)
    paths = {name:DIRECTORY / filename for name, filename in (
        ('build','package-build-v1.json'),('qa','package-validation-v1.json'),('preview','package-preview-v1.json'),
        ('review','package-visual-review-v1.json'),('dependency','dependency-controls-v5-r2.json'),('history','history-validation-v3.json'))}
    paths['architecture'] = DIRECTORY / 'architecture-v2.json'
    paths['controls'] = DIRECTORY / 'runtime-controls-v1.json'
    paths['study_build'] = DIRECTORY / 'studies-build-v2.json'
    paths['construction_failure'] = DIRECTORY / 'package-build-attempt1-failure.json'
    reports = {name:read_json(path) for name,path in paths.items()}
    validate_package(*(reports[key] for key in ('build','qa','preview','review')))
    controls = semantic_controls(reports)
    records = {}
    def collect(value):
        for binding in bindings(value):
            require(verify_file(binding), 'Stale evidence: ' + binding['path'])
            records[binding['path']] = file_record(ROOT / binding['path'])
    family = []
    for delivery_record in registry['delivery_records']:
        collect(delivery_record); delivery = read_json(ROOT / delivery_record['path']); collect(delivery)
        for row in delivery['recipes']:
            family_reports = {key:load(ROOT / row[field]['path']) for key,field in (('build','build_report'),('qa','qa_report'),('preview','preview_report'))}
            family.append(family_summary(row,family_reports))
            for value in family_reports.values(): collect(value)
            if 'qa_index' in row:
                index = read_json(ROOT / row['qa_index']['path']); collect(index)
                raw = gzip.decompress((ROOT / row['qa_report']['path']).read_bytes())
                original = index.get('original_json', {'bytes':index.get('uncompressed_bytes'), 'sha256':index.get('uncompressed_sha256')})
                require(len(raw) == original['bytes'] and hashlib.sha256(raw).hexdigest() == original['sha256'], 'Lossless QA archive differs')
    require({r['recipe_id'] for r in family} == {1,3,4,5,6,8,10,11}, 'Eight remaining migrations required')
    collect(registry)
    require(reports['architecture']['status'] == 'ok' and not reports['architecture']['errors']
            and reports['architecture']['controls']['status'] == 'ok'
            and reports['architecture']['controls']['tests_run'] == 10, 'Offline architecture check failed')
    require(reports['dependency']['passed'] is True and reports['dependency']['controls'] == {'passed':True,'total':35,'failed':[]}, 'Dependency controls failed')
    require(reports['history']['passed'] is True and reports['history']['controls'] == {'passed':True,'total':14,'failed':[]}, 'Historical controls failed')
    require(reports['controls']['passed'] is True and reports['controls']['ordinary_tests'] == 3
            and reports['controls']['native_route_output_checks'] == 60
            and all(r['exit_code'] == 0 for r in reports['controls']['runs']), 'Runtime/route controls failed')
    for key in ('build','qa','preview','review','dependency','architecture','controls','study_build','construction_failure'): collect(reports[key])
    # Historical records intentionally contain earlier documentation bytes.
    history = verify_all()
    def stable(value):
        if isinstance(value,dict): return {k:stable(v) for k,v in value.items() if k not in ('verified_utc','checked_at')}
        if isinstance(value,list): return [stable(v) for v in value]
        return value
    for key in history:
        if key not in ('verified_utc','validator_source'):
            require(stable(history[key]) == stable(reports['history'][key]), 'Historical evidence changed: ' + key)
    collect(reports['history']['validator_source'])
    current = audit_current()
    for key in ('files','total','violations','independent_readers','active_directories','excluded_frozen_qa','excluded_frozen_sources'):
        if key in current: require(current[key] == reports['dependency'][key], 'Current dependency audit differs: ' + key)
    require(not current['violations'], 'Current dependency violation')
    for path in [registry_path,*paths.values(), *(ROOT / p for p in DOCS), Path(__file__),
                 *sorted((ROOT / '.agents/tests').glob('*pcg*runtime_v2*.py')),
                 ROOT / '.agents/tests/test_pcg_catalog_v2_blender.py']:
        collect(file_record(path))
    collect(file_record(ROOT / 'Data/261006-PCG/candidates/refactor-step5/README.md'))
    return {'schema':'pcg.refactor.step5-evidence/v1', 'passed':True,
        'created_utc':datetime.now(timezone.utc).isoformat(), 'records':[records[p] for p in sorted(records)],
        'results':{'registered_recipes':len(registry['recipes']), 'new_migrations':len(family),
                   'new_family_cases':sum(r['cases'] for r in family), 'new_family_checks':sum(r['checks'] for r in family),
                   'new_family_preview_pairs':sum(r['preview_pairs'] for r in family), 'package_scopes':len(reports['build']['outputs']),
                   'public_build_pairs':len(reports['build']['trials']), 'public_preview_pairs':12, 'evidence_controls':controls},
        'families':sorted(family,key=lambda r:r['recipe_id']),
        'scope':'Registered eight-stage definitions for all twelve recipes and three independently reopened fresh packages. Original production/reference/Library bytes unchanged. Inherited quality debts remain explicit; promotion/performance/archive are separate.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    result = run_verify(); target = DIRECTORY / 'step5-evidence.json'
    if args.write: write_json(target,result)
    saved = read_json(target)
    for key in ('schema','passed','records','results','families','scope'):
        require(saved[key] == result[key], 'Step5 receipt differs: ' + key)
    print('Step5 package evidence passed:',saved['results'])


if __name__ == '__main__': main()
