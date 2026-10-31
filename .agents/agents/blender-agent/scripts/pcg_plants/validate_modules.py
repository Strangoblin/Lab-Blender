"""Read-only, saved-file equivalence checks for the plant module refactor.

The two candidates are opened sequentially. No builder or stage implementation
is imported. Every sample routes a public output through the existing reader,
then signs geometry, named attributes, UVs, materials and actual corner normals.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import assign_parameters, parameters, interface_inventory
from pcg_plants.validate_reverse import route, record_mesh
from pcg_plants.verify_camera_revision import tree_signature, mesh_signature

KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')
OUTPUTS = ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts',
           'Trunk', 'Boughs', 'Twigs', 'Crown Hosts', 'Family Instances')
STAGES = {'Controls', 'Sources', 'Deform', 'WoodSurface', 'CrownDistribution',
          'FoliageSurface', 'Assembly'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
        separators=(',', ':'), ensure_ascii=False).encode('utf-8')).hexdigest()


def array_hash(values):
    return hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


def cases():
    wood = ('Skeleton Curves', 'Stems', 'Foliage', 'Hosts', 'Crown Hosts')
    yield 'reference', {}, OUTPUTS
    for age in (.2, .7):
        yield 'growth-' + str(age), {'Growth': age}, ('Geometry',) + wood
    yield 'empty-growth', {'Growth': 0.}, ('Geometry',)
    for seed, strength in ((19, .6), (101, .8)):
        yield 'auto-' + str(seed), {'Trunk Seed': seed, 'Trunk Variation': strength}, wood
    for form in ('Reference', 'Swept', 'S-Curve', 'Low Fork', 'High Fork'):
        yield 'form-' + form, {'Trunk Form': form, 'Trunk Seed': 53,
                              'Trunk Variation': .6}, ('Skeleton Curves', 'Stems', 'Foliage')
    yield 'branch-density', {'Branch Seed': 23, 'Branch Variation': .6,
                            'Branch Density': .65}, wood
    yield 'crown-density', {'Foliage Seed': 43, 'Foliage Variation': .6,
                           'Foliage Density': .65}, wood
    yield 'combined', {'Growth': .7, 'Trunk Seed': 101, 'Trunk Variation': .6,
        'Branch Seed': 23, 'Branch Variation': .6, 'Branch Density': .8,
        'Foliage Seed': 43, 'Foliage Variation': .6, 'Foliage Density': .8,
        'Height Scale': 1.15, 'Width Scale': .85, 'Trunk Scale': 1.1,
        'Foliage Scale': 1.1, 'Source Shape': .6, 'Source Profile': .25,
        'Smooth Normal': True}, ('Geometry', 'Stems', 'Foliage', 'Hosts', 'Family Instances')
    yield 'circle-profile', {'Source Profile': 0.}, ('Stems',)
    for view in ('Flat Color', 'Silhouette', 'Normals', 'Carrier'):
        yield 'debug-' + view, {'Debug View': view}, ('Geometry',)
    for view in ('Trunk', 'Boughs', 'Twigs', 'Foliage', 'Crown Groups'):
        yield 'structure-' + view, {'Structure View': view}, ('Geometry',)
    for layer in ('Trunk', 'Boughs', 'Twigs', 'Foliage'):
        yield 'hide-' + layer, {'Show ' + layer: False}, ('Geometry',)


def sample(obj, state, output):
    mod = obj.modifiers['Growth Tree']
    original, defaults = mod.node_group, parameters(mod)
    clone = original.copy()
    try:
        route(clone, output)
        mod.node_group = clone
        assign_parameters(mod, state, defaults=False)
        actual = parameters(mod)
        obj.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        try:
            record = record_mesh(mesh)
            # Position/triangles/UV are signed by record_mesh; edges, every
            # supported named attribute and shading add separate comparisons.
            poly_material = np.empty(len(mesh.polygons), dtype=np.int32)
            poly_smooth = np.empty(len(mesh.polygons), dtype=np.int32)
            mesh.polygons.foreach_get('material_index', poly_material)
            mesh.polygons.foreach_get('use_smooth', poly_smooth)
            normals = np.empty(len(mesh.corner_normals) * 3, dtype=np.float32)
            mesh.corner_normals.foreach_get('vector', normals)
            result = {'geometry': record['public']['geometry_sha256'],
                'counts': {name: record['public'][name]
                           for name in ('vertices', 'edges', 'triangles', 'polygons')},
                'finite': record['public']['coordinates_finite'],
                'edges': array_hash(record['edges']),
                'attributes': record['public']['attributes'],
                'uv_layers': record['public']['uv_layers'],
                'materials': [m.name if m else None for m in mesh.materials],
                'polygon_material': array_hash(poly_material),
                'polygon_smooth': array_hash(poly_smooth),
                'corner_normals': array_hash(normals),
                'parameters': actual}
            result['signature'] = digest(result)
            return result
        finally:
            evaluated.to_mesh_clear()
    finally:
        mod.node_group = original
        assign_parameters(mod, defaults, defaults=False)
        obj.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.data.node_groups.remove(clone)


def hierarchy(tree):
    records, pending, seen = [], [tree], set()
    while pending:
        current = pending.pop()
        if current.as_pointer() in seen:
            continue
        seen.add(current.as_pointer())
        children = [n.node_tree for n in current.nodes
                    if n.type == 'GROUP' and n.node_tree is not None]
        records.append({'name': current.name, 'nodes': len(current.nodes),
            'stage': current.get('pg_module_stage'),
            'version': current.get('pg_module_contract_version'),
            'inputs': sum(s.item_type == 'SOCKET' and s.in_out == 'INPUT'
                          for s in current.interface.items_tree),
            'children': [c.name for c in children],
            'invalid_links': sum(not link.is_valid for link in current.links)})
        pending.extend(children)
    return records


def capture(path, only_keys):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    registry_text = bpy.data.texts['PGR_Registry.json'].as_string()
    recipes = json.loads(registry_text)['recipes']
    result = {'registry_sha256': hashlib.sha256(registry_text.encode()).hexdigest(),
        'raw_meshes': {m.name: mesh_signature(m) for m in bpy.data.meshes},
        'materials': {m.name: tree_signature(m.node_tree) if m.node_tree else None
                      for m in bpy.data.materials},
        'images': {}, 'objects': {}, 'assets': {}}
    for image in bpy.data.images:
        pixels = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(pixels)
        result['images'][image.name] = {'source': image.source,
            'size': list(image.size), 'pixels': array_hash(pixels),
            'packed': [hashlib.sha256(bytes(p.packed_file.data)).hexdigest()
                       for p in image.packed_files]}
    for obj in bpy.data.objects:
        if obj.modifiers.get('Growth Tree'):
            result['objects'][obj.name] = parameters(obj.modifiers['Growth Tree'])
    for key in only_keys:
        recipe = recipes[key]
        bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
        obj = bpy.data.objects[recipe['object']]
        mod = obj.modifiers['Growth Tree']
        defaults = recipe['defaults']
        samples = {}
        for label, changes, outputs in cases():
            state = dict(defaults, **changes)
            for output in outputs:
                samples[label + ' / ' + output] = sample(obj, state, output)
        # Keep the user's saved tuning as an explicit additional state.
        samples['user-session / Geometry'] = sample(obj, result['objects'][obj.name], 'Geometry')
        result['assets'][key] = {'interface': interface_inventory(mod.node_group),
            'top_nodes': len(mod.node_group.nodes),
            'direct_groups': [n.node_tree.name for n in mod.node_group.nodes
                              if n.type == 'GROUP' and n.node_tree],
            'hierarchy': hierarchy(mod.node_group), 'samples': samples}
        print('__MODULE_CAPTURE__ ' + path.stem + ' ' + key + ' ' + str(len(samples)), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', required=True)
    parser.add_argument('--candidate')
    parser.add_argument('--report', required=True)
    parser.add_argument('--asset', action='append', choices=KEYS)
    parser.add_argument('--capture-previous', action='store_true')
    parser.add_argument('--reuse-previous')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    previous, report = [(ROOT / value).resolve() for value in (args.previous, args.report)]
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Fresh background --disable-autoexec process required')
    if report.exists() or not report.is_relative_to(ROOT / 'Data/261018-PCG-Plants/reports'):
        raise ValueError('Fresh plant report path required')
    dependencies = {str(path.relative_to(ROOT)): sha(path) for path in (
        SCRIPT, SCRIPT.with_name('validate_reverse.py'), SCRIPT.with_name('verify_camera_revision.py'),
        SCRIPT.parent.parent / 'pcg/core/rna.py', SCRIPT.parent.parent / 'pcg/core/signatures.py')}
    keys = list(args.asset or KEYS)
    if args.capture_previous:
        protected = sha(previous)
        result = {'schema': 'pcg-plants.module-probe-cache.v1',
            'previous': str(previous), 'previous_sha256': protected,
            'reader_dependencies': dependencies, 'keys': keys,
            'capture': capture(previous, keys), 'saved_blend': False}
        if sha(previous) != protected:
            raise RuntimeError('Previous input changed during capture')
        report.parent.mkdir(parents=True, exist_ok=True)
        with report.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
        print('__MODULE_PREVIOUS_CAPTURED__ ' + str(report), flush=True)
        return
    if not args.candidate:
        raise ValueError('--candidate required for comparison')
    candidate = (ROOT / args.candidate).resolve()
    protected = {str(p): sha(p) for p in (previous, candidate)}
    started = time.time()
    cache_identity = None
    if args.reuse_previous:
        cache_path = (ROOT / args.reuse_previous).resolve()
        cache_identity = {'path': str(cache_path), 'sha256': sha(cache_path)}
        cache = json.loads(cache_path.read_text(encoding='utf-8'))
        if (cache.get('schema') != 'pcg-plants.module-probe-cache.v1'
                or cache.get('previous_sha256') != protected[str(previous)]
                or cache.get('reader_dependencies') != dependencies or cache.get('keys') != keys):
            raise RuntimeError('Previous capture identity/reader/scope mismatch')
        before = cache['capture']
    else:
        before = capture(previous, keys)
    after = capture(candidate, keys)
    checks = []
    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
    for section in ('registry_sha256', 'raw_meshes', 'materials', 'images', 'objects'):
        check('unchanged.' + section, before[section] == after[section])
    for key, old in before['assets'].items():
        new = after['assets'][key]
        check(key + '.public_interface_exact', old['interface'] == new['interface'])
        check(key + '.managed_top_level', new['top_nodes'] <= 15 and len(new['direct_groups']) >= 6,
              {'before': old['top_nodes'], 'after': new['top_nodes'], 'groups': new['direct_groups']})
        stages = {r['stage'] for r in new['hierarchy'] if r['stage']}
        check(key + '.all_semantic_stages', STAGES <= stages, sorted(stages))
        check(key + '.valid_nested_links', all(r['invalid_links'] == 0 for r in new['hierarchy']))
        deform = {r['name'] for r in new['hierarchy'] if r['stage'] == 'Deform'}
        refs = [child for row in new['hierarchy'] for child in row['children'] if child in deform]
        check(key + '.one_shared_deformer', len(deform) == 1 and len(refs) >= 2, refs)
        for label, a in old['samples'].items():
            b = new['samples'][label]
            changed = [name for name in a if a[name] != b[name]]
            check(key + '.equivalent.' + label, not changed, changed)
    for path, expected in protected.items():
        check('unchanged_file.' + Path(path).name, sha(path) == expected)
    if cache_identity:
        check('previous_capture_file_unchanged', sha(cache_identity['path']) == cache_identity['sha256'])
    passed = all(row['passed'] for row in checks)
    result = {'schema': 'pcg-plants.module-equivalence.v1',
        'candidate': str(candidate), 'candidate_sha256': protected[str(candidate)],
        'previous': str(previous), 'previous_sha256': protected[str(previous)],
        'reader_sha256': sha(SCRIPT), 'saved_blend': False, 'passed': passed,
        'reader_dependencies': dependencies, 'reused_previous_capture': cache_identity,
        'seconds': time.time() - started, 'checks': checks,
        'previous_capture': before, 'candidate_capture': after,
        'scope': 'Finite exact saved-output equivalence, including all ten public outputs, growth, seed layers, profiles, menus, debug, visibility, UV/material/normal/attribute identity and user tuning. No new tree-form or surface-quality claim.'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print('__MODULE_QA__ %d/%d' % (sum(c['passed'] for c in checks), len(checks)), flush=True)
    if not passed:
        raise RuntimeError('Module equivalence failed: ' + str(report))


if __name__ == '__main__':
    main()
