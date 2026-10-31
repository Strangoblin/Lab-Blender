"""Bounded, read-only EEVEE evidence for the three-layer plant delivery.

Run trees first, then details against the same accepted candidate. The script
changes only disposable in-memory state, never saves a blend, and records the
saved candidate identity with the parameters and actual geometry of each image.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import html
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[2]))
sys.dont_write_bytecode = True
from pcg_plants.formal.qa_helpers import Probe, parameters, set_parameters, sockets, update

BASE = ROOT / 'Data/261018-PCG-Plants'
KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')
DEBUGS = {1: 'anchors', 2: 'carrier', 3: 'single-cluster', 4: 'white-mask', 5: 'normals'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plain(value):
    if isinstance(value, bpy.types.ID):
        return {'type': value.bl_rna.identifier, 'name': value.name}
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def objects(row):
    return {role: bpy.data.objects[row[role + '_object']] for role in ('curve', 'surface', 'foliage')}


def modifiers(row, obs):
    return {role: obs[role].modifiers[row[role + '_modifier']]
            for role in obs if row.get(role + '_modifier')}


def first_geometry_output(group):
    return next(s.name for s in group.interface.items_tree
                if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT'
                and s.socket_type == 'NodeSocketGeometry')


def record_role(obj, modifier_name, label, output=None):
    modifier = obj.modifiers[modifier_name]
    probe = Probe(obj, modifier_name)
    return probe.take(label, output or first_geometry_output(modifier.node_group))


def current_geometry(row, obs, label):
    """Observe realized geometry, so instance-only outputs are counted honestly."""
    update(*obs.values())
    record = {}
    data = {}
    for role in ('surface', 'foliage'):
        data[role] = record_role(obs[role], row[role + '_modifier'], label + '.' + role)
        mesh = data[role]
        record[role] = {'vertices': len(mesh['co']), 'faces': mesh['polygons'],
                        'finite': bool(mesh['finite']), 'digest': mesh.get('digest')}
    curve_mod = row.get('curve_modifier')
    if curve_mod and obs['curve'].modifiers.get(curve_mod):
        curve = record_role(obs['curve'], curve_mod, label + '.curve', 'Curves')
        record['curve'] = {'points': len(curve['co']),
                           'splines': len(np.unique(curve['attrs']['qa_spline'])) if 'qa_spline' in curve['attrs'] else None,
                           'digest': curve.get('digest'), 'finite': bool(curve['finite'])}
    else:
        source = obs['curve']
        record['curve'] = {'splines': len(source.data.splines),
                           'points': sum(len(s.bezier_points) if s.type == 'BEZIER' else len(s.points)
                                         for s in source.data.splines),
                           'kind': 'native author Curve'}
    fm = obs['foliage'].modifiers[row['foliage_modifier']]
    outputs = sockets(fm.node_group, 'OUTPUT')
    anchor_output = next((name for name in outputs if name.lower() in {'anchors', 'anchor points', 'hosts'}), None)
    if anchor_output:
        anchors = record_role(obs['foliage'], row['foliage_modifier'], label + '.anchors', anchor_output)
        record['foliage']['leaf_points'] = len(anchors['co'])
        record['foliage']['leaf_points_method'] = 'actual ' + anchor_output + ' output'
    else:
        identity = data['foliage']['attrs'].get('pcgp_anchor_id')
        record['foliage']['leaf_points'] = len(np.unique(identity)) if identity is not None else None
        record['foliage']['leaf_points_method'] = ('unique actual pcgp_anchor_id on realized geometry'
                                                    if identity is not None else 'not exposed by this output')
    record['actual_total_faces'] = record['surface']['faces'] + record['foliage']['faces']
    return record, data


def bounds(records):
    points = [r['co'] for r in records if len(r['co'])]
    if not points:
        raise ValueError('Cannot frame an empty preview')
    xyz = np.concatenate(points)
    if not np.isfinite(xyz).all():
        raise ValueError('Cannot frame non-finite geometry')
    return xyz.min(axis=0), xyz.max(axis=0)


def union_bounds(*boxes):
    return np.min([b[0] for b in boxes], axis=0), np.max([b[1] for b in boxes], axis=0)


def fit_camera(scene, box, view, width, height, margin=1.18):
    camera = scene.camera
    if camera is None:
        raise ValueError('Saved preview scene has no camera: ' + scene.name)
    low, high = [np.asarray(v, dtype=float) for v in box]
    center = Vector((low + high) * .5)
    diagonal = max(float(np.linalg.norm(high - low)), .1)
    direction = Vector((0., -1., .02) if view == 'front' else (1., 0., .02))
    camera.location = center + direction.normalized() * diagonal * 3.
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.type = 'ORTHO'
    camera.data.sensor_fit = 'HORIZONTAL'
    # Blender's HORIZONTAL orthographic scale is image width in world units.
    horizontal = (high[0] - low[0]) if view == 'front' else (high[1] - low[1])
    vertical = high[2] - low[2]
    camera.data.ortho_scale = max(float(horizontal), float(vertical) * width / height, .08) * margin
    camera.data.clip_start, camera.data.clip_end = .001, max(100., diagonal * 10.)


def configure(scene, samples, width, height):
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.render.film_transparent = False
    scene.render.use_stamp = False
    scene.view_settings.view_transform = 'AgX'
    if scene.eevee:
        scene.eevee.taa_render_samples = samples


@contextmanager
def inputs(modifier, values):
    before = parameters(modifier)
    set_parameters(modifier, values)
    try:
        yield
    finally:
        set_parameters(modifier, {name: before[name] for name in values})


@contextmanager
def render_visibility(obs, roles):
    before = {role: obj.hide_render for role, obj in obs.items()}
    try:
        for role, obj in obs.items():
            obj.hide_render = role not in roles
        yield
    finally:
        for role, obj in obs.items():
            obj.hide_render = before[role]


def native_state(source):
    result = []
    for spline in source.data.splines:
        if spline.type == 'BEZIER':
            result.append(('BEZIER', [(tuple(p.co), tuple(p.handle_left), tuple(p.handle_right), p.radius)
                                      for p in spline.bezier_points]))
        else:
            result.append((spline.type, [(tuple(p.co), p.radius) for p in spline.points]))
    return result


def restore_native(source, before):
    for spline, (kind, rows) in zip(source.data.splines, before):
        if kind == 'BEZIER':
            for point, (co, left, right, radius) in zip(spline.bezier_points, rows):
                point.co, point.handle_left, point.handle_right, point.radius = co, left, right, radius
        else:
            for point, (co, radius) in zip(spline.points, rows):
                point.co, point.radius = co, radius
    update(source)


def edit_native(source):
    """One visible, bounded bend and Radius edit; no topology or index changes."""
    spline = max(source.data.splines, key=lambda s: len(s.bezier_points) if s.type == 'BEZIER' else len(s.points))
    points = spline.bezier_points if spline.type == 'BEZIER' else spline.points
    for index, point in enumerate(points):
        u = index / max(len(points) - 1, 1)
        strength = max((u - .4) / .6, 0.) ** 2
        delta = Vector((.45 * strength, .12 * strength, .18 * strength))
        if spline.type == 'BEZIER':
            point.co += delta
            point.handle_left += delta
            point.handle_right += delta
        else:
            point.co = (*(Vector(point.co[:3]) + delta), point.co[3])
        point.radius *= 1. + .22 * strength
    update(source)


class Preview:
    def __init__(self, manifest, directory, args):
        self.manifest, self.directory, self.args = manifest, directory, args
        self.records = []

    def render(self, key, row, label, *, view='front', visible=('surface', 'foliage'), box=None):
        scene = bpy.data.scenes[row['scene']]
        bpy.context.window.scene = scene
        obs = objects(row)
        configure(scene, self.args.samples, self.args.width, self.args.height)
        with render_visibility(obs, set(visible)):
            stats, geometry = current_geometry(row, obs, label)
            box = box or bounds([geometry[role] for role in visible if role in geometry])
            fit_camera(scene, box, view, self.args.width, self.args.height)
            update(*obs.values())
            graph = bpy.context.evaluated_depsgraph_get()
            graph.update()
            file = self.directory / (label + '.png')
            scene.render.filepath = str(file)
            started = time.perf_counter()
            bpy.ops.render.render(write_still=True)
            item = {'tree': key, 'scene': scene.name, 'mode': label, 'view': view, 'visible': list(visible),
                    'file': file.name, 'sha256': sha(file), 'seconds': time.perf_counter() - started,
                    'camera_bounds': [v.tolist() for v in box], 'geometry': stats,
                    'parameters': {role: plain(parameters(modifier)) for role, modifier in modifiers(row, obs).items()},
                    'render': {'engine': scene.render.engine, 'view_transform': scene.view_settings.view_transform,
                               'image_size': [self.args.width, self.args.height], 'color_depth': '8',
                               'samples': self.args.samples}}
            self.records.append(item)
            print(json.dumps({'image': file.name, 'faces': stats['actual_total_faces'],
                              'leaf_points': stats['foliage']['leaf_points'], 'seconds': item['seconds']}), flush=True)
            return item

    def trees(self):
        for key in KEYS:
            row = self.manifest['recipes'][key]
            for view in ('front', 'side'):
                self.render(key, row, key + '-default-' + view, view=view)
        key, row = 'Mondstadt', self.manifest['recipes']['Mondstadt']
        obs = objects(row)
        mods = modifiers(row, obs)
        with inputs(mods['curve'], {'Trunk Seed': 19, 'Trunk Strength': .55,
                                   'Branch Seed': 53, 'Branch Strength': .35}), \
                inputs(mods['surface'], {'Surface Seed': 19, 'Surface Strength': .5}), \
                inputs(mods['foliage'], {'Foliage Seed': 53, 'Foliage Strength': .5}):
            self.render(key, row, key + '-random-front')

    def details(self):
        key, row = 'Mondstadt', self.manifest['recipes']['Mondstadt']
        obs = objects(row)
        bpy.context.window.scene = bpy.data.scenes[row['scene']]
        fm = obs['foliage'].modifiers[row['foliage_modifier']]
        for debug, name in DEBUGS.items():
            with inputs(fm, {'Debug View': debug}):
                self.render(key, row, key + '-debug-' + str(debug) + '-' + name, visible=('foliage',))
        if 'Smooth Normal' not in sockets(fm.node_group):
            raise ValueError('The formal leaf layer must expose Smooth Normal')
        for enabled in (False, True):
            with inputs(fm, {'Debug View': 0, 'Smooth Normal': enabled}):
                self.render(key, row, key + '-smooth-normal-' + ('on' if enabled else 'off'), visible=('foliage',))
        self.handdrawn()

    def handdrawn(self):
        row, key = self.manifest['handdrawn'], 'Handdrawn'
        scene = bpy.data.scenes[row['scene']]
        bpy.context.window.scene = scene
        obs = objects(row)
        source = obs['curve']
        before = native_state(source)
        try:
            _, a = current_geometry(row, obs, 'Handdrawn-before-framing')
            first = bounds([a['surface'], a['foliage']])
            edit_native(source)
            _, b = current_geometry(row, obs, 'Handdrawn-after-framing')
            box = union_bounds(first, bounds([b['surface'], b['foliage']]))
            restore_native(source, before)
            self.render(key, row, 'Handdrawn-before-edit', box=box)
            edit_native(source)
            self.render(key, row, 'Handdrawn-after-edit', box=box)
        finally:
            restore_native(source, before)


def write_index(directory, records):
    cards = ''.join('<figure><figcaption>' + html.escape(item['mode']) + '<br>' +
                    str(item['geometry']['actual_total_faces']) + ' total faces; ' +
                    str(item['geometry']['foliage']['leaf_points']) + ' leaf points</figcaption>' +
                    '<img loading="lazy" src="' + html.escape(item['file'], quote=True) + '"></figure>'
                    for item in records)
    (directory / 'index.html').write_text('<!doctype html><meta charset="utf-8">'
        '<title>Formal three-layer vegetation</title><style>body{background:#20272d;color:#edf1ef;'
        'font:15px system-ui;margin:24px}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));'
        'gap:18px}figure{margin:0}img{max-width:100%;height:auto}figcaption{min-height:42px}</style>'
        '<h1>Curve / Surface / Foliage</h1><p>EEVEE material renders. Saved candidate and exact parameters '
        'are bound in manifest.json. Debug views are independent of the production output.</p><main>' +
        cards + '</main>', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--scope', choices=('trees', 'details', 'all'), default='trees')
    parser.add_argument('--samples', type=int, default=32)
    parser.add_argument('--width', type=int, default=960)
    parser.add_argument('--height', type=int, default=1080)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise ValueError('Saved background candidate with --disable-autoexec required')
    directory = Path(args.output_dir).resolve()
    if directory.exists() or not directory.is_relative_to(BASE / 'previews'):
        raise ValueError('A fresh output directory below the plant previews directory is required')
    if not (32 <= args.width <= 1200 and 32 <= args.height <= 1200 and 1 <= args.samples <= 256):
        raise ValueError('Use 32..1200 pixel 8-bit previews and 1..256 EEVEE samples')
    candidate = Path(bpy.data.filepath).resolve()
    identity = sha(candidate)
    manifest = json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string())
    if manifest.get('wood_only'):
        raise ValueError('Three-layer material previews require a foliage candidate')
    directory.mkdir(parents=True)
    preview = Preview(manifest, directory, args)
    result = {'schema': 'pcgp-three-layer-preview.v1', 'candidate': str(candidate),
              'candidate_sha256': identity, 'reader_sha256': sha(HERE), 'scope': args.scope,
              'status': 'running', 'blend_saved': False, 'records': preview.records}
    try:
        if args.scope in {'trees', 'all'}:
            preview.trees()
        if args.scope in {'details', 'all'}:
            preview.details()
        if sha(candidate) != identity:
            raise RuntimeError('The saved candidate changed during the read-only preview')
        result['status'] = 'complete'
    except Exception:
        result['status'], result['error'] = 'failed', traceback.format_exc()
        raise
    finally:
        result['candidate_disk_unchanged'] = sha(candidate) == identity
        (directory / 'manifest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, default=plain), encoding='utf-8')
        write_index(directory, preview.records)
    print(json.dumps({'directory': str(directory), 'images': len(preview.records), 'scope': args.scope,
                      'candidate_sha256': identity}), flush=True)


if __name__ == '__main__':
    main()
