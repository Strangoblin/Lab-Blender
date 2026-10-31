"""Promote exactly validated PCG reviews after pre_op_save synchronization.

Python filesystem only. Explicit --apply; refuses changed inputs or backups.
Never deletes a file, touches Library.blend, or operates outside this package.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file() and (p/'.agents').is_dir())
PACKAGE=ROOT/'Data/261006-PCG'
PRE_MAIN='aab0319622218afa04a4185e4c6b898808d6ac9e8795e1629257fb6b0bf31d13'
PRE_REF='efc61f95984a9e4f17475b5d1dd8c2d31e1ef9d5d27d48c2ee19663f5331a177'
PRE_LIBRARY='d0146b01344f02e32d3d3fdd8381f3525d77a520f38ace09751d2a129fe0f25f'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text(encoding='utf-8'))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--main-review',required=True)
    p.add_argument('--reference-review',required=True);p.add_argument('--apply',action='store_true')
    a=p.parse_args()
    if not a.apply:raise RuntimeError('Explicit --apply required after synchronization and review')
    reviews=[(ROOT/a.main_review).resolve(),(ROOT/a.reference_review).resolve()]
    if any(not path.is_relative_to((PACKAGE/'reviews').resolve()) or path.suffix!='.blend' for path in reviews):
        raise RuntimeError('Only review files inside this PCG package are eligible')
    targets=[PACKAGE/'261006-PCG.blend',PACKAGE/'references/261006-PCG-References.blend']
    backups=[PACKAGE/'backups/261006-PCG_before-variation_aab03196.blend',PACKAGE/'backups/261006-PCG-References_before-variation_efc61f95.blend']
    old=[PRE_MAIN,PRE_REF];new=[sha(path) for path in reviews]
    for target,backup,expected,eligible in zip(targets,backups,old,new):
        # Resume only an exact validated copy after an interrupted bookkeeping
        # operation. A user-edited target still fails this gate.
        if sha(target) not in (expected,eligible) or sha(backup)!=expected:raise RuntimeError('Source changed or restoration backup mismatch: '+str(target))
    if sha(ROOT/'Library.blend')!=PRE_LIBRARY:raise RuntimeError('Library baseline changed; inspect independent edits before promotion')
    validation=read(PACKAGE/'reports/261006-PCG.variation.validation.json')
    reference=read(PACKAGE/'reports/261006-PCG.references-variation.validation.json')
    legacy=read(PACKAGE/'reports/261006-PCG.variation.legacy-preservation.json')
    previews=read(PACKAGE/'previews/variation/views.json')
    def recorded_hash(report):return report.get('file_sha256',report.get('source_sha256',report.get('candidate_sha256')))
    for report,expected in ((validation,new[0]),(reference,new[1]),(legacy,new[0])):
        if not report.get('passed') or recorded_hash(report)!=expected:
            raise RuntimeError('Passed validation of the exact eligible file required: '+str(recorded_hash(report)))
    if previews.get('source_sha256')!=new[0] or not previews.get('file_unchanged') or len(previews.get('views',[]))!=16:
        raise RuntimeError('Exact candidate material/gray rendering evidence required')
    changes=[]
    for source,target,before,after in zip(reviews,targets,old,new):
        if sha(target)!=after:shutil.copyfile(source,target)
        if sha(target)!=after:raise RuntimeError('Post-copy hash mismatch: '+str(target))
        changes.append(dict(review=str(source.relative_to(ROOT)),target=str(target.relative_to(ROOT)),before_sha256=before,after_sha256=after))
    for path,replacement in [(PACKAGE/'catalogs/261006-PCG.modular.catalog.json','261006-PCG.variation.catalog.json'),
                             (PACKAGE/'catalogs/261006-PCG-References.catalog.json','261006-PCG.references-active.catalog.json')]:
        data=read(path)
        if isinstance(data,dict):
            data['lifecycle']='historical fixed-prototype stage';data['active_replacement']=replacement
            path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        # Preserve older list-format catalogs for historical readers. The
        # lifecycle index classifies both formats without changing their schema.
    lifecycle=dict(active=['261006-PCG.variation.catalog.json','261006-PCG.references-active.catalog.json'],
                   historical=['261006-PCG.modular.catalog.json','261006-PCG-References.catalog.json'],
                   policy='Historical catalogs are records of excluded fixed prototypes; use active registries for current generation.')
    (PACKAGE/'catalogs/lifecycle.json').write_text(json.dumps(lifecycle,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    receipt=dict(schema=2,promoted_at_utc=datetime.now(timezone.utc).isoformat(),changes=changes,
                 restoration_backups=[str(path.relative_to(ROOT)) for path in backups],library_sha256=PRE_LIBRARY,
                 evidence=dict(variation='reports/261006-PCG.variation.validation.json',references='reports/261006-PCG.references-variation.validation.json',legacy='reports/261006-PCG.variation.legacy-preservation.json',previews='previews/variation/views.json'),
                 policy='Validated byte-identical candidate files replace synchronized originals; before-state independent copies retained; mature rules/materials preserved; no git operations.')
    (PACKAGE/'manifests/261006-PCG.variation.integration.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(promoted=True,changes=changes),ensure_ascii=False))

if __name__=='__main__':main()
