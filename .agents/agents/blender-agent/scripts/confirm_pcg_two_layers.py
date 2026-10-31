"""Read-only formal reopen of the restored, reviewed two-layer PCG file."""
import hashlib
import json
from pathlib import Path
import sys

import bpy

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compact_pcg_parameters import tree_signature
from restore_pcg_two_layers import comparison_snapshot, json_hash
from validate_building_pcg import interface_sockets, modifier_value

PACKAGE = ROOT / 'Data/261006-PCG'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    receipt = json.loads((PACKAGE / 'manifests/261006-PCG.two-layers.delivery.json').read_text(encoding='utf-8'))
    source = Path(bpy.data.filepath).resolve()
    before = sha(source)
    tests = []

    def check(name, value):
        tests.append(dict(name=name, passed=bool(value)))

    check('formal target path', source == ROOT / receipt['target'])
    check('independent background reopen', bpy.app.background)
    check('exact tested candidate bytes', before == receipt['candidate_sha256'] == sha(ROOT / receipt['candidate']))
    check('current state recovery', sha(ROOT / receipt['recovery']) == receipt['before_sha256'])
    check('pre-frame historical source', sha(ROOT / receipt['source']) == receipt['baseline_sha256'])
    for path, expected in receipt['protected_hashes'].items():
        check('protected asset ' + path, sha(ROOT / path) == expected)
    for path, expected in receipt['evidence'].items():
        check('delivery evidence ' + path, sha(ROOT / path) == expected)
    tree = bpy.data.node_groups[receipt['master']]
    inputs = interface_sockets(tree)
    outputs = [s.name for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT']
    check('seven basic plus two seed inputs', list(inputs) == receipt['inputs'] and len(inputs) == 9)
    check('eight semantic outputs', outputs == receipt['outputs'])
    check('frame generation absent', not any('Frame Seed' in interface_sockets(t)
          for t in bpy.data.node_groups if t.bl_idname == 'GeometryNodeTree')
          and not any(t.name.startswith('PCG_Building_Frames') for t in bpy.data.node_groups))
    check('accepted engine unchanged', tree_signature(bpy.data.node_groups[receipt['engine']]) == receipt['engine_tree_signature'])
    check('historical scenes preserved', sorted(s.name for s in bpy.data.scenes) == receipt['scenes'])
    check('default two-layer scene', bpy.context.scene.name == 'PCG_Structure_Lab')
    matrix = comparison_snapshot()
    check('54 historical matrix fixtures unchanged', len(matrix) == 54
          and json_hash(matrix) == receipt['comparison']['snapshot_sha256'])
    for sample in receipt['samples']:
        obj = bpy.data.objects[sample['object']]
        mod = obj.modifiers['PCG Structures']
        check(sample['object'] + ' public wrapper', mod.node_group == tree)
        for name, expected in sample['parameters'].items():
            check(sample['object'] + ' ' + name, abs(modifier_value(mod, inputs[name]) - expected) < 1e-6)
        check(sample['object'] + ' metre-scale transform', all(abs(x - 1) < 1e-6 for x in obj.scale))
    check('read-only bytes unchanged', sha(source) == before)
    report = dict(source=source.relative_to(ROOT).as_posix(), source_sha256=before,
                  passed=all(t['passed'] for t in tests), total_checks=len(tests),
                  passed_checks=sum(t['passed'] for t in tests), tests=tests,
                  failures=[t for t in tests if not t['passed']], saved_blend=False,
                  scope='Static independent formal confirmation; identical candidate already underwent dynamic geometry and seed checks.')
    dest = PACKAGE / 'reports/261006-PCG.two-layers.formal-confirmation.json'
    if dest.exists():
        raise RuntimeError('Refusing to replace prior formal evidence')
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCG_TWO_LAYER_FORMAL__' + json.dumps(dict(passed=report['passed'], checks=len(tests))))
    if not report['passed']:
        raise RuntimeError('Formal restored PCG confirmation failed')


if __name__ == '__main__':
    main()
