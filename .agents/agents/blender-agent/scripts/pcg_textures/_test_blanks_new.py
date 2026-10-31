import importlib.util
from pathlib import Path
import bpy
ROOT=Path(r'C:\Programs\Blender\Blender Project\Lab-B')
spec=importlib.util.spec_from_file_location('v2',ROOT/'.agents/agents/blender-agent/scripts/pcg_textures/build_sds_procedural_v2.py')
v2=importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
N=v2.N;L=v2.L;M=v2.M;M3=v2.M3;VM=v2.VM;vscale=v2.vscale;smooth=v2.smooth;mix_color=v2.mix_color;noise_fac=v2.noise_fac;apply_uv=v2.apply_uv;white_noise=v2.white_noise;edge_band=v2.edge_band;bump_from_height=v2.bump_from_height

def build_blanks_new():
 tree=v2.generator_shell('TEST_Blanks','test blanks')
 af=v2.v1.add_float; ac=v2.v1.add_color
 af(tree,'Panel Rows',10.0,1.0,40.0); af(tree,'Gap Width',0.002,0.0,0.02); af(tree,'Bevel Width',0.008,0.0,0.05); af(tree,'Cloud Scale',2.1,0.2,20.0)
 ac(tree,'Color A',(0.6409,0.3333,0.2490,1.0)); ac(tree,'Color B',(0.8493,0.4736,0.3693,1.0)); ac(tree,'Color C',(0.9941,0.7371,0.6032,1.0)); ac(tree,'Stain Color',(0.2153,0.1031,0.0748,1.0))
 inp=N(tree,'NodeGroupInput',(-3200,0)); uv=apply_uv(tree,inp); sep=N(tree,'ShaderNodeSeparateXYZ',(-2850,300)); L(tree,uv,sep.inputs['Vector']); u=sep.outputs['X']; v=sep.outputs['Y']
 rows=inp.outputs['Panel Rows']; pv=M(tree,'MULTIPLY',v,rows,(-2600,500)); vf=M(tree,'FRACT',pv,None,(-2450,500)); vr=M(tree,'FLOOR',pv,None,(-2450,380))
 edge=M(tree,'MINIMUM',vf,M(tree,'SUBTRACT',1.0,vf,(-2300,440)),(-2150,500)); edge=M(tree,'DIVIDE',edge,rows,(-2000,500),label='Panel_Seam_Dist')
 wob=noise_fac(tree,uv,10.0,2.0,0.5,0.0,(-2100,650),'Seam_Wobble'); edge=M(tree,'MAXIMUM',M(tree,'ADD',edge,M(tree,'MULTIPLY',M(tree,'SUBTRACT',wob,0.5,(-1950,650)),0.0015,(-1800,650)),(-1650,580)),0.0,(-1500,580))
 face,seam=edge_band(tree,edge,inp.outputs['Gap Width'],inp.outputs['Bevel Width'],(-1350,500)); gapf=M(tree,'SUBTRACT',1.0,face,(-1100,400),False,'Gap_Factor')
 rc=N(tree,'ShaderNodeCombineXYZ',(-2200,800)); L(tree,vr,rc.inputs['X']); L(tree,inp.outputs['Seed'],rc.inputs['Y'])
 rr=white_noise(tree,rc.outputs['Vector'],(-2000,800),'Row_Random'); rr2=white_noise(tree,rc.outputs['Vector'],(-2000,700),'Row_Random_B',w=9.1)
 warp=noise_fac(tree,uv,2.6,3.0,0.55,0.25,(-2500,950),'Surface_Warp'); wc=M(tree,'SUBTRACT',warp,0.5,(-2300,950))
 # broad horizontal smears
 bx=M3(tree,'MULTIPLY_ADD',u,1.6,M(tree,'MULTIPLY',wc,0.30,(-2150,1080)),(-2000,1020))
 by=M3(tree,'MULTIPLY_ADD',v,32.0,M(tree,'MULTIPLY',wc,0.9,(-2150,960)),(-2000,900))
 bv=N(tree,'ShaderNodeCombineXYZ',(-1850,980)); L(tree,bx,bv.inputs['X']); L(tree,by,bv.inputs['Y']); bv.inputs['Z'].default_value=0.0
 broad=noise_fac(tree,bv.outputs['Vector'],1.0,1.3,0.5,0.0,(-1700,980),'Broad_Streak')
 # fine brushed lines
 fx=M3(tree,'MULTIPLY_ADD',u,5.0,M(tree,'MULTIPLY',wc,0.18,(-2150,1240)),(-2000,1240))
 fy=M3(tree,'MULTIPLY_ADD',v,150.0,M(tree,'MULTIPLY',wc,0.7,(-2150,1120)),(-2000,1120))
 fv=N(tree,'ShaderNodeCombineXYZ',(-1850,1180)); L(tree,fx,fv.inputs['X']); L(tree,fy,fv.inputs['Y']); fv.inputs['Z'].default_value=0.0
 fine=noise_fac(tree,fv.outputs['Vector'],1.0,2.0,0.5,0.0,(-1700,1180),'Fine_Brush')
 cloud=noise_fac(tree,uv,inp.outputs['Cloud Scale'],4.0,0.6,0.3,(-2000,1380),'Soft_Mottle')
 tone=noise_fac(tree,VM(tree,'MULTIPLY',uv,(2.0,4.5,1.0),(-2150,1520)),1.0,2.0,0.55,0.0,(-1950,1520),'Tone_Cloud')
 bc=smooth(tree,broad,0.32,0.68,(-1500,980),'Broad_Contrast'); fc=smooth(tree,fine,0.30,0.70,(-1500,1180),'Fine_Contrast'); tc=smooth(tree,tone,0.30,0.70,(-1700,1520),'Tone_Contrast'); cc=smooth(tree,cloud,0.30,0.72,(-1700,1380),'Cloud_Contrast')
 cab=mix_color(tree,rr,inp.outputs['Color A'],inp.outputs['Color B'],'MIX',(-1100,1300),'Plane_Mix')
 c=vscale(tree,cab,M3(tree,'MULTIPLY_ADD',rr2,0.22,0.93,(-1000,1420),'Row_Brightness'),(-900,1300),'Row_Tone')
 c=mix_color(tree,M(tree,'MULTIPLY',tc,0.36,(-1000,1520)),c,inp.outputs['Color C'],'MIX',(-750,1300),'Broad_Tone')
 c=mix_color(tree,M(tree,'MULTIPLY',cc,0.20,(-900,1380)),c,inp.outputs['Stain Color'],'MIX',(-600,1300),'Cloud_Stain')
 c=vscale(tree,c,M3(tree,'MULTIPLY_ADD',bc,0.18,0.90,(-700,1450),'Broad_Scale'),(-450,1300),'Broad_Brush')
 c=vscale(tree,c,M3(tree,'MULTIPLY_ADD',fc,0.10,0.95,(-650,1550),'Fine_Scale'),(-300,1300),'Fine_Brush')
 c=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,fine,0.62,0.88,(-500,1200)),0.28,(-350,1200)),c,inp.outputs['Color C'],'MIX',(-100,1300),'Highlights')
 c=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,fine,0.08,0.30,(-500,1080)),0.02,(-350,1080)),c,inp.outputs['Stain Color'],'MIX',(100,1300),'Dark_Brush')
 # bevel highlight and seam
 g=inp.outputs['Gap Width']; b=inp.outputs['Bevel Width']
 r1=smooth(tree,edge,M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.10,(-200,1650)),(-150,1700)),M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.45,(-150,1760)),(-50,1700)),(50,1700),'Rim_Up')
 r2=M(tree,'SUBTRACT',1.0,smooth(tree,edge,M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.55,(-150,1820)),(0,1820)),M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.95,(-150,1880)),(50,1820)),(200,1820),'Rim_Down'),(100,1760))
 rim=M(tree,'MULTIPLY',r1,r2,(300,1750),False,'Rim')
 c=mix_color(tree,M(tree,'MULTIPLY',rim,0.70,(350,1750)),c,inp.outputs['Color C'],'MIX',(550,1300),'Bevel_Highlight')
 gcore=M(tree,'SUBTRACT',1.0,smooth(tree,edge,inp.outputs['Gap Width'],M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.35,(700,1180)),(750,1240)),(850,1180)),(1000,1240),False,'Gap_Core')
 c=mix_color(tree,gcore,c,inp.outputs['Stain Color'],'MIX',(750,1300),'Seam_Color')
 c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(950,1300),'Tint')
 height=M(tree,'ADD',0.30,M(tree,'MULTIPLY',face,0.70,(700,900)),(900,900),False,'Height')
 height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fc,0.5,(800,800)),0.010,(950,800)),(1100,850))
 height=M(tree,'MINIMUM',height,1.0,(1250,850))
 rough=M3(tree,'MULTIPLY_ADD',fc,0.10,0.28,(900,650),'Rough_Base'); rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rr,0.5,(900,550)),0.05,(1050,600)),(1200,650),True)
 normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.010,(1250,400))
 onev=M(tree,'ADD',1.0,0.0,(1100,250),False,'AO_White')
 v2.finish_group(tree,c,height,rough,inp.outputs['Metallic'],normal,onev)
 return tree

bpy.ops.wm.read_factory_settings(use_empty=True)
g=build_blanks_new()
mat=bpy.data.materials.new('M');mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear();out=N(nt,'ShaderNodeOutputMaterial',(600,0));em=N(nt,'ShaderNodeEmission',(350,0));gr=N(nt,'ShaderNodeGroup',(0,0));gr.node_tree=g
gr.inputs['Panel Rows'].default_value=10;gr.inputs['Gap Width'].default_value=0.0012;gr.inputs['Bevel Width'].default_value=0.007;gr.inputs['Cloud Scale'].default_value=2.1;gr.inputs['Seed'].default_value=1;gr.inputs['Roughness'].default_value=0.35;gr.inputs['Normal Strength'].default_value=0.12
L(nt,gr.outputs['BaseColor'],em.inputs['Color']);L(nt,em.outputs[0],out.inputs['Surface'])
bpy.ops.mesh.primitive_plane_add(size=2);p=bpy.context.object;uv=p.data.uv_layers.new(name='UV')
for l in p.data.loops:
 co=p.data.vertices[l.vertex_index].co;uv.data[l.index].uv=((co.x+1)*.5,(co.y+1)*.5)
p.data.materials.append(mat)
sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=1;sc.cycles.use_denoising=False;sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.view_settings.exposure=0;sc.view_settings.gamma=1;sc.render.resolution_x=512;sc.render.resolution_y=512;sc.render.resolution_percentage=100
cd=bpy.data.cameras.new('C');cd.type='ORTHO';cd.ortho_scale=2;c=bpy.data.objects.new('C',cd);sc.collection.objects.link(c);c.location=(0,0,2);sc.camera=c
sc.world=bpy.data.worlds.new('W');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
sc.render.filepath=str(ROOT/'Data/261018-PCG-Textures/SDS-Procedural-v2/reports/test_blanks_new.png');bpy.ops.render.render(write_still=True);print('DONE')




