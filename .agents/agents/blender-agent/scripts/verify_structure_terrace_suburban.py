"""Read-only Blender smoke checks for the 0/3 structural grammar module."""
import hashlib
import json
from pathlib import Path
import sys

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_lowrise_profiles as low
import pcg_structure_core as core
import pcg_structures_terrace_suburban as module


def setup():
    assets = {o['pcg_part_key']: o for o in bpy.data.objects if o.type == 'MESH'
              and o.name.startswith('PCGR_Part_') and 'pcg_part_key' in o}
    standard = {'assets': {o['pcg_part_key']: o for o in bpy.data.objects
                          if o.type == 'MESH' and 'pcgv_legacy_family' in o}}
    palettes = {i: {k: bpy.data.materials['PCGV_' + low.LABELS[i] + '_' + k]
                    for k in low.KEYS} for i in (0, 3)}
    scene = bpy.data.scenes.new('PCGS_03_Smoke')
    bpy.context.window.scene = scene
    coll = bpy.data.collections.new('PCGS_03_SmokeTemplates')
    scene.collection.children.link(coll)
    groups = module.build_profiles(assets, palettes, standard, coll)
    print('PCGS_03_SMOKE_BUILT', [(i, len(t.nodes)) for i,t in groups.items()], flush=True)
    objects = {}
    for i, tree in groups.items():
        obj = bpy.data.objects.new('PCGS_Smoke_' + str(i), bpy.data.meshes.new('Holder'))
        scene.collection.objects.link(obj)
        mod = obj.modifiers.new('PCGS Smoke', 'NODES')
        mod.node_group = tree
        objects[i] = obj
    return groups, objects


def set_input(obj, values):
    mod = obj.modifiers[0]
    ids = {s.name: s.identifier for s in mod.node_group.interface.items_tree
           if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}
    for key, value in values.items():
        base.set_modifier_input(mod, ids[key], value)
    obj.update_tag(refresh={'DATA'})
    bpy.context.view_layer.update()


def output(obj, channel):
    tree = obj.modifiers[0].node_group
    groupout = next(n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput')
    source = groupout.inputs[channel].links[0].from_socket
    tree.links.new(source, groupout.inputs['Geometry'])
    obj.update_tag(refresh={'DATA'})
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(deps)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=deps)
    vertices = [tuple(round(c, 6) for c in v.co) for v in mesh.vertices]
    polygons = [tuple(p.vertices) for p in mesh.polygons]
    digest = hashlib.sha256(json.dumps((vertices, polygons), separators=(',', ':')).encode()).hexdigest()
    result = dict(vertices=len(vertices), faces=len(polygons), hash=digest)
    if polygons:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        result.update(volume=bm.calc_volume(signed=True),
                      nonmanifold=sum(not e.is_manifold for e in bm.edges),
                      noncontiguous=sum(not e.is_contiguous for e in bm.edges),
                      degenerate=sum(f.calc_area() < 1e-9 for f in bm.faces))
        bm.free()
    if channel == 'Hosts':
        result['ids'] = [x.value for x in mesh.attributes['host_id'].data]
        result['roles'] = [x.value for x in mesh.attributes['host_role'].data]
        result['families'] = [x.value for x in mesh.attributes['allowed_family'].data]
    if channel == 'Surface' and 'pcg_host_id' in mesh.attributes:
        result['ids'] = sorted(set(x.value for x in mesh.attributes['pcg_host_id'].data))
    if channel == 'Resolved State':
        result.update({name: mesh.attributes[name].data[0].value
                       for name in ('pcg_valid', 'pcg_error', 'candidate_id', 'resolved_balcony')
                       if name in mesh.attributes})
    evaluated.to_mesh_clear()
    return result


def run():
    groups, objects = setup()
    checks = []
    for i, obj in objects.items():
        candidates = module.TERRACE_CANDIDATES if i == 0 else module.SUBURBAN_CANDIDATES
        for candidate in candidates:
            print('PCGS_03_SMOKE_CANDIDATE', i, candidate['id'], flush=True)
            params = {'Roof Mode': candidate['roof'], 'Bay Mode': candidate['bay'] + 1,
                      'Balcony Mode': candidate['balcony'] + 1, 'Wing Mode': candidate['wing'] + 2,
                      'Structure Variation': True, 'Structure Seed': 19, 'Variation': True,
                      'Seed': 7, 'Details': True, 'Floors': 2}
            set_input(obj, params)
            state = output(obj, 'Resolved State')
            assert state['pcg_valid'] and state['candidate_id'] == candidate['id'], (i, candidate, state)
            rows = {channel: output(obj, channel) for channel in ('Body Shell', 'Essential Structure', 'Hosts')}
            shell = rows['Body Shell']
            assert shell['vertices'] and shell['volume'] > 0 and not shell['nonmanifold'] and not shell['noncontiguous'] and not shell['degenerate'], (i, candidate, shell)
            assert len(set(rows['Hosts']['ids'])) == len(rows['Hosts']['ids']), (i, candidate, rows['Hosts'])
            surface = output(obj, 'Surface')
            assert set(surface.get('ids',[])) - {0} <= set(rows['Hosts']['ids']), (i,candidate,'surface host IDs differ',surface,rows['Hosts'])
            if i == 3 and candidate['balcony']:
                assert all(family==10 for role,family in zip(rows['Hosts']['roles'], rows['Hosts']['families']) if role==3), (candidate,rows['Hosts'])
            set_input(obj, {'Seed': 19})
            for channel in rows:
                assert output(obj, channel)['hash'] == rows[channel]['hash'], (i, candidate, channel, 'surface seed moved structure')
            checks.append(dict(profile=i, candidate=candidate['id'], shell=shell, hosts=rows['Hosts']['vertices']))
            if i == 3 and candidate['balcony']:
                set_input(obj, {'Details': False})
                rails = output(obj, 'Surface')
                assert rails['vertices'] > 0 and rails['volume'] > 0 and rails['nonmanifold'] == 0, (candidate, rails, output(obj,'Resolved State'))
        for floors in ((1, 4) if i == 0 else (1, 3)):
            set_input(obj, {'Roof Mode': 0, 'Bay Mode': 0, 'Balcony Mode': 0, 'Wing Mode': 1,
                            'Floors': floors, 'Width': 1., 'Depth': 1., 'Floor Height': 1.,
                            'Roof Height': 0., 'Details': True})
            shell = output(obj, 'Body Shell')
            assert shell['vertices'] and shell['volume'] > 0 and shell['nonmanifold'] == 0 and shell['noncontiguous'] == 0, (i, floors, shell)
        if i == 3:
            for roof in (1,2,3):
                for dimension in ('minimum','default','maximum'):
                    params = {'minimum': {'Width':1.,'Depth':1.,'Floor Height':1.,'Roof Height':0.},
                              'default': {'Width':7.1,'Depth':6.9,'Floor Height':3.05,'Roof Height':1.85},
                              'maximum': {'Width':100.,'Depth':100.,'Floor Height':6.,'Roof Height':6.}}[dimension]
                    set_input(obj, dict(params, **{'Floors':1,'Wing Mode':3,'Roof Mode':roof,'Bay Mode':1,'Balcony Mode':1,'Details':True}))
                    essential = output(obj,'Essential Structure')
                    assert essential['volume'] > 0 and essential['nonmanifold'] == 0 and essential['noncontiguous'] == 0 and essential['degenerate'] == 0, (roof,dimension,essential)
                    print('PCGS_03_ROOF_SEAM', roof, dimension, essential, flush=True)
            set_input(obj, {'Floors': 1, 'Balcony Mode': 2})
            assert output(obj, 'Body Shell')['vertices'] == 0, 'one-floor forced balcony must be invalid'
    print('PCGS_03_SMOKE', json.dumps(dict(passed=len(checks), candidates=checks), separators=(',', ':')), flush=True)


def run_roofs():
    scene=bpy.data.scenes.new('PCGS_03_RoofOnly');bpy.context.window.scene=scene
    mats=[bpy.data.materials.new('RoofTestRole'+str(i)) for i in range(9)]
    for dimension,w,d,fh in (('minimum',5.4,5.4,2.6),('default',7.1,6.9,3.05),('maximum',10.,10.,3.6)):
        g=core.new_graph(3,{'Width':w,'Depth':d,'Floor Height':fh,'Floors':1})
        p=low._parameters(g,3);w,d,fh=(p[k] for k in ('width','depth','fh'))
        main=module._flat_roof(g,w,d,fh,mats,'Main')
        wing=module._flat_roof(g,g.math('MULTIPLY',w,.423),g.math('MULTIPLY',d,.819),
                               g.math('MULTIPLY',fh,.967),mats,'Wing',
                               g.math('MULTIPLY',w,.7115),g.math('MULTIPLY',d,.0905))
        roof=module._roof_union(g,[main,wing],'Joined')
        tree=g.finish({'Geometry':roof,'Essential Structure':roof})
        obj=bpy.data.objects.new('RoofOnly',bpy.data.meshes.new('Holder'));scene.collection.objects.link(obj)
        mod=obj.modifiers.new('RoofOnly','NODES');mod.node_group=tree
        result=output(obj,'Essential Structure')
        print('PCGS_03_FLAT_ROOF_ONLY',dimension,result,flush=True)
        assert result['volume']>0 and result['nonmanifold']==0 and result['noncontiguous']==0 and result['degenerate']==0,(dimension,result)


if __name__ == '__main__':
    run_roofs() if '--roof-only' in sys.argv else run()
