"""Read-only exact accepted state preservation plus original PCG regressions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as base
from integrate_modular_pcg import legacy_snapshot
import validate_building_pcg as original
import validate_building_expansion as expansion


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',default='Data/261006-PCG/reports/261006-PCG.structure.legacy-preservation.json')
    p.add_argument('--baseline',default='Data/261006-PCG/manifests/baselines/261006-PCG.structure.legacy-baseline.json',
                   help='Exact accepted functional snapshot for the revision under review.')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    target=Path(bpy.data.filepath);before=hashlib.sha256(target.read_bytes()).hexdigest()
    baseline=json.loads((base.ROOT/a.baseline).read_text(encoding='utf-8'))
    exact=legacy_snapshot(baseline['names'])==baseline
    records=[]
    for module,scene,label in ((original,'PCG_Test_Lab','base'),(expansion,'PCG_Architecture_Lab','expansion')):
        bpy.context.window.scene=bpy.data.scenes[scene]
        r=dict(errors=[],read_only=True,source_sha256=before)
        if label=='base':module.validate(r,target)
        else:module.validate(r,target,None)
        records.append(dict(label=label,passed=not r['errors'],cases=sum(len(o.get('cases',[])) for o in r.get('objects',[])),errors=r['errors']))
    unchanged=before==hashlib.sha256(target.read_bytes()).hexdigest()
    report=dict(source_sha256=before,passed=exact and unchanged and all(r['passed'] for r in records),
        mature_functional_state_unchanged=exact,file_unchanged=unchanged,
        counts={k:len(v) for k,v in baseline['names'].items()},regressions=records,
        baseline=a.baseline,read_only=True,
        policy='No accepted scene, object, group, source mesh, material or parameter changed. Revision only adds local assets.')
    dest=(base.ROOT/a.report).resolve();dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCGS_LEGACY__'+json.dumps(report))
    if not report['passed']:raise RuntimeError('Exact old state or regression failed')

if __name__=='__main__':main()
