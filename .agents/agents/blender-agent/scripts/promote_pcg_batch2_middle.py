"""Promote exact audited and visually reviewed candidate bytes, host Python."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
PACKAGE=ROOT/'Data/261006-PCG'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def require(condition,message):
    if not condition:raise RuntimeError(message)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',required=True);parser.add_argument('--audit',required=True);parser.add_argument('--preview-dir',required=True)
    args=parser.parse_args()
    catalog_path=ROOT/args.catalog;build=read(catalog_path);candidate=ROOT/build['candidate'];target=ROOT/build['source'];recovery=ROOT/build['recovery']
    require(target.resolve()==(PACKAGE/'references/261011-PCG-References.blend').resolve(),'Wrong formal target')
    require(candidate.resolve().parent==(PACKAGE/'reviews').resolve(),'Wrong candidate location')
    audit_path=ROOT/args.audit;audit=read(audit_path);dest=ROOT/args.preview_dir;views=read(dest/'views.json');visual=read(dest/'visual-review.json')
    expected=build['candidate_sha256']
    require(sha(candidate)==expected,'Candidate changed')
    require(sha(target)==sha(recovery)==build['source_sha256'],'Source/recovery changed')
    require(audit['source_sha256']==expected and audit['passed'] and audit['fail_count']==0 and all(x['passed'] for x in audit['checks']),'Audit incomplete')
    image_paths=[x['file'] for x in views['views']]
    require(views['source_sha256']==expected and len(image_paths)==24 and len(set(image_paths))==24,'Wrong preview coverage')
    require(visual['source_sha256']==expected and visual['passed'] and set(visual['observed'])==set(image_paths),'Actual visual review incomplete')
    require(all(sha(ROOT/path)==visual['image_sha256'][path] for path in image_paths),'Reviewed images changed')
    snapshot_path=PACKAGE/'manifests/261011-PCG.middle-v2.source-snapshot.json';snapshot=read(snapshot_path)
    require(all(sha(ROOT/path)==digest for path,digest in snapshot['scripts'].items()),'Frozen sources changed')
    require(all(sha(ROOT/path)==digest for path,digest in build['protected_hashes'].items()),'Protected assets changed')
    # Re-check the live editor immediately before the formal mutation. This
    # helper saves same-target pending edits; any changed source stops promotion.
    preflight=subprocess.run([sys.executable,str(ROOT/'.agents/agents/blender-agent/scripts/pre_op_save.py'),str(target)],capture_output=True,text=True,encoding='utf-8')
    require(preflight.returncode==0,'Latest editor synchronization failed: '+preflight.stdout+preflight.stderr)
    latest=json.loads(preflight.stdout.strip().splitlines()[-1]);latest['at']=datetime.now(timezone.utc).isoformat()
    latest_path=PACKAGE/'manifests/261011-PCG.middle-v2.preflight-final.json';latest_path.write_text(json.dumps(latest,indent=2)+'\n',encoding='utf-8')
    require(sha(target)==sha(recovery)==build['source_sha256'],'User state changed since candidate; do not overwrite')
    require(latest['status']=='ok','Preflight rejected')
    evidence=[catalog_path,audit_path,dest/'views.json',dest/'visual-review.json',snapshot_path,latest_path]+[ROOT/path for path in image_paths]
    receipt=dict(build,formal=target.relative_to(ROOT).as_posix(),formal_sha256=expected,promoted_at=datetime.now(timezone.utc).isoformat(),
                 validation_pass_count=audit['pass_count'],observed_preview_count=len(image_paths),evidence={p.relative_to(ROOT).as_posix():sha(p) for p in evidence},
                 active_catalog='Data/261006-PCG/catalogs/261011-PCG.middle-v2.catalog.json')
    staging=target.with_name(target.name+'.middle-v2-promote.tmp')
    require(not staging.exists(),'Unexpected staging file')
    shutil.copyfile(candidate,staging);require(sha(staging)==expected,'Staged copy mismatch')
    os.replace(staging,target);require(sha(target)==expected,'Formal file mismatch')
    (PACKAGE/'manifests/261011-PCG.middle-v2.delivery.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (PACKAGE/'catalogs/261011-PCG.middle-v2.catalog.json').write_text(json.dumps(dict(receipt,status='active second-batch fixed-frame two-layer generator'),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(formal=receipt['formal'],sha256=expected,validation=audit['pass_count'],observed=len(image_paths))))


if __name__=='__main__':main()
