"""Editable GN contracts and conditional finite structural grammar resolver.

No runtime Python callbacks. Explicit semantic random IDs isolate surface and
structure. Existing groups/assets remain read-only; new geometries are local.
"""
import json

import bpy

from build_building_pcg import Graph
import pcg_lowrise_profiles as low

VERSION = 1
LABELS = ('VictorianTerrace', 'CotswoldCottage', 'KyotoMachiya',
          'JapaneseSuburban', 'ConcreteSlab', 'RegularCurtainTower')
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
STRUCTURE_INPUTS = [
    ('Structure Seed', 'Int', 7, 0, 100000, 'Selects a legal structural grammar; independent of surface Seed.'),
    ('Structure Variation', 'Bool', False),
    ('Roof Mode', 'Int', 0, 0, 3, '0 Auto; 1 Gable; 2 Hip; 3 Flat. Unsupported locks return invalid.'),
    ('Bay Mode', 'Int', 0, 0, 2, '0 Auto; 1 None; 2 Canted. Canted is certified for terrace only.'),
    ('Balcony Mode', 'Int', 0, 0, 2, '0 Auto; 1 Off; 2 On. On requires suburban type and at least two floors.'),
    ('Wing Mode', 'Int', 0, 0, 3, '0 Use Existing Wing; 1 Auto; 2 Off; 3 On. Auto delegates to Structure Seed.'),
    ('Gables Mode', 'Int', 0, 0, 3, '0 Auto; 1 No front gables; 2 One front gable; 3 Two front gables. Cottage only.'),
    ('Eaves Mode', 'Int', 0, 0, 3, '0 Auto; 1 Shallow; 2 Standard; 3 Deep street eaves. Machiya only.'),
    ('Setback Mode', 'Int', 0, 0, 2, '0 Auto; 1 Off; 2 One top setback. Tower types only.'),
    ('Mechanical Mode', 'Int', 0, 0, 2, '0 Auto; 1 Off; 2 Rooftop service room. Tower types only.'),
    ('Density Mode', 'Int', 0, 0, 3, '0 Auto; 1 Coarse; 2 Regular; 3 Fine secondary facade grid. Towers only.'),
]
INPUTS = [
    ('Profile','Int',0,0,5), ('Width','Float',15.,1.,180.),
    ('Depth','Float',9.,2.,160.), ('Floor Height','Float',3.2,2.,8.),
    ('Roof Height','Float',2.,.1,6.), ('Floors','Int',2,1,100),
    ('Units','Int',3,1,8), ('Seed','Int',7,0,100000),
    ('Details','Bool',True), ('Wing','Bool',True), ('Variation','Bool',True),
] + STRUCTURE_INPUTS
STATE_FIELDS = ('roof','bay','balcony','wing','gables','eaves','setback','mechanical','density')
FAMILY_IDS = {
    'BR_SashWindow': 1, 'BR_PanelEntrance': 2, 'BR_StoneCasement': 3,
    'BR_CottageEntrance': 4, 'BR_StoneHoodmould': 5, 'EA_MachiyaLattice': 6,
    'EA_MushikoWindow': 7, 'EA_LatticeEntrance': 8, 'EA_SlidingWindow': 9,
    'EA_SlidingEntrance': 10, 'EA_Balcony': 11, 'BR_Concrete': 12,
    'Common_Curtain': 13, 'Common_RoofHVAC': 14,
    'BR_CottageChimney':101,'EA_SmokeVent':102,'EA_StreetCanopy':103,
    'Common_FloorBand':104,
    'BR_TerraceChimney':105,
}
ROLE_IDS = {'window':1,'entrance':2,'balcony_door':3,'balcony_rail':4,
            'attic_window':5,'roof_service':6,'trim':7,'mechanical':8}


def new_graph(profile, defaults=None):
    specs = [tuple(s) for s in INPUTS]
    overrides = dict(defaults or {})
    if profile < 4:
        w,d,fh,f,u,r = low.DEFAULTS[profile]
    else:
        w,d,fh,f,u,r = (30.,14.,3.25,18,1,2.) if profile == 4 else (24.,20.,3.4,22,1,2.)
    overrides = dict({'Profile':profile,'Width':w,'Depth':d,'Floor Height':fh,
                      'Floors':f,'Units':u,'Roof Height':r}, **overrides)
    specs = [s[:2] + (overrides.get(s[0], s[2]),) + s[3:] for s in specs]
    g = Graph('PCGS_Profile_0'+str(profile)+'_'+LABELS[profile], specs,
              [(name,'Geometry') for name in OUTPUTS])
    g.tree.is_modifier = True
    g.tree['pcgs_rule_version'] = VERSION
    g.tree['pcgs_profile'] = profile
    g.tree['pcgs_source_policy'] = 'Independent rule revision; accepted PCG_Variants and all mature source assets unchanged.'
    return g


def parameters(g, profile):
    if profile < 4:
        return low._parameters(g, profile)
    p = g.inp.outputs
    w=low._clamp(g,p['Width'],8.,120.,'Frame width')
    d=low._clamp(g,p['Depth'],6.,100.,'Frame depth')
    f=low._clamp(g,p['Floors'],2,100,'Frame floors')
    fh=low._clamp(g,p['Floor Height'],2.5,6.,'Frame floor height')
    return dict(width=w,depth=d,fh=fh,floors=f,units=1,unitw=w,
                rise=p['Roof Height'],wing=p['Wing'],details=p['Details'],seed=p['Seed'])


def choose(g, values, category, kind='GEOMETRY', label='Select approved alternative'):
    result=values[0]
    for i,value in enumerate(values[1:],1):
        result=g.switch(kind,g.math('COMPARE',category,i),result,value,label+' '+str(i))
    return result


def store(g, geometry, name, value, data_type='INT', domain='POINT'):
    n=g.node('GeometryNodeStoreNamedAttribute','Store '+name,data_type=data_type,domain=domain)
    g.put(n,'Geometry',geometry);g.put(n,'Name',name);g.put(n,'Value',value)
    return n.outputs['Geometry']


def surface_category(g, profile, channel, count):
    n=g.node('FunctionNodeRandomValue','Surface decision '+str(channel),data_type='INT')
    g.put(n,'Min',0);g.put(n,'Max',count-1)
    identity=g.node('FunctionNodeInputInt','Explicit surface semantic ID '+str(channel),integer=10000+profile*1000+channel*37)
    g.put(n,'ID',identity.outputs[0])
    g.put(n,'Seed',g.inp.outputs['Seed'])
    return g.switch('INT',g.inp.outputs['Variation'],0,n.outputs['Value'],'Freeze surface decision')


def _and(g, items):
    result=True
    for item in items:result=g.boolean('AND',result,item)
    return result


def _or(g, items):
    result=False
    for item in items:result=g.boolean('OR',result,item)
    return result


def resolve(g, profile, candidates, baseline_id, p=None):
    """Filter all locks/capacity first, then weighted sample or nearest baseline.

    A frozen Auto choice can move only when a manual lock or capacity invalidates
    its baseline. Explicit lock values are never rewritten. No rejection loop.
    """
    p=p or parameters(g,profile)
    raw=g.inp.outputs
    rows=[dict({key:0 for key in STATE_FIELDS},**row) for row in candidates]
    if not rows or len({row['id'] for row in rows}) != len(rows):
        raise ValueError('Candidate IDs must be unique and nonempty')
    baseline=next(row for row in rows if row['id']==baseline_id)
    g.tree['pcgs_grammar_json']=json.dumps(rows,ensure_ascii=False)
    g.tree['pcgs_baseline_id']=baseline_id
    rooflock=raw['Roof Mode'];baylock=raw['Bay Mode'];ballock=raw['Balcony Mode'];winglock=raw['Wing Mode']
    eligible=[];locks=[]
    for row in rows:
        r=g.boolean('OR',g.math('COMPARE',rooflock,0),g.math('COMPARE',rooflock,row['roof']))
        b=g.boolean('OR',g.math('COMPARE',baylock,0),g.math('COMPARE',baylock,row['bay']+1))
        a=g.boolean('OR',g.math('COMPARE',ballock,0),g.math('COMPARE',ballock,row['balcony']+1))
        # Wing has no legacy effect for terrace/towers. Explicit On still fails.
        inherited=(raw['Wing'] if profile in (1,2,3) else False)
        w=_or(g,[g.math('COMPARE',winglock,1),
                 g.boolean('AND',g.math('COMPARE',winglock,0),g.math('COMPARE',inherited,row['wing'])),
                 g.math('COMPARE',winglock,row['wing']+2)])
        locks.append((r,b,a,w))
        conditions=[r,b,a,w]
        for mode,field in (('Gables Mode','gables'),('Eaves Mode','eaves'),
                           ('Setback Mode','setback'),('Mechanical Mode','mechanical'),('Density Mode','density')):
            conditions.append(g.boolean('OR',g.math('COMPARE',raw[mode],0),
                                        g.math('COMPARE',raw[mode],row[field]+1)))
        for field,param in (('floors','floors'),('width','width'),('depth','depth'),('unitw','unitw')):
            if 'min_'+field in row:conditions.append(g.math('GREATER_THAN',p[param],row['min_'+field]-1e-5))
            if 'max_'+field in row:conditions.append(g.math('LESS_THAN',p[param],row['max_'+field]+1e-5))
        eligible.append(_and(g,conditions))
    weights=[g.switch('FLOAT',ok,0,float(row.get('weight',1))) for row,ok in zip(rows,eligible)]
    total=0
    for weight in weights:total=g.math('ADD',total,weight)
    valid=g.math('GREATER_THAN',total,0)
    rng=g.node('FunctionNodeRandomValue','Structure conditional weighted draw',data_type='FLOAT')
    g.put(rng,'Min',0.);g.put(rng,'Max',1.)
    identity=g.node('FunctionNodeInputInt','Explicit structure semantic ID',integer=200000+profile*1000+17)
    g.put(rng,'ID',identity.outputs[0])
    g.put(rng,'Seed',raw['Structure Seed'])
    draw=g.math('MINIMUM',g.math('MULTIPLY',rng.outputs['Value'],total),
                g.math('MULTIPLY',total,.9999999),'Safe half-open weighted interval')
    # Forward scan: first eligible cumulative interval wins.
    cumulative=0;random_choice=-1;found=False
    for row,ok,weight in zip(rows,eligible,weights):
        cumulative=g.math('ADD',cumulative,weight)
        hit=_and(g,[ok,g.math('LESS_THAN',draw,cumulative),g.boolean('NOT',found)])
        random_choice=g.switch('INT',hit,random_choice,row['id'])
        found=g.boolean('OR',found,hit)
    # Stable priority near accepted baseline, preserving locks and frame limits.
    priority=sorted(range(len(rows)),key=lambda i:(
        sum((10 if k in ('roof','bay','balcony') else 1)*abs(rows[i][k]-baseline[k]) for k in STATE_FIELDS),rows[i]['id']))
    frozen=-1
    for index in reversed(priority):frozen=g.switch('INT',eligible[index],frozen,rows[index]['id'])
    selected=g.switch('INT',raw['Structure Variation'],frozen,random_choice,'Independent structure mode')
    selected=g.switch('INT',valid,-1,selected,'Invalid has no selected grammar')
    state={key:-1 for key in STATE_FIELDS}
    for row in rows:
        condition=g.math('COMPARE',selected,row['id'])
        for key in STATE_FIELDS:state[key]=g.switch('INT',condition,state[key],row[key],'Resolved '+key)
    error=g.switch('INT',valid,20,0,'No feasible grammar')
    for index,code in reversed(list(enumerate((10,11,12,13)))):
        possible=_or(g,[item[index] for item in locks])
        error=g.switch('INT',possible,code,error,'Unsupported lock '+str(code))
    insufficient=_and(g,[g.math('COMPARE',ballock,2),g.math('LESS_THAN',p['floors'],2)])
    error=g.switch('INT',insufficient, error, 14,'Balcony requires two storeys')
    state.update(valid=valid,error=error,candidate_id=selected,choice=selected)
    return state


def tag_host(g, geometry, nominal_size, host_id, role, unit_id=0, floor_id=0,
             facade_id=0, semantic_slot=0, support_id=-1, opening_id=-1,
             roof_plane_id=-1, clearance=.15, allowed_family=0,
             orientation=(0,0,0)):
    if isinstance(role,str):role=ROLE_IDS[role]
    if isinstance(allowed_family,str):allowed_family=FAMILY_IDS[allowed_family]
    for name,value in dict(host_id=host_id,host_role=role,unit_id=unit_id,
                           floor_id=floor_id,facade_id=facade_id,
                           semantic_slot=semantic_slot,support_id=support_id,
                           opening_id=opening_id,roof_plane_id=roof_plane_id,
                           allowed_family=allowed_family,pcg_host_id=host_id).items():
        geometry=store(g,geometry,name,value)
    geometry=store(g,geometry,'nominal_size',nominal_size,'FLOAT_VECTOR')
    geometry=store(g,geometry,'orientation',orientation,'FLOAT_VECTOR')
    geometry=store(g,geometry,'clearance',clearance,'FLOAT')
    pos=g.node('GeometryNodeInputPosition','Independent installation position').outputs['Position']
    return store(g,geometry,'position',pos,'FLOAT_VECTOR')


def host(g, position, nominal_size, host_id, role, **kwargs):
    n=g.node('GeometryNodeMeshLine','Semantic host '+str(host_id),mode='OFFSET')
    g.put(n,'Count',1);g.put(n,'Start Location',position);g.put(n,'Offset',(0,0,0))
    return tag_host(g,n.outputs['Mesh'],nominal_size,host_id,role,**kwargs)


def finish(g, profile, p, state, body, essential, required, optional, hosts):
    body=store(g,body,'pcg_role',1,domain='FACE')
    essential=store(g,essential,'pcg_role',2,domain='FACE') if essential is not None else None
    required=store(g,required,'pcg_role',2,domain='FACE') if required is not None else None
    optional=store(g,optional,'pcg_role',2,domain='FACE') if optional is not None else None
    if hosts is not None:
        pos=g.node('GeometryNodeInputPosition','Final host installation coordinates').outputs['Position']
        hosts=store(g,hosts,'position',pos,'FLOAT_VECTOR')
    optional=g.switch('GEOMETRY',g.inp.outputs['Details'],None,optional,'Optional surface details') if optional else None
    surface=g.join([x for x in (required,optional) if x is not None],'Required and optional surface expression')
    detail=g.join([x for x in (essential,surface) if x is not None],'Necessary structure and surface')
    geometry=g.join([x for x in (body,detail) if x is not None],'Complete structural exterior')
    values={'Geometry':geometry,'Shell':body,'Body Shell':body,'Details':detail,
            'Essential Structure':essential,'Surface':surface,'Hosts':hosts}
    for key,value in list(values.items()):
        values[key]=g.switch('GEOMETRY',state['valid'],None,value,'Reject invalid '+key)
    diagnostic=host(g,(0,0,0),(0,0,0),profile*1000000,'trim')
    diagnostic=store(g,diagnostic,'pcg_valid',state['valid'],'BOOLEAN')
    diagnostic=store(g,diagnostic,'pcg_error',state['error'])
    diagnostic=store(g,diagnostic,'pcg_rule_version',VERSION)
    diagnostic=store(g,diagnostic,'pcg_profile',profile)
    diagnostic=store(g,diagnostic,'candidate_id',state['candidate_id'])
    for key in STATE_FIELDS:diagnostic=store(g,diagnostic,'resolved_'+key,state[key])
    for key in ('width','depth','fh','rise','floors','units'):
        diagnostic=store(g,diagnostic,'frame_'+key,p[key],'FLOAT' if key not in ('floors','units') else 'INT')
    for key in ('Roof Mode','Bay Mode','Balcony Mode','Wing Mode','Gables Mode','Eaves Mode','Setback Mode','Mechanical Mode','Density Mode'):
        diagnostic=store(g,diagnostic,'requested_'+key.lower().replace(' ','_'),g.inp.outputs[key])
    values['Resolved State']=diagnostic
    g.tree['pcgs_host_contract_json']=json.dumps(list(('host_id','host_role','unit_id','floor_id','facade_id',
        'semantic_slot','position','orientation','nominal_size','support_id','opening_id','roof_plane_id','clearance','allowed_family')))
    g.tree['pcgs_error_codes_json']=json.dumps({0:'valid',10:'unsupported roof lock',11:'unsupported bay lock',
        12:'unsupported balcony lock',13:'unsupported wing lock',14:'balcony requires two floors',20:'no feasible lock/capacity combination'})
    return g.finish(values)
