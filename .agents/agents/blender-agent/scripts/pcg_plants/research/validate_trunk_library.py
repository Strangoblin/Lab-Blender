"""Read-only source-integrity and normalization audit for the trunk data bank."""
import csv
import hashlib
import json
import math
import re
import zlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[6]
DATA=ROOT/'Data/261018-PCG-Plants'
REPORT=DATA/'reports/trunk-prototypes-v1'
LIBRARY=DATA/'generated-trunk-data/prototypes-v1/library.json'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    library=json.loads(LIBRARY.read_text(encoding='utf8'));checks=[]
    def check(name,result,detail=None):checks.append({'name':name,'pass':bool(result),'detail':detail})
    check('unique_prototype_ids',len({p['id'] for p in library['prototypes']})==len(library['prototypes']))
    check('nine_prototypes',len(library['prototypes'])==9)
    check('fitter_identity',sha(ROOT/library['fitter_file'])==library['fitter_sha256'])
    prototype_rows=[]
    for p in library['prototypes']:
        label=p['id'];source=DATA/p['source']['file'];samples=p['samples'];normal=p['normalization']
        check(label+'/source_sha',source.is_file() and sha(source)==p['source']['sha256'])
        check(label+'/sample_count_and_uniform_arc_u',len(samples)==13 and all(abs(s['u']-i/12)<1e-12 for i,s in enumerate(samples)))
        check(label+'/finite_coordinates_radius',all(math.isfinite(float(v)) for s in samples for v in [s['u'],s['radius'],*s['position']]) and all(s['radius']>0 for s in samples))
        check(label+'/observed_origin_and_endpoint',max(abs(v) for v in samples[0]['position'])<1e-12 and abs(samples[-1]['position'][2]-1)<1e-10)
        check(label+'/positive_physical_scales',all(normal[k]>0 for k in ['position_divisor_m','leader_arc_length_m','base_radius_m','vertical_span_m']))
        check(label+'/position_divisor_contract',normal['position_divisor_m']==normal['vertical_span_m'])
        check(label+'/smoothed_taper_nonincreasing',all(a['radius']+1e-10>=b['radius'] for a,b in zip(samples,samples[1:])))
        fork=p['metrics']['first_fork_u'];check(label+'/first_fork_domain',fork is None or 0<=fork<=1)
        if p['kind'].startswith('measured'):
            receipt=DATA/p['source']['acquisition_receipt'];r=json.loads(receipt.read_text(encoding='utf8'))
            check(label+'/acquisition_receipt_sha',sha(receipt)==p['source']['acquisition_sha256'])
            crc=r['member']['crc32'] if 'member' in r else r['file']['zip_crc32']
            check(label+'/source_zip_crc32',f'{zlib.crc32(source.read_bytes()):08x}'==crc)
            check(label+'/confirmed_license',p['source']['license']=='CC BY 4.0')
            check(label+'/not_claimed_whole_tree_height',p['coverage']['actual_tree_height_known'] is False)
        if p['kind']=='measured_stem':
            check(label+'/no_invented_fork',all(p['metrics'][k] is None for k in ['first_fork_u','opening','bough_balance','leader_ratio']))
        if p['kind']=='measured_qsm':
            with source.open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(line for line in f if line.strip()))
            bridges=p['quality']['leader_bridges'];valid=True
            for b in bridges:
                a,z=rows[b['from_cylinder']],rows[b['to_cylinder']]
                actual_a=[float(a['local_end_'+v]) for v in 'XYZ'];actual_z=[float(z['local_start_'+v]) for v in 'XYZ']
                length=math.dist(actual_a,actual_z)
                valid &= (actual_a==b['start_xyz_m'] and actual_z==b['end_xyz_m'] and abs(length-b['gap_m'])<1e-10 and length<=b['accepted_gap_bound_m'])
            check(label+'/bridges_match_original_csv',valid)
            check(label+'/documented_mainfork_supported',fork is not None and len(p['metrics']['significant_boughs'])>0 and abs(fork-min(v['leader_arc_u'] for v in p['metrics']['significant_boughs']))<1e-12)
            check(label+'/oak_not_falsely_QROB',p['species']['scientific_name'] is None)
        prototype_rows.append({'id':label,'kind':p['kind'],'automatic_keys':p['automatic_keys'],'source_sha256':p['source']['sha256'],'coverage':p['coverage'],'normalization':normal,'first_fork_u':fork,'opening_radians':p['metrics']['opening']})
    pool={key:[p['id'] for p in library['prototypes'] if key in p['automatic_keys']] for key in ['Mondstadt','Fontaine_Pine','Ginkgo','Chenyu_B']}
    check('pine_pool_only_real_pine',len(pool['Fontaine_Pine'])==3 and all(v.startswith('PSYL') for v in pool['Fontaine_Pine']))
    check('ginkgo_pool_only_original_asset',pool['Ginkgo']==['ASSET-Ginkgo'])
    check('broadleaf_pool_only_real_oak',all(len(pool[key])==3 and all(v.startswith('OAK') for v in pool[key]) for key in ['Mondstadt','Chenyu_B']))
    body_rows=[]
    for body in sorted(REPORT.rglob('*.bin')):
        header=body.with_suffix('.headers.txt');text=header.read_text(encoding='latin1') if header.exists() else ''
        ranges=re.findall(r'(?im)^content-range:\s*bytes (\d+)-(\d+)/(\d+)\s*$',text)
        bounds=list(map(int,ranges[-1])) if ranges else None
        status=('complete_ranged_body' if bounds and body.stat().st_size==bounds[1]-bounds[0]+1 else 'partial_or_interrupted_body')
        body_rows.append({'path':body.relative_to(DATA).as_posix(),'bytes':body.stat().st_size,'sha256':sha(body),'header_path':header.relative_to(DATA).as_posix() if header.exists() else None,'header_sha256':sha(header) if header.exists() else None,'content_range':bounds,'status':status})
    downloaded=sum(r['bytes'] for r in body_rows)
    check('all_new_download_bytes_below_budget',downloaded<=80_000_000,downloaded)
    manifest={'schema':'pcg-plants.trunk-data-acquisition.v1','date':'2026-10-21','budget_bytes':80_000_000,'all_new_http_body_bytes_including_duplicates_and_aborted':downloaded,'full_archives_downloaded':False,'notes':['Exact ZIP member source length and CRC checked independently below','Large-range oak attempt was interrupted after bounded chunk acquisition succeeded; partial response bodies remain evidence and are included in total budget','Previously acquired T01 raw bytes are reused; not counted as a new download'],'source_files':[{'id':p['id'],'path':p['source']['file'],'sha256':p['source']['sha256'],'license':p['source']['license']} for p in library['prototypes'] if p['kind'].startswith('measured')],'http_bodies':body_rows}
    (REPORT/'acquisition-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8')
    result={'schema':'pcg-plants.trunk-library-validation.v1','library_path':LIBRARY.relative_to(DATA).as_posix(),'library_sha256':sha(LIBRARY),'fitter_sha256':library['fitter_sha256'],'passed':sum(c['pass'] for c in checks),'total':len(checks),'automatic_pools':pool,'prototype_summary':prototype_rows,'checks':checks,'visual_review_performed':False,'limitations':['Source integrity and numerical contracts do not establish visual quality','QSM parent links remain inferred; raw TLS support for oak not downloaded']}
    (REPORT/'library-validation.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps({'passed':result['passed'],'total':result['total'],'new_http_bytes':downloaded,'library_sha256':result['library_sha256'],'failures':[c for c in checks if not c['pass']]},indent=2))
    if result['passed']!=result['total']:raise SystemExit(1)


if __name__=='__main__':main()
