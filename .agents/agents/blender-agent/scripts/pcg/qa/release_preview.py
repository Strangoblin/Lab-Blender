"""Render the four final saved scenes read-only; no generator imports."""
import argparse
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.scene import aim_camera, union_bounds
from pcg.core.mesh import mesh_record

ROOT = project_root()
SCENES = ('PCG_Modular_release', 'PCG_Houses', 'PCG_Apartments', 'PCG_Towers')


def main():
    import bpy
    from mathutils import Vector
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--scenes', nargs='+', choices=SCENES, default=SCENES)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    source = resolve_project_path(args.candidate, ROOT)
    requested_report = resolve_project_path(args.report, ROOT)
    report_root = next((folder for folder in ('Data/261006-PCG/reports/refactor-step6',
        'Data/261006-PCG/reports/batch3-integration',
        'Data/261006-PCG/reports/showcase-normalization') if requested_report.is_relative_to(ROOT/folder)), None)
    if report_root is None:
        raise ValueError('Release preview requires an accepted release report scope')
    report = output_path(args.report, root=ROOT, allowed_root=report_root)
    directory = report.with_suffix('')
    if directory.exists():
        raise FileExistsError(directory)
    directory.mkdir(parents=True)
    before = file_record(source)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
    original_scenes = sorted(scene.name for scene in bpy.data.scenes)
    images = []
    for name in args.scenes:
        scene = bpy.data.scenes[name]
        bpy.context.window.scene = scene
        graph = bpy.context.evaluated_depsgraph_get(); graph.update()
        snapshots = []
        for obj in scene.objects:
            if obj.get('pcg_recipe_id') is None and not obj.get('pcg_showcase_label'):
                continue
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
            mesh.transform(obj.matrix_world)
            snapshots.append(mesh)
        bounds = union_bounds(mesh_record(mesh)['bounds'] for mesh in snapshots)
        center = Vector([(bounds[0][axis] + bounds[1][axis]) / 2 for axis in range(3)])
        span = max(bounds[1][axis] - bounds[0][axis] for axis in range(3))
        scratch = bpy.data.scenes.new('__Final_Render_' + name)
        bpy.context.window.scene = scratch
        scratch.render.engine = 'BLENDER_EEVEE'
        if hasattr(scratch, 'eevee') and hasattr(scratch.eevee, 'taa_render_samples'):
            scratch.eevee.taa_render_samples = 32
        scratch.render.resolution_x = 1200; scratch.render.resolution_y = 900
        scratch.render.resolution_percentage = 100
        scratch.view_settings.view_transform = 'AgX'
        world = bpy.data.worlds.new('__Final_World_' + name); world.use_nodes = True
        world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.32, 0.38, 0.48, 1)
        world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.7
        scratch.world = world
        for index, mesh in enumerate(snapshots):
            obj = bpy.data.objects.new('__Final_Render_' + str(index), mesh)
            scratch.collection.objects.link(obj)
        camera_data = bpy.data.cameras.new('__Final_Camera'); camera_data.type = 'ORTHO'
        camera = bpy.data.objects.new('__Final_Camera', camera_data); scratch.collection.objects.link(camera)
        direction = (0., -1.8, 1.65) if scene.get('pcg_showcase_policy') else (1.25, -1.6, 1.15)
        camera.location = center + Vector(direction).normalized() * span * 3
        aim_camera(camera, center)
        inv = camera.rotation_euler.to_matrix().transposed()
        projected = [inv @ (Vector(corner) - center) for corner in product(*zip(bounds[0], bounds[1]))]
        xspan = max(p.x for p in projected) - min(p.x for p in projected)
        yspan = max(p.y for p in projected) - min(p.y for p in projected)
        camera_data.ortho_scale = max(xspan, yspan * 1200 / 900) * 1.2
        camera_data.clip_end = max(10000, span * 20); scratch.camera = camera
        sun_data = bpy.data.lights.new('__Final_Sun', 'SUN'); sun_data.energy = 3
        sun_data.angle = 0.12
        sun = bpy.data.objects.new('__Final_Sun', sun_data); scratch.collection.objects.link(sun)
        sun.rotation_euler = (0.35, -0.45, -0.5)
        path = directory / (name + '.png'); scratch.render.filepath = str(path)
        scratch.render.image_settings.file_format = 'PNG'; scratch.render.film_transparent = False
        bpy.ops.render.render(write_still=True, scene=scratch.name)
        images.append({'scene': name, 'image': file_record(path),
            'samples': sum(obj.get('pcg_recipe_id') is not None for obj in scene.objects),
            'labels': sum(bool(obj.get('pcg_showcase_label')) for obj in scene.objects), 'bounds': bounds})
        bpy.context.window.scene = scene
        objects = list(scratch.objects)
        bpy.data.scenes.remove(scratch)
        for obj in objects:
            if obj.users == 0:
                bpy.data.objects.remove(obj)
        for mesh in snapshots:
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        print('__FINAL_PREVIEW__', name, flush=True)
    if file_record(source) != before:
        raise RuntimeError('Read-only preview changed candidate')
    write_json(report, {'schema': 'pcg.release-preview/v1', 'candidate': before,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'saved_blend': False,
        'scenes': original_scenes, 'images': images, 'renderer': file_record(__file__),
        'scope': 'Requested final scene layouts. Actual observation is a separate receipt; accepted style/geometry approval is reused.'})


if __name__ == '__main__':
    main()
