"""Independently reopen exact promoted bytes; read-only final-state confirmation."""
import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import pcg_type_style as C
from compact_pcg_parameters import preservation_signature,tree_signature
from validate_building_pcg import audit_node_trees,interface_sockets


def main():
    receipt=C.read(C.PACKAGE/'manifests/261006-PCG.type-style.delivery.json');source=Path(bpy.data.filepath).resolve();checks=[]
    def check(name,ok):checks.append(dict(name=name,passed=bool(ok)))
    check('formal target',source==C.ROOT/receipt['formal'])
    check('exact audited and observed bytes',C.sha(source)==receipt['formal_sha256']==receipt['candidate_sha256'])
    check('independent prior-state recovery',C.sha(C.ROOT/receipt['recovery'])==receipt['source_sha256'])
    tree=bpy.data.node_groups[C.MASTER]
    check('eleven public inputs',tuple(interface_sockets(tree))==C.INPUT_NAMES)
    outputs=[s for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='OUTPUT']
    check('eight geometry outputs',tuple(s.name for s in outputs)==C.OUTPUTS and all(s.socket_type=='NodeSocketGeometry' for s in outputs))
    check('default classified overview',bpy.context.scene.name==receipt['default_scene'])
    active=bpy.context.view_layer.objects.active
    check('default native sample selected',active is not None and active.name==receipt['ui_active_sample'] and active.select_get())
    views=0
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                views+=1;space=area.spaces.active;region=space.region_3d
                check(screen.name+' overview framing',region.view_perspective=='ORTHO' and space.shading.type=='MATERIAL'
                      and math.isclose(region.view_distance,receipt['ui_view_distance'],rel_tol=1e-6)
                      and all(math.isclose(a,b,abs_tol=1e-4) for a,b in zip(region.view_location,receipt['ui_overview_center'])))
    check('saved overview viewport available',views>0)
    graph,errors=audit_node_trees(tree);check('valid native graph',not errors)
    check('original assets preserved',preservation_signature(receipt['preserved_names'])==receipt['preservation_signature'])
    check('imported templates and engines preserved',preservation_signature(receipt['imported_preserved_names'])==receipt['imported_preservation_signature'])
    for name,digest in receipt['engine_signatures'].items():check('engine '+name,tree_signature(bpy.data.node_groups[name])==digest)
    objects=0
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type=='NODES' and mod.node_group==tree:
                objects+=1
                check(obj.name+' actual saved classification and dimensions',C.values(mod)==json.loads(obj['pcg_catalog_parameters_json']))
    check('all 72 live objects',objects==receipt['live_count']==72)
    for name in receipt['comparison_scenes']:check('isolated seed comparison '+name,name in bpy.data.scenes)
    for path,digest in receipt['protected_hashes'].items():check('protected '+path,C.sha(C.ROOT/path)==digest)
    for path,digest in receipt['evidence'].items():check('evidence '+path,C.sha(C.ROOT/path)==digest)
    failures=[c for c in checks if not c['passed']]
    result=dict(source=source.relative_to(C.ROOT).as_posix(),source_sha256=C.sha(source),passed=not failures,total=len(checks),pass_count=len(checks)-len(failures),fail_count=len(failures),checks=checks,failures=failures,saved_blend=False)
    (C.PACKAGE/'reports/261006-PCG.type-style.formal-confirmation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__TYPE_STYLE_FORMAL__'+json.dumps(dict(checks=len(checks),failures=len(failures))))
    if failures:raise RuntimeError('Formal confirmation failed')


if __name__=='__main__':main()
