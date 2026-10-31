import importlib.util, math
from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(r'C:\Programs\Blender\Blender Project\Lab-B')
spec=importlib.util.spec_from_file_location('v2',ROOT/'.agents/agents/blender-agent/scripts/pcg_textures/build_sds_procedural_v2.py')
v2=importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
N=v2.N; L=v2.L; M=v2.M; M3=v2.M3; VM=v2.VM; vscale=v2.vscale; smooth=v2.smooth; mix_color=v2.mix_color; noise_fac=v2.noise_fac
apply_uv=v2.apply_uv; white_noise=v2.white_noise; edge_band=v2.edge_band; bump_from_height=v2.bump_from_height

def build_wood_new():
    tree=v2.generator_shell('TEST_Wood','test wood')
    add_float=v2.v1.add_float; add_color=v2.v1.add_color
    add_float(tree,'Plank Rows',10.0,2.0,20.0)
    add_float(tree,'Gap Width',0.0018,0.0,0.02)
    add_float(tree,'Bevel Width',0.006,0.0,0.05)
    add_float(tree,'Grain Scale',1.0,0.1,4.0)
    add_color(tree,'Color A',(0.2235,0.1139,0.0619,1.0))
    add_color(tree,'Color B',(0.2679,0.1436,0.0830,1.0))
    add_color(tree,'Color C',(0.1965,0.0991,0.0528,1.0))
    add_color(tree,'Highlight Color',(0.3670,0.2140,0.1360,1.0))
    add_color(tree,'Seam Color',(0.0550,0.0310,0.0180,1.0))
    inp=N(tree,'NodeGroupInput',(-3600,0)); uv=apply_uv(tree,inp)
    sep=N(tree,'ShaderNodeSeparateXYZ',(-3200,300)); L(tree,uv,sep.inputs['Vector'])
    u=sep.outputs['X']; v=sep.outputs['Y']
    # diamond mask / edge
    au=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',u,0.5,(-3000,500)),None,(-2900,500))
    av=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',v,0.5,(-3000,420)),None,(-2900,420))
    mdist=M(tree,'ADD',au,av,(-2780,460),label='Diamond_L1')
    cmask=M(tree,'SUBTRACT',1.0,smooth(tree,mdist,0.494,0.506,(-2650,460),'Inside_Diamond'),(-2500,460),label='Central_Mask')
    dedge=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',mdist,0.5,(-2650,600)),None,(-2500,600),label='Diamond_Edge_Dist')
    # horizontal planks
    rows=inp.outputs['Plank Rows']
    pv=M(tree,'MULTIPLY',v,rows,(-3000,760))
    vf=M(tree,'FRACT',pv,None,(-2850,760)); vrow=M(tree,'FLOOR',pv,None,(-2850,650))
    vdist=M(tree,'MINIMUM',vf,M(tree,'SUBTRACT',1.0,vf,(-2700,700)),(-2550,760))
    vdist=M(tree,'DIVIDE',vdist,rows,(-2400,760),label='Horizontal_Seam_Dist')
    # quadrant masks
    ugt=smooth(tree,u,0.494,0.506,(-3000,980),'U_Right')
    vgt=smooth(tree,v,0.494,0.506,(-3000,1080),'V_Top')
    one=1.0
    mtl=M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,ugt,(-2850,980)),M(tree,'SUBTRACT',1.0,vgt,(-2850,1080)),(-2700,1020),label='Q_TL')
    mtr=M(tree,'MULTIPLY',ugt,M(tree,'SUBTRACT',1.0,vgt,(-2850,1160)),(-2700,1100),label='Q_TR')
    mbl=M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,ugt,(-2850,1240)),vgt,(-2700,1180),label='Q_BL')
    mbr=M(tree,'MULTIPLY',ugt,vgt,(-2700,1260),label='Q_BR')
    # diagonal coordinate
    da=M(tree,'SUBTRACT',M(tree,'SUBTRACT',1.0,u,(-2850,1400)),v,(-2700,1400))
    db=M(tree,'SUBTRACT',u,v,(-2850,1460))
    dc=M(tree,'SUBTRACT',v,u,(-2850,1520))
    dd=M(tree,'SUBTRACT',M(tree,'SUBTRACT',2.0,u,(-2850,1580)),v,(-2700,1580))
    dcoord=M(tree,'ADD',M(tree,'ADD',M(tree,'MULTIPLY',da,mtl,(-2550,1380)),M(tree,'MULTIPLY',db,mtr,(-2550,1440)),(-2400,1400)),M(tree,'ADD',M(tree,'MULTIPLY',dc,mbl,(-2550,1500)),M(tree,'MULTIPLY',dd,mbr,(-2550,1560)),(-2400,1520)),(-2250,1460),label='Diagonal_Coord')
    spacing=M(tree,'DIVIDE',1.41421356237,rows,(-2400,1660))
    q=M(tree,'DIVIDE',M(tree,'SUBTRACT',dcoord,0.5,(-2250,1640)),spacing,(-2100,1640),label='Diagonal_Index')
    qf=M(tree,'FRACT',q,None,(-1950,1640)); qrow=M(tree,'FLOOR',q,None,(-1950,1540))
    ddist=M(tree,'MULTIPLY',M(tree,'MINIMUM',qf,M(tree,'SUBTRACT',1.0,qf,(-1800,1600)),(-1650,1640)),spacing,(-1500,1640),label='Diagonal_Seam_Dist')
    # combine seam distances
    edge0=M(tree,'ADD',M(tree,'MULTIPLY',vdist,cmask,(-1800,1800)),M(tree,'MULTIPLY',ddist,M(tree,'SUBTRACT',1.0,cmask,(-1800,1720)),(-1650,1760)),(-1500,1760),label='Board_Seam_Dist')
    border=M(tree,'MINIMUM',M(tree,'MINIMUM',u,M(tree,'SUBTRACT',1.0,u,(-1650,1880)),(-1500,1880)),M(tree,'MINIMUM',v,M(tree,'SUBTRACT',1.0,v,(-1650,1940)),(-1500,1940)),(-1350,1900),label='Tile_Border_Dist')
    edge=M(tree,'MINIMUM',M(tree,'MINIMUM',edge0,dedge,(-1350,1760)),border,(-1200,1760),label='Seam_Distance')
    wob=noise_fac(tree,uv,7.0,2.0,0.5,0.0,(-1350,2020),'Seam_Wobble')
    edge=M(tree,'MAXIMUM',M(tree,'ADD',edge,M(tree,'MULTIPLY',M(tree,'SUBTRACT',wob,0.5,(-1200,2020)),0.0025,(-1050,2020)),(-900,1900)),0.0,(-750,1900),label='Seam_Distance_Wobble')
    face,seam=edge_band(tree,edge,inp.outputs['Gap Width'],inp.outputs['Bevel Width'],(-600,1900))
    # board ids
    cid=M(tree,'ADD',M(tree,'MULTIPLY',M(tree,'ADD',M(tree,'MULTIPLY',mtr,1.0,(-1800,2100)),M(tree,'MULTIPLY',mbl,2.0,(-1800,2160)),(-1650,2120)),4.0,(-1500,2120)),M(tree,'ADD',M(tree,'MULTIPLY',mbr,8.0,(-1650,2180)),qrow,(-1500,2180)),(-1350,2140))
    rowc=N(tree,'ShaderNodeCombineXYZ',(-2700,2300)); L(tree,vrow,rowc.inputs['X']); L(tree,inp.outputs['Seed'],rowc.inputs['Y'])
    rowr=white_noise(tree,rowc.outputs['Vector'],(-2500,2300),'Row_Random')
    rowr2=white_noise(tree,rowc.outputs['Vector'],(-2500,2200),'Row_Random_B',w=13.7)
    cc=N(tree,'ShaderNodeCombineXYZ',(-1150,2300)); L(tree,cid,cc.inputs['X']); L(tree,inp.outputs['Seed'],cc.inputs['Y'])
    corr=white_noise(tree,cc.outputs['Vector'],(-950,2300),'Corner_Random')
    corr2=white_noise(tree,cc.outputs['Vector'],(-950,2200),'Corner_Random_B',w=17.3)
    invc=M(tree,'SUBTRACT',1.0,cmask,(-750,2300))
    rnd=M(tree,'ADD',M(tree,'MULTIPLY',rowr,cmask,(-600,2300)),M(tree,'MULTIPLY',corr,invc,(-600,2200)),(-450,2260),label='Board_Random')
    rnd2=M(tree,'ADD',M(tree,'MULTIPLY',rowr2,cmask,(-600,2100)),M(tree,'MULTIPLY',corr2,invc,(-600,2000)),(-450,2060),label='Board_Random_B')
    # grain coords
    warp=noise_fac(tree,uv,3.2,3.0,0.55,0.25,(-3000,2500),'Grain_Warp')
    wc=M(tree,'SUBTRACT',warp,0.5,(-2800,2500))
    gx=M3(tree,'MULTIPLY_ADD',u,2.2,M(tree,'MULTIPLY',wc,0.35,(-2650,2600)),(-2500,2520))
    gy=M3(tree,'MULTIPLY_ADD',v,22.0,M(tree,'MULTIPLY',wc,1.2,(-2650,2500)),(-2500,2440))
    gvec=N(tree,'ShaderNodeCombineXYZ',(-2350,2480)); L(tree,gx,gvec.inputs['X']); L(tree,gy,gvec.inputs['Y']); gvec.inputs['Z'].default_value=0.0
    grain=noise_fac(tree,gvec.outputs['Vector'],1.0,1.2,0.5,0.0,(-2200,2480),'Central_Grain')
    finex=M3(tree,'MULTIPLY_ADD',u,5.0,M(tree,'MULTIPLY',wc,0.2,(-2500,2700)),(-2350,2700))
    finey=M3(tree,'MULTIPLY_ADD',v,95.0,M(tree,'MULTIPLY',wc,0.8,(-2500,2620)),(-2350,2620))
    fvec=N(tree,'ShaderNodeCombineXYZ',(-2200,2660)); L(tree,finex,fvec.inputs['X']); L(tree,finey,fvec.inputs['Y']); fvec.inputs['Z'].default_value=0.0
    fine=noise_fac(tree,fvec.outputs['Vector'],1.0,2.0,0.5,0.0,(-2050,2660),'Fine_Grain')
    along=M(tree,'ADD',M(tree,'MULTIPLY',M(tree,'SUBTRACT',u,v,(-2700,2820)),M(tree,'ADD',mtl,mbr,(-2700,2900)),(-2550,2820)),M(tree,'MULTIPLY',M(tree,'ADD',u,v,(-2700,2980)),M(tree,'ADD',mtr,mbl,(-2700,3060)),(-2550,2980)),(-2400,2900),label='Corner_Along')
    cgx=M3(tree,'MULTIPLY_ADD',along,2.2,M(tree,'MULTIPLY',wc,0.35,(-2250,2960)),(-2100,2900))
    cgy=M3(tree,'MULTIPLY_ADD',dcoord,22.0,M(tree,'MULTIPLY',wc,1.2,(-2250,2840)),(-2100,2820))
    cvec=N(tree,'ShaderNodeCombineXYZ',(-1950,2860)); L(tree,cgx,cvec.inputs['X']); L(tree,cgy,cvec.inputs['Y']); cvec.inputs['Z'].default_value=0.0
    cgrain=noise_fac(tree,cvec.outputs['Vector'],1.0,1.2,0.5,0.0,(-1800,2860),'Corner_Grain')
    grain=M(tree,'ADD',M(tree,'MULTIPLY',grain,cmask,(-1850,2480)),M(tree,'MULTIPLY',cgrain,invc,(-1850,2600)),(-1700,2520),label='Grain_Oriented')
    fine=M(tree,'ADD',M(tree,'MULTIPLY',fine,cmask,(-1900,2680)),M(tree,'MULTIPLY',cgrain,invc,(-1900,2740)),(-1750,2700),label='Fine_Oriented')
    grain_c=smooth(tree,grain,0.30,0.70,(-1600,2550),'Grain_Contrast')
    # tone
    tvec=VM(tree,'MULTIPLY',uv,(2.4,5.0,1.0),(-2600,3200),'Tone_Coords')
    tone=noise_fac(tree,tvec,1.0,3.0,0.6,0.0,(-2400,3200),'Broad_Tone')
    # colors
    c_ab=mix_color(tree,rnd,inp.outputs['Color A'],inp.outputs['Color B'],'MIX',(-300,2500),'Plane_Mix')
    bright=M3(tree,'MULTIPLY_ADD',rnd2,0.52,0.72,(-300,2380),'Brightness')
    c=vscale(tree,c_ab,bright,(-100,2500),'Plane_Brightness')
    c=mix_color(tree,M(tree,'MULTIPLY',tone,0.22,(-150,2700)),c,inp.outputs['Color C'],'MIX',(100,2500),'Stain')
    gdark=smooth(tree,grain_c,0.28,0.72,(0,2800),'Grain_Dark')
    c=mix_color(tree,M(tree,'MULTIPLY',gdark,0.55,(-100,2860)),c,inp.outputs['Color C'],'MIX',(150,2500),'Dark_Grain')
    glight=smooth(tree,grain_c,0.55,0.92,(0,2960),'Grain_Light')
    c=mix_color(tree,M(tree,'MULTIPLY',glight,0.45,(-100,3000)),c,inp.outputs['Highlight Color'],'MIX',(300,2500),'Light_Grain')
    fdark=smooth(tree,fine,0.55,0.80,(0,3100),'Fine_Light')
    c=mix_color(tree,M(tree,'MULTIPLY',fdark,0.12,(-100,3160)),c,inp.outputs['Highlight Color'],'MIX',(450,2500),'Fine_Highlight')
    c=vscale(tree,c,M3(tree,'MULTIPLY_ADD',grain_c,0.56,0.72,(450,3220),'Grain_Scale'),(650,2500),'Grain_Contrast')
    # rim band
    r1=smooth(tree,edge,M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.20,(-150,3300)),(-100,3360)),M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.45,(-100,3420)),(0,3300)),(150,3300),'Rim_Up')
    r2=M(tree,'SUBTRACT',1.0,smooth(tree,edge,M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.55,(-100,3480)),(0,3480)),M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.95,(-100,3540)),(100,3480)),(250,3480),'Rim_Down'),(150,3400))
    rim=M(tree,'MULTIPLY',r1,r2,(350,3400),False,'Rim_Band')
    c=mix_color(tree,M(tree,'MULTIPLY',rim,0.80,(400,3400)),c,inp.outputs['Highlight Color'],'MIX',(600,2500),'Bevel_Light')
    gapf=M(tree,'SUBTRACT',1.0,face,(-600,2200),False,'Gap_Factor')
    c=mix_color(tree,gapf,c,inp.outputs['Seam Color'],'MIX',(800,2500),'Seam_Color')
    c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(1000,2500),'Tint')
    # height
    height=M(tree,'ADD',0.30,M(tree,'MULTIPLY',face,0.70,(800,1600)),(1000,1600),False,'Height')
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',grain_c,0.5,(900,1500)),0.012,(1050,1500)),(1200,1550))
    height=M(tree,'MINIMUM',height,1.0,(1350,1550))
    rough=M3(tree,'MULTIPLY_ADD',grain_c,0.18,0.27,(1000,1300),'Rough_Grain')
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rnd,0.5,(1000,1200)),0.05,(1150,1250)),(1300,1300),True)
    normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.012,(1350,1000))
    onev=M(tree,'ADD',1.0,0.0,(1200,800),False,'AO_White')
    v2.finish_group(tree,c,height,rough,inp.outputs['Metallic'],normal,onev)
    return tree

bpy.ops.wm.read_factory_settings(use_empty=True)
g=build_wood_new()
mat=bpy.data.materials.new('TEST_Wood_Mat'); mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear()
out=N(nt,'ShaderNodeOutputMaterial',(600,0)); emit=N(nt,'ShaderNodeEmission',(350,0)); emit.inputs['Strength'].default_value=1.0
grp=N(nt,'ShaderNodeGroup',(0,0)); grp.node_tree=g
grp.inputs['Plank Rows'].default_value=10.0; grp.inputs['Gap Width'].default_value=0.0018; grp.inputs['Bevel Width'].default_value=0.006; grp.inputs['Grain Scale'].default_value=1.0; grp.inputs['Seed'].default_value=3.0; grp.inputs['Roughness'].default_value=0.35; grp.inputs['Normal Strength'].default_value=0.35
L(nt,grp.outputs['BaseColor'],emit.inputs['Color']); L(nt,emit.outputs[0],out.inputs['Surface'])
bpy.ops.mesh.primitive_plane_add(size=2.0,location=(0,0,0)); plane=bpy.context.object; uv=plane.data.uv_layers.new(name='UVMap')
for loop in plane.data.loops:
    co=plane.data.vertices[loop.vertex_index].co; uv.data[loop.index].uv=((co.x+1)*0.5,(co.y+1)*0.5)
plane.data.materials.append(mat)
scene=bpy.context.scene; scene.render.engine='CYCLES'; scene.cycles.samples=1; scene.cycles.use_denoising=False
scene.view_settings.view_transform='Standard'; scene.view_settings.look='None'; scene.view_settings.exposure=0; scene.view_settings.gamma=1
scene.render.resolution_x=512; scene.render.resolution_y=512; scene.render.resolution_percentage=100
cam_data=bpy.data.cameras.new('Cam'); cam_data.type='ORTHO'; cam_data.ortho_scale=2.0
cam=bpy.data.objects.new('Cam',cam_data); scene.collection.objects.link(cam); cam.location=(0,0,2); cam.rotation_euler=(0,0,0); scene.camera=cam
scene.world=bpy.data.worlds.new('W'); scene.world.use_nodes=True; scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
scene.render.filepath=str(ROOT/'Data/261018-PCG-Textures/SDS-Procedural-v2/reports/test_wood_new.png')
bpy.ops.render.render(write_still=True)
print('DONE')



