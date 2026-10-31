"""Incremental foliage/profile revision of an existing formal plant document.

Never rebuilds author curves or resets modifier values. The only runtime
changes are native node graphs and packed carrier meshes; Python is build-time.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Euler, Vector

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[2]))
sys.dont_write_bytecode = True
from pcg.core.rna import assign_parameters
from pcg_plants.formal.build import parameters
from pcg_plants.formal.assets import attr

REVISION = 'foliage-profile-v3'
CARD_VERTICES = ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))
CARD_FACES = ((0,2,1,3),(0,4,1,5),(2,4,3,5))


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def add_radius_profile(root):
    """Clone only the shared Surface root and its profile stage.

    The encoder deliberately retains its original linear reference. Replacing
    both encoder and decoder would cancel the artist's new profile entirely.
    """
    old_name = root.name
    old_stage = next(n.node_tree for n in root.nodes
                     if n.type == 'GROUP' and n.node_tree.get('pcgp_role') == 'ResampleProfile')
    if old_stage.nodes.get('Radius Profile'):
        return root, old_stage
    root.name = old_name + '__BeforeProfileV3'
    clone = root.copy()
    clone.name = old_name
    stage_name = old_stage.name
    old_stage.name = stage_name + '__BeforeProfileV3'
    stage = old_stage.copy()
    stage.name = stage_name
    for n in clone.nodes:
        if n.type == 'GROUP' and n.node_tree == old_stage:
            n.node_tree = stage
    root.use_fake_user = False
    old_stage.use_fake_user = False
    clone.use_fake_user = stage.use_fake_user = True
    nodes, links = stage.nodes, stage.links
    target = nodes['Math.015'].inputs[1]
    old_link = target.links[0]
    if old_link.from_node != nodes['Math.014']:
        raise ValueError('Unexpected user-edited surface profile: ' + old_link.from_node.name)
    profile = nodes.new('ShaderNodeFloatCurve')
    profile.name = 'Radius Profile'
    profile.label = 'Radius Profile | root 0 -> tip 1'
    profile.width = 360.
    profile.location = (100., 380.)
    profile.inputs['Factor'].default_value = 1.
    profile.mapping.initialize()
    profile.mapping.use_clip = False
    points = profile.mapping.curves[0].points
    points[0].location = (0., 1.)
    points[-1].location = (1., .08)
    for p in points: p.handle_type = 'VECTOR'
    profile.mapping.update()
    links.new(nodes['Math.011'].outputs[0], profile.inputs['Value'])
    positive = nodes.new('ShaderNodeMath')
    positive.name = 'Nonnegative Radius Profile'
    positive.label = 'Negative profile values become zero'
    positive.operation = 'MAXIMUM'
    positive.inputs[1].default_value = 0.
    positive.location = (510., 330.)
    links.new(profile.outputs['Value'], positive.inputs[0])
    links.new(positive.outputs[0], target)
    # Remove only the now-unused linear decoder nodes in the new clone.
    for name in ('Math.014', 'Math.013'):
        if not any(s.is_linked for s in nodes[name].outputs): nodes.remove(nodes[name])
    stage['pcgp_radius_profile'] = 'Radius Profile'
    stage.description = ('Artist Radius Profile F(u), clamped nonnegative. '
                         'World length * .025 * F(u) * native Radius, exactly once.')
    clone['pcgp_radius_profile_group'] = stage.name
    return clone, stage


def make_octa_cards(obj):
    """Six shared tips, twelve edges, three perpendicular diamond quads.

    Each original variant keeps its anchor, frame, measured scale and atlas
    crop. Its carrier topology is replaced uniformly; original mesh data is
    retained as a recoverable source, never mislabelled as the new topology.
    """
    original = obj.data
    if original.get('pcgp_carrier_topology') == '6v-12e-3q':
        return float(obj['pcgp_prototype_span'])
    owners = np.array([v.value for v in original.attributes['pcgp_prototype_index'].data])
    coords = np.array([v.co[:] for v in original.vertices])
    frames = original.attributes['pcgp_prototype_frame']
    variants = sorted(set(int(v) for v in owners))
    positions, faces, uv_rects, ids, rotations, normals = [], [], [], [], [], []
    spans = []
    uv = original.uv_layers['uv_0']
    polygons_by_group = {i: [] for i in variants}
    for p in original.polygons:
        polygons_by_group[int(owners[p.vertices[0]])].append(p)
    for identity in variants:
        indices = np.flatnonzero(owners == identity)
        euler = tuple(frames.data[int(indices[0])].vector)
        frame = Euler(euler).to_matrix()
        canonical = coords[indices] @ np.asarray(frame)
        extent = np.ptp(canonical, axis=0)
        diameter = max(.03, float(np.sqrt(max(extent[0], extent[1], .01) * max(extent[2], .01))))
        spans.append(diameter)
        points = [frame @ (Vector(v) * diameter * .5) for v in CARD_VERTICES]
        base = len(positions)
        positions.extend(tuple(v) for v in points)
        normals.extend(tuple(frame @ Vector(v)) for v in CARD_VERTICES)
        rotations.extend([euler] * 6)
        ids.extend([identity] * 6)
        source_uv = np.asarray([uv.data[i].uv[:] for p in polygons_by_group[identity] for i in p.loop_indices])
        lo, hi = source_uv.min(axis=0), source_uv.max(axis=0)
        if np.any(hi - lo < 1e-8): raise ValueError('Degenerate atlas crop for ' + obj.name)
        rect = ((lo[0],lo[1]),(hi[0],lo[1]),(hi[0],hi[1]),(lo[0],hi[1]))
        for face in CARD_FACES:
            faces.append(tuple(base + i for i in face))
            uv_rects.extend(rect)
    mesh = bpy.data.meshes.new(obj.name + '__OctaCards')
    mesh.from_pydata(positions, [], faces)
    attr(mesh, 'pcgp_prototype_index', ids, 'INT')
    attr(mesh, 'pcgp_prototype_frame', rotations, 'FLOAT_VECTOR')
    attr(mesh, 'pcgp_prototype_normal', normals, 'FLOAT_VECTOR')
    for name in ('uv_0',):
        layer = mesh.uv_layers.new(name=name)
        layer.data.foreach_set('uv', np.asarray(uv_rects).ravel())
    mesh.uv_layers.active_index = 0
    mesh.uv_layers['uv_0'].active_render = True
    for material in original.materials: mesh.materials.append(material)
    mesh['pcgp_carrier_topology'] = '6v-12e-3q'
    mesh['pcgp_original_mesh'] = original.name
    original.use_fake_user = True
    obj.data = mesh
    obj['pcgp_carrier_topology'] = '6v-12e-3q'
    obj['pcgp_original_mesh'] = original.name
    # Re-measure useful area with the actual reused B-mask and new UVs.
    from pcg_plants.formal.reference_assets import _mask_coverage
    image = bpy.data.images[obj['pcgp_atlas']]
    coverage = _mask_coverage(mesh, image, ids, len(variants))
    effective = float(np.median(np.asarray(spans) * np.sqrt(coverage)))
    obj['pcgp_prototype_geometric_span'] = float(np.median(spans))
    obj['pcgp_prototype_mask_coverage'] = float(np.median(coverage))
    obj['pcgp_prototype_span'] = effective
    mesh.update()
    return effective


def upgrade(manifest, *, rebuild_foliage=True):
    rows = dict(manifest['recipes'], Handdrawn=manifest['handdrawn'])
    mods = []
    for key, row in rows.items():
        obj = bpy.data.objects[row['foliage_object']]
        mod = obj.modifiers[row['foliage_modifier']]
        mods.append((key, mod, parameters(mod)))
    from pcg_plants.formal.reference_compare import isolate_handdrawn_prototypes
    hand_values=next(values for key,_,values in mods if key=='Handdrawn')
    isolate_handdrawn_prototypes(manifest,hand_values)
    root = bpy.data.node_groups[manifest['surface_group']]
    new_surface, profile = add_radius_profile(root)
    for row in rows.values():
        obj = bpy.data.objects[row['surface_object']]
        mod = obj.modifiers[row['surface_modifier']]
        values = parameters(mod)
        mod.node_group = new_surface
        assign_parameters(mod, values)
        if 'surface_group' in row: row['surface_group'] = new_surface.name
    spans = {}
    for key, _, values in mods:
        col = values['Prototypes']
        if col.name not in spans:
            objects = [o for o in col.all_objects if o.type == 'MESH']
            if len(objects) != 1: raise ValueError('One packed prototype mesh required')
            spans[col.name] = (make_octa_cards(objects[0]) if key=='Handdrawn'
                               else float(objects[0]['pcgp_prototype_span']))
    if rebuild_foliage:
        from pcg_plants.formal.foliage import build_foliage_group
        new_foliage = build_foliage_group('PCGP_Foliage_v3', bpy.data.node_groups.get(manifest['smooth_group']))
    else:
        new_foliage = mods[0][1].node_group
    for key, mod, values in mods:
        old = mod.node_group
        values['Prototype Span'] = spans[values['Prototypes'].name]
        mod.node_group = new_foliage
        assign_parameters(mod, values)
        if old != new_foliage: old.use_fake_user = False
    manifest['revision'] = REVISION
    manifest['leaf_assets'] = 'reference-cases-original-handdrawn-octa'
    manifest['radius_profile'] = {'group': profile.name, 'node': 'Radius Profile',
        'formula': '.025 * world spline length * max(0,F(u)) * native Radius * surface noise',
        'default': [[0,1],[1,.08]], 'shared': True}
    manifest['density_contract'] = {'range':[0,20], 'below_one':'stable occupancy',
        'above_one':'curve-volume candidate multiplier; reference layout plus curve-volume extras',
        'per_spline_candidate_limit':8192}
    manifest['carrier_contract'] = 'Only Handdrawn uses 6v-12e-3q; four cases keep their original source groups and UV.'
    manifest['limits'] = [v for v in manifest.get('limits',[]) if not v.startswith('Original case foliage groups')]
    manifest['limits'].append('Artist radius profiles can change the final parent/child thickness ratio; curve physical cap is unchanged.')
    block = bpy.data.texts['PCGP_Manifest.json']
    block.clear(); block.write(json.dumps(manifest, ensure_ascii=False, indent=2))
    note = bpy.data.texts.get('PCGP_README.txt')
    if note:
        note.write('\nDensity 0..20; only Handdrawn uses 6V/12E/3-quad carriers; four cases retain original groups.\n'
                   'Edit Surface -> ResampleProfile -> Radius Profile Float Curve. Native Radius is still a multiplier.\n')
    for row in rows.values():
        for role in ('surface','foliage'):
            bpy.data.objects[row[role+'_object']].update_tag(refresh={'OBJECT','DATA'})
    bpy.context.view_layer.update()
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source, output = Path(bpy.data.filepath), Path(args.output).resolve()
    if not bpy.app.background or not source.is_file() or output.exists() or output == source:
        raise ValueError('Background saved input and fresh candidate output required')
    identity = _sha(source)
    manifest = json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string())
    upgrade(manifest)
    output.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    if _sha(source) != identity: raise RuntimeError('Protected author input changed')
    output.with_suffix('.build.json').write_text(json.dumps({'revision':REVISION,
        'input':str(source),'input_sha256':identity,'output':str(output),'sha256':_sha(output),
        'code':{p.name:_sha(p) for p in HERE.parent.glob('*.py')}},indent=2),encoding='utf8')
    print(json.dumps({'output':str(output),'sha256':_sha(output)}))


if __name__ == '__main__': main()
