import importlib.util, math
from pathlib import Path
import bpy
ROOT=Path(r'C:\Programs\Blender\Blender Project\Lab-B')
spec=importlib.util.spec_from_file_location('v2',ROOT/'.agents/agents/blender-agent/scripts/pcg_textures/build_sds_procedural_v2.py')
v2=importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
N=v2.N;L=v2.L;M=v2.M;M3=v2.M3;VM=v2.VM;vscale=v2.vscale;smooth=v2.smooth;mix_color=v2.mix_color;noise_fac=v2.noise_fac;apply_uv=v2.apply_uv;white_noise=v2.white_noise;bump_from_height=v2.bump_from_height

def flow(tree,uv,angle,loc):
    a=math.radians(angle); ca=math.cos(a); sa=math.sin(a)
    sep=N(tree,'ShaderNodeSeparateXYZ',(loc[0],loc[1])); L(tree,uv,sep.inputs['Vector']); u=sep.outputs['X']; v=sep.outputs['Y']
    ac=M3(tree,'MULTIPLY_ADD',u,ca,M(tree,'MULTIPLY',v,sa,(loc[0]+180,loc[1]-80)),(loc[0]+360,loc[1]+40))
    al=M3(tree,'MULTIPLY_ADD',u,sa,M(tree,'MULTIPLY',v,-ca,(loc[0]+180,loc[1]-220)),(loc[0]+360,loc[1]-160))
    return u,v,ac,al

def aniso(tree,al,ac,xf,yf,loc,label,detail=2.0,rough=0.55):
    c=N(tree,'ShaderNodeCombineXYZ',loc); L(tree,M(tree,'MULTIPLY',al,xf,(loc[0]-200,loc[1]+80)),c.inputs['X']); L(tree,M(tree,'MULTIPLY',ac,yf,(loc[0]-200,loc[1]-80)),c.inputs['Y']); c.inputs['Z'].default_value=0.0
    return noise_fac(tree,c.outputs['Vector'],1.0,detail,rough,0.0,(loc[0]+180,loc[1]),label)

def build(variant):
    tree=v2.generator_shell('TEST_Feather_Broad_'+variant,'layered feather flow')
    af=v2.v1.add_float; ac0=v2.v1.add_color
    af(tree,'Strands',110.0,10.0,240.0); af(tree,'Strand Width',0.52,0.1,1.0); af(tree,'Clump Scale',8.0,1.0,40.0); af(tree,'Distortion',0.62,0.0,1.0)
    ac0(tree,'Root Color',(0.022,0.032,0.230,1.0)); ac0(tree,'Tip Color',(0.145,0.235,0.930,1.0)); ac0(tree,'Clump Color',(0.055,0.075,0.360,1.0)); ac0(tree,'Highlight Color',(0.440,0.560,1.000,1.0))
    inp=N(tree,'NodeGroupInput',(-3600,0)); uv=apply_uv(tree,inp)
    u,v,across,along=flow(tree,uv,33.0,(-3100,400))
    low=noise_fac(tree,uv,2.2,2.0,0.55,0.0,(-3100,900),'flow_low'); low=M(tree,'SUBTRACT',low,0.5,(-2900,900))
    midn=noise_fac(tree,uv,6.0,2.0,0.5,0.0,(-3100,1060),'flow_mid'); midn=M(tree,'SUBTRACT',midn,0.5,(-2900,1060))
    dist=inp.outputs['Distortion']
    across=M(tree,'ADD',across,M(tree,'ADD',M(tree,'MULTIPLY',low,M(tree,'MULTIPLY',dist,0.10,(-2700,900)),(-2500,900)),M(tree,'MULTIPLY',midn,M(tree,'MULTIPLY',dist,0.018,(-2700,1060)),(-2500,1060)),(-2300,900)),(-2100,420),'across')
    along=M(tree,'ADD',along,M(tree,'MULTIPLY',midn,M(tree,'MULTIPLY',dist,0.06,(-2500,1120)),(-2300,1120)),(-2100,300),'along')
    broad=aniso(tree,along,across,0.55,13.0,(-1900,650),'broad',1.0,0.5)
    midf=aniso(tree,along,across,1.8,52.0,(-1900,850),'mid',2.0,0.55)
    fine=aniso(tree,along,across,4.5,165.0,(-1900,1050),'fine',2.0,0.55)
    ultra=aniso(tree,along,across,8.0,310.0,(-1900,1250),'ultra',1.0,0.5)
    # crossing flow (sparse)
    u2,v2_,ac2,al2=flow(tree,uv,-22.0,(-3100,1500))
    cross=aniso(tree,al2,ac2,2.5,110.0,(-1900,1500),'cross',2.0,0.55)
    crossmask=smooth(tree,noise_fac(tree,uv,3.2,2.0,0.55,0.0,(-1900,1700),'crossmask'),0.52,0.72,(-1700,1700))
    cross=M(tree,'MULTIPLY',M(tree,'SUBTRACT',cross,0.5,(-1500,1500)),M(tree,'MULTIPLY',crossmask,0.16 if variant!='C' else 0.24,(-1500,1580)),(-1300,1500))
    clump=noise_fac(tree,uv,inp.outputs['Clump Scale'],2.0,0.55,0.0,(-1500,1880),'clump'); cs=smooth(tree,clump,0.28,0.72,(-1300,1880))
    cloud=noise_fac(tree,VM(tree,'MULTIPLY',uv,(1.6,4.2,1.0),(-2100,1880)),1.0,3.0,0.55,0.15,(-1900,1880),'cloud')
    # tone: wide ridges plus fine barbs
    t=M(tree,'ADD',0.53,M(tree,'MULTIPLY',M(tree,'SUBTRACT',broad,0.5,(-1500,650)),0.30,(-1300,650)),(-1100,700))
    t=M(tree,'ADD',t,M(tree,'MULTIPLY',M(tree,'SUBTRACT',midf,0.5,(-1300,850)),0.18,(-1100,850)),(-900,760))
    t=M(tree,'ADD',t,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fine,0.5,(-1300,1050)),0.11,(-1100,1050)),(-700,780))
    t=M(tree,'ADD',t,M(tree,'MULTIPLY',M(tree,'SUBTRACT',ultra,0.5,(-1300,1250)),0.05,(-1100,1250)),(-500,800))
    t=M(tree,'ADD',t,cross,(-300,800))
    t=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',cs,0.5,(-700,1600)),0.10,t,(-100,900))
    t=M(tree,'ADD',t,M(tree,'MULTIPLY',M(tree,'SUBTRACT',cloud,0.5,(-900,1880)),0.10,(-700,1880)),(100,900),True)
    t=M(tree,'MULTIPLY',t,0.92 if variant=='B' else 1.0,(300,900)); t=M(tree,'ADD',t,0.04 if variant=='B' else 0.0,(450,900))
    c=mix_color(tree,t,inp.outputs['Root Color'],inp.outputs['Tip Color'],'MIX',(500,800),'root_tip')
    # broad ridge shadow/highlight
    bsh=smooth(tree,broad,0.30,0.46,(100,650),'broad_shadow'); bhi=smooth(tree,broad,0.55,0.72,(100,780),'broad_hi')
    c=mix_color(tree,M(tree,'MULTIPLY',bsh,0.24,(300,650)),c,inp.outputs['Clump Color'],'MIX',(700,800),'broad_shadow_mix')
    c=mix_color(tree,M(tree,'MULTIPLY',bhi,0.22,(300,780)),c,inp.outputs['Highlight Color'],'MIX',(850,800),'broad_hi_mix')
    # fine highlights: sharp and sparse
    hi=smooth(tree,fine,0.58,0.74,(100,1050),'fine_hi'); hi2=smooth(tree,ultra,0.62,0.80,(100,1200),'ultra_hi')
    hi=M(tree,'MAXIMUM',hi,M(tree,'MULTIPLY',hi2,0.7,(280,1200)),(450,1080))
    c=mix_color(tree,M(tree,'MULTIPLY',hi,0.62 if variant!='C' else 0.72,(600,1050)),c,inp.outputs['Highlight Color'],'MIX',(950,800),'fine_highlight')
    shadow=smooth(tree,fine,0.18,0.34,(100,930),'fine_lo'); c=mix_color(tree,M(tree,'MULTIPLY',shadow,0.36,(600,930)),c,inp.outputs['Clump Color'],'MIX',(1100,800),'fine_shadow')
    c=mix_color(tree,M(tree,'MULTIPLY',cs,0.12,(600,1600)),c,inp.outputs['Clump Color'],'MIX',(1250,800),'clump_tint')
    c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(1400,800),'tint')
    h=M(tree,'ADD',0.18,M(tree,'MULTIPLY',broad,0.22,(900,600)),(1100,600),False,'h'); h=M(tree,'ADD',h,M(tree,'MULTIPLY',midf,0.28,(1000,500)),(1200,550)); h=M(tree,'ADD',h,M(tree,'MULTIPLY',fine,0.26,(1100,400)),(1300,500)); h=M(tree,'ADD',h,M(tree,'MULTIPLY',hi,0.10,(1200,300)),(1400,450))
    normal=bump_from_height(tree,h,inp.outputs['Normal Strength'],0.018,(1500,350))
    ao=M(tree,'ADD',0.58,M(tree,'MULTIPLY',midf,0.22,(1200,200)),(1400,220),False,'ao1'); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',fine,0.18,(1300,100)),(1500,180),True)
    v2.finish_group(tree,c,h,inp.outputs['Roughness'],inp.outputs['Metallic'],normal,ao)
    return tree

def render(variant,path):
    bpy.ops.wm.read_factory_settings(use_empty=True); g=build(variant)
    mat=bpy.data.materials.new('M');mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear();out=N(nt,'ShaderNodeOutputMaterial',(600,0));em=N(nt,'ShaderNodeEmission',(350,0));gr=N(nt,'ShaderNodeGroup',(0,0));gr.node_tree=g
    gr.inputs['Strands'].default_value=110;gr.inputs['Strand Width'].default_value=0.52;gr.inputs['Clump Scale'].default_value=8;gr.inputs['Distortion'].default_value=0.62;gr.inputs['Seed'].default_value=2;gr.inputs['Roughness'].default_value=0.612;gr.inputs['Normal Strength'].default_value=0.35
    L(nt,gr.outputs['BaseColor'],em.inputs['Color']);L(nt,em.outputs[0],out.inputs['Surface'])
    bpy.ops.mesh.primitive_plane_add(size=2);p=bpy.context.object;uv=p.data.uv_layers.new(name='UV')
    for l in p.data.loops:
        co=p.data.vertices[l.vertex_index].co;uv.data[l.index].uv=((co.x+1)*.5,(co.y+1)*.5)
    p.data.materials.append(mat)
    sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=1;sc.cycles.use_denoising=False;sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.view_settings.exposure=0;sc.view_settings.gamma=1;sc.render.resolution_x=512;sc.render.resolution_y=512;sc.render.resolution_percentage=100
    cd=bpy.data.cameras.new('C');cd.type='ORTHO';cd.ortho_scale=2;c=bpy.data.objects.new('C',cd);sc.collection.objects.link(c);c.location=(0,0,2);sc.camera=c
    sc.world=bpy.data.worlds.new('W');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
    sc.render.filepath=str(path);bpy.ops.render.render(write_still=True);print('RENDERED',variant)

base=ROOT/'Data/261018-PCG-Textures/SDS-Procedural-v2/reports'
for variant in 'ABC':
    render(variant,base/f'test_feather_broad_{variant}.png')
print('DONE')
