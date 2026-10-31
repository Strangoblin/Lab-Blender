"""Independently compare extracted foliage family data with its read-only blend.

Does not import the extractor. Validates every vertex, face, render UV and copied
vector attribute, including the measured deformation and affine transformations.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import bpy


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--components', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    contract_path = Path(args.components).resolve()
    contract = json.loads(contract_path.read_text(encoding='utf-8'))
    source = Path(contract['source'])
    source_before = sha(source)
    if source_before != contract['source_sha256']:
        raise ValueError('Source file identity differs from extraction')
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    checks, records = [], []

    def check(name, passed, details=None):
        checks.append({'name': name, 'passed': bool(passed), 'details': details})

    for asset in contract['assets']:
        obj = bpy.data.objects[asset['object']]
        mesh = obj.data
        uv_layer = next((layer for layer in mesh.uv_layers if layer.active_render), None)
        check(asset['key'] + '.render_uv_layer', uv_layer and uv_layer.name == asset['uv_layer'])
        max_vertex_error, max_uv_error, max_attr_error = 0., 0., 0.
        exact_faces, vertex_coverage, polygon_coverage, uv_pairs = True, [], [], 0
        for instance in asset['family_instances']:
            family = asset['families'][instance['family_index']]
            transform = instance['matrix']
            # Standard-library multiplication avoids matching extractor's numpy
            # implementation and Blender float32 geometry quantization.
            for local_index, source_index in enumerate(instance['source_vertex_indices']):
                rest = family['vertices'][local_index]
                delta = instance['vertex_offsets'][local_index]
                local = [rest[axis] + delta[axis] for axis in range(3)]
                rebuilt = [sum(transform[axis][column] * local[column] for column in range(3)) + transform[axis][3] for axis in range(3)]
                observed = mesh.vertices[source_index].co
                error = sum((rebuilt[axis] - observed[axis]) ** 2 for axis in range(3)) ** .5
                max_vertex_error = max(max_vertex_error, error)
                vertex_coverage.append(source_index)
            for local_index, source_index in enumerate(instance['source_polygon_indices']):
                polygon = mesh.polygons[source_index]
                rebuilt = [instance['source_vertex_indices'][index] for index in family['faces'][local_index]]
                exact_faces &= rebuilt == list(polygon.vertices)
                polygon_coverage.append(source_index)
                for local_loop, source_loop in enumerate(polygon.loop_indices):
                    expected = family['uvs'][local_index][local_loop]
                    observed = uv_layer.data[source_loop].uv
                    max_uv_error = max(max_uv_error, max(abs(expected[axis] - observed[axis]) for axis in range(2)))
                    uv_pairs += 1
            for name, values in instance.get('source_point_attributes', {}).items():
                attribute = mesh.attributes[name]
                for source_index, expected in zip(instance['source_vertex_indices'], values):
                    observed = attribute.data[source_index].vector
                    max_attr_error = max(max_attr_error, max(abs(expected[axis] - observed[axis]) for axis in range(3)))
            for name, values in instance.get('source_corner_attributes', {}).items():
                attribute = mesh.attributes[name]
                for source_index, expected in zip(instance['source_loop_indices'], values):
                    observed = attribute.data[source_index].vector
                    max_attr_error = max(max_attr_error, max(abs(expected[axis] - observed[axis]) for axis in range(3)))
        check(asset['key'] + '.all_vertices_exactly_once', sorted(vertex_coverage) == list(range(len(mesh.vertices))))
        check(asset['key'] + '.all_polygons_exactly_once', sorted(polygon_coverage) == list(range(len(mesh.polygons))))
        check(asset['key'] + '.all_faces_and_winding_exact', exact_faces)
        check(asset['key'] + '.family_reconstruction', max_vertex_error < 1e-10, max_vertex_error)
        check(asset['key'] + '.render_uv', max_uv_error < 1e-7, max_uv_error)
        check(asset['key'] + '.source_vector_attributes', max_attr_error == 0., max_attr_error)
        check(asset['key'] + '.no_whole_crown_prototype', all(len(family['vertices']) <= 23 for family in asset['families']))
        group_coverage = [component for group in asset.get('component_groups', []) for component in group['component_indices']]
        check(asset['key'] + '.component_group_coverage', sorted(group_coverage) == list(range(len(asset['family_instances']))))
        groups_match = True
        for group in asset.get('component_groups', []):
            vertex_indices = [vertex for component in group['component_indices']
                              for vertex in asset['family_instances'][component]['source_vertex_indices']]
            expected = [sum(mesh.vertices[index].co[axis] for index in vertex_indices) / len(vertex_indices) for axis in range(3)]
            groups_match &= max(abs(expected[axis] - group['pivot'][axis]) for axis in range(3)) < 1e-12
            for component in group['component_indices']:
                record = asset['family_instances'][component]
                groups_match &= record['group_id'] == group['group_id'] and record['group_pivot'] == group['pivot']
        check(asset['key'] + '.shared_group_pivots', groups_match)
        records.append({'key': asset['key'], 'components': len(asset['family_instances']),
                        'families': len(asset['families']), 'vertices_checked': len(vertex_coverage),
                        'polygons_checked': len(polygon_coverage), 'uv_loops_checked': uv_pairs,
                        'max_vertex_error': max_vertex_error, 'max_uv_error': max_uv_error,
                        'max_source_vector_attribute_error': max_attr_error,
                        'component_groups': len(asset.get('component_groups', [])),
                        'render_uv_layer': uv_layer.name})
    source_after = sha(source)
    check('source_unchanged', source_before == source_after)
    result = {'schema': 'pcg-plants-foliage-components-validation/1',
              'components': str(contract_path), 'components_sha256': sha(contract_path),
              'source': str(source), 'source_sha256': source_after,
              'validator_sha256': sha(__file__), 'assets': records,
              'checks': checks, 'passed': all(check['passed'] for check in checks),
              'check_count': len(checks), 'passed_count': sum(check['passed'] for check in checks)}
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'passed': result['passed'], 'passed_count': result['passed_count'],
                      'check_count': result['check_count'], 'assets': records}), flush=True)
    if not result['passed']:
        raise RuntimeError('Foliage extraction did not reconstruct the source')


if __name__ == '__main__':
    main()
