"""Restore case foliage and append genuine, separately placed source assets."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve()
ROOT=next(p for p in HERE.parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(HERE.parents[2]))
sys.dont_write_bytecode=True
BASE=ROOT/'Data/261018-PCG-Plants'
SOURCE=BASE/'sources/reference-compare-v5/original-assets.blend'
SOURCE_SHA='9913811ccea08cb641630564d8d8443bce4057963fb29db89ef10cf26ff6680a'
NAMES={'Mondstadt':('蒙德树01','蒙德树01.001'),
       'Fontaine_Pine':('枫丹松树01.001','枫丹松树01'),
       'Ginkgo':('归离原A银杏树叶','归离原A银杏树干'),
       'Chenyu_B':('沉玉谷B树叶','沉玉谷B树干')}


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def isolate_handdrawn_prototypes(manifest,values=None):
    """The author-only carrier must never share a mutable pack with a case."""
    from pcg_plants.formal.build import parameters
    from pcg.core.rna import assign_parameters
    row=manifest['handdrawn']
    host=bpy.data.objects[row['foliage_object']]
    mod=host.modifiers[row['foliage_modifier']]
    values=parameters(mod) if values is None else values
    original=values['Prototypes']
    if original.get('pcgp_role')=='handdrawn-only-prototypes': return original
    collection=bpy.data.collections.new('PCGP_Handdrawn__Prototypes')
    collection['pcgp_role']='handdrawn-only-prototypes'
    tree=bpy.data.collections[row['collection']]
    data=next((c for c in tree.children if c.name.endswith('__Data')),tree)
    data.children.link(collection)
    for obj in original.objects:
        clone=obj.copy()
        if obj.data: clone.data=obj.data.copy()
        clone.name='PCGP_Handdrawn_'+obj.name.replace('PCGP_Mondstadt_','')
        collection.objects.link(clone)
        clone.hide_render=True
    # Unlink only this dependency edge; never delete the shared source pack.
    if original.name in data.children: data.children.unlink(original)
    values['Prototypes']=collection
    assign_parameters(mod,values)
    return collection


def original_span(obj):
    """Useful size of restored source geometry with its original B mask."""
    from pcg_plants.formal.reference_assets import _mask_coverage
    mesh=obj.data
    ids=np.asarray([v.value for v in mesh.attributes['pcgp_prototype_index'].data])
    xyz=np.asarray([v.co[:] for v in mesh.vertices])
    spans=[]
    for identity in sorted(set(ids)):
        indices=np.flatnonzero(ids==identity)
        euler=mesh.attributes['pcgp_prototype_frame'].data[int(indices[0])].vector
        from mathutils import Euler
        frame=Euler(euler).to_matrix()
        extent=np.ptp(xyz[indices]@np.asarray(frame),axis=0)
        spans.append(max(.03,float(np.sqrt(max(extent[0],extent[1],.01)*max(extent[2],.01)))))
    image=bpy.data.images[obj['pcgp_atlas']]
    coverage=_mask_coverage(mesh,image,ids,len(spans))
    result=float(np.median(np.asarray(spans)*np.sqrt(coverage)))
    obj['pcgp_prototype_span']=result
    obj['pcgp_prototype_geometric_span']=float(np.median(spans))
    obj['pcgp_prototype_mask_coverage']=float(np.median(coverage))
    return result


def restore_case_prototypes(manifest):
    from pcg.core.rna import assign_parameters
    from pcg_plants.formal.build import parameters
    isolate_handdrawn_prototypes(manifest)
    for key,row in manifest['recipes'].items():
        host=bpy.data.objects[row['foliage_object']]
        mod=host.modifiers[row['foliage_modifier']]
        values=parameters(mod)
        objects=[o for o in values['Prototypes'].all_objects if o.type=='MESH']
        if len(objects)!=1: raise ValueError('Expected one packed case prototype')
        obj=objects[0]
        if 'pcgp_source_vertex' not in obj.data.attributes:
            original=bpy.data.meshes.get(obj.get('pcgp_original_mesh',''))
            if original is None or 'pcgp_source_vertex' not in original.attributes:
                raise ValueError('Missing recoverable original prototype: '+key)
            mesh=original.copy()
            mesh.name='PCGP_'+key+'__RestoredOriginalPrototype'
            obj.data=mesh
        obj['pcgp_carrier_topology']='original-case-groups'
        values['Prototype Span']=original_span(obj)
        assign_parameters(mod,values)
        row['leaf_carrier']='original-case-groups'
        host.update_tag(refresh={'OBJECT','DATA'})
    manifest['handdrawn']['leaf_carrier']='6v-12e-3q'
    manifest['leaf_assets']='reference-cases-original-handdrawn-octa'


def mesh_bounds(objects):
    graph=bpy.context.evaluated_depsgraph_get()
    rows=[]
    for obj in objects:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        try:
            if mesh is not None:
                matrix=np.asarray(obj.matrix_world)
                xyz=np.asarray([v.co[:] for v in mesh.vertices])
                if len(xyz): rows.append(xyz@matrix[:3,:3].T+matrix[:3,3])
        finally: evaluated.to_mesh_clear()
    points=np.concatenate(rows)
    return points.min(axis=0),points.max(axis=0)


def label(collection,text,position,size):
    data=bpy.data.curves.new(text,'FONT');data.body=text;data.size=size
    obj=bpy.data.objects.new(text,data);collection.objects.link(obj)
    obj.location=position;obj.rotation_euler=(math.pi/2,0,0)
    obj['pcgp_role']='comparison-label'
    return obj


def shader_object_dependencies(objects):
    """Include driver targets as well as ordinary Object Info sockets.

    Driver IDs must first be explicitly appended in the same library load;
    linking their objects then enables transform-channel evaluation.
    """
    pending=[m.node_tree for obj in objects for m in obj.data.materials if m and m.use_nodes]
    seen=set();result={}
    while pending:
        tree=pending.pop()
        if tree.as_pointer() in seen:continue
        seen.add(tree.as_pointer())
        if tree.animation_data:
            for driver in tree.animation_data.drivers:
                for variable in driver.driver.variables:
                    for target in variable.targets:
                        if isinstance(target.id,bpy.types.Object):result[target.id.as_pointer()]=target.id
        for node in tree.nodes:
            if node.type=='GROUP' and node.node_tree:pending.append(node.node_tree)
            for socket in node.inputs:
                if hasattr(socket,'default_value') and isinstance(socket.default_value,bpy.types.Object):
                    result[socket.default_value.as_pointer()]=socket.default_value
    return list(result.values())


def append_original_comparisons(manifest):
    from pcg_plants.formal.assets import load_crowns
    from pcg_plants.formal.preview import fit_camera
    if sha(SOURCE)!=SOURCE_SHA: raise ValueError('Original source SHA changed')
    crowns=load_crowns(BASE/'sources/formal-integration-20261025/accepted-crown-data.blend')
    names=[n for pair in NAMES.values() for n in pair]
    requested=names+['风方向','主光']
    with bpy.data.libraries.load(str(SOURCE),link=False) as (available,loaded):
        if not set(requested).issubset(available.objects): raise ValueError('Original objects or shader targets missing')
        loaded.objects=list(requested)
    originals=dict(zip(names,loaded.objects[:len(names)]))
    records={}
    for key,row in manifest['recipes'].items():
        scene=bpy.data.scenes[row['scene']];bpy.context.window.scene=scene
        collection=bpy.data.collections.new('PCGP_'+key+'__OriginalReference')
        collection['pcgp_role']='genuine-original-comparison'
        collection['pcgp_source_sha256']=SOURCE_SHA
        scene.collection.children.link(collection)
        source_obj=bpy.data.objects[row['curve_object']]
        alignment=source_obj.matrix_world@Matrix(crowns[key]['source_to_local'])
        pair={};source_matrices={}
        for role,name in zip(('foliage','wood'),NAMES[key]):
            obj=originals[name]
            # Appended objects have no parents/constraints. matrix_basis is
            # authoritative before the first dependency-graph scene evaluation.
            original_matrix=obj.matrix_basis.copy()
            obj.name='PCGP_'+key+'_Original_'+role.title()
            obj['pcgp_role']='genuine-original-'+role
            obj['pcgp_original_object']=name
            obj['pcgp_source_sha256']=SOURCE_SHA
            collection.objects.link(obj)
            obj.hide_render=False;obj.hide_viewport=False
            obj.matrix_world=alignment@original_matrix
            source_matrices[role]=[list(r) for r in original_matrix]
            pair[role]=obj
        dependencies=bpy.data.collections.new('PCGP_'+key+'__OriginalShaderDependencies')
        collection.children.link(dependencies)
        dependencies.hide_render=True
        helpers=shader_object_dependencies(pair.values())
        for obj in helpers:
            dependencies.objects.link(obj)
            obj.hide_render=True
            obj['pcgp_role']='original-shader-driver-dependency'
        # The original material also has an expression='frame' driver.
        scene.frame_set(480)
        bpy.context.view_layer.update()
        for obj in helpers:
            # Hide controls/light contribution in this viewport without
            # excluding their transform channels from dependency evaluation.
            obj.hide_set(True)
        pcg_box=mesh_bounds([bpy.data.objects[row[r+'_object']] for r in ('surface','foliage')])
        original_box=mesh_bounds(list(pair.values()))
        height=max(pcg_box[1][2]-pcg_box[0][2],original_box[1][2]-original_box[0][2])
        offset=float(pcg_box[1][0]-original_box[0][0]+max(.6,height*.18))
        delta=Vector((offset,0,0))
        for role,obj in pair.items(): obj.matrix_world=Matrix.Translation(delta)@alignment@Matrix(source_matrices[role])
        bpy.context.view_layer.update()
        placed=mesh_bounds(list(pair.values()))
        size=max(.12,height*.035)
        z=float(min(pcg_box[0][2],placed[0][2])-.35)
        label(collection,key+' | PCG',(float(pcg_box[0][0]),-.1,z),size)
        label(collection,key+' | Original',(float(placed[0][0]),-.1,z),size)
        box=(np.minimum(pcg_box[0],placed[0])-np.asarray((0,0,.5)),np.maximum(pcg_box[1],placed[1]))
        if scene.camera:
            camera=scene.camera.copy();camera.data=scene.camera.data.copy()
            camera.name='PCGP_'+key+'_CompareCamera';scene.collection.objects.link(camera);scene.camera=camera
            fit_camera(scene,box,'front',1400,900)
        scene.render.resolution_x=1400;scene.render.resolution_y=900;scene.render.resolution_percentage=100
        records[key]={'scene':scene.name,'collection':collection.name,
            'wood_object':pair['wood'].name,'foliage_object':pair['foliage'].name,
            'source_objects':dict(zip(('foliage','wood'),NAMES[key])),
            'source_matrices':source_matrices,'alignment_matrix':[list(r) for r in alignment],
            'placement_delta':list(delta),'source_sha256':SOURCE_SHA,'source_path':str(SOURCE),
            'shader_dependencies':[o.name for o in helpers],'source_frame':480,
            'comparison_bounds':[v.tolist() for v in box], 'camera':scene.camera.name if scene.camera else None,
            'root_alignment':'measured source root, same scale/orientation; horizontal translation only'}
    manifest['comparisons']=records
    manifest['comparison_source']={'path':str(SOURCE),'sha256':SOURCE_SHA,
        'original_external_path':'C:/Users/29121/Downloads/RARA的终极仿原神植物/20240501 Blender仿原神卡渲树.blend'}
    if sha(SOURCE)!=SOURCE_SHA: raise RuntimeError('Protected original source changed')


def upgrade(manifest):
    restore_case_prototypes(manifest)
    append_original_comparisons(manifest)
    manifest['revision']='reference-compare-v5'
    manifest['carrier_contract']='Four case libraries retain original geometry/UV; only Handdrawn uses three perpendicular diamond quads.'
    manifest['comparison_contract']='Genuine raw original meshes/materials; comparison collections excluded from final asset collections.'
    hand=manifest['handdrawn']
    author=bpy.data.objects[hand['curve_object']]
    if hand.get('curve_modifier') and not author.modifiers.get(hand['curve_modifier']):
        # The newest user file removed it after v4; preserve actual author state
        # and correct stale bookkeeping instead of silently re-adding it.
        hand['curve_modifier']=None
        hand['author_curve']=False
        if 'author_curve_contract' in manifest:
            manifest['author_curve_contract']['modifier']=None
            manifest['author_curve_contract']['present']=False
    block=bpy.data.texts['PCGP_Manifest.json'];block.clear();block.write(json.dumps(manifest,ensure_ascii=False,indent=2))
    bpy.data.texts['PCGP_README.txt'].write('\nreference-compare-v5: Case leaf prototypes are restored originals; Handdrawn retains 6V/12E/3quad.\n'
        'Four PCGP case scenes: PCG left, genuine raw RARA assets right. Reference collections are separate from product assets.\n')
    bpy.context.window.scene=bpy.data.scenes[manifest['recipes']['Mondstadt']['scene']]
    bpy.context.view_layer.update()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source,output=Path(bpy.data.filepath),Path(args.output).resolve()
    if not bpy.app.background or not source.is_file() or output.exists() or source==output:
        raise ValueError('Saved background input and fresh output required')
    identity=sha(source)
    manifest=json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string());upgrade(manifest)
    output.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    if sha(source)!=identity: raise RuntimeError('User baseline changed')
    output.with_suffix('.build.json').write_text(json.dumps({'input':str(source),'input_sha256':identity,
        'output':str(output),'sha256':sha(output),'original_sha256':SOURCE_SHA,
        'code':{p.name:sha(p) for p in HERE.parent.glob('*.py')}},indent=2),encoding='utf8')
    print(json.dumps({'output':str(output),'sha256':sha(output)}))


if __name__=='__main__':main()
