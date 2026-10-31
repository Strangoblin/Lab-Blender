"""Offline verification of the exact saved semi pilot and its independent evidence.

--write creates the first receipt and refuses an existing one. This rechecks
byte identities and report relationships, not Blender geometry or photographs.
Geometry and visual claims come from the separately bound native readers.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
PCG=ROOT/'.agents/agents/blender-agent/scripts/pcg'
sys.path.insert(0,str(PCG.parent))
from pcg.core.io import file_record, read_json, verify_file, write_json

REPORTS=ROOT/'Data/261006-PCG/reports/refactor-step3'
MANIFEST=REPORTS/'step3-evidence.json'
OUTPUTS={'Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State'}
REPORT_NAMES=('semi-build-r2.json','semi-layout-v1.json','semi-pilot-validation-v1.json',
              'semi-preview-v1.json','semi-preview-v1.receipt.json','semi-performance-v1.json',
              'semi-performance-v1.receipt.json','visual-review.json','extraction-controls.json',
              'domain-transport-controls.json','plan-controls.json','dependency-controls-v3.json')


def require(condition,message):
    if not condition:raise ValueError(message)


def bound(record):
    require(verify_file(record), 'Stale/missing byte binding '+record['path'])


def verify_reports():
    reports={name:read_json(REPORTS/name) for name in REPORT_NAMES}
    build,layout,qa=(reports[name] for name in REPORT_NAMES[:3])
    require(build['saved'] and layout['saved_blend'],'No saved build/layout')
    require(build['protected_before']==build['protected_after'] and
            layout['protected_before']==layout['protected_after'],'Build changed protected sources')
    for record in [build['source'],build['graph_capture'],build['address_plan'],build['candidate'],
                   build['recovery'],*build['protected_before'],*build['implementation'],
                   layout['candidate'],layout['recovery'],layout['source'],layout['layout_script'],layout['address_plan']]:
        bound(record)
    require(build['candidate']==layout['source'],'Layout input differs from raw build')
    require(build['candidate']['sha256']==build['recovery']['sha256'] and
            layout['candidate']['sha256']==layout['recovery']['sha256'],'Recovery mismatch')
    require(layout['root_before']==layout['root_after']=={'nodes':10,'links':166},'Root flow changed during layout')
    require(not build['trial']['failures'] and build['trial']['checks']==len(build['trial']['rows']),
            'Native extraction trial failed')
    require({(row['state'],row['output']) for row in build['trial']['rows']}==
            {(state,output) for state in range(3) for output in OUTPUTS},'Incomplete extraction trial')
    require(all(not row['differences'] for row in build['trial']['rows']),'Trial differences')
    require(qa['passed'] and not qa['legacy_only'] and not qa['saved_blend'],'Full independent QA required')
    require(qa['candidate']==layout['candidate'] and qa['source']==build['source'],'QA targets different bytes')
    require(qa['total']==len(qa['checks'])==qa['pass_count'] and qa['fail_count']==0 and
            all(row['passed'] for row in qa['checks']),'Invalid QA totals')
    for record in [qa['validator'],qa['accepted_behavior'],*qa['dependencies']]:bound(record)
    ids=[row['id'] for row in qa['fixtures']]
    require(len(ids)==len(set(ids)),'Duplicate fixture identities')
    frozen=read_json(ROOT/qa['accepted_behavior']['path'])
    expected={'frozen/'+row['id'] for row in frozen['fixtures'] if row['recipe_id']==2}
    require({key for key in ids if key.startswith('frozen/')}==expected,'Missing accepted recipe fixtures')
    for fixture in qa['fixtures']:
        require(set(fixture['outputs'])==OUTPUTS,'Missing public output '+fixture['id'])
        for name,row in fixture['outputs'].items():
            require(row['source_sha256']==row['candidate_sha256'],'Geometry/material difference '+fixture['id']+'/'+name)
            if name=='Body Shell':
                require(row['quality']['closed_outward'] and row['quality']['component_count']==1 and
                        row['quality']['duplicate_faces']==0,'Body quality failed '+fixture['id'])
    for name in ('semi-preview-v1.json','semi-performance-v1.json'):
        report=reports[name]
        require(not report['saved_blend'] and report['protected_before']==report['protected_after'],
                'Read-only reader altered bytes '+name)
        require(report['protected_before']==[build['source'],layout['candidate']],
                'Reader targets other candidate/source '+name)
        for record in report['sources']:bound(record)
        require(all(row['nonmaterial_geometry_exact'] and row['legacy_semantics_exact']
                    for row in report['equivalence_pairs']),'Reader found geometry/legacy differences '+name)
        receipt=reports[name.removesuffix('.json')+'.receipt.json']
        require(receipt['report']==file_record(REPORTS/name),'Receipt binds another report')
        require(receipt['inputs']==report['protected_before'] and receipt['sources']==report['sources'],
                'Receipt input/source mismatch')
        for record in receipt.get('images',[]):bound(record)
    preview=reports['semi-preview-v1.json']
    require({(row['state'],row['surface_seed']) for row in preview['equivalence_pairs']}==
            {(state,seed) for state in range(3) for seed in (7,41)},'Incomplete fixed views')
    require(all(row['pixel_comparison']['changed_pixels']==0 for row in preview['equivalence_pairs']),
            'Fixed view pixels changed')
    review=reports['visual-review.json']
    require(review['passed'] and review['actually_viewed'] and review['candidate']==layout['candidate'] and
            review['preview']==file_record(REPORTS/'semi-preview-v1.json'),'Visual observation binding failed')
    for record in review['images']:bound(record)
    performance=reports['semi-performance-v1.json']
    require(len(performance['runs'])==2 and len(performance['summary'])==3,'Incomplete local performance record')
    require(all(not performance['concurrent_blender_workers'][time]['other_blender_pids']
                for time in ('before','after')),'Performance snapshots show other Blender workers')
    for row in performance['summary']:
        require(all(row[k]['hot_changed_seed']['count']==10 and row[k]['new_holder_first']['count']==2
                    for k in ('source','candidate')),'Performance sample coverage')
    for name in ('extraction-controls.json','domain-transport-controls.json','plan-controls.json','dependency-controls-v3.json'):
        report=reports[name]
        require(report['passed'] and not report.get('saved_blend',False),'Failed controls '+name)
        for record in report.get('sources',[]):bound(record)
        for key in ('validator_source','plan_source','source_graph','address_plan','source_blend','historical_checker'):
            if key in report:bound(report[key])
    dependency=reports['dependency-controls-v3.json']
    require(dependency['controls']['passed'] and not dependency['violations'],'Dependency boundary failed')
    for record in dependency['files']:bound(record)
    current={path.relative_to(ROOT).as_posix() for folder in ('core','gn','adapters','pipeline','recipes')
             for path in (PCG/folder).rglob('*.py')}
    current.update((PCG/'qa'/name).relative_to(ROOT).as_posix() for name in
                   ('validate_current_flow.py','validate_contract_lab.py','quality.py','validate_semi_pilot.py'))
    require({row['path'] for row in dependency['files']}==current,'New module missing from dependency audit')
    require(subprocess.call([sys.executable,str(ROOT/'.agents/tests/verify_pcg_step2.py')],cwd=ROOT)==0,
            'Historical step-2 evidence no longer verifies')
    return reports


def receipt(reports):
    files={Path(__file__).resolve(),*(REPORTS/name for name in REPORT_NAMES),
           ROOT/'Data/261006-PCG/reports/refactor-step2/step2-evidence.json'}
    for folder in ('core','gn','adapters','pipeline','recipes'):
        files.update((PCG/folder).rglob('*.py'))
    files.update(PCG/'qa'/name for name in ('quality.py','validate_semi_pilot.py'))
    files.update(ROOT/'.agents/tests'/name for name in ('test_pcg_extract_blender.py',
        'test_pcg_domain_transport_blender.py','test_pcg_dependencies_v2.py','test_pcg_semi_plan.py'))
    for name in ('semi-build-r2.json','semi-layout-v1.json'):
        report=reports[name]
        files.update(ROOT/report[key]['path'] for key in ('candidate','recovery','source'))
    files.update(ROOT/row['path'] for row in reports['semi-build-r2.json']['protected_before'])
    files.update(REPORTS/name for name in ('source-graph.json','semi-host-address-plan.json'))
    files.update(ROOT/row['path'] for row in reports['semi-preview-v1.json']['images'])
    files.update(ROOT/path for path in (
        '.agents/agents/blender-agent/references/pcg/semi-pilot-step3.md',
        '.agents/agents/blender-agent/workflows/building-pcg-development.md',
        '.agents/agents/blender-agent/references/building-pcg-refactor-plan.md',
        '.agents/agents/blender-agent/memory/building-pcg.md',
        '.agents/agents/blender-agent/memory/MEMORY.md',
        '.agents/knowledge/blender/README.md'))
    qa=reports['semi-pilot-validation-v1.json']
    return {'schema':'pcg.refactor.step3-evidence/v1','created_at':datetime.now(timezone.utc).isoformat(),
            'passed':True,'records':[file_record(path) for path in sorted(files)],
            'results':{'fixtures':len(qa['fixtures']),'outputs_per_fixture':len(OUTPUTS),'recipe_qa':qa['total'],
                       'exact_pairs':len(qa['fixtures'])*len(OUTPUTS),'visual_pairs':6,
                       'native_extraction_controls':reports['extraction-controls.json']['total'],
                       'domain_transport_controls':reports['domain-transport-controls.json']['tests'],
                       'dependency_controls':reports['dependency-controls-v3.json']['controls']['total'],
                       'scanned_modules':reports['dependency-controls-v3.json']['total'],
                       'plan_controls':reports['plan-controls.json']['controls']['total']},
            'scope':'One byte-bound British semi pilot, actual native stages, saved independent quality/equivalence and fixed-view observations. Other production recipes are unchanged. Local performance samples are exploratory.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    reports=verify_reports()
    current=receipt(reports)
    if args.write:write_json(MANIFEST,current)
    saved=read_json(MANIFEST)
    require(saved['schema']==current['schema'] and saved['passed'],'Invalid step receipt')
    require(saved['results']==current['results'],'Receipt results differ')
    require({r['path'] for r in saved['records']}=={r['path'] for r in current['records']},'Evidence file coverage changed')
    for record in saved['records']:bound(record)
    print('PCG step 3 evidence passed: '+str(saved['results']))


if __name__=='__main__':main()
