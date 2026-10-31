"""Add an independent three-stream frame revision to a synchronized input.

Stages are saved to separate review files, always rebuilt from the synchronized
accepted input. Never overwrite a review, accepted asset, source or old rule.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_frame_core as core
import pcg_frame_carriers as frame_carriers
import pcg_structure_core as structures
import expand_building_pcg as ex
from integrate_modular_pcg import legacy_snapshot
from integrate_pcg_structures import inventory, bounds
from extend_architecture_references import stage as stage_scene
from integrate_pcg_variation import label

PALETTE_CACHE={}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _point(g,position,values):
    n=g.node('GeometryNodeMeshLine','Independent frame declaration',mode='OFFSET')
    g.put(n,'Count',1);g.put(n,'Start Location',position);g.put(n,'Offset',(0,0,0))
    geo=n.outputs['Mesh']
    for name,value,kind in values:geo=core.store(g,geo,name,value,kind)
    return core.store(g,geo,'schema_version',core.SCHEMA)


def semantic_domains(g,carrier,p,facade_carrier=None):
    """Persist physical cells/segments/access, independently of facade parts."""
    cells=[];facades=[];junctions=[];access=[]
    for i,cell in enumerate(carrier.get('occupancy_cells',[])):
        lo=core.coordinate(g,cell['min'],p);hi=core.coordinate(g,cell['max'],p)
        n=g.node('ShaderNodeVectorMath','Occupied declaration center',operation='ADD');g.put(n,0,lo);g.put(n,1,hi)
        s=g.node('ShaderNodeVectorMath','Cell center half',operation='SCALE');g.put(s,0,n.outputs['Vector']);g.put(s,'Scale',.5)
        cells.append(_point(g,s.outputs['Vector'],[(key,cell[key],'INT') for key in ('mass_id','arm_id','level_segment_id','support_id','cell_id','support_kind','support_a_id','support_b_id')]+[
            ('bounds_min',lo,'FLOAT_VECTOR'),('bounds_max',hi,'FLOAT_VECTOR'),('frame_topology',carrier['topology'],'INT'),('height_mode',carrier['height_mode'],'INT')]))
    for i,seg in enumerate((facade_carrier or carrier).get('facade_segments',[])):
        a=core.coordinate(g,seg['a'],p);b=core.coordinate(g,seg['b'],p)
        n=g.node('ShaderNodeVectorMath','Exposed segment center',operation='ADD');g.put(n,0,a);g.put(n,1,b)
        s=g.node('ShaderNodeVectorMath','Segment midpoint',operation='SCALE');g.put(s,0,n.outputs['Vector']);g.put(s,'Scale',.5)
        normal=seg.get('normal',(0,-1,0));tangent=seg.get('tangent',(-normal[1],normal[0],0))
        role=seg.get('role',1);role={'street':1,'courtyard':2,'end':3,'service':4,'tunnel':5}.get(role,role)
        low_z=g.split(a)['Z'];high_z=g.split(core.coordinate(g,seg['a_top'],p))['Z']
        facades.append(_point(g,s.outputs['Vector'],[
            ('facade_segment_id',seg.get('facade_segment_id',i),'INT'),('mass_id',seg.get('mass_id',0),'INT'),('arm_id',seg.get('arm_id',0),'INT'),
            ('level_segment_id',seg['level_segment_id'],'INT'),
            ('role',role,'INT'),('start',a,'FLOAT_VECTOR'),('end',b,'FLOAT_VECTOR'),('normal',normal,'FLOAT_VECTOR'),('tangent',tangent,'FLOAT_VECTOR'),('min_z',low_z,'FLOAT'),('max_z',high_z,'FLOAT')]))
    topology=carrier['topology']
    pairs={1:((1,2),),2:((1,2),),3:((1,2),),4:((1,2),(1,3)),5:((1,2),(1,3),(2,4),(3,4)),6:((1,2),)}.get(topology,())
    def value(c,axis):return c[0]+c[1]*.3 if axis<2 else c[0]*8+c[1]*5+c[2]*2+c[3]
    for i,(ma,mb) in enumerate(pairs):
        # Locate the unique responsibility on the actual declared mass contact,
        # rather than publishing a placeholder at the footprint center.
        aa=[m for m in carrier['masses'] if m['mass_id']==ma][0]['bounds']
        bb=[m for m in carrier['masses'] if m['mass_id']==mb][0]['bounds']
        mid=[]
        for axis in range(3):
            lo=max((aa[axis*2],bb[axis*2]),key=lambda c:value(c,axis))
            hi=min((aa[axis*2+1],bb[axis*2+1]),key=lambda c:value(c,axis))
            mid.extend((x+y)*.5 for x,y in zip(lo,hi))
        v=tuple(mid)+(0.,)
        junctions.append(_point(g,core.coordinate(g,v,p),[('junction_id',topology*100+i+1,'INT'),
            ('mass_a',ma,'INT'),('mass_b',mb,'INT'),('junction_type',2 if topology==6 else 1,'INT')]))
    for i,a in enumerate(carrier.get('access',[])):
        if 'bounds' in a:
            lo,hi=a['bounds']
            mid=tuple((x+y)*.5 for x,y in zip(lo,hi))
            sv=list(mid);ev=list(mid);sv[2:4]=lo[2:4];ev[2:4]=hi[2:4]
            start=core.coordinate(g,sv,p);end=core.coordinate(g,ev,p)
            low=core.coordinate(g,lo,p);high=core.coordinate(g,hi,p)
            lw=g.split(low);hw=g.split(high);width=g.math('SUBTRACT',hw['X'],lw['X'])
        else:
            pt=core.coordinate(g,a.get('point',(0,)*9),p)
            start=pt;end=pt;width=1.2
        n=g.node('ShaderNodeVectorMath','Access responsibility midpoint',operation='ADD');g.put(n,0,start);g.put(n,1,end)
        s=g.node('ShaderNodeVectorMath','Access center',operation='SCALE');g.put(s,0,n.outputs['Vector']);g.put(s,'Scale',.5)
        access.append(_point(g,s.outputs['Vector'],[
            ('access_id',a.get('access_id',i),'INT'),('passage',a.get('kind')=='passage','BOOLEAN'),
            ('start',start,'FLOAT_VECTOR'),('end',end,'FLOAT_VECTOR'),('normal',a.get('normal',(0,1,0)),'FLOAT_VECTOR'),
            ('clearance_width',width,'FLOAT'),('clearance_height',p['fh'],'FLOAT'),('width',width,'FLOAT'),('height',p['fh'],'FLOAT')]))
    return {'Frame Specification':g.join(cells,'Declared occupied intervals'),
            'Facade Segments':g.join(facades,'Exposed facade declaration'),
            'Junctions':g.join(junctions,'Unique connection responsibility'),
            'Access Responsibilities':g.join(access,'Declared external access responsibility')}


def actual_access(g,hosts,responsibilities):
    role=core.named(g,'host_role','INT');entrances=g.node('GeometryNodeDeleteGeometry','Actual first-floor entry access',domain='POINT')
    g.put(entrances,'Geometry',hosts);g.put(entrances,'Selection',g.boolean('NOT',core.eq(g,role,2)))
    geo=entrances.outputs['Geometry'];position=g.node('GeometryNodeInputPosition','Actual door lower datum').outputs['Position']
    normal=core.named(g,'normal','FLOAT_VECTOR');size=g.split(core.named(g,'nominal_size','FLOAT_VECTOR'))
    def offset(sign):
        n=g.node('ShaderNodeVectorMath','Door access side offset',operation='SCALE');g.put(n,0,normal);g.put(n,'Scale',sign*.3)
        v=g.node('ShaderNodeVectorMath','Door access side point',operation='ADD');g.put(v,0,position);g.put(v,1,n.outputs['Vector'])
        return v.outputs['Vector']
    for key,val,kind in [('position',position,'FLOAT_VECTOR'),('start',offset(1),'FLOAT_VECTOR'),('end',offset(-1),'FLOAT_VECTOR'),
        ('width',size['X'],'FLOAT'),('height',size['Z'],'FLOAT'),('clearance_width',size['X'],'FLOAT'),('clearance_height',size['Z'],'FLOAT'),('passage',False,'BOOLEAN')]:
        geo=core.store(g,geo,key,val,kind)
    passage=g.node('GeometryNodeDeleteGeometry','Only declared through-court passage',domain='POINT')
    g.put(passage,'Geometry',responsibilities);g.put(passage,'Selection',g.boolean('NOT',core.named(g,'passage','BOOLEAN')))
    return g.join([geo,passage.outputs['Geometry']],'Actual entries and real courtyard passage')


def build_shape(typ,row,roof,assets,palette,standard,collection):
    import pcg_frame_carriers as carriers
    import pcg_frame_surfaces as surface
    g=base.Graph(f'PCGF_{typ}_{row["topology"]}_{row["height_mode"]}_roof{roof}',core.INPUTS+core.DERIVED,
                 [(key,'Geometry') for key in core.OUTPUTS if key!='Resolved State'])
    p={key:g.inp.outputs['Frame '+key] for key in ('width','depth','tx','ty','floors','wing_floors','podium_floors','fh','rise')}
    state={key:g.inp.outputs['Resolved '+key] for key in ('bay','balcony','mechanical','density','roof')}
    state['setback']=0
    state['_roof_static']=roof
    carrier=carriers.build_carrier(row['topology'],row['height_mode'],False,roof)
    layers=surface.build(g,typ,carrier,p,state,assets,palette,standard,collection)
    # Surface colour choices tint only clones and never feed occupancy/hosts.
    import pcg_lowrise_variation as expression
    materials={}
    seen=set()
    def collect(tree):
        if tree.name in seen:return
        seen.add(tree.name)
        for node in tree.nodes:
            if node.bl_idname=='GeometryNodeObjectInfo':
                obj=node.inputs['Object'].default_value
                if obj and obj.type=='MESH':
                    for mat in obj.data.materials:
                        if mat and expression._role(mat):materials[mat.name]=mat
            if node.bl_idname=='GeometryNodeSetMaterial':
                mat=node.inputs['Material'].default_value
                if mat and expression._role(mat):materials[mat.name]=mat
            if node.bl_idname=='GeometryNodeGroup':collect(node.node_tree)
    collect(g.tree)
    category=structures.surface_category(g,typ,8,3)
    colour_profile=typ if typ<4 else 0 if typ in (4,7) else 3
    if typ in (4,5,6):
        expression.PALETTE_COLOURS[100+typ]=[dict(c,roof=(.20+i*.035,.22+i*.035,.24+i*.035)) for i,c in enumerate(expression.PALETTE_COLOURS[colour_profile])]
        colour_profile=100+typ
    cache=PALETTE_CACHE.setdefault(typ,{})
    for key in ('body','essential','required','optional'):
        layers[key]=expression._palette(g,colour_profile,layers[key],category,list(materials.values()),cache,key)
    body=core.store(g,layers['body'],'pcg_role',1,domain='FACE')
    essential=layers.get('essential');required=layers.get('required');optional=layers.get('optional')
    if optional is not None:optional=g.switch('GEOMETRY',g.inp.outputs['Details'],None,optional,'Optional exterior assemblies')
    expression=g.join([x for x in (required,optional) if x is not None],'Sealed exterior surface expression')
    detail=g.join([x for x in (essential,expression) if x is not None],'Necessary structure and parts')
    geometry=g.join([x for x in (body,detail) if x is not None],'Complete frame exterior')
    outputs=dict(Geometry=geometry,Shell=body,Details=detail,**{'Body Shell':body,'Essential Structure':essential,'Surface':expression,'Hosts':layers['hosts']})
    outputs.update(semantic_domains(g,carriers.build_carrier(row['topology'],row['height_mode'],False,3),p,carrier))
    outputs['Access']=actual_access(g,layers['hosts'],outputs['Access Responsibilities'])
    g.tree['pcgf_carrier_json']=json.dumps(carrier,ensure_ascii=False)
    g.tree['pcgf_building_type']=typ;g.tree['pcgf_frame_candidate_id']=row['id'];g.tree['pcgf_roof']=roof
    return g.finish(outputs)


def build_type(typ,stage,assets,palette,standard,collection):
    g=base.Graph('PCGF_Type_'+str(typ)+'_'+core.LABELS[typ],core.INPUTS,[(key,'Geometry') for key in core.OUTPUTS])
    p,frame=core.resolve_frame(g,typ,stage);state=core.resolve_structure(g,typ,frame)
    routes={key:None for key in core.OUTPUTS if key!='Resolved State'};cases=[]
    for row in core.candidates(typ,stage):
        for roof in core.ROOFS[typ]:
            tree=build_shape(typ,row,roof,assets,palette,standard,collection)
            n=g.node('GeometryNodeGroup','Boundary grammar '+str(row['id'])+' roof '+str(roof),node_tree=tree)
            for s in core.INPUTS:g.put(n,s[0],g.inp.outputs[s[0]])
            for key,value in p.items():g.put(n,'Frame '+key,value)
            for key in ('roof','bay','balcony','mechanical','density'):g.put(n,'Resolved '+key,state[key])
            chosen=core._and(g,core.eq(g,frame['candidate_id'],row['id']),core.eq(g,state['roof'],roof))
            for key in routes:routes[key]=g.switch('GEOMETRY',chosen,routes[key],n.outputs[key],'Select '+key)
            cases.append(dict(row,id=f'{row["id"]}_r{roof}',frame_candidate_id=row['id'],roof=roof,
                parameters=dict(row['parameters'],**{'Roof Mode':roof,'Wing Ratio':2,'Mirror Mode':1,'Street Rotation':0,
                    'Structure Variation':False,'Bay Mode':1,'Balcony Mode':1,'Mechanical Mode':1,'Density Mode':2,'Setback Mode':1})))
            print('__PCGF_SHAPE__'+str(typ)+'/'+str(row['id'])+'/'+str(roof),flush=True)
    for key in routes:
        routes[key]=core.rotate_semantics(g,routes[key],frame,key)
        routes[key]=g.switch('GEOMETRY',state['valid'],None,routes[key],'Reject incompatible '+key)
    routes['Resolved State']=core.diagnostics(g,typ,p,frame,state)
    g.tree['pcgf_candidates_json']=json.dumps(cases,ensure_ascii=False)
    g.tree['pcgf_schema_version']=core.SCHEMA
    g.tree['pcgf_seed_policy']='Frame Seed: composition. Structure Seed: compatible structure. Seed: compatible exterior expression.'
    return g.finish(routes),cases


def master(groups,stage):
    g=base.Graph('PCG_Building_Frames',core.INPUTS,[(key,'Geometry') for key in core.OUTPUTS])
    routes={key:None for key in core.OUTPUTS}
    for typ,tree in groups.items():
        n=g.node('GeometryNodeGroup','Typology '+core.LABELS[typ],node_tree=tree)
        for s in core.INPUTS:g.put(n,s[0],g.inp.outputs[s[0]])
        hit=core.eq(g,g.inp.outputs['Building Type'],typ)
        for key in routes:routes[key]=g.switch('GEOMETRY',hit,routes[key],n.outputs[key],'Typology '+key)
    g.tree.is_modifier=True;g.tree['pcgf_schema_version']=core.SCHEMA;g.tree['pcgf_stage']=stage
    g.tree['pcgf_type_map_json']=json.dumps(dict(enumerate(core.LABELS)))
    g.tree['pcgf_frame_map_json']=json.dumps(dict(enumerate(core.FRAME_LABELS)))
    g.tree['pcgf_error_codes_json']=json.dumps({0:'valid',30:'frame/roof/capacity lock unsupported',31:'structural lock unsupported by this frame revision'})
    return g.finish(routes)


def holder(coll,tree,name,params):
    obj=bpy.data.objects.new(name,bpy.data.meshes.new(name+'_Holder'));coll.objects.link(obj)
    m=obj.modifiers.new('PCG Frames','NODES');m.node_group=tree
    sockets={s.name:s.identifier for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    for key,value in params.items():base.set_modifier_input(m,sockets[key],value)
    obj['pcgf_parameters_json']=json.dumps(params,ensure_ascii=False)
    return obj


def frame_signature(typ,row,ratio):
    """Readable declaration; physical signatures determine cluster quotas."""
    return (typ,row['topology'],row['height_mode'],0 if row['topology'] in (0,6) else ratio)


def _cluster_physical_signature(typ,row,ratio,resolution=12):
    """Sample real occupied cells using the saved-body validator's D4 method.

    Cluster holders freeze Frame Variation, so the low wing uses the first
    registered height fraction. The shared flat roof and disabled attachments
    leave the occupied carrier as their composition. Normalising each axis
    excludes aspect-only differences; D4 excludes rotation and mirror aliases.
    The saved-file validator independently checks the assembled Body Shell.
    """
    preset=core.defaults(typ)
    floors=preset['Floors']
    wing=max(1,min(floors-1,int(floors*.5)))
    podium=max(1,min(3,int(floors*.2)))
    width,depth=preset['Footprint Width'],preset['Footprint Depth']
    carrier=frame_carriers.build_carrier(row['topology'],row['height_mode'],False,3)
    dimensions=dict(width=width,depth=depth,
        thickness_x=width*(.24,.30,.34)[ratio-1],
        thickness_y=depth*(.30,.24,.34)[ratio-1],
        floors=floors,wing_floors=wing,podium_floors=podium,
        floor_height=preset['Floor Height'],roof_height=0.)
    evaluate=lambda point:frame_carriers.evaluate_vertex(point,**dimensions)
    cells=[(evaluate(cell['min']),evaluate(cell['max']))
           for cell in carrier['occupancy_cells']]
    bounds=[[(min if side==0 else max)(cell[side][axis] for cell in cells) for axis in range(3)]
            for side in (0,1)]
    size=[bounds[1][axis]-bounds[0][axis] for axis in range(3)]
    heights=(.10,.45,.80)
    def occupied(x,y,z):
        point=(bounds[0][0]+size[0]*(x+.5)/resolution,
               bounds[0][1]+size[1]*(y+.5)/resolution,
               bounds[0][2]+size[2]*z)
        return int(any(all(lo[axis]-1e-9<=point[axis]<=hi[axis]+1e-9
                           for axis in range(3)) for lo,hi in cells))
    grids=[tuple(tuple(occupied(x,y,z) for x in range(resolution))
                 for y in range(resolution)) for z in heights]
    def rotate(grid):
        return tuple(tuple(grid[resolution-1-x][y] for x in range(resolution))
                     for y in range(resolution))
    versions=[]
    for mirrored in (False,True):
        current=[tuple(tuple(reversed(line)) if mirrored else line for line in grid)
                 for grid in grids]
        for rotation in range(4):
            versions.append(tuple(current))
            current=[rotate(grid) for grid in current]
    canonical=min(versions)
    digest=hashlib.sha256(json.dumps(canonical,separators=(',',':'),sort_keys=True).encode()).hexdigest()
    return dict(sha256=digest,resolution=resolution,heights=list(heights),
        occupied_samples=sum(sum(line) for grid in canonical for line in grid),
        method='Normalised occupied carrier cells; 12x12 samples at z=.10,.45,.80; D4 canonicalisation')


def cluster_assign(count,typ=4,stage=3):
    rows=core.candidates(typ,stage)
    if count<0 or not rows:raise ValueError('Nonnegative count and available frame candidates required')
    signatures=[];seen=set();declarations=set();aliases=[]
    for ratio in (1,2,3):
        for row in rows:
            declaration=frame_signature(typ,row,ratio)
            if declaration in declarations:continue
            declarations.add(declaration)
            physical=_cluster_physical_signature(typ,row,ratio)
            key=physical['sha256']
            if key not in seen:
                signatures.append((row,ratio,physical));seen.add(key)
            else:
                aliases.append(dict(signature=declaration,physical_signature=key))
    # Deterministic finite round-robin: never reject/retry locked requests.
    assigned=[]
    for i in range(count):
        row,ratio,physical=signatures[i%len(signatures)]
        assigned.append(dict(building_id=i,signature=frame_signature(typ,row,ratio),
                             physical_signature=physical['sha256'],
                             parameters=dict(row['parameters'],**{'Wing Ratio':ratio,'Frame Seed':100+i})))
    return dict(requested=count,available_signatures=len(signatures),unique_assigned=min(count,len(signatures)),
                repeats=max(0,count-len(signatures)),assignments=assigned,
                physical_signature_method=signatures[0][2]['method'],
                physical_signature_resolution=signatures[0][2]['resolution'],
                physical_signature_heights=signatures[0][2]['heights'],
                physical_aliases=aliases)


def build(out,input_sha,stage):
    before=legacy_snapshot()
    baseline=base.PCG_ROOT/'manifests/baselines/261006-PCG.frame.legacy-baseline.json'
    baseline.write_text(json.dumps(before,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    assets,palettes,standard=inventory();groups={};profiles=[]
    scene=bpy.data.scenes.new('PCG_Frame_Lab');bpy.context.window.scene=scene
    carriers=bpy.data.collections.new('PCGF_Frame_Carriers');scene.collection.children.link(carriers)
    for typ in range(8):
        if not core.candidates(typ,stage):continue
        palette=palettes[typ if typ<6 else 3 if typ==6 else 0]
        groups[typ],cases=build_type(typ,stage,assets,palette,standard,carriers)
        profiles.append(dict(id=typ,label=core.LABELS[typ],group=groups[typ].name,object='PCGF_'+core.LABELS[typ],
            modifier='PCG Frames',preset=core.defaults(typ),candidates=cases))
    tree=master(groups,stage);samples=[]
    stagecoll=stage_scene(scene,'PCGF_LabStage',(480,420,.8))
    showcase={0:3 if stage>=2 else 0,1:2 if stage>=2 else 0,2:0,3:2 if stage>=2 else 0,4:1,5:1,6:4 if stage>=2 else 1,7:5}
    for profile in profiles:
        typ=profile['id'];coll=bpy.data.collections.new('PCGF_Sample_'+profile['label']);scene.collection.children.link(coll)
        params=dict(profile['preset'],**{'Frame Mode':showcase[typ]+1,'Frame Variation':True})
        obj=holder(coll,tree,profile['object'],params);obj.location=((typ%4-1.5)*95,(typ//4)*145,0);samples.append(obj)
        lo,hi=bounds(obj)
        if (hi-lo).length<.1:raise RuntimeError('Empty new frame sample '+obj.name)
        label(coll,profile['label'],obj.location+Vector((-15,-30,.03)),.7)
        center=obj.location+(lo+hi)/2;dim=max(hi-lo)
        cam=base.create_camera('PCGF_Camera_'+profile['label'],center+Vector((1.4,-2.4,1.8))*dim,center,dim*1.8,stagecoll)
        cam.data.clip_end=9000;base.fit_camera(scene,cam,[obj],margin=.12)
    scene.camera=bpy.data.objects['PCGF_Camera_BritishApartment']
    comparison=bpy.data.scenes.new('PCG_Frame_Comparison');bpy.context.window.scene=comparison
    comparestage=stage_scene(comparison,'PCGF_CompareStage',(700,600,.8));matrix=[]
    for profile in profiles:
        typ=profile['id'];entries=[]
        for index,row in enumerate(profile['candidates']):
            coll=bpy.data.collections.new(f'PCGF_Matrix_{typ}_{row["id"]}');comparison.collection.children.link(coll)
            params=dict(profile['preset'],**row['parameters'])
            obj=holder(coll,tree,f'PCGF_Matrix_{typ}_{row["id"]}',params);lo,hi=bounds(obj)
            if (hi-lo).length<.1:raise RuntimeError('Empty frame matrix '+obj.name)
            scale=14/max(profile['preset']['Floors']*profile['preset']['Floor Height'],4)
            origin=Vector(((typ%4-1.5)*140+(index%3-1)*40,(typ//4)*270+(index//3)*55,0))
            obj.scale=(scale,)*3;obj.location=origin-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
            obj['pcgf_matrix_signature']=json.dumps([typ,row['topology'],row['height_mode'],row['roof']])
            label(coll,core.FRAME_LABELS[row['topology']]+' '+('low wing' if row['height_mode'] else 'equal')+' / roof '+str(row['roof']),origin+Vector((-17,-21,.03)),.43)
            matrix.append(obj)
    comparison.camera=base.create_camera('PCGF_MatrixCamera',(270,-1000,1100),(0,160,5),640,comparestage)
    comparison.camera.data.clip_end=10000;base.fit_camera(comparison,comparison.camera,matrix,.08)
    cluster=None
    if stage>=3:
        cluster=cluster_assign(12,4,stage)
        cscene=bpy.data.scenes.new('PCG_Frame_Cluster');bpy.context.window.scene=cscene
        cstage=stage_scene(cscene,'PCGF_ClusterStage',(520,400,.8));models=[]
        for row in cluster['assignments']:
            for variant in (False,True):
                i=row['building_id'];coll=bpy.data.collections.new(f'PCGF_Cluster_{variant}_{i}');cscene.collection.children.link(coll)
                common=dict(core.defaults(4),**{'Frame Variation':False,'Structure Variation':False,'Roof Mode':3,'Bay Mode':1,'Balcony Mode':1,
                    'Mechanical Mode':1,'Density Mode':2,'Setback Mode':1,'Mirror Mode':1,'Seed':10+i})
                params=dict(common,**(row['parameters'] if variant else {'Frame Mode':1,'Height Mode':1,'Wing Ratio':2}))
                obj=holder(coll,tree,f'PCGF_Cluster_{"varied" if variant else "fixed"}_{i}',params)
                obj.location=((i%4-1.5)*47,(i//4)*44+(165 if variant else 0),0)
                obj['pcgf_building_id']=i;obj['pcgf_frame_signature']=json.dumps(row['signature'] if variant else (4,0,0,2));models.append(obj)
        label(cstage,'Fixed rectangle / same structural locks',Vector((-95,-30,.03)),1.)
        label(cstage,'Varied frames / same structural locks',Vector((-95,135,.03)),1.)
        cscene.camera=base.create_camera('PCGF_ClusterCamera',(280,-520,620),(0,120,8),480,cstage)
        cscene.camera.data.clip_end=10000;base.fit_camera(cscene,cscene.camera,models,.09)
    catalog=dict(schema=core.SCHEMA,version=core.VERSION,stage=stage,input_sha256=input_sha,master=tree.name,profiles=profiles,
        outputs=list(core.OUTPUTS),frame_labels=list(core.FRAME_LABELS),cluster=cluster,
        seed_policy='Frame composition / compatible structure / compatible parts are independently frozen streams.',
        scope='Orthogonal, exterior-only finite building grammar. T and double towers deferred; no composed-frame top setback yet.',
        baseline=str(baseline.relative_to(base.ROOT)))
    for s in (scene,comparison):s['pcgf_manifest_json']=json.dumps(catalog,ensure_ascii=False)
    if cluster:cscene['pcgf_manifest_json']=json.dumps(catalog,ensure_ascii=False)
    if before!=legacy_snapshot(before['names']):raise RuntimeError('Accepted functional state changed during frame integration')
    catalogpath=base.PCG_ROOT/f'catalogs/261006-PCG.frames-stage{stage}.catalog.json'
    catalogpath.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if stage==3:(base.PCG_ROOT/'catalogs/261006-PCG.frames.catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    readme=bpy.data.texts.new('README_PCGF_框架组成与三层随机.txt')
    readme.write('2026-10-08 框架PCG\n当前主组PCG_Building_Frames；PCG_Frame_Lab：八类型独立实时样例。\nPCG_Frame_Comparison：合法框架／屋面矩阵；PCG_Frame_Cluster：固定／随机框架集群，同中层锁。\nFrame Seed/Variation：框架族、主要翼厚、主次高度；Structure Seed/Variation：屋面、凸窗、阳台、设备、窗格密度；Seed/Variation：兼容部件与配色。\nFrame Mode 0自动1矩形2L3主屋低翼4转角联排5U6回字7裙房单塔。Height Mode0自动1同高2低翼。\n新Footprint Width/Depth为外包络；旧Width/Depth/Profile仍在旧组，旧行为保留。\n回字首层真实穿堂，上部闭合；内院为空，不建室内。只焊主体，附件独立。\n锁定不兼容时Geometry为空，Resolved State记录pcg_valid/pcg_error与原请求。\n新组合暂不开放上部退台锁，旧中层组保留退台。町屋本轮维持直排；T形／双塔后续。\n')
    bpy.context.window.scene=scene
    for obj in scene.objects:obj.select_set(False)
    sample=bpy.data.objects['PCGF_BritishApartment'];sample.select_set(True);bpy.context.view_layer.objects.active=sample
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.shading.type='MATERIAL';space.region_3d.view_location=sample.location+Vector((0,0,10));space.region_3d.view_distance=75
                space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
    out.parent.mkdir(parents=True,exist_ok=True);bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out),check_existing=False)
    print('__PCGF_BUILD__'+json.dumps(dict(output=str(out),stage=stage,profiles=len(profiles),matrix=len(matrix),legacy_preserved=True)))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--input-sha256',required=True);p.add_argument('--stage',type=int,choices=(1,2,3),default=3)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source=Path(bpy.data.filepath).resolve();out=(base.ROOT/a.output).resolve()
    if not bpy.app.background or not bpy.data.filepath or sha(source)!=a.input_sha256.lower():raise RuntimeError('Synchronized background input required')
    if not base.pcg_output_allowed(out) or source==out or out.exists():raise RuntimeError('Fresh review output required')
    if bpy.data.node_groups.get('PCG_Building_Frames'):raise RuntimeError('Frame revision already installed; protect existing user rules')
    build(out,a.input_sha256.lower(),a.stage)

if __name__=='__main__':main()
