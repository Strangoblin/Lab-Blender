"""Fresh, local v2 migration of prototype-anchor fields and diagnostic captures.

Only each shared Deform group's prototype-anchor True branch is replaced.
All old surfaces, source meshes, modifiers and user controls are preserved.
"""
from __future__ import annotations
import argparse,hashlib,json,shutil,sys
from pathlib import Path
import bpy

SCRIPT=Path(__file__).resolve();sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parent.parent))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters,parameters
from pcg_plants.build import Graph
from pcg_plants.trunk_forms import context
from pcg_plants.trunk_prototypes import anchor
from pcg_plants.upgrade_growth_modules import _protected,_hash_record
from pcg_plants.upgrade_trunk_prototypes import _mesh_probe
from pcg_plants.migrate_trunk_lab_cameras import file_sha,compatible_tree_signature
from pcg_plants.build_growth import frame_trunk_lab


def incoming(socket):
    if len(socket.links)!=1: raise RuntimeError('Expected one explicit field link: '+str(socket))
    return socket.links[0].from_socket


def ancestors(socket):
    found=set();queue=[socket.node]
    while queue:
        node=queue.pop()
        if node in found: continue
        found.add(node)
        queue.extend(link.from_node for item in node.inputs for link in item.links)
    return found


def restore_prototype_labs(registry):
    """Retain copied inspection scenes explicitly across a save/reopen."""
    metadata=json.loads(bpy.data.texts['PGP_Prototypes.json'].as_string())
    recovered={}
    for key in registry['recipes']:
        config=metadata['inspection_labs'][key]['fixed_prototype_lab']
        name=config['scene']
        scene=bpy.data.scenes.get(name)
        if scene is None:
            template=bpy.data.scenes['PG_'+key+'_TrunkLab']
            scene=template.copy();scene.name=name
            for obj in list(scene.objects):
                if obj.type in {'MESH','FONT','CAMERA'}:
                    scene.collection.objects.unlink(obj)
            camera=bpy.data.objects.get(name+'_Camera')
            if camera is None:
                raise RuntimeError('Missing saved prototype camera '+name)
            scene.collection.objects.link(camera);scene.camera=camera
            for specimen in config['specimens']:
                for object_name in (specimen['object'],specimen['object']+'_Label'):
                    scene.collection.objects.link(bpy.data.objects[object_name])
            count=len(config['specimens'])
            scene.render.resolution_x=1920 if count>1 else 900
            scene.render.resolution_y=700 if count>1 else 1000
            recovered[name]={'specimens':[s['object'] for s in config['specimens']],
                             'camera':camera.name}
        scene.use_fake_user=True
    return recovered


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True);p.add_argument('--source-sha256',required=True)
    p.add_argument('--output',required=True);p.add_argument('--receipt',required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Factory background and --disable-autoexec required')
    source,output,receipt=[(PROJECT_ROOT/v).resolve() for v in (a.source,a.output,a.receipt)]
    recovery=output.parent/'recovery'/output.name
    if any(v.exists() for v in (output,recovery,receipt)): raise FileExistsError('Fresh v2 output/recovery/receipt required')
    if file_sha(source)!=a.source_sha256: raise RuntimeError('v1 source identity changed')
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False)
    registry=json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    changed={json.loads(bpy.data.node_groups[r['group']]['pg_modules'])['Deform'] for r in registry['recipes'].values()}
    groups={t.name for t in bpy.data.node_groups};before=_protected(changed,groups)
    camera_names={s.camera.name for s in bpy.data.scenes if s.name.endswith(('_TrunkLab','_PrototypeLab')) and s.camera}
    records={}
    for key,recipe in registry['recipes'].items():
        subject=bpy.data.objects[recipe['object']];mod=subject.modifiers['Growth Tree'];saved=parameters(mod)
        assign_parameters(mod,{'Growth':1.,'Trunk Variation':0.,'Branch Variation':0.,'Foliage Variation':0.},defaults=False)
        zero_before=_mesh_probe(subject,bpy.data.scenes[recipe['scene']])
        assign_parameters(mod,saved,defaults=False)
        stages=json.loads(bpy.data.node_groups[recipe['group']]['pg_modules'])
        tree=bpy.data.node_groups[stages['Deform']]
        old_signature=compatible_tree_signature(tree)
        samples={}
        for node in list(tree.nodes):
            if node.bl_idname!='GeometryNodeSampleCurve' or not node.inputs['Curve Index'].links or not node.inputs['Factor'].links: continue
            maximum=incoming(node.inputs['Curve Index']).node
            if maximum.bl_idname!='ShaderNodeMath' or maximum.operation!='MAXIMUM': continue
            identity=incoming(maximum.inputs[0]);attr=identity.node
            if attr.bl_idname!='GeometryNodeInputNamedAttribute': continue
            name=attr.inputs['Name'].default_value
            if not name.startswith('pg_axis') or not name[7:].isdigit(): continue
            factor=incoming(node.inputs['Factor']).node
            if factor.bl_idname!='ShaderNodeMath' or factor.operation!='MINIMUM': continue
            level=int(name[7:])
            if level in samples: raise RuntimeError('Ambiguous main hierarchy sample '+key+str(level))
            samples[level]=(node,identity,incoming(factor.inputs[0]),incoming(factor.inputs[1]))
        if sorted(samples)!=list(range(int(recipe['max_depth']))): raise RuntimeError('Missing hierarchy level samples '+key+str(samples))
        g=Graph.__new__(Graph);g.tree=tree;g.index=len(tree.nodes)
        inp=next(n for n in tree.nodes if n.type=='GROUP_INPUT');form=context(g,inp,recipe)
        patches=[]
        for level,(sample_node,identity,source_u,front) in sorted(samples.items()):
            if level+1>=int(recipe['max_depth']): continue
            nursery=source_u.node
            if nursery.bl_idname!='GeometryNodeSwitch' or nursery.input_type!='FLOAT': raise RuntimeError('Expected nursery source-u selector')
            selector=incoming(nursery.inputs['False']).node
            if selector.bl_idname!='GeometryNodeSwitch' or selector.label!='Trunk form field': raise RuntimeError('Expected legacy/prototype anchor selector')
            old=incoming(selector.inputs['True']);old_nodes=ancestors(old)
            minimum=old.node;maximum=incoming(minimum.inputs[0]).node;addition=incoming(maximum.inputs[0]).node
            if (minimum.bl_idname!='ShaderNodeMath' or minimum.operation!='MINIMUM'
                    or maximum.operation!='MAXIMUM' or addition.operation!='ADD'):
                raise RuntimeError('v1 anchor subgraph contract changed')
            original_u=incoming(addition.inputs[0])
            new=anchor(g,original_u,identity,g.attr('pg_role'+str(level),'INT'),
                       g.attr('pg_axis'+str(level+1),'INT'),g.attr('pg_role'+str(level+1),'INT'),form)
            tree.links.remove(selector.inputs['True'].links[0]);g.put(selector.inputs['True'],new)
            new.node['pg_anchor_prefix_version']=2;new.node['pg_path_level']=level
            removed=0
            while True:
                dead=[n for n in old_nodes if n.type not in {'GROUP_INPUT','GROUP_OUTPUT'} and not any(s.links for s in n.outputs)]
                if not dead: break
                for n in dead: old_nodes.remove(n);tree.nodes.remove(n);removed+=1
            patches.append({'level':level,'selector':selector.name,'new_output':new.node.name,'pruned_old_nodes':removed})
        out=next(n for n in tree.nodes if n.type=='GROUP_OUTPUT');geometry=incoming(out.inputs['Geometry'])
        tree.links.remove(out.inputs['Geometry'].links[0])
        for level,(_,_,source_u,front) in sorted(samples.items()):
            geometry=g.store(geometry,'pg_path_anchor_u'+str(level),source_u)
            geometry=g.store(geometry,'pg_path_front'+str(level),front)
        g.put(out.inputs['Geometry'],geometry)
        tree['pg_anchor_prefix_version']=2;tree['pg_anchor_minimum_slope']=.30
        assign_parameters(mod,{'Growth':1.,'Trunk Variation':0.,'Branch Variation':0.,'Foliage Variation':0.},defaults=False)
        zero_after=_mesh_probe(subject,bpy.data.scenes[recipe['scene']])
        assign_parameters(mod,saved,defaults=False)
        if any(zero_before[n]!=zero_after[n] for n in ('vertices','polygons','co_sha256')): raise RuntimeError('Zero-variation geometry changed '+key)
        records[key]={'group':tree.name,'before_signature':old_signature,'after_signature':compatible_tree_signature(tree),
                      'patches':patches,'zero_before':zero_before,'zero_after':zero_after,'node_count':len(tree.nodes)}
        print('__ANCHOR_PATCHED__ '+key,flush=True)
    recovered=restore_prototype_labs(registry)
    camera_names.update(value['camera'] for value in recovered.values())
    labs={s.name:frame_trunk_lab(s) for s in bpy.data.scenes if s.name.endswith(('_TrunkLab','_PrototypeLab'))}
    after=_protected(changed,groups)
    for name in recovered:
        after['scenes'].pop(name)
    for value in (before,after):
        for name in camera_names: value['objects'].pop(name,None)
    if before!=after: raise RuntimeError('Unexpected protected change: '+','.join(n for n in before if before[n]!=after[n]))
    record={'schema':'pcg-plants.prototype-anchor-patch.v2','source':str(source),'source_sha256':a.source_sha256,
            'policy':'Strictly monotone two-piece mapping on each parent leader prefix; endpoints 0/cut fixed; local slope >=.30. Source side tails and leader continuation attachments unchanged.',
            'diagnostic_attributes':'pg_path_anchor_uN mapped requested parent u before clipping; pg_path_frontN actual parent growth front',
            'recipes':records,'inspection_labs':labs,'restored_prototype_labs':recovered,
            'protected_before_sha256':_hash_record(before),'protected_after_sha256':_hash_record(after)}
    bpy.data.texts.new('PGP_AnchorPatch.json').write(json.dumps(record,ensure_ascii=False,indent=2))
    bpy.context.window.scene=bpy.data.scenes['PG_Mondstadt_PrototypeLab']
    subjects=sorted((o for o in bpy.context.scene.objects if o.type=='MESH' and o.modifiers.get('Growth Tree')),key=lambda o:o.name)
    if subjects:
        for obj in bpy.context.scene.objects: obj.select_set(False)
        subjects[0].select_set(True);bpy.context.view_layer.objects.active=subjects[0]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D': area.spaces.active.region_3d.view_perspective='CAMERA'
    output.parent.mkdir(parents=True,exist_ok=True);recovery.parent.mkdir(parents=True,exist_ok=True);receipt.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),check_existing=False,compress=True);shutil.copyfile(output,recovery)
    if file_sha(source)!=a.source_sha256 or file_sha(output)!=file_sha(recovery): raise RuntimeError('Source/recovery identity mismatch')
    record.update(output=str(output),output_sha256=file_sha(output),recovery=str(recovery),recovery_sha256=file_sha(recovery),
                  scripts_sha256={n:file_sha(SCRIPT.parent/n) for n in ('migrate_prototype_anchors.py','trunk_prototypes.py','growth_native_wood.py')})
    receipt.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print('__ANCHOR_V2_SAVED__ '+str(output),flush=True)


if __name__=='__main__':main()
