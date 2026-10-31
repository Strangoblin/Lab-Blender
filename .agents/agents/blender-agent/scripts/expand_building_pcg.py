"""Add live A0-A3 architectural rules to the existing PCG experiment.

Run only in a synchronized background Blender process. The original scene and
node groups are retained. Refuses an already installed expansion or wrong file.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
from building_detail_assets import create_detail_assets

Graph = base.Graph
ROOT = base.ROOT
EXTRAS = [
    ("Region", "Int", 0, 0, 1, "0 BR-EN England; 1 EA-JP Japanese contemporary/town/suburban profile."),
    ("Roof Equipment", "Bool", True), ("Roof Access", "Bool", True),
    ("Roof Trim", "Bool", True), ("Drainage", "Bool", True),
    ("Entry Detail", "Bool", True), ("Exterior Stairs", "Bool", False),
    ("Bay Windows", "Bool", True), ("Attic Window", "Bool", True),
]


def wrap(tree):
    g = object.__new__(Graph)
    g.tree, g.index = tree, len(tree.nodes)
    g.inp = next(n for n in tree.nodes if n.type == "GROUP_INPUT")
    g.out = next(n for n in tree.nodes if n.type == "GROUP_OUTPUT")
    return g


def inputs(tree, specs):
    for name, kind, *settings in specs:
        s = tree.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocket" + kind)
        if settings:
            s.default_value = settings[0]
        if len(settings) > 1:
            s.min_value, s.max_value = settings[1:3]
        if len(settings) > 3:
            s.description = settings[3]


def mul(g, a, b):
    return g.math("MULTIPLY", a, b)


def add(g, a, b):
    return g.math("ADD", a, b)


def neg(g, a):
    return mul(g, a, -1)


def allof(g, *vals):
    out = vals[0]
    for v in vals[1:]:
        out = g.boolean("AND", out, v)
    return out


def gt(g, a, b):
    return g.math("GREATER_THAN", a, b)


def enabled(g, geom, cond, label):
    return g.switch("GEOMETRY", cond, None, geom, label)


def transform(g, geo, loc=(0, 0, 0), scale=(1, 1, 1), rotation=(0, 0, 0), label="Place"):
    n = g.node("GeometryNodeTransform", label)
    g.put(n, "Geometry", geo)
    g.put(n, "Translation", g.vector(*loc))
    g.put(n, "Scale", g.vector(*scale))
    g.put(n, "Rotation", g.vector(*rotation))
    return n.outputs["Geometry"]


def box(g, center, size, mat, label, rotation=(0, 0, 0)):
    n = g.node("GeometryNodeMeshCube", label)
    g.put(n, "Size", g.vector(*size))
    geo = g.material(n.outputs["Mesh"], mat, label + " material")
    return transform(g, geo, center, rotation=rotation, label=label + " position")


def source(g, obj):
    n = g.node("GeometryNodeObjectInfo", obj.name, transform_space="ORIGINAL")
    g.put(n, "Object", obj)
    g.put(n, "As Instance", False)
    return n.outputs["Geometry"]


def line(g, count, start, step, label):
    n = g.node("GeometryNodeMeshLine", label, mode="OFFSET")
    g.put(n, "Count", count)
    g.put(n, "Start Location", g.vector(*start))
    g.put(n, "Offset", g.vector(*step))
    return n.outputs["Mesh"]


def repeat(g, geo, pts, label, selection=True):
    n = g.node("GeometryNodeInstanceOnPoints", label)
    g.put(n, "Points", pts)
    g.put(n, "Instance", geo)
    g.put(n, "Selection", selection)
    return n.outputs["Instances"]


def realize(g, geo, label="Realize attachments"):
    n = g.node("GeometryNodeRealizeInstances", label)
    g.put(n, "Geometry", geo)
    return n.outputs["Geometry"]


def stair_metrics(g, p):
    halfsteps = g.math("CEIL", g.math("DIVIDE", p["Floor Height"], .36), label="Half-flight risers <= 0.18 m")
    run = mul(g, halfsteps, .28)
    depth = mul(g, p["Depth Bays"], p["Bay Width"])
    valid = allof(g, p["Exterior Stairs"], gt(g, p["Style"], .5),
                  g.math("LESS_THAN", p["Style"], 1.5), gt(g, p["Floors"], 1.5),
                  gt(g, depth, add(g, run, add(g, p["Bay Width"], 2.0))))
    return halfsteps, run, valid


def make_patch(name, kind, style, mats, coll):
    if kind == "Window":
        return pane_window(name,style,mats,coll)
    if kind in ("Blank", "Door"):
        return base.patch(name, kind, style, mats, coll)
    verts, faces, mis = [], [], []
    def ring(x, z, y, zc=0):
        i = len(verts)
        verts.extend([(-x,y,zc-z),(-x,y,zc+z),(x,y,zc+z),(x,y,zc-z)])
        return list(range(i,i+4))
    outer = ring(.5,.5,0)
    if kind == "Attic":
        loops = [outer, ring(.25,.16,0,-.12), ring(.215,.125,.025,-.12), ring(.215,.125,-.065,-.12)]
    else:
        loops = [outer, ring(.36,.35,0), ring(.30,.32,.58), ring(.265,.285,.605), ring(.265,.285,.53)]
    for k, (a,b) in enumerate(zip(loops,loops[1:])):
        for i in range(4):
            j=(i+1)%4
            faces.append((a[i],a[j],b[j],b[i]))
            mis.append(0 if k==0 else 1)
    faces.append(tuple(loops[-1])); mis.append(2)
    mesh=bpy.data.meshes.new(name+"_Mesh"); mesh.from_pydata(verts,[],faces)
    for mat in mats: mesh.materials.append(mat)
    for poly,mi in zip(mesh.polygons,mis): poly.material_index=mi
    mesh.update()
    obj=bpy.data.objects.new(name,mesh); coll.objects.link(obj)
    obj.hide_render=True; obj.hide_set(True)
    obj["PCG role"]="shell_replacement_patch"
    obj["boundary"]="exact normalized cell perimeter; original wall omitted"
    return obj


def pane_window(name,style,mats,coll):
    """A sealed four-pane sash/lattice patch; shared grid perimeter unchanged."""
    x,z=[(.445,.425),(.32,.31),(.32,.29)][style]
    verts=[(-.5,0,-.5),(-.5,0,.5),(.5,0,.5),(.5,0,-.5)]
    faces=[];mis=[]
    def ring(xh,zh,y):
        t=.016 if style==0 else .025
        coords=[(-xh,-zh),(-xh,-t),(-xh,t),(-xh,zh),(-t,zh),(t,zh),
                (xh,zh),(xh,t),(xh,-t),(xh,-zh),(t,-zh),(-t,-zh)]
        ids=[]
        for xx,zz in coords:ids.append(len(verts));verts.append((xx,y,zz))
        return ids
    rim=ring(x,z,0);inner=ring(x-.04,z-.04,.025);recess=ring(x-.04,z-.04,-.065)
    for i in range(4):
        strip=[rim[(i*3+j)%12] for j in range(4)]
        faces.append(tuple([i,(i+1)%4]+list(reversed(strip))));mis.append(0)
    for a,b in ((rim,inner),(inner,recess)):
        for i in range(12):
            j=(i+1)%12;faces.append((a[i],a[j],b[j],b[i]));mis.append(1)
    lookup={tuple(round(v,8) for v in verts[i]):i for i in recess}
    t=.016 if style==0 else .025;xs=[-x+.04,-t,t,x-.04];zs=[-z+.04,-t,t,z-.04]
    grid={}
    for i,xx in enumerate(xs):
        for j,zz in enumerate(zs):
            co=(xx,-.065,zz);key=tuple(round(v,8) for v in co)
            if key not in lookup:lookup[key]=len(verts);verts.append(co)
            grid[i,j]=lookup[key]
    for i in range(3):
        for j in range(3):
            faces.append((grid[i,j],grid[i,j+1],grid[i+1,j+1],grid[i+1,j]));mis.append(1 if i==1 or j==1 else 2)
    mesh=bpy.data.meshes.new(name+"_Mesh");mesh.from_pydata(verts,[],faces)
    for mat in mats:mesh.materials.append(mat)
    for poly,mi in zip(mesh.polygons,mis):poly.material_index=mi
    mesh.update();obj=bpy.data.objects.new(name,mesh);coll.objects.link(obj)
    obj.hide_render=True;obj.hide_set(True);obj["PCG role"]="sealed_sash_lattice_surface_patch"
    return obj


def facade_tree(assets):
    tree=base.make_facade({(s,k):assets[(0,s,k)] for s in range(3) for k in ("Blank","Window","Door")})
    tree.name="PCG_A02_RegionalFacade"
    inputs(tree, [e for e in EXTRAS if e[0] in ("Region","Exterior Stairs","Bay Windows")]
           +[("Depth Bays","Int",4),("Floors","Int",6),("Width","Float",15)])
    g=wrap(tree); p=g.inp.outputs
    # Region swaps complete sealed patches; existing seed logic stays intact.
    for s in range(3):
        for k in ("Blank","Window","Door"):
            n=tree.nodes[f"{k}: style {s}"]
            links=list(n.outputs["Geometry"].links)
            ea=source(g,assets[(1,s,k)])
            pick=g.switch("GEOMETRY",p["Region"],n.outputs["Geometry"],ea,f"{k}: regional recipe")
            for link in links:
                target=link.to_socket; tree.links.remove(link); tree.links.new(pick,target)
    urban=gt(g,p["Style"],.5); cabin=gt(g,p["Style"],1.5)
    bays=[source(g,assets[(0,s,"Bay")]) for s in range(3)]
    bay=g.switch("GEOMETRY",cabin,g.switch("GEOMETRY",urban,bays[0],bays[1]),bays[2])
    palette=tree.nodes["Patch palette: 0 blank, 1 window, 2 door"]
    old=[tree.nodes[f"{k}: cabin override"].outputs["Output"] for k in ("Blank","Window","Door")]
    for link in list(palette.inputs["Geometry"].links): tree.links.remove(link)
    # Original sort order is tested below in independent verification.
    for geo in reversed(old+[bay]): g.put(palette,"Geometry",geo)
    inst=tree.nodes["Replace each wall face with a complete surface patch"]
    choice=inst.inputs["Instance Index"].links[0].from_socket
    normal=tree.nodes["Preserve normals across Face to Point"].outputs["Face Normal"]
    nxyz=g.split(normal); pos=g.split(tree.nodes["Wall-anchor position"].outputs["Position"])
    tile=tree.nodes["Patch width on this face"].outputs["Output"]
    nx=g.math("ROUND",g.math("DIVIDE",p["Width"],tile))
    center=g.switch("FLOAT",gt(g,g.math("MODULO",nx,2),.5),mul(g,tile,.5),0)
    near=g.math("LESS_THAN",g.math("ABSOLUTE",g.math("SUBTRACT",pos["X"],center)),mul(g,tile,.25),"Unique entrance by logical bay center")
    oldnear=tree.nodes["One center / center-right entrance bay"]
    for link in list(oldnear.outputs[0].links):
        target=link.to_socket;tree.links.remove(link);tree.links.new(near,target)
    bay_col=g.math("LESS_THAN",g.math("ABSOLUTE",add(g,pos["X"],mul(g,p["Width"],.25))),mul(g,tile,.51))
    isbay=allof(g,p["Bay Windows"],g.boolean("NOT",p["Region"]),urban,
                g.math("LESS_THAN",nxyz["Y"],-.5),bay_col,g.math("LESS_THAN",choice,1.5))
    choice=g.switch("INT",isbay,choice,3,"Bay replaces ordinary surface, including blank cell")
    _,_,stairs=stair_metrics(g,p)
    d=mul(g,p["Depth Bays"],p["Bay Width"])
    exitdoor=allof(g,stairs,gt(g,nxyz["X"],.5),gt(g,pos["Z"],p["Floor Height"]),
                  gt(g,pos["Y"],g.math("SUBTRACT",mul(g,d,.5),p["Bay Width"])))
    choice=g.switch("INT",exitdoor,choice,2,"Stair assembly reserves matching +X exit doors")
    g.put(inst,"Instance Index",choice)
    return tree


def gables_tree(assets):
    g=Graph("PCG_A03_GableAtticPatches",[("Width","Float",10),("Depth","Float",8),
        ("Height","Float",3.2),("X Segments","Int",8),("Roof Height","Float",2.2),
        ("Style","Int",2),("Region","Int",0),("Attic Window","Bool",True)],[("Geometry","Geometry")])
    p=g.inp.outputs
    tile=g.math("DIVIDE",p["Width"],p["X Segments"])
    pts=line(g,p["X Segments"],(add(g,neg(g,mul(g,p["Width"],.5)),mul(g,tile,.5)),0,0),(tile,0,0),"Gable columns share roof X boundary samples")
    blank=g.switch("GEOMETRY",p["Region"],source(g,assets[(0,2,"Blank")]),source(g,assets[(1,2,"Blank")]))
    attic=g.switch("GEOMETRY",p["Region"],source(g,assets[(0,2,"Attic")]),source(g,assets[(1,2,"Attic")]))
    palette=g.node("GeometryNodeGeometryToInstance","0 blank gable / 1 sealed attic window")
    for geo in (attic,blank):g.put(palette,"Geometry",geo)
    pos=g.node("GeometryNodeInputPosition","Gable point / realized vertex position"); xyz=g.split(pos.outputs["Position"])
    central=g.math("LESS_THAN",g.math("ABSOLUTE",xyz["X"]),mul(g,tile,.51))
    room=allof(g,p["Attic Window"],gt(g,p["X Segments"],5.5),gt(g,p["Roof Height"],1.79),gt(g,p["Width"],4.5))
    inst=g.node("GeometryNodeInstanceOnPoints","Replace gable columns; no old wall behind window")
    g.put(inst,"Points",pts);g.put(inst,"Instance",palette.outputs["Instances"]);g.put(inst,"Pick Instance",True)
    g.put(inst,"Instance Index",g.switch("INT",allof(g,room,central),0,1))
    g.put(inst,"Scale",g.vector(tile,1,1))
    geo=realize(g,inst.outputs["Instances"],"Realize before vertex-wise gable deformation")
    profile=g.math("SUBTRACT",1,g.math("DIVIDE",g.math("ABSOLUTE",xyz["X"]),mul(g,p["Width"],.5)))
    zfrac=g.switch("FLOAT",gt(g,xyz["Z"],.49),add(g,xyz["Z"],.5),profile)
    z=add(g,p["Height"],mul(g,p["Roof Height"],zfrac))
    ends=[]
    for back in (False,True):
        deform=g.node("GeometryNodeSetPosition","Back gable" if back else "Front gable")
        g.put(deform,"Geometry",geo)
        y=add(g,xyz["Y"],mul(g,p["Depth"],.5)) if back else g.math("SUBTRACT",neg(g,xyz["Y"]),mul(g,p["Depth"],.5))
        g.put(deform,"Position",g.vector(xyz["X"],y,z))
        out=deform.outputs["Geometry"]
        if not back:
            flip=g.node("GeometryNodeFlipFaces","Front gable +Y patch reflected to -Y")
            g.put(flip,"Mesh",out);out=flip.outputs["Mesh"]
        ends.append(out)
    valid=allof(g,gt(g,p["Style"],1.5),gt(g,p["Roof Height"],.01))
    return g.finish({"Geometry":enabled(g,g.join(ends),valid,"Positive-pitch cottage gables only")})


def closures(mats):
    trees=[]
    for region in range(2):
        m=mats[region]
        tree=base.make_closure(m["roof"],m["base"],m["walls"][2]);tree.name=f"PCG_A03_RoofCaps_{region}"
        join=tree.nodes["Complete boundary caps"]
        for link in list(join.inputs["Geometry"].links):
            if link.from_node.name=="Cabin with positive roof rise only":tree.links.remove(link)
        trees.append(tree)
    return trees


def details_tree(assets,m):
    specs=[("Width","Float",18),("Depth","Float",15),("Height","Float",60)] + base.PARAMETERS + EXTRAS
    g=Graph("PCG_A04_AttachmentSystems",specs,[("Geometry","Geometry")]);p=g.inp.outputs
    w,d,h=p["Width"],p["Depth"],p["Height"];hw,hd=mul(g,w,.5),mul(g,d,.5)
    metal,trim,roof=m["metal"],m["trim"],m["roof"]
    cabin=gt(g,p["Style"],1.5);flat=g.boolean("NOT",cabin)
    room=allof(g,flat,gt(g,w,8.6),gt(g,d,7.5))
    parts=[]
    # A roof service strip is reserved before equipment. No random scatter.
    equip=allof(g,p["Roof Equipment"],room)
    access=allof(g,p["Roof Access"],room)
    z=add(g,h,.04)
    trunk=box(g,(-1.0,0,add(g,h,.025)),(.85,g.math("SUBTRACT",d,1.2),.05),m["path"],"Reserved roof maintenance trunk")
    branches=[trunk]
    hut=transform(g,source(g,assets["AccessHut"]),(-2.9,neg(g,add(g,neg(g,hd),3.1)),h),rotation=(0,0,math.pi/2),label="Access door faces maintenance trunk")
    # Use fixed roof zones with seed changing position only inside zone margins.
    rnd=g.node("FunctionNodeRandomValue","Roof family seed +101; facade is independent",data_type="FLOAT")
    g.put(rnd,"Min",-.22);g.put(rnd,"Max",.22);g.put(rnd,"Seed",add(g,p["Seed"],101));g.put(rnd,"ID",17)
    plant_y=rnd.outputs["Value"]
    hvac=source(g,assets["HVAC"])
    plantpts=line(g,2,(2.0,-1.35,h),(0,2.7,0),"Two fixed equipment bays")
    jitter=g.node("GeometryNodeSetPosition","Jitter only inside reserved equipment bay")
    g.put(jitter,"Geometry",plantpts);g.put(jitter,"Offset",g.vector(0,plant_y,0));plantpts=jitter.outputs["Geometry"]
    plants=repeat(g,hvac,plantpts,"Plant clusters with mounted feet")
    mast=transform(g,source(g,assets["Mast"]),(g.math("SUBTRACT",hw,1.2),g.math("SUBTRACT",hd,.8),h),label="Corner communications mast and cabinet")
    mast=enabled(g,mast,allof(g,gt(g,w,10.6),gt(g,d,10.9)),"Mast footprint and screen clearance capacity")
    screen=[]
    for x,y,sx,sy in ((4.05,0,.10,7.1),(2.5,-3.6,3.2,.10),(2.5,3.6,3.2,.10)):
        screen.append(box(g,(x,y,add(g,h,.68)),(sx,sy,1.36),metal,"Equipment screen open toward path"))
    screen_geo=enabled(g,g.join(screen),allof(g,gt(g,w,11.0),gt(g,d,8.4)),"Screen capacity: width >11m, depth >8.4m")
    # Per-device service spurs meet the actual -Y service face. The same
    # field offset is applied after construction, never to constant-only sockets.
    spur=box(g,(.50,0,add(g,h,.025)),(3.0,.85,.05),m["path"],"Plant service spur")
    spurpts=line(g,2,(0,-2.525,0),(0,2.7,0),"Plant service faces")
    js=g.node("GeometryNodeSetPosition","Service spurs follow plant-zone jitter")
    g.put(js,"Geometry",spurpts);g.put(js,"Offset",g.vector(0,plant_y,0))
    branches.append(enabled(g,repeat(g,spur,js.outputs["Geometry"],"Connected service paths for both fans"),equip,"Plant paths follow equipment toggle"))
    hutbranch=box(g,(-1.45,add(g,hd,-3.1),add(g,h,.025)),(.90,.85,.05),m["path"],"Access door branch")
    branches.append(enabled(g,hutbranch,access,"Hut path follows access toggle"))
    parts.append(enabled(g,g.join([plants,mast,screen_geo]),equip,"Equipment host capacity"))
    parts.append(enabled(g,hut,access,"Roof access host capacity"))
    hatchonly=allof(g,equip,g.boolean("NOT",access))
    hatch=[box(g,(-2.9,add(g,hd,-3.1),add(g,h,.10)),(1.1,1.1,.20),metal,"Fallback sealed maintenance hatch"),
           box(g,(-2.9,add(g,hd,-3.1),add(g,h,.215)),(.96,.96,.04),trim,"Hatch lid above roof"),
           box(g,(-2.9,add(g,hd,-3.1),add(g,h,.27)),(.28,.07,.07),metal,"Hatch handle")]
    parts.append(enabled(g,g.join(hatch),hatchonly,"Roof equipment retains maintenance origin when hut disabled"))
    branches.append(enabled(g,box(g,(-1.70,add(g,hd,-3.1),add(g,h,.025)),(1.4,.85,.05),m["path"],"Fallback hatch branch"),hatchonly,"Connect fallback service origin"))
    hasroute=g.boolean("OR",equip,access)
    parts.append(enabled(g,g.join(branches),hasroute,"Routes reserved before roof attachments"))
    # Roof edge systems. Flat parapet body and contrasting coping are closed.
    edges=[]
    for axis in (0,1):
        for sign in (-1,1):
            cx,cy=(mul(g,hw,sign),0) if axis==0 else (0,mul(g,hd,sign))
            size=(.16,d,.75) if axis==0 else (g.math("SUBTRACT",w,.16),.16,.75)
            edges.append(box(g,(cx,cy,add(g,h,.375)),size,m["parapet"],"Parapet host edge"))
            size=(.23,d,.07) if axis==0 else (g.math("SUBTRACT",w,.23),.23,.07)
            edges.append(box(g,(cx,cy,add(g,h,.77)),size,trim,"Coping edge"))
    parts.append(enabled(g,g.join(edges),allof(g,p["Roof Trim"],flat),"Flat roof parapet system"))
    # Gable roof eave, ridge and verge silhouette. EA profile has deeper eaves.
    over=g.switch("FLOAT",p["Region"],.18,.52,"Regional eave projection")
    rh=g.switch("FLOAT",gt(g,p["Roof Height"],.01),0,p["Roof Height"])
    eaves=[]
    slope=g.math("DIVIDE",rh,hw)
    over=g.math("MINIMUM",over,g.math("DIVIDE",mul(g,h,.25),g.math("MAXIMUM",slope,.001)),"Steep roof eave capacity keeps edge above ground")
    pitch_angle=g.math("ARCTANGENT",slope)
    eave_length=g.math("DIVIDE",over,g.math("COSINE",pitch_angle))
    for sign in (-1,1):
        eaves.append(box(g,(mul(g,add(g,hw,mul(g,over,.5)),sign),0,g.math("SUBTRACT",add(g,h,-.055),mul(g,slope,mul(g,over,.5)))),
            (eave_length,add(g,d,.35),.11),roof,"Eave fascia",rotation=(0,mul(g,pitch_angle,sign),0)))
    eaves.append(box(g,(0,0,add(g,add(g,h,rh),.06)),(.18,add(g,d,.45),.13),trim,"Roof ridge cap"))
    hyp=g.math("SQRT",add(g,mul(g,hw,hw),mul(g,rh,rh)))
    angle=g.math("ARCTANGENT",g.math("DIVIDE",rh,hw))
    for front in (-1,1):
        for side in (-1,1):
            eaves.append(box(g,(mul(g,hw,side*.5),mul(g,add(g,hd,.045),front),add(g,h,mul(g,rh,.5))),
                (add(g,hyp,.15),.13,.13),trim,"Gable verge following roof pitch",rotation=(0,mul(g,angle,side),0)))
    parts.append(enabled(g,g.join(eaves),allof(g,p["Roof Trim"],cabin),"Pitched roof edge system"))
    # Cottage chimney rooted on roof plane, only England profile.
    chimneyx=neg(g,mul(g,w,.25));chimneyz=add(g,h,mul(g,rh,.5))
    chim=transform(g,source(g,assets["Chimney"]),(chimneyx,0,g.math("SUBTRACT",add(g,chimneyz,-.03),mul(g,slope,.45))),label="British pitched-roof chimney")
    parts.append(enabled(g,chim,allof(g,p["Roof Equipment"],cabin,g.boolean("NOT",p["Region"]),gt(g,w,4.0),g.math("LESS_THAN",slope,1.5)),"British cottage chimney recipe with pitch capacity"))
    # Closed gutter trough abstraction and corner downpipes, away from openings.
    drains=[]
    gutterx=add(g,hw,g.switch("FLOAT",cabin,.10,over))
    for side in (-1,1):
        gutterz=g.math("SUBTRACT",add(g,h,-.13),g.switch("FLOAT",cabin,0,mul(g,slope,over)))
        drains.append(box(g,(mul(g,gutterx,side),0,gutterz),(.14,add(g,d,.18),.16),metal,"Continuous eave gutter"))
        for end in (-1,1):
            x=mul(g,add(g,hw,.16),side);y=mul(g,add(g,hd,-.06),end)
            pipetop=add(g,gutterz,.05)
            drains.append(box(g,(x,y,mul(g,add(g,pipetop,.06),.5)),(.10,.10,add(g,pipetop,-.06)),metal,"Corner downpipe service band"))
            drainoffset=g.switch("FLOAT",cabin,.10,over)
            connectorlength=add(g,g.math("ABSOLUTE",add(g,drainoffset,-.16)),.14)
            connectorx=mul(g,add(g,hw,mul(g,add(g,drainoffset,.16),.5)),side)
            drains.append(box(g,(connectorx,y,gutterz),(connectorlength,.10,.10),metal,"Gutter-to-downpipe roof elbow"))
            for fraction in (.08,.45,.85):
                drains.append(box(g,(mul(g,add(g,hw,.08),side),y,mul(g,pipetop,fraction)),(.20,.055,.055),metal,"Wall-contact downpipe bracket"))
            drains.append(box(g,(x,mul(g,add(g,hd,.03),end),.17),(.10,.28,.10),metal,"Downpipe outlet elbow"))
    parts.append(enabled(g,g.join(drains),p["Drainage"],"Drainage system"))
    # Entry uses same bay-center formula as shell; porch and steps align with sill.
    tile=g.switch("FLOAT",cabin,p["Bay Width"],mul(g,p["Bay Width"],.5))
    nx=g.math("ROUND",g.math("DIVIDE",w,tile))
    odd=g.math("MODULO",nx,2)
    entryx=g.switch("FLOAT",gt(g,odd,.5),mul(g,tile,.5),0)
    sill=mul(g,p["Floor Height"],.04)
    soffit=add(g,mul(g,p["Floor Height"],.88),.20)
    canopywidth=g.math("MAXIMUM",2.1,mul(g,tile,.72))
    front=neg(g,hd)
    flatcan=[box(g,(entryx,add(g,front,-.65),add(g,soffit,.06)),(canopywidth,1.3,.12),roof,"Canopy soffit above full entry opening")]
    porch=[]
    for sign in (-1,1):
        px=add(g,entryx,mul(g,g.math("SUBTRACT",mul(g,canopywidth,.5),.1),sign))
        flatcan.append(box(g,(px,add(g,front,-1.1),mul(g,soffit,.5)),(.085,.085,soffit),metal,"Canopy post extends to ground"))
        porch.append(box(g,(add(g,entryx,sign*1.15),add(g,front,-1.4),mul(g,soffit,.5)),(.12,.12,soffit),m["wood"],"Porch post extends to ground"))
        porch.append(box(g,(add(g,entryx,sign*.65),add(g,front,-.9),add(g,soffit,.325)),(math.sqrt(1.3**2+.55**2),1.85,.12),roof,
                            "Porch pitched roof above door head",rotation=(0,sign*math.atan(.55/1.3),0)))
    porch.append(box(g,(entryx,add(g,front,-1.4),add(g,soffit,-.06)),(2.45,.14,.14),trim,"Porch header supported by posts"))
    can=g.switch("GEOMETRY",cabin,g.join(flatcan),g.join(porch),"Regional house porch / contemporary canopy")
    deckwidth=g.math("MAXIMUM",1.6,add(g,mul(g,tile,.60),.24))
    steps=[box(g,(entryx,add(g,front,-.65),mul(g,sill,.5)),(deckwidth,1.3,sill),m["base"],"Entrance platform covers entire primary threshold"),
           box(g,(entryx,add(g,front,-1.50),mul(g,sill,.25)),(deckwidth,.40,mul(g,sill,.5)),m["base"],"Ground entry approach step")]
    parts.append(enabled(g,g.join([can]+steps),allof(g,p["Entry Detail"],gt(g,w,add(g,canopywidth,.10))),"Complete entry detail; width and vertical capacity"))
    # Live stairs: count follows physical floor height, full switchback per level.
    n,run,valid=stair_metrics(g,p)
    rise=g.math("DIVIDE",p["Floor Height"],mul(g,n,2))
    door_y=g.math("SUBTRACT",hd,mul(g,p["Bay Width"],.5))
    landingdepth=add(g,mul(g,p["Bay Width"],.60),.30)
    back=g.math("SUBTRACT",door_y,mul(g,landingdepth,.5))
    idx=g.node("GeometryNodeInputIndex","Stair tread index").outputs["Index"]
    flights=[]
    for upper in (False,True):
        pts=line(g,n,(0,0,0),(0,1,0),"Half-flight tread domain")
        sp=g.node("GeometryNodeSetPosition","Physical tread centers")
        g.put(sp,"Geometry",pts)
        y=add(g,g.math("SUBTRACT",back,run),mul(g,add(g,idx,.5),.28)) if upper else g.math("SUBTRACT",back,mul(g,add(g,idx,.5),.28))
        zt=add(g,sill,add(g,mul(g,add(g,idx,1),rise),mul(g,p["Floor Height"],.5 if upper else 0)))
        x=add(g,hw,1.85 if upper else .70)
        g.put(sp,"Position",g.vector(x,y,add(g,zt,-.065)))
        tread=box(g,(0,0,0),(1.05,.295,.13),metal,"Closed tread")
        flights.append(repeat(g,tread,sp.outputs["Geometry"],"Treads share fixed 0.28m going"))
        length=g.math("SQRT",add(g,mul(g,run,run),mul(g,mul(g,p["Floor Height"],.5),mul(g,p["Floor Height"],.5))))
        theta=g.math("ARCTANGENT",g.math("DIVIDE",mul(g,p["Floor Height"],.5),run))
        for outside in (-.50,.50):
            flights.append(box(g,(add(g,x,outside),g.math("SUBTRACT",back,mul(g,run,.5)),
                add(g,sill,add(g,mul(g,p["Floor Height"],.75 if upper else .25),1.05))),(.075,length,.075),metal,
                "Continuous stair handrail",rotation=(theta if upper else neg(g,theta),0,0)))
            flights.append(box(g,(add(g,x,outside),g.math("SUBTRACT",back,mul(g,run,.5)),
                add(g,sill,add(g,mul(g,p["Floor Height"],.75 if upper else .25),.035))),(.09,length,.14),metal,
                "Load-bearing inclined stringer",rotation=(theta if upper else neg(g,theta),0,0)))
            for fraction in (.04,.5,.96):
                yy=g.math("SUBTRACT",back,mul(g,run,1-fraction if upper else fraction))
                zz=add(g,sill,add(g,mul(g,p["Floor Height"],(.5+fraction*.5) if upper else fraction*.5),.53))
                flights.append(box(g,(add(g,x,outside),yy,zz),(.075,.075,1.05),metal,"Stair rail support"))
    midy=add(g,g.math("SUBTRACT",back,run),-.48)
    topz=add(g,sill,p["Floor Height"])
    flights.append(box(g,(add(g,hw,1.27),midy,add(g,add(g,sill,mul(g,p["Floor Height"],.5)),-.08)),(2.55,1.22,.16),metal,"Switchback half landing"))
    flights.append(box(g,(add(g,hw,1.27),door_y,add(g,topz,-.08)),(2.55,landingdepth,.16),metal,"Landing covers complete sealed exit door threshold"))
    # Three rail sides leave wall-facing exit opening unobstructed.
    rear=g.math("ADD",door_y,mul(g,landingdepth,.5))
    for yy,zz in ((add(g,midy,-.61),add(g,add(g,sill,mul(g,p["Floor Height"],.5)),1.05)),(rear,add(g,topz,1.05))):
        flights.append(box(g,(add(g,hw,1.27),yy,zz),(2.55,.075,.075),metal,"Landing guardrail"))
        for xx in (.06,1.27,2.48):
            flights.append(box(g,(add(g,hw,xx),yy,add(g,zz,-.525)),(.075,.075,1.05),metal,"Landing guard post"))
    for cy,depth,zz in ((midy,1.22,add(g,sill,mul(g,p["Floor Height"],.5))),(door_y,landingdepth,topz)):
        for level in (.53,1.05):
            flights.append(box(g,(add(g,hw,2.50),cy,add(g,zz,level)),(.075,depth,.075),metal,"Exposed +X landing side guardrail"))
        for sign in (-1,1):
            flights.append(box(g,(add(g,hw,2.50),add(g,cy,mul(g,depth,sign*.48)),add(g,zz,.53)),(.075,.075,1.05),metal,"Landing side guard supports"))
    for level in (.53,1.05):
        flights.append(box(g,(add(g,hw,.035),midy,add(g,add(g,sill,mul(g,p["Floor Height"],.5)),level)),(.075,1.22,.075),metal,"Midlanding wall-side guard"))
    unit=g.join(flights,"Whole floor: two flights, landings, stringers and guards")
    levels=line(g,add(g,p["Floors"],-1),(0,0,0),(0,0,p["Floor Height"]),"Exterior circulation levels")
    stair=[repeat(g,unit,levels,"Repeat whole assemblies by storey")]
    stair.append(box(g,(add(g,hw,.70),add(g,back,.1),mul(g,sill,.5)),(1.25,1.1,sill),m["base"],"Ground stair threshold"))
    stairheight=add(g,mul(g,add(g,p["Floors"],-1),p["Floor Height"]),sill)
    for yy in (midy,door_y):
        for xx in (.16,2.40):
            stair.append(box(g,(add(g,hw,xx),yy,mul(g,stairheight,.5)),(.12,.12,stairheight),metal,"Continuous ground-supported stair column"))
    parts.append(enabled(g,g.join(stair),valid,"Atomic exterior stair system + matching door rule"))
    # EA service condenser on rear wall, never applied to historic BR cottage.
    ac=transform(g,source(g,assets["AC"]),(g.math("SUBTRACT",hw,.8),add(g,hd,.225),1.25),rotation=(0,0,math.pi),label="EA rear service condenser and brackets")
    parts.append(enabled(g,ac,allof(g,p["Roof Equipment"],p["Region"],gt(g,w,4.0)),"EA service recipe"))
    out=realize(g,g.join(parts,"Independent closed attachment systems"))
    return g.finish({"Geometry":out})


def make_tree(grid,facade,caps,gables,details):
    g=Graph("PCG_Building_Architecture",base.PARAMETERS+EXTRAS,
            [("Geometry","Geometry"),("Shell","Geometry"),("Details","Geometry")]);p=g.inp.outputs
    g.tree.is_modifier=True
    gridn=g.node("GeometryNodeGroup","01 / Shared rectangular boundary domain");gridn.node_tree=grid
    for key in ("Style","Width Bays","Depth Bays","Floors","Bay Width","Floor Height"):g.put(gridn,key,p[key])
    facade_n=g.node("GeometryNodeGroup","02 / Region, windows, bays and circulation doors");facade_n.node_tree=facade
    for key in ("Style","Bay Width","Floor Height","Seed","Window Probability","Region","Bay Windows","Exterior Stairs","Depth Bays","Floors"):g.put(facade_n,key,p[key])
    for key in ("Domain","X Tile Width","Width"):g.put(facade_n,key,gridn.outputs[key])
    roofs=[]
    for i,cap in enumerate(caps):
        n=g.node("GeometryNodeGroup",f"03 / Regional roof caps {i}");n.node_tree=cap
        for key in ("Domain","Width","Depth","Height","X Segments"):g.put(n,key,gridn.outputs[key])
        for key in ("Style","Roof Height"):g.put(n,key,p[key])
        roofs.append(n.outputs["Geometry"])
    roof=g.switch("GEOMETRY",p["Region"],*roofs,"Select complete regional caps")
    n=g.node("GeometryNodeGroup","03b / Gable attic shell replacements");n.node_tree=gables
    for key in ("Width","Depth","Height","X Segments"):g.put(n,key,gridn.outputs[key])
    for key in ("Style","Roof Height","Region","Attic Window"):g.put(n,key,p[key])
    shell=realize(g,g.join([facade_n.outputs["Instances"],roof,n.outputs["Geometry"]]),"Realize shell patches")
    merge=g.node("GeometryNodeMergeByDistance","04 / Weld shared shell boundary only")
    if "Mode" in merge.inputs:g.put(merge,"Mode","All")
    g.put(merge,"Geometry",shell);g.put(merge,"Distance",mul(g,g.math("MINIMUM",p["Bay Width"],p["Floor Height"]),.00001))
    shell=merge.outputs["Geometry"]
    n=g.node("GeometryNodeGroup","05 / Roof, drainage, entry and full stair systems");n.node_tree=details
    for spec in base.PARAMETERS+EXTRAS:g.put(n,spec[0],p[spec[0]])
    for key in ("Width","Depth","Height"):g.put(n,key,gridn.outputs[key])
    det=n.outputs["Geometry"]
    for role,geo in ((1,shell),(2,det)):
        attr=g.node("GeometryNodeStoreNamedAttribute",f"Semantic role {role}",data_type="INT",domain="FACE")
        g.put(attr,"Geometry",geo);g.put(attr,"Name","pcg_role");g.put(attr,"Value",role)
        if role==1:shell=attr.outputs["Geometry"]
        else:det=attr.outputs["Geometry"]
    g.tree.description="A0-A3 exterior architecture. First output full; Shell/Details enable independent verification. Baseline preserved."
    return g.finish({"Geometry":g.join([shell,det],"06 / Complete exterior; do not weld attachments"),"Shell":shell,"Details":det})


def surface_materials():
    common=dict(metal=base.material("PCGA_Metal",(.16,.19,.22),.40,.55),
        equipment=base.material("PCGA_Equipment",(.55,.59,.59),.58,.12),
        trim=base.material("PCGA_Trim",(.78,.76,.68),.58),
        roof=base.material("PCGA_DarkRoof",(.105,.135,.16),.76),
        wall=base.material("PCGA_ServiceWall",(.44,.47,.45),.8),
        door=base.material("PCGA_ServiceDoor",(.18,.26,.28),.60),
        wood=base.material("PCGA_Wood",(.16,.09,.047),.76,wood=True),
        dark=base.material("PCGA_FanDark",(.032,.044,.052),.65),
        base=base.material("PCGA_Base",(.36,.36,.34),.88),
        path=base.material("PCGA_MaintenancePath",(.46,.49,.44),.92),
        parapet=base.material("PCGA_Parapet",(.35,.37,.38),.85))
    glass=base.material("PCGA_SealedGlass",(.045,.14,.18),.24,.30,emission=.08)
    door=base.material("PCGA_Entrance",(.12,.065,.034),.6)
    profiles=[]
    colors=[[(.20,.26,.29),(.49,.19,.115),(.66,.59,.43)],[(.30,.37,.39),(.75,.72,.62),(.78,.73,.61)]]
    for region in range(2):
        walls=[base.material(f"PCGA_Wall_{region}_{s}",c,.74 if s else .44) for s,c in enumerate(colors[region])]
        frames=[base.material(f"PCGA_Frame_{region}_{s}",(.63,.67,.68) if s==0 else ((.82,.77,.64) if region==0 else (.15,.115,.073)),.5) for s in range(3)]
        roof=base.material(f"PCGA_Roof_{region}",(.10,.13,.16) if region==0 else (.18,.205,.23),.8)
        profiles.append(dict(walls=walls,frames=frames,roof=roof,base=common["base"],glass=glass,door=door))
    # Low-relief joints use material coordinates in meters; no tiny geometry.
    brick=profiles[0]["walls"][1];nodes=brick.node_tree.nodes;links=brick.node_tree.links
    tex=nodes.new("ShaderNodeTexBrick");tex.inputs["Color1"].default_value=(.46,.16,.09,1)
    tex.inputs["Color2"].default_value=(.59,.24,.13,1);tex.inputs["Mortar"].default_value=(.29,.26,.22,1)
    tex.inputs["Scale"].default_value=2;tex.inputs["Mortar Size"].default_value=.012
    tex.inputs["Brick Width"].default_value=.48;tex.inputs["Row Height"].default_value=.20
    coord=nodes.new("ShaderNodeTexCoord");sep=nodes.new("ShaderNodeSeparateXYZ");comb=nodes.new("ShaderNodeCombineXYZ")
    links.new(coord.outputs["Object"],sep.inputs[0]);links.new(sep.outputs["X"],comb.inputs["X"]);links.new(sep.outputs["Z"],comb.inputs["Y"])
    links.new(comb.outputs[0],tex.inputs["Vector"]);links.new(tex.outputs["Color"],nodes.get("Principled BSDF").inputs["Base Color"])
    return profiles,common


def catalog_contracts():
    refs={"HVAC":"https://les.mitsubishielectric.co.uk/products/ventilation/air-handling-unit",
          "Tower":"https://rshp.com/projects/office/the-leadenhall-building/",
          "Stairs":"https://historicengland.org.uk/listing/the-list/list-entry/1021948",
          "BR":"https://historicengland.org.uk/listing/the-list/list-entry/1155677",
          "Bay":"https://historicengland.org.uk/listing/the-list/list-entry/1393378",
          "EA":"https://kyoto-irodoru.city.kyoto.lg.jp/fushimi/itoke.html"}
    rows=[
        ("C01","mast/panel/cabinet","implemented","flat roof northeast zone","Tower",[1.2,1.2,5],.4),
        ("C02","HVAC fan plant","implemented","two east roof equipment bays","HVAC",[2,1.5,1.1],.5),
        ("C03","equipment screen","implemented","east plant zone; opening faces trunk; width>11m,depth>8.4m","Tower",[3.2,7.3,1.36],.85),
        ("C04","roof access hut","implemented","west roof zone, sealed door faces trunk","Tower",[2,2,2.5],.85),
        ("C05","sealed fallback roof hatch","implemented","equipment roof service origin when access hut disabled; internal ladder omitted","Tower",[1.1,1.1,.31],.85),
        ("C06","parapet/coping","implemented","flat roof boundary","Tower",[.23,0,.81],.1),
        ("C07","maintenance paths","implemented","reserved x=-1 trunk and branch strips","Tower",[.85,0,.05],.85),
        ("C08","complete switchback stair","implemented","urban right rear bay + matching exit doors","Stairs",[2.6,0,0],1.05),
        ("C09","exterior gallery/balcony","planned","matching access door and circulation path","Stairs",[0,0,0],0),
        ("C10","gutter/downpipe","implemented","roof edge and corner service bands","BR",[.14,0,.16],.10),
        ("C11","wall condenser","implemented","EA rear service wall, brackets contact facade","HVAC",[1.05,.48,.9],.5),
        ("C12","canopy/porch/threshold","implemented","primary door; canopy rear edge contacts facade","BR",[2.8,2,3.32],1.2),
        ("BR01","paired chimney pots","implemented","BR cottage pitched roof with embedded plinth","BR",[.9,.72,1.98],.2),
        ("BR02","slope/eave dormer","planned","pierced roof replacement region","BR",[0,0,0],0),
        ("BR03","projecting bay window","implemented","BR front bay column, primary door has priority","Bay",[1,1,.605],.6),
        ("BR04","stone bands/arch trims","planned","BR regional facade recipe","Bay",[0,0,0],0),
        ("BR05","sealed sash window","implemented","wall face cell; exact outer perimeter","BR",[1,1,.09],.04),
        ("BR06","ridge/verge/porch roof","implemented","gable roof and primary entrance","BR",[0,0,.13],.18),
        ("EA01","lattice/lower wall","partial","EA sealed window frame; lower-wall pack deferred","EA",[1,1,.09],.04),
        ("EA02","mushiko/upper wooden window","planned","Kyoto historic street facade","EA",[0,0,0],0),
        ("EA03","continuous canopy/side wall","planned","street unit row topology","EA",[0,0,0],0),
        ("EA04","deep eave/ridge/engawa","partial","EA gable roof eaves/ridge implemented; engawa deferred","EA",[.52,0,.13],.52),
        ("EA05","attic/vent openings","implemented","sealed gable attic patches; nx>=6,rise>=1.8m,width>4.5m","EA",[1,1,.065],.065),
        ("EA06","balcony divider/equipment bay","planned","gallery/balcony host","EA",[0,0,0],0),
    ]
    out=[]
    for ident,label,status,host,ref,foot,clearance in rows:
        operation="shell_replacement" if ident in ("BR03","BR05","EA01","EA05") else "closed_attachment_or_assembly"
        out.append({"id":ident,"label":label,"status":status,"source_refs":[refs[ref]],
            "host_tags":[host],"operation":operation,"footprint":foot,"clearance":clearance,
            "support_contacts":"shared shell boundary" if operation=="shell_replacement" else "roof/wall/ground host; assembly supports included",
            "seed_channel":"roof Seed+101 ID17" if ident=="C02" else "facade Seed" if ident=="BR05" else "deterministic semantic host",
            "material_roles":["wall","frame","glass"] if operation=="shell_replacement" else ["metal","roof","trim","equipment"],
            "dependencies":["capacity rule", "compatible Region/Style", "matching circulation door" if ident=="C08" else "host contact"],
            "notes":"dimensions containing zero follow host/parameter; patch dimensions are normalized to cell"})
    return out


def refine_generated_materials():
    """World-scale brick joints use the appropriate horizontal wall axis."""
    mat=bpy.data.materials["PCGA_Wall_0_1"];nodes,links=mat.node_tree.nodes,mat.node_tree.links
    if nodes.get("PCGA Brick wall axis"):return
    coord=next(n for n in nodes if n.bl_idname=="ShaderNodeTexCoord")
    sep=next(n for n in nodes if n.bl_idname=="ShaderNodeSeparateXYZ")
    comb=next(n for n in nodes if n.bl_idname=="ShaderNodeCombineXYZ")
    geo=nodes.new("ShaderNodeNewGeometry");normal=nodes.new("ShaderNodeSeparateXYZ")
    absn=nodes.new("ShaderNodeMath");absn.operation="ABSOLUTE"
    choose=nodes.new("ShaderNodeMath");choose.operation="GREATER_THAN";choose.inputs[1].default_value=.5
    mix=nodes.new("ShaderNodeMix");mix.data_type="FLOAT";mix.name="PCGA Brick wall axis"
    links.new(geo.outputs["Normal"],normal.inputs[0]);links.new(normal.outputs["X"],absn.inputs[0])
    links.new(absn.outputs[0],choose.inputs[0]);links.new(choose.outputs[0],mix.inputs[0])
    links.new(sep.outputs["X"],mix.inputs[2]);links.new(sep.outputs["Y"],mix.inputs[3])
    for link in list(comb.inputs["X"].links):links.remove(link)
    links.new(mix.outputs[0],comb.inputs["X"])


def refresh_generated(scene):
    """Explicit repair of this turn's generated layer; preserves each node snapshot."""
    sourcecoll=bpy.data.collections["PCGA_01_SourceModules [hidden]"]
    assets={}
    for region in range(2):
        for style in range(3):
            for kind in ("Blank","Window","Door","Bay"):
                obj=bpy.data.objects[f"PCGA_Patch_{region}_{style}_{kind}"]
                if kind=="Window":
                    fresh=pane_window(obj.name+"_repair",style,list(obj.data.materials),sourcecoll)
                    obj.data=fresh.data;bpy.data.objects.remove(fresh,do_unlink=True)
                assets[region,style,kind]=obj
        assets[region,2,"Attic"]=bpy.data.objects[f"PCGA_Patch_{region}_Attic"]
    profiles=[]
    for region in range(2):
        profiles.append(dict(roof=bpy.data.materials[f"PCGA_Roof_{region}"],base=bpy.data.materials["PCGA_Base"],
                             walls=[bpy.data.materials[f"PCGA_Wall_{region}_{s}"] for s in range(3)]))
    common={k:bpy.data.materials[n] for k,n in dict(metal="PCGA_Metal",trim="PCGA_Trim",roof="PCGA_DarkRoof",
        path="PCGA_MaintenancePath",parapet="PCGA_Parapet",base="PCGA_Base",wood="PCGA_Wood").items()}
    detassets={k:bpy.data.objects[f"PCG_Detail_{k}"] for k in ("HVAC","Mast","Chimney","AccessHut","Canopy","Porch","AC")}
    old=bpy.data.node_groups["PCG_Building_Architecture"]
    values={}
    from validate_building_pcg import interface_sockets,modifier_value
    sockets=interface_sockets(old)
    for obj in bpy.data.collections["PCGA_02_StyleSamples"].objects:
        values[obj.name]={name:modifier_value(obj.modifiers["PCG Architecture"],s) for name,s in sockets.items()}
    old.name="PCG_Building_Architecture_recovery";old.use_fake_user=True
    old["PCG status"]="generated first-pass snapshot; palette mapping superseded"
    tree=make_tree(bpy.data.node_groups["PCG_A01_GridDomain"],facade_tree(assets),closures(profiles),gables_tree(assets),details_tree(detassets,common))
    ids={s.name:s.identifier for s in tree.interface.items_tree if s.item_type=="SOCKET" and s.in_out=="INPUT"}
    for name,preset in values.items():
        mod=bpy.data.objects[name].modifiers["PCG Architecture"];mod.node_group=tree
        for key,value in preset.items():base.set_modifier_input(mod,ids[key],value)
    manifest=json.loads(scene["pcg_expansion_manifest"]);manifest["catalog"]=catalog_contracts()
    manifest["milestone"]="A0-A2 implemented; A3 bay and gable-window replacement implemented; slope dormers deferred"
    manifest["placement_rules"]["entry"]="width>canopyWidth+0.1m; soffit=0.88*FloorHeight+0.20m; posts ground-supported; platform covers threshold"
    manifest["placement_rules"]["roof"]="w>8.6m,d>7.5m; hut west, plants east; mast needs w>10.6m,d>10.9m; screen w>11m,d>8.4m; reserved trunk and per-device service spurs; fallback hatch when hut off"
    scene["pcg_expansion_manifest"]=json.dumps(manifest)
    catalog_path=base.pcg_catalog_path(Path(bpy.data.filepath))
    catalog_path.parent.mkdir(parents=True,exist_ok=True)
    catalog_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    refine_generated_materials()
    bpy.context.view_layer.update()


def build(target):
    if bpy.data.scenes.get("PCG_Architecture_Lab"):
        raise RuntimeError("Architecture expansion already installed; preserve it instead of replacing.")
    if not bpy.data.node_groups.get("PCG_Building") or not bpy.data.scenes.get("PCG_Test_Lab"):
        raise RuntimeError("Expected baseline PCG scene/group missing")
    scene=bpy.data.scenes.new("PCG_Architecture_Lab");bpy.context.window.scene=scene
    sourcecoll=bpy.data.collections.new("PCGA_01_SourceModules [hidden]")
    buildings=bpy.data.collections.new("PCGA_02_StyleSamples")
    stage=bpy.data.collections.new("PCGA_03_PreviewStage")
    for c in (sourcecoll,buildings,stage):scene.collection.children.link(c)
    profiles,common=surface_materials();assets={}
    for region,profile in enumerate(profiles):
        for style in range(3):
            mats=[profile["walls"][style],profile["frames"][style],profile["glass"],profile["door"]]
            for kind in ("Blank","Window","Door","Bay"):
                assets[(region,style,kind)]=make_patch(f"PCGA_Patch_{region}_{style}_{kind}",kind,style,mats,sourcecoll)
        mats=[profile["walls"][2],profile["frames"][2],profile["glass"],profile["door"]]
        assets[(region,2,"Attic")]=make_patch(f"PCGA_Patch_{region}_Attic","Attic",2,mats,sourcecoll)
    detassets=create_detail_assets(sourcecoll,common)
    for obj in detassets.values():obj.hide_render=True;obj.hide_set(True)
    grid=bpy.data.node_groups["PCG_01_GridDomain"].copy();grid.name="PCG_A01_GridDomain"
    tree=make_tree(grid,facade_tree(assets),closures(profiles),gables_tree(assets),details_tree(detassets,common))
    ids={s.name:s.identifier for s in tree.interface.items_tree if s.item_type=="SOCKET" and s.in_out=="INPUT"}
    objects=[]
    for region,prefix in enumerate(("BR","EA")):
        for style,label in enumerate(("Tower","Urban","Cottage")):
            name=f"PCG_{prefix}_{label}"
            preset={s[0]:s[2] for s in base.PARAMETERS+EXTRAS}
            preset.update(Style=style,Region=region)
            preset.update({"Width Bays":[6,5,4][style],"Depth Bays":[5,4,3][style],"Floors":[18,5,1][style],
                "Bay Width":[3,2.8,2.4][style],"Floor Height":[3.4,3.2,3.0][style],"Roof Height":2.4 if style==2 else 0,
                "Seed":41+17*style,"Window Probability":[1,.94,.80][style],"Exterior Stairs":style==1,
                "Bay Windows":region==0 and style>0})
            obj=bpy.data.objects.new(name,bpy.data.meshes.new(name+"_Holder"));buildings.objects.link(obj)
            obj.location=(region*42-21,35-style*34,0)
            mod=obj.modifiers.new("PCG Architecture","NODES");mod.node_group=tree
            for key,value in preset.items():base.set_modifier_input(mod,ids[key],value)
            obj["PCG preset"]=json.dumps(preset);obj["PCG region"]="BR-EN" if region==0 else "EA-JP"
            obj["PCG detail standard"]="D2; rails 0.075m; physical stair rises <=0.18m; texture microdetail"
            objects.append(obj)
    # Existing preview lights are shared read-only between scenes.
    old=bpy.data.scenes["PCG_Test_Lab"]
    for obj in old.objects:
        if obj.type=="LIGHT" or obj.name=="PCG_Preview_Ground":stage.objects.link(obj)
    scene.world=old.world.copy();scene.world.name="PCGA_World"
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.65
    scene.render.engine="BLENDER_EEVEE";scene.render.resolution_x=1100;scene.render.resolution_y=1100
    scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
    scene.view_settings.view_transform="AgX";scene.unit_settings.system="METRIC"
    overview=base.create_camera("PCGA_Camera_Overview",(145,-200,160),(0,0,22),130,stage);scene.camera=overview
    bpy.context.view_layer.update();base.fit_camera(scene,overview,objects)
    for obj in objects:
        preset=json.loads(obj["PCG preset"]);height=preset["Floors"]*preset["Floor Height"]
        center=obj.location+Vector((0,0,height*.48));distance=max(height,18)*2.8
        camera=base.create_camera(obj.name.replace("PCG_","PCGA_Camera_"),center+Vector((distance*.8,-distance,distance*.65)),center,height*1.3+16,stage)
        base.fit_camera(scene,camera,[obj],margin=.10)
        # Equal physical-scale upper/entry views, independent of tower height.
        roofcenter=obj.location+Vector((0,0,height+(preset["Roof Height"]*.45)))
        base.create_camera(obj.name.replace("PCG_","PCGA_Roof_"),roofcenter+Vector((24,-31,25)),roofcenter,24,stage)
    catalog=catalog_contracts()
    manifest={"milestone":"A0-A2 implemented; A3 bay and gable-window replacement implemented; slope dormers deferred", "profiles":["BR-EN","EA-JP"],"catalog":catalog,
        "seeds":{"facade":"Seed (unchanged cell order)","roof":"Seed+101, fixed ID17","service":"deterministic semantic host"},
        "placement_rules":{"roof":"w>8.6m,d>7.5m; access west, plants east; mast w>10.6m,d>10.9m; screen w>11m,d>8.4m; reserved trunk x=-1m and per-device spurs; fallback hatch when hut off",
            "stairs":"urban, >=2 floors, depth > halfFlightRun + BayWidth + 2m; matching side doors generated atomically",
            "attic":"nx>=6, roof rise>=1.8m, width>4.5m; central two gable surface cells",
            "bay":"BR urban/cottage front bay column; never replaces entry or stair door"},
        "not_implemented":["B occupancy/linked buildings/type variants","dormer roof piercing","exterior galleries","hip roofs"],
        "geometry_roles":{"1":"single welded closed shell","2":"independent closed attachment primitives; intentional support contact"}}
    scene["pcg_expansion_manifest"]=json.dumps(manifest)
    catalog_path=base.pcg_catalog_path(target)
    catalog_path.parent.mkdir(parents=True,exist_ok=True)
    catalog_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    refine_generated_materials()
    readme=bpy.data.texts.new("README_PCGA_建筑细节与风格.txt")
    readme.write("""建筑 PCG A0-A3 外观扩展 — BR-EN / EA-JP

当前场景 PCG_Architecture_Lab：六个实时几何节点样板，原 PCG_Test_Lab 保留。
选择 PCG_BR/EA_Tower、Urban、Cottage，修改 PCG Architecture 参数。
Style 0/1/2 延续基础类型；Region 0英格兰 /1日本城镇及近郊。
尺寸、层数、种子、窗概率及各装饰开关实时更新，无插件依赖。

屋顶：女儿墙压顶、设备风机、通信桅杆/机柜、带门检修小间、维护主通道与分支。
外梯：随层高计算踏步；两段折返、平台、扶手、支撑柱与匹配侧门原子生成。
立面：英伦凸窗替换原格；小屋中央山墙阁楼窗替换原格；不生成室内。
边缘：屋脊、山墙封檐、地域屋檐尺度、檐沟、角落落水管；入口雨棚/门廊/台阶。
设备/外梯/阁楼窗空间不足自动省略，主体仍闭合；小尺寸不会强塞装饰。

阁楼窗当前为山墙窗，坡面老虎窗、外廊、四坡屋顶和联立体量留到后续阶段。
所有附件是独立闭合部件；只焊接主体，不将支撑接触误并入外壳。
主组额外输出 Shell / Details，pcg_role 面属性 1主体 2附件。
屋顶 Seed+101 与立面 Seed 分离；维护通道先预留，设备在固定区域变化。
隐蔽内部结构不建模；砖缝/细纹理使用材质，保持统一D2精细度。
来源/兼容矩阵见项目 building-pcg-expansion-plan.md；scene含JSON模块目录与规则。
""")
    for obj in scene.objects:obj.select_set(False)
    objects[2].select_set(True);bpy.context.view_layer.objects.active=objects[2]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active;space.shading.type="MATERIAL"
                space.region_3d.view_rotation=overview.rotation_euler.to_quaternion()
                space.region_3d.view_distance=155;space.region_3d.view_location=(0,0,20)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),check_existing=False)
    print("__PCGA_BUILD__"+json.dumps({"file":str(target),"scene":scene.name,"objects":[o.name for o in objects],"catalog":len(catalog)}))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--target",default="Data/261006-PCG/261006-PCG.blend")
    parser.add_argument("--repair-generated",action="store_true",help="Repair this implementation's generated layer; retains each previous node snapshot")
    parser.add_argument("--finalize-preview",action="store_true",help="Update authored material mapping/docs/framing and align EA comparison seeds to BR")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    target=Path(args.target);target=target.resolve() if target.is_absolute() else (ROOT/target).resolve()
    if not bpy.app.background or Path(bpy.data.filepath).resolve()!=target:
        raise RuntimeError("Open the exact synchronized target in a fresh background process")
    if not base.pcg_output_allowed(target):raise RuntimeError("Target must be inside Data/261006-PCG/ or an explicit Data-level destination")
    if args.repair_generated and args.finalize_preview:raise RuntimeError("Choose one explicit update mode")
    if args.finalize_preview:
        scene=bpy.data.scenes["PCG_Architecture_Lab"];bpy.context.window.scene=scene
        refine_generated_materials()
        text=bpy.data.texts["README_PCGA_建筑细节与风格.txt"]
        if "参数补充" not in text.as_string():
            text.write("\n参数补充：Window Probability控制普通墙窗分布；凸窗、阁楼窗、入口/外梯门由各自开关和容量规则控制。\n")
            text.write("雨棚净高=.88*层高+.20m；外梯平台覆盖完整门宽；落水管含墙支架与檐沟弯接。\n")
            text.write("关闭检修小间而保留设备时自动提供封闭检修盖及通道起点。\n")
        content=text.as_string().replace("桅杆需宽、深均>10.6m。","桅杆需宽>10.6m、深>10.9m，屏风需宽>11m、深>8.4m。")
        text.clear();text.write(content)
        # Compare profiles with the same dimensions and random streams.
        from validate_building_pcg import interface_sockets,modifier_value
        sockets=interface_sockets(bpy.data.node_groups["PCG_Building_Architecture"])
        for typ in ("Tower","Urban","Cottage"):
            br=bpy.data.objects[f"PCG_BR_{typ}"];ea=bpy.data.objects[f"PCG_EA_{typ}"]
            seed=modifier_value(br.modifiers["PCG Architecture"],sockets["Seed"])
            base.set_modifier_input(ea.modifiers["PCG Architecture"],sockets["Seed"].identifier,seed)
            preset=json.loads(ea["PCG preset"]);preset["Seed"]=seed;ea["PCG preset"]=json.dumps(preset)
        scene.render.resolution_x=scene.render.resolution_y=1100
        bpy.context.view_layer.update()
        objs=list(bpy.data.collections["PCGA_02_StyleSamples"].objects)
        for obj in objs:
            camera=bpy.data.objects[obj.name.replace("PCG_","PCGA_Camera_")]
            base.fit_camera(scene,camera,[obj],margin=.10)
        base.fit_camera(scene,scene.camera,objs)
        bpy.ops.wm.save_as_mainfile(filepath=str(target),check_existing=False)
    elif args.repair_generated:
        scene=bpy.data.scenes["PCG_Architecture_Lab"];bpy.context.window.scene=scene
        refresh_generated(scene);bpy.ops.wm.save_as_mainfile(filepath=str(target),check_existing=False)
    else:build(target)


if __name__=="__main__":main()
