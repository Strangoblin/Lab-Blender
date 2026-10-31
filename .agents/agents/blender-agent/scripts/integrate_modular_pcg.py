"""Add reference-derived live recipes to a synchronized PCG, saving a NEW review.

Does not overwrite the input, reference library, old scenes, materials or rules.
--verify-legacy only reads a saved candidate against its pre-build manifest.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
from build_architecture_references import SPECS, palette
from extend_architecture_references import stage, fit_points
from extract_pcg_parts import extract_parts
from validate_architecture_references import _plain, _custom, _node_tree_snapshot, signature_hash
from validate_building_pcg import interface_sockets, modifier_value

LABELS = ('VictorianTerrace', 'CotswoldCottage', 'KyotoMachiya', 'JapaneseSuburban', 'CentrePoint', 'SWFC')
INPUTS = [('Profile', 'Int', 0, 0, 5, '0 Victorian terrace; 1 Cotswold cottage; 2 Kyoto machiya; 3 Japanese suburban; 4 Centre Point; 5 SWFC'),
          ('Width', 'Float', 15., 1., 180.), ('Depth', 'Float', 9., 2., 160.),
          ('Floor Height', 'Float', 3.2, 2., 8.), ('Roof Height', 'Float', 2., .1, 6.),
          ('Floors', 'Int', 2, 1, 160), ('Units', 'Int', 3, 1, 8),
          ('Seed', 'Int', 7, 0, 100000), ('Details', 'Bool', True),
          ('Wing', 'Bool', True), ('Crown Opening', 'Bool', True), ('Taper', 'Float', .925, 0., .96)]


def legacy_snapshot(names=None):
    """Exact functional state of preexisting datablocks, excluding UI caches."""
    if names is None:
        names = {'scenes': [s.name for s in bpy.data.scenes],
                 'objects': [o.name for o in bpy.data.objects],
                 'groups': [g.name for g in bpy.data.node_groups],
                 'materials': [m.name for m in bpy.data.materials]}
    result = {'names': names, 'scenes': {}, 'objects': {}, 'groups': {}, 'materials': {}}
    for name in names['scenes']:
        s = bpy.data.scenes[name]
        result['scenes'][name] = {'objects': sorted(o.name for o in s.objects), 'custom': _custom(s),
                                  'world': s.world.name if s.world else None}
    for name in names['objects']:
        o = bpy.data.objects[name]
        d = {'type': o.type, 'location': _plain(o.location), 'rotation': _plain(o.rotation_euler),
             'scale': _plain(o.scale), 'parent': o.parent.name if o.parent else None, 'custom': _custom(o),
             'modifiers': []}
        for m in o.modifiers:
            entry = {'name': m.name, 'type': m.type}
            if m.type == 'NODES' and m.node_group:
                entry['group'] = m.node_group.name
                entry['inputs'] = {k: _plain(modifier_value(m, v)) for k,v in interface_sockets(m.node_group).items()}
            d['modifiers'].append(entry)
        if o.type == 'MESH':
            mesh = o.data
            d['mesh'] = signature_hash({'vertices': [_plain(v.co) for v in mesh.vertices],
                'faces': [list(p.vertices) for p in mesh.polygons],
                'material_indices': [p.material_index for p in mesh.polygons],
                'materials': [m.name if m else None for m in mesh.materials]})
        result['objects'][name] = d
    for name in names['groups']:
        result['groups'][name] = _node_tree_snapshot(bpy.data.node_groups[name])
    for name in names['materials']:
        m = bpy.data.materials[name]
        result['materials'][name] = {'custom': _custom(m), 'color': _plain(m.diffuse_color),
                                      'tree': _node_tree_snapshot(m.node_tree)}
    return json.loads(json.dumps(result))


def main_group(groups):
    g = base.Graph('PCG_Building_Regional', INPUTS, [(k, 'Geometry') for k in ('Geometry', 'Shell', 'Details')])
    shells, details = None, None
    for profile in range(6):
        node = g.node('GeometryNodeGroup', f'{profile} / {LABELS[profile]}', node_tree=groups[profile])
        for socket in groups[profile].interface.items_tree:
            if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.name in g.inp.outputs:
                g.put(node, socket.name, g.inp.outputs[socket.name])
        selected = g.math('COMPARE', g.inp.outputs['Profile'], profile, f'Select profile {profile}')
        shells = g.switch('GEOMETRY', selected, shells, node.outputs['Shell'], f'Shell selector {profile}')
        details = g.switch('GEOMETRY', selected, details, node.outputs['Details'], f'Detail selector {profile}')
    def role(geometry, value):
        node = g.node('GeometryNodeStoreNamedAttribute', f'Face role {value}', domain='FACE', data_type='INT')
        g.put(node, 'Geometry', geometry); g.put(node, 'Name', 'pcg_role'); g.put(node, 'Value', value)
        return node.outputs['Geometry']
    shells, details = role(shells, 1), role(details, 2)
    g.tree['pcg_profile_map_json'] = json.dumps(dict(enumerate(LABELS)))
    g.tree['pcg_boundary_policy'] = 'Only exposed body boundary; weld Shell locally, never globally weld attachments; no interiors.'
    return g.finish({'Geometry': g.join([shells, details], 'Complete exterior'), 'Shell': shells, 'Details': details})


def display_library(scene, assets):
    coll = bpy.data.collections.new('PCGR_Parts_Display')
    scene.collection.children.link(coll)
    for i, (key, source) in enumerate(assets.items()):
        corners = [Vector(v) for v in source.bound_box]
        lo = Vector([min(v[k] for v in corners) for k in range(3)])
        hi = Vector([max(v[k] for v in corners) for k in range(3)])
        scale = min(1., 4.6 / max((hi-lo).x, .01), 3.7 / max((hi-lo).z, .01))
        center = Vector(((lo.x+hi.x)/2, (lo.y+hi.y)/2, lo.z))
        origin = Vector(((i%7)*7.-21, (i//7)*8.-16, .15))
        obj = bpy.data.objects.new('PCGR_View_'+key, source.data)
        coll.objects.link(obj); obj.scale = (scale,)*3; obj.location = origin - center*scale
        obj['display_source'] = source.name; obj['display_only_scale'] = scale
        data = bpy.data.curves.new('PCGR_Label_'+key, 'FONT'); data.body = key; data.size = .32
        text = bpy.data.objects.new(data.name, data); coll.objects.link(text)
        text.location = origin + Vector((-2.6, -2., .05))
    scene['pcgr_library_display_note'] = 'Preview copies share source meshes; display scales do not change metre-scale sources/anchors.'
    return coll


README = '''参考部件驱动 PCG — 2026-10-07

PCG_Regional_Lab：六个原生米制样板。选 PCGR_* 对象，编辑 PCG Regional 修改器。
Profile：0 维多利亚联排；1 科茨沃尔德石屋；2 京都町屋；3 日本近郊独栋；4 Centre Point；5 SWFC。
PCG_Regional_Comparison：通过集合实例等高展示同一批实时生成结果，仅用于外观比较。
PCG_Parts_Library：31 个资产及 124 个安装锚点；排架是展示副本，原点/米制源资产保持不变。
原 PCG_Test_Lab / PCG_Architecture_Lab 与节点组保留。

Width/Depth/Floor Height/Roof Height 单位为米，各类型自动夹限到已验证范围。
联排/町屋 Width 为总面宽，Units 增加时每户最小面宽优先；共享墙不建模。
联排 Units 1–8，Floors 1–4；町屋 Units 1–6，Floors 1–2。
石屋固定两座不等檐口山墙拓扑，Units/Floors 夹至 1；Wing 切换真实后翼。
近郊独栋 Units 夹至 1，Floors 1–3；Wing 增加约主屋宽 0.423 的玄关附翼。
高层 Floors 1–160，为实际立面层重复；Units/Roof Height/Wing 不应用于高层。
Crown Opening / Taper 仅对 SWFC 有效；孔口开启时收分下限 .82。
Seed 只调整有宿主的可选附件，主体不变。Details 关闭可选附件，保留必要屋顶/基本轮廓。

Shell 为单一连续封闭主体边界；Details 含独立封闭屋面和附件。pcg_role=1主体，2附件。
仅焊接主体拼缝，无室内楼板/共墙。独立附件可在支承位置接触，不做全局合并。
29 封闭装配与 2 开放墙片分开存储；开放墙片必须替换对应外皮并焊外围，不能直接叠加。
当前六规则并非任意资产组合器。完整配方参数范围/来源/限制见 scene JSON 和外部 catalog。
来源原型为经用户目测验收的原创建筑研究，不代表实测建筑工程模型。
所有规则为本地可编辑 Geometry Nodes；无外部库依赖、脚本回调或自动执行要求。
'''


def build(output, reference, manifest):
    import pcg_lowrise_profiles as low
    import pcg_tower_profiles as tower
    before = legacy_snapshot()
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(before, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    scene = bpy.data.scenes.new('PCG_Regional_Lab'); bpy.context.window.scene = scene
    libscene = bpy.data.scenes.new('PCG_Parts_Library')
    source = bpy.data.collections.new('PCGR_Parts_Library'); libscene.collection.children.link(source)
    scene.collection.children.link(source)
    extracted = extract_parts(reference, source)
    # Object Info reads geometry explicitly (As Instance=False); hidden sources
    # are never drawn standalone and are verified in saved-file rendering.
    for obj in source.objects:
        obj.hide_render = True; obj.hide_set(True)
    colors = [spec[4].copy() for spec in SPECS] + [
        dict(wall=(.70,.69,.61),roof=(.34,.35,.31),trim=(.82,.79,.70),wood=(.18,.12,.075),metal=(.18,.22,.23),glass=(.065,.13,.17),door=(.07,.13,.16),base=(.22,.24,.23)),
        dict(wall=(.35,.43,.49),roof=(.17,.22,.27),trim=(.56,.66,.71),wood=(.15,.10,.06),metal=(.34,.44,.51),glass=(.105,.25,.34),door=(.08,.14,.17),base=(.31,.35,.36))]
    palettes = {}
    for i, color in enumerate(colors):
        color.setdefault('secondarywall', color['wall'])
        palettes[i] = palette('PCGR_'+LABELS[i], color)
    groups = low.build_profiles(extracted['assets'], palettes)
    groups.update(tower.build_profiles(extracted['assets'], palettes))
    scene.collection.children.unlink(source)
    template = bpy.data.collections['PCG_Lowrise_Boundary_Templates']
    scene.collection.children.unlink(template); libscene.collection.children.link(template)
    tree = main_group(groups)
    ids = {s.name:s.identifier for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    stagecoll = stage(scene, 'PCGR_Stage', (700,380,.8))
    objects, collections, presets, native_bounds = [], [], [], []
    locations = [(-52,-85,0),(-27,-85,0),(0,-85,0),(25,-85,0),(-125,45,0),(125,45,0)]
    for profile, label in enumerate(LABELS):
        coll = bpy.data.collections.new('PCGR_Sample_'+label); scene.collection.children.link(coll)
        obj = bpy.data.objects.new('PCGR_'+label, bpy.data.meshes.new('PCGR_'+label+'_Holder'))
        coll.objects.link(obj); obj.location = locations[profile]; coll.instance_offset = obj.location
        mod = obj.modifiers.new('PCG Regional', 'NODES'); mod.node_group = tree
        preset = {s[0]:s[2] for s in INPUTS}
        preset.update({s.name:s.default_value for s in groups[profile].interface.items_tree
                       if s.item_type=='SOCKET' and s.in_out=='INPUT' and hasattr(s,'default_value')})
        preset['Profile'] = profile
        for name, value in preset.items(): base.set_modifier_input(mod, ids[name], value)
        obj['PCG preset'] = json.dumps(preset); obj['pcgr_profile_label'] = label
        obj['pcgr_supported_inputs_json'] = groups[profile].get('supported_inputs', groups[profile].get('pcg_supported_inputs_json','{}'))
        objects.append(obj); collections.append(coll); presets.append(preset)
        bpy.context.view_layer.update()
        bounds = [Vector(v) for v in obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box]
        native_bounds.append(bounds)
        center = obj.location + sum(bounds, Vector())/8
        dim = max(max(p[k] for p in bounds)-min(p[k] for p in bounds) for k in range(3))
        camera = base.create_camera('PCGR_Camera_'+label, center+Vector((dim*1.9,-dim*2.5,dim*1.5)), center, dim*1.3, stagecoll)
        camera.data.clip_end = 6000; base.fit_camera(scene, camera, [obj], margin=.1)
    scene.camera = base.create_camera('PCGR_Camera_Overview',(1100,-1600,1100),(0,0,190),680,stagecoll)
    scene.camera.data.clip_end = 9000; base.fit_camera(scene,scene.camera,objects,margin=.1)
    comparison = bpy.data.scenes.new('PCG_Regional_Comparison')
    bpy.context.window.scene = comparison
    comparisonstage = stage(comparison,'PCGR_ComparisonStage',(80,52,.8))
    comparison.render.resolution_x=1800;comparison.render.resolution_y=1100
    instances = []
    for i, (coll, obj) in enumerate(zip(collections, objects)):
        instance = bpy.data.objects.new('PCGR_Compare_'+LABELS[i], None); comparison.collection.objects.link(instance)
        instance.instance_type='COLLECTION'; instance.instance_collection=coll
        height = max(v.z for v in native_bounds[i])-min(v.z for v in native_bounds[i])
        # Saved display-only scales; metres and live source dimensions remain native.
        scale = 11./height
        instance.scale=(scale,)*3;instance.location=((i%3-1)*21,(i//3)*-23+10,0)
        instance['pcgr_display_policy']='Default exterior height normalized to 11m for comparison; source dimensions remain metric. Scale remains fixed while editing.'
        instances.append(instance)
    comparison.camera=base.create_camera('PCGR_ComparisonCamera',(68,-98,80),(0,-2,4),72,comparisonstage)
    comparison.camera.data.clip_end=3000
    bpy.context.view_layer.update()
    points=[instance.matrix_world@corner for i,instance in enumerate(instances) for corner in native_bounds[i]]
    fit_points(comparison,comparison.camera,points,margin=.09)
    bpy.context.window.scene=libscene
    libstage=stage(libscene,'PCGR_LibraryStage',(60,48,.8));display=display_library(libscene,extracted['assets'])
    libscene.camera=base.create_camera('PCGR_LibraryCamera',(52,-66,60),(0,0,1),58,libstage)
    libscene.camera.data.clip_end=3000
    libscene.render.resolution_x=1900;libscene.render.resolution_y=1450
    bpy.context.view_layer.update()
    base.fit_camera(libscene,libscene.camera,list(display.objects),margin=.10)
    for obj in source.objects:obj.hide_set(True)
    for obj in template.objects:obj.hide_set(True)
    # Save a single self-contained part catalog; generic older catalog is kept.
    usage={key:[LABELS[i] for i,group in groups.items()
                if any(n.bl_idname=='GeometryNodeObjectInfo' and n.inputs['Object'].default_value==asset for n in group.nodes)]
           for key,asset in extracted['assets'].items()}
    catalog = {'schema':1,'source':extracted['sources'],'catalog':extracted['catalog'],'integration_usage':usage,
        'profiles':[{'id':i,'label':LABELS[i],'group':groups[i].name,'preset':presets[i],
                     'supported_inputs':json.loads(objects[i]['pcgr_supported_inputs_json']),
                     'limitations':json.loads(groups[i].get('limitations','[]'))} for i in range(6)],
        'source_file_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
        'geometry_roles':{'1':'continuous closed body boundary','2':'closed essential roof assemblies and optional attachments'},
        'open_patch_policy':'Library patches require replacement and matching perimeter weld; never standalone closed details.'}
    for s in (scene,libscene,comparison):
        s['pcgr_part_catalog_json']=json.dumps(extracted['catalog'],ensure_ascii=False)
        s['pcgr_manifest_json']=json.dumps(catalog,ensure_ascii=False)
    catalog_path=base.pcg_catalog_path(output, '.modular.catalog.json')
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    text=bpy.data.texts.new('README_PCGR_参考部件与实时生成.txt');text.write(README)
    after=legacy_snapshot(before['names'])
    if before!=after:
        raise RuntimeError('Preexisting datablock functional state changed; candidate not saved')
    bpy.context.window.scene=scene
    for obj in scene.objects:obj.select_set(False)
    objects[0].select_set(True);bpy.context.view_layer.objects.active=objects[0]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.shading.type='MATERIAL'
                space.region_3d.view_location=objects[0].location+Vector((0,0,4.))
                space.region_3d.view_distance=29.;space.region_3d.view_rotation=bpy.data.objects['PCGR_Camera_VictorianTerrace'].rotation_euler.to_quaternion()
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),check_existing=False)
    print('__PCGR_BUILD__'+json.dumps({'file':str(output),'parts':len(extracted['assets']),'profiles':LABELS,'legacy_preserved':True}))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='Data/261006-PCG/reviews/261006-PCG-modular-review.blend')
    parser.add_argument('--reference',default='Data/261006-PCG/references/261006-PCG-References.blend')
    parser.add_argument('--input-sha256')
    parser.add_argument('--legacy-manifest',default='Data/261006-PCG/manifests/baselines/261006-PCG.modular.legacy-baseline.json')
    parser.add_argument('--verify-legacy',action='store_true')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:raise RuntimeError('Independent saved-file background process required')
    manifest=(ROOT/args.legacy_manifest).resolve()
    if args.verify_legacy:
        expected=json.loads(manifest.read_text(encoding='utf-8'))
        if legacy_snapshot(expected['names'])!=expected:raise RuntimeError('Saved candidate changed legacy state')
        print('__PCGR_LEGACY__'+json.dumps({'pass':True,'objects':len(expected['names']['objects']),'node_groups':len(expected['names']['groups']),'materials':len(expected['names']['materials'])}));return
    source=Path(bpy.data.filepath).resolve();output=(ROOT/args.output).resolve()
    if not args.input_sha256 or hashlib.sha256(source.read_bytes()).hexdigest()!=args.input_sha256:raise RuntimeError('Input changed or hash missing')
    if not base.pcg_output_allowed(output) or output==source or output.exists():raise RuntimeError('New PCG review output required')
    if bpy.data.node_groups.get('PCG_Building_Regional'):raise RuntimeError('Already integrated; do not reinstall over user rules')
    build(output,(ROOT/args.reference).resolve(),manifest)


if __name__=='__main__':main()
