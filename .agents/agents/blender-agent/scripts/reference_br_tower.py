"""Original Centre Point exterior feature study; no imported mesh or interiors.

Built from public architectural records and actually inspected photographs.
Dimensions, hidden faces and roof services are estimates, not a survey model.
The long slab fronts face -Y/+Y. build() creates objects only and never saves.
"""
import json
import math

import bpy
import bmesh
from mathutils import Vector

from building_detail_assets import MeshBuilder

PROTOTYPE_ID = "BR_CENTRE_POINT_TOWER"
MATERIAL_KEYS = ("wall", "roof", "trim", "wood", "metal", "glass", "door", "base")
FACADE_ROWS = 32
FACADE_COLUMNS = 16
FACADE_BASE = 9.0
FACADE_PITCH = 3.25


def _object(builder, name, collection, slots, weld=False):
    obj = builder.object(name, collection, slots)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if weld:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def _loft(m, sections, mi=0):
    """Closed solid loft of equal-order planar cross-sections."""
    n = len(sections[0])
    if n < 3 or len(sections) < 2 or any(len(s) != n for s in sections):
        raise ValueError("Invalid closed loft")
    points = [p for s in sections for p in s]
    faces = [tuple(reversed(range(n))), tuple(range((len(sections)-1)*n, len(points)))]
    for j in range(len(sections)-1):
        for i in range(n):
            k = (i+1) % n
            faces.append((j*n+i, j*n+k, (j+1)*n+k, (j+1)*n+i))
    m.polyhedron(points, faces, mi)


def _plan():
    """Slight convex long faces and central recessed narrow-end elevations."""
    def y(x):
        return 7.70 + .60 * (1. - (x/20.)**2)
    front = [(x, -y(x)) for x in [(-20 + i*2.5) for i in range(17)]]
    right = [(21., -6.2), (21., -2.), (20.3, -1.55), (20.3, 1.55),
             (21., 2.), (21., 6.2), (20., 7.7)]
    back = [(x, y(x)) for x in [(20 - i*2.5) for i in range(1,17)]]
    left = [(-21., 6.2), (-21., 2.), (-20.3, 1.55), (-20.3, -1.55),
            (-21., -2.), (-21., -6.2)]
    return front + right + back + left


def _ring_face(m, perimeter, za, zb, sa=1., sb=1., mi=5):
    for a,b in zip(perimeter, perimeter[1:]+perimeter[:1]):
        m.polyhedron([(a[0]*sa,a[1]*sa,za), (b[0]*sa,b[1]*sa,za),
                      (b[0]*sb,b[1]*sb,zb), (a[0]*sb,a[1]*sb,zb)], [(0,1,2,3)], mi)


def _frame_segment(m, panes, a, b, z0, z1, depth):
    """An actual deep faceted precast cell, plus restrained glazing transoms.

    Cell is made of independent closed vertical and chevron horizontal solids.
    Its backing is the glass envelope itself, without any painted opaque wall.
    """
    a,b = Vector((a[0],a[1],0)),Vector((b[0],b[1],0))
    tangent = (b-a).normalized()
    normal = Vector((tangent.y,-tangent.x,0))
    length = (b-a).length
    def p(u,n,z):
        return a + tangent*u + normal*n + Vector((0,0,z))
    # Two slopes across the bottom beam produce Centre Point's shallow V rhythm.
    # Upper seam is left to the next cell; the last row receives a separate cap.
    sections = []
    for u,dz in ((.015,.16),(length/2,0.),(length-.015,.16)):
        sections.append([p(u,-.075,z0-.20+dz),p(u,depth*.78,z0-.20+dz),
                         p(u,depth,z0+.11+dz),p(u,-.075,z0+.11+dz)])
    _loft(m,sections,0)
    # Faceted vertical mullion: broad at backing, pointed at its outer lip.
    cross = [(-.19,-.08),(-.105,depth*.75),(0.,depth),(.105,depth*.75),(.19,-.08)]
    sections = [[p(u,n,z) for u,n in cross] for z in (z0+.015,z1-.035)]
    _loft(m,sections,0)
    basis=(tangent,-normal,Vector((0,0,1)))
    middle=a+tangent*(length/2)+normal*.024
    panes.box(middle+Vector((0,0,z0+1.66)),(max(.10,length-.35),.055,.055),4,basis)
    panes.box(middle+Vector((0,0,(z0+z1)/2)),(.043,.055,z1-z0-.48),4,basis)


def _glyph(m, letter, x, y, bottom, width=1.12, height=1.40, mi=2):
    """Small original geometric block letters, made of closed strokes."""
    shapes = {
        "C": [((1,1),(0,1)),((0,1),(0,0)),((0,0),(1,0))],
        "E": [((0,0),(0,1)),((0,1),(1,1)),((0,.5),(.82,.5)),((0,0),(1,0))],
        "N": [((0,0),(0,1)),((0,1),(1,0)),((1,0),(1,1))],
        "T": [((0,1),(1,1)),((.5,1),(.5,0))],
        "R": [((0,0),(0,1)),((0,1),(.85,1)),((.85,1),(.85,.55)),
              ((.85,.55),(0,.55)),((.4,.55),(1,0))],
        "P": [((0,0),(0,1)),((0,1),(1,1)),((1,1),(1,.55)),((1,.55),(0,.55))],
        "O": [((0,0),(0,1)),((0,1),(1,1)),((1,1),(1,0)),((1,0),(0,0))],
        "I": [((.5,0),(.5,1)),((.1,1),(.9,1)),((.1,0),(.9,0))],
    }
    for a,b in shapes[letter]:
        m.beam((x+a[0]*width,y,bottom+a[1]*height),
               (x+b[0]*width,y,bottom+b[1]*height),.15,mi,.075)


def build(collection, materials, origin=(0,0,0)):
    """Return original exterior prototype root, semantic objects and metadata."""
    slots=[materials[k] for k in MATERIAL_KEYS]
    root=bpy.data.objects.new("BR_CentrePointTower_Reference",None)
    collection.objects.link(root)
    root.location=origin
    root["prototype_id"]=PROTOTYPE_ID
    root["reference_kind"]="Original 1960s landmark exterior feature study; estimated dimensions"
    root["front_direction"]=[0.,-1.,0.]
    objects=[]
    def out(m,name,part,role="attachment",weld=False,contact="Closed supported exterior components"):
        obj=_object(m,name,collection,slots,weld)
        obj.parent=root
        obj["prototype_id"]=PROTOTYPE_ID
        obj["ref_part"]=part
        obj["geometry_role"]=role
        obj["measurement_basis"]="Approximate feature study, metres; no surveyed plans"
        obj["contact_policy"]=contact
        obj["PCG geometry role"]=role
        obj["PCG detail level"]="Reference feature study; no common precision requirement"
        objects.append(obj)
        return obj
    perimeter=_plan()
    m=MeshBuilder()
    bottom=[(x*.88,y*.88,.15) for x,y in perimeter]
    m.polyhedron(bottom,[tuple(reversed(range(len(bottom))))],7)
    # Recessed glazed lobby and double-height transitional tier.
    _ring_face(m,perimeter,.15,6.6,.88,.88,5)
    _ring_face(m,perimeter,6.6,6.6,.88,1.,0)
    _ring_face(m,perimeter,6.6,FACADE_BASE,1.,1.,5)
    for row in range(FACADE_ROWS):
        z=FACADE_BASE+row*FACADE_PITCH
        # Glazed panel directly seals the envelope; opaque sill is a narrow band.
        _ring_face(m,perimeter,z,z+.46,1.,1.,4)
        _ring_face(m,perimeter,z+.46,z+FACADE_PITCH,1.,1.,5)
    _ring_face(m,perimeter,113.,113.,1.,.93,0)
    _ring_face(m,perimeter,113.,116.4,.93,.93,5)
    top=[(x*.93,y*.93,116.4) for x,y in perimeter]
    m.polyhedron(top,[tuple(range(len(top)))],1)
    shell=out(m,"BR_CentrePoint_ContinuousExterior","shell_slab_convex_long_faces_recessed_end_elevations",
              "shell",True,"One connected boundary; glazing replaces facade wall faces; no floor/room meshes")
    shell["facade_rows"]=FACADE_ROWS
    shell["facade_columns_long_side"]=FACADE_COLUMNS
    shell["main_facade_start_m"]=FACADE_BASE
    shell["main_facade_pitch_m"]=FACADE_PITCH
    shell["glazing_is_envelope"]=True

    frames,ends,panes=MeshBuilder(),MeshBuilder(),MeshBuilder()
    pairs=list(zip(perimeter,perimeter[1:]+perimeter[:1]))
    for index,(a,b) in enumerate(pairs):
        long_face=index<16 or 23<=index<39
        target=frames if long_face else ends
        for row in range(FACADE_ROWS):
            z=FACADE_BASE+row*FACADE_PITCH
            depth=.86-.31*(row/(FACADE_ROWS-1))
            _frame_segment(target,panes,a,b,z,z+FACADE_PITCH,depth)
        # Same facetted sill section caps the highest repeated tier.
        tangent=Vector((b[0]-a[0],b[1]-a[1],0)).normalized()
        normal=Vector((tangent.y,-tangent.x,0))
        mid=Vector(((a[0]+b[0])/2,(a[1]+b[1])/2,113.))
        target.box(mid+normal*.19,(math.dist(a,b),.63,.25),0,
                   (tangent,-normal,Vector((0,0,1))))
    grid=out(frames,"BR_CentrePoint_PrecastLongFacades","facade_facetted_precast_grid_16_columns_32_rows")
    grid["component_layout"]="Each cell: one closed chevron sill and one closed pointed vertical mullion; separate top caps"
    out(ends,"BR_CentrePoint_PrecastEndFacades","facade_end_recess_folded_precast_grid")
    out(panes,"BR_CentrePoint_GlazingMullions","facade_recessed_glazing_metal_subdivisions")

    m=MeshBuilder()
    for y in (-7.15,7.15):
        for x in (-15.,-5.,5.,15.):
            for side in (-1,1):
                sections=[]
                for z,w,dy in ((.15,.98,-.1),(1.,.75,0.),(2.7,.34,.05),(6.6,1.24,.35)):
                    cx=x+side*.63
                    cy=y+math.copysign(dy,y)
                    sections.append([(cx-w/2,cy-.53,z),(cx+w/2,cy-.53,z),
                                     (cx+w/2,cy+.53,z),(cx-w/2,cy+.53,z)])
                _loft(m,sections,7)
    piers=out(m,"BR_CentrePoint_WaistedPilotis","base_8_pairs_facetted_waisted_pilotis")
    piers["paired_support_groups"]=8

    m=MeshBuilder()
    for side in (-1,1):
        # The base brise-soleil occupies a left-hand zone of each long elevation.
        for i in range(25):
            x=-19.+i*.43
            ys=side*(7.70+.60*(1-(x/20.)**2))
            # Tall narrow ribs with widened faceted/hexagonal terminations.
            sections=[]
            for z,w,n in ((6.65,.36,.66),(6.95,.18,.90),(8.65,.18,.90),(8.97,.36,.66)):
                sections.append([(x-w/2,ys-side*.06,z),(x+w/2,ys-side*.06,z),
                                 (x+w/2,ys+side*n,z),(x-w/2,ys+side*n,z)])
            _loft(m,sections,0)
    out(m,"BR_CentrePoint_BaseBriseSoleil","base_brise_soleil_dense_ribs_hexagonal_terminations")

    m=MeshBuilder()
    for i,(a,b) in enumerate(pairs):
        length=math.dist(a,b)
        tangent=Vector((b[0]-a[0],b[1]-a[1],0)).normalized()
        normal=Vector((tangent.y,-tangent.x,0))
        # Zig-zag cornice repeats the lower chevron edge in the crown silhouette.
        sections=[]
        for u,dz in ((0.,.15),(length/2,0.),(length,.15)):
            p=Vector((a[0],a[1],0))+tangent*u
            sections.append([p-normal*.58+Vector((0,0,116.55+dz)),
                             p+normal*.60+Vector((0,0,116.55+dz)),
                             p+normal*.60+Vector((0,0,116.85+dz)),
                             p-normal*.58+Vector((0,0,116.85+dz))])
        _loft(m,sections,0)
        center=Vector(((a[0]+b[0])*.465,(a[1]+b[1])*.465,114.5))
        m.box(center,(length*.93,.15,2.65),4,(tangent,-normal,Vector((0,0,1))))
    out(m,"BR_CentrePoint_CrownGalleryCornice","crown_setback_gallery_zigzag_facetted_cornice")
    m=MeshBuilder()
    label="CENTRE POINT"
    start=-sum(1.46 if c!=" " else .90 for c in label)/2
    for y in (-7.94,7.94):
        x=start
        for c in label:
            if c!=" ":
                _glyph(m,c,x if y<0 else -x,y,114.50,width=1.12 if y<0 else -1.12)
            x+=1.46 if c!=" " else .90
    out(m,"BR_CentrePoint_CrownLettering","crown_landmark_centre_point_sign")

    m=MeshBuilder()
    # Street-level framed entrance belongs to the later restored configuration.
    y=-7.32
    for x in (-2.3,0.,2.3):
        m.box((x,y,2.05),(.12,.16,3.80),4)
    for z in (.16,4.0):
        m.box((0,y,z),(4.73,.16,.16),4)
    m.box((0,y-.22,4.10),(6.1,1.70,.20),0)
    for x in (-.25,.25):
        m.box((x,y-.09,1.65),(.055,.065,.66),4)
    m.box((0,y-.73,.10),(7.0,2.8,.20),7)
    out(m,"BR_CentrePoint_Entrance","entrance_recessed_glazed_lobby_street_level_canopy")

    m=MeshBuilder()
    # Entirely inferred roof-service envelope, kept below crown to avoid invented spires.
    m.box((0,0,116.75),(10.4,4.4,.70),1)
    for x in (-3.4,3.4):
        m.box((x,0,116.85),(2.2,2.0,.85),4)
        for j in range(5):
            m.box((x,-1.015,116.53+j*.13),(1.90,.045,.042),1)
    out(m,"BR_CentrePoint_RoofServices","roof_service_low_setback_louvred_equipment_inferred")

    metadata={
        "prototype_id":PROTOTYPE_ID,
        "label_zh":"英伦近现代高层 / 伦敦 Centre Point",
        "reference_type":"Original landmark-inspired exterior study, not a licensed source-mesh reproduction",
        "building_reference":"Centre Point Tower, London; Richard Seifert and Partners / George Marsh, 1961–66",
        "region_style":"British 1960s commercial modernism / sculptural structural precast facade",
        "source_urls":["https://historicengland.org.uk/listing/the-list/list-entry/1113172",
            "https://conranandpartners.com/project/centre-point/",
            "https://www.multiplex.global/projects/centre-point/",
            "https://www.manchesterhistory.net/architecture/1960/centrepoint.html"],
        "photos_actually_inspected":[
            "https://conranandpartners.com/wp-content/uploads/2022/03/CP-EXTERIOR-2.jpg",
            "https://www.manchesterhistory.net/architecture/1960/centrepoint1.jpg",
            "https://www.manchesterhistory.net/architecture/1960/centrepoint4.jpg",
            "https://www.manchesterhistory.net/architecture/1960/centrepoint6.jpg",
            "https://www.manchesterhistory.net/architecture/1960/centrepoint9.jpg",
            "https://www.manchesterhistory.net/architecture/1960/centrepoint12.jpg"],
        "estimated_dimensions_m":{"main_plan":[42.,16.6],"cornice_height":117.,
                                  "facade_module_pitch":[2.5,3.25],"facade_rows":32,"long_face_columns":16},
        "dimension_basis":"117 m nominal real tower height supported by contractor; plan, pitches and tier heights estimated from photos",
        "features":["slender slightly convex slab", "central-recess narrow end faces",
            "deep facetted structural precast honeycomb", "repeated shallow V shaped horizontal members",
            "glazing recessed behind concrete structure", "eight groups of paired waisted pilotis",
            "dense base brise soleil", "recessed street-level glazed entrance",
            "setback gallery and zigzag cornice", "landmark crown lettering"],
        "inferred_or_simplified":["all metre dimensions except nominal overall height are estimates",
            "32 feature-study repetitive rows; published storey counts differ by counting convention",
            "geometry of narrow-end recess inferred from official wording and visible three-quarter photos",
            "hidden lower entrance face and service roof equipment are inferred",
            "glazing seals upper gallery for complete exterior; no interior gallery/rooms",
            "attached low-rise east block and road-spanning link deliberately outside independent tower scope"],
        "future_pcg_extraction":["paired pilotis base tier", "facetted precast cell with tapering projection",
            "convex slab domain", "end-elevation vertical recess", "base brise-soleil zone",
            "gallery/cornice crown family; lettering is landmark specific, not a universal random prop"],
        "geometry_policy":"Single closed glass/spandrel shell; independently closed exterior attachments; no downloaded mesh and no interiors",
    }
    root["reference_metadata_json"]=json.dumps(metadata,ensure_ascii=False)
    return {"root":root,"objects":objects,"metadata":metadata}
