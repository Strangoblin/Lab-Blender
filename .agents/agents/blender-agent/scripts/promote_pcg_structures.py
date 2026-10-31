"""Promote exact independently verified structural-review bytes after sync.

Filesystem only. Explicit apply, package/path/hash gates, recovery and evidence.
No deletion, reference/Library mutation or git operation. Review remains saved.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file() and (p/'.agents').is_dir())
PACKAGE=ROOT/'Data/261006-PCG'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text(encoding='utf-8'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--review',required=True);p.add_argument('--recovery',required=True)
    p.add_argument('--apply',action='store_true')
    a=p.parse_args()
    if not a.apply:raise RuntimeError('Explicit apply required after synchronization and visual review')
    review=(ROOT/a.review).resolve();recovery=(ROOT/a.recovery).resolve()
    if not review.is_relative_to((PACKAGE/'reviews').resolve()) or review.suffix!='.blend':raise RuntimeError('Package review required')
    if not recovery.is_relative_to((PACKAGE/'backups').resolve()) or recovery.suffix!='.blend':raise RuntimeError('Independent package recovery required')
    target=PACKAGE/'261006-PCG.blend';old=sha(recovery);new=sha(review)
    catalog=read(PACKAGE/'catalogs/261006-PCG.structure.catalog.json')
    if catalog['input_sha256']!=old or sha(target) not in (old,new):raise RuntimeError('User state/source hash changed; never overwrite it')
    reports={name:read(PACKAGE/'reports'/file) for name,file in (
        ('structure','261006-PCG.structure.validation.json'),
        ('hosts','261006-PCG.structure.hosts-validation.json'),
        ('variation_regression','261006-PCG.structure.variation-regression.json'),
        ('legacy_regression','261006-PCG.structure.legacy-preservation.json'))}
    for name,report in reports.items():
        recorded=report.get('source_sha256',report.get('file_sha256'))
        if not report.get('passed') or recorded!=new:raise RuntimeError('Exact passed saved-file report required: '+name)
    views=read(PACKAGE/'previews/structure/views.json')
    visual=read(PACKAGE/'previews/structure/visual-review.json')
    if views.get('source_sha256')!=new or not views.get('file_unchanged') or len(views['views'])!=14:
        raise RuntimeError('All six material/gray matrices and overview required')
    if visual.get('source_sha256')!=new or not visual.get('passed'):
        raise RuntimeError('Actual visual observation of exact saved review required')
    for view in views['views']:
        if not (ROOT/view['file']).is_file():raise RuntimeError('Missing preview '+view['file'])
    guarded={name:sha(path) for name,path in (
        ('Library',ROOT/'Library.blend'),('References',PACKAGE/'references/261006-PCG-References.blend'))}
    if sha(target)!=new:
        pending=PACKAGE/'261006-PCG.structure-promotion.tmp'
        if pending.exists():raise RuntimeError('Unexpected pending promotion file; inspect before replacing')
        shutil.copyfile(review,pending)
        if sha(pending)!=new:raise RuntimeError('Copied candidate hash mismatch')
        pending.replace(target)
    if sha(target)!=new:raise RuntimeError('Promoted bytes mismatch')
    lifecycle=read(PACKAGE/'catalogs/lifecycle.json')
    lifecycle['active']=list(dict.fromkeys(['261006-PCG.structure.catalog.json']+lifecycle['active']))
    lifecycle['policy']='Structure grammar is the current generation revision; accepted surface-only and original reference catalogues remain available.'
    (PACKAGE/'catalogs/lifecycle.json').write_text(json.dumps(lifecycle,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    receipt=dict(schema=1,promoted_at_utc=datetime.now(timezone.utc).isoformat(),
        review=str(review.relative_to(ROOT)),target=str(target.relative_to(ROOT)),
        before_sha256=old,after_sha256=new,recovery=str(recovery.relative_to(ROOT)),
        protected_assets_sha256=guarded,
        evidence=dict(structure='reports/261006-PCG.structure.validation.json',
                      hosts='reports/261006-PCG.structure.hosts-validation.json',
                      variation_regression='reports/261006-PCG.structure.variation-regression.json',
                      legacy_regression='reports/261006-PCG.structure.legacy-preservation.json',
                      previews='previews/structure/views.json',visual='previews/structure/visual-review.json'),
        policy='Byte-identical validated candidate promoted to synchronized entry; all accepted old datablocks preserved; independent recovery retained.')
    (PACKAGE/'manifests/261006-PCG.structure.integration.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(promoted=True,target=str(target),sha256=new),ensure_ascii=False))

if __name__=='__main__':main()
