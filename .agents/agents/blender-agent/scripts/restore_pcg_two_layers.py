"""Wrap the accepted pre-frame PCG baseline with nine everyday controls.

Background only. Loads the immutable 60a4 baseline, preserves its advanced
rules and comparison fixtures, and writes only a fresh review plus evidence.
Current user state is independently recovered by the host before this runs.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys

import bpy

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as B
import pcg_structure_core as C
from compact_pcg_parameters import geometry_signature, tree_signature
from validate_building_pcg import interface_sockets, modifier_value, set_modifier_value, refresh
from validate_pcg_structures import Router, read_mesh, point_records
from validate_pcg_variation import _hash

PACKAGE = ROOT / 'Data/261006-PCG'
BASELINE_SHA = '60a4a8cdcd09b30112ec3cda5b0d6e0f2599c814ab6af6329a242429181414cc'
MASTER = 'PCG_Building_TwoLayers'
MAPPING = {'Building Type': 'Profile', 'Width': 'Width', 'Depth': 'Depth',
           'Floors': 'Floors', 'Floor Height': 'Floor Height',
           'Roof Height': 'Roof Height', 'Units': 'Units',
           'Surface Seed': 'Seed', 'Structure Seed': 'Structure Seed'}
HIDDEN = {'Details': True, 'Wing': True, 'Variation': True,
          'Structure Variation': True, 'Roof Mode': 0, 'Bay Mode': 0,
          'Balcony Mode': 0, 'Wing Mode': 1, 'Gables Mode': 0,
          'Eaves Mode': 0, 'Setback Mode': 0, 'Mechanical Mode': 0,
          'Density Mode': 0}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def comparison_snapshot():
    scene = bpy.data.scenes['PCG_Structure_Comparison']
    records = []
    for obj in sorted(scene.objects, key=lambda x: x.name):
        mods = []
        for mod in obj.modifiers:
            if mod.type == 'NODES' and mod.node_group:
                mods.append(dict(name=mod.name, group=mod.node_group.name,
                                 parameters={n: modifier_value(mod, s) for n, s in interface_sockets(mod.node_group).items()}))
        if mods:
            records.append(dict(object=obj.name, modifiers=mods, location=list(obj.location),
                                rotation=list(obj.rotation_euler), scale=list(obj.scale)))
    return records


def capture(obj, mod, router, params):
    result = {}
    for output in C.OUTPUTS:
        with router.use(obj, mod, output, params):
            data = geometry_signature(obj, refresh(obj))
            if output in ('Hosts', 'Resolved State'):
                mesh = read_mesh(obj)
                try:
                    data['point_record_sha256'] = _hash(point_records(mesh))
                finally:
                    bpy.data.meshes.remove(mesh)
            result[output] = data
    return result


def main():
    source = Path(bpy.data.filepath).resolve()
    target = PACKAGE / 'reviews/261006-PCG-two-layers-r1.blend'
    receipt = PACKAGE / 'manifests/261006-PCG.two-layers.build.json'
    preflight_path = PACKAGE / 'manifests/261006-PCG.two-layers.preflight.json'
    preflight = json.loads(preflight_path.read_text(encoding='utf-8'))
    if (not bpy.app.background or sha(source) != BASELINE_SHA or target.exists()
            or receipt.exists() or MASTER in bpy.data.node_groups
            or preflight['status'] != 'ok'):
        raise RuntimeError('Fresh review, exact pre-frame baseline and verified target isolation required')
    formal = ROOT / preflight['target']
    recovery = ROOT / preflight['recovery']
    if sha(formal) != sha(recovery) or sha(formal) != preflight['target_sha256']:
        raise RuntimeError('Current target and independent recovery changed')
    protected = preflight['protected_hashes']
    if any(sha(ROOT / p) != h for p, h in protected.items()):
        raise RuntimeError('Protected asset changed')
    if any('PCG_Building_Frames' in g.name for g in bpy.data.node_groups):
        raise RuntimeError('Historical baseline unexpectedly contains frame generation')
    engine = bpy.data.node_groups['PCG_Building_Structures']
    engine_signature = tree_signature(engine)
    comparison = comparison_snapshot()
    if len(comparison) != 54:
        raise RuntimeError('Expected 54 preserved structural fixtures')
    scene = bpy.data.scenes['PCG_Structure_Lab']
    bpy.context.window.scene = scene
    samples = sorted([o for o in scene.objects if o.modifiers.get('PCG Structures')], key=lambda o: o.name)
    if len(samples) != 6:
        raise RuntimeError('Expected six metre-scale samples')
    before = {}
    router = Router(engine)
    try:
        for obj in samples:
            mod = obj.modifiers['PCG Structures']
            params = {n: modifier_value(mod, s) for n, s in interface_sockets(engine).items()}
            before[obj.name] = dict(parameters={public: params[private] for public, private in MAPPING.items()},
                                    advanced_parameters=params, outputs=capture(obj, mod, router, params))
    finally:
        router.close()
    source_sockets = interface_sockets(engine)
    specs = []
    for public, private in MAPPING.items():
        s = source_sockets[private]
        kind = 'Int' if s.socket_type == 'NodeSocketInt' else 'Float'
        specs.append((public, kind, s.default_value, s.min_value, s.max_value))
    g = B.Graph(MASTER, specs, [(o, 'Geometry') for o in C.OUTPUTS])
    basics = g.tree.interface.new_panel(name='Basic Parameters')
    seeds = g.tree.interface.new_panel(name='Random Seeds')
    for s in interface_sockets(g.tree).values():
        g.tree.interface.move_to_parent(s, seeds if s.name.endswith('Seed') else basics, 100)
        s.force_non_field = True
    rules = g.node('GeometryNodeGroup', 'Accepted surface and structural rules', node_tree=engine)
    for public, private in MAPPING.items():
        g.put(rules, private, g.inp.outputs[public])
    for private, value in HIDDEN.items():
        g.put(rules, private, value)
        rules.inputs[private].hide = True
    g.finish({o: rules.outputs[o] for o in C.OUTPUTS})
    tree = g.tree
    tree.is_modifier = True
    tree['pcg_two_layer_public_mapping_json'] = json.dumps(MAPPING)
    tree['pcg_two_layer_hidden_defaults_json'] = json.dumps(HIDDEN)
    tree['pcg_two_layer_baseline_sha256'] = BASELINE_SHA
    tree['pcg_two_layer_policy'] = 'Accepted pre-frame typologies; surface and structure seeds only; no frame randomness'
    records = []
    router = Router(tree)
    try:
        for obj in samples:
            mod = obj.modifiers['PCG Structures']
            mod.node_group = tree
            for name, value in before[obj.name]['parameters'].items():
                set_modifier_value(mod, interface_sockets(tree)[name], value)
            refresh(obj)
            outputs = capture(obj, mod, router, before[obj.name]['parameters'])
            if outputs != before[obj.name]['outputs']:
                raise RuntimeError('Wrapper changed accepted outputs: ' + obj.name)
            obj['pcg_two_layer_parameters_json'] = json.dumps(before[obj.name]['parameters'])
            obj['pcg_two_layer_scope'] = 'Native metre-scale sample; two independent seed layers'
            records.append(dict(object=obj.name, parameters=before[obj.name]['parameters'],
                                baseline_geometry=before[obj.name]['outputs']['Geometry'],
                                baseline_outputs=before[obj.name]['outputs']))
    finally:
        router.close()
    if tree_signature(engine) != engine_signature or comparison_snapshot() != comparison:
        raise RuntimeError('Accepted engine or historical comparison changed')
    text = bpy.data.texts.new('README_PCG_TwoLayers.txt')
    text.write('两层随机观察版\n\n从PCG_Structure_Lab复制六个米制样例，修改PCG Structures修改器。\n'
               '主组PCG_Building_TwoLayers：七基本参数+Surface Seed/Structure Seed，共9输入8输出。\n'
               'Width/Depth是历史主域尺寸，檐和后翼可越界；类型切换不自动更换尺寸。\n'
               'Surface Seed改变兼容部件及配色；Structure Seed改变本类型支持的屋面、凸窗、侧翼、阳台、退台等。\n'
               '不包含框架随机。原高级结构规则和54个对照保留，所有运行时求值均为原生GN。\n')
    bpy.context.window.scene = scene
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False)
    if sha(formal) != preflight['target_sha256'] or any(sha(ROOT / p) != h for p, h in protected.items()):
        raise RuntimeError('Protected disk state changed')
    record = dict(source=source.relative_to(ROOT).as_posix(), baseline_sha256=BASELINE_SHA,
                  target=preflight['target'], before_sha256=preflight['target_sha256'],
                  recovery=preflight['recovery'], candidate=target.relative_to(ROOT).as_posix(),
                  candidate_sha256=sha(target), master=MASTER, engine=engine.name,
                  engine_tree_signature=engine_signature, inputs=list(MAPPING), outputs=list(C.OUTPUTS),
                  public_mapping=MAPPING, hidden_defaults=HIDDEN, samples=records,
                  comparison=dict(scene='PCG_Structure_Comparison', count=54, snapshot=comparison,
                                  snapshot_sha256=json_hash(comparison)),
                  protected_hashes=protected, scenes=sorted(s.name for s in bpy.data.scenes),
                  wrapper_all_outputs_equivalent=True)
    receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCG_TWO_LAYERS_BUILD__' + json.dumps(dict(candidate=record['candidate'], sha256=record['candidate_sha256'], samples=6)))


if __name__ == '__main__':
    main()
