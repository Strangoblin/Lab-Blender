"""Live, reference-derived house grammars for the second PCG batch.

The reusable assets are individual exposed facade cells and roof boundary
patterns. No complete reference building is instanced or scaled. All bay and
floor repetition, high/low hierarchy, roof junctions and attachments evaluate
in Geometry Nodes; this module has no disk, handler or file-loading side effect.
"""
import json
import math

import bpy

import pcg_batch2_core_v2 as C


def add(g, a, b, label=None):
    return g.math('ADD', a, b, label)


def sub(g, a, b, label=None):
    return g.math('SUBTRACT', a, b, label)


def mul(g, a, b, label=None):
    return g.math('MULTIPLY', a, b, label)


def div(g, a, b, label=None):
    return g.math('DIVIDE', a, b, label)


def neg(g, a):
    return mul(g, a, -1.)


def _vector(g, value):
    return g.vector(*value) if isinstance(value, (list, tuple)) else value


def _floor(g, value, label):
    return g.math('FLOOR', value, label=label)


def _count(g, length, spacing, minimum=1, maximum=8, label='Facade bays'):
    return C.clamp(g, _floor(g, add(g, div(g, length, spacing), .5), label),
                   minimum, maximum, label)


def _choice(g, seed, channel, count):
    return _floor(g, C.random(g, seed, channel, 0., float(count) - .00001),
                  'Coherent grammar decision ' + str(channel))


def _box(g, mats, key, size, center, label):
    return C.box(g, mats, key, size=size, center=center, label=label)


def _beam(g, mats, key, a, b, width=.09, label='Supported timber member'):
    av, bv = _vector(g, a), _vector(g, b)
    delta = g.node('ShaderNodeVectorMath', label + ' direction', operation='SUBTRACT')
    g.put(delta, 0, bv); g.put(delta, 1, av)
    length = g.node('ShaderNodeVectorMath', label + ' length', operation='LENGTH')
    g.put(length, 0, delta.outputs['Vector'])
    midpoint = g.node('ShaderNodeVectorMath', label + ' midpoint', operation='ADD')
    g.put(midpoint, 0, av); g.put(midpoint, 1, bv)
    half = g.node('ShaderNodeVectorMath', label + ' halfway', operation='SCALE')
    g.put(half, 0, midpoint.outputs['Vector']); g.put(half, 'Scale', .5)
    align = g.node('FunctionNodeAlignEulerToVector', label + ' orientation', axis='Z')
    g.put(align, 'Vector', delta.outputs['Vector'])
    beam = _box(g, mats, key, (width, width, length.outputs['Value']),
                (0., 0., 0.), label)
    return C.transform(g, beam, translation=half.outputs['Vector'],
                       rotation=align.outputs['Rotation'], label=label + ' placed')


def _cylinder(g, mats, key, radius, depth, center, label):
    node = g.node('GeometryNodeMeshCylinder', label, fill_type='NGON')
    g.put(node, 'Vertices', 10)
    g.put(node, 'Radius', radius); g.put(node, 'Depth', depth)
    geometry = g.material(node.outputs['Mesh'], mats[key], label + ' material')
    return C.transform(g, geometry, translation=_vector(g, center), label=label + ' anchor')


def _roof_assets(collection, mats, prefix):
    """Small normalized roof solids; no facade or complete-building geometry."""
    vertices = [(-.5,-.5,-.06),(.5,-.5,-.06),(.5,.5,-.06),(-.5,.5,-.06),
                (-.5,-.5,1.),(.5,-.5,0.),(.5,.5,0.),(-.5,.5,1.)]
    shed = C.template(collection, mats, prefix + '_ShedBoundary', vertices,
                      [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                       (2,3,7,6),(3,0,4,7)], [1,1,0,0,0,0])
    # A cross-gable boundary has separate roof and rendered end material slots.
    gable = C.template(collection, mats, prefix + '_CrossGableBoundary',
                       [(-.5,-.5,0.),(.5,-.5,0.),(.5,.5,0.),(-.5,.5,0.),
                        (0.,-.5,1.),(0.,.5,1.)],
                       [(3,2,1,0),(0,4,5,3),(4,1,2,5),(0,1,4),(3,5,2)],
                       [1,1,1,8,8])
    # Ridge endpoints are semantic coefficients, recomputed below, not scaled
    # from an accepted complete hip roof.
    hip = C.template(collection, mats, prefix + '_HipBoundary',
                     [(-.5,-.5,0.),(.5,-.5,0.),(.5,.5,0.),(-.5,.5,0.),
                      (-.2,0.,1.),(.2,0.,1.)],
                     [(3,2,1,0),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)],
                     [1]*5)
    return shed, gable, hip


def _hip(g, obj, width, depth, eave, rise, y=0.):
    """Hip ridge is W/2-D/2; supported inputs keep a positive X ridge."""
    info = g.node('GeometryNodeObjectInfo', 'Hip roof boundary pattern', transform_space='ORIGINAL')
    g.put(info, 'Object', obj); g.put(info, 'As Instance', False)
    position = g.node('GeometryNodeInputPosition', 'Hip semantic vertex')
    xyz = g.split(position.outputs['Position'])
    ridge_vertex = g.math('GREATER_THAN', xyz['Z'], .5)
    ridge_x = sub(g, mul(g, width, .5), mul(g, depth, .5), 'Recomputed hip ridge half length')
    sign = g.switch('FLOAT', g.math('GREATER_THAN', xyz['X'], 0.), -1., 1.)
    x = g.switch('FLOAT', ridge_vertex, mul(g, xyz['X'], width), mul(g, sign, ridge_x))
    node = g.node('GeometryNodeSetPosition', 'Parametric hip exterior')
    g.put(node, 'Geometry', info.outputs['Geometry'])
    g.put(node, 'Position', g.vector(x, add(g, mul(g, xyz['Y'], depth), y),
                                   add(g, eave, mul(g, xyz['Z'], rise))))
    return node.outputs['Geometry']


def _facade(g, collection, mats, length, fh, floors, bays, origin, angle=0.,
            opening=(.17,.83,.28,.85), door_index=None, kind='window',
            door_opening=(.28,.72,.08,.867), label='House facade'):
    return C.facade(g, collection, mats, length, fh, floors, bays,
                    origin=origin, angle=angle, kind=kind,
                    door_index=door_index, opening=opening,
                    door_opening=door_opening, label=label)


def _record(g, constraints, states):
    g.tree['pcg2_characteristic_constraints'] = json.dumps(constraints, ensure_ascii=False)
    g.tree['pcg2_structure_options'] = json.dumps(states, ensure_ascii=False)
    g.tree['pcg2_asset_policy'] = 'Exposed facade cells and semantic roof boundaries; no complete building instances'


def _stable_contact_shell(g, geometry, label):
    """Normalize rotation noise before exact unions at coplanar wing contacts.

    Facade rotations by pi can leave nominally identical exterior planes a
    fraction of a micron apart. A ten-micron coordinate grid preserves the
    exterior while making those shared planes exactly coincident.
    """
    position=g.node('GeometryNodeInputPosition',label+' coordinates')
    xyz=g.split(position.outputs['Position'])
    coords=[div(g,g.math('ROUND',mul(g,xyz[i],100000.)),100000.) for i in range(3)]
    setpos=g.node('GeometryNodeSetPosition',label+' precise contact planes')
    g.put(setpos,'Geometry',geometry);g.put(setpos,'Position',g.vector(*coords))
    return C.weld(g,[setpos.outputs['Geometry']],label=label+' precise contact weld')


def build_l_court(collection, mats):
    g = C.graph(0)
    p = C.parameters(g, 0)
    w, d, fh = p['w'], p['d'], p['fh']
    floors = C.clamp(g, p['floors'], 2, 3, 'High wing two or three storeys')
    height = mul(g, fh, floors)
    lowheight = mul(g, fh, 1.12, 'Subordinate garden-room eave')
    arm = mul(g, w, .39, 'Fixed high wing width')
    return_depth = mul(g, d, .335, 'Fixed garden return depth')
    xmin, xmax, ymin, ymax = neg(g, mul(g,w,.5)), mul(g,w,.5), neg(g,mul(g,d,.5)), mul(g,d,.5)
    innerx, innery = add(g,xmin,arm), sub(g,ymax,return_depth)
    courtw, courtd = sub(g,w,arm), sub(g,d,return_depth)
    mainx, returnx = add(g,xmin,mul(g,arm,.5)), add(g,innerx,mul(g,courtw,.5))
    returny = add(g,innery,mul(g,return_depth,.5))
    grammar = C.structure_choice(g, 0)
    flat = g.math('COMPARE', grammar, 1)
    canopy_deep = g.math('COMPARE', grammar, 2)
    overhang = g.switch('FLOAT', canopy_deep, .40, .98, 'Shallow or deep coordinated roof eaves')
    verandaw = g.switch('FLOAT', canopy_deep, .90, 1.65, 'Garden sash engawa depth')
    pitchedrise = g.switch('FLOAT', canopy_deep,
                           C.clamp(g,p['rise'],.65,1.05,'Thin domestic shed rise'),
                           C.clamp(g,mul(g,p['rise'],1.45),1.2,1.65,'Deep-eave high shed rise'))
    mainrise = g.switch('FLOAT', flat, pitchedrise, .12)
    lowrise = g.switch('FLOAT', flat,
                       g.math('MINIMUM',mul(g,mainrise,.43),mul(g,fh,.15)), .06)
    desired_bays=C.clamp(g,p['units'],2,5,'Garden sash logical opening groups')
    gardenbays=g.math('MINIMUM',desired_bays,_count(g,courtd,1.9,2,5,'Garden opening capacity'))
    returnbays=g.math('MINIMUM',desired_bays,_count(g,courtw,1.9,2,5,'Low-wing opening capacity'))
    outerbays = _count(g,d,3.0,2,6,'Restrained outside window bays')
    upperfloors = sub(g,floors,1)
    walls=[]; details=[]; hosts=[]
    def face(*args, **kw):
        wall,detail,host = _facade(g,collection,mats,*args,**kw)
        walls.append(wall); details.append(detail); hosts.append(host)
    # Core facade cells start at the left endpoint and face -Y; rotations
    # preserve this boundary winding around the actual L occupancy.
    face(arm,fh,floors,2,(xmin,ymin,0.), opening=(.35,.65,.30,.88),
         door_index=0,door_opening=(.28,.72,.12,.867),
         label='Private street entry and upper slit windows')
    face(d,fh,floors,outerbays,(xmin,ymax,0.),angle=-math.pi/2,
         opening=(.25,.75,.38,.79),label='Main wing quiet outer west facade')
    face(arm,fh,floors,2,(innerx,ymax,0.),angle=math.pi,
         opening=(.20,.80,.28,.83),label='Main wing back facade')
    face(courtd,fh,1,gardenbays,(innerx,ymin,0.),angle=math.pi/2,
         opening=(.10,.90,.12,.91),label='Ground garden timber sliding sash')
    face(courtd,fh,upperfloors,gardenbays,(innerx,ymin,fh),angle=math.pi/2,
         opening=(.20,.80,.34,.83),label='Upper court-facing casements')
    # The main and low shells are independently closed before native union.
    # A blank contact zone avoids trapped recessed-window pockets at the join;
    # the upper face begins at the regular floor datum and its opening remains
    # above the low roof, so union cleanly removes only the hidden boundary.
    face(return_depth,fh,1,1,(innerx,innery,0.),angle=math.pi/2,
         kind='blank',label='Blank lower wing contact boundary')
    normal_contact = _facade(g,collection,mats,return_depth,fh,upperfloors,1,
                            (innerx,innery,fh),angle=math.pi/2,
                            opening=(.27,.73,.37,.86),label='Pitched high wing above lower roof')
    # All cell perimeter vertices stay on the standard floor datums, including
    # the contact edge beside the garden facade. Changing the perimeter to the
    # slab datum would introduce T-junctions before the exterior union.
    # A 12-40 mm threshold step bridges the slab to the recessed access door.
    accessdatum=add(g,lowheight,.12,'Terrace slab top and door threshold')
    terrace_contact = _facade(g,collection,mats,return_depth,fh,1,1,
                             (innerx,innery,fh),angle=math.pi/2,door_index=0,
                             door_opening=(.20,.80,.17,.86),
                             label='Garden roof terrace access door')
    top_contact = _facade(g,collection,mats,return_depth,fh,1,1,
                         (innerx,innery,mul(g,fh,2.)),angle=math.pi/2,
                         opening=(.27,.73,.37,.86),label='Optional third-floor terrace contact window')
    for index,target in enumerate((walls,details,hosts)):
        contact_top=g.switch('GEOMETRY',g.math('GREATER_THAN',floors,2.5),
                             None,top_contact[index],'Optional third-floor terrace contact wall')
        terrace=g.join([terrace_contact[index],contact_top])
        target.append(g.switch('GEOMETRY',flat,normal_contact[index],terrace,
                               'Coordinated upper contact facade and terrace access'))
    mainwalls=list(walls)
    walls=[]
    face(courtw,lowheight,1,returnbays,(innerx,innery,0.),
         opening=(.10,.90,.12/1.12,.80),label='Garden return broad timber sash below return canopy')
    face(return_depth,lowheight,1,1,(xmax,innery,0.),angle=math.pi/2,
         opening=(.27,.73,.33,.80),label='Garden-room outer east window')
    face(courtw,lowheight,1,_count(g,courtw,3.,2,4),(xmax,ymax,0.),angle=math.pi,
         opening=(.27,.73,.35,.80),label='Garden-room restrained north windows')
    face(return_depth,lowheight,1,1,(innerx,ymax,0.),angle=-math.pi/2,
         kind='blank',label='Garden return blank wing contact boundary')
    mainbody=C.close_shell(g,mainwalls,height,label='Closed high-wing exposed boundary')
    lowbody=C.close_shell(g,walls,lowheight,label='Closed garden-return boundary')
    mainbody=_stable_contact_shell(g,mainbody,'High-wing numerical contact normalization')
    lowbody=_stable_contact_shell(g,lowbody,'Low-wing numerical contact normalization')
    body=C.weld(g,[C.union(g,[mainbody,lowbody],
                          label='Stepped L exterior union removes hidden wing contacts')],
                label='Weld numerical seam fragments of the L union')
    shed,_,_ = _roof_assets(collection,mats,'PCG2_LHouse')
    mainroof = C.deform(g,shed,x=add(g,arm,mul(g,overhang,2)),y=add(g,d,mul(g,overhang,2)),
                        z=mainrise,translation=g.vector(mainx,0.,height),label='Main thin single-pitch roof')
    lowroof = C.deform(g,shed,x=add(g,return_depth,mul(g,overhang,2)),
                       y=add(g,courtw,mul(g,overhang,2)),z=lowrise,
                       label='Lower garden single-pitch roof')
    lowroof = C.transform(g,lowroof,translation=g.vector(returnx,returny,lowheight),
                          rotation=(0.,0.,-math.pi/2),label='Return roof falls toward open court')
    flatmain=_box(g,mats,'roof',(add(g,arm,.24),add(g,d,.24),.16),
                  (mainx,0.,add(g,height,.04)),'High-wing true flat roof slab')
    flatlow=_box(g,mats,'roof',(add(g,courtw,.16),add(g,return_depth,.16),.16),
                 (returnx,returny,add(g,lowheight,.04)),'Garden-wing roof terrace slab')
    essential=[g.switch('GEOMETRY',flat,mainroof,flatmain,'Main pitched or flat roof'),
               g.switch('GEOMETRY',flat,lowroof,flatlow,'Lower pitched roof or terrace')]
    terrace_rails=[]
    thresholdheight=sub(g,mul(g,fh,1.17),accessdatum)
    terrace_rails.append(_box(g,mats,'trim',(.34,mul(g,return_depth,.60),add(g,thresholdheight,.04)),
                             (add(g,innerx,.10),returny,add(g,accessdatum,sub(g,mul(g,thresholdheight,.5),.02))),
                             'Supported terrace access threshold step'))
    terraceparapet=.80
    terracecenter=add(g,accessdatum,terraceparapet*.5)
    # Only the three free garden-wing edges receive a parapet. The contact
    # edge at innerx stays open for the roof access door.
    for yy in (add(g,innery,.02),sub(g,ymax,.02)):
        terrace_rails.append(_box(g,mats,'wall',(courtw,.16,terraceparapet),
                                 (returnx,yy,terracecenter),'Terrace long-edge supported parapet'))
    terrace_rails.append(_box(g,mats,'wall',(.16,return_depth,terraceparapet),
                             (sub(g,xmax,.02),returny,terracecenter),'Terrace far-end parapet'))
    for xx in (add(g,xmin,.03),sub(g,innerx,.03)):
        terrace_rails.append(_box(g,mats,'wall',(.14,d,.48),
                                 (xx,0.,add(g,height,.36)),'High-wing flat-roof parapet'))
    for yy in (add(g,ymin,.03),sub(g,ymax,.03)):
        terrace_rails.append(_box(g,mats,'wall',(arm,.14,.48),
                                 (mainx,yy,add(g,height,.36)),'High-wing flat-roof end parapet'))
    essential.append(g.switch('GEOMETRY',flat,None,g.join(terrace_rails),
                              'Flat-roof terrace and high-wing parapets'))
    decktop=mul(g,fh,.12,'Sash sill equals engawa top')
    deckz=sub(g,decktop,.10)
    # An L-shaped strip, never a complete courtyard slab.
    essential.append(_box(g,mats,'wood',(verandaw,courtd,.20),
                          (add(g,innerx,mul(g,verandaw,.5)),add(g,ymin,mul(g,courtd,.5)),deckz),'Main engawa'))
    essential.append(_box(g,mats,'wood',(sub(g,courtw,verandaw),verandaw,.20),
                          (add(g,innerx,add(g,verandaw,mul(g,sub(g,courtw,verandaw),.5))),
                           sub(g,innery,mul(g,verandaw,.5)),deckz),'Return engawa'))
    garden_canopy_z=mul(g,fh,.985)
    canopylength=sub(g,courtd,.24)
    essential.append(_box(g,mats,'roof',(add(g,verandaw,.30),canopylength,.14),
                          (add(g,innerx,mul(g,verandaw,.48)),add(g,ymin,mul(g,courtd,.5)),garden_canopy_z),
                          'Ground garden supported canopy'))
    essential.append(_box(g,mats,'wood',(.11,canopylength,.17),
                          (add(g,innerx,sub(g,verandaw,.02)),add(g,ymin,mul(g,courtd,.5)),sub(g,garden_canopy_z,.12)),
                          'Canopy continuous garden-side beam'))
    # Three posts remain inside the supported deck; roof/canopy elevations are
    # derived together and never protrude through the upper-window aperture.
    postheight=sub(g,garden_canopy_z,decktop)
    for t in (.10,.52,.92):
        essential.append(_box(g,mats,'wood',(.105,.105,postheight),
                              (add(g,innerx,sub(g,verandaw,.06)),add(g,ymin,mul(g,courtd,t)),
                               add(g,decktop,mul(g,postheight,.5))),'Supported engawa post'))
    # The deep-eave family completes the L-shaped covered walk on the return
    # wing. It remains below the high-wing second-floor window sill.
    returncanopywidth=sub(g,courtw,verandaw)
    returncanopycenter=add(g,innerx,add(g,verandaw,mul(g,returncanopywidth,.5)))
    returncanopy=[_box(g,mats,'roof',(returncanopywidth,add(g,verandaw,.30),.14),
                       (returncanopycenter,sub(g,innery,mul(g,verandaw,.48)),garden_canopy_z),
                       'Deep-eave return engawa canopy'),
                  _box(g,mats,'wood',(returncanopywidth,.11,.17),
                       (returncanopycenter,sub(g,innery,sub(g,verandaw,.02)),sub(g,garden_canopy_z,.12)),
                       'Return canopy supported outer beam')]
    for t in (.14,.54,.92):
        returncanopy.append(_box(g,mats,'wood',(.105,.105,postheight),
                                 (add(g,innerx,add(g,verandaw,mul(g,returncanopywidth,t))),
                                  sub(g,innery,sub(g,verandaw,.06)),add(g,decktop,mul(g,postheight,.5))),
                                 'Return engawa supported timber post'))
    essential.append(g.switch('GEOMETRY',canopy_deep,None,g.join(returncanopy),
                              'Deep-eave complete L-shaped covered engawa'))
    rafter=_box(g,mats,'wood',(add(g,verandaw,.23),.075,.14),
                (add(g,innerx,mul(g,verandaw,.48)),0.,sub(g,garden_canopy_z,.12)), 'Broad canopy rafter')
    rafters=_count(g,canopylength,.90,4,16,'Garden canopy timber rhythm')
    details.append(C.repeat(g,rafter,rafters,offset=g.vector(y=div(g,canopylength,sub(g,rafters,1))),
                            start=g.vector(y=add(g,ymin,.12)),label='Repeated exposed canopy rafters'))
    board=_box(g,mats,'metal',(.012,canopylength,.012),
               (0.,add(g,ymin,mul(g,courtd,.5)),add(g,decktop,.009)),'Engawa board joint')
    details.append(C.repeat(g,board,5,offset=g.vector(x=div(g,verandaw,5)),
                            start=g.vector(x=add(g,innerx,.10)),label='Broad engawa board seams'))
    # Garden sash light positions vary in the surface layer while their whole
    # opening, wall boundary, deck and installation hosts stay identical.
    sashdivision=C.random(g,g.inp.outputs['Surface Seed'],1201,.30,.37)
    mainbw=div(g,courtd,gardenbays)
    lowbw=div(g,courtw,returnbays)
    for ratio in (sashdivision,sub(g,1.,sashdivision)):
        mainmullion=_box(g,mats,'wood',(.10,.055,mul(g,fh,.79)),
                         (add(g,innerx,.055),add(g,ymin,mul(g,mainbw,add(g,.10,mul(g,ratio,.80)))),
                          mul(g,fh,.515)), 'Garden sliding sash light division')
        details.append(C.repeat(g,mainmullion,gardenbays,offset=g.vector(y=mainbw),
                                label='Variable broad garden sliding lights'))
        lowmullion=_box(g,mats,'wood',(.055,.10,mul(g,lowheight,.80-.12/1.12)),
                        (add(g,innerx,mul(g,lowbw,add(g,.10,mul(g,ratio,.80)))),sub(g,innery,.055),
                         mul(g,lowheight,(.80+.12/1.12)/2)), 'Return sliding sash light division')
        details.append(C.repeat(g,lowmullion,returnbays,offset=g.vector(x=lowbw),
                                label='Variable broad return sliding lights'))
    entryx=add(g,xmin,mul(g,arm,.25))
    essential.append(_box(g,mats,'roof',(1.55,1.0,.12),(entryx,sub(g,ymin,.37),mul(g,fh,.94)), 'Genkan entry canopy'))
    essential.append(_box(g,mats,'base',(1.50,1.0,.12),(entryx,sub(g,ymin,.38),sub(g,decktop,.06)), 'Genkan entry landing'))
    essential.append(_box(g,mats,'base',(1.32,.46,mul(g,decktop,.48)),
                          (entryx,sub(g,ymin,.85),mul(g,decktop,.24)), 'Genkan lower step'))
    essential.append(_box(g,mats,'base',(.40,1.40,mul(g,decktop,.48)),
                          (add(g,innerx,add(g,verandaw,.15)),add(g,ymin,mul(g,courtd,.33)),mul(g,decktop,.24)),
                          'Garden step alongside engawa'))
    essential.append(_box(g,mats,'base',(1.8,.40,mul(g,decktop,.48)),
                          (add(g,innerx,mul(g,courtw,.65)),sub(g,innery,add(g,verandaw,.15)),mul(g,decktop,.24)),
                          'Return engawa garden step'))
    privacyx=add(g,xmin,mul(g,arm,.66))
    slat=_box(g,mats,'wood',(.075,.13,mul(g,fh,.82)),
              (0.,sub(g,ymin,.09),mul(g,fh,.48)), 'Genkan timber privacy slat')
    slatpitch=C.random(g,g.inp.outputs['Surface Seed'],1202,.155,.205)
    details.append(C.repeat(g,slat,5,offset=g.vector(x=slatpitch),start=g.vector(x=sub(g,privacyx,mul(g,slatpitch,2))),
                            label='Street entry privacy screen'))
    for xx,yy,hh in ((xmin,add(g,ymin,.10),height),(xmin,sub(g,ymax,.10),height),
                     (sub(g,xmax,.05),sub(g,ymax,.08),lowheight)):
        details.append(_cylinder(g,mats,'metal',.041,sub(g,hh,.30),
                                 (add(g,xx,.035),yy,add(g,.30,mul(g,sub(g,hh,.30),.5))),
                                 'Outer corner rainwater pipe'))
    _record(g,['Continuous L occupancy and empty open court',
               'Two or three-storey main wing, subordinate single-storey garden return',
               'Garden sash sill and engawa share 0.12*floor-height datum',
               'Low roof lies below high-wing rear window sill',
               'Garden/opening, street/entry and outside/window roles are distinct'],
            ['Thin single-pitch roof pair and shallow garden canopy',
             'True flat roofs with garden-wing terrace parapets and access door',
             'High single-pitch roof pair, deep eaves and complete L-shaped covered engawa'])
    return C.finish(g,0,body,g.join(essential,'Coherent high-low roof and engawa'),
                    g.join(details,'Timber openings screens and drainage'),g.join(hosts,'L-house installation hosts'),
                    state={'roof':grammar,'structure_variant':grammar,'wing_width':arm,'return_depth':return_depth,
                           'high_height':height,'low_height':lowheight,'court_width':courtw,
                           'court_depth':courtd,'engawa_top':decktop,'floors':floors})


def build_semi_detached(collection, mats):
    """Three coherent exterior grammars share one fixed paired-house domain."""
    g=C.graph(3)
    p=C.parameters(g,3)
    w,fh=p['w'],p['fh']
    d=C.clamp(g,p['d'],7.,mul(g,w,.80),'Fixed paired depth compatible with hip ridge')
    floors=C.clamp(g,p['floors'],2,3,'Shared paired-house storeys')
    height=mul(g,fh,floors)
    baywidth=mul(g,w,.2525,'Fixed paired front bay width')
    baycenter=mul(g,w,.2835,'Fixed mirrored bay centre')
    projection=mul(g,d,.1325,'Fixed available front bay projection')
    halfw,halfd=mul(g,w,.5),mul(g,d,.5)
    xmin,xmax,yfront,yback=neg(g,halfw),halfw,neg(g,halfd),halfd
    ymain=add(g,yfront,projection)
    maindepth=sub(g,d,projection)
    roofy=mul(g,projection,.5)
    halfbay=mul(g,baywidth,.5)
    b0,b1=sub(g,neg(g,baycenter),halfbay),add(g,neg(g,baycenter),halfbay)
    b2,b3=sub(g,baycenter,halfbay),add(g,baycenter,halfbay)
    middlegap=sub(g,b2,b1)
    entrypitch=mul(g,middlegap,.5)
    grammar=C.structure_choice(g,3)
    flatfront=g.math('COMPARE',grammar,1)
    actualprojection=g.switch('FLOAT',flatfront,projection,0.)
    mainrise=C.clamp(g,p['rise'],1.65,2.65,'British shared pitched-roof rise')
    gablerise=mul(g,mainrise,.78)
    sidebays=_count(g,maindepth,2.85,2,5,'Fixed quiet side facade bays')
    rearbays=_count(g,halfw,2.8,2,4,'Each dwelling rear facade bays')
    rearpitch=div(g,halfw,rearbays)
    baysurface=_choice(g,g.inp.outputs['Surface Seed'],3200,3)
    transomratio=C.random(g,g.inp.outputs['Surface Seed'],3202,.67,.77)
    shed,gable,hip=_roof_assets(collection,mats,'PCG2V2_Semi')
    roofwidth=add(g,w,.60);roofdepth=add(g,maindepth,.60)
    roofmain=_hip(g,hip,roofwidth,roofdepth,height,mainrise,y=roofy)
    topdeck=mul(g,fh,.08,'Mirrored door sill and entry landing top')

    def variant(mode):
        walls=[];details=[];hosts=[];essential=[]
        def face(*args,**kw):
            kw['label']='Semi state '+str(mode)+' '+kw.get('label','facade')
            wall,detail,host=_facade(g,collection,mats,*args,**kw)
            walls.append(wall);details.append(detail);hosts.append(host)
        # All states keep exactly the same main rectangle, paired entry
        # anchors and floor datums. Bay occupation is an exterior attachment
        # selected by the middle layer rather than a new framework.
        face(sub(g,b0,xmin),fh,floors,1,(xmin,ymain,0.),opening=(.39,.61,.38,.80),
             label='Left street margin')
        if mode==0:
            face(projection,fh,floors,1,(b0,ymain,0.),angle=-math.pi/2,
                 opening=(.23,.77,.28,.86),label='Left full-height bay outer cheek')
            face(baywidth,fh,floors,1,(b0,yfront,0.),opening=(.10,.90,.27,.87),
                 label='Left full-height projecting broad casement')
            face(projection,fh,floors,1,(b1,yfront,0.),angle=math.pi/2,
                 opening=(.23,.77,.28,.86),label='Left full-height bay inner cheek')
        elif mode==1:
            face(baywidth,fh,floors,1,(b0,ymain,0.),opening=(.18,.82,.30,.86),
                 label='Left flat-front sash group')
        else:
            face(baywidth,fh,1,1,(b0,ymain,0.),kind='blank',
                 label='Left ground bay blank main contact')
            face(baywidth,fh,sub(g,floors,1),1,(b0,ymain,fh),
                 opening=(.18,.82,.30,.86),label='Left upper flat-front sash group')
        face(entrypitch,fh,floors,1,(b1,ymain,0.),door_index=0,
             opening=(.23,.77,.32,.86),label='Left independent recessed entry')
        face(entrypitch,fh,floors,1,(add(g,b1,entrypitch),ymain,0.),door_index=0,
             opening=(.23,.77,.32,.86),label='Right independent recessed entry')
        if mode==0:
            face(projection,fh,floors,1,(b2,ymain,0.),angle=-math.pi/2,
                 opening=(.23,.77,.28,.86),label='Right full-height bay inner cheek')
            face(baywidth,fh,floors,1,(b2,yfront,0.),opening=(.10,.90,.27,.87),
                 label='Right full-height projecting broad casement')
            face(projection,fh,floors,1,(b3,yfront,0.),angle=math.pi/2,
                 opening=(.23,.77,.28,.86),label='Right full-height bay outer cheek')
        elif mode==1:
            face(baywidth,fh,floors,1,(b2,ymain,0.),opening=(.18,.82,.30,.86),
                 label='Right flat-front sash group')
        else:
            face(baywidth,fh,1,1,(b2,ymain,0.),kind='blank',
                 label='Right ground bay blank main contact')
            face(baywidth,fh,sub(g,floors,1),1,(b2,ymain,fh),
                 opening=(.18,.82,.30,.86),label='Right upper flat-front sash group')
        face(sub(g,xmax,b3),fh,floors,1,(b3,ymain,0.),opening=(.39,.61,.38,.80),
             label='Right street margin')
        face(maindepth,fh,floors,sidebays,(xmax,ymain,0.),angle=math.pi/2,
             opening=(.26,.74,.35,.83),label='Right quiet side facade')
        face(halfw,fh,floors,rearbays,(xmax,yback,0.),angle=math.pi,
             opening=(.21,.79,.30,.84),door_index=sub(g,rearbays,1),
             label='Right garden casements and rear entry')
        face(halfw,fh,floors,rearbays,(0.,yback,0.),angle=math.pi,
             opening=(.21,.79,.30,.84),door_index=0,
             label='Left garden casements and rear entry')
        face(maindepth,fh,floors,sidebays,(xmin,yback,0.),angle=-math.pi/2,
             opening=(.26,.74,.35,.83),label='Left quiet side facade')
        mainbody=C.close_shell(g,walls,height,label='Semi state '+str(mode)+' closed paired exterior')
        if mode==2:
            baybodies=[]
            # Give the hidden blank contact a real 20 mm overlap with the
            # main volume. An exactly tangent coplanar contact can remain
            # three separate closed components under the native Boolean.
            contactback=add(g,ymain,.02,'Low-bay hidden contact overlap')
            contactdepth=add(g,projection,.02,'Low-bay supported union depth')
            for start,end in ((b0,b1),(b2,b3)):
                walls=[]
                face(contactdepth,fh,1,1,(start,contactback,0.),angle=-math.pi/2,
                     opening=(.23,.77,.28,.86),label='Ground bay left cheek')
                face(baywidth,fh,1,1,(start,yfront,0.),opening=(.10,.90,.27,.87),
                     label='Single-storey projecting broad casement')
                face(contactdepth,fh,1,1,(end,yfront,0.),angle=math.pi/2,
                     opening=(.23,.77,.28,.86),label='Ground bay right cheek')
                face(baywidth,fh,1,1,(end,contactback,0.),angle=math.pi,kind='blank',
                     label='Ground bay blank rear contact')
                baybody=C.close_shell(g,walls,fh,label='Closed one-storey bay attachment')
                baybodies.append(_stable_contact_shell(g,baybody,'Low-bay numerical contact normalization'))
            mainbody=_stable_contact_shell(g,mainbody,'Paired main-shell numerical contact normalization')
            body=C.weld(g,[C.union(g,[mainbody,*baybodies],
                                   label='Ground-only bay union removes hidden contacts')],
                        label='Ground-only bay seam weld')
        else:
            body=mainbody
        roofpieces=[roofmain]
        if mode==0:
            crossdepth=add(g,projection,add(g,mul(g,maindepth,.43),.45))
            crossy=add(g,sub(g,yfront,.30),mul(g,crossdepth,.5))
            gablewidth=add(g,baywidth,.48)
            for sign in (-1.,1.):
                roofpieces.append(C.deform(g,gable,x=gablewidth,y=crossdepth,z=gablerise,
                                           translation=g.vector(mul(g,baycenter,sign),crossy,height),
                                           label='Double-height bay aligned cross-gable roof'))
            essential.append(C.union(g,roofpieces,label='Shared hip and paired front-gable roof union'))
        else:
            essential.append(roofmain)
        porchdepth=(.88,1.45,1.14)[mode]
        porchwidth=g.math('MINIMUM',entrypitch,1.65)
        for sign in (-1.,1.):
            cx=mul(g,baycenter,sign)
            entryx=mul(g,entrypitch,sign*.5)
            porchtop=mul(g,fh,.96)
            porchcenter=sub(g,ymain,mul(g,porchdepth,.43))
            essential.append(_box(g,mats,'roof',(porchwidth,porchdepth,.13),
                                  (entryx,porchcenter,porchtop),'Paired entrance canopy'))
            # The flat-front state makes the entrance volume legible through
            # two deep supported porches, while keeping the actual doors clear.
            pierheight=sub(g,sub(g,porchtop,.065),sub(g,topdeck,.02))
            pieroffset=g.math('MINIMUM',mul(g,porchwidth,.42),mul(g,entrypitch,.43))
            piery=sub(g,ymain,mul(g,porchdepth,.78))
            for edge in (-1.,1.):
                essential.append(_box(g,mats,'trim',(.15,.21,pierheight),
                                      (add(g,entryx,mul(g,pieroffset,edge)),piery,
                                       add(g,sub(g,topdeck,.02),mul(g,pierheight,.5))),
                                      'Ground-supported paired porch pier'))
            landingdepth=add(g,porchdepth,.12)
            essential.append(_box(g,mats,'base',(g.math('MINIMUM',entrypitch,1.60),landingdepth,.12),
                                  (entryx,sub(g,ymain,mul(g,landingdepth,.46)),sub(g,topdeck,.06)),
                                  'Paired porch landing'))
            essential.append(_box(g,mats,'base',(g.math('MINIMUM',entrypitch,1.36),.36,mul(g,topdeck,.48)),
                                  (entryx,sub(g,ymain,add(g,landingdepth,.12)),mul(g,topdeck,.24)),
                                  'Paired porch street step'))
            details.append(_box(g,mats,'glass',(mul(g,entrypitch,.38),.026,mul(g,fh,.10)),
                                (entryx,add(g,ymain,.101),mul(g,fh,.81)),'Recessed glazed entry fanlight'))
            details.append(_box(g,mats,'wood',(mul(g,entrypitch,.42),.036,.060),
                                (entryx,add(g,ymain,.082),mul(g,fh,.756)),'Door fanlight transom'))
            for ratio in (.27,.52):
                details.append(_box(g,mats,'wood',(mul(g,entrypitch,.31),.024,mul(g,fh,.18)),
                                    (entryx,add(g,ymain,.101),mul(g,fh,ratio)),'Paired timber entrance panel'))
            reardoorx=mul(g,rearpitch,sign*.5)
            essential.append(_box(g,mats,'base',(1.30,.64,.12),
                                  (reardoorx,add(g,yback,.28),sub(g,topdeck,.06)), 'Paired rear landing'))
            essential.append(_box(g,mats,'base',(1.20,.32,mul(g,topdeck,.48)),
                                  (reardoorx,add(g,yback,.65),mul(g,topdeck,.24)), 'Paired rear garden step'))
            if mode==0:
                gable_y=sub(g,yfront,.35)
                left,right=sub(g,cx,mul(g,gablewidth,.5)),add(g,cx,mul(g,gablewidth,.5))
                peak=add(g,height,gablerise)
                details.extend([_beam(g,mats,'wood',(left,gable_y,height),(cx,gable_y,peak),.14,'Front-gable left bargeboard'),
                                _beam(g,mats,'wood',(right,gable_y,height),(cx,gable_y,peak),.14,'Front-gable right bargeboard'),
                                _beam(g,mats,'wood',(left,gable_y,add(g,height,.035)),(right,gable_y,add(g,height,.035)),.14,'Front-gable tie'),
                                _beam(g,mats,'wood',(cx,gable_y,add(g,height,.05)),(cx,gable_y,sub(g,peak,.07)),.095,'Front-gable king post')])
                band=_box(g,mats,'secondarywall',(add(g,baywidth,.02),.055,mul(g,fh,.23)),
                          (cx,sub(g,yfront,.032),mul(g,fh,.12)),'Upper bay rendered spandrel')
                details.append(C.repeat(g,band,sub(g,floors,1),offset=g.vector(z=fh),start=g.vector(z=fh),
                                        label='Full-height bay pale upper spandrels'))
            if mode==2:
                bayroof=C.deform(g,shed,x=add(g,projection,.32),y=add(g,baywidth,.28),z=.31,
                                  label='Ground-only bay forward-falling roof')
                essential.append(C.transform(g,bayroof,
                                              translation=g.vector(cx,add(g,yfront,mul(g,projection,.5)),add(g,fh,.01)),
                                              rotation=(0.,0.,-math.pi/2),
                                              label='Single-storey bay roof below upper-window sill'))
            # Surface casement bars stay on the openings actually selected for
            # this variant. Ground-only bays never leave bars on upper air.
            windowrows=[(yfront,floors,0.,.80)] if mode==0 else ([(ymain,floors,0.,.64)] if mode==1 else
                         [(yfront,1,0.,.80),(ymain,sub(g,floors,1),fh,.64)])
            for yy,count,startz,opwidth in windowrows:
                for zcoef in (.21,.94):
                    course=_box(g,mats,'trim',(add(g,baywidth,.12),.15,.09),
                                (cx,sub(g,yy,.065),mul(g,fh,zcoef)),'Selected front casement sill and head')
                    details.append(C.repeat(g,course,count,offset=g.vector(z=fh),start=g.vector(z=startz),
                                            label='Selected front sill-head rows'))
                lightcount=g.switch('INT',g.math('COMPARE',baysurface,2),2,3)
                lightpitch=div(g,mul(g,baywidth,opwidth),lightcount)
                muntin=_box(g,mats,'wood',(.065,.12,mul(g,fh,.56)),
                           (0.,sub(g,yy,.08),mul(g,fh,.57)),'Selected front casement mullion')
                divisions=C.repeat(g,muntin,sub(g,lightcount,1),offset=g.vector(x=lightpitch),
                                    start=g.vector(x=add(g,sub(g,cx,mul(g,baywidth,opwidth*.5)),lightpitch)),
                                    label='Two or three broad casement lights')
                details.append(C.repeat(g,divisions,count,offset=g.vector(z=fh),start=g.vector(z=startz),
                                        label='Selected front casement light rows'))
                transom=_box(g,mats,'wood',(mul(g,baywidth,opwidth),.10,.060),
                            (cx,sub(g,yy,.075),mul(g,fh,transomratio)),'Selected front casement transom')
                details.append(C.repeat(g,transom,count,offset=g.vector(z=fh),start=g.vector(z=startz),
                                        label='Selected front casement transom rows'))
            # Chimneys derive from the common roof. No removed front gable
            # leaves unsupported decorative timber or changes chimney support.
            stackx=mul(g,sub(g,halfw,.36),sign)
            stacktop=add(g,height,add(g,mainrise,.52))
            stackbase=sub(g,height,.20)
            stackheight=sub(g,stacktop,stackbase)
            essential.append(_box(g,mats,'wall',(.72,1.10,stackheight),
                                  (stackx,roofy,add(g,stackbase,mul(g,stackheight,.5))),'Supported outer brick chimney'))
            details.append(_box(g,mats,'trim',(.88,1.25,.15),(stackx,roofy,stacktop),'Chimney stone capping'))
            for yy in (-.28,.28):
                details.append(_cylinder(g,mats,'wall',.125,.50,
                                         (stackx,add(g,roofy,yy),add(g,stacktop,.31)),'Terracotta chimney pot'))
                details.append(_cylinder(g,mats,'wall',.158,.075,
                                         (stackx,add(g,roofy,yy),add(g,stacktop,.58)),'Chimney pot rim'))
                details.append(_cylinder(g,mats,'metal',.097,.012,
                                         (stackx,add(g,roofy,yy),add(g,stacktop,.623)),'Chimney pot dark mouth'))
        ridgehalf=sub(g,mul(g,roofwidth,.5),mul(g,roofdepth,.5))
        details.append(_beam(g,mats,'roof',(neg(g,ridgehalf),roofy,add(g,height,add(g,mainrise,.055))),
                             (ridgehalf,roofy,add(g,height,add(g,mainrise,.055))),.12,'Shared hip ridge cap'))
        for xx in (add(g,xmin,.04),sub(g,xmax,.04)):
            for yy in (add(g,ymain,.10),sub(g,yback,.10)):
                details.append(_cylinder(g,mats,'metal',.043,sub(g,height,.25),
                                         (xx,yy,add(g,.25,mul(g,sub(g,height,.25),.5))),'Paired outer rainwater pipe'))
        return body,g.join(essential,'Semi state '+str(mode)+' essential structures'),g.join(details),g.join(hosts)

    states=[variant(mode) for mode in range(3)]
    chosen=[]
    for index,label in enumerate(('Paired exterior state','Paired roof-porch state','Paired matching surface state','Paired matching hosts')):
        one=g.switch('GEOMETRY',g.math('COMPARE',grammar,1),states[0][index],states[1][index],label+' 0 or 1')
        chosen.append(g.switch('GEOMETRY',g.math('COMPARE',grammar,2),one,states[2][index],label+' or 2'))
    _record(g,['Fixed shared rectangular main domain and two independent front entries',
               'Double-height, absent or ground-only bays form complete selected exterior states',
               'Two front gables occur only over the double-height projecting-bay state',
               'Ground-only bay roofs remain below the flat upper-front window sills',
               'Shared hip roof and both supported chimney stacks persist in all states'],
            ['Double-height projecting bays with two aligned front gables',
             'Flat-front sash facade with shared hip roof and two deep supported porches',
             'Ground-only projecting bays with pitched caps and flat upper sash facade'])
    return C.finish(g,3,*chosen,
                    state={'roof':grammar,'structure_variant':grammar,'bay_width':baywidth,'bay_center':baycenter,
                           'bay_projection':projection,'actual_bay_projection':actualprojection,'actual_bay_mode':grammar,
                           'entry_gap':middlegap,'floors':floors,'main_height':height,'roof_rise':mainrise,'households':2})


def build_profiles(collection, palettes):
    return {0:build_l_court(collection,palettes[0]),
            3:build_semi_detached(collection,palettes[3])}
