"""Upgrade the synchronized second batch into a NEW, reviewable candidate.

Preserves accepted fixed prototypes and user parameters. The six native recipes
have fixed typology proportions, two independent seeds, and isolated seed rows.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pcg_batch2_core_v2 as C
import build_building_pcg as B
from integrate_pcg_batch2 import accepted_signature, local_bounds, TITLES
from build_batch2_references import new_scene, label, COLORS_BR, COLORS_EA, COLORS_BR_TOWER
from build_architecture_references import palette
from validate_building_pcg import modifier_value, interface_sockets
from validate_pcg_batch2 import probe_tree, capture, setparams

PACKAGE = ROOT / 'Data/261006-PCG'
MASTER = 'PCG_Building_Batch2'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def params(pid, surface=7, structure=7):
    result = dict(zip(('Footprint Width', 'Footprint Depth', 'Floors', 'Floor Height', 'Roof Height', 'Units'), C.PRESETS[pid]))
    return dict(result, **{'Building Type': pid, 'Surface Seed': surface, 'Structure Seed': structure})


def make_master(profiles):
    g = B.Graph(MASTER, C.INPUTS, [(o, 'Geometry') for o in C.OUTPUTS])
    values = {o: None for o in C.OUTPUTS}
    for pid in range(6):
        node = g.node('GeometryNodeGroup', TITLES[pid], node_tree=profiles[pid])
        for name, *_ in C.INPUTS:
            g.put(node, name, g.inp.outputs[name])
        chosen = g.math('COMPARE', g.inp.outputs['Building Type'], pid)
        for out in C.OUTPUTS:
            values[out] = g.switch('GEOMETRY', chosen, values[out], node.outputs[out])
    tree = g.finish(values)
    tree.is_modifier = True
    tree['pcg2_type_map_json'] = json.dumps(dict(enumerate(C.IDS)))
    tree['pcg2_revision'] = 'middle-v2'
    tree['pcg2_public_policy'] = 'Seven basics and Surface/Structure Seed; fixed frame proportions'
    basics = tree.interface.new_panel(name='Basic Parameters')
    seeds = tree.interface.new_panel(name='Random Seeds')
    for sock in list(tree.interface.items_tree):
        if sock.item_type == 'SOCKET' and sock.in_out == 'INPUT':
            sock.force_non_field = True
            tree.interface.move_to_parent(sock, seeds if sock.name.endswith('Seed') else basics, 100)
    return tree


def selected_states(obj, mod, tree, original):
    probe = probe_tree(tree, 'Resolved State')
    selected, scanned = {}, []
    try:
        for seed in range(64):
            values = dict(original, **{'Surface Seed': 7, 'Structure Seed': seed})
            setparams(obj, mod, values)
            state = capture(obj, mod, probe, 'Resolved State')['state']
            variant = int(state['pcg2_structure_variant'])
            scanned.append(dict(seed=seed, variant=variant))
            if variant not in selected:
                selected[variant] = dict(seed=seed, variant=variant, state=state)
            if len(selected) == 3:
                break
        if set(selected) != {0, 1, 2}:
            raise RuntimeError('Incomplete structural choices: ' + obj.name)
        return [selected[i] for i in range(3)], scanned
    finally:
        setparams(obj, mod, original)
        bpy.data.node_groups.remove(probe)


def display_rows(scene, tree, selection, layer):
    existing = sorted((o for o in scene.objects if 'pcg2_id' in o), key=lambda o: (o['pcg2_id'], o.name))
    for row, pid in enumerate((0, 3, 1, 4, 2, 5)):
        objects = [o for o in existing if o['pcg2_id'] == pid]
        if not objects:
            for col in range(3):
                obj = bpy.data.objects.new('PCG2_Surface_' + str(pid) + '_' + str(col), bpy.data.meshes.new('PCG2_Surface_Holder'))
                scene.collection.objects.link(obj)
                mod = obj.modifiers.new('PCG Batch2', 'NODES'); mod.node_group = tree
                obj['pcg2_id'] = pid
                objects.append(obj)
        if len(objects) != 3:
            raise RuntimeError('Unexpected owned display count')
        bounds = []
        for col, obj in enumerate(objects):
            seed = selection[pid][col]['seed'] if layer == 'structure' else (7, 0, 1)[col]
            values = params(pid, surface=7 if layer == 'structure' else seed, structure=seed if layer == 'structure' else 7)
            setparams(obj, obj.modifiers['PCG Batch2'], values)
            # Serialize Blender's actual float32 RNA values, so saved metadata
            # describes precisely the inputs a fresh process will read.
            mod=obj.modifiers['PCG Batch2']
            values={name:modifier_value(mod,sock) for name,sock in interface_sockets(tree).items()}
            obj['pcg2_parameters_json'] = json.dumps(values)
            obj['pcg2_comparison_layer'] = layer
            bounds.append(local_bounds(obj))
        lo = Vector([min(b[0][i] for b in bounds) for i in range(3)])
        hi = Vector([max(b[1][i] for b in bounds) for i in range(3)])
        scale = min(20 / (hi.z - lo.z), 35 / max(hi.x - lo.x, hi.y - lo.y))
        center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        for col, obj in enumerate(objects):
            position = Vector(((col - 1) * 64, 135 - row * 54, 0))
            obj.scale = (scale,) * 3
            obj.location = position - center * scale
            obj['pcg2_display_only_scale'] = scale
            values = json.loads(obj['pcg2_parameters_json'])
            caption = TITLES[pid] + '\nSurface ' + str(values['Surface Seed']) + ' / Structure ' + str(values['Structure Seed'])
            text = bpy.data.objects.get(obj.name + '_Label')
            if text:
                text.data.body = caption; text.location = position + Vector((0, -21, -.04))
            else:
                label(scene.collection, obj.name + '_Label', caption, position + Vector((0, -21, -.04)), .75)
    if scene.camera is None:
        scene.camera = B.create_camera(scene.name + '_Camera', (85, -240, 330), (0, 0, 10), 330, scene.collection)
    scene.camera.data.clip_end = 5000
    B.fit_camera(scene, scene.camera, [o for o in scene.objects if 'pcg2_id' in o], margin=.12)
    scene['pcg2_comparison_policy'] = 'Only ' + layer + ' seed changes; all basic inputs and other seed fixed; shared scale and datum per type'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    source, target = Path(bpy.data.filepath).resolve(), (ROOT / args.target).resolve()
    preflight = json.loads((PACKAGE / 'manifests/261011-PCG.middle-v2.preflight.json').read_text())
    if not bpy.app.background or source != PACKAGE / 'references/261011-PCG-References.blend':
        raise RuntimeError('Wrong synchronized source')
    if target.parent != PACKAGE / 'reviews' or target.exists():
        raise RuntimeError('New review path required')
    if sha(source) != preflight['source_sha256'] or sha(ROOT / preflight['recovery']) != sha(source):
        raise RuntimeError('Source/recovery mismatch')
    fixed = accepted_signature()
    old = bpy.data.node_groups[MASTER]
    live = []
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type == 'NODES' and mod.node_group == old:
                sockets = interface_sockets(old)
                values = {name: modifier_value(mod, sockets[name]) for name, *_ in C.INPUTS}
                live.append((obj, mod, values))
    old_profiles = [node.node_tree for node in old.nodes if node.type == 'GROUP' and node.node_tree]
    old.name = '__Previous_Batch2_Master'
    assets = bpy.data.scenes['PCG_Batch2_Recipe_Assets']
    bpy.context.window.scene = assets
    collection = bpy.data.collections.new('PCG2V2_Recipe_Boundary_Templates'); assets.collection.children.link(collection)
    palettes = {i: palette('PCG2V2_' + C.IDS[i], COLORS_BR if i in (1, 3) else COLORS_BR_TOWER if i == 5 else COLORS_EA) for i in range(6)}
    import pcg_batch2_houses_v2 as houses
    import pcg_batch2_apartments_v2 as apartments
    import pcg_batch2_towers_v2 as towers
    profiles = {}
    for module in (houses, apartments, towers):
        print('__MIDDLE_V2_BUILD_MODULE__'+module.__name__,flush=True)
        profiles.update(module.build_profiles(collection, palettes))
        print('__MIDDLE_V2_BUILT_MODULE__'+module.__name__,flush=True)
    tree = make_master(profiles)
    for obj, mod, values in live:
        mod.node_group = tree; setparams(obj, mod, values)
        obj['pcg2_parameters_json'] = json.dumps(values)
        obj['pcg2_revision'] = 'middle-v2'
    old.use_fake_user = False
    if old.users == 0:
        bpy.data.node_groups.remove(old)
    for group in old_profiles:
        group.use_fake_user = False
        if group.users == 0:
            bpy.data.node_groups.remove(group)
    records, selection = [], {}
    for pid in range(6):
        print('__MIDDLE_V2_SELECT_TYPE__'+str(pid),flush=True)
        scene = bpy.data.scenes['PCG_Batch2_Live_' + ('Houses' if pid in (0, 3) else 'Apartments' if pid in (1, 4) else 'Towers')]
        bpy.context.window.scene = scene
        obj = next(o for o in scene.objects if o.get('pcg2_id', -1) == pid)
        mod = obj.modifiers['PCG Batch2']
        values = json.loads(obj['pcg2_parameters_json'])
        selection[pid], scanned = selected_states(obj, mod, tree, values)
        rec = dict(id=pid, recipe=C.IDS[pid], scene=scene.name, object=obj.name, parameters=values, representatives=selection[pid], scanned=scanned)
        records.append(rec)
        B.fit_camera(scene, bpy.data.objects['PCG2_' + str(pid) + '_Camera'], [obj], margin=.09)
    for category in ('Houses','Apartments','Towers'):
        scene=bpy.data.scenes['PCG_Batch2_Live_'+category]
        bpy.context.window.scene=scene
        B.fit_camera(scene,scene.camera,[o for o in scene.objects if 'pcg2_id' in o],margin=.12)
    structure_scene = bpy.data.scenes['PCG_Batch2_Seed_Comparison']
    structure_scene.name = 'PCG_Batch2_Structure_Comparison'
    bpy.context.window.scene = structure_scene; display_rows(structure_scene, tree, selection, 'structure')
    surface_scene, _ = new_scene('PCG_Batch2_Surface_Comparison', (225, 320))
    display_rows(surface_scene, tree, selection, 'surface')
    generation = bpy.data.scenes['PCG_Batch2_Generation']; bpy.context.window.scene = generation
    for obj in generation.objects:
        if 'pcg2_id' not in obj: continue
        lo, hi = local_bounds(obj); scale = min(20/(hi.z-lo.z),35/max(hi.x-lo.x,hi.y-lo.y))
        pid = obj['pcg2_id']; index=(0,3,1,4,2,5).index(pid); row,col=divmod(index,2)
        obj.scale=(scale,)*3; obj.location=Vector((-32 if col==0 else 32,54-row*54,0))-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
    B.fit_camera(generation, generation.camera, [o for o in generation.objects if 'pcg2_id' in o], margin=.12)
    text = bpy.data.texts.new('README_261011_PCG中层更新.txt')
    text.write('第二批中层更新：框架比例固定，外部七项基本参数＋表层/中层种子。\n'
               'PCG_Batch2_Structure_Comparison只改中层；Surface_Comparison只改表层。各行共享比例和坐标基准。\n'
               '复制Live分类场景的米制样例使用；展示对象缩放不代表实际尺寸。固定参考原型保留。\n\n' + json.dumps(records, ensure_ascii=False, indent=2))
    for txt in bpy.data.texts:
        if txt.name == 'README_261011_PCG节点.txt':
            txt.clear();txt.write('当前使用说明见 README_261011_PCG中层更新.txt。日常入口仍为PCG_Building_Batch2；Frame Seed已取消。')
    if accepted_signature() != fixed or sha(source) != preflight['source_sha256']:
        raise RuntimeError('Protected source or fixed prototypes changed')
    for path, digest in preflight['protected_hashes'].items():
        if sha(ROOT/path) != digest: raise RuntimeError('Protected asset changed: ' + path)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False)
    manifest = dict(preflight, candidate=target.relative_to(ROOT).as_posix(), candidate_sha256=sha(target),
                    accepted_mesh_signature=fixed, master=MASTER, inputs=[s[0] for s in C.INPUTS], outputs=list(C.OUTPUTS),
                    samples=records, structure_options={str(i):json.loads(profiles[i].get('pcg2_structure_options','[]')) for i in range(6)},
                    default_scene=generation.name, comparison_scenes=[structure_scene.name,surface_scene.name], scenes=[s.name for s in bpy.data.scenes])
    for folder,suffix in (('catalogs','.catalog.json'),('manifests','.build.json')):
        (PACKAGE/folder/(target.stem+suffix)).write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    print('__MIDDLE_V2_BUILD__'+json.dumps(dict(candidate=str(target),sha256=sha(target),live_migrated=len(live))))


if __name__ == '__main__':
    main()
