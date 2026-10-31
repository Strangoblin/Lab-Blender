"""Assemble fresh formal collection assets from sealed, accepted inputs."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[2]))
sys.dont_write_bytecode = True
from pcg.core.rna import assign_parameters
from pcg_plants.experiments.unified_curves.curve_io import _input_sockets, _get_input
from pcg_plants.formal.assets import KEYS, load_crowns
from pcg_plants.formal.reference_assets import load_reference_library, prepare_reference_anchors, calibrate_native_bindings
from pcg_plants.experiments.unified_curves.build import studio

BASE = ROOT / 'Data/261018-PCG-Plants'
SOURCES = BASE / 'sources/formal-integration-20261025'
LEAF_SOURCE = SOURCES / 'reference-foliage.blend'


def parameters(modifier):
    result = {}
    for name, socket in _input_sockets(modifier.node_group).items():
        if socket.socket_type == 'NodeSocketGeometry':
            continue
        value = _get_input(modifier, socket)
        result[name] = value if value is None or isinstance(value, (str, int, float, bool, bpy.types.ID)) else tuple(value)
    return result


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(name, content):
    if bpy.data.texts.get(name):
        raise ValueError('New formal Text required: ' + name)
    block = bpy.data.texts.new(name)
    block.write(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, indent=2))
    return block


def scene(name):
    result = bpy.data.scenes.new(name)
    result.unit_settings.system = 'METRIC'
    result.unit_settings.scale_length = 1.
    bpy.context.window.scene = result
    return result


def collection(name, parent):
    result = bpy.data.collections.new(name)
    parent.children.link(result)
    return result


def layout_root(tree):
    """Presentation only: remove empty source frames and show real stages."""
    for node in tree.nodes:
        if node.type != 'FRAME': node.parent = None
    for node in list(tree.nodes):
        if node.type == 'FRAME': tree.nodes.remove(node)
    groups = [n for n in tree.nodes if n.type == 'GROUP']
    role_order = {'master': 0, 'hierarchy': 1, 'ReadCurveWorld': 0, 'ResampleProfile': 1,
                  'RadiusField': 2, 'CircularSweep': 3, 'OutputToHost': 4}
    groups.sort(key=lambda n: role_order.get(n.get('pcgp_role', ''), 10))
    for index, node in enumerate(groups):
        node.parent = None; node.location = (index * 300., 0.); node.width = 250.
    for node in tree.nodes:
        if node.type == 'GROUP_INPUT': node.location = (-330., 0.)
        elif node.type == 'GROUP_OUTPUT': node.location = (len(groups) * 300., 0.)
    extra = [n for n in tree.nodes if n.type not in {'GROUP', 'GROUP_INPUT', 'GROUP_OUTPUT', 'FRAME'}]
    for index, node in enumerate(extra): node.location = (index * 240., -480.)


def leaf_shader():
    old = bpy.data.node_groups.get('PCGP_LeafShader')
    if old: return old
    group = bpy.data.node_groups.new('PCGP_LeafShader', 'ShaderNodeTree')
    for name, kind in (('Color', 'NodeSocketColor'), ('Mask', 'NodeSocketFloat'), ('Normal', 'NodeSocketVector')):
        group.interface.new_socket(name=name, in_out='INPUT', socket_type=kind)
    group.interface.new_socket(name='Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    nodes, links = group.nodes, group.links
    inp, out = nodes.new('NodeGroupInput'), nodes.new('NodeGroupOutput')
    bsdf, back, transparent = (nodes.new(kind) for kind in ('ShaderNodeBsdfPrincipled', 'ShaderNodeBsdfTranslucent', 'ShaderNodeBsdfTransparent'))
    bsdf.inputs['Roughness'].default_value = .69
    bsdf.inputs['Metallic'].default_value = 0.
    bsdf.inputs['Specular IOR Level'].default_value = .28
    links.new(inp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(inp.outputs['Color'], back.inputs['Color'])
    links.new(inp.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(inp.outputs['Normal'], back.inputs['Normal'])
    mix = nodes.new('ShaderNodeMixShader'); mix.inputs[0].default_value = .18
    links.new(bsdf.outputs[0], mix.inputs[1]); links.new(back.outputs[0], mix.inputs[2])
    mask = nodes.new('ShaderNodeMixShader')
    links.new(inp.outputs['Mask'], mask.inputs[0]); links.new(transparent.outputs[0], mask.inputs[1]); links.new(mix.outputs[0], mask.inputs[2])
    links.new(mask.outputs[0], out.inputs['Shader'])
    for i, node in enumerate(nodes): node.location = ((i % 4) * 250., -(i // 4) * 280.)
    group['pcgp_role'] = 'shared-leaf-shader'
    from pcg_plants.formal.material_controls import configure_debug_colour
    configure_debug_colour(group)
    return group


def leaf_material(key, prototype):
    """Original reference atlas/UV and proxy normals, uniform user colour."""
    mat = bpy.data.materials.new('PCGP_' + key + '_Leaf')
    mat.use_nodes = True
    mat.surface_render_method = 'DITHERED'
    mat.use_backface_culling = False
    color = tuple(prototype['color'])
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    output = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')
    uv = nodes.new('ShaderNodeUVMap'); uv.uv_map = 'uv_0'
    tex = nodes.new('ShaderNodeTexImage'); tex.name = 'Original Case Atlas'
    tex.image = prototype['image']; tex.interpolation = 'Linear'
    links.new(uv.outputs['UV'], tex.inputs['Vector'])
    mask = nodes.new('ShaderNodeSeparateColor'); mask.mode = 'RGB'
    mask.label = 'Original B opacity; original packed bytes unchanged'
    links.new(tex.outputs['Color'], mask.inputs['Color'])
    normal = nodes.new('ShaderNodeAttribute'); normal.attribute_name = 'pcgp_leaf_normal'
    convert = nodes.new('ShaderNodeVectorTransform')
    convert.vector_type, convert.convert_from, convert.convert_to = 'NORMAL', 'OBJECT', 'WORLD'
    links.new(normal.outputs['Vector'], convert.inputs['Vector'])
    shared = nodes.new('ShaderNodeGroup'); shared.node_tree = leaf_shader()
    shared.inputs['Color'].default_value = color
    links.new(mask.outputs['Blue'], shared.inputs['Mask'])
    links.new(convert.outputs['Vector'], shared.inputs['Normal'])
    links.new(shared.outputs['Shader'], output.inputs['Surface'])
    # This is a newly created material, so remove only its unused starter BSDF.
    starter = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if starter: nodes.remove(starter)
    for index, node in enumerate(nodes): node.location = ((index % 4) * 260., -(index // 4) * 250.)
    mat.diffuse_color = color
    mat['pcgp_role'] = 'uniform-colour-original-case-leaf'
    mat['pcgp_mask_contract'] = 'original packed atlas Color Blue; explicit uv_0'
    mat['pcgp_original_atlas_sha256'] = prototype['atlas_sha256']
    for obj in prototype['objects']:
        obj.data.materials.clear(); obj.data.materials.append(mat)
    return mat, color


def flat_material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*color, 1.)
    bsdf.inputs['Roughness'].default_value = .8
    return mat


def embed_tools():
    """Self-contained tools are assembled only after the binding module exists."""
    io = HERE.parent.parent / 'experiments/unified_curves/curve_io.py'
    runtime = text('PCGP_Runtime_CurveIO.py', io.read_text(encoding='utf-8-sig'))
    binding = text('PCGP_Runtime_Bindings.py', (HERE.parent / 'bindings.py').read_text(encoding='utf-8-sig'))
    loader = ('import bpy,types\n'
              '_io=types.ModuleType("pcgp_curve_io")\n'
              'exec(compile(bpy.data.texts["PCGP_Runtime_CurveIO.py"].as_string(),"PCGP_Runtime_CurveIO.py","exec"),_io.__dict__)\n'
              '_binding={"__name__":"pcgp_embedded_bindings","_CURVE_IO":_io}\n'
              'exec(compile(bpy.data.texts["PCGP_Runtime_Bindings.py"].as_string(),"PCGP_Runtime_Bindings.py","exec"),_binding)\n')
    scripts = {}
    for name, function in (('Apply_Editable_Curve.py', 'apply_active'), ('Restore_Program_Curve.py', 'restore_active'),
                           ('Use_Active_Curve.py', 'use_active'), ('Export_Editable_Curve.py', 'export_active'),
                           ('Rebind_Foliage.py', 'rebind_active')):
        if bpy.data.texts.get(name):
            bpy.data.texts[name].name = 'PCGU_Source_' + name
        scripts[name] = text(name, loader + '_binding[' + repr(function) + '](bpy.context)\n')
    return [runtime, binding, *scripts.values()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--wood-only', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    output = Path(args.output).resolve()
    if output.exists() or not output.is_relative_to(BASE / 'working') or not bpy.app.background:
        raise RuntimeError('Fresh working output in factory background required')
    from pcg_plants.formal.modularize import modularize_curve, modularize_surface
    from pcg_plants.formal.wood_constraints import apply_curve_constraints
    source = SOURCES / 'accepted-curves.blend'
    identity = sha(source)
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    accepted = json.loads(bpy.data.texts['PCGU_Manifest.json'].as_string())
    shared_surface = modularize_surface(bpy.data.node_groups[accepted['surface_group']])
    layout_root(shared_surface)
    root_groups = {}
    records, scenes, ids = {}, [], set()
    if not args.wood_only:
        from pcg_plants.formal.foliage import build_foliage_group
        crowns = load_crowns(SOURCES / 'accepted-crown-data.blend')
        library = bpy.data.collections.new('PCGP__AssetLibrary')
        prototypes = load_reference_library(LEAF_SOURCE, crowns, library)
        leaf_group = build_foliage_group(smooth_group=bpy.data.node_groups['PGR_Smooth_Normal_User'])
        carrier_material = flat_material('PCGP_Debug_Carrier', (.15, .45, .25))
        anchor_material = flat_material('PCGP_Debug_Anchors', (.95, .18, .07))
    for key in KEYS:
        row = accepted['recipes'][key]
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        old_source, old_host = bpy.data.objects[row['curve_object']], bpy.data.objects[row['surface_object']]
        old_curve_mod, old_surface_mod = old_source.modifiers[row['curve_modifier']], old_host.modifiers[row['surface_modifier']]
        cv, sv = parameters(old_curve_mod), parameters(old_surface_mod)
        basis = {int(n.name.split('_')[1]): n.inputs['Baseline Source'].default_value
                 for n in old_curve_mod.node_group.nodes if n.name.startswith('Axis_')}
        editor = scene('PCGP_' + key)
        tree = collection('PCGP_' + key, editor.collection)
        editor['pcgp_active_collection'] = tree.name
        tree['pcgp_tree_id'] = key
        tree['pcgp_contract'] = 'three-layer-plant.v1'
        data = collection('PCGP_' + key + '__Data', tree)
        source_obj = old_source.copy(); source_obj.data = old_source.data.copy()
        source_obj.name = 'PCGP_' + key + '_Curve'
        tree.objects.link(source_obj)
        source_obj['pcgp_role'], source_obj['pcgp_tree_id'] = 'curve', key
        root_groups[key] = modularize_curve(old_curve_mod.node_group, key)
        apply_curve_constraints(root_groups[key], key)
        layout_root(root_groups[key])
        mod = source_obj.modifiers[row['curve_modifier']]
        mod.node_group = root_groups[key]
        assign_parameters(mod, cv, defaults=True)
        source_obj.hide_render = True
        for obj in basis.values():
            data.objects.link(obj)
        host = old_host.copy(); host.data = old_host.data.copy()
        host.name = 'PCGP_' + key + '_Surface'
        tree.objects.link(host)
        host['pcgp_role'], host['pcgp_tree_id'] = 'surface', key
        host['pgx_program_source'] = source_obj
        surface_mod = host.modifiers[row['surface_modifier']]
        surface_mod.node_group = shared_surface
        values = dict(sv); values['Curve'] = source_obj
        assign_parameters(surface_mod, values, defaults=True)
        tree['pcgp_curve'], tree['pcgp_surface'] = source_obj, host
        tree['pcgp_program_curve'] = source_obj
        record = {'scene': editor.name, 'collection': tree.name, 'curve_object': source_obj.name,
                  'curve_modifier': mod.name, 'surface_object': host.name, 'surface_modifier': surface_mod.name,
                  'engine_group': mod.node_group.name, 'surface_group': shared_surface.name}
        visible = [host]
        if not args.wood_only:
            proto = prototypes[key]
            data.children.link(proto['collection'])
            anchors, slots = prepare_reference_anchors(key, crowns[key], basis, source_obj, mod.name, proto, data)
            mat, color = leaf_material(key, proto)
            foliage = bpy.data.objects.new('PCGP_' + key + '_Foliage', bpy.data.meshes.new('PCGP_' + key + '_Foliage'))
            tree.objects.link(foliage)
            foliage['pcgp_role'], foliage['pcgp_tree_id'] = 'foliage', key
            foliage['pcgp_original_anchors'] = anchors
            foliage['pgx_program_source'] = source_obj
            fm = foliage.modifiers.new('PCG Foliage', 'NODES'); fm.node_group = leaf_group
            assign_parameters(fm, {'Curve': source_obj, 'Bound Anchors': anchors, 'Prototypes': proto['collection'],
                                  'Material': mat, 'Carrier Material': carrier_material,
                                  'Anchor Material': anchor_material, 'Binding Mode': 0,
                                  'Prototype Span': proto['span']}, defaults=True)
            calibrate_native_bindings(anchors, foliage, fm.name)
            tree['pcgp_foliage'] = foliage
            record.update(foliage_object=foliage.name, foliage_modifier=fm.name,
                          anchors_object=anchors.name, slots=len(slots), crown_clusters=anchors['pcgp_crown_clusters'],
                          prototype_object=proto['objects'][0].name, reference_leaf_counts=proto['source_counts'])
            visible.append(foliage)
        tree.asset_mark()
        studio(editor, visible)
        for obj in data.all_objects:
            obj.hide_set(True)
        source_obj.hide_set(True)
        scenes.append(editor)
        ids.add(editor)
        records[key] = record
    # Handdrawn uses the same, already accepted one-object author curve contract.
    row = accepted['handdrawn']
    old_source, old_host = bpy.data.objects[row['curve_object']], bpy.data.objects[row['surface_object']]
    editor = scene('PCGP_Handdrawn'); scenes.append(editor); ids.add(editor)
    tree = collection('PCGP_Handdrawn', editor.collection)
    editor['pcgp_active_collection'] = tree.name
    tree['pcgp_tree_id'], tree['pcgp_contract'] = 'Handdrawn', 'three-layer-plant.v1'
    source_obj = old_source.copy(); source_obj.data = old_source.data.copy(); source_obj.name = 'PCGP_Handdrawn_Curve'
    tree.objects.link(source_obj)
    source_obj['pcgp_role'], source_obj['pcgp_tree_id'] = 'curve', 'Handdrawn'
    host = old_host.copy(); host.data = old_host.data.copy(); host.name = 'PCGP_Handdrawn_Surface'
    tree.objects.link(host)
    host['pcgp_role'], host['pcgp_tree_id'], host['pgx_program_source'] = 'surface', 'Handdrawn', source_obj
    mod = host.modifiers[row['surface_modifier']]; values = parameters(mod)
    mod.node_group = shared_surface; values['Curve'] = source_obj; assign_parameters(mod, values, defaults=True)
    tree['pcgp_curve'], tree['pcgp_surface'] = source_obj, host
    handdrawn = {'scene': editor.name, 'collection': tree.name, 'curve_object': source_obj.name,
                'curve_modifier': None, 'surface_object': host.name, 'surface_modifier': mod.name}
    visible = [host]
    if not args.wood_only:
        # Generic distribution has no untrusted old axis mapping.
        foliage = bpy.data.objects.new('PCGP_Handdrawn_Foliage', bpy.data.meshes.new('PCGP_Handdrawn_Foliage'))
        tree.objects.link(foliage)
        foliage['pcgp_role'], foliage['pcgp_tree_id'], foliage['pgx_program_source'] = 'foliage', 'Handdrawn', source_obj
        fm = foliage.modifiers.new('PCG Foliage', 'NODES'); fm.node_group = leaf_group
        hand_material = bpy.data.materials['PCGP_Mondstadt_Leaf'].copy()
        hand_material.name = 'PCGP_Handdrawn_Leaf'
        from pcg_plants.formal.material_controls import set_material_colour
        set_material_colour(hand_material, (.1, .28, .14, 1.))
        assign_parameters(fm, {'Curve': source_obj, 'Prototypes': prototypes['Mondstadt']['collection'], 'Binding Mode': 2,
                              'Prototype Span': prototypes['Mondstadt']['span'],
                              'Material': hand_material,
                              'Carrier Material': carrier_material, 'Anchor Material': anchor_material}, defaults=True)
        tree['pcgp_foliage'] = foliage
        handdrawn.update(foliage_object=foliage.name, foliage_modifier=fm.name)
        visible.append(foliage)
    tree.asset_mark(); studio(editor, visible)
    source_obj.hide_set(True)
    manifest = {'schema': 'pcgp-formal-plants.v1', 'revision': 'random-distribution-v2', 'recipes': records,
                'handdrawn': handdrawn, 'surface_group': shared_surface.name,
                'sources': {name: {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha(path)}
                            for name, path in (('curves', source), ('leaves', LEAF_SOURCE),
                                               ('crowns', SOURCES / 'accepted-crown-data.blend'))},
                'tools': {name: name for name in ('Apply_Editable_Curve.py','Restore_Program_Curve.py','Use_Active_Curve.py')},
                'leaf_assets': 'original-case-meshes-uv-atlas-proxy-normals',
                'random_contract': {'branch_attachments': 'fixed reference parent-u', 'trunk_root': 'generator local +Z',
                                    'foliage': 'curve distal swept-volume, stratified coverage, outward growth orientation'},
                'smooth_group': 'PGR_Smooth_Normal_User', 'wood_only': args.wood_only,
                'curve_contract': 'pcg-unified-curves-v1', 'radius_semantics': 'length-taper multiplier',
                'limits': ['Fixed woody topology; independent capped branches, no welded forks.',
                           'Original case foliage groups follow current curves; no calibrated tree ages.',
                           'Author topology changes need explicit rebind or generic curve distribution.']}
    ids.add(text('PCGP_Manifest.json', manifest))
    ids.add(text('PCGP_README.txt', 'PCGP formal three-layer collections\nSelect the Curve, Surface or Foliage modifier for its controls.\n'
                 'Curve and Surface segment controls are independent. Leaf colour is uniform.\n'
                 'Run the embedded Apply/Restore/Use/Export/Rebind scripts explicitly; no automatic script execution.\n'))
    if not args.wood_only:
        ids.update(embed_tools())
    else:
        ids.add(bpy.data.node_groups['PGR_Smooth_Normal_User'])
    output.parent.mkdir(parents=True, exist_ok=True)
    group_names = {k: v.name for k, v in root_groups.items()}
    scene_names = [s.name for s in scenes]
    bpy.data.libraries.write(str(output), ids, fake_user=True, compress=True)
    # Reopen the dependency-only package before creating a display scene. This
    # is an owned fresh working file; the original sources remain untouched.
    bpy.ops.wm.open_mainfile(filepath=str(output), use_scripts=False)
    for unused in list(bpy.data.scenes):
        if unused.name not in scene_names and not unused.objects:
            bpy.data.scenes.remove(unused)
    overview = scene('PCGP_Overview')
    for key, offset in zip(KEYS, ((-3., 0., 0.), (3., 0., 0.), (-3., 5., 0.), (3., 5., 0.))):
        inst = bpy.data.objects.new('PCGP_Overview_' + key, None)
        inst.instance_type = 'COLLECTION'
        inst.instance_collection = bpy.data.collections[records[key]['collection']]
        inst.location = offset
        overview.collection.objects.link(inst)
    world = bpy.data.worlds.new('PCGP_Overview_World'); world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.14, .18, .22, 1.)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .6
    overview.world = world
    camera = bpy.data.cameras.new('PCGP_Overview_Camera'); camera.type = 'ORTHO'; camera.ortho_scale = 15.
    cam = bpy.data.objects.new(camera.name, camera); overview.collection.objects.link(cam)
    target = Vector((0., 2.4, 1.8)); cam.location = (0., -19., 12.)
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    overview.camera = cam
    for name, position, energy, size in (('Key', (-5., -4., 12.), 3500., 8.), ('Fill', (6., 0., 8.), 2500., 7.)):
        light = bpy.data.lights.new('PCGP_Overview_' + name, 'AREA'); light.energy = energy; light.shape = 'DISK'; light.size = size
        obj = bpy.data.objects.new(light.name, light); overview.collection.objects.link(obj)
        obj.location = position; obj.rotation_euler = (target - obj.location).to_track_quat('-Z', 'Y').to_euler()
    overview.render.engine = 'BLENDER_EEVEE'
    overview.render.resolution_x, overview.render.resolution_y = 1200, 900
    overview.render.resolution_percentage = 100
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
    scene_names.append(overview.name)
    if not args.wood_only:
        from pcg_plants.formal.revise_foliage_profile import upgrade
        upgrade(manifest, rebuild_foliage=False)
        from pcg_plants.formal.material_controls import upgrade_controls
        upgrade_controls(manifest, rebuild_foliage=False)
        from pcg_plants.formal.reference_compare import upgrade as prepare_reference_comparisons
        prepare_reference_comparisons(manifest)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    if sha(source) != identity:
        raise RuntimeError('Protected curve source changed')
    receipt = {'schema': 'pcgp-formal-build.v1', 'output': str(output), 'sha256': sha(output),
               'source': str(source), 'source_sha256': identity, 'wood_only': args.wood_only,
               'groups': group_names, 'scenes': scene_names,
               'code': {p.name: sha(p) for p in HERE.parent.glob('*.py')}}
    output.with_suffix('.build.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(output), 'sha256': receipt['sha256'], 'wood_only': args.wood_only}), flush=True)


if __name__ == '__main__':
    main()
