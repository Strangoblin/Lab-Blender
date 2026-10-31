"""Read-only mature datablock preservation and original PCG regression checks."""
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
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report-dir',default='Data/261006-PCG/reports')
    p.add_argument('--baseline',default='Data/261006-PCG/manifests/baselines/261006-PCG.variation.legacy-baseline.json')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:raise RuntimeError('Saved-file background required')
    target=Path(bpy.data.filepath).resolve();before=hashlib.sha256(target.read_bytes()).hexdigest()
    expected=json.loads((base.ROOT/a.baseline).read_text(encoding='utf-8'))
    archived={'PCG_Regional_Lab','PCG_Regional_Comparison','PCG_Parts_Library'}
    names=json.loads(json.dumps(expected['names']));names['scenes']=['Archive_'+n if n in archived else n for n in names['scenes']]
    actual=legacy_snapshot(names);actual['names']=expected['names']
    for name in archived:
        item=actual['scenes'].pop('Archive_'+name);item['custom'].pop('pcgv_status',None);actual['scenes'][name]=item
    exact=actual==expected
    dest=(base.ROOT/a.report_dir).resolve();dest.mkdir(parents=True,exist_ok=True)
    reports=[]
    for module,scene_name,label in [(original,'PCG_Test_Lab','base'),(expansion,'PCG_Architecture_Lab','expansion')]:
        bpy.context.window.scene=bpy.data.scenes[scene_name]
        report={'errors':[],'read_only':True,'source_sha256':before}
        if label=='base':module.validate(report,target)
        else:module.validate(report,target,None)
        report['passed']=not report['errors'];report['test_cases']=sum(len(o.get('cases',[])) for o in report.get('objects',[]))
        (dest/('261006-PCG.variation.legacy-'+label+'.validation.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        reports.append(dict(label=label,passed=report['passed'],cases=report['test_cases'],errors=report['errors']))
    result=dict(source_sha256=before,mature_functional_state_unchanged=exact,allowed_changes='Only three scene names and archival status custom property',counts={k:len(v) for k,v in names.items()},regressions=reports,file_unchanged=hashlib.sha256(target.read_bytes()).hexdigest()==before)
    result['passed']=exact and result['file_unchanged'] and all(r['passed'] for r in reports)
    (dest/'261006-PCG.variation.legacy-preservation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCGV_LEGACY__'+json.dumps(result))
    if not result['passed']:raise RuntimeError('Legacy preservation/regression failed')

if __name__=='__main__':main()
