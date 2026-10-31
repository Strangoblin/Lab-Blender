"""Live middle-layer grammars for a stone cottage and low-upper-storey machiya.

Construction only: no file I/O, handlers, or edits to mature assets. The hidden
meshes are dimensionless exposed-boundary patterns, not finished building
instances. Stone gable roofs actually replace the main slope; deleting a gable
restores that slope and deletes its attic host. Machiya unit boundaries remain
open until the entire row is assembled, so no party walls are emitted.
"""
import json
import math

import bpy

from building_detail_assets import MeshBuilder
import pcg_lowrise_profiles as legacy
import pcg_lowrise_variation as expression
import reference_br_cottage as stone
import pcg_structure_core as core


COTTAGE_CANDIDATES = [
    dict(id=count * 2 + wing, roof=1, bay=0, balcony=0, wing=wing,
         gables=count, weight=(1, 2, 2)[count])
    for count in range(3) for wing in range(2)
]
MACHIYA_CANDIDATES = [
    dict(id=wing * 3 + eaves, roof=1, bay=0, balcony=0, wing=wing,
         eaves=eaves, weight=(1, 3, 1)[eaves])
    for wing in range(2) for eaves in range(3)
]
GABLES = (dict(x=-2.35, half=.72, eave=4.12, ridge=5.08),
          dict(x=1.65, half=.96, eave=4.40, ridge=5.60))
GROUND_WINDOWS = ((-2.5, -2.75, 1.6, 1.2, 1.32),
                  (1.7, -2.75, 1.57, 1.45, 1.36),
                  (3.64, -2.75, 1.81, .55, .8))
ATTIC_WINDOWS = ((-2.35, -2.83, 3.84, .91*.85, 1.13*.85),
                 (1.65, -2.83, 4.02, 1.19*.85, 1.37*.85))
FAMILIES = {key: core.FAMILY_IDS[key] for key in (
    "BR_StoneCasement", "BR_CottageEntrance", "BR_StoneHoodmould",
    "EA_MachiyaLattice", "EA_MushikoWindow", "EA_LatticeEntrance")}
FAMILIES.update(BR_CottageChimney=101, EA_SmokeVent=102, EA_StreetCanopy=103)


def _shape_template(builder, name, collection, mats):
    obj = builder.object(name, collection, mats)
    # Slopes are individually closed bent slabs. Their intentional ridge
    # contact must not weld two closed volumes into a four-face ridge edge.
    legacy._normals(obj.data, weld=False)
    return legacy._template(obj, name, lambda v: (
        v.x / 9., v.y / 5.5, min(v.z, 3.25) / 3.25,
        max(v.z - 3.25, 0.) / 2.93))


def _raw(builder, name, collection, mats):
    obj = builder.object(name, collection, mats)
    legacy._normals(obj.data)
    return obj


def _cottage_boundary(collection, mats, count, wing):
    """Union the exposed wall boundary; the six finite topologies deform live."""
    name = "PCGS_Cottage_g" + str(count) + "_w" + str(int(wing))
    body = _raw(stone._prism(MeshBuilder(mats),
        [(-2.75, 0), (2.75, 0), (2.75, 3.25), (0, 6.05), (-2.75, 3.25)],
        -4.5, 4.5), name + "_Body", collection, mats)
    for i, d in enumerate(GABLES[:count]):
        profile = [(d["x"] - d["half"], 2.20), (d["x"] + d["half"], 2.20),
                   (d["x"] + d["half"], d["eave"]),
                   (d["x"], d["ridge"]), (d["x"] - d["half"], d["eave"])]
        cutter = _raw(stone._prism(MeshBuilder(mats), profile, -2.83, .10, "Y"),
                      name + "_GableUnion" + str(i), collection, mats)
        stone._boolean(body, cutter, "UNION")
    if wing:
        profile = [(.4, 0), (3.2, 0), (3.2, 2.65), (1.8, 4.03), (.4, 2.65)]
        cutter = _raw(stone._prism(MeshBuilder(mats), profile, 1.30, 5.65, "Y"),
                      name + "_WingUnion", collection, mats)
        stone._boolean(body, cutter, "UNION")
    windows = [*GROUND_WINDOWS, *ATTIC_WINDOWS[:count]]
    for i, (x, y, z, w, h) in enumerate(windows):
        cutter = _raw(MeshBuilder(mats).box((x, y - .045, z), (w, .49, h), 0),
                      name + "_WindowWell" + str(i), collection, mats)
        stone._boolean(body, cutter, "DIFFERENCE")
    cutter = _raw(MeshBuilder(mats).box((-.48, -2.79, 1.13), (1.02, .48, 2.12), 0),
                  name + "_EntranceWell", collection, mats)
    stone._boolean(body, cutter, "DIFFERENCE")
    if wing:
        cutter = _raw(MeshBuilder(mats).box((1.8, 5.65, 1.48), (1.1, .49, 1.15), 0),
                      name + "_RearWindowWell", collection, mats)
        stone._boolean(body, cutter, "DIFFERENCE")
    for face in body.data.polygons:
        c = face.center
        if face.normal.y < -.8 and c.y > -2.70:
            if any(abs(c.x-x) < w/2-.001 and abs(c.z-z) < h/2-.001
                   for x, y, z, w, h in windows):
                face.material_index = 5
            elif abs(c.x+.48) < .50 and .07 < c.z < 2.19:
                face.material_index = 6
        if wing and face.normal.y > .8 and c.y < 5.6 and abs(c.x-1.8) < .54 and .906 < c.z < 2.055:
            face.material_index = 5
    body["pcg_gable_count"] = count
    body["pcg_wing"] = bool(wing)
    body["shared_walls_removed"] = True
    legacy._template(body, name + "_Body", lambda v: (
        v.x / 9., v.y / 5.5, min(v.z, 3.25) / 3.25,
        max(v.z - 3.25, 0.) / 2.93))

    roof_z = lambda x, y: 6.18 - abs(y) * 1.04
    front = [(-4.72, -2.98)]
    dormers = MeshBuilder(mats)
    for d in GABLES[:count]:
        half, eave, ridge = d["half"] + .13, d["eave"] + .13, d["ridge"] + .13
        ys, yr = (eave - 6.18) / 1.04, (ridge - 6.18) / 1.04
        front.extend(((d["x"]-half, -2.98), (d["x"]-half, ys),
                      (d["x"], yr), (d["x"]+half, ys), (d["x"]+half, -2.98)))
        for sign in (-1, 1):
            xside = d["x"] + sign * half
            poly = [(d["x"], -3.04), (xside, -3.04), (xside, ys), (d["x"], yr)]
            zfunc = lambda x, y, d=d, half=half, eave=eave, ridge=ridge: (
                ridge - abs(x-d["x"])*(ridge-eave)/half)
            stone._slab(dormers, poly, zfunc, .115, 1)
    front.extend(((4.72, -2.98), (4.72, 0), (-4.72, 0)))
    back = [(-4.72, 0), (4.72, 0), (4.72, 2.98)]
    if wing:
        iy = (6.18 - 4.16) / 1.04
        ih = (4.16 - roof_z(0, 2.98)) / .986
        back.extend(((1.8+ih, 2.98), (1.8, iy), (1.8-ih, 2.98)))
    back.append((-4.72, 2.98))
    main = _shape_template(stone._roof_shell(MeshBuilder(mats), front, back, roof_z),
                           name + "_TrueClippedMainRoof", collection, mats)
    roofs = [main]
    if count:
        roofs.append(_shape_template(dormers, name + "_ReplacementGableRoofs", collection, mats))
    if wing:
        rear = MeshBuilder(mats)
        wing_z = lambda x, y: 4.16 - abs(x - 1.8) * .986
        for sign in (-1, 1):
            xside = 1.8 + sign * 1.55
            side_z = wing_z(xside, 0)
            ys, yr = (6.18-side_z)/1.04, (6.18-4.16)/1.04
            stone._slab(rear, [(1.8, yr), (xside, ys), (xside, 5.86), (1.8, 5.86)],
                        wing_z, .13, 1)
        roofs.append(_shape_template(rear, name + "_TrueRearRoofIntersection", collection, mats))
    return body, roofs


def _z(g, p, value):
    return g.math("ADD", g.math("MULTIPLY", p["fh"], min(value, 3.25)/3.25),
                  g.math("MULTIPLY", p["rise"], max(value-3.25, 0.)/2.93))


def _sources(g, profile, families):
    result, categories = {}, {}
    for channel, key in enumerate(expression.PROFILE_FAMILIES[profile], 1):
        members = families[key]
        category = core.surface_category(g, profile, channel, len(members))
        sources = []
        for obj in members:
            n = g.node("GeometryNodeObjectInfo", "PCGS compatible " + obj.name,
                       transform_space="ORIGINAL")
            g.put(n, "Object", obj)
            g.put(n, "As Instance", False)
            sources.append(n.outputs["Geometry"])
        result[key] = expression._choose(g, sources, category, "GEOMETRY", key + " compatible family")
        result[key] = expression._tag(g, result[key], category, channel, profile * 1000000 + channel * 10000)
        categories[key] = category
    return result, categories


def _part(g, source, nominal_obj, xyz, size, host_id, label, angle=0.):
    dims = legacy._asset_dimensions(nominal_obj)
    scale = g.vector(g.math("DIVIDE", size[0], dims[0]),
                     1., g.math("DIVIDE", size[2], dims[2]))
    result = legacy._transform(g, source, g.vector(*xyz), scale,
                               g.vector(z=angle), label)
    return expression._attribute(g, result, "pcg_host_id", host_id, label + " semantic host")


def _palette_finish(g, profile, p, state, body, essential, required, optional, hosts, families):
    """Retain the accepted coherent palette channel without moving geometry."""
    # ObjectInfo nodes already enumerate every installed source. Pulling every
    # regional family would clone/tint unrelated tower and suburban materials.
    materials = expression._referenced_materials(g.tree, {})
    category = core.surface_category(g,profile,8,3)
    cache = {}
    streams = []
    for name, geometry in (("Body",body),("Essential",essential),
                           ("Required",required),("Optional",optional)):
        streams.append(expression._palette(g,profile,geometry,category,materials,cache,name))
    return core.finish(g,profile,p,state,*streams,hosts)


def _cottage(assets, colors, collection, families):
    g = core.new_graph(1)
    p = legacy._parameters(g, 1)
    state = core.resolve(g, 1, COTTAGE_CANDIDATES, baseline_id=5, p=p)
    mats = [colors.get(key, colors["wall"]) for key in legacy.KEYS]
    branches = {count: [] for count in range(3)}
    for count in range(3):
        for wing in range(2):
            body, roofs = _cottage_boundary(collection, mats, count, wing)
            bodygeo = legacy._deform(g, body, p["width"], p["depth"], p["fh"], p["rise"])
            roofgeo = g.join([legacy._deform(g, o, p["width"], p["depth"], p["fh"], p["rise"])
                              for o in roofs], "Complete replacement roof grammar")
            branches[count].append((bodygeo, roofgeo))
    bodies, roofs = [], []
    for count in range(3):
        bodies.append(g.switch("GEOMETRY", state["wing"], branches[count][0][0], branches[count][1][0]))
        roofs.append(g.switch("GEOMETRY", state["wing"], branches[count][0][1], branches[count][1][1]))
    body = expression._choose(g, bodies, state["gables"], "GEOMETRY", "Stone wall gable topology")
    essential = expression._choose(g, roofs, state["gables"], "GEOMETRY", "True roof replacement count")
    sources, categories = _sources(g, 1, families)
    required, optional, hosts = [], [], []
    nominal = families["BR_StoneCasement"][0]
    for slot, (x, y, z, w, h) in enumerate((*GROUND_WINDOWS, *ATTIC_WINDOWS)):
        xyz = (g.math("MULTIPLY", p["width"], x/9), g.math("MULTIPLY", p["depth"], y/5.5), _z(g,p,z-h/2))
        size = (g.math("MULTIPLY", p["width"], w/9), legacy._asset_dimensions(nominal)[1],
                g.math("SUBTRACT", _z(g,p,z+h/2), xyz[2]))
        identity = 110000 + slot
        part = _part(g, sources["BR_StoneCasement"], nominal, xyz, size, identity, "Stone casement slot " + str(slot))
        host = core.host(g, g.vector(*xyz), g.vector(*size), identity, 5 if slot >= 3 else 1,
                         floor_id=int(slot >= 3), semantic_slot=slot, opening_id=identity,
                         roof_plane_id=slot-3 if slot >= 3 else -1,
                         allowed_family=FAMILIES["BR_StoneCasement"])
        if slot >= 3:
            exists = g.math("GREATER_THAN", state["gables"], slot-3)
            part, host = (g.switch("GEOMETRY", exists, None, item) for item in (part, host))
        required.append(part)
        hosts.append(host)
    entry = families["BR_CottageEntrance"][0]
    xyz = (g.math("MULTIPLY", p["width"], -.48/9), g.math("MULTIPLY",p["depth"],-.5), _z(g,p,.07))
    size = (g.math("MULTIPLY",p["width"],1.02/9),legacy._asset_dimensions(entry)[1],g.math("MULTIPLY",p["fh"],2.12/3.25))
    required.append(_part(g,sources["BR_CottageEntrance"],entry,xyz,size,110020,"Visible stone cottage entrance"))
    hosts.append(core.host(g,g.vector(*xyz),g.vector(*size),110020,2,
                           semantic_slot=20,opening_id=110020,allowed_family=FAMILIES["BR_CottageEntrance"]))
    # Rear-wing opening is supplied independently; it disappears with the wing.
    xyz = (g.math("MULTIPLY",p["width"],1.8/9),g.math("MULTIPLY",p["depth"],5.65/5.5),_z(g,p,.905))
    size = (g.math("MULTIPLY",p["width"],1.1/9),legacy._asset_dimensions(nominal)[1],g.math("MULTIPLY",p["fh"],1.15/3.25))
    rear = _part(g,sources["BR_StoneCasement"],nominal,xyz,size,110030,"Low rear wing casement",math.pi)
    rearhost = core.host(g,g.vector(*xyz),g.vector(*size),110030,1,facade_id=1,
                         semantic_slot=30,opening_id=110030,allowed_family=FAMILIES["BR_StoneCasement"],orientation=(0,0,math.pi))
    required.append(g.switch("GEOMETRY",state["wing"],None,rear))
    hosts.append(g.switch("GEOMETRY",state["wing"],None,rearhost))
    hood = core.surface_category(g, 1, 3, 3)
    optional.append(expression._cottage_hoods(g,p,assets,families,hood))
    for slot, x in enumerate((-3.70,3.72)):
        xyz = (g.math("MULTIPLY",p["width"],x/9),0.,g.math("ADD",p["fh"],g.math("SUBTRACT",p["rise"],.32)))
        optional.append(legacy._detail(g,assets,"BR_CottageChimney",*xyz,.68,1.65))
        hosts.append(core.host(g,g.vector(*xyz),(.68,.68,1.65),110040+slot,6,
                               semantic_slot=40+slot,roof_plane_id=2,allowed_family=FAMILIES["BR_CottageChimney"]))
    g.tree["pcg_structure_candidates_json"] = json.dumps(COTTAGE_CANDIDATES)
    g.tree["pcg_host_family_codes_json"] = json.dumps(FAMILIES)
    g.tree["supported_inputs"] = json.dumps({"Units":[1,1],"Floors":[1,1],
        "Width":[6.5,13.],"Depth":[4.5,8.],"Floor Height":[2.8,3.8],"Roof Height":[2.,4.],
        "Gables Mode":"Auto / zero / one / two true front eave-gables",
        "Wing Mode":"Inherited / Auto / Off / On low joined rear wing",
        "Seed":"Compatible casements, entrance, hoodmoulds and coordinated material palette",
        "Structure Seed":"Conditional weighted gable/wing grammar; frame specification remains fixed"})
    g.tree["limitations"] = json.dumps(["Traditional stone cottage keeps a steep gable roof; Floors and Units clamp to 1.",
        "One-gable grammar retains the left accepted smaller gable; gable placement is not continuously randomized.",
        "Roof patches replace the main slope; no uncut backing slope is emitted."])
    g.tree["pcgs_baseline_differences_json"] = json.dumps([
        "The two attic nominal openings are 0.85 of the accepted reference width/height, retaining their centers and real gable roofs. The shell recesses, independent hosts and complete standard frames change together to clear the actual roof undersides.",
        "A rear-wing casement frame now fills the existing sealed rear opening; necessary windows/doors remain when optional details are disabled."
    ])
    return _palette_finish(g,1,p,state,body,essential,g.join(required),g.join(optional),g.join(hosts),families)


def _machiya(assets, colors, collection, families):
    g = core.new_graph(2)
    p = legacy._parameters(g,2)
    state = core.resolve(g,2,MACHIYA_CANDIDATES,baseline_id=4,p=p)
    p["wing"] = state["wing"]
    mats = [colors.get(key,colors["wall"]) for key in legacy.KEYS]
    templates = legacy._machiya_templates(collection,colors,mats)
    def topology(floors, wing):
        unit,left,right = templates[floors,wing]
        middle = legacy._repeat(g,legacy._deform(g,unit,p["unitw"],p["depth"],p["fh"]),p["units"],
            g.vector(x=p["unitw"]),g.vector(x=g.math("MULTIPLY",g.math("SUBTRACT",p["width"],p["unitw"]),-.5)),
            "Machiya exposed unit boundaries")
        ends = [legacy._transform(g,legacy._deform(g,obj,0.,p["depth"],p["fh"]),
                                 g.vector(x=g.math("MULTIPLY",p["width"],sign*.5)))
                for obj,sign in ((left,-1),(right,1))]
        return legacy._weld(g,[middle,*ends],"Single machiya exterior without internal party walls")
    one = g.switch("GEOMETRY",state["wing"],topology(1,False),topology(1,True))
    two = g.switch("GEOMETRY",state["wing"],topology(2,False),topology(2,True))
    upper = g.math("GREATER_THAN",p["floors"],1)
    body = g.switch("GEOMETRY",upper,one,two)
    height = g.math("MULTIPLY",p["fh"],g.switch("FLOAT",upper,1.,1.56))
    rearh = g.switch("FLOAT",state["wing"],height,g.math("MULTIPLY",p["fh"],.93))
    frontroof = legacy._roof_template(collection,mats,"PCGS_Machiya_StreetGableRoof",-.58,.58,-.54,.09,1.,1.)
    rearroof = legacy._roof_template(collection,mats,"PCGS_Machiya_JoinedRearRoof",-.56,.56,.054,.53,1.,.65)
    roofs = [legacy._deform(g,frontroof,p["width"],p["depth"],height,p["rise"]),
             legacy._deform(g,rearroof,p["width"],p["depth"],rearh,g.math("MULTIPLY",p["rise"],.65))]
    eavedepth = expression._choose(g,[.84,1.06,1.28],state["eaves"],"FLOAT","Certified continuous street eave depth")
    eavez = g.math("MULTIPLY",p["fh"],.94)
    roofs.append(legacy._detail(g,assets,"EA_StreetCanopy",0.,g.math("MULTIPLY",p["depth"],-.5),eavez,p["width"],.52,depth=eavedepth))
    essential = g.join(roofs,"Required continuous hirairi roofs and street eave")
    sources,categories = _sources(g,2,families)
    required,optional,hosts = [],[],[]
    slots = (("EA_MachiyaLattice",-.1675,-.5,.20,.525,.62,0,0,0.),
             ("EA_LatticeEntrance",.283,-.5,.07,.218,.75,1,0,0.),
             ("EA_MushikoWindow",-.238,-.5,1.063,.300,.317,2,1,0.),
             ("EA_MushikoWindow",.261,-.5,1.063,.288,.317,3,1,0.),
             ("EA_MachiyaLattice",-.095,.5,.24,.45,.53,4,0,math.pi))
    for unit in range(6):
        exists = g.math("GREATER_THAN",p["units"],unit)
        center = g.math("MULTIPLY",p["unitw"],g.math("SUBTRACT",unit,g.math("MULTIPLY",g.math("SUBTRACT",p["units"],1),.5)))
        for key,x,y,z,w,h,slot,floor,angle in slots:
            nominal = families[key][0]
            xyz = (g.math("ADD",center,g.math("MULTIPLY",p["unitw"],x)),g.math("MULTIPLY",p["depth"],y),g.math("MULTIPLY",p["fh"],z))
            size = (g.math("MULTIPLY",p["unitw"],w),legacy._asset_dimensions(nominal)[1],g.math("MULTIPLY",p["fh"],h))
            identity = 210000+unit*1000+slot
            part = _part(g,sources[key],nominal,xyz,size,identity,"Machiya semantic unit "+str(unit)+" slot "+str(slot),angle)
            host = core.host(g,g.vector(*xyz),g.vector(*size),identity,2 if key=="EA_LatticeEntrance" else 1,
                             unit_id=unit,floor_id=floor,facade_id=int(y>0),semantic_slot=slot,
                             opening_id=identity,allowed_family=FAMILIES[key],orientation=(0,0,angle))
            present = g.boolean("AND",exists,upper) if floor else exists
            required.append(g.switch("GEOMETRY",present,None,part))
            hosts.append(g.switch("GEOMETRY",present,None,host))
        ventxyz = (center,g.math("MULTIPLY",p["depth"],-.225),g.math("ADD",height,g.math("SUBTRACT",p["rise"],.12)))
        vent = legacy._detail(g,assets,"EA_SmokeVent",*ventxyz,1.35,.72)
        venthost = core.host(g,g.vector(*ventxyz),(1.35,1.04,.72),210000+unit*1000+10,6,
                             unit_id=unit,semantic_slot=10,roof_plane_id=0,allowed_family=FAMILIES["EA_SmokeVent"])
        optional.append(g.switch("GEOMETRY",exists,None,vent))
        hosts.append(g.switch("GEOMETRY",exists,None,venthost))
    hosts.append(core.host(g,g.vector(0.,g.math("MULTIPLY",p["depth"],-.5),eavez),g.vector(p["width"],eavedepth,.52),
                           210090,7,semantic_slot=90,support_id=210090,allowed_family=FAMILIES["EA_StreetCanopy"]))
    g.tree["pcg_structure_candidates_json"] = json.dumps(MACHIYA_CANDIDATES)
    g.tree["pcg_host_family_codes_json"] = json.dumps(FAMILIES)
    g.tree["supported_inputs"] = json.dumps({"Units":[1,6],"Floors":[1,2],
        "unit_frontage":[4.6,8.],"Depth":[8.,18.],"Floor Height":[2.5,3.2],"Roof Height":[.8,2.],
        "Eaves Mode":"Auto / 0.84 / 1.06 / 1.28 metre nominal street canopy depth",
        "Wing Mode":"Inherited / Auto / equal-height rear / low joined rear",
        "Seed":"Compatible koshi, mushiko, entry and coordinated material palette",
        "Structure Seed":"Conditional weighted rear-height/eave-depth grammar; Floors remains explicit"})
    g.tree["limitations"] = json.dumps(["Floors remains an explicit 1/2-storey specification; the upper storey height is 0.56 Floor Height.",
        "Wing=false keeps the rear volume at equal height; Wing=true uses the accepted 0.93 Floor Height low rear volume.",
        "Continuous street canopy nominal depth is restricted to 0.84, 1.06 or 1.28 metres; modern flat roofs are excluded."])
    return _palette_finish(g,2,p,state,body,essential,g.join(required),g.join(optional),g.join(hosts),families)


def build_profiles(assets, palettes, standard, collection):
    """Return {1: cottage tree, 2: machiya tree}; preserve all mature data."""
    assets = assets.get("assets",assets)
    families = expression._families(standard)
    def colors(profile):
        return palettes.get(profile,palettes.get(legacy.LABELS[profile],palettes))
    result = {1:_cottage(assets,colors(1),collection,families),
              2:_machiya(assets,colors(2),collection,families)}
    for obj in collection.objects:
        if obj.name.startswith("PCGS_"):
            obj.hide_render = True
            obj.hide_set(True)
    return result
