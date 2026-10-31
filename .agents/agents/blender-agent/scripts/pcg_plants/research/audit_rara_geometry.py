"""Extra mesh/UV evidence and narrowly scoped in-memory dependency-graph reads."""
import bpy
import hashlib
import json
import os
from pathlib import Path
from collections import Counter, defaultdict
from mathutils import Vector

REPO = Path(__file__).resolve().parents[6]
REPORTS = (REPO / 'Data/261018-PCG-Plants/reports').resolve()
OUT = Path(os.environ.get('PCGPT_RARA_REPORT_DIR', str(REPORTS / 'foliage-cluster-research-20261018'))).expanduser()
OUT = (OUT if OUT.is_absolute() else REPO / OUT).resolve()
SOURCE = Path(os.environ.get('PCGPT_RARA_SOURCE_DIR', str(Path.home() / 'Downloads' / 'RARA的终极仿原神植物')))
TEXTURE_NAMES = ['0000021F1236E3F8.png','璃月银杏叶','沉玉谷B树叶贴图','0000015966850778.png','00000159773ADB38.png.001','00000159773ACB78.png.001']


def texture_destination(name):
    filename = name.replace('.png.001', '.png') + '.packed.png' if '.png' in name else name + '.packed.png'
    return OUT / 'reference-textures' / filename


def prepare_output(sources):
    """Preflight all JSON and packed-copy targets before opening a reference."""
    if not REPORTS.is_relative_to(REPO) or not OUT.is_relative_to(REPORTS) or OUT == REPORTS:
        raise ValueError('PCGPT_RARA_REPORT_DIR must be a new directory below Data/261018-PCG-Plants/reports')
    if not sources:
        raise FileNotFoundError(f'No .blend references in {SOURCE}')
    planned = [OUT / ('rara-tree-geometry.json' if p.stat().st_size > 10000000 else 'rara-dot-geometry.json') for p in sources]
    if len(set(planned)) != len(planned):
        raise ValueError('Reference inventory would create duplicate report names')
    if any(p.stat().st_size > 10000000 for p in sources):
        planned.extend(texture_destination(name) for name in TEXTURE_NAMES)
    if OUT.exists() or OUT.is_symlink() or any(p.exists() or p.is_symlink() for p in planned):
        raise FileExistsError('Refusing to replace an existing report directory; set PCGPT_RARA_REPORT_DIR to a fresh path')
    OUT.mkdir(parents=True, exist_ok=False)


def stats(values):
    if not values:
        return {}
    return {'min': min(values), 'max': max(values), 'mean': sum(values)/len(values), 'zeros': sum(abs(v)<1e-8 for v in values), 'count': len(values)}


def components(mesh):
    parent = list(range(len(mesh.vertices)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in mesh.edges:
        a,b = map(root,e.vertices)
        parent[b] = a
    vs, fs = defaultdict(list), defaultdict(list)
    for v in mesh.vertices:
        vs[root(v.index)].append(v.index)
    for p in mesh.polygons:
        fs[root(p.vertices[0])].append(p)
    groups = []
    hist = Counter()
    for r, inds in vs.items():
        polys = fs[r]
        if not polys:
            continue
        verts = [mesh.vertices[i].co.copy() for i in inds]
        origin = verts[0]
        normal = polys[0].normal
        denom = max((v-origin).length for v in verts) or 1
        deviation = max(abs((v-origin).dot(normal)) for v in verts)/denom
        tri = sum(len(p.vertices)-2 for p in polys)
        hist[(len(inds),len(polys),tri,'planar' if deviation < 1e-5 else 'folded')] += 1
        groups.append((r, inds, polys, deviation))
    # Representative of each connected-component topology. Position and UV
    # remain exact source values; no new prototype geometry is authored.
    representative = {}
    for r, inds, polys, deviation in groups:
        key = (len(inds),len(polys))
        if key in representative:
            continue
        local = {idx:i for i,idx in enumerate(inds)}
        rep={'vertices': [list(mesh.vertices[i].co) for i in inds], 'faces': [[local[i] for i in p.vertices] for p in polys], 'uv_faces': [[list(mesh.uv_layers[0].data[i].uv) for i in p.loop_indices] for p in polys] if mesh.uv_layers else [], 'relative_plane_deviation': deviation}
        welded=[]
        welded_ids=[]
        for co in rep['vertices']:
            i=next((i for i,p in enumerate(welded) if sum((a-b)**2 for a,b in zip(co,p))<1e-10),None)
            if i is None:
                i=len(welded)
                welded.append(co)
            welded_ids.append(i)
        edges=Counter(tuple(sorted((welded_ids[f[i]],welded_ids[f[(i+1)%len(f)]]))) for f in rep['faces'] for i in range(len(f)))
        rep['position_weld_probe']={'distance_tolerance':1e-5,'vertices_after_weld':len(welded),'boundary_edges':sum(n==1 for n in edges.values()),'nonmanifold_edges':sum(n>2 for n in edges.values())}
        representative[key]=rep
    return {'component_histogram': [{'vertices': k[0], 'polygons':k[1], 'triangles':k[2], 'planarity':k[3], 'count':n} for k,n in hist.items()], 'representatives': list(representative.values())}


def attr_info(mesh):
    result=[]
    for a in mesh.attributes:
        if a.name=='法线':
            vv=[Vector(x.vector) for x in a.data]
            result.append({'name':a.name,'domain':a.domain,'data_type':a.data_type,'lengths':stats([v.length for v in vv]),'sample':[list(v) for v in vv[:8]]})
    return result


def audit(source):
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    is_tree=source.stat().st_size>10000000
    report={'source':str(source),'sha_before':before,'reader':bpy.app.version_string,'meshes':{},'objects':{},'evaluated':{},'images':[],'bakes':[]}
    targets=['蒙德树01','归离原A银杏树叶','沉玉谷B树叶','枫丹松树01.001','mesh_107','mesh_45.001','稻妻樱花树01（菲涅尔）','mesh_123','沉玉谷树','沉玉谷树 l1面片','沉玉谷树 l2面片','沉玉谷树 l3面片','沉玉谷树 l4面片'] if is_tree else ['可视化']
    for name in targets:
        obj=bpy.data.objects.get(name)
        if not obj or obj.type!='MESH':continue
        report['meshes'][name]={'data':obj.data.name,**components(obj.data),'normals':attr_info(obj.data),'vertex_groups':[{'name':vg.name,'index':vg.index,'assigned':sum(any(g.group==vg.index and g.weight>0 for g in v.groups) for v in obj.data.vertices)} for vg in obj.vertex_groups]}
    for obj in bpy.data.objects:
        if obj.modifiers:
            report['objects'][obj.name]={'modifiers':[]}
            for m in obj.modifiers:
                try:
                    inputs={k:str(m[k]) for k in m.keys()}
                except TypeError:
                    inputs={'note':'Blender 5.2 typed modifier interface; legacy IDProperties unavailable'}
                info={'name':m.name,'type':m.type,'inputs':inputs}
                if m.type=='NODES':
                    info['node_group']=m.node_group.name if m.node_group else None
                    info['bake_directory']=m.bake_directory
                    info['bake_exists']=Path(bpy.path.abspath(m.bake_directory)).is_dir() if m.bake_directory else None
                    info['bakes']=[{'id':b.bake_id,'directory':b.directory,'bake_target':b.bake_target,'is_baked':getattr(b,'is_baked',None),'packed':getattr(b,'packed',None)} for b in m.bakes]
                report['objects'][obj.name]['modifiers'].append(info)
    deps=bpy.context.evaluated_depsgraph_get()
    for name in (['蒙德树01.002','棱角球.027','沉玉谷树'] if is_tree else ['可视化']):
        obj=bpy.data.objects.get(name)
        try:
            evaluated=obj.evaluated_get(deps)
            mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
            mesh.calc_loop_triangles()
            report['evaluated'][name]={'vertices':len(mesh.vertices),'polygons':len(mesh.polygons),'triangles':len(mesh.loop_triangles),'attributes':[{'name':a.name,'type':a.data_type,'domain':a.domain} for a in mesh.attributes],'normals':attr_info(mesh)}
            evaluated.to_mesh_clear()
        except Exception as error:
            report['evaluated'][name]={'error':str(error)}
    instances=Counter()
    for item in deps.object_instances:
        if item.is_instance:
            instances[(item.parent.name if item.parent else None,item.object.original.name)] += 1
    report['dependency_graph_instances']=[{'parent':k[0],'object':k[1],'count':n} for k,n in instances.items()]
    if is_tree:
        def card_instances():
            items=[]
            for item in deps.object_instances:
                if item.is_instance and item.parent and item.parent.name=='沉玉谷树':
                    data=item.object.data
                    items.append({'object_name':item.object.name,'instance_object':item.instance_object.name if item.instance_object else None,'mesh':data.name if data else None,'vertices':len(data.vertices) if data and hasattr(data,'vertices') else None,'polygons':len(data.polygons) if data and hasattr(data,'polygons') else None,'triangles':sum(len(p.vertices)-2 for p in data.polygons) if data and hasattr(data,'polygons') else None,'matrix_world':[list(row) for row in item.matrix_world]})
            return items
        baseline=card_instances()
        camera=bpy.data.objects.get('Camera')
        old_rotation=camera.rotation_euler.copy()
        camera.rotation_euler.z+=0.3
        bpy.context.view_layer.update()
        deps.update()
        changed=card_instances()
        camera.rotation_euler=old_rotation
        bpy.context.view_layer.update()
        deps.update()
        restored=card_instances()
        report['billboard_probe']={'camera':'Camera','z_rotation_delta_radians':0.3,'baseline':baseline,'instance_matrices_changed':sum(a['matrix_world']!=b['matrix_world'] for a,b in zip(baseline,changed)),'counts_after_rotation':len(changed),'memory_restored':baseline==restored,'scope':'in-memory camera rotation only; no save, no rendering'}
        texture_dir=OUT/'reference-textures'
        texture_dir.mkdir(exist_ok=False)
        for n in TEXTURE_NAMES:
            image=bpy.data.images.get(n)
            if not image:continue
            pix=list(image.pixels)
            ch=image.channels
            report['images'].append({'name':n,'size':list(image.size),'channels':ch,'channel_stats':[stats(pix[c::ch]) for c in range(ch)]})
            if image.packed_file:
                destination=texture_destination(n)
                with destination.open('xb') as output:
                    output.write(image.packed_file.data)
    else:
        report['tutorial_scope']={'tree_or_foliage_objects':False,'groups':[g.name for g in bpy.data.node_groups]}
    report['sha_after']=hashlib.sha256(source.read_bytes()).hexdigest()
    dest=OUT/('rara-tree-geometry.json' if is_tree else 'rara-dot-geometry.json')
    with dest.open('x', encoding='utf-8') as output:
        output.write(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({'report':dest.name,'evaluated':report['evaluated'],'instances':report['dependency_graph_instances'],'sha_unchanged':report['sha_before']==report['sha_after']},ensure_ascii=False))


sources = sorted(SOURCE.glob('*.blend'))
prepare_output(sources)
for source in sources:
    audit(source)
