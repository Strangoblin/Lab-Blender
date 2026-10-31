"""Material-owned colour, a separate normal panel and editable author curves."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import bpy

HERE=Path(__file__).resolve()
ROOT=next(p for p in HERE.parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(HERE.parents[2]))
sys.dont_write_bytecode=True


def configure_debug_colour(tree):
    """Keep regular Color as a material default; geometry overrides debug only."""
    if tree.nodes.get('Debug Colour Override'): return tree
    group_in=next(n for n in tree.nodes if n.type=='GROUP_INPUT')
    colour=group_in.outputs['Color']
    targets=[link.to_socket for link in list(colour.links)]
    enabled=tree.nodes.new('ShaderNodeAttribute')
    enabled.name='Debug Colour Enabled'
    enabled.attribute_name='pcgp_debug_color_enabled'
    enabled.location=(-650.,-450.)
    debug=tree.nodes.new('ShaderNodeAttribute')
    debug.name='Debug Colour'
    debug.attribute_name='pcgp_debug_color'
    debug.location=(-650.,-680.)
    mix=tree.nodes.new('ShaderNodeMixRGB')
    mix.name='Debug Colour Override'
    mix.label='Material Color; geometry override for Debug4/5 only'
    mix.blend_type='MIX'
    mix.location=(-350.,-450.)
    tree.links.new(enabled.outputs['Fac'],mix.inputs[0])
    tree.links.new(colour,mix.inputs[1])
    tree.links.new(debug.outputs['Color'],mix.inputs[2])
    for target in targets: tree.links.new(mix.outputs['Color'],target)
    tree['pcgp_colour_contract']='Material Color default; pcgp_debug_color used only with explicit debug flag.'
    return tree


def _shared_shader_node(material):
    matches=[n for n in material.node_tree.nodes if n.type=='GROUP'
             and n.node_tree and n.node_tree.get('pcgp_role')=='shared-leaf-shader']
    if len(matches)!=1: raise ValueError('Expected one shared leaf shader on '+material.name)
    return matches[0]


def set_material_colour(material,colour):
    node=_shared_shader_node(material)
    for link in list(node.inputs['Color'].links): material.node_tree.links.remove(link)
    node.inputs['Color'].default_value=colour
    node.label='Leaf Surface | Color is the material default'
    material.diffuse_color=colour
    for old in list(material.node_tree.nodes):
        if (old.type=='ATTRIBUTE' and old.attribute_name=='pcgp_leaf_color'
                and not any(s.is_linked for s in old.outputs)):
            material.node_tree.nodes.remove(old)
    material['pcgp_colour_contract']='Leaf Surface.Color default; no GN base colour field'
    return material


def upgrade_controls(manifest,*,rebuild_foliage=True):
    from pcg.core.rna import assign_parameters
    from pcg_plants.formal.build import parameters
    from pcg_plants.formal.foliage import build_foliage_group
    from pcg_plants.formal.author_curve import build_author_curve_group
    rows=dict(manifest['recipes'],Handdrawn=manifest['handdrawn'])
    entries=[]
    for key,row in rows.items():
        host=bpy.data.objects[row['foliage_object']]
        mod=host.modifiers[row['foliage_modifier']]
        entries.append((key,host,mod,parameters(mod)))
    shader_copies,material_copies={},{}
    for key,host,mod,values in entries:
        original=values['Material']
        shader=_shared_shader_node(original).node_tree
        if shader.as_pointer() not in shader_copies:
            clone=shader.copy(); clone.name='PCGP_LeafShader_MaterialColour'
            configure_debug_colour(clone)
            shader_copies[shader.as_pointer()]=clone
        colour=tuple(values.get('Leaf Color',_shared_shader_node(original).inputs['Color'].default_value))
        cache_key=(original.as_pointer(),colour)
        if cache_key not in material_copies:
            material=original.copy()
            material.name='PCGP_'+key+'_Leaf_MaterialColour'
            _shared_shader_node(material).node_tree=shader_copies[shader.as_pointer()]
            set_material_colour(material,colour)
            material_copies[cache_key]=material
        values['Material']=material_copies[cache_key]
        values.pop('Leaf Color',None)
        values['Smooth Normal']=True
        # Give the foliage host an actual material slot, so Material Properties
        # can edit the same material referenced by its GN Set Material stage.
        material=values['Material']
        if material.name not in host.data.materials: host.data.materials.append(material)
        host.active_material_index=next(i for i,m in enumerate(host.data.materials) if m==material)
    if rebuild_foliage:
        group=build_foliage_group('PCGP_Foliage_MaterialControls',bpy.data.node_groups[manifest['smooth_group']])
    else: group=entries[0][2].node_group
    for key,host,mod,values in entries:
        old=mod.node_group
        mod.node_group=group
        assign_parameters(mod,values)
        if old!=group: old.use_fake_user=False
        host.update_tag(refresh={'OBJECT','DATA'})
    row=manifest['handdrawn']
    source=bpy.data.objects[row['curve_object']]
    matches=[m for m in source.modifiers if m.type=='NODES' and m.node_group
             and m.node_group.get('pcgp_role')=='author-curve-root']
    if len(matches)>1: raise ValueError('Multiple author curve modifiers')
    if matches:
        modifier=matches[0]
    else:
        author_group=build_author_curve_group()
        modifier=source.modifiers.new('PCG Author Curve','NODES')
        modifier.node_group=author_group
        assign_parameters(modifier,{'Resample':False,'Curve Segments per Unit':4.})
    row['curve_modifier']=modifier.name
    row['engine_group']=modifier.node_group.name
    row['author_curve']=True
    manifest['revision']='ui-material-v4'
    manifest['colour_contract']='Material Leaf Surface.Color default; geometry owns debug colours only'
    manifest['smooth_contract']={'panel':'Smooth Normal','default':True,'controls':['Smooth Normal','Normal Scale']}
    manifest['author_curve_contract']={'modifier':modifier.name,'resample_default':False,
        'density':'independent world-unit segments','radius':'native multiplier without taper re-encoding'}
    block=bpy.data.texts['PCGP_Manifest.json']
    block.clear();block.write(json.dumps(manifest,ensure_ascii=False,indent=2))
    if bpy.data.texts.get('PCGP_README.txt'):
        bpy.data.texts['PCGP_README.txt'].write('\nui-material-v4: Leaf Color is now Material > Leaf Surface > Color.\n'
            'Smooth Normal has its own panel and defaults ON.\n'
            'Handdrawn PCG Author Curve defaults to passthrough; enable Resample for independent world-unit density.\n')
    source.update_tag(refresh={'OBJECT','DATA'})
    bpy.context.view_layer.update()
    return manifest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source,output=Path(bpy.data.filepath),Path(args.output).resolve()
    if not bpy.app.background or not source.is_file() or output.exists() or source==output:
        raise ValueError('Saved background input and fresh candidate output required')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    identity=sha(source)
    manifest=json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string())
    upgrade_controls(manifest)
    output.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    if sha(source)!=identity: raise RuntimeError('Author input changed')
    receipt={'revision':'ui-material-v4','source':str(source),'source_sha256':identity,
        'output':str(output),'sha256':sha(output),'code':{p.name:sha(p) for p in HERE.parent.glob('*.py')}}
    output.with_suffix('.build.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print(json.dumps({'output':str(output),'sha256':sha(output)}))


if __name__=='__main__': main()
