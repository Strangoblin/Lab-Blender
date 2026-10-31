"""Kyoto street-unit lower-shell modes beneath an invariant low upper floor.

Flat koshi, a real enclosed de-goshi projection, and a deeper entry are original
feature adaptations from the accepted Sugimoto-inspired reference.
"""

MODES = {0:("flush-koshi",.20,False), 1:("projecting-degoshi",.68,True), 2:("deep-recessed-entry",1.35,False)}
CONFIG = {
    "id":"EA-H", "group":"PCG_B3_EA_House_Study", "prefix":"B3.EA.H.",
    "title":"Kyoto street house: koshi and recessed entrance", "style":"EA", "category":"houses", "upper_z":2.65,
    "bounds":[[-6.4,-5.935,-.12],[6.4,5.25,6.32]],
    "closeup":3.5,
    "suggested_closeup":{"target":[0,-4.15,1.6],"from":[17,-21,8]},
    "reference":"https://www.sugimotoke.or.jp/about/introduction/",
    "support_decl":"Timber street posts have stone feet, continuous upper beam and canopy brackets. Projecting bay belongs to the actual Body union.",
}


def plan(mode):
    if type(mode) is not int or mode not in MODES:
        raise ValueError("Kyoto house mode must be 0, 1 or 2")
    name, depth, projecting=MODES[mode]
    front,door_y=-4.4,-4.4+depth
    boxes=[]
    for i,(left,right) in enumerate(((-6.0,2.85),(2.85,4.85),(4.85,6.0))):
        for j,(near,far) in enumerate(((front,door_y),(door_y,4.4))):
            for k,(lo,hi) in enumerate(((.18,2.46),(2.46,2.65))):
                boxes.append({"key":f"lower-{i}-{j}-{k}","center":[(left+right)/2,(near+far)/2,(lo+hi)/2],
                              "size":[right-left,far-near,hi-lo],"material":"plaster", "active": not(i==1 and j==0 and k==0)})
    boxes.extend([
        {"key":"foundation","center":[0,0,.09],"size":[12.0,8.8,.18],"material":"stone_dark"},
        {"key":"projecting-bay","center":[-3.30,-4.675,1.35],"size":[4.25,.55,2.02],"material":"wood","active":projecting},
    ])
    lattice_y=-4.93 if projecting else -4.425
    hosts=[{"slot":0,"position":[3.85,door_y,0.0],"kind":"sliding-entry"},
           {"slot":1,"position":[-3.30,lattice_y,0.0],"kind":"projecting-koshi" if projecting else "flat-koshi"},
           {"slot":2,"position":[-.30,-4.425,0.0],"kind":"flat-koshi"},
           {"slot":3,"position":[1.65,-4.425,0.0],"kind":"flat-koshi"}]
    probes=[
        {"name":"entry-real-void","origin":[3.85,-4.36,1.35],"direction":[0,1,0],"distance":depth-.16,"expect":"clear","output":"Body Shell"},
        {"name":"entry-closed-door","origin":[4.15,-4.52,1.35],"direction":[0,1,0],"distance":depth+.15,"expect":"hit","output":"Geometry",
         "expected_position":[4.15,door_y-.085,1.35]},
        {"name":"entry-occupied-enclosure","origin":[3.85,-4.52,1.35],"direction":[0,1,0],"distance":depth+.20,"expect":"hit","output":"Body Shell",
         "expected_position":[3.85,door_y,1.35]},
        {"name":"entry-threshold-contact","origin":[3.85,door_y-.18,.6],"direction":[0,0,-1],"distance":.5,"expect":"hit","output":"Essential Structure","expected_hit_z":.18},
        {"name":"left-bay-occupied-shell","origin":[-3.3,-5.3,1.35],"direction":[0,1,0],"distance":1.0,"expect":"hit","output":"Body Shell",
         "expected_position":[-3.3,-4.95 if projecting else -4.4,1.35]},
    ]
    return {"mode":mode,"mode_name":name,"body_boxes":boxes,"opening_hosts":hosts,"probes":probes,
            "entrance_recess":depth,"projecting_bay":projecting,"door_threshold_z":.18,
            "relations":["Projection is an actual occupied volume", "Door is behind an external reveal", "Low second storey and continuous tiled eaves stay fixed"]}


def _upper(s):
    s.part("upper_body").prism_x([(-4.4,2.65),(4.4,2.65),(4.4,4.25),(0,5.96),(-4.4,4.25)],-6,6,"plaster")
    ornament=s.part("upper_ornament")
    for centre,width in ((-4.65,1.35),(-2.65,1.35),(-.65,1.35),(1.35,1.35),(3.35,1.35),(5.02,.90)):
        s.part("upper_windows").box((centre,-4.43,3.61),(width,.055,.66),"glass")
        count=11 if width>1 else 8
        for index in range(count+1):
            ornament.box((centre-width/2+index*width/count,-4.485,3.61),(.045,.09,.70),"ivory")
        for z in (3.255,3.965):
            ornament.box((centre,-4.475,z),(width+.12,.11,.085),"ivory")
    roof=s.part("roof")
    roof.prism_x([(-5.13,4.12),(0,6.13),(0,5.98),(-5.13,3.97)],-6.22,6.22,"roof")
    roof.prism_x([(0,6.13),(5.13,4.12),(5.13,3.97),(0,5.98)],-6.22,6.22,"roof")
    roof.box((0,0,6.20),(12.55,.30,.24),"roof")
    for index in range(40):
        x=-6.14+index*12.28/39
        for sign in (-1,1):
            roof.beam((x,.06*sign,6.14),(x,5.12*sign,4.16),.035,.032,"stone_dark")
    for x in (-6.24,6.24):
        for sign in (-1,1):
            roof.beam((x,0,6.19),(x,5.16*sign,4.16),.115,.10,"roof")
    roof.prism_x([(-5.22,2.67),(-5.22,2.81),(-4.14,3.08),(-4.14,2.94)],-6.25,6.25,"roof")
    for index in range(40):
        x=-6.14+index*12.28/39
        roof.beam((x,-5.22,2.83),(x,-4.14,3.10),.035,.032,"stone_dark")


def _fixed(s):
    essential=s.part("fixed_essential")
    for x in (-5.90,-3.65,-1.40,.78,2.72,4.98,5.90):
        essential.box((x,-4.46,1.40),(.16,.18,2.48),"wood")
        essential.box((x,-4.46,.21),(.25,.25,.18),"stone_dark")
    for z,height in ((.34,.18),(2.39,.22),(2.68,.16)):
        intervals=[(-6,2.85),(4.85,6)] if z<.6 else [(-6,6)]
        for left,right in intervals:
            essential.box(((left+right)/2,-4.47,z),(right-left,.20,height),"wood")
    essential.box((0,-5.15,2.67),(12.50,.12,.12),"wood")
    for x in (-5.88,-3.65,-1.40,.78,2.72,4.98,5.88):
        essential.beam((x,-4.47,2.39),(x,-5.12,2.65),.085,.095,"wood")
    essential.box((5.48,-4.44,1.35),(.78,.12,1.94),"wood")
    site=s.part("site")
    site.box((0,-5.16,-.06),(12.8,1.55,.12),"stone")
    site.box((0,4.68,-.045),(12.6,.60,.09),"stone")
    for x in (-4.20,-1.40,1.40,4.20):
        s.window(x,4.435,.65,1.55,1.45,facade="back",frame="wood",sash=False)
        s.window(x,4.435,3.12,1.35,.73,facade="back",frame="wood",sash=False)


def build_assets(s):
    _upper(s)
    _fixed(s)
    specs={key:{"stream":"Body" if key=="upper_body" else "Essential" if key in ("fixed_essential","site") else "Surface",
                "domain":"fixed","slot":None,"modes":[0,1,2]} for key in s.parts}
    from .mesh import Study
    for mode,(_,depth,projecting) in MODES.items():
        detail=Study("entry","Sliding entry","houses","EA")
        # Pure timber sliding panel, with no imported Western architrave.
        panel=detail.part("door")
        panel.box((0,-.045,1.28),(1.76,.08,2.20),"wood")
        for x in (-.925,.925):
            panel.box((x,-.06,1.31),(.09,.14,2.26),"wood")
        panel.box((0,-.06,2.455),(1.94,.14,.09),"wood")
        for index in range(10):
            panel.box((-.80+index*.178,-.10,1.28),(.028,.025,2.04),"wood_light")
        panel.box((0,-.13,1.28),(.05,.035,.36),"metal")
        # A real threshold platform spans from the street wall to the moving
        # door, avoiding an exposed gap at a deep entry.
        detail.part("threshold").box((0,-depth/2,.09),(2.0,depth+.4,.18),"stone_dark")
        for key,mesh in detail.parts.items():
            name=f"mode{mode}_entry_{key}"
            s.parts[name]=mesh
            specs[name]={"stream":"Essential" if key=="threshold" else "Surface","domain":"host","slot":0,"modes":[mode]}
        for slot,width in ((1,4.0),(2,1.56),(3,1.48)):
            panel=s.part(f"mode{mode}_koshi{slot}")
            panel.box((0,-.025,1.45),(width,.045,1.62),"glass")
            count=29 if slot==1 else 11
            for index in range(count):
                panel.box((-width/2+index*width/(count-1),-.072,1.45),(.031,.055,1.78),"wood_light")
            for z in (.57,1.04,1.64,2.31):
                panel.box((0,-.082,z),(width+.18,.075,.055),"wood")
            for x in (-width/2-.09,width/2+.09):
                panel.box((x,-.015,1.38),(.13,.18,2.08),"wood")
            panel.box((0,-.03,.37),(width+.30,.28,.18),"wood")
            specs[f"mode{mode}_koshi{slot}"]={"stream":"Surface","domain":"host","slot":slot,"modes":[mode]}
    s.meta["adaptation"]="Flat koshi / real enclosed projecting bay / deep entry. Upper floor and tiled eaves fixed; no interior rooms or framework randomization."
    return specs
