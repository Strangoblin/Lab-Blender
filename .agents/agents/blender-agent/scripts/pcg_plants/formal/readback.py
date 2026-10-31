"""Small fresh-process publication readback; no builder imports or blend save."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import bpy


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    path = Path(bpy.data.filepath)
    report = Path(args.report)
    if not bpy.app.background or path.name != 'PCG-Plants.blend' or report.exists():
        raise ValueError('Published file in background and fresh report required')
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    identity = digest(path)
    release = json.loads((report.parent / 'release.json').read_text(encoding='utf-8'))
    manifest = json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string())
    checks, layers = [], {}

    def check(label, passed):
        checks.append({'name': label, 'passed': bool(passed)})

    check('same_bytes_as_validated_and_recovery', identity == release['sha256'] == digest(Path(release['recovery'])))
    check('six_scenes', len(bpy.data.scenes) == 6)
    check('declared_leaf_asset_contract', manifest['leaf_assets'] in {
        'original-case-meshes-uv-atlas-proxy-normals',
        'octa-cards-6v-12e-3q-original-case-atlases',
        'reference-cases-original-handdrawn-octa'})
    for key, row in dict(manifest['recipes'], Handdrawn=manifest['handdrawn']).items():
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        tree = bpy.data.collections[row['collection']]
        check(key + '.asset_collection', bool(tree.asset_data))
        trio = {role: bpy.data.objects[row[role + '_object']] for role in ('curve', 'surface', 'foliage')}
        check(key + '.three_roles_inside_collection', all(obj.name in tree.all_objects and obj.get('pcgp_role') == role for role, obj in trio.items()))
        layers[key] = {}
        for role in ('surface', 'foliage'):
            obj = trio[role]
            modifier = obj.modifiers[row[role + '_modifier']]
            port = next(s for s in modifier.node_group.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT' and s.name == 'Curve')
            inputs = getattr(getattr(modifier, 'properties', None), 'inputs', None)
            value = getattr(inputs, port.identifier).value if inputs is not None else modifier.get(port.identifier)
            check(key + '.' + role + '.local_curve_reference', value == trio['curve'])
            bpy.context.view_layer.update()
            evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            mesh = evaluated.to_mesh()
            try:
                layers[key][role] = {'vertices': len(mesh.vertices), 'faces': len(mesh.polygons),
                                     'stages': [n.node_tree.name for n in modifier.node_group.nodes if n.type == 'GROUP']}
                check(key + '.' + role + '.nonempty', len(mesh.polygons) > 0)
            finally:
                evaluated.to_mesh_clear()
    images = [i for i in bpy.data.images if i.source == 'FILE' and i.users]
    packed_hashes={__import__('hashlib').sha256(bytes(i.packed_file.data)).hexdigest()
                   for i in images if i.packed_file}
    check('four_original_packed_atlases', len(packed_hashes) >= 4 and all(i.packed_file for i in images))
    for key,row in manifest.get('comparisons',{}).items():
        original=bpy.data.collections[row['collection']]
        asset=bpy.data.collections[manifest['recipes'][key]['collection']]
        check(key+'.genuine_original_pair', all(bpy.data.objects[row[r+'_object']].get('pcgp_role')=='genuine-original-'+r for r in ('wood','foliage')))
        check(key+'.originals_excluded_from_product', all(bpy.data.objects[row[r+'_object']].name not in asset.all_objects for r in ('wood','foliage')))
    check('custom_leaf_library_not_in_delivery', not any(i.name.startswith('PCGL_') for i in images))
    check('five_explicit_tools', all(name in bpy.data.texts for name in ('Apply_Editable_Curve.py', 'Restore_Program_Curve.py', 'Export_Editable_Curve.py', 'Use_Active_Curve.py', 'Rebind_Foliage.py')))
    check('disk_unchanged', digest(path) == identity)
    result = {'schema': 'pcgp-formal-readback.v1', 'path': str(path), 'sha256': identity,
              'checks': checks, 'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'layers': layers, 'scenes': list(bpy.data.scenes.keys()), 'objects': len(bpy.data.objects),
              'node_groups': len(bpy.data.node_groups), 'images': [i.name for i in images], 'blend_saved': False}
    report.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'passed': result['passed'], 'total': result['total'], 'sha256': identity}))
    if result['passed'] != result['total']:
        raise RuntimeError('Published readback failed')


if __name__ == '__main__':
    main()
