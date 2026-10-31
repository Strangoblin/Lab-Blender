"""Three Georgian terrace entrances with actual lower-shell recesses.

The regular terrace above 3.75 m is invariant. Recess depth, entrance reveal,
and the raised bridge change together. These are design studies, not measured
alternatives at the cited Gower Street address.
"""
from .houses import _railing, _surround


CENTRES = (-5.8, 0.0, 5.8)
DOORS = tuple(c - 1.70 for c in CENTRES)
MODES = {
    0: ("shallow-door-reveal", 0.38),
    1: ("recessed-entrance", 0.82),
    2: ("deep-entrance-porch", 1.32),
}
CONFIG = {
    "id": "BR-H", "group": "PCG_B3_BR_House_Study", "prefix": "B3.BR.H.",
    "title": "Georgian terrace: raised entrance and sunken front area",
    "style": "BR", "category": "houses", "upper_z": 3.75,
    "bounds": [[-9.05, -7.9, -1.18], [9.05, 5.24, 14.52]],
    "closeup": 5.5,
    "suggested_closeup": {"target": [0.0, -4.8, 2.2], "from": [24.0, -29.0, 13.0]},
    "reference": "https://historicengland.org.uk/listing/the-list/list-entry/1322171",
    "support_decl": "Raised bridges join the 0.66 m door threshold; each stair rises in three 0.22 m steps. Sunken areas remain open.",
}


def plan(mode):
    if type(mode) is not int or mode not in MODES:
        raise ValueError("Georgian terrace mode must be 0, 1 or 2")
    name, recess = MODES[mode]
    front, back, door_y = -4.7, 4.7, -4.7 + recess
    xs = sorted({-8.7, 8.7, *[v for d in DOORS for v in (d - .67, d + .67)]})
    boxes = []
    for i, (left, right) in enumerate(zip(xs, xs[1:])):
        is_door = any(abs((left + right) / 2 - d) < .66 for d in DOORS)
        for k, (lo, hi) in enumerate(((.66, 3.12), (3.12, 3.75))):
            # The front cell is absent only at the clear entrance. The rear
            # cell and lintel close the occupied shell, not an overlay panel.
            for j, (near, far) in enumerate(((front, door_y), (door_y, back))):
                boxes.append({"key": f"lower-{i}-{j}-{k}",
                              "center": [(left + right)/2, (near + far)/2, (lo + hi)/2],
                              "size": [right-left, far-near, hi-lo], "material": "ivory",
                              "active": not (is_door and j == 0 and k == 0)})
    hosts = [{"slot": i, "position": [x, door_y, 0.0], "kind": "terrace-entry"}
             for i, x in enumerate(DOORS)]
    probes = []
    for i, x in enumerate(DOORS):
        # Between the relief panels, this line terminates at the front face
        # of the closed door leaf, 0.085 m ahead of its host.
        probes.extend([
            {"name": f"entry-{i}-real-recess", "origin": [x, front+.04, 1.6],
             "direction": [0,1,0], "distance": recess-.20, "expect": "clear", "output": "Body Shell"},
            {"name": f"entry-{i}-door", "origin": [x, front-.12, 1.6],
             "direction": [0,1,0], "distance": recess+.15, "expect": "hit", "output": "Geometry",
             "expected_position": [x, door_y-.085, 1.6]},
            {"name": f"entry-{i}-enclosure", "origin": [x, front-.12, 1.6],
             "direction": [0,1,0], "distance": recess+.20, "expect": "hit", "output": "Body Shell",
             "expected_position": [x, door_y, 1.6]},
            {"name": f"entry-{i}-bridge-end", "origin": [x, door_y-.15, 1.0],
             "direction": [0,0,-1], "distance": .5, "expect": "hit", "output": "Essential Structure",
             "expected_hit_z": .66},
        ])
    probes.extend([
        {"name": "sunken-area-open", "origin": [.20,-5.80,.40], "direction": [0,0,-1],
         "distance": 1.10, "expect": "clear", "output": "Geometry"},
        {"name": "sunken-area-floor", "origin": [.20,-5.80,-.65], "direction": [0,0,-1],
         "distance": .60, "expect": "hit", "output": "Geometry", "expected_hit_z": -1.0},
    ])
    return {"mode": mode, "mode_name": name, "body_boxes": boxes,
            "opening_hosts": hosts, "probes": probes,
            "entrance_recess": recess, "door_threshold_z": .66,
            "relations": ["The whole upper terrace and mansard stay fixed", "Bridge top meets every door threshold", "Front areas remain external voids"]}


def _upper(s):
    body = s.part("upper_body")
    body.box((0,0,7.2), (17.4,9.4,6.9), "brick")
    # Keep complete upper fenestration and the quiet rear face of the reference.
    for centre in CENTRES:
        for sill, height in ((4.28,1.76), (6.95,1.56), (9.15,1.08)):
            for offset in (-1.70,0.0,1.70):
                x = centre + offset
                s.window(x,-4.735,sill,1.10,height)
                _surround(s,x,-4.77,sill,1.10,height)
                s.window(x,4.735,sill,1.05,height,facade="back")
        for offset in (-1.15,1.15):
            x = centre + offset
            s.part("upper_essential").box((x,-4.16,11.78),(1.23,1.15,1.43),"ivory")
            s.window(x,-4.755,11.28,.90,1.05)
            s.part("roof").prism_x([(-4.84,12.48),(-4.84,12.61),(-3.52,12.84),(-3.52,12.70)],x-.70,x+.70,"roof")
    ornament = s.part("ornament")
    for z,height,depth in ((3.75,.20,.19),(10.47,.16,.20),(10.65,.20,.32)):
        for y in (-4.73,4.73):
            ornament.box((0,y,z),(17.50,depth,height),"ivory")
    for x in (-8.71,8.71):
        ornament.box((x,0,10.65),(.26,9.72,.20),"ivory")
    s.part("roof").prism_x([(-4.91,10.75),(-3.63,12.86),(0,13.30),(3.63,12.86),(4.91,10.75)],-8.78,8.78,"roof")
    for x in (-8.06,-2.90,2.90,8.06):
        s.part("upper_essential").box((x,2.65,13.40),(.82,.95,1.38),"brick_dark")
        ornament.box((x,2.65,14.07),(.96,1.09,.16),"stone")
        for y in (2.40,2.86):
            ornament.cylinder((x,y,14.33),.135,.38,"terracotta",segments=12)


def _fixed_lower(s):
    s.part("basement_body").box((0,0,-.17),(17.4,9.4,1.66),"brick_dark")
    site = s.part("site")
    site.box((0,-7.35,-.075),(18.1,1.1,.15),"stone")
    site.box((0,-5.80,-1.09),(17.85,2.20,.18),"stone_dark")
    site.box((0,-6.91,-.54),(17.85,.18,1.08),"stone")
    for x in (-8.83,8.83):
        site.box((x,-5.80,-.54),(.18,2.40,1.08),"stone")
    for x in (-2.9,2.9):
        site.box((x,-5.80,-.54),(.14,2.18,1.08),"stone_dark")
    site.box((0,4.97,-.08),(18.0,.54,.16),"stone")
    for centre, door_x in zip(CENTRES,DOORS):
        for offset in (.15,1.82):
            x = centre+offset
            s.window(x,-4.735,1.23,1.13,1.72)
            _surround(s,x,-4.77,1.23,1.13,1.72)
            s.window(x,-4.735,-.78,1.08,.90)
        for z in (1.05,1.48,1.91,2.34,2.77,3.20,3.59):
            intervals = [(centre-2.9,centre+2.9)] if z >= 3.12 else [(centre-2.9,door_x-.69),(door_x+.69,centre+2.9)]
            for left,right in intervals:
                s.part("ornament").box(((left+right)/2,-4.705,z),(right-left,.018,.022),"stone_dark")
        _railing(s,(centre-2.9,-6.98),(door_x-.82,-6.98),0.0)
        _railing(s,(door_x+.82,-6.98),(centre+2.9,-6.98),0.0)
        for step in range(3):
            height=(step+1)*.22
            s.part("stairs").box((door_x,-6.58+step*.35,height/2),(1.5,.35,height),"stone")
        for side in (-1,1):
            x=door_x+side*.72
            s.part("stairs").beam((x,-6.76,1.02),(x,-5.70,1.67),.045,.045,"metal")
            for y,zbase in ((-6.67,0.0),(-6.06,.44)):
                top=1.02+(y+6.76)*.65/1.06
                s.part("stairs").box((x,y,(zbase+top)/2),(.037,.037,top-zbase),"metal")
    _railing(s,(-8.82,-6.98),(-8.82,-4.76),0.0)
    _railing(s,(8.82,-6.98),(8.82,-4.76),0.0)


def build_assets(s):
    _upper(s)
    _fixed_lower(s)
    specs = {key:{"stream": "Body" if key in ("upper_body","basement_body") else "Essential" if key in ("upper_essential","essential","stairs","site") else "Surface",
                  "domain":"fixed", "slot":None, "modes":[0,1,2]} for key in s.parts}
    # Host parts are created in a temporary study so door/window helpers keep
    # their semantic grouping without selecting arbitrary vertex ranges.
    from .mesh import Study
    for mode in MODES:
        depth=MODES[mode][1]
        door_y=-4.7+depth
        bridge_start=-5.885  # overlap the third step; no airborne gap.
        bridge_end=door_y+.08
        for slot in range(3):
            detail=Study("door","Door","houses","BR")
            detail.door(0,0,.66,1.10,2.20)
            ornament=detail.part("portal")
            # Outer architrave stays at the original street wall; local Y
            # accounts for the moving door anchor.
            for x in (-.62,.62):
                ornament.box((x,-depth-.03,1.88),(.15,.18,2.44),"stone")
            ornament.box((0,-depth-.04,3.10),(1.48,.25,.18),"stone")
            detail.part("windows").box((0,-.01,2.99),(1.10,.035,.23),"glass")
            for x in (-.37,0,.37):
                detail.part("windows").box((x,-.04,2.99),(.025,.04,.23),"ivory")
            essential=detail.part("bridge")
            essential.box((0,(bridge_start+bridge_end)/2-door_y,.58),(1.50,bridge_end-bridge_start,.16),"stone")
            for side in (-1,1):
                x=side*.72
                essential.beam((x,-5.70-door_y,1.67),(x,-.18,1.67),.045,.045,"metal")
                for y in (-5.55,door_y-.24):
                    essential.box((x,y-door_y,1.165),(.037,.037,1.01),"metal")
            for role,mesh in detail.parts.items():
                key=f"mode{mode}_entry{slot}_{role}"
                s.parts[key]=mesh
                specs[key]={"stream":"Essential" if role=="bridge" else "Surface", "domain":"host", "slot":slot, "modes":[mode]}
    s.meta["adaptation"]="Three legal entrance depths; actual lower-shell opening, joined raised bridge and open sunken front area; no interior or framework variation."
    return specs
