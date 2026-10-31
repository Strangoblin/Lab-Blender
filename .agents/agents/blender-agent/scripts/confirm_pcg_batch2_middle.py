"""Independent, read-only formal-file confirmation after byte promotion."""
import hashlib
import json
from pathlib import Path
import sys

import bpy

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(Path(__file__).resolve().parent))
from integrate_pcg_batch2 import accepted_signature
from validate_pcg_batch2 import Checks
from validate_building_pcg import interface_sockets,modifier_value,audit_node_trees
import pcg_batch2_core_v2 as C


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    package=ROOT/'Data/261006-PCG';receipt=json.loads((package/'manifests/261011-PCG.middle-v2.delivery.json').read_text(encoding='utf-8'))
    source=Path(bpy.data.filepath).resolve();checks=Checks();tree=bpy.data.node_groups['PCG_Building_Batch2']
    checks.add('formal path',source==(ROOT/receipt['formal']).resolve())
    checks.add('exact audited and reviewed bytes',sha(source)==receipt['formal_sha256']==receipt['candidate_sha256'])
    checks.add('independent previous-state recovery',sha(ROOT/receipt['recovery'])==receipt['source_sha256'])
    checks.add('fixed prototypes preserved',accepted_signature()==receipt['accepted_mesh_signature'])
    checks.add('9 public inputs',list(interface_sockets(tree))==[s[0] for s in C.INPUTS])
    checks.add('default scene',bpy.context.scene.name==receipt['default_scene'])
    graph,errors=audit_node_trees(tree);checks.add('graph valid',not errors)
    for name in receipt['comparison_scenes']:checks.add('isolated comparison scene '+name,name in bpy.data.scenes)
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type=='NODES' and mod.node_group==tree:
                recorded=json.loads(obj['pcg2_parameters_json']);actual={name:modifier_value(mod,sock) for name,sock in interface_sockets(tree).items()}
                checks.add(obj.name+' saved inputs',actual==recorded)
                checks.add(obj.name+' no frame seed','Frame Seed' not in actual)
    for path,digest in receipt['protected_hashes'].items():checks.add('protected '+path,sha(ROOT/path)==digest)
    for path,digest in receipt['evidence'].items():checks.add('evidence '+path,sha(ROOT/path)==digest)
    failures=[row for row in checks.rows if not row['passed']]
    result=dict(source=source.relative_to(ROOT).as_posix(),source_sha256=sha(source),passed=not failures,total=len(checks.rows),pass_count=len(checks.rows)-len(failures),fail_count=len(failures),checks=checks.rows,failures=failures,saved_blend=False)
    (package/'reports/261011-PCG.middle-v2.formal-confirmation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__MIDDLE_V2_FORMAL__'+json.dumps(dict(checks=len(checks.rows),failures=len(failures))))
    if failures:raise RuntimeError('Formal confirmation failed')


if __name__=='__main__':main()
