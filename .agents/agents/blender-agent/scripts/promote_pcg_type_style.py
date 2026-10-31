"""Promote exact classified-PCG candidate bytes after dynamic and visual review."""
import argparse
from datetime import datetime,timezone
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
    args=parser.parse_args();catalog_path=ROOT/args.catalog;catalog=read(catalog_path)
    candidate=ROOT/catalog['candidate'];target=ROOT/catalog['source'];recovery=ROOT/catalog['recovery'];digest=catalog['candidate_sha256']
    require(target.resolve()==(PACKAGE/'261006-PCG.blend').resolve(),'Wrong formal target')
    require(candidate.parent.resolve()==(PACKAGE/'reviews').resolve(),'Wrong review location')
    require(sha(candidate)==digest,'Audited candidate changed')
    require(sha(target)==sha(recovery)==catalog['source_sha256'],'Synchronized source/recovery changed')
    audit_path=ROOT/args.audit;audit=read(audit_path)
    require(audit['source_sha256']==digest and audit['passed'] and audit['fail_count']==0 and all(c['passed'] for c in audit['checks']),'Incomplete exact-candidate validation')
    preview=ROOT/args.preview_dir;views=read(preview/'views.json');visual=read(preview/'visual-review.json')
    paths=[v['file'] for v in views['views']]
    require(views['source_sha256']==visual['source_sha256']==digest and len(paths)==len(set(paths))==8,'Incorrect preview coverage')
    require(visual['passed'] and set(visual['observed'])==set(paths),'Actual eight-image observation required')
    require(all(sha(ROOT/path)==visual['image_sha256'][path] for path in paths),'Reviewed image changed')
    snapshot_path=PACKAGE/'manifests/261006-PCG.type-style.source-snapshot.json';snapshot=read(snapshot_path)
    require(all(sha(ROOT/path)==value for path,value in snapshot['scripts'].items()),'Frozen implementation changed')
    require(all(sha(ROOT/path)==value for path,value in catalog['protected_hashes'].items()),'Protected reference/library changed')
    preflight=subprocess.run([sys.executable,str(ROOT/'.agents/agents/blender-agent/scripts/pre_op_save.py'),str(target)],capture_output=True,text=True,encoding='utf-8')
    require(preflight.returncode==0,'Latest state synchronization failed: '+preflight.stdout+preflight.stderr)
    latest=json.loads(preflight.stdout.strip().splitlines()[-1]);require(latest['status']=='ok','State preflight rejected')
    require(sha(target)==sha(recovery)==catalog['source_sha256'],'User state changed; do not overwrite')
    latest['at']=datetime.now(timezone.utc).isoformat()
    latest_path=PACKAGE/'manifests/261006-PCG.type-style.preflight-final.json';latest_path.write_text(json.dumps(latest,indent=2)+'\n',encoding='utf-8')
    evidence=[catalog_path,audit_path,preview/'views.json',preview/'visual-review.json',snapshot_path,latest_path]+[ROOT/p for p in paths]
    receipt=dict(catalog,formal=target.relative_to(ROOT).as_posix(),formal_sha256=digest,promoted_at=datetime.now(timezone.utc).isoformat(),
                 validation_pass_count=audit['pass_count'],observed_preview_count=len(paths),evidence={p.relative_to(ROOT).as_posix():sha(p) for p in evidence})
    staging=target.with_name(target.name+'.type-style-promote.tmp');require(not staging.exists(),'Unexpected staging file')
    shutil.copyfile(candidate,staging);require(sha(staging)==digest,'Staging byte mismatch')
    os.replace(staging,target);require(sha(target)==digest,'Formal byte mismatch')
    (PACKAGE/'manifests/261006-PCG.type-style.delivery.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (PACKAGE/'catalogs/261006-PCG.type-style.catalog.json').write_text(json.dumps(dict(receipt,status='active classified two-layer generator'),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(formal=receipt['formal'],sha256=digest,validation=audit['pass_count'],observed=len(paths))))


if __name__=='__main__':main()
