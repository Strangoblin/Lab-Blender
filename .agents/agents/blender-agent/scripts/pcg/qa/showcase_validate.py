"""Read back normalized saved examples; no showcase-writer imports or edits."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.mesh import mesh_record
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import parameters
from pcg.qa.integration_validate import dependency_snapshot

ROOT = project_root()
# Confirmed display sets, independent of writer constants and its receipt.
DISPLAY_SETS = {'PCG_Houses': {1, 2, 3, 4, 5, 13},
                'PCG_Apartments': {0, 6, 7, 12, 14, 15},
                'PCG_Towers': {8, 9, 10, 11, 16, 17}}
DISPLAY_TYPES = {recipe_id: category for category, name in enumerate(DISPLAY_SETS)
                 for recipe_id in DISPLAY_SETS[name]}


def main():
    import bpy
    from mathutils import Vector
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--build', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source = resolve_project_path(args.candidate, ROOT)
    build_path = resolve_project_path(args.build, ROOT)
    build = read_json(build_path)
    identity = file_record(source)
    if identity['sha256'] != build['candidate']['sha256'] or identity['bytes'] != build['candidate']['bytes']:
        raise ValueError('Candidate bytes differ from the build receipt')
    report = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/showcase-normalization')
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=True)
    errors, samples, scene_bounds = [], [], {}
    if bpy.context.scene.name != 'PCG_Modular_release':
        errors.append('wrong_default_scene')
    if dependency_snapshot(['PCG_Building_Modular_v2']) != build['native_dependencies']:
        errors.append('native_dependency_changed')
    expected_scenes = {'PCG_Modular_release': 18, 'PCG_Houses': 6, 'PCG_Apartments': 6, 'PCG_Towers': 6}
    if set(bpy.data.scenes.keys()) != set(expected_scenes):
        errors.append('scene_set_changed')
    by_scene = {}
    for row in build['samples']:
        by_scene.setdefault(row['scene'], []).append(row)
    for name, count in expected_scenes.items():
        scene = bpy.data.scenes[name]
        bpy.context.window.scene = scene
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        objects = [obj for obj in scene.objects if obj.get('pcg_recipe_id') is not None]
        if len(objects) != count or {obj.name for obj in objects} != {row['object'] for row in by_scene[name]}:
            errors.append('saved_bindings/'+name)
        expected_ids = set(range(18)) if name == 'PCG_Modular_release' else DISPLAY_SETS[name]
        if {obj['pcg_recipe_id'] for obj in objects} != expected_ids:
            errors.append('display_recipe_set/'+name)
        labels = [obj for obj in scene.objects if obj.get('pcg_showcase_label')]
        if len(labels) != (3 if name == 'PCG_Modular_release' else 1):
            errors.append('category_labels/'+name)
        scene_bounds[name] = []
        for row in by_scene[name]:
            obj = scene.objects[row['object']]
            mod = next(mod for mod in obj.modifiers if mod.type == 'NODES')
            reasons = []
            display_type = DISPLAY_TYPES[row['recipe_id']]
            if row['category'] != display_type or obj.get('pcg_showcase_category') != display_type:
                reasons.append('display_category')
            if parameters(mod) != row['parameters'] or obj['pcg_recipe_id'] != row['recipe_id']:
                reasons.append('parameters_or_route')
            prior = row['before']['parameters']
            actual = parameters(mod)
            for key in ('Building Type', 'Style', 'Typology', 'Surface Seed', 'Structure Seed'):
                if actual[key] != prior[key]:
                    reasons.append('classification_or_seed/'+key)
            if row['recipe_id'] >= 12 and actual != prior:
                reasons.append('fixed_parameters_changed')
            if any(abs(obj.scale[k]-row['scale'][k]) > 1e-5 or abs(obj.location[k]-row['location'][k]) > 1e-4 for k in range(3)):
                reasons.append('saved_transform')
            if abs(max(obj.scale)-min(obj.scale)) > 1e-6 or min(obj.scale) <= 0:
                reasons.append('nonuniform_scale')
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
            try:
                local = mesh_record(mesh)
                local.pop('catalogue', None)
                if local != row['local_mesh']:
                    reasons.append('local_geometry_or_material_changed')
                points = [obj.matrix_world @ Vector(corner) for corner in obj.evaluated_get(graph).bound_box]
                bounds = [[min(v[k] for v in points) for k in range(3)], [max(v[k] for v in points) for k in range(3)]]
                height = bounds[1][2]-bounds[0][2]
                target_height = (9., 18., 65.)[display_type]
                center = [(bounds[0][k]+bounds[1][k])/2 for k in range(2)]
                target_y = (0., 65., 140.)[display_type] if name == 'PCG_Modular_release' else 0.
                if abs(height-target_height) > 2e-4 or abs(bounds[0][2]) > 2e-4:
                    reasons.append('height_or_ground_alignment')
                if abs(center[1]-target_y) > 2e-4:
                    reasons.append('category_row')
                scene_bounds[name].append({'recipe_id': row['recipe_id'], 'bounds': bounds, 'center': center})
            finally:
                bpy.data.meshes.remove(mesh)
            samples.append({'scene': name, 'recipe_id': row['recipe_id'], 'height': height,
                            'uniform_scale': list(obj.scale), 'passed': not reasons, 'errors': reasons})
            errors.extend(name+'/'+str(row['recipe_id'])+'/'+reason for reason in reasons)
        bounds = scene_bounds[name]
        for i, first in enumerate(bounds):
            for second in bounds[i+1:]:
                a, b = first['bounds'], second['bounds']
                if all(min(a[1][k], b[1][k])-max(a[0][k], b[0][k]) > 1e-4 for k in (0, 1)):
                    errors.append('display_overlap/'+name+'/'+str(first['recipe_id'])+'/'+str(second['recipe_id']))
    for expected in build['protected']:
        if file_record(ROOT/expected['path']) != expected:
            errors.append('protected_file_changed/'+expected['path'])
    write_json(report, {'schema': 'pcg.showcase-normalization-qa/v1', 'passed': not errors,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'candidate': identity,
        'build': file_record(build_path), 'reader': file_record(__file__),
        'samples': samples, 'layout': scene_bounds, 'errors': errors,
        'scope': '36 saved bindings, local geometry/material identity, same-category heights, ground alignment, rows, spacing, seed preservation and native dependency identity. No historical state matrix rerun.'})
    print('__SHOWCASE_QA__', {'passed': not errors, 'samples': len(samples), 'errors': errors}, flush=True)
    if errors:
        raise RuntimeError('Saved showcase checks failed')


if __name__ == '__main__':
    main()
