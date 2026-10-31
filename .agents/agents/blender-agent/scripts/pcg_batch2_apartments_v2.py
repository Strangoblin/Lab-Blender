"""Fixed-frame, three-state second-batch apartment recipes.

The courtyard and dogleg remain separate topologies. Bay and floor repetition,
wing boundaries, compatible roof/balcony families, galleries and stair datums are evaluated
by Geometry Nodes. Python only creates reusable patches and component patterns.
No Frame Seed, file I/O, operators, runtime handlers or whole-reference scaling.
"""
import json
import math

import bpy

from building_detail_assets import MeshBuilder, railing
import pcg_batch2_core_v2 as C


def _add(g, a, b): return g.math('ADD', a, b)
def _sub(g, a, b): return g.math('SUBTRACT', a, b)
def _mul(g, a, b): return g.math('MULTIPLY', a, b)
def _div(g, a, b): return g.math('DIVIDE', a, b)
def _neg(g, a): return _mul(g, a, -1.)


def _select(g, choice, first, second, third, label, kind='GEOMETRY'):
    upper=g.switch(kind,g.math('GREATER_THAN',choice,1.5),second,third,label+' states 1/2')
    return g.switch(kind,g.math('GREATER_THAN',choice,.5),first,upper,label+' states 0/1/2')


def _gable_room(g,collection,mats,width,depth,height,label):
    """Closed low roof room, including fixed windows and correctly paired hosts.

    Its semantic dimensions adapt independently; it is never a scaled complete
    reference building. Roof faces and end walls are one watertight boundary.
    """
    profile=[(-.5,0.),(.5,0.),(.5,.62),(0.,1.),(-.5,.62)]
    vertices=[(xx,yy,zz) for yy in (0.,1.) for xx,zz in profile]
    faces=[tuple(range(5)),tuple(reversed(range(5,10)))]
    indices=[0,0]
    for i in range(5):
        j=(i+1)%5;faces.append((j,i,i+5,j+5));indices.append(1 if i in (2,3) else 0)
    obj=C.template(collection,mats,'PCG2V2_'+label,vertices,faces,indices)
    boundary=C.deform(g,obj,x=width,y=depth,z=height,label=label+' supported envelope')
    ww=_mul(g,width,.46);wh=_mul(g,height,.32);cz=_mul(g,height,.35)
    pieces=[boundary,C.box(g,mats,'glass',(ww,.055,wh),(0,-.028,cz),label+' attic sash')]
    for sign in (-1,1):
        pieces.append(C.box(g,mats,'trim',(.08,.095,_add(g,wh,.12)),(_mul(g,ww,sign*.5),-.048,cz),label+' sash jamb'))
        pieces.append(C.box(g,mats,'trim',(_add(g,ww,.12),.095,.08),(0,-.048,_add(g,cz,_mul(g,wh,sign*.5))),label+' sash rail'))
    pieces.append(C.box(g,mats,'trim',(.045,.095,wh),(0,-.049,cz),label+' sash mullion'))
    host=C.host(g,g.vector(0,-.028,cz),1,1150,g.vector(ww,.055,wh))
    return g.join(pieces),host


def _gable_roof(g,collection,mats,length,depth,rise,translation,rotation,label):
    """Closed shallow gable roof prism; local ridge follows X."""
    profile=[(-.5,0.),(.5,0.),(0.,1.)]
    verts=[(xx,yy,zz) for xx in (-.5,.5) for yy,zz in profile]
    # Local yz order gives +X. Reverse the first cap for outward -X.
    faces=[(2,1,0),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)]
    source=C.template(collection,mats,'PCG2V2_'+label,verts,faces,[1]*5)
    geo=C.deform(g,source,x=length,y=depth,z=rise,label=label+' roof envelope')
    return C.transform(g,geo,translation,rotation=rotation,label=label+' roof support')


def _bays(g, length, units, target=2.5, minimum=1):
    # Units is a density hint; frontage capacity decides the actual bay count.
    pitch=C.clamp(g,_sub(g,target,_mul(g,_sub(g,units,6.),.065)),target-.32,target+.32,'Bay pitch')
    return C.clamp(g,g.math('ROUND',_div(g,length,pitch)),minimum,18,'Feasible facade bays')


def _face(g, collection, mats, walls, surfaces, hosts, length, fh, floors,
          bays, origin, angle, label, opening=(.23,.77,.28,.80), kind='window', door=None):
    a,b,c=C.facade(g,collection,mats,length,fh,floors,bays,origin,angle=angle,
                   kind=kind,door_index=door,opening=opening,label=label)
    walls.append(a);surfaces.append(b);hosts.append(c)


def _boundary_arch(g, collection, mats, pw, depth, fh, front):
    """One exposed vault boundary, including the open passage's two jambs."""
    n=20
    cross=[(-.5*math.cos(i*math.pi/n), .64+.27*math.sin(i*math.pi/n)) for i in range(n+1)]
    outline=cross+[(.5,1.),(-.5,1.)]
    verts=[(x,y,z) for y in (0.,1.) for x,z in outline]
    count=len(outline)
    faces=[tuple(range(count)),tuple(reversed(range(count,2*count)))]
    # Only the curved underside and jambs: the upper boundary shares its edge
    # with the repeated first upper-floor panels rather than an internal cap.
    faces.extend((i,i+count,i+1+count,i+1) for i in range(n))
    verts.extend([(-.5,0.,0.),(-.5,1.,0.),(.5,0.,0.),(.5,1.,0.)])
    leftf,leftb,rightf,rightb=range(2*count,2*count+4)
    faces += [(leftf,leftb,count,0),(rightf,n,n+count,rightb)]
    source=C.template(collection,mats,'PCG2_Court_OpenVaultBoundary',verts,faces,[0]*len(faces))
    return C.deform(g,source,x=pw,y=depth,z=fh,translation=g.vector(y=front),label='Passage and vault share first-floor datum')


def _split_wall_perimeters(objects, spring=.64):
    """Conform all repeated facade-cell vertical edges to the vault spring.

    The arch jamb and spandrel share a vertex at this datum. Every ordinary
    repeated cell gets the same perimeter sample, so no T junction is created
    either beside the arch or at a facade bay/corner. Only new owned source
    meshes are touched; this is graph construction, never evaluation-time bpy.
    """
    for obj in objects:
        if obj.type!='MESH' or not obj.name.startswith(('PCG2_Tile_','PCG2_DoorTile_')):continue
        mesh=obj.data;verts=[tuple(v.co) for v in mesh.vertices];faces=[]
        slots=list(mesh.materials);indices=[p.material_index for p in mesh.polygons]
        for p in mesh.polygons:
            points=list(p.vertices);ring=[]
            for index,a in enumerate(points):
                b=points[(index+1)%len(points)];va,vb=verts[a],verts[b];ring.append(a)
                if abs(va[1])+abs(vb[1])>1e-7:continue
                if abs(va[0]-vb[0])>1e-7 or min(abs(va[0]),abs(va[0]-1))>1e-7:continue
                if min(va[2],vb[2])+1e-7<spring<max(va[2],vb[2])-1e-7:
                    ring.append(len(verts));verts.append((va[0],0.,spring))
            faces.append(tuple(ring))
        replacement=bpy.data.meshes.new(mesh.name+'_VaultCompatible')
        replacement.from_pydata(verts,[],faces)
        for mat in slots:replacement.materials.append(mat)
        for poly,mi in zip(replacement.polygons,indices):poly.material_index=mi
        replacement.update();obj.data=replacement
        if not mesh.users:bpy.data.meshes.remove(mesh)


def _arch_trim(g, collection, mats, pw, fh, front, courtfront):
    """Stone arch is a reusable component; its clear aperture matches the vault."""
    # Each vertex stores aperture width / floor-height coefficients; fixed
    # radial dressing stays a consistent 0.19m at every supported dimension.
    m=MeshBuilder([mats[k] for k in C.KEYS])
    n=20
    for i in range(n):
        a,b=i*math.pi/n,(i+1)*math.pi/n
        points=[(-.5*math.cos(a),-.11,.64+.27*math.sin(a)),
                (-.5*math.cos(b),-.11,.64+.27*math.sin(b)),
                (-.5*math.cos(b),-.11,.64+.27*math.sin(b)),
                (-.5*math.cos(a),-.11,.64+.27*math.sin(a))]
        # Fixed offsets are separate attributes, not scaled with the aperture.
        verts=points+[(x,.11,z) for x,y,z in points]
        # XZ outline / Y extrusion reverses MeshBuilder's usual XY / Z
        # handedness. These closed stones must all have outward normals.
        faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        m.polyhedron(verts,[tuple(reversed(face)) for face in faces],2)
    obj=C.template(collection,mats,'PCG2_Court_ArchStone',m.vertices,m.faces,m.material_indices)
    dx=obj.data.attributes.new('pcg2_arch_dx','FLOAT','POINT')
    dz=obj.data.attributes.new('pcg2_arch_dz','FLOAT','POINT')
    for i in range(n):
        for j in range(8):
            if j%4 in (2,3):
                theta=(i+1)*math.pi/n if j%4==2 else i*math.pi/n
                dx.data[8*i+j].value=-.19*math.cos(theta)
                dz.data[8*i+j].value=.19*math.sin(theta)
    node=g.node('GeometryNodeObjectInfo','Stone arch semantic source',transform_space='ORIGINAL')
    g.put(node,'Object',obj);g.put(node,'As Instance',False)
    pos=g.node('GeometryNodeInputPosition','Stone arch profile coefficients')
    components=g.split(pos.outputs['Position'])
    offsets=[]
    for name in ('pcg2_arch_dx','pcg2_arch_dz'):
        attr=g.node('GeometryNodeInputNamedAttribute',name,data_type='FLOAT');g.put(attr,'Name',name);offsets.append(attr.outputs['Attribute'])
    sp=g.node('GeometryNodeSetPosition','Preserve fixed arch dressing thickness')
    g.put(sp,'Geometry',node.outputs['Geometry'])
    g.put(sp,'Position',g.vector(_add(g,_mul(g,components[0],pw),offsets[0]),components[1],_add(g,_mul(g,components[2],fh),offsets[1])))
    frontarch=C.transform(g,sp.outputs['Geometry'],g.vector(y=_sub(g,front,.02)))
    backarch=C.transform(g,sp.outputs['Geometry'],g.vector(y=_add(g,courtfront,.02)))
    jambs=[]
    for side in (-1,1):
        xx=_mul(g,_add(g,_mul(g,pw,.5),.095),side)
        for plane in (front,courtfront):
            jambs.append(C.box(g,mats,'trim',(.19,.24,_mul(g,fh,.64)),(xx,plane,_mul(g,fh,.32)),'Stone passage jamb'))
    return g.join([frontarch,backarch,*jambs])


def _P(xw=0.,xc=0.,x=0.,yd=0.,yc=0.,y=0.,h=0.,r=0.,f=0.,z=0.):
    return (xw,xc,x,yd,yc,y,h,r,f,z)


def _coeff_template(g,collection,mats,name,vertices,faces,indices,w,cw,d,cd,h,r,fh):
    baseline=(28.,14.,1.,24.,10.,1.,13.4,2.8,3.35,1.)
    coords=[(sum(p[i]*baseline[i] for i in range(3)),
             sum(p[i]*baseline[i] for i in range(3,6)),
             sum(p[i]*baseline[i] for i in range(6,10))) for p in vertices]
    obj=C.template(collection,mats,name,coords,faces,indices)
    for i in range(10):
        attr=obj.data.attributes.new('pcg2_apartment_c'+str(i),'FLOAT','POINT')
        for datum,p in zip(attr.data,vertices):datum.value=p[i]
    info=g.node('GeometryNodeObjectInfo',name+' coefficients',transform_space='ORIGINAL')
    g.put(info,'Object',obj);g.put(info,'As Instance',False)
    values=(w,cw,1.,d,cd,1.,h,r,fh,1.)
    total=[]
    for lo,hi in ((0,3),(3,6),(6,10)):
        val=0.
        for i in range(lo,hi):
            a=g.node('GeometryNodeInputNamedAttribute',name+' coefficient '+str(i),data_type='FLOAT')
            g.put(a,'Name','pcg2_apartment_c'+str(i))
            val=_add(g,val,_mul(g,a.outputs['Attribute'],values[i]))
        total.append(val)
    sp=g.node('GeometryNodeSetPosition',name+' live semantic envelope')
    g.put(sp,'Geometry',info.outputs['Geometry']);g.put(sp,'Position',g.vector(*total))
    return sp.outputs['Geometry']


def _roof(g, collection, mats, w, cw, d, cd, h, rise, fh):
    loops=[]
    profiles=[(.5,0.,.32,.5,0.,.32,1.,0.,.06),
              (.25,.25,0.,.25,.25,0.,1.,1.,0.),
              (0.,.5,-.28,0.,.5,-.28,1.,0.,.10),
              (.5,0.,.32,.5,0.,.32,1.,0.,-.05),
              (0.,.5,-.28,0.,.5,-.28,1.,0.,-.05)]
    for a,b,x,c,e,y,hh,rr,z in profiles:
        loops.append([_P(sx*a,sx*b,sx*x,sy*c,sy*e,sy*y,hh,rr,0.,z)
                      for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))])
    verts=sum(loops,[]);faces=[]
    for i in range(4):
        j=(i+1)%4
        faces += [(i,j,j+4,i+4),(i+4,j+4,j+8,i+8),
                  (i+12,i+16,j+16,j+12),(i+12,j+12,j,i),
                  (i+8,j+8,j+16,i+16)]
    return _coeff_template(g,collection,mats,'PCG2_Court_JoinedAnnularRoof',verts,faces,[1]*len(faces),w,cw,d,cd,h,rise,fh)


def _flat_court_roof(g,collection,mats,w,cw,d,cd,h,fh):
    """Closed annular deck with a single support datum at H+0.14m."""
    vertices=[]
    for inside,zz in ((False,.14),(True,.14),(False,-.03),(True,-.03)):
        for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
            vertices.append(_P(xc=sx*.5,x=sx*-.20,yc=sy*.5,y=sy*-.20,h=1.,z=zz) if inside else
                            _P(xw=sx*.5,x=sx*.28,yd=sy*.5,y=sy*.28,h=1.,z=zz))
    faces=[]
    for i in range(4):
        j=(i+1)%4
        faces.extend(((i,j,j+4,i+4),(i+8,i+12,j+12,j+8),
                      (i+8,j+8,j,i),(i+4,j+4,j+12,i+12)))
    return _coeff_template(g,collection,mats,'PCG2V2_Court_FlatTerraceDeck',vertices,faces,[1]*len(faces),w,cw,d,cd,h,0.,fh)


def _rect_coursing(g, collection, mats, w, cw, d, cd, h, rise, fh):
    """Thin rectangular courses interpolate across the same four roof planes."""
    verts=[];faces=[];indices=[]
    def beam(xco,yco,zco,axis,width=.035):
        # The variable long dimension is symmetric; fixed width remains fixed.
        start=len(verts)
        for zz in (-width/2,width/2):
            for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
                if axis==0:
                    p=_P(sx*xco[0],sx*xco[1],sx*xco[2],yco[0],yco[1],yco[2]+sy*width/2,zco[0],zco[1],0,zco[2]+zz)
                else:
                    p=_P(xco[0],xco[1],xco[2]+sx*width/2,sy*yco[0],sy*yco[1],sy*yco[2],zco[0],zco[1],0,zco[2]+zz)
                verts.append(p)
        faces.extend(tuple(start+i for i in face) for face in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)))
        indices.extend([1]*6)
    for inward in (False,True):
        for row in range(1,8):
            t=row/8
            if not inward:
                xc=(.5-.25*t,.25*t,.32*(1-t));yc=(.5-.25*t,.25*t,.32*(1-t));zc=(1.,t,.08*(1-t)+.025)
            else:
                xc=(.25*(1-t),.25+.25*t,-.28*t);yc=(.25*(1-t),.25+.25*t,-.28*t);zc=(1.,1-t,.1*t+.025)
            for sign in (-1,1):
                beam(xc,tuple(sign*c for c in yc),zc,0)
                beam(tuple(sign*c for c in xc),yc,zc,1)
    for sign in (-1,1):
        beam((.25,.25,0.),(.25*sign,.25*sign,0.),(1.,1.,.04),0,.13)
        beam((.25*sign,.25*sign,0.),(.25,.25,0.),(1.,1.,.04),1,.13)
    return _coeff_template(g,collection,mats,'PCG2_Court_RoofCourses',verts,faces,indices,w,cw,d,cd,h,rise,fh)


def _court_chimneys(g, collection, mats, w, cw, d, cd, h, rise, choice):
    m=MeshBuilder([mats[k] for k in C.KEYS])
    m.box((0,0,.74),(1.,.7,1.48),0);m.box((0,0,1.53),(1.16,.84,.16),2)
    for xx in (-.25,.25):
        m.cylinder((xx,0,1.87),.115,.5,8,10);m.cylinder((xx,0,2.14),.145,.07,8,10)
        m.cylinder((xx,0,2.18),.083,.016,4,10)
    obj=C.template(collection,mats,'PCG2_Court_RidgeChimney',m.vertices,m.faces,m.material_indices)
    stretch=C.random(g,g.inp.outputs['Surface Seed'],151, .88,1.10)
    component=C.deform(g,obj,z=stretch,label='Paired chimney pot component')
    positions=[]
    rx=_mul(g,_add(g,w,cw),.25);ry=_mul(g,_add(g,d,cd),.25)
    for sign in (-1,1):
        for along in (-.34,.34):positions.append((_mul(g,rx,sign),_mul(g,cd,along),_sub(g,_add(g,h,rise),.22)))
    for sign in (-1,1):
        for along in (-.30,.30):positions.append((_mul(g,cw,along),_mul(g,ry,sign),_sub(g,_add(g,h,rise),.22)))
    full=[C.transform(g,component,g.vector(*p),label='Ridge-supported chimney') for p in positions]
    minimal=g.join([full[i] for i in (0,3,4,7)])
    dense=g.math('GREATER_THAN',choice,.5)
    return g.switch('GEOMETRY',dense,minimal,g.join(full),'Four or eight wing-bound chimney stacks')


def _court_roof_options(g,collection,mats,w,cw,d,cd,h,rise,fh,choice):
    """Three compatible, visible roof families on the same four-wing shell."""
    pitch=_roof(g,collection,mats,w,cw,d,cd,h,rise,fh)
    courses=_rect_coursing(g,collection,mats,w,cw,d,cd,h,rise,fh)
    chimney=_court_chimneys(g,collection,mats,w,cw,d,cd,h,rise,choice)
    wingx=_mul(g,_sub(g,w,cw),.5);wingy=_mul(g,_sub(g,d,cd),.5)
    dormwidth=g.math('MINIMUM',_mul(g,w,.125),4.1)
    dormdepth=g.math('MINIMUM',_mul(g,wingy,.58),3.4)
    dormheight=g.math('MINIMUM',_mul(g,rise,1.18),3.6)
    dorm,dormhost=_gable_room(g,collection,mats,dormwidth,dormdepth,dormheight,'Court_GroupedAtticGable')
    dormers=[];dormhosts=[]
    for side in (-1,1):
        angle=0. if side<0 else math.pi
        yy=_mul(g,_sub(g,_mul(g,d,.5),.34),side)
        for posx in (-.28,0.,.28):
            pos=g.vector(_mul(g,w,posx),yy,_add(g,h,.04))
            dormers.append(C.transform(g,dorm,pos,rotation=g.vector(z=angle),label='Street-supported grouped attic gable'))
            host=C.transform(g,dormhost,pos,rotation=g.vector(z=angle),label='Grouped attic window host')
            dormhosts.append(C.store(g,host,'pcg2_orientation',g.vector(z=angle),'FLOAT_VECTOR'))
    # The terrace deck retains the complete annular boundary and open court.
    flat=_flat_court_roof(g,collection,mats,w,cw,d,cd,h,fh)
    terrace=[];copings=[]
    parapet=.82
    for inside,ww,dd in ((False,w,d),(True,cw,cd)):
        for side in (-1,1):
            for axis,length,xx,yy in ((0,ww,0,_mul(g,dd,side*.5)),(1,dd,_mul(g,ww,side*.5),0)):
                thickness=.20 if inside else .25
                size=(length,thickness,parapet) if axis==0 else (thickness,length,parapet)
                terrace.append(C.box(g,mats,'secondarywall',size,(xx,yy,_add(g,h,.12+parapet/2)),'Masonry terrace boundary'))
                capsize=(_add(g,length,.05),thickness+.10,.10) if axis==0 else (thickness+.10,_add(g,length,.05),.10)
                copings.append(C.box(g,mats,'trim',capsize,(xx,yy,_add(g,h,.17+parapet)),'Terrace stone coping'))
    # Low attic stair enclosures, sized wholly inside the corner wing footprint.
    pavilionw=g.math('MINIMUM',_mul(g,wingx,.60),3.6)
    paviliond=g.math('MINIMUM',_mul(g,wingy,.60),3.4)
    pavilionh=g.math('MINIMUM',_mul(g,rise,.72),2.1)
    pavilion,pavilionhost=_gable_room(g,collection,mats,pavilionw,paviliond,pavilionh,'Court_LowCornerRoofRoom')
    roofrooms=[];roomhosts=[]
    for sx in (-1,1):
        for sy in (-1,1):
            xx=_mul(g,_add(g,w,cw),sx*.25)
            cy=_mul(g,_add(g,d,cd),sy*.25)
            angle=0. if sy<0 else math.pi
            yy=_sub(g,cy,_mul(g,paviliond,.5)) if sy<0 else _add(g,cy,_mul(g,paviliond,.5))
            pos=g.vector(xx,yy,_add(g,h,.12))
            roofrooms.append(C.transform(g,pavilion,pos,rotation=g.vector(z=angle),label='Low corner enclosure supported on terrace'))
            host=C.transform(g,pavilionhost,pos,rotation=g.vector(z=angle),label='Terrace roof-room sash host')
            roomhosts.append(C.store(g,host,'pcg2_orientation',g.vector(z=angle),'FLOAT_VECTOR'))
    essential=_select(g,choice,pitch,g.join([pitch,*dormers]),g.join([flat,*terrace,*roofrooms]),'Courtyard complete roof family')
    dressing=_select(g,choice,g.join([courses,chimney]),g.join([courses,chimney]),g.join(copings),'Roof-family-compatible dressing')
    roofhost=C.host(g,g.vector(0,_mul(g,_add(g,d,cd),-.25),_add(g,h,rise)),3,1130,g.vector(w,wingy,rise))
    hostgeo=_select(g,choice,roofhost,g.join([roofhost,*dormhosts]),g.join(roomhosts),'Roof-family-compatible hosts')
    return essential,dressing,hostgeo


def _street_dressing(g,mats,length,fh,floors,bays,origin,angle,label):
    bw=_div(g,length,bays);ww=_mul(g,bw,.54);midx=_mul(g,bw,.5)
    pieces=[C.box(g,mats,'trim',(_add(g,ww,.38),.19,.21),(midx,-.095,_add(g,_mul(g,fh,.80),.17)),label+' stone lintel'),
            C.box(g,mats,'trim',(_add(g,ww,.35),.26,.14),(midx,-.13,_sub(g,_mul(g,fh,.28),.10)),label+' projecting sill')]
    for offset in (-.5,.5):
        pieces.append(C.box(g,mats,'secondarywall',(.18,.12,.22),(_add(g,midx,_mul(g,_add(g,ww,.12),offset)),-.06,_add(g,_mul(g,fh,.80),.35)),label+' relieving brick'))
    row=C.repeat(g,g.join(pieces),bays,g.vector(x=bw),label=label+' lintel bays')
    geo=C.repeat(g,row,floors,g.vector(z=fh),label=label+' dressed floors')
    return C.transform(g,geo,g.vector(*origin),rotation=g.vector(z=angle),label=label+' street support')


def _build_courtyard(collection,mats):
    g=C.graph(1);p=C.parameters(g,1)
    previous=set(collection.objects)
    w,d,fh,floors=p['w'],p['d'],p['fh'],p['floors'];h=p['height']
    raw=g.inp.outputs
    choice=C.structure_choice(g,1,3)
    # Fixed inhabitable four-wing relationship; only the roof family varies.
    cw=_mul(g,w,.515);cd=_mul(g,d,.455)
    front=_mul(g,d,-.5);back=_mul(g,d,.5)
    cf=_mul(g,cd,-.5);cb=_mul(g,cd,.5)
    left=_mul(g,w,-.5);right=_mul(g,w,.5);cl=_mul(g,cw,-.5);cr=_mul(g,cw,.5)
    pw=C.clamp(g,_mul(g,cw,.245),3.1,4.3,'Passage clear width')
    roofrun=g.math('MINIMUM',_mul(g,_sub(g,w,cw),.25),_mul(g,_sub(g,d,cd),.25))
    rise=g.math('MINIMUM',p['rise'],
                _mul(g,roofrun,1.18),'Roof pitch follows viable wing depth')
    wall=[];surface=[];hosts=[]
    outerhalf=_mul(g,_sub(g,w,pw),.5);innerhalf=_mul(g,_sub(g,cw,pw),.5)
    ob=_bays(g,outerhalf,p['units']);ib=_bays(g,innerhalf,p['units'],2.3)
    for inside,plane,span,bays,start in ((False,front,outerhalf,ob,left),(True,cf,innerhalf,ib,cl)):
        angle=math.pi if inside else 0.
        # Mirrored surfaces point toward the court. Their X ordering reverses.
        starts=( (_mul(g,pw,-.5),cr) if inside else (left,_mul(g,pw,.5)) )
        for i,x in enumerate(starts):
            _face(g,collection,mats,wall,surface,hosts,span,fh,floors,bays,(x,plane,0),angle,
                  ('Court' if inside else 'Street')+' front flank '+str(i),opening=(.24,.76,.29,.80))
        _face(g,collection,mats,wall,surface,hosts,pw,fh,_sub(g,floors,1),1,
              (_mul(g,pw,.5 if inside else -.5),plane,fh),angle,
              ('Court' if inside else 'Street')+' central upper sash')
    _face(g,collection,mats,wall,surface,hosts,w,fh,floors,_bays(g,w,p['units']),
          (right,back,0),math.pi,'Street rear sashes')
    _face(g,collection,mats,wall,surface,hosts,d,fh,floors,_bays(g,d,p['units']),
          (left,back,0),-math.pi/2,'Street left sashes')
    _face(g,collection,mats,wall,surface,hosts,d,fh,floors,_bays(g,d,p['units']),
          (right,front,0),math.pi/2,'Street right sashes')
    # Only public street faces receive the stone lintel / brick dressing.
    for span,bays,origin,angle,label in (
            (outerhalf,ob,(left,front,0),0.,'Street front left dressing'),
            (outerhalf,ob,(_mul(g,pw,.5),front,0),0.,'Street front right dressing'),
            (w,_bays(g,w,p['units']),(right,back,0),math.pi,'Street rear dressing'),
            (d,_bays(g,d,p['units']),(left,back,0),-math.pi/2,'Street left dressing'),
            (d,_bays(g,d,p['units']),(right,front,0),math.pi/2,'Street right dressing')):
        surface.append(_street_dressing(g,mats,span,fh,floors,bays,origin,angle,label))
    rb=_add(g,_mul(g,g.math('FLOOR',_div(g,_bays(g,cw,p['units'],2.4,3),2)),2),1)
    _face(g,collection,mats,wall,surface,hosts,cw,fh,floors,rb,(cl,cb,0),0.,'Court rear entry stair bays',
          opening=(.26,.74,.30,.80),door=g.math('FLOOR',_div(g,rb,2)))
    sideb=_add(g,_mul(g,g.math('FLOOR',_div(g,_bays(g,cd,p['units'],2.45,3),2)),2),1)
    _face(g,collection,mats,wall,surface,hosts,cd,fh,floors,sideb,(cl,cf,0),math.pi/2,'Court left service bays',door=g.math('FLOOR',_div(g,sideb,2)))
    _face(g,collection,mats,wall,surface,hosts,cd,fh,floors,sideb,(cr,cb,0),-math.pi/2,'Court right service bays',door=g.math('FLOOR',_div(g,sideb,2)))
    _split_wall_perimeters(set(collection.objects)-previous)
    wall.append(_boundary_arch(g,collection,mats,pw,_sub(g,cf,front),fh,front))
    shell=C.close_shell(g,wall,h,label='Continuous court and clear passage shell')
    roof,roofdressing,roofhosts=_court_roof_options(g,collection,mats,w,cw,d,cd,h,rise,fh,choice)
    surface += [_arch_trim(g,collection,mats,pw,fh,front,cf),roofdressing]
    hosts.append(roofhosts)
    # Formal street lintels/sills and quiet inner service bands keep the type
    # legible before any minor component choice is made.
    courses=[]
    for plane,length,axis in ((front,w,0),(back,w,0),(left,d,1),(right,d,1)):
        for zz,thickness in ((h,.25),(_mul(g,fh,1.04),.16),(_mul(g,h,.73),.16)):
            size=(length,.22,thickness) if axis==0 else (.22,length,thickness)
            pos=(0,plane,zz) if axis==0 else (plane,0,zz)
            courses.append(C.box(g,mats,'trim',size,pos,'Street stone string course'))
    for xx in (left,right):
        for yy in (front,back):courses.append(C.box(g,mats,'secondarywall',(.44,.30,h),(xx,yy,_mul(g,h,.5)),'Corner brick pier'))
    for xx in (-.90,.90):courses.append(C.box(g,mats,'secondarywall',(.23,.16,h),(xx,cb,_mul(g,h,.5)),'Quiet court rear stair pier'))
    for plane in (cl,cr):
        for yy in (-.83,.83):courses.append(C.box(g,mats,'secondarywall',(.16,.22,h),(plane,yy,_mul(g,h,.5)),'Court side entry stair pier'))
    for xx in (_add(g,left,.40),_sub(g,right,.40)):
        courses.append(C.box(g,mats,'metal',(.10,.10,h),(xx,_sub(g,front,.19),_mul(g,h,.5)),'Supported rainwater pipe'))
    surface.append(g.join(courses))
    paving=C.box(g,mats,'base',(cw,cd,.09),(0,0,-.045),'Clear court paving')
    passage=C.box(g,mats,'base',(pw,_sub(g,cf,front),.09),(0,_mul(g,_add(g,cf,front),.5),-.045),'Passage walking plane')
    hosts.append(C.host(g,g.vector(y=_mul(g,_add(g,front,cf),.5),z=0),2,1199,g.vector(pw,_sub(g,cf,front),_mul(g,fh,.64))))
    g.tree['pcg2_relationships']=json.dumps(['four perimeter wings / real open courtyard','ground street-court vaulted passage','formal street versus service court facades','joined annular roof / ridge-supported chimneys'])
    g.tree['pcg2_structure_options']=json.dumps(['continuous pitched ring roof','grouped street attic gables','masonry roof terrace with low corner roof rooms'])
    return C.finish(g,1,shell,g.join([roof,paving,passage]),g.join(surface),g.join(hosts),
                    {'width':w,'depth':d,'height':h,'floors':floors,'floor_height':fh,'court_width':cw,'court_depth':cd,'passage_width':pw,
                     'roof_rise':_select(g,choice,rise,rise,0.,'Resolved courtyard pitch',kind='FLOAT')})


def _stair_patterns(collection,mats):
    """Two nine-tread open return flights and safe half-landing boundaries."""
    slots=[mats[k] for k in C.KEYS]
    flight=MeshBuilder(slots);land=MeshBuilder(slots)
    fh=3.1;toe=1.9;run=2.52;back=toe+run;steps=9;tread=.28
    land.box((0,1.55,-.085),(2.38,.9,.17),2)
    for xx in (-1.19,1.19):railing(land,(xx,1.18,0),(xx,1.96,0),mi=4,width=.055)
    flight.box((0,back+.45,fh/2-.085),(2.38,.90,.17),2)
    railing(flight,(-1.19,back+.88,fh/2),(1.19,back+.88,fh/2),mi=4,width=.055)
    for xx in (-1.19,1.19):
        railing(flight,(xx,back,fh/2),(xx,back+.88,fh/2),mi=4,width=.055)
        flight.beam((xx,back+.45,0),(xx,back+.45,fh/2-.08),.12,2)
    for side,xx in enumerate((-.60,.60)):
        direction=1 if side==0 else -1;sy=toe if side==0 else back;sz=0 if side==0 else fh/2
        for step in range(steps):
            zz=sz+(step+1)*fh/(steps*2)
            flight.box((xx,sy+direction*(step+.5)*tread,zz-.045),(1.04,.291,.09),2)
        for dx in (-.47,.47):
            a=(xx+dx,sy,sz+fh/36);b=(xx+dx,sy+direction*run,sz+fh/2)
            flight.beam((a[0],a[1],a[2]-.15),(b[0],b[1],b[2]-.15),.11,2)
            railing(flight,a,b,mi=4,width=.055)
    return tuple(C.template(collection,mats,name,m.vertices,m.faces,m.material_indices)
                 for name,m in (('PCG2_Dogleg_OneStoreyOpenReturnStair',flight),('PCG2_Dogleg_GalleryStairLanding',land)))


def _access_service_openings(objects):
    """Replace each access cell with two sealed recessed exterior apertures."""
    targets=[o for o in objects if o.type=='MESH' and o.name.startswith(
             ('PCG2_Tile_L main north access','PCG2_Tile_L return west access'))]
    for obj in targets:
        verts=[];faces=[];indices=[]
        def quad(points,mi):
            start=len(verts);verts.extend(points);faces.append(tuple(range(start,start+4)));indices.append(mi)
        xs=(0.,.37,.63,.75,.92,1.);zs=(0.,.005,.53,.70,.74,1.)
        for i in range(5):
            for j in range(5):
                a,b=xs[i:i+2];lo,hi=zs[j:j+2]
                door=i==1 and lo>=.005-1e-7 and hi<=.70+1e-7
                service=i==3 and lo>=.53-1e-7 and hi<=.74+1e-7
                inset=door or service;yy=.12 if inset else 0.
                quad([(a,yy,lo),(b,yy,lo),(b,yy,hi),(a,yy,hi)],6 if door else 5 if service else 0)
                if inset:
                    # Reveal only the actual aperture perimeter; subdivision
                    # inside a tall door does not make concealed internal faces.
                    lower=.005 if door else .53;upper=.70 if door else .74
                    if abs(lo-lower)<1e-7:quad([(a,0,lo),(b,0,lo),(b,yy,lo),(a,yy,lo)],2)
                    if abs(hi-upper)<1e-7:quad([(b,0,hi),(a,0,hi),(a,yy,hi),(b,yy,hi)],2)
                    quad([(a,0,hi),(a,0,lo),(a,yy,lo),(a,yy,hi)],2)
                    quad([(b,0,lo),(b,0,hi),(b,yy,hi),(b,yy,lo)],2)
        old=obj.data;mesh=bpy.data.meshes.new(old.name+'_EntryAndServiceWindow')
        mesh.from_pydata(verts,[],faces)
        for mat in old.materials:mesh.materials.append(mat)
        for polygon,mi in zip(mesh.polygons,indices):polygon.material_index=mi
        mesh.update();obj.data=mesh
        if not old.users:bpy.data.meshes.remove(old)
    # A shared vertical perimeter grid is required at the joins with the end
    # and living cells, despite their different aperture roles.
    for plane in (.005,.53,.70,.74):_split_wall_perimeters(objects,plane)


def _service_frames(g,mats,length,bays,fh,floors,origin,angle,label):
    bw=_div(g,length,bays);cx=_mul(g,bw,.835);cz=_mul(g,fh,.635)
    ww=_mul(g,bw,.17);hh=_mul(g,fh,.21);frames=[]
    for uu in (.75,.92):frames.append(C.box(g,mats,'trim',(.045,.08,_add(g,hh,.045)),(_mul(g,bw,uu),-.04,cz),label+' service jamb'))
    for zz in (.53,.74):frames.append(C.box(g,mats,'trim',(_add(g,ww,.045),.08,.045),(cx,-.04,_mul(g,fh,zz)),label+' service head sill'))
    row=C.repeat(g,g.join(frames),bays,g.vector(x=bw),label=label+' service bays')
    geometry=C.repeat(g,row,floors,g.vector(z=fh),label=label+' service floors')
    h=C.host(g,g.vector(cx,0,cz),1,4401,g.vector(ww,.12,hh),orientation=(0,0,angle))
    h=C.repeat(g,C.repeat(g,h,bays,g.vector(x=bw),label=label+' service hosts'),floors,g.vector(z=fh),label=label+' service floor hosts')
    return tuple(C.transform(g,geo,g.vector(*origin),rotation=g.vector(z=angle),label=label+' access facade') for geo in (geometry,h))


def _gallery_guard(g,mats,length,x,y,z,axis,label):
    # One top rail, one lower rail and repeated vertical posts. There is no
    # mesh across a circulation lane, stair mouth or the L-gallery elbow.
    vertical=C.box(g,mats,'metal',(.045,.045,1.08),(0,0,.54),label+' post')
    count=g.math('MAXIMUM',g.math('ROUND',_div(g,length,.24)),2)
    pitch=_div(g,length,_sub(g,count,1))
    posts=C.repeat(g,vertical,count,g.vector(x=pitch if axis==0 else 0,y=pitch if axis==1 else 0),label=label+' posts')
    parts=[posts]
    for zz in (.48,1.08):
        parts.append(C.box(g,mats,'metal',(length,.055,.055) if axis==0 else (.055,length,.055),
                           (_mul(g,length,.5),0,zz) if axis==0 else (0,_mul(g,length,.5),zz),label+' horizontal rail'))
    return C.transform(g,g.join(parts),g.vector(x,y,z),label=label+' supported edge')


def _balconies(g,mats,length,bays,projection,fh,floors,origin,angle,label,choice):
    bw=_div(g,length,bays)
    isolated=g.math('GREATER_THAN',choice,1.5)
    balconywidth=g.switch('FLOAT',isolated,bw,_mul(g,bw,.84),label+' separate balcony width')
    margin=_mul(g,_sub(g,bw,balconywidth),.5)
    slab=C.box(g,mats,'trim',(balconywidth,projection,.18),(_mul(g,bw,.5),_mul(g,projection,-.5),-.09),label+' slab')
    privacy=C.box(g,mats,'secondarywall',(.10,_sub(g,projection,.03),2.20),(margin,_mul(g,projection,-.5),1.10),label+' bay privacy partition')
    rightprivacy=C.box(g,mats,'secondarywall',(.10,_sub(g,projection,.03),2.20),(_sub(g,bw,margin),_mul(g,projection,-.5),1.10),label+' separate balcony end partition')
    panel=C.box(g,mats,'secondarywall',(balconywidth,.12,.74),(_mul(g,bw,.5),_add(g,_neg(g,projection),.07),.37),label+' low parapet')
    metalguard=_gallery_guard(g,mats,balconywidth,margin,_neg(g,projection),0,0,label+' balcony')
    guard=_select(g,choice,metalguard,g.join([metalguard,panel]),g.join([metalguard,panel]),label+' roof-family compatible balcony guard')
    endguard=g.switch('GEOMETRY',isolated,None,rightprivacy,label+' independent balcony right wall')
    unit=g.join([slab,privacy,guard,endguard])
    row=C.repeat(g,unit,bays,g.vector(x=bw),label=label+' apartment bays')
    end=C.box(g,mats,'secondarywall',(.10,_sub(g,projection,.03),2.20),(length,_mul(g,projection,-.5),1.10),label+' final end partition')
    end=g.switch('GEOMETRY',isolated,end,None,label+' continuous row final wall')
    floorsgeo=C.repeat(g,g.join([row,end]),floors,g.vector(z=fh),label=label+' balcony floors')
    return C.transform(g,floorsgeo,g.vector(*origin),rotation=g.vector(z=angle),label=label+' living facade')


def _build_dogleg(collection,mats):
    g=C.graph(4);p=C.parameters(g,4);raw=g.inp.outputs
    previous=set(collection.objects)
    w,d,fh,floors=p['w'],p['d'],p['fh'],p['floors']
    h=p['height'];front=_mul(g,d,-.5);back=_mul(g,d,.5);left=_mul(g,w,-.5);right=_mul(g,w,.5)
    choice=C.structure_choice(g,4,3)
    thick=C.clamp(g,_mul(g,d,.325),4.8,6.8,'Fixed L-wing inhabited depth')
    innerfront=_add(g,front,thick);innerx=_sub(g,right,thick)
    mainlen=_sub(g,w,thick);returnlen=_sub(g,d,thick)
    mainbays=_bays(g,mainlen,p['units'],4.,3);returnbays=_bays(g,returnlen,p['units'],4.,2)
    projection=_select(g,choice,1.35,1.48,1.55,'Compatible balcony projection',kind='FLOAT')
    gallery=1.4
    walls=[];surface=[];hosts=[]
    # The four long faces have two different semantic families. Entrance
    # thresholds and balcony doors use the same Z=0 floor datum as slabs.
    _face(g,collection,mats,walls,surface,hosts,mainlen,fh,floors,mainbays,(left,front,0),0.,'L main south living',
          opening=(.18,.82,.018,.72),kind='window')
    _face(g,collection,mats,walls,surface,hosts,returnlen,fh,floors,returnbays,(right,innerfront,0),math.pi/2,'L return east living',
          opening=(.18,.82,.018,.72),kind='window')
    _face(g,collection,mats,walls,surface,hosts,mainlen,fh,floors,mainbays,(innerx,innerfront,0),math.pi,'L main north access',
          opening=(.37,.63,.005,.70),kind='door')
    _face(g,collection,mats,walls,surface,hosts,returnlen,fh,floors,returnbays,(innerx,back,0),-math.pi/2,'L return west access',
          opening=(.37,.63,.005,.70),kind='door')
    # Blank elbow/ends cannot acquire living balconies or gallery doors.
    _face(g,collection,mats,walls,surface,hosts,thick,fh,floors,1,(innerx,front,0),0.,'L south core end',opening=(.43,.57,.28,.74))
    _face(g,collection,mats,walls,surface,hosts,thick,fh,floors,1,(right,front,0),math.pi/2,'L east core end',opening=(.39,.61,.28,.74))
    _face(g,collection,mats,walls,surface,hosts,thick,fh,floors,1,(right,back,0),math.pi,'L north end',opening=(.38,.62,.30,.73))
    _face(g,collection,mats,walls,surface,hosts,thick,fh,floors,1,(left,innerfront,0),-math.pi/2,'L west end',opening=(.38,.62,.30,.73))
    _access_service_openings(set(collection.objects)-previous)
    for length,bays,origin,angle,label in ((mainlen,mainbays,(innerx,innerfront,0),math.pi,'Main high service windows'),
                                          (returnlen,returnbays,(innerx,back,0),-math.pi/2,'Return high service windows')):
        frames,servicehosts=_service_frames(g,mats,length,bays,fh,floors,origin,angle,label)
        surface.append(frames);hosts.append(servicehosts)
    shell=C.close_shell(g,walls,h,label='Dedicated continuous L-slab exterior')
    essential=[]
    slabA=C.box(g,mats,'trim',(mainlen,gallery,.17),(_mul(g,_add(g,left,innerx),.5),_add(g,innerfront,gallery/2),-.085),'Main access gallery')
    slabB=C.box(g,mats,'trim',(gallery,returnlen,.17),(_sub(g,innerx,gallery/2),_mul(g,_add(g,innerfront,back),.5),-.085),'Return access gallery')
    essential.append(C.repeat(g,g.join([slabA,slabB]),floors,g.vector(z=fh),label='Continuous L-gallery floor datums'))
    essential.append(_balconies(g,mats,mainlen,mainbays,projection,fh,floors,(left,front,0),0,'South living balconies',choice))
    essential.append(_balconies(g,mats,returnlen,returnbays,projection,fh,floors,(right,innerfront,0),math.pi/2,'East living balconies',choice))
    # The stair reservation is stable and removes exactly one guard interval.
    stairx=_add(g,left,1.6)
    guards=[]
    guards.append(_gallery_guard(g,mats,.38,left,_add(g,innerfront,1.37),0,0,'Gallery before stair'))
    railstart=_add(g,stairx,1.22);railend=_sub(g,innerx,1.37)
    guards.append(_gallery_guard(g,mats,_sub(g,railend,railstart),railstart,_add(g,innerfront,1.37),0,0,'Gallery after stair'))
    guards.append(_gallery_guard(g,mats,_sub(g,returnlen,1.4),_sub(g,innerx,1.37),_add(g,innerfront,1.37),0,1,'Return gallery outer edge'))
    guards.append(_gallery_guard(g,mats,1.37,_sub(g,innerx,1.37),_sub(g,back,.03),0,0,'Return gallery end guard'))
    essential.append(C.repeat(g,g.join(guards),floors,g.vector(z=fh),label='Gallery guards respect stair and elbow openings'))
    stair,landing=_stair_patterns(collection,mats)
    flight=C.deform(g,stair,z=_div(g,fh,3.1),translation=g.vector(stairx,innerfront,0),label='Stair risers follow live floor height')
    land=C.deform(g,landing,translation=g.vector(stairx,innerfront,0),label='Landing slab top equals gallery floor')
    essential.append(C.repeat(g,flight,_sub(g,floors,1),g.vector(z=fh),label='Open return flights between floors'))
    essential.append(C.repeat(g,land,floors,g.vector(z=fh),label='Safe stair landings at every gallery datum'))
    # One explicit exposed L prism. Boolean union of merely touching cubes can
    # produce a sub-micron sliver when their centre/size arithmetic reaches the
    # same corner through different float operations. This boundary uses each
    # semantic corner once, leaves the elbow open, and has no hidden join face.
    roof_outline=[(-.5,0.,-.5,0.),(.5,0.,-.5,0.),(.5,0.,.5,0.),
                  (.5,-1.,.5,0.),(.5,-1.,-.5,1.),(-.5,0.,-.5,1.)]
    roof_verts=[_P(xw=xx,xc=xt,yd=yy,yc=yt,h=1.,z=zz)
                for zz in (0.,.17) for xx,xt,yy,yt in roof_outline]
    roof_faces=[tuple(reversed(range(6))),tuple(range(6,12))]
    roof_faces.extend((i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6))
    roof=_coeff_template(g,collection,mats,'PCG2_Dogleg_JoinedLFlatRoof',
                         roof_verts,roof_faces,[1]*len(roof_faces),w,thick,d,thick,h,0.,fh)
    essential.append(g.material(roof,mats['roof'],'Joined L roof material'))
    standardparapet=C.clamp(g,p['rise'],.45,.95,'Parapet height')
    parapeth=_select(g,choice,standardparapet,0.,standardparapet,'Resolved L parapet',kind='FLOAT')
    outline=[(w,0,front,0),(d,right,0,1),(thick,_mul(g,_add(g,innerx,right),.5),back,0),
             (returnlen,innerx,_mul(g,_add(g,innerfront,back),.5),1),
             (mainlen,_mul(g,_add(g,left,innerx),.5),innerfront,0),(thick,left,_mul(g,_add(g,front,innerfront),.5),1)]
    parapets=[];copings=[]
    for length,xx,yy,axis in outline:
        parapets.append(C.box(g,mats,'wall',(length,.18,standardparapet) if axis==0 else (.18,length,standardparapet),
                               (xx,yy,_add(g,_add(g,h,.17),_mul(g,standardparapet,.5))),'Exposed L parapet'))
        copings.append(C.box(g,mats,'trim',(_add(g,length,.06),.25,.08) if axis==0 else (.25,_add(g,length,.06),.08),
                             (xx,yy,_add(g,_add(g,h,.21),standardparapet)),'L parapet coping'))
    parapetgeo=g.join(parapets)
    # Independent, shallow gable segments leave a 0.24m supported expansion
    # joint at the elbow. They cannot collide despite perpendicular ridges.
    pitchedrise=C.clamp(g,_mul(g,p['rise'],2.1),1.25,2.,'Segmented roof rise')
    mainroof=_gable_roof(g,collection,mats,_sub(g,mainlen,.24),_add(g,thick,.52),pitchedrise,
                         g.vector(_mul(g,_add(g,left,innerx),.5),_mul(g,_add(g,front,innerfront),.5),_add(g,h,.17)),
                         g.vector(),'L_MainSegmentedGable')
    returnroof=_gable_roof(g,collection,mats,_add(g,d,.52),_sub(g,thick,.24),pitchedrise,
                           g.vector(_mul(g,_add(g,innerx,right),.5),0,_add(g,h,.17)),
                           g.vector(z=math.pi/2),'L_ReturnSegmentedGable')
    # A single closed expanded L canopy covers the top-floor living balconies
    # and gallery. Its 1.6m courtward eave ends before the flight toe at 1.9m.
    # It changes the whole top-floor silhouette while retaining a clear court.
    eaveoutline=[_P(xw=-.5,x=-.35,yd=-.5,y=-1.72),
                 _P(xw=.5,x=1.72,yd=-.5,y=-1.72),
                 _P(xw=.5,x=1.72,yd=.5,y=.35),
                 _P(xw=.5,xc=-1.,x=-1.6,yd=.5,y=.35),
                 _P(xw=.5,xc=-1.,x=-1.6,yd=-.5,yc=1.,y=1.6),
                 _P(xw=-.5,x=-.35,yd=-.5,yc=1.,y=1.6)]
    eaveverts=[tuple([*p0[:6],1.,0.,0.,zz]) for zz in (.17,.39) for p0 in eaveoutline]
    eavefaces=[tuple(reversed(range(6))),tuple(range(6,12))]
    eavefaces.extend((i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6))
    deepeave=_coeff_template(g,collection,mats,'PCG2V2_Dogleg_DeepTopStoreyEave',
                            eaveverts,eavefaces,[1]*len(eavefaces),w,thick,d,thick,h,0.,fh)
    essential.append(_select(g,choice,parapetgeo,g.join([mainroof,returnroof]),g.join([deepeave,parapetgeo]),'L complete upper structure family'))
    surface.append(_select(g,choice,g.join(copings),None,g.join(copings),'Roof-family-compatible L coping'))
    roofhost=C.host(g,g.vector(_mul(g,_add(g,left,innerx),.5),_mul(g,_add(g,front,innerfront),.5),_add(g,h,.17)),
                    3,4130,g.vector(mainlen,thick,.17))
    pitchedhost=C.host(g,g.vector(_mul(g,_add(g,left,innerx),.5),_mul(g,_add(g,front,innerfront),.5),_add(g,_add(g,h,.17),pitchedrise)),
                       3,4131,g.vector(mainlen,thick,pitchedrise))
    eavehost=C.host(g,g.vector(_mul(g,_add(g,left,innerx),.5),_mul(g,_add(g,front,innerfront),.5),_add(g,h,.39)),
                    3,4132,g.vector(mainlen,_add(g,thick,3.32),.22))
    hosts.append(_select(g,choice,roofhost,pitchedhost,eavehost,'Roof-family-compatible L hosts'))
    # Reserve the whole stair flight beyond local y=1.9. The canopy stays over
    # the gallery (y=0..1.3), and remains below even the minimum-height upper
    # landing: canopy top <= FH-.325, landing underside = FH-.17.
    canopyz=g.math('MINIMUM',2.65,_sub(g,fh,.40),'Canopy clears upper landing at every legal floor height')
    supporth=_sub(g,canopyz,.07)
    essential.append(C.box(g,mats,'trim',(3.2,1.3,.15),(stairx,_add(g,innerfront,.65),canopyz),'Stair arrival canopy'))
    # Posts stand at the outer gallery margin, outside the stair mouth's
    # +/-1.22m reservation, with a 1.25m unobstructed circulation strip.
    for sx in (-1.5,1.5):essential.append(C.box(g,mats,'metal',(.10,.10,supporth),
                                               (_add(g,stairx,sx),_add(g,innerfront,1.30),_mul(g,supporth,.5)),'Canopy front support'))
    # Service condensers are supported on balcony brackets and never emitted
    # into the common access gallery. Variation is surface-only.
    bw=_div(g,mainlen,mainbays)
    equipment=C.box(g,mats,'trim',(.75,.38,.56),(_mul(g,bw,.74),-.24,.42),'Balcony condenser')
    brackets=[C.box(g,mats,'metal',(.07,.48,.08),(_add(g,_mul(g,bw,.74),xx),-.24,.10),'Condenser bracket') for xx in (-.26,.26)]
    unit=g.join([equipment,*brackets])
    row=C.repeat(g,unit,mainbays,g.vector(x=bw),label='Supported service bay rhythm')
    services=C.repeat(g,row,floors,g.vector(z=fh),label='Balcony equipment floors')
    services=C.transform(g,services,g.vector(left,front,0))
    use=g.math('GREATER_THAN',C.random(g,raw['Surface Seed'],440),.35)
    surface.append(g.switch('GEOMETRY',use,None,services,'Optional supported balcony services'))
    hosts.append(C.host(g,g.vector(stairx,_add(g,innerfront,1.55),0),4,4199,g.vector(2.38,5.32,h)))
    g.tree['pcg2_relationships']=json.dumps(['dedicated open L slab','south-east living / north-west access faces','continuous L gallery / no rail across elbow','open return stairs / gallery floor and entrance sill alignment','parapet follows exposed perimeter'])
    g.tree['pcg2_structure_options']=json.dumps(['flat roof with continuous metal-guard balconies','segmented gable roofs with continuous masonry balconies','deep top-storey eave with separate apartment balconies'])
    return C.finish(g,4,shell,g.join(essential),g.join(surface),g.join(hosts),
                    {'width':w,'depth':d,'height':h,'floors':floors,'floor_height':fh,'wing_depth':thick,'main_bays':mainbays,'return_bays':returnbays,'balcony_projection':projection,'gallery_width':gallery,'parapet_height':parapeth})


def build_profiles(collection,palettes):
    """Build independent ring-court and L-gallery groups into a hidden asset collection."""
    def palette(pid):
        if isinstance(palettes,dict) and 'wall' in palettes:return palettes
        return palettes[pid]
    return {1:_build_courtyard(collection,palette(1)),4:_build_dogleg(collection,palette(4))}
