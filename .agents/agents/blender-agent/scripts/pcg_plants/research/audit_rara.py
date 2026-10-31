"""Read-only RARA source audit. Run via Blender --factory-startup --disable-autoexec.

No .blend save operator, source script execution, or external asset mutation.
"""
import bpy
import json
import os
import sys
import hashlib
import traceback
from pathlib import Path
from collections import Counter

REPO = Path(__file__).resolve().parents[6]
REPORTS = (REPO / 'Data/261018-PCG-Plants/reports').resolve()
OUT = Path(os.environ.get('PCGPT_RARA_REPORT_DIR', str(REPORTS / 'foliage-cluster-research-20261018'))).expanduser()
OUT = (OUT if OUT.is_absolute() else REPO / OUT).resolve()
SOURCE = Path(os.environ.get('PCGPT_RARA_SOURCE_DIR', str(Path.home() / 'Downloads' / '\u0052\u0041\u0052\u0041\u7684\u7ec8\u6781\u4eff\u539f\u795e\u690d\u7269')))


def prepare_output(sources):
    """Fail before opening a reference if the fresh output directory is unsafe."""
    if not REPORTS.is_relative_to(REPO) or not OUT.is_relative_to(REPORTS) or OUT == REPORTS:
        raise ValueError('PCGPT_RARA_REPORT_DIR must be a new directory below Data/261018-PCG-Plants/reports')
    if not sources:
        raise FileNotFoundError(f'No .blend references in {SOURCE}')
    planned = [OUT / ('rara-tree-audit.json' if p.stat().st_size > 10000000 else 'rara-dot-audit.json') for p in sources]
    if len(set(planned)) != len(planned):
        raise ValueError('Reference inventory would create duplicate report names')
    if OUT.exists() or OUT.is_symlink() or any(p.exists() or p.is_symlink() for p in planned):
        raise FileExistsError('Refusing to replace an existing report directory; set PCGPT_RARA_REPORT_DIR to a fresh path')
    OUT.mkdir(parents=True, exist_ok=False)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def val(value):
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, bpy.types.ID):
        return {'id_type': type(value).__name__, 'name': value.name_full}
    try:
        return list(value)
    except TypeError:
        return str(value)


def properties(obj, exclude=()):
    result = {}
    for prop in obj.bl_rna.properties:
        key = prop.identifier
        if key in ('rna_type', 'id_data') or key in exclude or prop.type == 'COLLECTION':
            continue
        try:
            result[key] = val(getattr(obj, key))
        except Exception:
            pass
    return result


def graph(tree):
    # Exclude UI state and socket internals; retain behavior and references.
    behavior_keys={'operation','node_tree','image','attribute_name','attribute_type','uv_map','data_type','domain','mode','input_type','blend_type','vector_type','convert_from','convert_to','interpolation','extension','projection','projection_blend','transform_space','mapping','component','distribution','rotation_type','axis','pivot_axis','invert','clamp_factor','clamp_result','clamp_type','is_active_output','mute','use_clamp','use_custom_color','resolution_mode','fill_type'}
    return {
        'name': tree.name_full,
        'bl_idname': tree.bl_idname,
        'interface': [{k:v for k,v in properties(s).items() if k in {'name','identifier','in_out','socket_type','item_type','default_value','min_value','max_value','hide_value','attribute_domain'}} for s in tree.interface.items_tree] if hasattr(tree, 'interface') else [],
        'nodes': [{
            'name': n.name, 'label': n.label, 'type': n.bl_idname,
            'props': {k:v for k,v in properties(n).items() if k in behavior_keys},
            'inputs': [{'name': s.name, 'identifier': s.identifier, 'type': s.type, 'default': val(s.default_value) if hasattr(s, 'default_value') else None} for s in n.inputs],
            'outputs': [{'name': s.name, 'identifier': s.identifier, 'type': s.type} for s in n.outputs],
        } for n in tree.nodes],
        'links': [{'from': l.from_node.name, 'from_socket': l.from_socket.name, 'to': l.to_node.name, 'to_socket': l.to_socket.name} for l in tree.links],
    }


def mesh_info(mesh):
    mesh.calc_loop_triangles()
    # Connected components distinguish cards from a connected solid. Shared position
    # vertices remain separate if they were deliberately split for UV/material use.
    parent = list(range(len(mesh.vertices)))
    def root(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    for edge in mesh.edges:
        a,b = map(root, edge.vertices)
        parent[b] = a
    counts = Counter(root(v.index) for v in mesh.vertices)
    polycount = Counter(root(p.vertices[0]) for p in mesh.polygons)
    components = Counter((counts[r], polycount[r]) for r in counts)
    attrs = [{'name': a.name, 'type': a.data_type, 'domain': a.domain} for a in mesh.attributes]
    uv = []
    for layer in mesh.uv_layers:
        coords = [d.uv[:] for d in layer.data]
        uv.append({'name': layer.name, 'loops': len(coords), 'min': [min(v[i] for v in coords) for i in (0,1)] if coords else [], 'max': [max(v[i] for v in coords) for i in (0,1)] if coords else []})
    return {'name': mesh.name_full, 'vertices': len(mesh.vertices), 'edges': len(mesh.edges), 'polygons': len(mesh.polygons), 'triangles': len(mesh.loop_triangles), 'face_size_histogram': dict(Counter(len(p.vertices) for p in mesh.polygons)), 'components': [{'vertices': k[0], 'faces': k[1], 'count': n} for k,n in components.items()], 'uv_layers': uv, 'material_face_counts': dict(Counter(p.material_index for p in mesh.polygons)), 'smooth_faces': sum(p.use_smooth for p in mesh.polygons), 'has_custom_normals': mesh.has_custom_normals, 'attributes': attrs, 'materials': [m.name if m else None for m in mesh.materials]}


def run(path):
    before = sha(path)
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    d = {'source': str(path), 'source_sha256_before': before, 'reader_version': bpy.app.version_string, 'file_version': list(bpy.data.version), 'filepath_readback': bpy.data.filepath, 'autoexec_fail': bpy.app.autoexec_fail, 'scenes': [], 'collections': [], 'objects': [], 'meshes': [], 'materials': [], 'node_groups': [], 'images': [], 'texts': [], 'libraries': []}
    for scene in bpy.data.scenes:
        d['scenes'].append({'name': scene.name, 'camera': scene.camera.name if scene.camera else None, 'objects': [o.name for o in scene.objects], 'render_engine': scene.render.engine, 'frame': scene.frame_current, 'resolution': [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage]})
    for c in bpy.data.collections:
        d['collections'].append({'name': c.name, 'objects': [o.name for o in c.objects], 'children': [c.name for c in c.children], 'hide_render': c.hide_render, 'hide_viewport': c.hide_viewport})
    for o in bpy.data.objects:
        entry = {'name': o.name_full, 'type': o.type, 'data': o.data.name_full if o.data else None, 'parent': o.parent.name if o.parent else None, 'collections': [c.name for c in o.users_collection], 'location': list(o.location), 'rotation': list(o.rotation_euler), 'scale': list(o.scale), 'dimensions': list(o.dimensions), 'hide_render': o.hide_render, 'hide_viewport': o.hide_viewport, 'instance_type': o.instance_type, 'instance_collection': o.instance_collection.name if o.instance_collection else None, 'materials': [m.name if m else None for m in o.data.materials] if o.data and hasattr(o.data, 'materials') else [], 'modifiers': [properties(m) for m in o.modifiers], 'particle_systems': []}
        for ps in o.particle_systems:
            settings = properties(ps.settings)
            settings['particles_count'] = len(ps.particles)
            entry['particle_systems'].append({'name': ps.name, 'settings': settings})
        d['objects'].append(entry)
    d['meshes'] = [mesh_info(m) for m in bpy.data.meshes]
    for mat in bpy.data.materials:
        d['materials'].append({'name': mat.name_full, 'use_nodes': mat.use_nodes, 'diffuse_color': list(mat.diffuse_color), 'surface_render_method': getattr(mat, 'surface_render_method', None), 'use_transparent_shadow': getattr(mat, 'use_transparent_shadow', None), 'graph': graph(mat.node_tree) if mat.node_tree else None})
    d['node_groups'] = [graph(g) for g in bpy.data.node_groups]
    for img in bpy.data.images:
        path_abs = bpy.path.abspath(img.filepath, library=img.library)
        d['images'].append({'name': img.name_full, 'source': img.source, 'filepath': img.filepath, 'absolute': path_abs, 'exists': Path(path_abs).is_file(), 'size': list(img.size), 'channels': img.channels, 'alpha_mode': img.alpha_mode, 'packed': bool(img.packed_file), 'packed_count': len(img.packed_files), 'colorspace': img.colorspace_settings.name, 'packed_sha256': hashlib.sha256(img.packed_file.data).hexdigest() if img.packed_file else None})
    for txt in bpy.data.texts:
        body = txt.as_string()
        d['texts'].append({'name': txt.name, 'filepath': txt.filepath, 'use_module': txt.use_module, 'body': body})
    d['libraries'] = [{'name': l.name, 'filepath': l.filepath} for l in bpy.data.libraries]
    d['source_sha256_after'] = sha(path)
    tag = 'rara-tree' if path.stat().st_size > 10000000 else 'rara-dot'
    with (OUT / (tag + '-audit.json')).open('x', encoding='utf-8') as output:
        output.write(json.dumps(d, ensure_ascii=False, indent=2, default=str))
    print(json.dumps({'report': tag, 'objects': len(d['objects']), 'meshes': len(d['meshes']), 'materials': len(d['materials']), 'node_groups': len(d['node_groups']), 'source_unchanged': before == d['source_sha256_after']}, ensure_ascii=False))


sources = sorted(SOURCE.glob('*.blend'))
prepare_output(sources)
for source in sources:
    run(source)
