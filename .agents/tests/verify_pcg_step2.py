"""Verify byte-bound step-2 evidence offline; --write creates its first receipt.

Rechecks saved reports and relationships, not Blender geometry. A changed
implementation needs fresh reports and a new reviewed evidence version.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PCG = ROOT/'.agents/agents/blender-agent/scripts/pcg'
sys.path.insert(0,str(PCG.parent))
from pcg.core.io import file_record, read_json, write_json, verify_file, sha256

REPORTS = ROOT/'Data/261006-PCG/reports/refactor-step2'
MANIFEST = REPORTS/'step2-evidence.json'
REPORT_NAMES = ('contract-build.json','contract-validation.json','current-flow.json',
                'core-controls.json','contract-controls.json','dependency-controls.json','step1-recheck.json')


def require(passed, message):
    if not passed:
        raise ValueError(message)


def verify_reports():
    reports={name:read_json(REPORTS/name) for name in REPORT_NAMES}
    for name,report in reports.items():
        if name=='contract-build.json':
            continue
        require(report['passed'],name+' did not pass')
        if 'checks' in report:
            require(all(row['passed'] for row in report['checks']) and report['total']==len(report['checks'])
                and report['pass_count']==report['total'] and report['fail_count']==0,name+' invalid check totals')
        for record in report.get('sources',[]):
            require(verify_file(record),name+' stale source '+record['path'])
    build,lab,flow=(reports[name] for name in REPORT_NAMES[:3])
    for record in [build['candidate'],build['recovery'],*build['sources'],*build['protected_before']]:
        require(verify_file(record),'Stale build binding '+record['path'])
    require(build['protected_before']==build['protected_after'],'Build altered protected assets')
    require(build['candidate']['sha256']==build['recovery']['sha256'],'Recovery differs from lab')
    require(lab['candidate']==build['candidate'] and lab['build']==file_record(REPORTS/'contract-build.json'),
            'Lab validation targets different build bytes')
    for record in (lab['validator'],flow['validator'],flow['reader'],flow['source'],flow['baseline'],
                   flow['accepted_validation'],*flow['dependencies']):
        require(verify_file(record),'Stale QA binding '+record['path'])
    require(not lab['saved_blend'] and not flow['saved_blend'],'Read-only QA saved a blend')
    baseline=read_json(ROOT/flow['baseline']['path'])
    previous=read_json(ROOT/flow['accepted_validation']['path'])
    accepted=previous['documents'][flow['baseline']['path']]
    require(accepted['sha256']==flow['baseline']['sha256'] and accepted['size_bytes']==flow['baseline']['bytes'],
            'Frozen behavior bytes mismatch')
    expected={fixture['id']:fixture for fixture in baseline['fixtures']}
    actual={fixture['id']:fixture for fixture in flow['fixtures']}
    require(len(actual)==len(flow['fixtures'])==len(expected) and set(actual)==set(expected),
            'Regression fixture coverage differs')
    outputs={'Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State'}
    for key,row in actual.items():
        require(row['recipe_id']==expected[key]['recipe_id'] and row['scope']==expected[key]['scope'] and
                set(row['outputs'])==outputs,'Invalid fixture identity/output '+key)
    dependency=reports['dependency-controls.json']
    require(dependency['controls']['passed'] and not dependency['violations'],'Dependency controls failed')
    for record in [*dependency['files'],dependency['validator_source']]:
        require(verify_file(record),'Stale dependency scan '+record['path'])
    snapshot=read_json(ROOT/'Data/261006-PCG/manifests/261006-PCG.type-style.source-snapshot.json')
    for path,digest in snapshot['scripts'].items():
        require(sha256(ROOT/path)==digest,'Frozen source changed '+path)
    return reports


def create_receipt(reports):
    files={Path(__file__),PCG/'__init__.py',PCG/'registry/contracts.v1.json',
        ROOT/'Data/261006-PCG/manifests/261006-PCG.type-style.source-snapshot.json',
        ROOT/'Data/261006-PCG/baselines/refactor-step1/validation.json'}
    for directory in ('core','gn','adapters','pipeline'):
        files.update((PCG/directory).glob('*.py'))
    files.update(PCG/'qa'/name for name in ('validate_current_flow.py','validate_contract_lab.py'))
    files.update(ROOT/'.agents/tests'/name for name in
        ('test_pcg_core.py','test_pcg_contracts.py','test_pcg_dependencies.py'))
    files.update(REPORTS/name for name in REPORT_NAMES)
    files.update(ROOT/'.agents/agents/blender-agent/references/pcg'/name for name in
        ('core-contracts-step2.md','module-contracts-v1.md'))
    files.add(PCG/'README.md')
    build=reports['contract-build.json']
    files.update(ROOT/record['path'] for record in [build['candidate'],build['recovery'],*build['protected_before']])
    return dict(schema='pcg.refactor.step2-evidence/v1',created_at=datetime.now(timezone.utc).isoformat(),
        passed=True,records=[file_record(path) for path in sorted(files)],
        results=dict(fixtures=len(reports['current-flow.json']['fixtures']),
            current_flow=reports['current-flow.json']['total'],contract_lab=reports['contract-validation.json']['total'],
            core_controls=reports['core-controls.json']['total'],contract_controls=reports['contract-controls.json']['total'],
            dependency_controls=reports['dependency-controls.json']['controls']['total'],
            scanned_modules=reports['dependency-controls.json']['total'],
            frozen_baseline=reports['step1-recheck.json']['total']),
        scope='Independent tools, v1 contracts, standalone miniature native GN laboratory and exact current-flow regression; no production recipe migration, performance improvement or new visual approval.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='Create first evidence receipt, refuses existing')
    options=parser.parse_args()
    reports=verify_reports()
    if options.write:
        write_json(MANIFEST,create_receipt(reports))
    receipt=read_json(MANIFEST)
    require(receipt['schema']=='pcg.refactor.step2-evidence/v1' and receipt['passed'],'Wrong step receipt')
    for record in receipt['records']:
        require(verify_file(record),'Step receipt stale '+record['path'])
    require(receipt['results']==create_receipt(reports)['results'],'Step receipt totals differ')
    print('PCG step 2 evidence passed: '+str(receipt['results']))


if __name__=='__main__':
    main()
