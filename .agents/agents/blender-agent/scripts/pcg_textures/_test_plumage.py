import importlib.util, math
from pathlib import Path
import bpy
ROOT=Path(r'C:\Programs\Blender\Blender Project\Lab-B')
spec=importlib.util.spec_from_file_location('v2',ROOT/'.agents/agents/blender-agent/scripts/pcg_textures/build_sds_procedural_v2.py')
v2=importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
N=v2.N;L=v2.L;M=v2.M;M3=v2.M3;VM=v2.VM;vscale=v2.vscale;smooth=v2.smooth;mix_color=v2.mix_color;noise_fac=v2.noise_fac;apply_uv=v2.apply_uv;white_noise=v2.white_noise;bump_from_height=v2.bump_from_height

def build_feather_new():
 tree=v2.generator_shell('TEST_Feather','test feather')
 af=v2.v1.add_float; ac=v2.v1.add_color
 af(tree,'Strands',20.0,6.0,60.0); af(tree,'Strand Width',0.88,0.3,1.2); af(tree,'Clump Scale',4.0,1.0,40.0); af(tree,'Distortion',0.45,0.0,1.0)
 ac(tree,'Root Color',(0.0260,0.0360,0.2100,1.0)); ac(tree,'Tip Color',(0.2000,0.3000,0.9000,1.0)); ac(tree,'Clump Color',(0.0400,0.0550,0.3000,1.0)); ac(tree,'Highlight Color',(0.5000,0.6000,1.0000,1.0))
 inp=N(tree,'NodeGroupInput',(-3400,0)); uv=apply_uv(tree,inp); sep=N(tree,'ShaderNodeSeparateXYZ',(-3000,260)); L(tree,uv,sep.inputs['Vector']); u=sep.outputs['X']; v=sep.outputs['Y']
 # flow frame: across n=(0.84,0.55), along a=(0.55,-0.84)
 across=M3(tree,'MULTIPLY_ADD',u,0.84,M(tree,'MULTIPLY',v,0.55,(-2750,360)),(-2550,300),'Across_Base')
 along=M3(tree,'MULTIPLY_ADD',u,0.55,M(tree,'MULTIPLY',v,-0.84,(-2750,500)),(-2550,440),'Along_Base')
 w1=noise_fac(tree,uv,1.8,2.0,0.55,0.0,(-2950,700),'Flow_Warp_Low'); w2=noise_fac(tree,uv,5.0,2.0,0.5,0.0,(-2950,860),'Flow_Warp_Fine')
 wc1=M(tree,'SUBTRACT',w1,0.5,(-2750,700)); wc2=M(tree,'SUBTRACT',w2,0.5,(-2750,860))
 dist_amt=inp.outputs['Distortion']
 across=M(tree,'ADD',across,M(tree,'ADD',M(tree,'MULTIPLY',wc1,M(tree,'MULTIPLY',dist_amt,0.55,(-2550,700)),(-2350,700)),M(tree,'MULTIPLY',wc2,M(tree,'MULTIPLY',dist_amt,0.10,(-2550,860)),(-2350,860)),(-2150,760)),(-1950,300),label='Across_Warped')
 along=M(tree,'ADD',along,M(tree,'MULTIPLY',wc2,M(tree,'MULTIPLY',dist_amt,0.18,(-2350,900)),(-2150,900)),(-1950,440),label='Along_Warped')
 s=M(tree,'MULTIPLY',across,inp.outputs['Strands'],(-1750,320),'Strand_Index_Coord'); sf=M(tree,'FRACT',s,None,(-1550,600)); sid=M(tree,'FLOOR',s,None,(-1550,500))
 sc=N(tree,'ShaderNodeCombineXYZ',(-1350,500)); L(tree,sid,sc.inputs['X']); L(tree,inp.outputs['Seed'],sc.inputs['Y'])
 sr=white_noise(tree,sc.outputs['Vector'],(-1150,500),'Strand_Random'); sr2=white_noise(tree,sc.outputs['Vector'],(-1150,380),'Strand_Random_B',w=11.3); sr3=white_noise(tree,sc.outputs['Vector'],(-1150,260),'Strand_Random_C',w=23.7)
 center=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sr,0.5,(-950,500)),0.30,0.5,(-750,500),'Strand_Center')
 width=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sr2,0.5,(-950,380)),0.22,inp.outputs['Strand Width'],(-750,380),'Strand_Width')
 dd=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',sf,center,(-550,600)),None,(-400,600),'Across_Dist')
 ribbon=M(tree,'SUBTRACT',1.0,smooth(tree,dd,M(tree,'MULTIPLY',width,0.30,(-400,500)),M(tree,'MULTIPLY',width,0.98,(-400,380)),(-250,600),'Ribbon_Soft'),(-50,600),'Ribbon')
 grad=smooth(tree,M(tree,'SUBTRACT',sf,center,(-550,760)),M(tree,'MULTIPLY',width,-0.95,(-400,820)),M(tree,'MULTIPLY',width,0.95,(-400,880)),(-250,800),'Ribbon_Gradient')
 wave_angle=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sf,center,(-700,680)),2.0*math.pi,math.pi*0.5,(-500,680),'Wave_Angle')
 wave=M3(tree,'MULTIPLY_ADD',M(tree,'SINE',wave_angle,None,(-350,680)),0.5,0.5,(-200,680),'Wave_Profile')
 wave_hi=M(tree,'POWER',wave,9.0,(-50,780),'Wave_Ridge')
 # clump and taper
 clump=noise_fac(tree,uv,inp.outputs['Clump Scale'],2.0,0.55,0.0,(-1750,900),'Clump_Noise'); cs=smooth(tree,clump,0.28,0.72,(-1550,900),'Clump_Select')
 taper=noise_fac(tree,VM(tree,'MULTIPLY',uv,(2.5,1.4,1.0),(-1550,1080)),1.0,2.0,0.5,0.0,(-1350,1080),'Taper_Noise'); ts=smooth(tree,taper,0.30,0.55,(-1150,1080),'Taper_Select')
 break_field=noise_fac(tree,VM(tree,'MULTIPLY',uv,(7.0,19.0,1.0),(-1800,1220)),1.0,4.0,0.58,0.20,(-1600,1220),'Feather_Breaks')
 break_mask=smooth(tree,break_field,0.32,0.64,(-1400,1220),'Feather_Break_Mask')
 # fine fiber along flow
 fv=N(tree,'ShaderNodeCombineXYZ',(-1150,1240)); L(tree,M(tree,'MULTIPLY',along,26.0,(-1350,1300)),fv.inputs['X']); L(tree,M3(tree,'MULTIPLY_ADD',s,2.4,M(tree,'MULTIPLY',wc2,0.4,(-1350,1360)),(-1200,1360)),fv.inputs['Y']); fv.inputs['Z'].default_value=0.0
 fiber=noise_fac(tree,fv.outputs['Vector'],1.0,2.0,0.5,0.0,(-1000,1300),'Fibre')
 shape=M(tree,'MULTIPLY',ribbon,M3(tree,'MULTIPLY_ADD',cs,0.16,0.84,(-750,900),'Clump_Shape'),(50,700),'Strand_Shape'); shape=M(tree,'MULTIPLY',shape,M3(tree,'MULTIPLY_ADD',ts,0.22,0.78,(-250,900),'Taper_Shape'),(250,700))
 cfac=M3(tree,'MULTIPLY_ADD',M(tree,'POWER',wave,1.35,(-50,1000),'Wave_Color'),0.84,0.06,(250,1000),'Base_Tone'); cfac=M(tree,'MULTIPLY',cfac,M3(tree,'MULTIPLY_ADD',cs,0.24,0.88,(400,1120),'Clump_Tone'),(550,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',cs,0.5,(250,1240)),0.10,(450,1240)),(650,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',sr,0.5,(250,1360)),0.10,(450,1360)),(850,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fiber,0.5,(450,1480)),0.05,(650,1480)),(1000,1000),True)
 cfac=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',cfac,0.52,(450,1200),'Break_Delta'),M3(tree,'MULTIPLY_ADD',break_mask,0.72,0.28,(450,1280),'Break_Amount'),0.52,(700,1040),'Broken_Fibres')
 c=mix_color(tree,cfac,inp.outputs['Root Color'],inp.outputs['Tip Color'],'MIX',(1200,1000),'Root_Tip')
 c=mix_color(tree,M(tree,'MULTIPLY',wave_hi,0.38,(1300,840)),c,inp.outputs['Highlight Color'],'MIX',(1450,1000),'Ridge_Highlight')
 c=mix_color(tree,M(tree,'MULTIPLY',cs,0.18,(1050,840)),c,inp.outputs['Clump Color'],'MIX',(1400,1000),'Clump_Tint')
 sheen_up=smooth(tree,dd,M(tree,'MULTIPLY',width,0.62,(-100,460)),M(tree,'MULTIPLY',width,0.95,(-100,400)),(50,460),'Sheen_Edge')
 sheen_dn=M(tree,'SUBTRACT',1.0,smooth(tree,dd,M(tree,'MULTIPLY',width,0.98,(-100,340)),M(tree,'MULTIPLY',width,1.10,(-100,280)),(50,340),'Sheen_Fade'),(200,380))
 edge_hi=M(tree,'MULTIPLY',sheen_up,sheen_dn,(200,380),'Sheen_Band')
 c=mix_color(tree,M(tree,'MULTIPLY',edge_hi,0.30,(1200,840)),c,inp.outputs['Highlight Color'],'MIX',(1600,1000),'Sheen_Tint')
 c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(1800,1000),'Tint')
 height=M(tree,'ADD',0.25,M(tree,'MULTIPLY',wave,0.70,(1200,700)),(1400,700),False,'Fur_Height'); height=M(tree,'ADD',height,M(tree,'MULTIPLY',wave_hi,0.10,(1300,600)),(1500,650))
 normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.020,(1700,400))
 onev=M(tree,'ADD',1.0,0.0,(1500,250),False,'AO_White')
 v2.finish_group(tree,c,height,inp.outputs['Roughness'],inp.outputs['Metallic'],normal,onev)
 return tree

bpy.ops.wm.read_factory_settings(use_empty=True); g=build_feather_new()
mat=bpy.data.materials.new('M');mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear();out=N(nt,'ShaderNodeOutputMaterial',(600,0));em=N(nt,'ShaderNodeEmission',(350,0));gr=N(nt,'ShaderNodeGroup',(0,0));gr.node_tree=g
gr.inputs['Strands'].default_value=40;gr.inputs['Strand Width'].default_value=0.54;gr.inputs['Clump Scale'].default_value=8;gr.inputs['Distortion'].default_value=0.62;gr.inputs['Seed'].default_value=5;gr.inputs['Roughness'].default_value=0.612;gr.inputs['Normal Strength'].default_value=0.35
L(nt,gr.outputs['BaseColor'],em.inputs['Color']);L(nt,em.outputs[0],out.inputs['Surface'])
bpy.ops.mesh.primitive_plane_add(size=2);p=bpy.context.object;uv=p.data.uv_layers.new(name='UV')
for l in p.data.loops:
 co=p.data.vertices[l.vertex_index].co;uv.data[l.index].uv=((co.x+1)*.5,(co.y+1)*.5)
p.data.materials.append(mat)
sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=1;sc.cycles.use_denoising=False;sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.view_settings.exposure=0;sc.view_settings.gamma=1;sc.render.resolution_x=512;sc.render.resolution_y=512;sc.render.resolution_percentage=100
cd=bpy.data.cameras.new('C');cd.type='ORTHO';cd.ortho_scale=2;c=bpy.data.objects.new('C',cd);sc.collection.objects.link(c);c.location=(0,0,2);sc.camera=c
sc.world=bpy.data.worlds.new('W');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
base=ROOT/'Data/261018-PCG-Textures/SDS-Procedural-v2/reports'
sc.render.filepath=str(base/'test_feather_blue.png');bpy.ops.render.render(write_still=True)
gr.inputs['Root Color'].default_value=(0.2550,0.0850,0.0200,1.0);gr.inputs['Tip Color'].default_value=(0.9600,0.5200,0.2100,1.0);gr.inputs['Clump Color'].default_value=(0.2900,0.1000,0.0270,1.0);gr.inputs['Highlight Color'].default_value=(1.0000,0.8000,0.5200,1.0)
sc.render.filepath=str(base/'test_feather_orange.png');bpy.ops.render.render(write_still=True)
gr.inputs['Root Color'].default_value=(0.3800,0.3400,0.2100,1.0);gr.inputs['Tip Color'].default_value=(0.9900,0.9300,0.7000,1.0);gr.inputs['Clump Color'].default_value=(0.4200,0.3800,0.2400,1.0);gr.inputs['Highlight Color'].default_value=(1.0000,0.9800,0.8600,1.0)
sc.render.filepath=str(base/'test_feather_white.png');bpy.ops.render.render(write_still=True);print('DONE')

