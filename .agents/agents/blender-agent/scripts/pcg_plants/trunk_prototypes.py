"""Compile measured trunk samples into native C1 prototype deformation fields.

The JSON library is read once while constructing the graph. Runtime evaluation
contains coefficient tables and ordinary Geometry Nodes only. Prototype IDs
and a few whole-tree latent draws govern centerline, taper and scaffold balance;
no vertex identity or age participates in those draws.
"""
from __future__ import annotations

import hashlib
import json
from math import acos, atan2, cos, pi, sin
from pathlib import Path


LIBRARY = 'Data/261018-PCG-Plants/generated-trunk-data/prototypes-v1/library.json'
ROOT = Path(__file__).resolve().parents[5]


def read_library():
    path = ROOT / LIBRARY
    value = json.loads(path.read_text(encoding='utf-8'))
    value['_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    return value


def bank_for(recipe, library=None):
    library = library or read_library()
    key = recipe['key']
    bank = [p for p in library['prototypes'] if key in p.get('automatic_keys',p['compatible_keys'])]
    if not bank:
        raise ValueError('No compatible measured prototypes for ' + key)
    if len({len(p['samples']) for p in bank}) != 1:
        raise ValueError('Compatible prototype tables must share a sample count')
    for prototype in bank:
        us = [float(s['u']) for s in prototype['samples']]
        if len(us) < 4 or any(abs(u-i/(len(us)-1)) > 1e-6 for i,u in enumerate(us)):
            raise ValueError('Prototype samples must be uniformly spaced normalized arc')
        if max(abs(float(v)) for v in prototype['samples'][0]['position']) > 1e-6:
            raise ValueError('Root-fixed prototype must start at the origin')
    return bank


def labels_for(recipe):
    return ['Auto'] + [p['label'] for p in bank_for(recipe)]


def coefficients(values, monotone=False):
    """Uniform cubic Hermite coefficients, derivative in normalized source u.

    Radius and vertical components use Fritsch-Carlson slope limiting. This
    preserves measured monotone intervals and cannot overshoot positive radii.
    x/y use centered C1 tangents; smoothing belongs to the recorded data fit.
    """
    values = list(map(float, values))
    n = len(values) - 1
    delta = [(b-a)*n for a,b in zip(values, values[1:])]
    slope = [delta[0]] + [(a+b)*.5 for a,b in zip(delta,delta[1:])] + [delta[-1]]
    if monotone:
        for i, d in enumerate(delta):
            if abs(d) < 1e-12:
                slope[i] = slope[i+1] = 0.
            else:
                if slope[i]*d < 0.: slope[i] = 0.
                if slope[i+1]*d < 0.: slope[i+1] = 0.
                norm = (slope[i]/d)**2 + (slope[i+1]/d)**2
                if norm > 9.:
                    factor = 3./norm**.5
                    slope[i] *= factor
                    slope[i+1] *= factor
    result = []
    for i in range(n):
        a,b = values[i:i+2]
        m,k = slope[i]/n, slope[i+1]/n
        result.append((a,m,3*(b-a)-2*m-k,2*(a-b)+m+k))
    return result


def evaluate_coefficients(rows, u):
    """Pure diagnostic counterpart, with linear tangent endpoint extension."""
    n = len(rows)
    clamped = max(0., min(1., u))
    index = min(n-1, int(clamped*n))
    t = clamped*n-index
    a,b,c,d = rows[index]
    position = a+t*(b+t*(c+t*d))
    derivative = (b+t*(2*c+t*3*d))*n
    return position + (u-clamped)*derivative, derivative


def _helpers():
    from pcg_plants.trunk_forms import _lookup, _switch, _scale, _clamp, _global_id
    return _lookup, _switch, _scale, _clamp, _global_id


def bind_menu(g, inp, recipe):
    """One external prototype menu; -1 means explicit legacy or Reference."""
    lookup, switch, _, _, global_id = _helpers()
    if inp.outputs.get('Resolved Trunk Prototype') is not None:
        return inp.outputs['Resolved Trunk Prototype']
    bank = bank_for(recipe)
    menu = g.node('GeometryNodeMenuSwitch', 'Trunk Prototype: measured source identity', data_type='INT')
    menu.enum_definition.enum_items.clear()
    for index, label in enumerate(['Auto']+[p['label'] for p in bank]):
        menu.enum_definition.enum_items.new(label)
        menu.inputs[label].default_value = index
    g.put(menu.inputs['Menu'], inp.outputs['Trunk Prototype'])
    seed = inp.outputs.get('Trunk Seed')
    draw = g.random(global_id(g), 7 if seed is None else seed, 0., .999999, 12001)
    allowed = [i for i,p in enumerate(bank) if recipe['key'] in p.get('automatic_keys',p['compatible_keys'])]
    if not allowed: raise ValueError('No legal automatic prototype for '+recipe['key'])
    automatic = lookup(g,g.math('FLOOR',g.math('MULTIPLY',draw,len(allowed))),allowed,
                       'Recipe-compatible automatic measured prototype','INT')
    chosen = switch(g, g.math('LESS_THAN', menu.outputs[0], .5),
                    g.math('SUBTRACT', menu.outputs[0], 1.), automatic, 'INT')
    # bind_form_menu records the requested index before resolving old Auto.
    requested = getattr(g, '_trunk_form_requested', 0.)
    return switch(g, g.math('LESS_THAN', requested, .5), -1, chosen, 'INT')


def _reference_radius(recipe, count):
    axes = {int(a['id']):a for a in recipe['axes']}
    leaders = recipe['growth']['leader_axes']
    lengths = [float(axes[i]['growth']['length'])*float(axes[i]['growth'].get('leader_until_u',1.)) for i in leaders]
    total, root = sum(lengths), float(axes[leaders[0]]['world_points'][0][3])
    result=[]
    for i in range(count):
        seek=i/(count-1)*total
        selected=len(leaders)-1
        for j,length in enumerate(lengths):
            if seek <= length or j==len(leaders)-1:
                selected=j; break
            seek-=length
        axis=axes[leaders[selected]]
        u=seek/max(float(axis['growth']['length']),1e-9)
        us=axis['growth']['sample_u']; pts=axis['world_points']
        for k in range(len(us)-1):
            if u <= us[k+1] or k==len(us)-2:
                t=(u-us[k])/max(us[k+1]-us[k],1e-9)
                result.append((float(pts[k][3])*(1-t)+float(pts[k+1][3])*t)/root)
                break
    return result


def _primary_directions(recipe):
    """Measured radial headings used to apply opening around each bough."""
    headings=[];openings=[]
    for axis in sorted(recipe['axes'],key=lambda a:int(a['id'])):
        a,b=axis['world_points'][:2]
        delta=[float(b[k])-float(a[k]) for k in range(3)]
        length=max(sum(v*v for v in delta)**.5,1e-9)
        headings.append(atan2(delta[1],delta[0]))
        openings.append(acos(max(-1.,min(1.,delta[2]/length))))
    return headings,openings


def context(g, inp, recipe, form):
    if inp.outputs.get('Resolved Trunk Prototype') is None and inp.outputs.get('Trunk Prototype') is None:
        return None
    lookup,switch,_,_,global_id=_helpers()
    bank=bank_for(recipe)
    selected=bind_menu(g,inp,recipe)
    enabled=g.math('GREATER_THAN',selected,-.5)
    index=g.math('MAXIMUM',selected,0.)
    seed=form['seed']
    latent={name:g.random(global_id(g),seed,-1.,1.,salt) for name,salt in
            [('vigor',12010),('balance',12011),('lean',12012)]}
    azimuth=g.random(global_id(g),seed,-pi,pi,12013)
    count=len(bank[0]['samples'])
    center=[]; radius=[]
    for prototype in bank:
        norm=prototype['normalization']
        unit=float(norm.get('position_divisor_m',norm['vertical_span_m']))/max(float(norm['leader_arc_length_m']),1e-9)
        columns=[coefficients([float(s['position'][k])*unit for s in prototype['samples']],monotone=k==2) for k in range(3)]
        center.append([tuple(tuple(columns[k][j][c] for k in range(3)) for c in range(4)) for j in range(count-1)])
        radius.append(coefficients([s['radius'] for s in prototype['samples']],monotone=True))
    reference=coefficients(_reference_radius(recipe,count),monotone=True)
    firsts=[]
    axes={int(a['id']):a for a in recipe['axes']}
    for axis in axes.values():
        parent=int(axis['parent'])
        if parent>=0 and axis['growth']['role']==1 and axes[parent]['growth']['role']==0:
            start=form['phase_starts'][parent]
            firsts.append((start+float(axis['parent_u'])*form['lengths'][parent])/form['leader_total'])
    source_fork=min(firsts,default=.55)
    fork=[]
    for p in bank:
        measured=p.get('metrics',{}).get('first_fork_u')
        fork.append(source_fork if measured is None else max(.12,min(.85,float(measured))))
    headings,source_openings=_primary_directions(recipe)
    ordered=sorted(axes.values(),key=lambda a:int(a['id']))
    first_local=[]
    for parent in ordered:
        cut=float(parent['growth'].get('leader_until_u',1.))
        attached=[float(child['parent_u']) for child in ordered
                  if int(child['parent'])==int(parent['id']) and child['growth']['role']==1
                  and float(child['parent_u'])<=cut+1e-7]
        first=min(attached,default=cut*.5)
        first_local.append(max(cut*.01,min(cut*.99,first)))
    source_primary=[source_openings[int(a['id'])] for a in axes.values()
                    if int(a['parent'])>=0 and a['growth']['role']==1
                    and axes[int(a['parent'])]['growth']['role']==0]
    source_opening=sorted(source_primary)[len(source_primary)//2] if source_primary else .7
    opening=[];balance=[]
    measured_balance=[float(p['metrics']['bough_balance']) for p in bank if p.get('metrics',{}).get('bough_balance') is not None]
    balance_reference=sorted(measured_balance)[len(measured_balance)//2] if measured_balance else 1.
    for p in bank:
        metrics=p.get('metrics',{})
        opening.append(source_opening if metrics.get('opening') is None else float(metrics['opening']))
        balance.append(1. if metrics.get('bough_balance') is None else max(.75,min(1.25,float(metrics['bough_balance'])/max(balance_reference,1e-9))))
    result=dict(bank=bank,index=index,selected=selected,enabled=enabled,
                mix=g.math('MULTIPLY',form['strength'],enabled),latent=latent,azimuth=azimuth,
                center=center,radius=radius,reference_radius=reference,count=count,
                first_fork=lookup(g,index,fork,'Prototype measured primary-fork metric'),
                source_fork=source_fork,height=form['leader_total'],cache={},
                cut_cache={},cut_u=[float(a['growth'].get('leader_until_u',1.)) for a in sorted(axes.values(),key=lambda a:int(a['id']))],
                first_local=first_local,
                roots=[tuple(a['world_points'][0][:3]) for a in sorted(axes.values(),key=lambda a:int(a['id']))],
                source_opening=source_opening,source_headings=headings,
                opening=lookup(g,index,opening,'Prototype measured primary opening'),
                bough_balance=lookup(g,index,balance,'Prototype measured relative bough balance'))
    result['height_scale']=g.math('ADD',1.,g.math('ADD',g.math('MULTIPLY',latent['vigor'],.08),g.math('MULTIPLY',latent['balance'],.025)))
    result['lean_scale']=g.math('ADD',1.,g.math('MULTIPLY',latent['lean'],.14))
    return result


def _polynomial(g, phase, ctx, field):
    lookup,_,scale,clamp,_=_helpers()
    n=ctx['count']-1
    clamped=clamp(g,phase)
    scaled=g.math('MULTIPLY',clamped,n)
    local=g.math('MINIMUM',g.math('FLOOR',scaled),n-1)
    t=g.math('SUBTRACT',scaled,local)
    reference=field=='reference_radius'
    index=local if reference else g.math('ADD',local,g.math('MULTIPLY',ctx['index'],n))
    kind='VECTOR' if field=='center' else 'FLOAT'
    tables=[ctx[field]] if reference else ctx[field]
    coeff=[lookup(g,index,[row[c] for table in tables for row in table],
                  'Measured C1 %s coefficient %d'%(field,c),kind) for c in range(4)]
    mul=(lambda a,b:scale(g,a,b)) if kind=='VECTOR' else (lambda a,b:g.math('MULTIPLY',a,b))
    add=(lambda a,b:g.vector('ADD',a,b)) if kind=='VECTOR' else (lambda a,b:g.math('ADD',a,b))
    value=add(coeff[0],mul(add(coeff[1],mul(add(coeff[2],mul(coeff[3],t)),t)),t))
    derivative=mul(add(coeff[1],mul(add(mul(coeff[2],2.),mul(coeff[3],g.math('MULTIPLY',t,3.))),t)),n)
    value=add(value,mul(derivative,g.math('SUBTRACT',phase,clamped)))
    return value,derivative


def sample(g,phase,ctx):
    key=phase.as_pointer() if hasattr(phase,'as_pointer') else phase
    if key in ctx['cache']: return ctx['cache'][key]
    _,_,scale,_,_=_helpers()
    center,tangent=_polynomial(g,phase,ctx,'center')
    # The direction only reorients the measured low-frequency curve; no new
    # sine/noise waveform or independent per-sample displacement is injected.
    dimensions=g.combine(ctx['lean_scale'],ctx['lean_scale'],ctx['height_scale'])
    center=g.rotate(g.vector('MULTIPLY',center,dimensions),ctx['azimuth'])
    tangent=g.rotate(g.vector('MULTIPLY',tangent,dimensions),ctx['azimuth'])
    radius,_=_polynomial(g,phase,ctx,'radius')
    reference,_=_polynomial(g,phase,ctx,'reference_radius')
    result=(scale(g,center,ctx['height']),scale(g,tangent,ctx['height']),radius,reference)
    ctx['cache'][key]=result
    return result


def warp(g,source,identity,u,form,derivative=False):
    lookup,switch,scale,_,_=_helpers()
    from pcg_plants.trunk_forms import axis_phase
    ctx=form['prototype']
    begin,phase=axis_phase(g,identity,u,form)
    target=sample(g,phase,ctx)[1 if derivative else 0]
    if derivative:
        target=scale(g,target,1./form['leader_total'])
    else:
        target=g.vector('SUBTRACT',target,sample(g,begin,ctx)[0])
    prefix=g.vector('ADD',source,scale(g,g.vector('SUBTRACT',target,source),form['strength']))
    # Recovered leader axes can continue past the interpreted leader join as
    # a lateral tail. Those points are NOT the next segment of the prototype.
    # Transport the measured residual from the cut using the C1 cut rotation
    # and its derivative magnitude. This preserves the original side capacity.
    cut=_cut(g,identity,form)
    residual=source if derivative else g.vector('SUBTRACT',source,cut['source_delta'])
    from pcg_plants.growth_native_wood import transform_vector
    tail=scale(g,transform_vector(g,residual,cut['frame']),cut['stretch'])
    if not derivative: tail=g.vector('ADD',cut['center'],tail)
    result=switch(g,g.math('GREATER_THAN',u,cut['u']),prefix,tail,'VECTOR')
    return switch(g,g.math('GREATER_THAN',form['strength'],.000001),source,result,'VECTOR')


def _cut(g,identity,form):
    lookup,_,scale,_,_=_helpers()
    from pcg_plants.trunk_forms import axis_phase
    from pcg_plants.growth_native_wood import sample_curve,_tangent_frame
    ctx=form['prototype']
    key=identity.as_pointer() if hasattr(identity,'as_pointer') else identity
    if key in ctx['cut_cache']: return ctx['cut_cache'][key]
    u=lookup(g,identity,ctx['cut_u'],'Interpreted leader cut; measured side tail begins here')
    native=sample_curve(g,form['reference_curves'],identity,u)
    root=lookup(g,identity,ctx['roots'],'Measured axis root for side-tail residual','VECTOR')
    source_delta=g.vector('SUBTRACT',native.outputs['Position'],root)
    begin,phase=axis_phase(g,identity,u,form)
    target,derivative,_,_=sample(g,phase,ctx)
    target=g.vector('SUBTRACT',target,sample(g,begin,ctx)[0])
    center=g.vector('ADD',source_delta,scale(g,g.vector('SUBTRACT',target,source_delta),form['strength']))
    source_tangent=native.outputs['Tangent']
    target_tangent=scale(g,derivative,1./form['leader_total'])
    tangent=g.vector('ADD',source_tangent,scale(g,g.vector('SUBTRACT',target_tangent,source_tangent),form['strength']))
    frame=_tangent_frame(g,source_tangent,tangent)
    length=g.node('ShaderNodeVectorMath','C1 cut derivative magnitude for measured side-tail transport',operation='LENGTH')
    g.put(length.inputs[0],tangent)
    result={'u':u,'phase':phase,'source_delta':source_delta,'center':center,'frame':frame,'stretch':length.outputs['Value']}
    ctx['cut_cache'][key]=result
    return result


def anchor(g,source_u,identity,role,next_identity,next_role,form):
    lookup,switch,_,clamp,_=_helpers()
    from pcg_plants.trunk_forms import axis_phase
    ctx=form['prototype']; latent=ctx['latent']
    begin,_=axis_phase(g,identity,source_u,form)
    target_fork=g.math('MULTIPLY',ctx['first_fork'],g.math('ADD',1.,g.math('MULTIPLY',latent['balance'],.07)))
    cut_u=lookup(g,identity,ctx['cut_u'],'Leader-prefix endpoint for strictly monotone anchor map')
    first=lookup(g,identity,ctx['first_local'],'Measured first primary anchor inside this prefix')
    length=lookup(g,identity,form['lengths'],'Measured parent arc for related fork displacement')
    delta=g.math('MULTIPLY',g.math('SUBTRACT',target_fork,ctx['source_fork']),
                 g.math('MULTIPLY',g.math('DIVIDE',form['leader_total'],g.math('MAXIMUM',length,.0001)),g.math('SUBTRACT',1.,begin)))
    proposed=g.math('ADD',first,delta)
    # Constrain the prototype's first fork BEFORE mapping individual anchors.
    # Both affine pieces retain at least 30% of their measured spacing.
    target=clamp(g,proposed,g.math('MULTIPLY',first,.30),
                 g.math('SUBTRACT',cut_u,g.math('MULTIPLY',g.math('SUBTRACT',cut_u,first),.30)))
    below=g.math('MULTIPLY',source_u,g.math('DIVIDE',target,g.math('MAXIMUM',first,.000001)))
    above=g.math('ADD',target,g.math('MULTIPLY',g.math('SUBTRACT',source_u,first),
                  g.math('DIVIDE',g.math('SUBTRACT',cut_u,target),g.math('MAXIMUM',g.math('SUBTRACT',cut_u,first),.000001))))
    desired=switch(g,g.math('GREATER_THAN',source_u,first),below,above)
    primary=g.math('MULTIPLY',g.math('LESS_THAN',role,.5),g.math('COMPARE',next_role,1.))
    primary=g.math('MULTIPLY',primary,g.math('GREATER_THAN',next_identity,-.5))
    primary=g.math('MULTIPLY',primary,g.math('LESS_THAN',source_u,g.math('ADD',cut_u,.000001)))
    return g.math('ADD',source_u,g.math('MULTIPLY',g.math('SUBTRACT',desired,source_u),g.math('MULTIPLY',primary,form['strength'])))


def parameters(g,identity,role,parent_role,u,form):
    _,switch,_,clamp,_=_helpers()
    from pcg_plants.trunk_forms import axis_phase
    ctx=form['prototype']; latent=ctx['latent']; strength=form['strength']
    primary=g.math('MULTIPLY',g.math('COMPARE',role,1.),g.math('COMPARE',parent_role,0.))
    macro=g.math('MULTIPLY',strength,primary)
    measured=g.math('MULTIPLY',g.math('SUBTRACT',ctx['bough_balance'],1.),.5)
    correlated=g.math('ADD',measured,g.math('ADD',g.math('MULTIPLY',latent['vigor'],.10),g.math('MULTIPLY',latent['balance'],.12)))
    local=g.random(identity,form['seed'],-.06,.06,12020)
    length=g.math('ADD',1.,g.math('MULTIPLY',macro,g.math('ADD',correlated,local)))
    # Leader length is controlled once by the prototype centerline, avoiding a
    # second continuation scale that would break cumulative phase continuity.
    opening=.08 if form['pine'] else .16
    opening=g.math('ADD',clamp(g,g.math('SUBTRACT',ctx['opening'],ctx['source_opening']),-.18,.18),g.math('MULTIPLY',latent['balance'],opening))
    heading_basis=_helpers()[0](g,identity,ctx['source_headings'],'Measured primary bough radial heading')
    heading=g.random(identity,form['seed'],-.12,.12,12021)
    euler=g.combine(g.math('MULTIPLY',macro,g.math('MULTIPLY',g.math('SINE',heading_basis),g.math('MULTIPLY',opening,-1.))),
                    g.math('MULTIPLY',macro,g.math('MULTIPLY',g.math('COSINE',heading_basis),opening)),
                    g.math('MULTIPLY',macro,heading))
    phase=axis_phase(g,identity,u,form)[1]
    cut=_cut(g,identity,form)
    _,_,radius,reference=sample(g,g.math('MINIMUM',phase,cut['phase']),ctx)
    ratio=clamp(g,g.math('DIVIDE',g.math('MAXIMUM',radius,.025),g.math('MAXIMUM',reference,.025)),.72,1.28)
    ratio=g.math('MULTIPLY',ratio,g.math('ADD',1.,g.math('MULTIPLY',latent['vigor'],.055)))
    trunk=g.math('ADD',1.,g.math('MULTIPLY',strength,g.math('SUBTRACT',ratio,1.)))
    bough=g.math('ADD',1.,g.math('MULTIPLY',macro,g.math('ADD',g.math('MULTIPLY',latent['vigor'],.075),g.math('MULTIPLY',latent['balance'],.05))))
    return dict(primary=primary,length=length,euler=euler,
                thickness=switch(g,g.math('LESS_THAN',role,.5),bough,trunk),phase=phase)


def metadata(recipe):
    library=read_library(); bank=bank_for(recipe,library)
    return {'library':LIBRARY,'library_sha256':library['_sha256'],
            'menu':['Auto']+[p['label'] for p in bank],
            'prototypes':[{'local_index':i+1,'id':p['id'],'label':p['label'],
                           'source':p.get('source'),'coverage':p.get('coverage'),
                           'normalization':p.get('normalization')} for i,p in enumerate(bank)],
            'activation':'Trunk Form Auto. Explicit named Trunk Form values retain legacy fields.',
            'automatic_ids':[p['id'] for p in bank if recipe['key'] in p.get('automatic_keys',p['compatible_keys'])],
            'interpolation':'C1 Hermite centerline with analytic tangent; monotone-limited z/radius; linear endpoint tangent extension.',
            'scale_transfer':'Library vertical-span units are converted to unit source leader arc, then multiplied by this recipe leader_total (not whole-tree height).',
            'leader_cut':'Only the interpreted leader prefix follows the prototype. A measured side tail after leader_until_u is C1 transported by the cut frame and derivative scale; its source taper is retained.',
            'primary_anchor_transfer':'Strictly monotone two-piece map within each parent leader prefix. Endpoints 0/cut fixed, slope >=.30 before Variation blend. Prototype first-fork delta is capacity constrained; it is not a full QSM topology transplant.',
            'randomization':'Whole-tree prototype, azimuth and bounded vigor/balance/lean; small persistent primary-axis residual.',
            'capacity':'Original recovered branch count and ancestry; no new topology or fusion.',
            'radius_transfer':'Prototype/reference normalized radius ratio bounded to .72..1.28 before shared vigor and Variation blend.'}
