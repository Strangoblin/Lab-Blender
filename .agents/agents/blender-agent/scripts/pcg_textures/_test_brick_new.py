import importlib.util, math
from pathlib import Path
import bpy
ROOT=Path(r'C:\Programs\Blender\Blender Project\Lab-B')
spec=importlib.util.spec_from_file_location('v2',ROOT/'.agents/agents/blender-agent/scripts/pcg_textures/build_sds_procedural_v2.py')
v2=importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
N=v2.N;L=v2.L;M=v2.M;M3=v2.M3;VM=v2.VM;vscale=v2.vscale;smooth=v2.smooth;mix_color=v2.mix_color;noise_fac=v2.noise_fac;apply_uv=v2.apply_uv;white_noise=v2.white_noise;edge_band=v2.edge_band;bump_from_height=v2.bump_from_height;grid_coords=v2.grid_coords;cell_random=v2.cell_random

def build_brick_new():
    tree=v2.generator_shell('TEST_Brick','test brick')
    af=v2.v1.add_float; ac=v2.v1.add_color
    af(tree,'Columns',9.0,1.0,64.0); af(tree,'Rows',30.0,1.0,128.0); af(tree,'Mortar Width',0.0018,0.0,0.02); af(tree,'Bevel Width',0.060,0.0,0.2)
    ac(tree,'Color A',(0.3013,0.2597,0.2215,1.0)); ac(tree,'Color B',(0.2736,0.2356,0.2011,1.0)); ac(tree,'Color C',(0.2438,0.2087,0.1778,1.0)); ac(tree,'Color D',(0.4800,0.4200,0.3600,1.0)); ac(tree,'Mortar Color',(0.1600,0.1450,0.1250,1.0))
    inp=N(tree,'NodeGroupInput',(-3400,0)); uv=apply_uv(tree,inp); sep=N(tree,'ShaderNodeSeparateXYZ',(-3000,300)); L(tree,uv,sep.inputs['Vector'])
    # Wavy, hand-laid cell boundaries.
    wx=noise_fac(tree,VM(tree,'MULTIPLY',uv,(2.8,6.0,1.0),(-3000,700),'Warp_Coords_X'),1.0,3.0,0.55,0.0,(-2800,700),'Warp_X'); wx=M(tree,'MULTIPLY',M(tree,'SUBTRACT',wx,0.5,(-2600,700)),0.0085,(-2450,700))
    wy=noise_fac(tree,VM(tree,'MULTIPLY',uv,(5.0,2.8,1.0),(-3000,900),'Warp_Coords_Y'),1.0,3.0,0.55,0.0,(-2800,900),'Warp_Y'); wy=M(tree,'MULTIPLY',M(tree,'SUBTRACT',wy,0.5,(-2600,900)),0.0065,(-2450,900))
    wv=N(tree,'ShaderNodeCombineXYZ',(-2300,780)); L(tree,wx,wv.inputs['X']); L(tree,wy,wv.inputs['Y']); wv.inputs['Z'].default_value=0.0
    warped=VM(tree,'ADD',uv,wv.outputs['Vector'],(-2150,500),'Warped_UV')
    g=grid_coords(tree,warped,inp.outputs['Columns'],inp.outputs['Rows'],True,(-1950,200))
    chip=noise_fac(tree,warped,64.0,2.0,0.55,0.0,(-1900,620),'Edge_Chips')
    edge=M(tree,'ADD',g['edge'],M(tree,'MULTIPLY',M(tree,'SUBTRACT',chip,0.5,(-1720,620)),0.0050,(-1570,620)),(-1400,600),label='Brick_Edge_Irregular')
    face,seam=edge_band(tree,edge,inp.outputs['Mortar Width'],inp.outputs['Bevel Width'],(-1200,520))
    gap=M(tree,'SUBTRACT',1.0,seam,(-1000,420),False,'Mortar_Mask')
    # Per-brick colour, broad stains and vertical weathering.
    r1=cell_random(tree,g['col'],g['row'],inp.outputs['Seed'],(-1800,1080),'Brick_Random_A'); r2=cell_random(tree,g['col'],g['row'],inp.outputs['Seed'],(-1800,960),'Brick_Random_B',offset=13.7); r3=cell_random(tree,g['col'],g['row'],inp.outputs['Seed'],(-1800,840),'Brick_Random_C',offset=27.1)
    coarse=noise_fac(tree,VM(tree,'MULTIPLY',uv,(1.8,5.0,1.0),(-1750,1320)),1.0,4.0,0.58,0.2,(-1550,1320),'Broad_Grime')
    mid=noise_fac(tree,VM(tree,'MULTIPLY',uv,(3.2,15.0,1.0),(-1750,1500)),1.0,4.0,0.55,0.2,(-1550,1500),'Vertical_Grime')
    fine=noise_fac(tree,warped,54.0,4.0,0.55,0.0,(-1550,1180),'Fine_Grime')
    mott=noise_fac(tree,warped,12.0,5.0,0.55,0.2,(-1550,1660),'Mottle')
    c_ab=mix_color(tree,M3(tree,'MULTIPLY_ADD',r1,0.78,0.11,(-1300,1460),'Plane_Random'),inp.outputs['Color A'],inp.outputs['Color B'],'MIX',(-1050,1420),'Plane_Mix')
    c2=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,coarse,0.42,0.78,(-1320,1280),'Coarse_Select'),0.34,(-1120,1280)),c_ab,inp.outputs['Color C'],'MIX',(-850,1420),'Grime_Color')
    c3=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,mid,0.38,0.76,(-1320,1500),'Mid_Select'),0.24,(-1120,1500)),c2,inp.outputs['Color D'],'MIX',(-650,1420),'Weather_Color')
    bright=M3(tree,'MULTIPLY_ADD',r2,0.28,0.85,(-1050,1700),'Brick_Brightness')
    c4=vscale(tree,c3,bright,(-430,1420),'Per_Brick_Brightness')
    c5=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,mott,0.38,0.72,(-900,1660),'Mottle_Select'),0.16,(-700,1660)),c4,inp.outputs['Color D'],'MIX',(-220,1420),'Mottle_Color')
    c6=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,fine,0.10,0.32,(-900,1180),'Fine_Dark'),0.10,(-700,1180)),c5,inp.outputs['Color C'],'MIX',(0,1420),'Fine_Grain')
    # Rounded bevel: bright inner lip plus soft dark edge.
    lip1=smooth(tree,edge,M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.15,(0,1700)),(-50,1760)),M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.38,(0,1820)),(50,1760)),(200,1760),'Lip_Up')
    lip2=M(tree,'SUBTRACT',1.0,smooth(tree,edge,M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.46,(0,1880)),(50,1880)),M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.90,(0,1940)),(100,1880)),(250,1880),'Lip_Down'),(200,1800))
    lip=M(tree,'MULTIPLY',lip1,lip2,(400,1800),False,'Bevel_Lip')
    c7=mix_color(tree,M(tree,'MULTIPLY',lip,1.0,(450,1800)),c6,inp.outputs['Color D'],'MIX',(650,1420),'Bevel_Highlight')
    shade=M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,face,(500,1300)),M(tree,'SUBTRACT',1.0,gap,(500,1240)),(650,1280))
    c8=mix_color(tree,M(tree,'MULTIPLY',shade,0.55,(750,1400)),c7,inp.outputs['Mortar Color'],'MIX',(850,1420),'Mortar_Shadow')
    c9=mix_color(tree,M(tree,'MULTIPLY',gap,0.78,(900,1420)),c8,inp.outputs['Mortar Color'],'MIX',(1050,1420),'Mortar_Color')
    c10=mix_color(tree,1.0,c9,inp.outputs['Tint'],'MULTIPLY',(1250,1420),'Tint')
    # Rounded height profile and white AO like the SDS export.
    height=M(tree,'ADD',0.16,M(tree,'MULTIPLY',face,0.78,(850,900)),(1050,900),False,'Brick_Height')
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',coarse,0.5,(900,760)),0.025,(1100,800)))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fine,0.5,(1100,700)),0.010,(1250,760)))
    rough=M3(tree,'MULTIPLY_ADD',mid,0.10,0.90,(950,500),'Roughness'); rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',r1,0.5,(950,400)),0.04,(1100,450)),(1250,500),True)
    normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.009,(1250,250))
    onev=M(tree,'ADD',1.0,0.0,(1250,100),False,'AO_White')
    v2.finish_group(tree,c10,height,rough,inp.outputs['Metallic'],normal,onev)
    return tree

bpy.ops.wm.read_factory_settings(use_empty=True); g=build_brick_new()
mat=bpy.data.materials.new('M');mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear();out=N(nt,'ShaderNodeOutputMaterial',(600,0));em=N(nt,'ShaderNodeEmission',(350,0));gr=N(nt,'ShaderNodeGroup',(0,0));gr.node_tree=g
gr.inputs['Columns'].default_value=9;gr.inputs['Rows'].default_value=30;gr.inputs['Mortar Width'].default_value=.0018;gr.inputs['Bevel Width'].default_value=.060;gr.inputs['Seed'].default_value=7;gr.inputs['Roughness'].default_value=1.0;gr.inputs['Normal Strength'].default_value=.35
L(nt,gr.outputs['BaseColor'],em.inputs['Color']);L(nt,em.outputs[0],out.inputs['Surface'])
bpy.ops.mesh.primitive_plane_add(size=2);p=bpy.context.object;uv=p.data.uv_layers.new(name='UV')
for l in p.data.loops:
 co=p.data.vertices[l.vertex_index].co;uv.data[l.index].uv=((co.x+1)*.5,(co.y+1)*.5)
p.data.materials.append(mat)
sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=1;sc.cycles.use_denoising=False;sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.view_settings.exposure=0;sc.view_settings.gamma=1;sc.render.resolution_x=512;sc.render.resolution_y=512;sc.render.resolution_percentage=100
cd=bpy.data.cameras.new('C');cd.type='ORTHO';cd.ortho_scale=2;c=bpy.data.objects.new('C',cd);sc.collection.objects.link(c);c.location=(0,0,2);sc.camera=c
sc.world=bpy.data.worlds.new('W');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
sc.render.filepath=str(ROOT/'Data/261018-PCG-Textures/SDS-Procedural-v2/reports/test_brick_new.png');bpy.ops.render.render(write_still=True);print('DONE')
