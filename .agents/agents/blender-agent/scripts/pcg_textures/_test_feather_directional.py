import importlib.util, math
from pathlib import Path
import bpy
ROOT=Path(r'C:\Programs\Blender\Blender Project\Lab-B')
spec=importlib.util.spec_from_file_location('v2',ROOT/'.agents/agents/blender-agent/scripts/pcg_textures/build_sds_procedural_v2.py')
v2=importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
N=v2.N;L=v2.L;M=v2.M;M3=v2.M3;VM=v2.VM;vscale=v2.vscale;smooth=v2.smooth;mix_color=v2.mix_color;noise_fac=v2.noise_fac;apply_uv=v2.apply_uv;white_noise=v2.white_noise;bump_from_height=v2.bump_from_height

def palette(tree):
    af=v2.v1.add_float; ac=v2.v1.add_color
    af(tree,'Strands',110.0,10.0,240.0); af(tree,'Strand Width',0.52,0.1,1.0); af(tree,'Clump Scale',8.0,1.0,40.0); af(tree,'Distortion',0.62,0.0,1.0)
    ac(tree,'Root Color',(0.020,0.030,0.220,1.0)); ac(tree,'Tip Color',(0.170,0.260,0.930,1.0)); ac(tree,'Clump Color',(0.055,0.075,0.360,1.0)); ac(tree,'Highlight Color',(0.430,0.540,1.000,1.0))

def frame(tree, uv, angle_deg, loc=(0,0)):
    a=math.radians(angle_deg); ca=math.cos(a); sa=math.sin(a)
    sep=N(tree,'ShaderNodeSeparateXYZ',(loc[0],loc[1])); L(tree,uv,sep.inputs['Vector']); u=sep.outputs['X']; v=sep.outputs['Y']
    across=M3(tree,'MULTIPLY_ADD',u,ca,M(tree,'MULTIPLY',v,sa,(loc[0]+180,loc[1]-80)),(loc[0]+350,loc[1]+40))
    along=M3(tree,'MULTIPLY_ADD',u,sa,M(tree,'MULTIPLY',v,-ca,(loc[0]+180,loc[1]-220)),(loc[0]+350,loc[1]-160))
    return u,v,across,along

def warp(tree, across, along, dist, loc):
    w1=noise_fac(tree,VM(tree,'MULTIPLY',VM(tree,'ADD',M(tree,'MULTIPLY',across,0.0,(loc[0],loc[1])),M(tree,'MULTIPLY',along,0.0,(loc[0],loc[1])),(loc[0]+100,loc[1])),(1.0,1.0,1.0),(loc[0]+200,loc[1])),1.0,2.0,0.55,0.0,(loc[0]+300,loc[1]),'dummy') if False else None
    return across,along

def make_common(tree, name, desc):
    tree=v2.generator_shell(name,desc); palette(tree)
    inp=N(tree,'NodeGroupInput',(-3600,0)); uv=apply_uv(tree,inp)
    return tree,inp,uv

def streak_build():
    tree,inp,uv=make_common(tree=None,name='TEST_Feather_Streak',desc='anisotropic feather fibres')
    u,v,across,along=frame(tree,uv,33.0,(-3100,400))
    # deform the flow frame gently
    low=noise_fac(tree,uv,2.2,2.0,0.55,0.0,(-3100,900),'flow_low'); low=M(tree,'SUBTRACT',low,0.5,(-2900,900))
    mid=noise_fac(tree,uv,6.0,2.0,0.5,0.0,(-3100,1060),'flow_mid'); mid=M(tree,'SUBTRACT',mid,0.5,(-2900,1060))
    dist=inp.outputs['Distortion']
    across=M(tree,'ADD',across,M(tree,'ADD',M(tree,'MULTIPLY',low,M(tree,'MULTIPLY',dist,0.12,(-2700,900)),(-2500,900)),M(tree,'MULTIPLY',mid,M(tree,'MULTIPLY',dist,0.025,(-2700,1060)),(-2500,1060)),(-2300,900)),(-2100,420),'across_warp')
    along=M(tree,'ADD',along,M(tree,'MULTIPLY',mid,M(tree,'MULTIPLY',dist,0.08,(-2500,1120)),(-2300,1120)),(-2100,300),'along_warp')
    # two scales of elongated streaks
    s1=noise_fac(tree,N(tree,'ShaderNodeCombineXYZ',(-1900,700)),1.0,2.0,0.55,0.0,(-1700,700),'streak_a') if False else None
    def aniso(xfreq,yfreq,loc,label):
        c=N(tree,'ShaderNodeCombineXYZ',(loc[0],loc[1])); L(tree,M(tree,'MULTIPLY',along,xfreq,(loc[0]-200,loc[1]+80)),c.inputs['X']); L(tree,M(tree,'MULTIPLY',across,yfreq,(loc[0]-200,loc[1]-80)),c.inputs['Y']); c.inputs['Z'].default_value=0.0
        return noise_fac(tree,c.outputs['Vector'],1.0,2.0,0.55,0.0,(loc[0]+180,loc[1]),label)
    s1=aniso(2.5,80.0,(-1900,700),'streak_coarse')
    s2=aniso(6.0,180.0,(-1900,900),'streak_fine')
    # second crossing flow, sparse
    u2,v2_=u,v
    ca=math.cos(math.radians(-24)); sa=math.sin(math.radians(-24))
    across2=M3(tree,'MULTIPLY_ADD',u,ca,M(tree,'MULTIPLY',v,sa,(-2900,1500)),(-2700,1560)); along2=M3(tree,'MULTIPLY_ADD',u,sa,M(tree,'MULTIPLY',v,-ca,(-2900,1320)),(-2700,1380))
    cross=aniso(4.0,120.0,(-1900,1120),'streak_cross') if False else None
    c2=N(tree,'ShaderNodeCombineXYZ',(-1900,1120)); L(tree,M(tree,'MULTIPLY',along2,4.0,(-2100,1200)),c2.inputs['X']); L(tree,M(tree,'MULTIPLY',across2,120.0,(-2100,1040)),c2.inputs['Y']); c2.inputs['Z'].default_value=0.0
    cross=noise_fac(tree,c2.outputs['Vector'],1.0,2.0,0.55,0.0,(-1700,1120),'streak_cross')
    cross_mask=smooth(tree,noise_fac(tree,uv,3.5,2.0,0.55,0.0,(-1900,1280),'cross_patches'),0.48,0.72,(-1700,1280),'cross_select')
    cross=M(tree,'MULTIPLY',M(tree,'SUBTRACT',cross,0.5,(-1500,1120)),M(tree,'MULTIPLY',cross_mask,0.18,(-1500,1200)),(-1300,1120))
    t=M(tree,'ADD',M(tree,'ADD',M(tree,'MULTIPLY',s1,0.62,(-1500,700)),M(tree,'MULTIPLY',s2,0.30,(-1500,900)),(-1300,800)),cross,(-1100,800))
    t=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',t,0.5,(-900,800)),1.05,0.62,(-700,800),'tone')
    clump=noise_fac(tree,uv,inp.outputs['Clump Scale'],2.0,0.55,0.0,(-1500,1420),'clump'); cs=smooth(tree,clump,0.30,0.70,(-1300,1420),'clump_sel')
    t=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',cs,0.5,(-1100,1420)),0.10,t,(-900,1420))
    t=M(tree,'ADD',t,M(tree,'MULTIPLY',M(tree,'SUBTRACT',s1,0.5,(-900,600)),0.10,(-700,600)),(-500,700),True)
    c=mix_color(tree,t,inp.outputs['Root Color'],inp.outputs['Tip Color'],'MIX',(-300,700),'root_tip')
    hi=smooth(tree,s2,0.62,0.78,(-900,1000),'fine_hi'); c=mix_color(tree,M(tree,'MULTIPLY',hi,0.62,(-700,1000)),c,inp.outputs['Highlight Color'],'MIX',(-100,900),'highlight')
    lo=smooth(tree,s2,0.08,0.30,(-900,1160),'fine_lo'); c=mix_color(tree,M(tree,'MULTIPLY',lo,0.34,(-700,1160)),c,inp.outputs['Clump Color'],'MIX',(100,900),'shadow')
    c=mix_color(tree,M(tree,'MULTIPLY',cs,0.14,(-100,1300)),c,inp.outputs['Clump Color'],'MIX',(300,900),'clump_tint')
    c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(500,900),'tint')
    height=M(tree,'ADD',0.22,M(tree,'MULTIPLY',s1,0.46,(500,600)),(700,600),False,'h'); height=M(tree,'ADD',height,M(tree,'MULTIPLY',s2,0.26,(700,500)),(900,550)); height=M(tree,'ADD',height,M(tree,'MULTIPLY',hi,0.12,(800,400)),(1000,500))
    normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.018,(1100,350))
    ao=M(tree,'ADD',0.60,M(tree,'MULTIPLY',t,0.30,(800,200)),(1000,220),False,'ao1'); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',s1,0.10,(1000,120)),(1200,180),True)
    v2.finish_group(tree,c,height,inp.outputs['Roughness'],inp.outputs['Metallic'],normal,ao)
    return tree

def barb_build():
    tree,inp,uv=make_common(tree=None,name='TEST_Feather_Barb',desc='tapered feather barbs')
    u,v,across,along=frame(tree,uv,33.0,(-3100,400))
    low=noise_fac(tree,uv,2.2,2.0,0.55,0.0,(-3100,900),'flow_low'); low=M(tree,'SUBTRACT',low,0.5,(-2900,900))
    mid=noise_fac(tree,uv,6.0,2.0,0.5,0.0,(-3100,1060),'flow_mid'); mid=M(tree,'SUBTRACT',mid,0.5,(-2900,1060))
    dist=inp.outputs['Distortion']
    across=M(tree,'ADD',across,M(tree,'ADD',M(tree,'MULTIPLY',low,M(tree,'MULTIPLY',dist,0.12,(-2700,900)),(-2500,900)),M(tree,'MULTIPLY',mid,M(tree,'MULTIPLY',dist,0.02,(-2700,1060)),(-2500,1060)),(-2300,900)),(-2100,420),'across')
    along=M(tree,'ADD',along,M(tree,'MULTIPLY',mid,M(tree,'MULTIPLY',dist,0.06,(-2500,1120)),(-2300,1120)),(-2100,300),'along')
    s=M(tree,'MULTIPLY',across,inp.outputs['Strands'],(-1900,400)); sf=M(tree,'FRACT',s,None,(-1700,600)); sid=M(tree,'FLOOR',s,None,(-1700,480))
    sc=N(tree,'ShaderNodeCombineXYZ',(-1500,480)); L(tree,sid,sc.inputs['X']); L(tree,inp.outputs['Seed'],sc.inputs['Y'])
    r1=white_noise(tree,sc.outputs['Vector'],(-1300,480),'r1'); r2=white_noise(tree,sc.outputs['Vector'],(-1300,360),'r2',w=7.3); r3=white_noise(tree,sc.outputs['Vector'],(-1300,240),'r3',w=17.1)
    center=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',r1,0.5,(-1100,480)),0.34,0.5,(-900,480))
    basew=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',r2,0.5,(-1100,360)),0.26,inp.outputs['Strand Width'],(-900,360))
    # width varies along each strand; coordinate uses sid so variation follows one barb
    twc=N(tree,'ShaderNodeCombineXYZ',(-1100,720)); L(tree,M(tree,'MULTIPLY',along,2.6,(-1300,780)),twc.inputs['X']); L(tree,M(tree,'MULTIPLY',sid,0.37,( -1300,720)),twc.inputs['Y']); L(tree,M(tree,'MULTIPLY',inp.outputs['Seed'],0.11,(-1300,660)),twc.inputs['Z'])
    tw=noise_fac(tree,twc.outputs['Vector'],1.0,2.0,0.55,0.0,(-900,720),'taper'); tws=smooth(tree,tw,0.22,0.72,(-700,720)); width=M(tree,'MULTIPLY',basew,M3(tree,'MULTIPLY_ADD',tws,0.75,0.28,(-500,720)),(-300,400))
    dd=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',sf,center,(-900,600)),None,(-700,600))
    ribbon=M(tree,'SUBTRACT',1.0,smooth(tree,dd,M(tree,'MULTIPLY',width,0.20,(-500,500)),M(tree,'MULTIPLY',width,1.0,(-500,380)),(-300,540)),(-100,540),'ribbon')
    # longitudinal breaks
    bc=N(tree,'ShaderNodeCombineXYZ',(-1100,940)); L(tree,M(tree,'MULTIPLY',along,3.6,(-1300,1000)),bc.inputs['X']); L(tree,M(tree,'MULTIPLY',sid,0.23,(-1300,940)),bc.inputs['Y']); L(tree,M(tree,'MULTIPLY',inp.outputs['Seed'],0.17,(-1300,880)),bc.inputs['Z'])
    br=noise_fac(tree,bc.outputs['Vector'],1.0,2.0,0.55,0.0,(-900,940),'breaks'); bm=smooth(tree,br,0.24,0.42,(-700,940)); ribbon=M(tree,'MULTIPLY',ribbon,M3(tree,'MULTIPLY_ADD',bm,0.75,0.25,(-500,940)),(-300,900),'fragmented')
    # second crossing set
    ca=math.cos(math.radians(-24)); sa=math.sin(math.radians(-24))
    across2=M3(tree,'MULTIPLY_ADD',u,ca,M(tree,'MULTIPLY',v,sa,(-2900,1500)),(-2700,1560)); s2=M(tree,'MULTIPLY',across2,70.0,(-2500,1500)); sf2=M(tree,'FRACT',s2,None,(-2300,1560)); sid2=M(tree,'FLOOR',s2,None,(-2300,1440))
    c2=N(tree,'ShaderNodeCombineXYZ',(-2100,1440)); L(tree,sid2,c2.inputs['X']); L(tree,inp.outputs['Seed'],c2.inputs['Y'])
    q1=white_noise(tree,c2.outputs['Vector'],(-1900,1440),'q1'); q2=white_noise(tree,c2.outputs['Vector'],(-1900,1320),'q2',w=5.7)
    center2=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',q1,0.5,(-1700,1440)),0.4,0.5,(-1500,1440)); w2=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',q2,0.5,(-1700,1320)),0.3,0.36,(-1500,1320))
    dd2=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',sf2,center2,(-1300,1440)),None,(-1100,1440)); ribbon2=M(tree,'SUBTRACT',1.0,smooth(tree,dd2,M(tree,'MULTIPLY',w2,0.22,(-900,1400)),w2,(-700,1400)),(-500,1400))
    cm=smooth(tree,noise_fac(tree,uv,3.0,2.0,0.55,0.0,(-1500,1120),'cross_patch'),0.50,0.70,(-1300,1120)); ribbon2=M(tree,'MULTIPLY',ribbon2,M(tree,'MULTIPLY',cm,0.55,(-900,1120)),(-700,1200),'cross')
    shape=M(tree,'MAXIMUM',ribbon,M(tree,'MULTIPLY',ribbon2,0.55,(-700,1200)),(-300,700))
    grad=M(tree,'SUBTRACT',1.0,smooth(tree,dd,0,M(tree,'MULTIPLY',width,1.05,(-300,480)),(-100,480)),(100,520))
    t=M3(tree,'MULTIPLY_ADD',grad,0.55,0.34,(100,600),'strand_tone'); t=M(tree,'ADD',t,M(tree,'MULTIPLY',M(tree,'SUBTRACT',r1,0.5,(100,720)),0.08,(300,620)),(500,620),True)
    t=M(tree,'ADD',t,M(tree,'MULTIPLY',M(tree,'SUBTRACT',ribbon2,0.5,(100,840)),0.05,(300,840)),(500,720),True)
    clump=noise_fac(tree,uv,inp.outputs['Clump Scale'],2.0,0.55,0.0,(-1500,1700),'clump'); cs=smooth(tree,clump,0.30,0.70,(-1300,1700)); t=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',cs,0.5,(-1100,1700)),0.12,t,(500,820))
    c=mix_color(tree,t,inp.outputs['Root Color'],inp.outputs['Tip Color'],'MIX',(700,700),'root_tip')
    hi=smooth(tree,grad,0.58,0.90,(100,920)); c=mix_color(tree,M(tree,'MULTIPLY',hi,0.50,(300,920)),c,inp.outputs['Highlight Color'],'MIX',(900,700),'hi')
    c=mix_color(tree,M(tree,'MULTIPLY',cs,0.14,(300,1040)),c,inp.outputs['Clump Color'],'MIX',(1100,700),'clump_tint')
    c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(1300,700),'tint')
    height=M(tree,'ADD',0.20,M(tree,'MULTIPLY',grad,0.38,(900,500)),(1100,500),False,'h'); height=M(tree,'ADD',height,M(tree,'MULTIPLY',shape,0.28,(1000,400)),(1200,450)); height=M(tree,'ADD',height,M(tree,'MULTIPLY',ribbon2,0.10,(1100,300)),(1300,400))
    normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.018,(1400,300))
    ao=M(tree,'ADD',0.58,M(tree,'MULTIPLY',shape,0.32,(1100,180)),(1300,200),False,'ao1'); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',grad,0.08,(1300,100)),(1500,160),True)
    v2.finish_group(tree,c,height,inp.outputs['Roughness'],inp.outputs['Metallic'],normal,ao)
    return tree

def render(group,path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g=group()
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
    sc.render.filepath=str(path);bpy.ops.render.render(write_still=True);print('RENDERED',path)

base=ROOT/'Data/261018-PCG-Textures/SDS-Procedural-v2/reports'
render(streak_build,base/'test_feather_streak.png')
render(barb_build,base/'test_feather_barb.png')
print('DONE')
