"""Fit traceable trunk profiles from TLS stem points (NumPy only).

The fitting deliberately separates the observed stem segment from whole-tree
height, and never invents branches from stem-only observations. No .blend writes.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[6]
DATA=ROOT/'Data/261018-PCG-Plants'
OUT=DATA/'generated-trunk-data/prototypes-v1'
REPORT=DATA/'reports/trunk-prototypes-v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')


def circle(points,seed):
    """Algebraic circle with deterministic robust reweighting and support audit."""
    rng=np.random.default_rng(seed)
    p=points[rng.choice(len(points),min(1600,len(points)),replace=False)]
    origin=np.median(p,axis=0); q=p-origin
    a=np.column_stack([2*q[:,0],2*q[:,1],np.ones(len(q))]);b=np.sum(q*q,axis=1)
    active=np.ones(len(q),bool)
    for _ in range(5):
        c=np.linalg.lstsq(a[active],b[active],rcond=None)[0]
        r2=c[2]+c[0]*c[0]+c[1]*c[1]
        if r2<=0: raise ValueError('Invalid fitted radius')
        radius=math.sqrt(r2); residual=np.abs(np.linalg.norm(q-c[:2],axis=1)-radius)
        cutoff=max(float(np.quantile(residual,.80)),.001)
        active=residual<=cutoff
    center=c[:2]+origin
    residual=np.abs(np.linalg.norm(p-center,axis=1)-radius)
    angle=np.arctan2(p[:,1]-center[1],p[:,0]-center[0])
    occupied=len(set(np.floor((angle+np.pi)/(2*np.pi)*24).clip(0,23).astype(int)))/24
    return center,radius,{'points':len(points),'used_points':len(p),'radial_median_error_m':float(np.median(residual)),'angular_bin_coverage':occupied,'retained_fit_fraction':float(np.mean(active))}


def local_smooth(z,values,half_window=3):
    result=[]
    for i,t in enumerate(z):
        lo=max(0,i-half_window); hi=min(len(z),i+half_window+1)
        result.append(np.polyval(np.polyfit(z[lo:hi]-t,values[lo:hi],min(2,hi-lo-1)),0))
    return np.asarray(result)


def isotonic_decreasing(values,weights=None):
    weights=np.ones(len(values)) if weights is None else weights
    blocks=[]
    for i,(value,weight) in enumerate(zip(values,weights)):
        blocks.append([float(value),float(weight),[i]])
        while len(blocks)>1 and blocks[-2][0]<blocks[-1][0]:
            b=blocks.pop();a=blocks.pop();w=a[1]+b[1]
            blocks.append([(a[0]*a[1]+b[0]*b[1])/w,w,a[2]+b[2]])
    result=np.empty(len(values))
    for value,_,indices in blocks: result[indices]=value
    return result


def resample(positions,radii,count=13):
    lengths=np.linalg.norm(np.diff(positions,axis=0),axis=1)
    arc=np.r_[0,np.cumsum(lengths)];u=arc/arc[-1];target=np.linspace(0,1,count)
    xyz=np.column_stack([np.interp(target,u,positions[:,j]) for j in range(3)])
    radius=np.interp(target,u,radii)
    return [{'u':float(t),'position':[float(v) for v in p],'radius':float(r)} for t,p,r in zip(target,xyz,radius)],float(arc[-1])


def project_on_polyline(point,points):
    delta=np.diff(points,axis=0);length=np.linalg.norm(delta,axis=1)
    fraction=np.clip(np.sum((point-points[:-1])*delta,axis=1)/np.maximum(length*length,1e-15),0,1)
    nearest=points[:-1]+delta*fraction[:,None];distance=np.linalg.norm(nearest-point,axis=1)
    i=int(np.argmin(distance));arc=np.r_[0,np.cumsum(length)]
    return float((arc[i]+fraction[i]*length[i])/arc[-1]),float(distance[i]),delta[i]/max(length[i],1e-12),nearest[i]


def pine(n):
    source=(DATA/'sources/field-trunk-sample-v1/site1_plot1_tree1.txt') if n==1 else DATA/f'sources/trunk-prototypes-v1/pine-tree{n}-site1_plot1_tree{n}.txt'
    values=np.loadtxt(source,skiprows=1)
    if values.shape[1]!=4 or not np.isfinite(values).all() or len(np.unique(values[:,3]))!=1:
        raise RuntimeError('Expected finite four-column single-tree sample')
    heights=values[:,2]; observed=(float(heights.min()),float(heights.max()))
    step=.25; levels=np.arange(max(.125,observed[0]+.10),observed[1]-.08,step)
    centers=[];radii=[];audits=[]
    for j,height in enumerate(levels):
        selected=values[np.abs(heights-height)<=.125,:2]
        if len(selected)<32: continue
        c,r,a=circle(selected,n*1000+j)
        if not .002<r<1: continue
        centers.append([float(c[0]),float(c[1]),float(height)])
        radii.append(r);audits.append(dict(height_m=float(height),**a))
    if len(centers)<20: raise RuntimeError('Insufficient supported slices')
    c=np.array(centers);z=c[:,2]
    smooth=np.column_stack([local_smooth(z,c[:,0]),local_smooth(z,c[:,1]),z])
    r=isotonic_decreasing(local_smooth(z,np.asarray(radii)),[max(.1,a['angular_bin_coverage']) for a in audits])
    origin=smooth[0].copy();span=float(z[-1]-z[0]);base=float(r[0])
    normalized=(smooth-origin)/span
    samples,arc=resample(normalized,r/base,13)
    detailed,_=resample(normalized,r/base,33)
    acquisition=DATA/('reports/trunk-data-20261020/minimal-sample-receipt.json' if n==1 else f'reports/trunk-prototypes-v1/pine-tree{n}-source.json')
    metadata=DATA/'reports/trunk-data-20261020/metadata/zenodo-3701271.json'
    m=json.loads(metadata.read_text(encoding='utf8'))
    p={'id':f'PSYL-S1P1-T{n:02d}','label':f'Scots pine / forest stem {n}','kind':'measured_stem','compatible_keys':['Fontaine_Pine'],'automatic_keys':['Fontaine_Pine'],'species':{'scientific_name':'Pinus sylvestris','common_name':'Scots pine','evidence':'Official dataset scope; no separate per-tree botanical verification'},'context':{'site':'Site1/Plot1','country':'Finland','growth_environment':'managed Scots pine stand; treatment of this individual not independently resolved','sample_selection':'First three numbered trees, not shape-selected; not representative species distribution'},'source':{'record_url':'https://zenodo.org/records/3701271','doi':'10.5281/zenodo.3701271','license':'CC BY 4.0','license_url':'https://creativecommons.org/licenses/by/4.0/','authors':[v['name'] for v in m['metadata']['creators']],'file':source.relative_to(DATA).as_posix(),'sha256':sha(source),'acquisition_receipt':acquisition.relative_to(DATA).as_posix(),'acquisition_sha256':sha(acquisition),'metadata_sha256':sha(metadata)},'coverage':{'observed_height_min_m':observed[0],'observed_height_max_m':observed[1],'fitted_height_min_m':float(z[0]),'fitted_height_max_m':float(z[-1]),'actual_tree_height_known':False,'complete_branch_topology':False,'root_position':'origin of fitted observed stem segment; biological root not measured','point_count':len(values)},'normalization':{'vertical_span_m':span,'leader_arc_length_m':arc*span,'base_radius_m':base,'origin_xyz_m':[float(v) for v in origin],'orientation':'Source local X/Y and upward Z retained; no azimuth canonicalization'},'samples':samples,'metrics':{'first_fork_u':None,'leader_ratio':None,'bough_balance':None,'opening':None},'quality':{'support':'Direct stem-only TLS slices; no fork evidence','confidence':'medium; circle fits not validated against independently scanned ground truth','slice_count':len(audits),'median_angular_bin_coverage':float(np.median([v['angular_bin_coverage'] for v in audits])),'median_radial_error_m':float(np.median([v['radial_median_error_m'] for v in audits])),'fitting':'XY circle per 0.25m slice, 80%-trim reweighting; seven-slice local quadratic smoothing; nonincreasing isotonic taper. No copied bark noise.','raw_fitted_samples':detailed,'unsupported':['total tree height','crown base','main fork','branch order','root geometry','species frequency distribution']}}
    audit={'id':p['id'],'source':p['source'],'slice_audits':audits,'measured_centers_xyz_m':c.tolist(),'measured_radius_m':radii,'smoothed_centers_xyz_m':smooth.tolist(),'smoothed_radius_m':r.tolist(),'normalized_samples':detailed}
    json_write(REPORT/(p['id']+'-fit.json'),audit)
    return p


def asset_prototype(key,leader_ids):
    """Honest fallback: recovered game-asset geometry, never labelled oak TLS."""
    path=DATA/'reports/reverse-assets-v1/wood-recovery-v5.json'
    report=json.loads(path.read_text(encoding='utf8'))
    recipe=next(v for v in report['assets'] if v['key']==key)
    axes={a['id']:a for a in recipe['axes']}
    positions=[];radii=[];fork_arc=None
    for i,identity in enumerate(leader_ids):
        axis=axes[identity];points=np.asarray(axis.get('world_points',axis['points']),float)
        end=1.
        if i<len(leader_ids)-1:
            next_axis=axes[leader_ids[i+1]]
            end=float(next_axis['parent_u'])
        raw_u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(points[:,:3],axis=0),axis=1))];raw_u/=raw_u[-1]
        indices=np.flatnonzero(raw_u<end)
        out=np.vstack([points[indices],np.array([np.interp(end,raw_u,points[:,j]) for j in range(4)])])
        if positions:
            # Measured child may have its own cap offset; preserving the measured
            # connection would otherwise create an artificial gap in a C1 leader.
            out[:,:3]+=np.asarray(positions[-1])-out[0,:3]
            out=out[1:]
        positions.extend(out[:,:3]);radii.extend(out[:,3])
        if i==0:fork_arc=sum(np.linalg.norm(np.diff(np.asarray(positions),axis=0),axis=1))
    p=np.asarray(positions);r=np.asarray(radii);origin=p[0].copy();span=float(p[-1,2]-p[0,2])
    if span<=0:raise RuntimeError('Asset leader lacks upward span')
    # Smooth reference section artifacts without adding generic waveforms.
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    smoothed=np.column_stack([local_smooth(arc,p[:,j],2) for j in range(3)])
    smoothed[0]=origin;smoothed[-1]=p[-1]
    rr=np.clip(isotonic_decreasing(local_smooth(arc,r,2)),max(.0001,float(np.min(r[r>0]))*.5),None);base=float(rr[0])
    samples,total=resample((smoothed-origin)/span,rr/base,13)
    detailed,_=resample((smoothed-origin)/span,rr/base,33)
    mainchildren=[a for a in axes.values() if a['parent'] in leader_ids and a['id'] not in leader_ids and a['world_points'][0][3]>=base*.13 and a['length']>=span*.10]
    forks=[]
    for child in mainchildren:
        attach_u,distance,tangent,point=project_on_polyline(np.asarray(child['world_points'][0][:3]),smoothed)
        branch=np.asarray(child['world_points'])
        direction=branch[min(2,len(branch)-1),:3]-branch[0,:3];direction/=max(np.linalg.norm(direction),1e-12)
        forks.append({'axis_id':child['id'],'leader_arc_u':attach_u,'projection_distance_m':distance,'source_parent_axis':child['parent'],'source_parent_axis_u':child['parent_u'],'radius_m':child['world_points'][0][3],'length_m':child['length'],'opening_radians':math.acos(float(np.clip(np.dot(direction,tangent),-1,1)))})
    return {'id':'ASSET-'+key,'label':f'{key} / recovered asset leader','kind':'asset_derived','compatible_keys':['Mondstadt','Ginkgo','Chenyu_B'],'automatic_keys':['Ginkgo'] if key=='Ginkgo' else [],'species':{'scientific_name':None,'common_name':'Game-asset broadleaf structure','evidence':'No botanical identification claimed'},'context':{'growth_environment':'stylized game asset; environment unknown'},'source':{'file':path.relative_to(DATA).as_posix(),'sha256':sha(path),'source_blend':report['source'],'source_blend_sha256':report['source_sha256'],'license':'Local user-provided reference derivative; no external open-data licence asserted'},'coverage':{'actual_tree_height_known':False,'complete_branch_topology':False,'root_position':'Recovered asset axis base'},'normalization':{'vertical_span_m':span,'leader_arc_length_m':total*span,'base_radius_m':base,'origin_xyz_m':origin.tolist(),'orientation':'Measured asset local axes retained'},'samples':samples,'metrics':{'first_fork_u':min((f['leader_arc_u'] for f in forks),default=None),'leader_ratio':None,'bough_balance':sum(f['length_m'] for f in forks)/(total*span),'opening':float(np.median([f['opening_radians'] for f in forks])) if forks else None,'metric_definitions':{'first_fork_u':'earliest significant bough attachment projected to smoothed cumulative leader arc','bough_balance':'sum significant direct leader bough arc length / fitted leader arc length','opening':'median significant bough root direction vs projected leader tangent, radians'},'significant_boughs':forks},'quality':{'support':'Recovered measured asset centerlines and inferred continuous leader interpretation','confidence':'Reference-specific, not a real tree-species calibration','raw_fitted_samples':detailed,'unsupported':['species identification','real-tree frequency distribution','measured botanical fork interpretation']}}


def oak(label):
    source=DATA/f'sources/trunk-prototypes-v1/{label}_cylinder.csv'
    with source.open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(line for line in f if line.strip()))
    starts=np.array([[float(row['local_start_'+a]) for a in 'XYZ'] for row in rows])
    ends=np.array([[float(row['local_end_'+a]) for a in 'XYZ'] for row in rows])
    radii=np.array([float(row['radii']) for row in rows]);order=np.array([int(row['order']) for row in rows])
    if not all(np.isfinite(a).all() for a in (starts,ends,radii)) or np.any(radii<=0):
        raise RuntimeError('Invalid oak cylinder values')
    lengths=np.linalg.norm(ends-starts,axis=1)
    # The CSV includes later tiny cylinders marked order=1 that are spatially
    # disconnected crown fragments. Only the initial contiguous basal order-1
    # run is a defensible leader candidate without original parent IDs.
    first_order=int(order.min());stem_end=0
    while stem_end<len(order) and int(order[stem_end])==first_order:stem_end+=1
    stem_ids=np.arange(stem_end)
    # The source CSV has order but no parent indices. Recover a directed path
    # solely among order-1 cylinders with earlier-cylinder endpoint support.
    parents={};gaps={}
    for k,identity in enumerate(stem_ids):
        if k==0: parents[int(identity)]=None;gaps[int(identity)]=0.;continue
        previous=stem_ids[:k]
        distance=np.linalg.norm(ends[previous]-starts[identity],axis=1)
        j=int(np.argmin(distance));parent=int(previous[j]);gap=float(distance[j])
        parents[int(identity)]=parent;gaps[int(identity)]=gap
    terminal=int(max(stem_ids,key=lambda i:ends[i,2]))
    path=[];current=terminal
    while current is not None:
        if current in path:raise RuntimeError('Cycle in recovered leader path')
        path.append(current);current=parents[current]
    path=path[::-1]
    if path[0]!=int(stem_ids[0]) or len(path)<8:raise RuntimeError('Leader does not reach base')
    unsupported_gaps=[(i,gaps[i]) for i in path if parents[i] is not None and gaps[i]>max(.75,1.5*float(radii[parents[i]]+radii[i]))]
    if unsupported_gaps:raise RuntimeError(f'{label}: selected leader has unsupported gaps: {unsupported_gaps}')
    # Average adjacent cylinder endpoints at fitted joins. The final centerline
    # follows measured drift while smoothing cylinder-fit staircase artifacts.
    p=np.array([starts[path[0]],*[(ends[a]+starts[b])*.5 for a,b in zip(path,path[1:])],ends[path[-1]]])
    r=np.array([radii[path[0]],*[(radii[a]+radii[b])*.5 for a,b in zip(path,path[1:])],radii[path[-1]]])
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    if np.any(np.diff(arc)<=1e-8):raise RuntimeError('Degenerate recovered leader')
    smooth=np.column_stack([local_smooth(arc,p[:,j],2) for j in range(3)])
    smooth[0]=p[0];smooth[-1]=p[-1]
    sr=isotonic_decreasing(local_smooth(arc,r,2));sr=np.clip(sr,.002,None)
    origin=smooth[0].copy();span=float(smooth[-1,2]-smooth[0,2]);base=float(sr[0])
    samples,total=resample((smooth-origin)/span,sr/base,13)
    detailed,_=resample((smooth-origin)/span,sr/base,33)
    # Recover first-order bough chains from their source row order, requiring
    # endpoint adjacency. Every inferred chain retains its support distances.
    branch_ids=np.flatnonzero(order==order.min()+1)
    chains=[]
    for identity in branch_ids:
        if not chains:
            chains.append([int(identity)]);continue
        previous=chains[-1][-1]
        gap=float(np.linalg.norm(starts[identity]-ends[previous]))
        if identity==previous+1 and gap<=max(.10,float(radii[previous]+radii[identity])):
            chains[-1].append(int(identity))
        else:chains.append([int(identity)])
    forks=[];rejected=[]
    for chain in chains:
        root=chain[0];chain_length=float(np.sum(lengths[chain]))
        u,distance,tangent,attachment=project_on_polyline(starts[root],smooth)
        parent_radius=float(np.interp(u,[s['u'] for s in samples],[s['radius']*base for s in samples]))
        ratio=float(radii[root]/max(parent_radius,1e-10))
        supported=bool(distance<=max(.15,parent_radius+radii[root]))
        significant=bool(chain_length>=total*span*.10 and ratio>=.20)
        chain_points=np.array([starts[root],*[ends[i] for i in chain]])
        prefix=chain[:min(3,len(chain))];direction=np.sum(ends[prefix]-starts[prefix],axis=0);direction/=max(np.linalg.norm(direction),1e-12)
        descriptor={'source_cylinder_indices':chain,'leader_arc_u':u,'attachment_distance_m':distance,'allowed_attachment_distance_m':max(.15,parent_radius+float(radii[root])),'parent_radius_m':parent_radius,'radius_m':float(radii[root]),'radius_ratio_to_leader':ratio,'length_m':chain_length,'opening_radians':math.acos(float(np.clip(np.dot(direction,tangent),-1,1))),'start_xyz_m':starts[root].tolist(),'end_xyz_m':ends[chain[-1]].tolist(),'source_order':int(order[root]),'inference':'Order-2 consecutive chain, endpoint adjacency, closest projected leader attachment; source has no explicit parent IDs'}
        if supported and significant:
            branch_samples,_=resample((chain_points-origin)/span,np.r_[radii[root],radii[chain]]/base,13)
            descriptor['samples']=branch_samples;forks.append(descriptor)
        else:
            rejected.append({'root_index':root,'supported':supported,'significant':significant,'attachment_distance_m':distance,'radius_ratio':ratio,'length_m':chain_length})
    if not forks:
        raise RuntimeError(f'{label}: no significantly sized bough with supported leader attachment')
    acquisition=DATA/f'reports/trunk-prototypes-v1/oak-chunks/{label}-source.json'
    metadata=DATA/'reports/trunk-data-20261020/metadata/zenodo-17491805.json'
    m=json.loads(metadata.read_text(encoding='utf8'))
    p={'id':'OAK-CGFEL-'+label,'label':f'Oak QSM / {label}','kind':'measured_qsm','compatible_keys':['Mondstadt','Ginkgo','Chenyu_B'],'automatic_keys':['Mondstadt','Chenyu_B'],'species':{'scientific_name':None,'common_name':'Oak','evidence':'Official record title says oak; exact Quercus species not independently resolved per tree'},'context':{'growth_environment':'Forest-operations TLS/QSM study; individual competition, pruning and stand history unresolved','sample_selection':'First three cylinder members in official archive listing: B3/B4/B5; not shape-selected'},'source':{'record_url':'https://zenodo.org/records/17491805','doi':'10.5281/zenodo.17491805','license':'CC BY 4.0','license_url':'https://creativecommons.org/licenses/by/4.0/','authors':[v['name'] for v in m['metadata']['creators']],'file':source.relative_to(DATA).as_posix(),'sha256':sha(source),'acquisition_receipt':acquisition.relative_to(DATA).as_posix(),'acquisition_sha256':sha(acquisition),'metadata_sha256':sha(metadata),'units':'Cylinder local coordinates and radii in meters, documented in official API description'},'coverage':{'observed_height_min_m':float(min(starts[:,2].min(),ends[:,2].min())),'observed_height_max_m':float(max(starts[:,2].max(),ends[:,2].max())),'fitted_height_min_m':float(smooth[0,2]),'fitted_height_max_m':float(smooth[-1,2]),'actual_tree_height_known':False,'complete_branch_topology':False,'root_position':'QSM local coordinate base, not independently verified biological ground root','cylinder_count':len(rows)},'normalization':{'vertical_span_m':span,'leader_arc_length_m':total*span,'base_radius_m':base,'origin_xyz_m':origin.tolist(),'orientation':'Source local X/Y and upward Z retained; no azimuth canonicalization'},'samples':samples,'metrics':{'first_fork_u':min(f['leader_arc_u'] for f in forks),'leader_ratio':float(np.sum(lengths[path])/np.sum(lengths)),'bough_balance':sum(f['length_m'] for f in forks)/(total*span),'opening':float(np.median([f['opening_radians'] for f in forks])),'metric_definitions':{'first_fork_u':'earliest supported significant order-2 bough attachment projected to smoothed cumulative leader arc','bough_balance':'sum significant directly attached order-2 bough arc length / fitted leader arc length','opening':'median significant bough root direction vs projected leader tangent, radians','significant':'bough length >= 10% fitted leader length; radius >= 20% parent radius; start-to-leader distance <= max(.15m,parentR+childR)'},'significant_boughs':forks},'quality':{'support':'Published TreeQSM cylinder endpoints/radii/order, not direct raw TLS ground truth','confidence':'medium for leader; inferred parent attachment and QSM radii require visual review','leader_cylinder_indices':path,'leader_endpoint_gap_median_m':float(np.median([gaps[i] for i in path])),'leader_endpoint_gap_max_m':float(max(gaps[i] for i in path)),'significant_bough_count':len(forks),'rejected_bough_chain_count':len(rejected),'fitting':'Nearest previous order-1 endpoints create rooted acyclic path to highest tip; local quadratic smooth; nonincreasing isotonic taper. Order-2 chain inference separately audited.','raw_fitted_samples':detailed,'unsupported':['exact oak species','true whole-tree height','raw TLS support residual','unambiguous original parent IDs','species frequency distribution']}}
    p['quality']['topology_inference']='Only initial contiguous basal order-1 run considered; later disconnected order-1 crown fragments excluded. Earlier nearest endpoint parents; selected root-to-highest-supported-tip path. Inferred bridge gaps, not scanned continuous wood.'
    p['quality']['leader_bridges']=[{'from_cylinder':parents[i],'to_cylinder':i,'start_xyz_m':ends[parents[i]].tolist(),'end_xyz_m':starts[i].tolist(),'gap_m':gaps[i],'accepted_gap_bound_m':max(.75,1.5*float(radii[parents[i]]+radii[i]))} for i in path if parents[i] is not None]
    p['quality']['smoothed_to_joined_center_median_m']=float(np.median(np.linalg.norm(smooth-np.array([starts[path[0]],*[(ends[a]+starts[b])*.5 for a,b in zip(path,path[1:])],ends[path[-1]]]),axis=1)))
    audit={'id':p['id'],'source':p['source'],'cylinder_count':len(rows),'order_counts':{str(int(k)):int(np.sum(order==k)) for k in np.unique(order)},'initial_basal_order1_count':stem_end,'excluded_later_order1_fragments':int(np.sum(order==first_order))-stem_end,'leader_path_indices':path,'joined_leader_centers_xyz_m':np.array([starts[path[0]],*[(ends[a]+starts[b])*.5 for a,b in zip(path,path[1:])],ends[path[-1]]]).tolist(),'smoothed_centers_xyz_m':smooth.tolist(),'smoothed_radius_m':sr.tolist(),'raw_cylinder_radius_m':r.tolist(),'significant_boughs':forks,'rejected_bough_chains':rejected}
    json_write(REPORT/(p['id']+'-fit.json'),audit)
    return p


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--pine-count',type=int,default=3);parser.add_argument('--allow-asset-fallback',action='store_true');parser.add_argument('--oak',action='store_true');args=parser.parse_args()
    prototypes=[pine(n) for n in range(1,args.pine_count+1)]
    if args.oak:prototypes += [oak(label) for label in ('B3','B4','B5')]
    if args.allow_asset_fallback:
        prototypes += [asset_prototype(k,l) for k,l in [('Mondstadt',[0,3]),('Ginkgo',[0,3]),('Chenyu_B',[0,21])]]
    for p in prototypes:
        p['normalization']['position_divisor_m']=p['normalization']['vertical_span_m']
    library={'schema':'pcg-plants.trunk-prototypes.v1','date':'2026-10-21','sample_contract':'13 samples: uniform accumulated-arc u, position normalized by fitted leader vertical span, radius relative to fitted base radius; source physical scale retained in normalization. Native runtime uses C1 interpolation.','fitter_file':Path(__file__).relative_to(ROOT).as_posix(),'fitter_sha256':sha(Path(__file__)),'prototypes':prototypes,'limitations':['A small selected prototype set, not an estimated botanical distribution','Stem-only TLS does not reveal main forks; unknown metrics remain null','Forest stem samples cover measured segments, not verified whole-tree height','Asset-derived broadleaf entries remain explicitly separate from real measured data']}
    json_write(OUT/'library.json',library)
    print(json.dumps({'output':str(OUT/'library.json'),'prototypes':[(p['id'],p['normalization'],p['quality'].get('median_radial_error_m')) for p in prototypes]},indent=2))


if __name__=='__main__':main()
