"""Wrap the accepted frame rules with seven basic inputs and three seeds.

Run in a synchronized saved-file background process, writing a NEW review only.
The rule graph and all historical generators stay intact. Display fixtures keep
their internal locks; everyday Lab objects use the automatic rule policy.
"""
import argparse
from array import array
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_frame_core as core
from integrate_modular_pcg import legacy_snapshot
from validate_architecture_references import _node_tree_snapshot, signature_hash
from validate_building_pcg import interface_sockets, modifier_value, modifier_uses_attribute

MASTER = 'PCG_Building_Frames'
ENGINE = 'PCG_Building_Frames_Internal'
ARCHIVE = 'Archive_PCG_Building_Frames_Advanced'
BASIC = ('Building Type', 'Footprint Width', 'Footprint Depth', 'Floors',
         'Floor Height', 'Roof Height', 'Units')
PUBLIC_MAPPING = {name: name for name in BASIC} | {
    'Surface Seed': 'Seed', 'Structure Seed': 'Structure Seed', 'Frame Seed': 'Frame Seed'}
HIDDEN_DEFAULTS = {s[0]: s[2] for s in core.INPUTS if s[0] not in PUBLIC_MAPPING.values()}
HIDDEN_DEFAULTS.update({'Frame Variation': True, 'Structure Variation': True,
                        'Variation': True, 'Details': True})
FRAME_SCENES = {'PCG_Frame_Lab', 'PCG_Frame_Comparison', 'PCG_Frame_Cluster'}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def tree_signature(tree):
    record = _node_tree_snapshot(tree)
    record.pop('name', None)
    return signature_hash(record)


def preservation_signature(names):
    """Hash each protected datablock separately to bound snapshot memory."""
    signatures = {}
    for category, datablocks in names.items():
        signatures[category] = {}
        for name in datablocks:
            selected = {key: [] for key in names}
            selected[category] = [name]
            signatures[category][name] = signature_hash(legacy_snapshot(selected))
    return signature_hash(signatures)


def geometry_signature(obj, depsgraph):
    """Exact local mesh topology/coordinates/material fingerprint, no attributes.

    Named diagnostic attributes intentionally record requested locks/seeds, so
    they are verified separately instead of affecting visual geometry equality.
    """
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        digest = hashlib.sha256()
        counts = (len(mesh.vertices), len(mesh.edges), len(mesh.polygons))
        digest.update(json.dumps(counts).encode('ascii'))
        for collection, field, count, kind in (
                (mesh.vertices, 'co', counts[0] * 3, 'f'),
                (mesh.edges, 'vertices', counts[1] * 2, 'i'),
                (mesh.polygons, 'loop_start', counts[2], 'i'),
                (mesh.polygons, 'loop_total', counts[2], 'i'),
                (mesh.loops, 'vertex_index', len(mesh.loops), 'i'),
                (mesh.polygons, 'material_index', counts[2], 'i'),
                (mesh.polygons, 'use_smooth', counts[2], 'b')):
            values = array(kind, [0]) * count
            if count:
                collection.foreach_get(field, values)
            digest.update(values.tobytes())
        digest.update(json.dumps([m.name if m else None for m in mesh.materials],
                                 ensure_ascii=False).encode('utf-8'))
        return dict(vertices=counts[0], edges=counts[1], faces=counts[2],
                    geometry_sha256=digest.hexdigest())
    finally:
        evaluated.to_mesh_clear()


def set_parameters(obj, modifier, values):
    sockets = interface_sockets(modifier.node_group)
    for name, value in values.items():
        base.set_modifier_input(modifier, sockets[name].identifier, value)
    obj.update_tag()
    bpy.context.view_layer.update()


def wrapper(engine, name, settings, policy):
    specs = {s[0]: s for s in core.INPUTS}
    public_specs = [(public, *specs[private][1:]) for public, private in PUBLIC_MAPPING.items()]
    graph = base.Graph(name, public_specs, [(key, 'Geometry') for key in core.OUTPUTS])
    tree = graph.tree
    if tree.name != name:
        raise RuntimeError('Unexpected wrapper name conflict: ' + name)
    basic_panel = tree.interface.new_panel(name='Basic Parameters', default_closed=False)
    seed_panel = tree.interface.new_panel(name='Random Seeds', default_closed=False)
    for socket in interface_sockets(tree).values():
        tree.interface.move_to_parent(socket, basic_panel if socket.name in BASIC else seed_panel, 100)
        # These controls are constants per building, never named-attribute fields.
        socket.force_non_field = True
        if socket.name.endswith('Seed'):
            socket.description = {'Surface Seed': '表层随机种：兼容部件与配色。',
                                  'Structure Seed': '中层随机种：兼容屋面、凸窗、阳台、设备与密度。',
                                  'Frame Seed': '底层随机种：合法框架组成、翼部厚度、镜像和主次高度。'}[socket.name]
    rules = graph.node('GeometryNodeGroup', 'Internal Rules', node_tree=engine)
    rules.location = (0, 0)
    rules.width = 260
    inverse = {private: public for public, private in PUBLIC_MAPPING.items()}
    for private in (s[0] for s in core.INPUTS):
        if private in inverse:
            graph.put(rules, private, graph.inp.outputs[inverse[private]])
        else:
            graph.put(rules, private, settings[private])
            rules.inputs[private].hide = True
    graph.out.location = (400, 0)
    graph.finish({key: rules.outputs[key] for key in core.OUTPUTS})
    tree.is_modifier = policy == 'auto'
    tree['pcgf_compact_schema'] = 1
    tree['pcgf_compact_policy'] = policy
    tree['pcgf_hidden_settings_json'] = json.dumps(settings, sort_keys=True)
    tree['pcgf_engine_group'] = engine.name
    tree['pcgf_public_mapping_json'] = json.dumps(PUBLIC_MAPPING)
    # Maintain typology/schema discovery without exposing advanced sockets.
    for key in ('pcgf_schema_version', 'pcgf_stage', 'pcgf_type_map_json',
                'pcgf_frame_map_json', 'pcgf_error_codes_json'):
        if key in engine:
            tree[key] = engine[key]
    return tree


def build(output, receipt_path, recovery):
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Synchronized saved-file background operation required')
    source = Path(bpy.data.filepath).resolve()
    package = base.PCG_ROOT.resolve()
    output, receipt_path, recovery = map(lambda p: Path(p).resolve(), (output, receipt_path, recovery))
    if (output.parent != package / 'reviews' or output.exists() or output.suffix != '.blend'
            or receipt_path.parent != package / 'manifests' or receipt_path.exists()
            or recovery.parent != package / 'backups' or not recovery.is_file()):
        raise RuntimeError('New package review/manifest and existing independent recovery required')
    source_sha = sha(source)
    if sha(recovery) != source_sha:
        raise RuntimeError('Recovery does not match synchronized user state')
    original = bpy.data.node_groups[MASTER]
    for reserved in (ENGINE, ARCHIVE):
        if bpy.data.node_groups.get(reserved):
            raise RuntimeError('Reserved group already exists: ' + reserved)
    sockets = interface_sockets(original)
    if set(sockets) != {s[0] for s in core.INPUTS}:
        raise RuntimeError('Unexpected accepted frame interface')
    group_users = [(t.name, n.name) for t in bpy.data.node_groups for n in t.nodes
                   if n.type == 'GROUP' and n.node_tree == original]
    targets = []
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type != 'NODES' or mod.node_group != original:
                continue
            if obj.animation_data or original.animation_data:
                raise RuntimeError('Animated target needs explicit socket path migration: ' + obj.name)
            if any(modifier_uses_attribute(mod, s) for s in sockets.values()):
                raise RuntimeError('Attribute driven input needs explicit migration: ' + obj.name)
            scenes = sorted(s.name for s in obj.users_scene)
            if not set(scenes).issubset(FRAME_SCENES):
                raise RuntimeError('Unexpected advanced modifier caller: ' + obj.name)
            policy = 'fixture' if obj.name.startswith(('PCGF_Matrix_', 'PCGF_Cluster_')) else 'auto'
            parameters = {name: modifier_value(mod, socket) for name, socket in sockets.items()}
            targets.append((obj, mod, scenes, policy, parameters))
    names = {'scenes': [s.name for s in bpy.data.scenes if s.name not in FRAME_SCENES],
             'objects': [o.name for o in bpy.data.objects if o not in {t[0] for t in targets}],
             'groups': [g.name for g in bpy.data.node_groups if g != original],
             'materials': [m.name for m in bpy.data.materials]}
    print('__PCG_COMPACT_PROGRESS__ protected datablock baseline', flush=True)
    preservation_before = preservation_signature(names)
    rule_before = tree_signature(original)
    original_scene = bpy.context.window.scene
    evaluation_scene = bpy.data.scenes.new('__PCG_COMPACT_BUILD_EVAL')
    bpy.context.window.scene = evaluation_scene
    def evaluate_one(obj):
        evaluation_scene.collection.objects.link(obj)
        try:
            obj.update_tag()
            bpy.context.view_layer.update()
            return geometry_signature(obj, bpy.context.evaluated_depsgraph_get())
        finally:
            evaluation_scene.collection.objects.unlink(obj)
    migrations = []
    print('__PCG_COMPACT_PROGRESS__ fixture geometry baseline', flush=True)
    # Baseline all fixture geometry before touching any accepted group/modifier.
    for obj, mod, scenes, policy, parameters in targets:
        migrations.append(dict(object=obj.name, modifier=mod.name, scenes=scenes, policy=policy,
                               parameters_before=parameters,
                               geometry_before=evaluate_one(obj)))
        print('__PCG_COMPACT_BASELINE__ ' + obj.name, flush=True)
    engine = original.copy()
    engine.name = ENGINE
    if engine.name != ENGINE:
        raise RuntimeError('Internal rule group rename failed')
    engine.is_modifier = False
    engine.use_fake_user = True
    original.name = ARCHIVE
    original.is_modifier = False
    original.use_fake_user = True
    if original.name != ARCHIVE or tree_signature(engine) != rule_before or tree_signature(original) != rule_before:
        raise RuntimeError('Accepted rule graph changed during copy')
    public = wrapper(engine, MASTER, HIDDEN_DEFAULTS, 'auto')
    fixtures = {}
    for (obj, mod, scenes, policy, parameters), record in zip(targets, migrations):
        hidden = HIDDEN_DEFAULTS.copy() if policy == 'auto' else {
            name: parameters[name] for name in HIDDEN_DEFAULTS}
        if policy == 'auto':
            tree = public
        else:
            key = json.dumps(hidden, sort_keys=True, separators=(',', ':'))
            if key not in fixtures:
                fixtures[key] = wrapper(engine, 'PCGF_CompactFixture_' + hashlib.sha256(key.encode()).hexdigest()[:12],
                                        hidden, 'fixture')
            tree = fixtures[key]
        public_parameters = {public_name: parameters[private_name]
                             for public_name, private_name in PUBLIC_MAPPING.items()}
        mod.node_group = tree
        set_parameters(obj, mod, public_parameters)
        record.update(wrapper=tree.name, public_parameters=public_parameters,
                      parameters_after={**{private: public_parameters[p] for p, private in PUBLIC_MAPPING.items()},
                                        **hidden},
                      geometry_after=evaluate_one(obj))
        if policy == 'fixture' and record['geometry_before'] != record['geometry_after']:
            raise RuntimeError('Fixture visual geometry changed: ' + obj.name)
        if not record['geometry_after']['faces']:
            raise RuntimeError('Compact sample generated empty geometry: ' + obj.name)
        obj['pcgf_parameters_before_compact_json'] = json.dumps(parameters)
        obj['pcgf_public_parameters_json'] = json.dumps(public_parameters)
        obj['pcgf_parameters_json'] = json.dumps(record['parameters_after'])
        obj['pcgf_compact_policy'] = policy
    print('__PCG_COMPACT_PROGRESS__ protected datablock comparison', flush=True)
    if preservation_signature(names) != preservation_before:
        raise RuntimeError('Unrelated existing datablocks changed')
    readme = bpy.data.texts.new('PCG_COMPACT_README')
    readme.write('参数内敛 — 2026-10-11\nPCG_Frame_Lab 为日常自动入口；PCG_Building_Frames。\n'
                 '基础：Building Type、Footprint Width/Depth、Floors、Floor Height、Roof Height、Units。\n'
                 'Surface Seed 表层部件/配色；Structure Seed 中层兼容结构；Frame Seed 底层框架组成。\n'
                 '所有随机开关内部开启，模式/比例锁内部自动，细节内部开启；方向使用对象变换。\n'
                 'PCG_Frame_Comparison / PCG_Frame_Cluster 是内部冻结锁的参考对照，使用相同10输入外壳。\n'
                 '高级规则保留在 PCG_Building_Frames_Internal；旧完整入口为 Archive_PCG_Building_Frames_Advanced。\n'
                 '修改基本类型时仍需相应的尺寸/楼层预设；单一合法框架类型不会因底层种子生成其他框架。\n')
    for scene_name in FRAME_SCENES:
        bpy.data.scenes[scene_name]['pcgf_compact_manifest_json'] = json.dumps({
            'schema': 1, 'master': MASTER, 'engine': ENGINE, 'inputs': list(PUBLIC_MAPPING),
            'policy': 'auto' if scene_name == 'PCG_Frame_Lab' else 'fixture'})
    bpy.context.window.scene = original_scene
    bpy.data.scenes.remove(evaluation_scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), check_existing=False)
    result = dict(schema=1, created_at_utc=datetime.now(timezone.utc).isoformat(),
                  source_path=str(source), source_sha256=source_sha,
                  recovery_path=str(recovery), recovery_sha256=sha(recovery),
                  candidate_path=str(output), candidate_sha256=sha(output),
                  master=MASTER, engine=ENGINE, archive=ARCHIVE,
                  public_inputs=list(PUBLIC_MAPPING), outputs=list(core.OUTPUTS),
                  hidden_defaults=HIDDEN_DEFAULTS, migrations=migrations,
                  migrated_count=len(migrations), auto_count=sum(r['policy'] == 'auto' for r in migrations),
                  fixture_count=sum(r['policy'] == 'fixture' for r in migrations),
                  private_fixture_groups=len(fixtures), advanced_group_node_users_preserved=group_users,
                  animated_targets=0, rule_graph_sha256=rule_before,
                  preservation_names=names, preservation_sha256=preservation_before,
                  unrelated_datablocks_preserved=True, passed=True)
    receipt_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCG_COMPACT_BUILD__' + json.dumps({k: result[k] for k in (
        'passed', 'candidate_sha256', 'migrated_count', 'auto_count', 'fixture_count', 'private_fixture_groups')}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--receipt', required=True)
    parser.add_argument('--recovery', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    build(base.ROOT / args.output, base.ROOT / args.receipt, base.ROOT / args.recovery)


if __name__ == '__main__':
    main()
