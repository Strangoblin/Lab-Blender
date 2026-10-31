"""Finite orthogonal frame grammar and native GN semantic deformation.

Only new datablocks. Three independent random streams. The declaration carrier
contains boundary coordinates, never a collection of complete building models.
"""
import json
import math

import bpy

from build_building_pcg import Graph
import pcg_structure_core as old

VERSION = 1
SCHEMA = 2
LABELS = ('VictorianTerrace', 'CotswoldCottage', 'KyotoMachiya',
          'JapaneseSuburban', 'BritishApartment', 'ModernOfficeTower',
          'JapaneseApartment', 'BritishCourtyardTerrace')
FRAME_LABELS = ('Rectangle', 'L', 'MainLowWing', 'CornerTerrace', 'U', 'Ring', 'PodiumTower')
COORDINATES = ('xw','xt','yd','yt','zmain','zwing','zpodium','zfixed','zroof')
OUTPUTS = old.OUTPUTS + ('Frame Specification','Facade Segments','Junctions','Access','Access Responsibilities')
INPUTS = [
    ('Building Type','Int',4,0,7,'Independent new typology IDs; accepted Profile IDs stay in the older groups.'),
    ('Footprint Width','Float',30.,4.,180.,'New frame envelope in metres; old Width remains in accepted groups.'),
    ('Footprint Depth','Float',24.,4.,160.,'New frame envelope; attachments have their own exterior clearance.'),
    ('Floors','Int',8,1,60,'Highest occupied body level; all arms share Floor Height.'),
    ('Floor Height','Float',3.2,2.4,6.), ('Roof Height','Float',2.0,.1,6.),
    ('Units','Int',4,1,12,'Terrace facade rhythm; all buildings remain exterior-only.'),
    ('Frame Seed','Int',7,0,100000), ('Frame Variation','Bool',True),
    ('Frame Mode','Int',0,0,7,'0 Auto; 1 Rectangle; 2 L; 3 Main+LowWing; 4 CornerTerrace; 5 U; 6 Ring; 7 PodiumTower.'),
    ('Height Mode','Int',0,0,2,'0 Auto; 1 Equal; 2 Main high / wing low. Unsupported locks are invalid.'),
    ('Wing Ratio','Int',0,0,3,'0 Auto; 1 0.24; 2 0.30; 3 0.34 of each envelope axis.'),
    ('Mirror Mode','Int',0,0,2,'0 Auto; 1 Normal; 2 Mirror across X. Street face stays on -Y.'),
    ('Street Rotation','Int',0,0,3,'Quarter turns of the entire local street frame.'),
    ('Structure Seed','Int',7,0,100000), ('Structure Variation','Bool',True),
    ('Roof Mode','Int',0,0,3,'0 Auto; 1 pitched/gable; 2 hip; 3 flat. Ring pitched roof has mitered corner hips.'),
    ('Bay Mode','Int',0,0,2,'0 Auto; 1 None; 2 Canted. Terrace street faces only.'),
    ('Balcony Mode','Int',0,0,2,'0 Auto; 1 Off; 2 On. Japanese house/apartment compatible faces only.'),
    ('Setback Mode','Int',0,0,2,'0 Auto; 1 Off. New composed frames reserve upper connections; use the accepted structure group for top setbacks.'),
    ('Mechanical Mode','Int',0,0,2,'0 Auto; 1 Off; 2 Roof equipment. Flat modern types only.'),
    ('Density Mode','Int',0,0,3,'0 Auto; 1 Coarse; 2 Regular; 3 Fine compatible openings.'),
    ('Seed','Int',7,0,100000), ('Variation','Bool',True), ('Details','Bool',True),
]
DEFAULTS = {
    0: dict(width=24.,depth=18.,floors=2,fh=3.1,units=5,rise=2.5),
    1: dict(width=16.,depth=12.,floors=2,fh=2.9,units=1,rise=2.4),
    2: dict(width=12.,depth=16.,floors=2,fh=2.8,units=3,rise=1.8),
    3: dict(width=16.,depth=13.,floors=2,fh=3.0,units=1,rise=2.),
    4: dict(width=36.,depth=30.,floors=8,fh=3.15,units=1,rise=2.),
    5: dict(width=32.,depth=27.,floors=18,fh=3.4,units=1,rise=2.),
    6: dict(width=38.,depth=32.,floors=9,fh=3.0,units=1,rise=2.),
    7: dict(width=38.,depth=32.,floors=2,fh=3.1,units=8,rise=2.5),
}
SUPPORTED = {0:(0,3),1:(0,2),2:(0,),3:(0,2),4:(0,1,4,5,6),5:(0,1,6),6:(0,1,4,5,6),7:(5,)}
ROOFS = {0:(1,),1:(1,),2:(1,),3:(1,2,3),4:(3,),5:(3,),6:(3,),7:(1,)}
DERIVED = [('Frame '+name,'Float',1.) for name in ('width','depth','tx','ty','floors','wing_floors','podium_floors','fh','rise')]
DERIVED += [('Resolved '+name,'Int',0) for name in ('bay','balcony','mechanical','density','roof')]


def named(g,name,kind='FLOAT'):
    n=g.node('GeometryNodeInputNamedAttribute','Read '+name,data_type=kind)
    g.put(n,'Name',name)
    return n.outputs['Attribute']


def store(g,geo,name,value,kind='INT',domain='POINT'):
    return old.store(g,geo,name,value,kind,domain)


def carrier_object(name,vertices,faces,collection,face_records=None):
    mesh=bpy.data.meshes.new(name+'_Mesh')
    mesh.from_pydata([(v[0]+v[1]*.3,v[2]+v[3]*.3,sum(v[4:8])+v[8]*.2) for v in vertices],[],faces)
    for i,key in enumerate(COORDINATES):
        attr=mesh.attributes.new('pcgf_c_'+key,'FLOAT','POINT')
        attr.data.foreach_set('value',[float(v[i]) for v in vertices])
    if face_records:
        keys=set(k for r in face_records for k,v in r.items() if isinstance(v,(int,bool)))
        for key in sorted(keys):
            attr=mesh.attributes.new(key,'INT','FACE')
            attr.data.foreach_set('value',[int(r.get(key,0)) for r in face_records])
    mesh.update()
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj)
    obj.hide_render=True;obj.hide_set(True)
    obj['pcgf_role']='Symbolic boundary declaration; not a finished building asset'
    return obj


def coordinate(g,v,p):
    def sumterms(terms):
        result=0.
        for coef,val in terms:
            if coef:result=g.math('ADD',result,g.math('MULTIPLY',coef,val))
        return result
    x=sumterms(((v[0],p['width']),(v[1],p['tx'])))
    y=sumterms(((v[2],p['depth']),(v[3],p['ty'])))
    z=sumterms(((v[4],p['floors']),(v[5],p['wing_floors']),(v[6],p['podium_floors']),(v[7],1.)))
    z=g.math('ADD',g.math('MULTIPLY',z,p['fh']),g.math('MULTIPLY',v[8],p['rise']))
    return g.vector(x,y,z)


def deform(g,geo,p):
    fields=[named(g,'pcgf_c_'+key) for key in COORDINATES]
    x=g.math('ADD',g.math('MULTIPLY',fields[0],p['width']),g.math('MULTIPLY',fields[1],p['tx']))
    y=g.math('ADD',g.math('MULTIPLY',fields[2],p['depth']),g.math('MULTIPLY',fields[3],p['ty']))
    z=0.
    for i,key in ((4,'floors'),(5,'wing_floors'),(6,'podium_floors')):z=g.math('ADD',z,g.math('MULTIPLY',fields[i],p[key]))
    z=g.math('ADD',z,fields[7]);z=g.math('ADD',g.math('MULTIPLY',z,p['fh']),g.math('MULTIPLY',fields[8],p['rise']))
    n=g.node('GeometryNodeSetPosition','Evaluate symbolic frame coordinates')
    g.put(n,'Geometry',geo);g.put(n,'Position',g.vector(x,y,z))
    return n.outputs['Geometry']


def draw(g,seed,switch,channel,count):
    n=g.node('FunctionNodeRandomValue','Independent '+seed+' choice '+str(channel),data_type='INT')
    identity=g.node('FunctionNodeInputInt','Declared semantic random key '+str(channel),integer=channel)
    g.put(n,'Min',0);g.put(n,'Max',count-1);g.put(n,'ID',identity.outputs[0]);g.put(n,'Seed',g.inp.outputs[seed])
    return g.switch('INT',g.inp.outputs[switch],0,n.outputs['Value'])


def _and(g,*items):return old._and(g,items)
def _or(g,*items):return old._or(g,items)
def eq(g,a,b):return g.math('COMPARE',a,b)


def candidates(typ,stage=3):
    rows=[]
    for topo in SUPPORTED[typ]:
        heights=(0,1) if topo in (1,4) else (1,) if topo==2 else (0,)
        for hm in heights:
            row=dict(id=topo*10+hm,topology=topo,height_mode=hm,
                             stage=1 if topo in (0,1) else 2 if topo in (2,3,4) else 3,
                             parameters={'Frame Mode':topo+1,'Height Mode':hm+1,'Frame Variation':False})
            if row['stage']<=stage:rows.append(row)
    return rows


def resolve_frame(g,typ,stage=3):
    raw=g.inp.outputs;rows=candidates(typ,stage);eligible=[]
    w,d=raw['Footprint Width'],raw['Footprint Depth']
    ratio=draw(g,'Frame Seed','Frame Variation',30200+typ,3)
    ratio=g.switch('INT',eq(g,raw['Wing Ratio'],0),g.math('SUBTRACT',raw['Wing Ratio'],1),ratio)
    rx=old.choose(g,[.24,.30,.34],ratio,'FLOAT','Frame arm thickness')
    ry=old.choose(g,[.30,.24,.34],ratio,'FLOAT','Secondary arm thickness')
    def terrace_access_possible(topology):
        if typ not in (0,7):return True
        import pcg_frame_carriers as carriers
        carrier=carriers.build_carrier(topology,0,False,1)
        pitch=g.math('MINIMUM',7.,g.math('MAXIMUM',4.6,g.math('DIVIDE',w,raw['Units'])))
        street=[];second=[]
        for seg in carrier['facade_segments']:
            if any(seg['a'][4:8]):continue
            is_second=typ==0 and topology==3 and tuple(seg['normal'])==(-1,0,0)
            dwelling=seg['role']=='street' or is_second or typ==7 and seg['role']=='courtyard'
            if not dwelling:continue
            a,b=seg['a'],seg['b'];normal=seg['normal']
            if normal[1]:
                span=g.math('ABSOLUTE',g.math('ADD',g.math('MULTIPLY',b[0]-a[0],w),g.math('MULTIPLY',b[1]-a[1],g.math('MULTIPLY',w,rx))))
            else:
                span=g.math('ABSOLUTE',g.math('ADD',g.math('MULTIPLY',b[2]-a[2],d),g.math('MULTIPLY',b[3]-a[3],g.math('MULTIPLY',d,ry))))
            possible=g.math('GREATER_THAN',span,g.math('SUBTRACT',pitch,.00001))
            (second if is_second else street).append(possible)
        return _and(g,_or(g,*street),_or(g,*second) if topology==3 else True)
    lowratio=old.choose(g,[.50,.65,.75],draw(g,'Frame Seed','Frame Variation',30400+typ,3),'FLOAT','Low arm storeys')
    possible_wing=g.math('MAXIMUM',1.,g.math('MINIMUM',g.math('SUBTRACT',raw['Floors'],1.),g.math('FLOOR',g.math('MULTIPLY',raw['Floors'],lowratio))))
    pitchclear=g.math('LESS_THAN',raw['Roof Height'],g.math('MULTIPLY',g.math('SUBTRACT',raw['Floors'],possible_wing),raw['Floor Height']))
    for r in rows:
        t=r['topology'];h=r['height_mode']
        dims=(4.,4.) if t==0 else (12.,10.) if t in (2,3) else (20.,18.)
        minf=2 if h or t==5 else 4 if t==6 else 1
        rooflock=_or(g,eq(g,raw['Roof Mode'],0),*[eq(g,raw['Roof Mode'],r) for r in ROOFS[typ]])
        pitch_possible=_or(g,not(h or t==2),pitchclear, _and(g,3 in ROOFS[typ],_or(g,eq(g,raw['Roof Mode'],0),eq(g,raw['Roof Mode'],3))))
        maxfloors={0:4,1:3,2:2,3:3,7:4}.get(typ,60)
        eligible.append(_and(g,_or(g,eq(g,raw['Frame Mode'],0),eq(g,raw['Frame Mode'],t+1)),pitch_possible,terrace_access_possible(t),
                         _or(g,eq(g,raw['Height Mode'],0),eq(g,raw['Height Mode'],h+1)),rooflock,
                         g.math('GREATER_THAN',w,dims[0]-.00001),g.math('GREATER_THAN',d,dims[1]-.00001),
                         g.math('GREATER_THAN',raw['Floors'],minf-.00001),g.math('LESS_THAN',raw['Floors'],maxfloors+.00001)))
    count=0
    for valid in eligible:count=g.math('ADD',count,g.switch('INT',valid,0,1))
    rng=g.node('FunctionNodeRandomValue','Conditional frame selection',data_type='FLOAT')
    identity=g.node('FunctionNodeInputInt','Declared frame key',integer=30100+typ)
    g.put(rng,'Seed',raw['Frame Seed']);g.put(rng,'ID',identity.outputs[0]);g.put(rng,'Min',0.);g.put(rng,'Max',.999999)
    rank=g.math('FLOOR',g.math('MULTIPLY',rng.outputs['Value'],count))
    rank=g.switch('FLOAT',raw['Frame Variation'],0.,rank)
    acc=0.;selected=-1;topo=-1;hm=-1
    for row,ok in zip(rows,eligible):
        hit=_and(g,ok,eq(g,acc,rank))
        selected=g.switch('INT',hit,selected,row['id']);topo=g.switch('INT',hit,topo,row['topology']);hm=g.switch('INT',hit,hm,row['height_mode'])
        acc=g.math('ADD',acc,g.switch('FLOAT',ok,0.,1.))
    mirror=draw(g,'Frame Seed','Frame Variation',30300+typ,2)
    mirror=g.switch('INT',eq(g,raw['Mirror Mode'],0),g.math('SUBTRACT',raw['Mirror Mode'],1),mirror)
    wing=possible_wing
    wing=g.switch('FLOAT',eq(g,hm,1),raw['Floors'],g.math('MINIMUM',g.math('SUBTRACT',raw['Floors'],1),wing))
    podium=g.math('MAXIMUM',1.,g.math('MINIMUM',3.,g.math('FLOOR',g.math('MULTIPLY',raw['Floors'],.2))))
    p=dict(width=w,depth=d,tx=g.math('MULTIPLY',w,rx),ty=g.math('MULTIPLY',d,ry),floors=raw['Floors'],
           wing_floors=wing,podium_floors=podium,fh=raw['Floor Height'],rise=raw['Roof Height'])
    return p,dict(valid=g.math('GREATER_THAN',count,0.),candidate_id=selected,topology=topo,height_mode=hm,mirror=mirror,ratio=ratio)


def resolve_structure(g,typ,frame):
    raw=g.inp.outputs
    # Condition roof sampling on the declared arm/eave clearance first.
    r=draw(g,'Frame Seed','Frame Variation',30400+typ,3)
    ratio=old.choose(g,[.5,.65,.75],r,'FLOAT')
    wf=g.math('MAXIMUM',1.,g.math('MINIMUM',g.math('SUBTRACT',raw['Floors'],1.),g.math('FLOOR',g.math('MULTIPLY',raw['Floors'],ratio))))
    clear=_or(g,eq(g,frame['height_mode'],0),g.math('LESS_THAN',raw['Roof Height'],g.math('MULTIPLY',g.math('SUBTRACT',raw['Floors'],wf),raw['Floor Height'])))
    eligible=[True if roof==3 else clear for roof in ROOFS[typ]]
    count=0.
    for ok in eligible:count=g.math('ADD',count,g.switch('FLOAT',ok,0.,1.))
    rnd=g.node('FunctionNodeRandomValue','Conditional compatible roof choice',data_type='FLOAT')
    identity=g.node('FunctionNodeInputInt','Declared roof key',integer=40100+typ)
    g.put(rnd,'ID',identity.outputs[0]);g.put(rnd,'Seed',raw['Structure Seed']);g.put(rnd,'Min',0.);g.put(rnd,'Max',.999999)
    idx=g.math('FLOOR',g.math('MULTIPLY',rnd.outputs['Value'],count));idx=g.switch('FLOAT',raw['Structure Variation'],0.,idx)
    roof=-1;acc=0.
    for value,ok in zip(ROOFS[typ],eligible):
        roof=g.switch('INT',_and(g,ok,eq(g,acc,idx)),roof,value)
        acc=g.math('ADD',acc,g.switch('FLOAT',ok,0.,1.))
    roof=g.switch('INT',eq(g,raw['Roof Mode'],0),raw['Roof Mode'],roof)
    bay=draw(g,'Structure Seed','Structure Variation',40200+typ,2) if typ in (0,7) else 0
    bay=g.switch('INT',eq(g,raw['Bay Mode'],0),g.math('SUBTRACT',raw['Bay Mode'],1),bay)
    balcony=draw(g,'Structure Seed','Structure Variation',40300+typ,2) if typ in (3,6) else 0
    balcony=g.switch('INT',eq(g,raw['Balcony Mode'],0),g.math('SUBTRACT',raw['Balcony Mode'],1),balcony)
    mechanical=draw(g,'Structure Seed','Structure Variation',40400+typ,2) if typ in (4,5,6) else 0
    mechanical=g.switch('INT',eq(g,raw['Mechanical Mode'],0),g.math('SUBTRACT',raw['Mechanical Mode'],1),mechanical)
    density=draw(g,'Structure Seed','Structure Variation',40500+typ,3)
    density=g.switch('INT',eq(g,raw['Density Mode'],0),g.math('SUBTRACT',raw['Density Mode'],1),density)
    valid=_and(g,frame['valid'],_or(g,eq(g,roof,3),clear),_or(g,eq(g,bay,0),typ in (0,7)),
               _or(g,eq(g,balcony,0),_and(g,typ in (3,6),g.math('GREATER_THAN',raw['Floors'],1.5))),
               _or(g,eq(g,mechanical,0),typ in (4,5,6)),g.math('LESS_THAN',raw['Setback Mode'],1.5))
    error=g.switch('INT',frame['valid'],30,g.switch('INT',valid,31,0))
    return dict(valid=valid,error=error,roof=roof,bay=bay,balcony=balcony,mechanical=mechanical,density=density,setback=0)


def defaults(typ):
    p=DEFAULTS[typ]
    return {s[0]:s[2] for s in INPUTS} | {'Building Type':typ,'Footprint Width':p['width'],'Footprint Depth':p['depth'],
            'Floors':p['floors'],'Floor Height':p['fh'],'Roof Height':p['rise'],'Units':p['units']}


def diagnostics(g,typ,p,frame,state):
    point=old.host(g,(0,0,0),(0,0,0),typ,'trim')
    for key,value,kind in [('pcg_valid',state['valid'],'BOOLEAN'),('pcg_error',state['error'],'INT'),
                           ('schema_version',SCHEMA,'INT'),('pcgf_rule_version',VERSION,'INT'),
                           ('building_type',typ,'INT'),('frame_candidate_id',frame['candidate_id'],'INT'),
                           ('resolved_frame',frame['topology'],'INT'),('resolved_height',frame['height_mode'],'INT'),
                           ('resolved_mirror',frame['mirror'],'INT'),('resolved_ratio',frame['ratio'],'INT')]:point=store(g,point,key,value,kind)
    for key,value in p.items():point=store(g,point,'frame_'+key,value,'FLOAT')
    for key in ('roof','bay','balcony','mechanical','density','setback'):point=store(g,point,'resolved_'+key,state[key])
    for spec in INPUTS:
        if spec[1] in ('Int','Bool'):point=store(g,point,'requested_'+spec[0].lower().replace(' ','_'),g.inp.outputs[spec[0]],'BOOLEAN' if spec[1]=='Bool' else 'INT')
    return point


def rotate(g,geo,frame):
    if geo is None:return None
    n=g.node('GeometryNodeTransform','Frame mirror and street orientation')
    g.put(n,'Geometry',geo)
    g.put(n,'Scale',g.vector(x=g.switch('FLOAT',frame['mirror'],1.,-1.),y=1.,z=1.))
    g.put(n,'Rotation',g.vector(z=g.math('MULTIPLY',g.inp.outputs['Street Rotation'],math.pi/2)))
    flip=g.node('GeometryNodeFlipFaces','Keep outward winding after frame reflection')
    g.put(flip,'Mesh',n.outputs['Geometry']);g.put(flip,'Selection',frame['mirror'])
    return flip.outputs['Mesh']


def rotate_vector(g,value,frame):
    s=g.split(value);sign=g.switch('FLOAT',frame['mirror'],1.,-1.)
    angle=g.math('MULTIPLY',g.inp.outputs['Street Rotation'],math.pi/2)
    c=g.math('COSINE',angle);sin=g.math('SINE',angle);x=g.math('MULTIPLY',s['X'],sign)
    return g.vector(g.math('SUBTRACT',g.math('MULTIPLY',x,c),g.math('MULTIPLY',s['Y'],sin)),
                    g.math('ADD',g.math('MULTIPLY',x,sin),g.math('MULTIPLY',s['Y'],c)),s['Z'])


def rotate_semantics(g,geo,frame,output):
    geo=rotate(g,geo,frame)
    if output in ('Hosts','Facade Segments','Junctions','Access','Access Responsibilities','Frame Specification'):
        pos=g.node('GeometryNodeInputPosition','Resolved rotated semantic position').outputs['Position']
        geo=store(g,geo,'position',pos,'FLOAT_VECTOR')
    if output=='Hosts':
        angle=g.split(named(g,'orientation','FLOAT_VECTOR'))['Z']
        angle=g.math('ADD',g.math('MULTIPLY',angle,g.switch('FLOAT',frame['mirror'],1.,-1.)),
                     g.math('MULTIPLY',g.inp.outputs['Street Rotation'],math.pi/2))
        geo=store(g,geo,'orientation',g.vector(z=angle),'FLOAT_VECTOR')
    fields={'Facade Segments':('start','end','normal','tangent'),
            'Access':('start','end','normal'),'Access Responsibilities':('start','end','normal'), 'Hosts':('normal',)}.get(output,())
    for name in fields:geo=store(g,geo,name,rotate_vector(g,named(g,name,'FLOAT_VECTOR'),frame),'FLOAT_VECTOR')
    if output=='Frame Specification':
        a=rotate_vector(g,named(g,'bounds_min','FLOAT_VECTOR'),frame)
        b=rotate_vector(g,named(g,'bounds_max','FLOAT_VECTOR'),frame)
        # Freeze both original corners before either public attribute changes.
        # Named fields otherwise re-read the already rotated lower bound while
        # the upper bound is stored, applying the rigid transform twice.
        geo=store(g,geo,'pcgf_rotated_cell_a',a,'FLOAT_VECTOR')
        geo=store(g,geo,'pcgf_rotated_cell_b',b,'FLOAT_VECTOR')
        a=named(g,'pcgf_rotated_cell_a','FLOAT_VECTOR')
        b=named(g,'pcgf_rotated_cell_b','FLOAT_VECTOR')
        for key,op in (('bounds_min','MINIMUM'),('bounds_max','MAXIMUM')):
            n=g.node('ShaderNodeVectorMath','Rotate occupied cell '+key,operation=op);g.put(n,0,a);g.put(n,1,b)
            geo=store(g,geo,key,n.outputs['Vector'],'FLOAT_VECTOR')
        for key in ('pcgf_rotated_cell_a','pcgf_rotated_cell_b'):
            n=g.node('GeometryNodeRemoveAttribute','Remove temporary rotated cell corner')
            g.put(n,'Geometry',geo);g.put(n,'Name',key);geo=n.outputs['Geometry']
    return geo

