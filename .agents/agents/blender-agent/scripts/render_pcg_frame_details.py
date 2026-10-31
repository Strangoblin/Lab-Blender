"""Read-only close views of certified frame access and attachment structures."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_frame_core as core
from validate_building_pcg import interface_sockets, modifier_value, set_modifier_value, refresh
from validate_pcg_structures import read_mesh, point_records
from validate_pcg_frames import Router
from render_modular_pcg import _lighting, _camera
from render_pcg_frames import draw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', default='Data/261006-PCG/previews/frames/details')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source = Path(bpy.data.filepath); digest = hashlib.sha256(source.read_bytes()).hexdigest()
    dest = (base.ROOT / args.output_dir).resolve(); dest.mkdir(parents=True, exist_ok=True)
    lab = bpy.data.scenes['PCG_Frame_Lab']; bpy.context.window.scene = lab
    catalog = json.loads(lab['pcgf_manifest_json']); tree = bpy.data.node_groups[catalog['master']]
    if catalog['stage'] != 3: raise RuntimeError('Complete saved stage-three frame asset required')
    profiles = {p['id']:p for p in catalog['profiles']}; router = Router(tree); views = []
    features = (
        ('ring_street_passage', 7, {'Frame Mode':6, 'Bay Mode':2}, False),
        ('ring_courtyard', 7, {'Frame Mode':6, 'Bay Mode':2}, True),
        ('low_wing_balcony', 3, {'Frame Mode':3, 'Height Mode':2, 'Balcony Mode':2, 'Roof Mode':3}, False),
        ('podium_roof_equipment', 5, {'Frame Mode':7, 'Mechanical Mode':2}, False),
    )
    try:
        for name, typ, locks, gray in features:
            bpy.context.window.scene = lab; profile = profiles[typ]
            obj = lab.objects[profile['object']]; mod = obj.modifiers['PCG Frames']
            params = dict(core.defaults(typ), **{'Frame Variation':False,'Structure Variation':False,
                'Mirror Mode':1,'Wing Ratio':2,'Street Rotation':0,'Seed':19,'Details':True,
                'Density Mode':2,'Bay Mode':1,'Balcony Mode':1,'Mechanical Mode':1,'Setback Mode':1})
            params.update(locks)
            with router.use(obj,mod,'Resolved State',params): state_mesh = read_mesh(obj)
            state = point_records(state_mesh); bpy.data.meshes.remove(state_mesh)
            if len(state)!=1 or not state[0].get('pcg_valid'): raise RuntimeError('Illegal close-view locks '+name)
            with router.use(obj,mod,'Hosts',params): host_mesh = read_mesh(obj)
            hosts = point_records(host_mesh); bpy.data.meshes.remove(host_mesh)
            with router.use(obj,mod,'Geometry',params): mesh = read_mesh(obj)
            scene = bpy.data.scenes.new('PCGF_DetailView_'+name); bpy.context.window.scene = scene
            model = bpy.data.objects.new('PCGF_DetailModel_'+name,mesh); scene.collection.objects.link(model)
            scene.render.resolution_x,scene.render.resolution_y=1600,1100
            scene.render.resolution_percentage=100
            _lighting(scene,[model]); width=params['Footprint Width']; depth=params['Footprint Depth']; fh=params['Floor Height']
            if name=='ring_street_passage':
                target=Vector((0,-depth/2+4.,fh*.53))
                location=Vector((-2.,-depth/2-9.,fh*.53))
                scene.camera=base.create_camera('PCGF_PassageClose',location,target,width*.42,scene.collection)
                scene.camera.data.type='PERSP'; scene.camera.data.lens=38.
                scene.camera.data.clip_start=.05
            elif name=='ring_courtyard':
                target=Vector((-width*.18,-depth*.17,fh*.65))
                location=Vector((width*.10,depth*.15,fh*1.7))
                scene.camera=base.create_camera('PCGF_CourtyardClose',location,target,width*.48,scene.collection)
                # A camera inside the courtyard needs rays from one clear
                # origin; parallel orthographic rays cut through near wings.
                scene.camera.data.type='PERSP'; scene.camera.data.lens=26.
                scene.camera.data.clip_start=.05
            elif name=='podium_roof_equipment':
                gear=[h for h in hosts if h['host_role']==6]
                if not gear: raise RuntimeError('Roof equipment host required')
                target=Vector(gear[0]['position'])+Vector((0,0,.6))
                scene.camera=base.create_camera('PCGF_EquipmentClose',target+Vector((15,-19,13)),target,22.,scene.collection)
            else:
                _camera(scene,[model],'LowWingBalcony',(.8,-2.4,1.4))
            scene.camera.data.clip_end=2000.
            path=dest/(name+'.png'); draw(scene,path,(1600,1100),gray)
            views.append(dict(name=name,file=path.relative_to(base.ROOT).as_posix(),gray=gray,
                              parameters=params,resolved=state[0],host_count=len(hosts),
                              camera=dict(type=scene.camera.data.type,lens=scene.camera.data.lens,
                                          location=list(scene.camera.location),
                                          clip_start=scene.camera.data.clip_start)))
            print('__PCGF_DETAIL_VIEW__'+name,flush=True)
    finally:
        router.close()
    unchanged=digest==hashlib.sha256(source.read_bytes()).hexdigest()
    report=dict(source=str(source),source_sha256=digest,read_only=True,file_unchanged=unchanged,views=views)
    (dest/'views.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if not unchanged: raise RuntimeError('Read-only input changed')
    print('__PCGF_DETAIL_VIEWS__'+json.dumps(dict(source_sha256=digest,views=len(views),file_unchanged=unchanged)))


if __name__=='__main__': main()
