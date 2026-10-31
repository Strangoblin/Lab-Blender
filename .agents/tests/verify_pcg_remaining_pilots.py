"""Verify byte-bound Dogleg/Slab pilot receipts without opening Blender.

--write creates one new receipt exclusively; the default verifies it. Semantic
negative controls exercise rejected report mutations. Historical inventory is
verified at its own Git anchors through verify_pcg_history_v2, never by running
an old current-inventory checker against the newly expanded SDK.
"""
import argparse
import copy
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PCG = ROOT/'.agents/agents/blender-agent/scripts/pcg'
sys.path.insert(0,str(PCG.parent))
from pcg.core.io import file_record, read_json, verify_file, write_json
from verify_pcg_history_v2 import TERRACE_COMMIT, verify_all
from test_pcg_dependencies_v3 import audit_current

OUTPUTS = frozenset(('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State'))
STAGES = frozenset(('Resolve','Layout','Boundary','Essential','Hosts','Surface','Material','Assembly'))
VIEWS = {(view,state,seed) for view in ('front','rear') for state in range(3) for seed in (7,41)}
CONFIG = {
    'dogleg':{'id':7,'source_id':4,'directory':'refactor-step4b','candidate':'PCG-Dogleg-v2.blend',
        'build':'dogleg-build-v2.json','qa':'dogleg-validation-02.json','cases':69,'domains':21,
        'lines':84,'floors':(3,4,7),'seeds':(1,13,0),'qa_total':43351,'safety':'dogleg-preop-v2.json'},
    'slab':{'id':9,'source_id':5,'directory':'refactor-step4c','candidate':'PCG-Slab-v1.blend',
        'build':'slab-build-v1.json','qa':'slab-validation-01.json','cases':78,'domains':43,
        'lines':143,'floors':(9,10,11,30),'seeds':(0,1,2),'qa_total':53750,'safety':'slab-save-safety-v1.json'},
}
DOCS = (
    '.agents/agents/blender-agent/references/pcg/real-pilots-step4.md',
    '.agents/agents/blender-agent/workflows/building-pcg-development.md',
    '.agents/agents/blender-agent/references/building-pcg-refactor-plan.md',
    '.agents/agents/blender-agent/memory/building-pcg.md',
    '.agents/agents/blender-agent/memory/MEMORY.md',
    '.agents/knowledge/blender/README.md',
)
TESTS = ('verify_pcg_remaining_pilots.py','verify_pcg_history_v2.py','test_pcg_history_v2.py',
         'verify_pcg_history.py','test_pcg_history.py','test_pcg_dependencies_v3.py','test_pcg_dependencies_v4.py',
         'test_pcg_develop_v3.py')
SHARED = ROOT/'Data/261006-PCG/reports/refactor-step4b'


def require(passed,message):
    if not passed:
        raise ValueError(message)


def bindings(value):
    if isinstance(value,dict):
        if isinstance(value.get('path'),str) and 'sha256' in value:
            yield value
        for child in value.values():
            yield from bindings(child)
    elif isinstance(value,list):
        for child in value:
            yield from bindings(child)


def bound(record):
    require(verify_file(record),'Stale or missing byte binding: '+record['path'])


def expected_fixtures(cfg,baseline):
    expected={'frozen/'+row['id'] for row in baseline['fixtures'] if row['recipe_id']==cfg['id']}
    require(len(expected)==9,'Frozen source fixtures missing')
    expected|={f'dimensions/{name}/state{state}' for state in range(3) for name in
               ('minimum','maximum','below','above','coupled_narrow','coupled_wide')}
    expected|={f'grid/state{state}/F{floor}/U{units}' for state in range(3)
               for floor in cfg['floors'] for units in (1,7,12)}
    expected|={f'isolation/state{state}/surface{seed}' for state in range(3) for seed in (0,7,19,41)}
    expected|={f'seed_bounds/{structure}/{surface}' for structure,surface in
               ((0,100000),(100000,0),(100000,100000))}
    require(len(expected)==cfg['cases'],'Internal finite coverage count differs')
    return expected


def fixture_map(rows,cfg,baseline):
    result={row['id']:row for row in rows}
    require(len(rows)==len(result)==cfg['cases'] and set(result)==expected_fixtures(cfg,baseline),
            'Incomplete, duplicated or changed finite fixture matrix')
    return result


def same_records(a,b,label):
    keys=('vertices','edges','faces','geometry_sha256','nonmaterial_sha256','semantic_sha256',
          'material_slots','bounds','state','finite','materials_valid')
    require({k:a[k] for k in keys if k in a}=={k:b[k] for k in keys if k in b},
            'Geometry/material/legacy difference: '+label)


def same_old_attributes(a,b,label):
    key='all_legacy_attributes_sha256'
    if key in a and key in b:
        require(len(a[key])==64 and a[key]==b[key],'Complete old attribute hash differs: '+label)
    else:
        require('attributes' in a and 'attributes' in b,'Complete old attribute evidence missing: '+label)
        old=lambda row:{k:v for k,v in row['attributes'].items() if not k.startswith('pcg_core_')}
        require(old(a)==old(b),'Complete old attribute values differ: '+label)


def trial_cases(pilot):
    expected={f'state{state}_surface{seed}' for state in range(3) for seed in (7,41)}
    if pilot=='dogleg':
        return expected|{'minimum','maximum','below_minimum','above_maximum'}
    return expected|{f'{name}_state{state}' for name in
        ('minimum','remainder0','remainder1','maximum','coupleddepth','clamped') for state in range(3)}


def verify_semantics(pilot,reports,baseline):
    cfg=CONFIG[pilot]
    build,qa,preview,review=(reports[name] for name in ('build','qa','preview','review'))
    require(build['schema']=='pcg-'+pilot+'-pilot-build/v1'
            and qa['schema']=='pcg.remaining-native-pilot-validation/v1'
            and preview['schema']=='pcg.remaining-pilot-preview/v1'
            and review['schema']=='pcg.remaining-pilot-visual-review/v1','Artifact schema differs')
    require(build['saved'] is True and build['protected_before']==build['protected_after'],
            'Unsaved build or changed protected sources')
    require(build['candidate']['path']==f'Data/261006-PCG/candidates/{cfg["directory"]}/{cfg["candidate"]}',
            'Different candidate path')
    require(build['recovery']['path']==f'Data/261006-PCG/backups/{cfg["directory"]}/{Path(cfg["candidate"]).stem}.initial.blend'
            and all(build['candidate'][k]==build['recovery'][k] for k in ('sha256','bytes')),'Recovery mismatch')
    require(build['source']==baseline['source'],'Accepted source binding differs')
    require({r['path'] for r in build['protected_before']}=={'Library.blend',
        'Data/261006-PCG/261006-PCG.blend','Data/261006-PCG/references/261006-PCG-References.blend',
        'Data/261006-PCG/references/261011-PCG-References.blend'},'Protected production coverage differs')
    metadata=build['metadata']
    require(metadata['recipe_id']==cfg['id'] and metadata['source_id']==cfg['source_id']
            and metadata['domain_count']==cfg['domains'] and metadata['source_line_count']==cfg['lines']
            and set(metadata['stages'])==STAGES
            and all(r['nodes']>2 and r['links']>0 for r in metadata['stages'].values()),
            'Recipe identity or eight native stage partition differs')
    trial=build['trial'];expected={(case,output) for case in trial_cases(pilot) for output in OUTPUTS}
    require(trial['checks']==len(trial['rows'])==len(expected) and not trial['failures']
            and {(r['case'],r['output']) for r in trial['rows']}==expected
            and all(not r['differences'] for r in trial['rows']),'Build trial matrix incomplete or unequal')
    for row in trial['rows']:
        same_records(row['source'],row['candidate'],row['case']+'/'+row['output'])
        same_old_attributes(row['source'],row['candidate'],row['case']+'/'+row['output'])
    require(qa['pilot']==pilot and qa['recipe_id']==cfg['id'] and qa['source']==build['source']
            and qa['candidate']==build['candidate'] and qa['source_controls_only'] is False
            and qa['saved_blend'] is False and qa['case_count']==cfg['cases'],
            'Wrong pilot or source-only QA substituted for saved candidate')
    require(qa['passed'] is True and qa['total']==qa['pass_count']==len(qa['checks'])
            and qa['total']==cfg['qa_total'] and qa['fail_count']==0
            and all(c['passed'] is True for c in qa['checks']),'Invalid QA check totals')
    names={row['name'] for row in qa['checks']}
    required={'validator/unchanged_during_run','flow/eight_named_stage_groups','flow/root_only_wiring',
              'flow/root_links_valid','interface/eight_daily_inputs'}
    required|={'flow/'+a+'_to_'+b for a,b in (('Resolve','Layout'),('Layout','Boundary'),('Layout','Essential'),
               ('Layout','Hosts'),('Hosts','Surface'),('Surface','Material'),('Material','Assembly'))}
    require(required<=names,'Required independent flow or validator controls missing')
    source=fixture_map(qa['fixtures']['source'],cfg,baseline)
    candidate=fixture_map(qa['fixtures']['candidate'],cfg,baseline)
    frozen={row['id']:row for row in baseline['fixtures'] if row['recipe_id']==cfg['id']}
    for identity,before in source.items():
        after=candidate[identity]
        require(set(before['outputs'])==set(after['outputs'])==OUTPUTS,'Missing public output: '+identity)
        require(before['parameters']=={k:after['parameters'].get(k) for k in before['parameters']},
                'Typed parameter projection differs: '+identity)
        for output in OUTPUTS:
            left,right=before['outputs'][output],after['outputs'][output]
            same_records(left['record'],right['record'],identity+'/'+output)
            same_old_attributes(left,right,identity+'/'+output)
            require(left['coordinate_quality']==right['coordinate_quality'],
                    'Physical coordinate debt changed: '+identity+'/'+output)
            require(left['physical_probes']==right['physical_probes'],
                    'Support or void evidence changed: '+identity+'/'+output)
            require(right['record']['finite'] is True
                    and (not right['record']['faces'] or right['record']['materials_valid'] is True),
                    'Nonfinite geometry or missing assigned materials: '+identity+'/'+output)
            if identity.startswith('frozen/'):
                accepted=frozen[identity.removeprefix('frozen/')]['outputs'][output]
                require(all(left['record'][k]==accepted[k] for k in
                    ('vertices','edges','faces','geometry_sha256','nonmaterial_sha256','semantic_sha256','material_slots')),
                    'Frozen accepted behavior changed: '+identity+'/'+output)
        quality=after['outputs']['Body Shell']['coordinate_quality']
        require(quality['closed_outward'] is True and quality['component_count']==1 and quality['duplicate_faces']==0,
                'Body is not one closed outward shell without duplicate faces: '+identity)
        for category in ('core_hosts/address_unique','core_hosts/address_valid','core_hosts/role_projection',
                         'core_hosts/opening_reference_unambiguous','core_state/valid_no_error'):
            require('candidate/'+identity+'/'+category in names,'Independent new contract control missing: '+identity+'/'+category)
    require(set(qa['extra_descriptors'])=={'0','1','2'},'All three descriptor states required')
    for state,descriptors in qa['extra_descriptors'].items():
        expected_descriptors=({'Opening Slots','Roof Slots','Access Reservations','Installation Domains'} if pilot=='dogleg'
            else {'Opening Slots','Reservation Domains','Installation Domains','Roof Domains','Support Domains'})
        require(set(descriptors)==expected_descriptors,'Required native descriptor outputs missing')
        tag='pcg_'+pilot+'_domain_v1'
        require(set(descriptors['Installation Domains']['attributes'][tag]['values'])==set(range(cfg['domains'])),
                'Clean supplied installation domains incomplete')
        for output in expected_descriptors-{'Installation Domains','Roof Domains','Support Domains'}:
            require('descriptors/state'+state+'/'+output+'/actual_host_subset' in names,
                    'Actual descriptor subset verification missing')
        if pilot=='slab':
            for output in ('Roof Domains','Support Domains'):
                require('descriptors/state'+state+'/'+output+'/actual_source_oriented_polygons' in names,
                        'Actual source FACE domain geometry verification missing')
    expected_protected={r['path']:r['sha256'] for r in build['protected_before']}
    expected_protected[build['candidate']['path']]=build['candidate']['sha256']
    require(qa['protected_before']==expected_protected,'Independent reader protected bindings differ')
    require(preview['pilot']==pilot and preview['recipe_id']==cfg['id'] and preview['saved_blend'] is False
            and preview['protected_before']==preview['protected_after']
            and {r['path']:r['sha256'] for r in preview['protected_before']}==expected_protected,
            'Preview target bindings or read-only safety differ')
    pairs=preview['equivalence_pairs']
    require(len(pairs)==12 and {(r['view'],r['state'],r['surface_seed']) for r in pairs}==VIEWS,
            'All front/rear state/seed preview pairs required')
    for row in pairs:
        require(row['structure_seed']==cfg['seeds'][row['state']]
                and row['nonmaterial_geometry_exact'] is True and row['legacy_semantics_exact'] is True
                and row['source_mesh']['nonmaterial_sha256']==row['candidate_mesh']['nonmaterial_sha256']
                and row['source_mesh']['semantic_sha256']==row['candidate_mesh']['semantic_sha256']
                and row['pixels']['rgb_exact'] is True and row['pixels']['changed_pixels']==0
                and row['pixels']['changed_channels']==0 and row['pixels']['maximum_channel_difference_8bit']==0
                and row['pixels']['rms_channel_difference_8bit']==0. and row['pixels']['total_pixels']>0,
                'Preview geometry/semantic/RGB mismatch')
    images=preview['images']
    require(len(images)==24 and {(r['tag'],r['view'],r['state'],r['surface_seed']) for r in images}
            =={(tag,*view) for tag in ('source','candidate') for view in VIEWS},'Incomplete image bindings')
    require(review['pilot']==pilot and review['passed'] is True and review['actually_viewed'] is True
            and review['candidate']==build['candidate'] and review['images']==images and bool(review['observations']),
            'Actual visual observation missing or different candidate/images')
    observed=review['observed_views'];by_path={r['path']:r for r in images}
    require(len(observed)==12 and {(r['view'],r['state'],r['surface_seed']) for r in observed}==VIEWS
            and all(r['passed'] is True and r['observed_in_contact_sheet'] is True for r in observed),
            'Actual view observation matrix incomplete')
    for row in observed:
        image=by_path[row['image']['path']]
        require(image['tag']=='candidate' and all(image[k]==row[k] for k in ('view','state','surface_seed'))
                and all(image[k]==row['image'][k] for k in ('path','sha256','bytes')),'Observed image identity differs')
    require(len(review['contact_sheets'])==2 and len({r['path'] for r in review['contact_sheets']})==2
            and bool(review['detail_views']),'Two contact sheets and actual detail view required')
    for image in review['detail_views']:
        require(image['path'] in by_path and by_path[image['path']]['tag']=='candidate'
                and all(image[k]==by_path[image['path']][k] for k in ('path','sha256','bytes')),
                'Actual detail image binding differs')
    dependency=reports['dependency']
    require(dependency['passed'] is True and not dependency['violations']
            and dependency['total']==len(dependency['files'])
            and dependency['controls']=={'passed':True,'total':26,'failed':[]},'Dependency controls failed')
    history=reports['history']
    require(history['passed'] is True and history['terrace']['accepted_commit']==TERRACE_COMMIT
            and history['terrace']['record_count']==87
            and len(history['step2_and_semi']['historical_records'])==146
            and history['step2_and_semi']['frozen_business_sources']==44,'Historical anchor/coverage differs')


def load_reports(pilot):
    cfg=CONFIG[pilot];directory=ROOT/'Data/261006-PCG/reports'/cfg['directory']
    paths={'build':directory/cfg['build'],'qa':directory/cfg['qa'],
        'preview':directory/(pilot+'-preview-v1.json'),'review':directory/(pilot+'-visual-review-v1.json'),
        'dependency':SHARED/'dependency-controls-final.json','history':SHARED/'history-validation-v2.json'}
    return {name:read_json(path) for name,path in paths.items()},paths


def self_test(pilot,reports,baseline):
    verify_semantics(pilot,reports,baseline)
    def mutate_fixture(data,key,value):
        data['qa']['fixtures']['candidate'][0]['outputs']['Body Shell'][key]=value
    mutations=(
        lambda r:r['build']['trial']['rows'].pop(),
        lambda r:r['build']['recovery'].update(sha256='0'*64),
        lambda r:r['qa'].update(source_controls_only=True),
        lambda r:r['qa']['checks'][0].update(passed=False),
        lambda r:r['qa']['fixtures']['candidate'].pop(),
        lambda r:mutate_fixture(r,'all_legacy_attributes_sha256','0'*64),
        lambda r:r['qa']['fixtures']['candidate'][0]['outputs']['Body Shell']['record'].update(geometry_sha256='0'*64),
        lambda r:r['qa']['fixtures']['candidate'][0]['outputs']['Body Shell']['coordinate_quality'].update(duplicate_faces=1),
        lambda r:r['qa']['extra_descriptors'].pop('2'),
        lambda r:r['preview']['equivalence_pairs'][0]['pixels'].update(changed_pixels=1),
        lambda r:r['review']['observed_views'][0].update(observed_in_contact_sheet=False),
        lambda r:r['dependency']['controls'].update(total=25),
        lambda r:r['history']['terrace'].update(accepted_commit='0'*40),
    )
    for index,mutation in enumerate(mutations):
        changed=copy.deepcopy(reports)
        mutation(changed)
        try:
            verify_semantics(pilot,changed,baseline)
        except (ValueError,KeyError):
            continue
        raise AssertionError('Invalid evidence mutation accepted: '+str(index))
    return len(mutations)+1


def run_verify(pilot):
    cfg=CONFIG[pilot];reports,paths=load_reports(pilot)
    baseline=read_json(ROOT/reports['qa']['accepted_behavior']['path'])
    verify_semantics(pilot,reports,baseline)
    controls=self_test(pilot,reports,baseline)
    require(reports['review']['preview']==file_record(paths['preview']),'Review binds different preview report')
    current_history=verify_all()
    for key in ('step2_and_semi','terrace'):
        stable=lambda row:{k:v for k,v in row.items() if k!='verified_utc'}
        require(stable(reports['history'][key])==stable(current_history[key]),
                'Historical evidence anchor or current protection differs: '+key)
    current_dependencies=audit_current()
    for key in ('files','total','violations','excluded_frozen_qa'):
        require(reports['dependency'][key]==current_dependencies[key],'Current dependency coverage differs: '+key)
    records={}
    for name,report in reports.items():
        # History deliberately contains historical documentation byte records;
        # its own verifier checks their correct Git versions above.
        values=[report['validator_source']] if name=='history' else bindings(report)
        for record in values:
            bound(record)
            records[record['path']]=file_record(ROOT/record['path'])
    extras=[*paths.values(),paths['build'].parent/cfg['safety'],
        *(ROOT/path for path in DOCS),*(ROOT/'.agents/tests'/name for name in TESTS),
        PCG/'pipeline/develop_v3.py',PCG/'pipeline/preview_remaining_pilots.py',
        PCG/'qa/validate_remaining_pilots.py',PCG/f'recipes/{pilot}.py',PCG/f'pipeline/build_{pilot}_pilot.py',
        ROOT/'Data/261006-PCG/reports/refactor-step4/step4-terrace-evidence.json']
    for path in extras:
        record=file_record(path)
        records[record['path']]=record
    return {'schema':'pcg.remaining-native-pilot-evidence/v1','pilot':pilot,
        'created_utc':datetime.now(timezone.utc).isoformat(),'passed':True,
        'records':[records[path] for path in sorted(records)],
        'results':{'fixtures':cfg['cases'],'outputs_per_fixture':8,'exact_pairs':cfg['cases']*8,
            'recipe_qa':reports['qa']['total'],'build_trial':reports['build']['trial']['checks'],
            'structure_states':3,'clean_domains':cfg['domains'],'visual_pairs':12,
            'observed_views':12,'contact_sheets':2,'detail_views':len(reports['review']['detail_views']),
            'dependency_controls':26,'scanned_modules':current_dependencies['total'],
            'historical_records':146,'terrace_receipt_records':87,'frozen_business_sources':44,
            'evidence_controls':controls},
        'scope':'One saved eight-stage native pilot. Finite source/candidate legacy geometry, materials, every old attribute, physical probes and coordinate debt are equal. New semantic descriptors and actual front/rear visual observations have separate bound evidence. Unknown supports/clearance and non-household membership stay explicit. No production replacement, geometry-debt repair, all-recipe migration or performance claim.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot',choices=CONFIG,required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    if args.self_test:
        reports,_=load_reports(args.pilot)
        baseline=read_json(ROOT/reports['qa']['accepted_behavior']['path'])
        print('Evidence semantic controls passed:',self_test(args.pilot,reports,baseline))
        return 0
    current=run_verify(args.pilot)
    receipt=ROOT/'Data/261006-PCG/reports'/CONFIG[args.pilot]['directory']/(args.pilot+'-evidence.json')
    if args.write:
        write_json(receipt,current)
    saved=read_json(receipt)
    for key in ('schema','pilot','passed','results','records','scope'):
        require(saved[key]==current[key],'Receipt changed: '+key)
    for record in saved['records']:
        bound(record)
    print('Remaining pilot evidence passed:',args.pilot,saved['results'])
    return 0


if __name__=='__main__':
    raise SystemExit(main())
