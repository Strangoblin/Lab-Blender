"""Read-only independent reopening of the exact promoted batch-2 .blend.

Static delivery checks only. Dynamic geometry/seed certification belongs to
the 570-check report on the identical candidate bytes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from integrate_pcg_batch2 import accepted_signature
from validate_building_pcg import interface_sockets, modifier_value, modifier_uses_attribute

PACKAGE = ROOT / 'Data/261006-PCG'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', default='Data/261006-PCG/reports/261011-PCG.nodes.formal-confirmation.json')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    receipt = read(PACKAGE / 'manifests/261011-PCG.nodes.delivery.json')
    source = Path(bpy.data.filepath).resolve()
    before = sha(source)
    checks = []

    def check(name, passed, detail=None):
        checks.append(dict(name=name, passed=bool(passed), detail=detail))

    check('background independent reopen', bpy.app.background)
    check('exact formal path', source == ROOT / receipt['formal'])
    check('formal equals tested candidate bytes', before == receipt['formal_sha256'] == receipt['candidate_sha256']
          == sha(ROOT / receipt['candidate']))
    check('independent recovery equals original', sha(ROOT / receipt['recovery']) == receipt['source_sha256'])
    for path, expected in receipt['protected_hashes'].items():
        check('protected asset ' + path, sha(ROOT / path) == expected)
    for path, expected in receipt['evidence'].items():
        check('delivery evidence ' + path, sha(ROOT / path) == expected)
    check('fixed prototype meshes/materials/parent records preserved', accepted_signature() == receipt['accepted_mesh_signature'])
    check('ten expected scenes', sorted(s.name for s in bpy.data.scenes) == sorted(receipt['scenes']) and len(bpy.data.scenes) == 10)
    check('default scene', bpy.context.scene.name == 'PCG_Batch2_Generation')
    master = bpy.data.node_groups.get(receipt['master'])
    check('native geometry-node master', master is not None and master.bl_idname == 'GeometryNodeTree' and master.is_modifier)
    if master is None:
        raise RuntimeError('Missing master; cannot inspect live samples')
    sockets = interface_sockets(master)
    check('seven basics and three seeds only', list(sockets) == receipt['inputs'] and len(sockets) == 10)
    outputs = [s.name for s in master.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT']
    check('eight geometry outputs', outputs == receipt['outputs'])
    active = read(ROOT / receipt['active_catalog'])
    for pid, recipe in active['type_map'].items():
        group = bpy.data.node_groups.get('PCG2_' + recipe)
        check('dedicated recipe ' + recipe, group is not None and group.get('pcg2_id') == int(pid))
        check('recipe reached by master ' + recipe,
              any(n.bl_idname == 'GeometryNodeGroup' and n.node_tree == group for n in master.nodes))
    live = [o for o in bpy.data.objects if 'pcg2_id' in o]
    check('thirty live objects', len(live) == 30, len(live))
    counts = {'PCG_Batch2_Live_Houses': 2, 'PCG_Batch2_Live_Apartments': 2,
              'PCG_Batch2_Live_Towers': 2, 'PCG_Batch2_Generation': 6,
              'PCG_Batch2_Seed_Comparison': 18}
    for scene_name, expected_count in counts.items():
        objects = [o for o in bpy.data.scenes[scene_name].objects if 'pcg2_id' in o]
        check(scene_name + ' object count', len(objects) == expected_count)
    for obj in live:
        mod = obj.modifiers.get('PCG Batch2')
        check(obj.name + ' native modifier', mod is not None and mod.node_group == master)
        if mod is None:
            continue
        expected_params = json.loads(obj['pcg2_parameters_json'])
        for name, expected in expected_params.items():
            value = modifier_value(mod, sockets[name])
            check(obj.name + ' ' + name, abs(value - expected) < 1e-5 and not modifier_uses_attribute(mod, sockets[name]))
    for sample in receipt['samples']:
        obj = bpy.data.objects.get(sample['object'])
        check(sample['recipe'] + ' metre sample transform', obj is not None and all(abs(x - 1) < 1e-6 for x in obj.scale))
        check(sample['recipe'] + ' saved legal defaults', obj is not None and json.loads(obj['pcg2_parameters_json']) == sample['parameters'])
    matrix = bpy.data.scenes['PCG_Batch2_Seed_Comparison']
    pairs = []
    for obj in matrix.objects:
        if 'pcg2_id' not in obj:
            continue
        values = json.loads(obj['pcg2_parameters_json'])
        pairs.append((values['Building Type'], values['Surface Seed']))
        check(obj.name + ' three displayed streams', values['Surface Seed'] == values['Structure Seed'] == values['Frame Seed'])
        check(obj.name + ' display transform labelled', 'pcg2_display_only_scale' in obj)
    check('six types times three displayed seeds', sorted(pairs) == [(i, s) for i in range(6) for s in (1, 7, 19)])
    check('read-only formal bytes unchanged', sha(source) == before)
    failures = [x for x in checks if not x['passed']]
    report = dict(source=source.relative_to(ROOT).as_posix(), source_sha256=before,
                  passed=not failures, total=len(checks), pass_count=len(checks) - len(failures),
                  fail_count=len(failures), checks=checks, failures=failures, saved_blend=False,
                  coverage='Independent formal reopen: exact bytes/evidence, preserved prototypes, scenes, node interface, all 30 modifier presets. Dynamic checks not repeated for identical bytes.')
    target = (ROOT / args.report).resolve()
    if target.parent != PACKAGE / 'reports' or target.suffix != '.json':
        raise RuntimeError('Report must be a JSON file in the package reports directory')
    if target.exists():
        raise RuntimeError('Refusing to replace previous formal confirmation')
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCG2_FORMAL__' + json.dumps(dict(total=len(checks), failures=len(failures))))
    if failures:
        raise RuntimeError('Formal static confirmation failed')


if __name__ == '__main__':
    main()
