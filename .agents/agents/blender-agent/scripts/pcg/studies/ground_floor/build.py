"""Write fresh semantic third-batch prototypes; no accepted recipe mutations."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import shutil
import sys

SCRIPTS = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.scene import aim_camera
from pcg.studies.ground_floor.mesh import Study

ROOT = project_root()
PROTECTED = ('Library.blend','Data/261006-PCG/261006-PCG.blend',
             'Data/261006-PCG/references/261006-PCG-References.blend',
             'Data/261006-PCG/references/261011-PCG-References.blend')
SOURCES = {
    'B3-BR-H':['https://historicengland.org.uk/listing/the-list/list-entry/1322171'],
    'B3-EA-H':['https://www.sugimotoke.or.jp/about/introduction/',
               'https://kyoto-irodoru.city.kyoto.lg.jp/shimogyo/sugimotoke.html'],
    'B3-BR-A':['https://historicengland.org.uk/listing/the-list/list-entry/1224421'],
    'B3-EA-A':['https://www.gohk.gov.hk/en/spots/spot_detail.php?spot=618+Shanghai+Street',
               'https://www.ura.org.hk/f/project/310/6408/S_K3_URA3_2_e.pdf'],
    'B3-BR-T':['https://historicengland.org.uk/listing/the-list/list-entry/1064621',
               'https://historicengland.org.uk/listing/the-list/list-entry/1222795',
               'https://historicengland.org.uk/listing/the-list/list-entry/1246660'],
    'B3-EA-T':['https://www.shimz.co.jp/shimzdesign/works/2021hibiyaforttower.html',
               'https://www.shimz.co.jp/works/jp_off_202106_forttower.html']}
COLORS = {'brick':(.37,.13,.075,1),'brick_dark':(.24,.19,.13,1),
    'ivory':(.76,.70,.57,1),'stone':(.48,.46,.40,1),'stone_dark':(.055,.065,.07,1),
    'wood':(.12,.065,.035,1),'wood_light':(.35,.20,.095,1),'plaster':(.83,.79,.66,1),
    'roof':(.115,.14,.155,1),'glass':(.075,.16,.205,1),'metal':(.055,.065,.075,1),
    'metal_light':(.44,.48,.50,1),'terracotta':(.49,.24,.12,1),
    'concrete':(.52,.53,.50,1),'sign':(.16,.23,.20,1)}


def materials():
    import bpy
    result = {}
    for key,color in COLORS.items():
        material = bpy.data.materials.new('B3.'+key); material.use_nodes = True
        material.diffuse_color = color
        shader = material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = color
        shader.inputs['Roughness'].default_value = .24 if key=='glass' else .66
        shader.inputs['Metallic'].default_value = .52 if key.startswith('metal') else .20 if key=='glass' else 0
        if key in ('brick','brick_dark','stone','terracotta','concrete','plaster','wood','wood_light'):
            nodes,links = material.node_tree.nodes,material.node_tree.links
            coords = nodes.new('ShaderNodeTexCoord')
            texture = nodes.new('ShaderNodeTexBrick' if key.startswith('brick') else 'ShaderNodeTexNoise')
            links.new(coords.outputs['Object'],texture.inputs['Vector'])
            if key.startswith('brick'):
                separate = nodes.new('ShaderNodeSeparateXYZ'); combine = nodes.new('ShaderNodeCombineXYZ')
                links.new(coords.outputs['Object'],separate.inputs[0])
                links.new(separate.outputs['X'],combine.inputs['X'])
                links.new(separate.outputs['Z'],combine.inputs['Y'])
                links.new(separate.outputs['Y'],combine.inputs['Z'])
                side = nodes.new('ShaderNodeCombineXYZ')
                links.new(separate.outputs['Y'],side.inputs['X'])
                links.new(separate.outputs['Z'],side.inputs['Y'])
                links.new(separate.outputs['X'],side.inputs['Z'])
                geometry = nodes.new('ShaderNodeNewGeometry'); normal = nodes.new('ShaderNodeSeparateXYZ')
                links.new(geometry.outputs['Normal'],normal.inputs[0])
                absolute = nodes.new('ShaderNodeMath'); absolute.operation = 'ABSOLUTE'
                links.new(normal.outputs['X'],absolute.inputs[0])
                projection = nodes.new('ShaderNodeMixRGB'); projection.blend_type = 'MIX'
                links.new(absolute.outputs[0],projection.inputs[0])
                links.new(combine.outputs[0],projection.inputs[1]); links.new(side.outputs[0],projection.inputs[2])
                links.new(projection.outputs[0],texture.inputs['Vector'])
                texture.inputs['Scale'].default_value = 1
                texture.inputs['Mortar Size'].default_value = .014
                texture.inputs['Mortar Smooth'].default_value = .01
                texture.inputs['Brick Width'].default_value = .36
                texture.inputs['Row Height'].default_value = .12
                texture.inputs['Color1'].default_value = color
                texture.inputs['Color2'].default_value = tuple(c*.72 for c in color[:3])+(1,)
                texture.inputs['Mortar'].default_value = (.26,.245,.21,1)
                links.new(texture.outputs['Color'],shader.inputs['Base Color'])
            else:
                texture.inputs['Scale'].default_value = 7
            bump = nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .17
            bump.inputs['Distance'].default_value = .025 if key.startswith('brick') else .012
            links.new(texture.outputs['Fac'],bump.inputs['Height'])
            links.new(bump.outputs['Normal'],shader.inputs['Normal'])
        result[key] = material
    return result


def publish_study(study, palette):
    import bpy
    study.meta['reference_sources'] = SOURCES[study.identity]
    study.meta['reconstruction_status'] = 'original feature adaptation; not a measured reconstruction'
    # A real local datum prevents towers/shops appearing suspended above the
    # lower overview floor. The terrace supplies its own sunken-area paving.
    if study.identity!='B3-BR-H':
        points = [v for part in study.parts.values() for v in part.vertices]
        low = [min(v[k] for v in points) for k in range(2)]
        high = [max(v[k] for v in points) for k in range(2)]
        study.part('site').box(((low[0]+high[0])/2,(low[1]+high[1])/2,-.12),
            (high[0]-low[0]+1.2,high[1]-low[1]+1.2,.24),'stone')
    collection = bpy.data.collections.new(study.identity)
    root = bpy.data.objects.new(study.identity+'.Root',None); collection.objects.link(root)
    root['b3_prototype_id'] = study.identity; root['title'] = study.title
    root['reference_scope'] = json.dumps(study.meta,ensure_ascii=False)
    records = []
    for role,part in study.parts.items():
        if not part.faces:
            continue
        unknown = set(part.materials)-set(palette)
        if unknown:
            raise ValueError('Unknown material keys: '+repr(unknown))
        mesh = bpy.data.meshes.new(study.identity+'.'+role)
        mesh.from_pydata(part.vertices,[],part.faces); mesh.update()
        keys = list(dict.fromkeys(part.materials))
        for key in keys:
            mesh.materials.append(palette[key])
        for polygon,key in zip(mesh.polygons,part.materials):
            polygon.material_index = keys.index(key)
        obj = bpy.data.objects.new(study.identity+'.'+role,mesh); collection.objects.link(obj)
        obj.parent = root
        obj['b3_prototype_id'] = study.identity; obj['ref_part'] = role; obj['geometry_role'] = role
        obj['dimension_basis'] = 'stylized modeling estimate; source facts recorded separately'
        records.append({'name':obj.name,'role':role,'vertices':len(mesh.vertices),'faces':len(mesh.polygons)})
    vertices = [v for part in study.parts.values() for v in part.vertices]
    bounds = [[min(v[k] for v in vertices) for k in range(3)],
              [max(v[k] for v in vertices) for k in range(3)]]
    collection['b3_prototype_id'] = study.identity
    collection['title'] = study.title; collection['category'] = study.category; collection['style'] = study.style
    collection['bounds'] = json.dumps(bounds)
    collection['metadata'] = json.dumps(study.meta,ensure_ascii=False)
    collection['probes'] = json.dumps(study.probes)
    return {'id':study.identity,'title':study.title,'category':study.category,'style':study.style,
            'bounds':bounds,'objects':records,'metadata':study.meta,'probes':study.probes}


def text(scene, name, body, location, size):
    import bpy
    curve = bpy.data.curves.new(name,'FONT'); curve.body = body; curve.size = size
    curve.extrude = .001
    obj = bpy.data.objects.new(name,curve); scene.collection.objects.link(obj)
    obj.location = location; obj.rotation_euler = (math.pi/2,0,0)
    curve.materials.append(bpy.data.materials['B3.metal'])
    return obj


def instance(scene, record, location, scale=1):
    import bpy
    obj = bpy.data.objects.new(record['id']+'.Display',None)
    obj.instance_type = 'COLLECTION'; obj.instance_collection = bpy.data.collections[record['id']]
    obj.location = location; obj.scale = (scale,)*3
    obj['b3_display_id'] = record['id']; obj['display_scale'] = scale
    scene.collection.objects.link(obj)
    return obj


def setup_scene(name, records, overview=False, closeup=None):
    import bpy
    from mathutils import Vector
    scene = bpy.data.scenes.new(name); scene.unit_settings.system = 'METRIC'; scene.unit_settings.scale_length = 1
    scene.render.engine = 'BLENDER_EEVEE'; scene.render.resolution_x = 1440
    scene.render.resolution_y = 1080; scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'AgX'
    world = bpy.data.worlds.new(name+'.World'); world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.45,.53,.64,1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .55; scene.world = world
    placements = []
    cursor = 0.0
    for i,record in enumerate(records):
        bounds = record['bounds']; width = bounds[1][0]-bounds[0][0]
        height = bounds[1][2]-bounds[0][2]
        if overview:
            scale = min(1,22/height); location = ((i%2)*52,(i//2)*48,-bounds[0][2]*scale)
        else:
            scale = 1; location = (cursor-bounds[0][0],0,0)
            cursor += width + max(7,width*.2)
        instance(scene,record,location,scale)
        placements.append([[bounds[a][k]*scale+location[k] for k in range(3)] for a in range(2)])
        label = record['id']+' | '+record['title']
        if overview and scale!=1:
            label += ' (display x'+format(scale,'.3f')+')'
        text(scene,record['id']+'.Label',label,(location[0]+bounds[0][0]*scale,
             location[1]+bounds[0][1]*scale-1.7,.05),.6 if overview else max(.48,width*.025))
    bounds = [[min(b[0][k] for b in placements) for k in range(3)],
              [max(b[1][k] for b in placements) for k in range(3)]]
    if closeup:
        bounds = [list(bounds[0]),list(bounds[1])]
        bounds[1][2] = closeup
        bounds[0][1] -= 1
    center = Vector([(a+b)/2 for a,b in zip(*bounds)])
    span = max(b-a for a,b in zip(*bounds))
    camera_data = bpy.data.cameras.new(name+'.Camera'); camera_data.type = 'ORTHO'
    camera = bpy.data.objects.new(name+'.Camera',camera_data); scene.collection.objects.link(camera)
    direction = Vector((1.8,-.7,.36) if closeup and records[0]['style']=='EA'
                       else (.8,-1.8,.82 if not closeup else .36)).normalized()
    camera.location = center+direction*span*3; aim_camera(camera,center)
    from itertools import product
    inverse = camera.rotation_euler.to_matrix().transposed()
    projected = [inverse@(Vector(p)-center) for p in product(*zip(*bounds))]
    camera_data.ortho_scale = max(max(p.x for p in projected)-min(p.x for p in projected),
        (max(p.y for p in projected)-min(p.y for p in projected))*4/3)*1.18
    camera_data.clip_end = max(5000,span*12); scene.camera = camera
    sun_data = bpy.data.lights.new(name+'.Sun','SUN'); sun_data.energy = 2.7; sun_data.angle = .10
    sun = bpy.data.objects.new(name+'.Sun',sun_data); scene.collection.objects.link(sun)
    sun.rotation_euler = (.45,-.42,-.55)
    floor_mesh = bpy.data.meshes.new(name+'.DisplayFloor')
    a = span*1.5
    floor_mesh.from_pydata([(center.x-a,center.y-a,-1.35),(center.x+a,center.y-a,-1.35),
                           (center.x+a,center.y+a,-1.35),(center.x-a,center.y+a,-1.35)],[],[(0,1,2,3)])
    floor = bpy.data.objects.new(name+'.DisplayFloor',floor_mesh); scene.collection.objects.link(floor)
    floor['display_only'] = True
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.clip_end = 5000
                area.spaces.active.region_3d.view_distance = span*1.3
                area.spaces.active.region_3d.view_location = center
    return scene


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope',choices=('houses','apartments','towers','all'),default='all')
    parser.add_argument('--target',required=True); parser.add_argument('--preflight',required=True)
    parser.add_argument('--report',required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Study writer requires factory startup')
    target = output_path(args.target,root=ROOT,allowed_root='Data/261006-PCG/candidates/batch3',suffixes=('.blend',))
    report = output_path(args.report,root=ROOT,allowed_root='Data/261006-PCG/reports/batch3')
    recovery = output_path('Data/261006-PCG/backups/batch3/'+target.stem+'.initial.blend',
        root=ROOT,allowed_root='Data/261006-PCG/backups/batch3',suffixes=('.blend',))
    preflight_path = resolve_project_path(args.preflight,ROOT); preflight = read_json(preflight_path)
    if preflight.get('passed') is not True or preflight.get('targets') != [target.relative_to(ROOT).as_posix()]:
        raise ValueError('Exact fresh target preflight required')
    protected = [file_record(ROOT/p) for p in PROTECTED]
    # Only factory-startup objects can exist here; existing scene assets are never loaded.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    palette = materials(); records = []
    categories = ('houses','apartments','towers') if args.scope=='all' else (args.scope,)
    for category in categories:
        if category=='houses':
            from pcg.studies.ground_floor import houses as module
            titles = ('Gower Street terrace study','Kyoto shop-house frontage study')
        elif category=='apartments':
            from pcg.studies.ground_floor import apartments as module
            titles = ('Abbots Court straight-front adaptation','Shanghai Street veranda tenement')
        else:
            from pcg.studies.ground_floor import towers as module
            from pcg.studies.ground_floor.tower_classic import build_reference
            titles = ('Classic British stone office adaptation','Hibiya Fort Tower base study')
        builders = (build_reference,module.build_eastasia) if category=='towers' else (module.build_british,module.build_eastasia)
        for style,build,title in zip(('BR','EA'),builders,titles):
            study = Study('B3-'+style+'-'+category[0].upper(),title,category,style)
            build(study); record = publish_study(study,palette); records.append(record)
            print('__STUDY__',study.identity,len(study.parts),flush=True)
    setup_scene('B3_Overview',records,overview=True)
    for category in categories:
        pair = [r for r in records if r['category']==category]
        setup_scene('B3_'+category.title(),pair)
        if category=='towers':
            for record in pair:
                setup_scene('B3_Base_'+record['style'],[record],closeup=15 if record['style']=='EA' else 10)
    manifest = {'schema':'pcg.batch3-fixed-studies/v1','scope':args.scope,
        'created_utc':datetime.now(timezone.utc).isoformat(),'units':'metres',
        'dimension_basis':'stylized estimates; not measured reconstructions','studies':records,
        'scenes':sorted(s.name for s in bpy.data.scenes if s.name.startswith('B3_'))}
    text_data = bpy.data.texts.new('README_261017_Batch3.txt')
    text_data.write('THIRD BATCH - FIXED PROTOTYPES\nCategory scenes use metres. Overview towers are display-scaled.\n'
        'Exterior and visible ground-floor spaces only; no rooms or furniture.\n'
        'Six studies are original stylized adaptations of cited references, not measured reconstructions.\n\n'
        +json.dumps(manifest,ensure_ascii=False,indent=2))
    bpy.context.window.scene = bpy.data.scenes['B3_Overview']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.region_3d.view_camera_zoom=0
                area.spaces.active.shading.type='SOLID'
                area.spaces.active.shading.color_type='MATERIAL'
                area.spaces.active.shading.show_shadows=True
                area.spaces.active.shading.show_cavity=True
    for scene in list(bpy.data.scenes):
        if not scene.name.startswith('B3_'):
            bpy.data.scenes.remove(scene)
    target.parent.mkdir(parents=True,exist_ok=True); recovery.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() or recovery.exists():
        raise FileExistsError('Fresh study target/recovery appeared')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    with target.open('rb') as source,recovery.open('xb') as dest:
        shutil.copyfileobj(source,dest)
    if [file_record(ROOT/p) for p in PROTECTED] != protected:
        raise RuntimeError('Protected product changed concurrently')
    write_json(report,{**manifest,'saved':True,'candidate':file_record(target),'recovery':file_record(recovery),
        'preflight':file_record(preflight_path),'protected':protected,
        'implementation':[file_record(Path(__file__)),file_record(Path(__file__).with_name('mesh.py')),
            *[file_record(Path(__file__).with_name(c+'.py')) for c in categories],
            *([file_record(Path(__file__).with_name('tower_classic.py'))] if 'towers' in categories else [])]})


if __name__=='__main__':
    main()
