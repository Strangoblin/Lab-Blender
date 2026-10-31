"""Shared native Geometry Nodes primitives for the six second-batch recipes.

Python builds editable graphs once. Evaluation, repetition, random choices and
exterior-boundary assembly subsequently run entirely in Geometry Nodes.
"""
import json
import math

import bpy

from build_building_pcg import Graph as BaseGraph


class Graph(BaseGraph):
    """Keep labels readable while avoiding quadratic duplicate-name scans."""
    def node(self, kind, label, **properties):
        node=self.tree.nodes.new(kind)
        node.label=label
        node.name=f'{self.index:05d} {label}'
        node.width=205
        for key,value in properties.items():setattr(node,key,value)
        node.location=((self.index//6)*270,-(self.index%6)*250)
        self.index+=1
        return node

KEYS = ('wall', 'roof', 'trim', 'wood', 'metal', 'glass', 'door', 'base', 'secondarywall')
IDS = ('EA_JP_L_COURT_HOUSE', 'BR_COURTYARD_APARTMENT', 'EA_PODIUM_SINGLE_TOWER',
       'BR_SEMI_DETACHED', 'EA_JP_DOGLEG_APARTMENT', 'BR_MODERNIST_SLAB_TOWER')
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
INPUTS = [('Building Type', 'Int', 0, 0, 5),
          ('Footprint Width', 'Float', 11.2, 1., 120.),
          ('Footprint Depth', 'Float', 11.2, 1., 100.),
          ('Floors', 'Int', 2, 1, 60), ('Floor Height', 'Float', 2.8, 2., 5.),
          ('Roof Height', 'Float', .95, .1, 5.), ('Units', 'Int', 3, 1, 12),
          ('Surface Seed', 'Int', 7, 0, 100000),
          ('Structure Seed', 'Int', 7, 0, 100000)]
PRESETS = {0: (11.2,11.2,2,2.8,.95,3), 1: (28.,24.,4,3.35,2.8,6),
           2: (32.,24.,16,3.2,1.,6), 3: (12.8,9.65,2,2.85,2.28,2),
           4: (26.,18.,4,3.1,.65,7), 5: (30.,10.5,16,3.,1.,10)}


def graph(pid):
    specs = [tuple(s) for s in INPUTS]
    if pid in PRESETS:
        values = dict(zip(('Footprint Width','Footprint Depth','Floors','Floor Height','Roof Height','Units'), PRESETS[pid]))
        values['Building Type'] = pid
        specs = [(s[0],s[1],values.get(s[0],s[2]),*s[3:]) for s in specs]
    g = Graph('PCG2V2_'+IDS[pid], specs, [(o,'Geometry') for o in OUTPUTS])
    g.tree.is_modifier = True
    g.tree['pcg2_id'] = pid
    g.tree['pcg2_recipe'] = IDS[pid]
    for socket in g.tree.interface.items_tree:
        if socket.item_type=='SOCKET' and socket.in_out=='INPUT':socket.force_non_field=True
    g.tree['pcg2_policy'] = 'Dedicated complete typology; native bay/floor repeats; no handlers or whole-building asset selection'
    return g


def clamp(g, value, low, high, label='Legal range'):
    return g.math('MINIMUM',g.math('MAXIMUM',value,low,label+' minimum'),high,label+' maximum')


def random(g, seed, identity, low=0., high=1.):
    n=g.node('FunctionNodeRandomValue','Semantic random '+str(identity),data_type='FLOAT')
    g.put(n,'Min',low);g.put(n,'Max',high)
    # Random Value's unlinked ID uses an implicit element field. A default
    # integer alone does not make it a singleton suitable for Transform.
    ident=g.node('FunctionNodeInputInt','Constant semantic identity '+str(identity),integer=identity)
    g.put(n,'ID',ident.outputs[0]);g.put(n,'Seed',seed)
    return n.outputs['Value']


def parameters(g,pid):
    p=g.inp.outputs
    limits={0:(9.,16.,9.,16.,2,3,2.65,3.2,.4,1.6),
            1:(22.,42.,20.,36.,3,6,2.9,3.6,1.8,3.6),
            2:(26.,48.,20.,36.,8,30,3.,3.8,.6,2.),
            3:(11.5,18.,8.,13.,1,3,2.65,3.2,1.5,3.),
            4:(20.,38.,15.,27.,3,7,2.8,3.4,.4,1.2),
            5:(24.,42.,9.,14.,9,30,2.8,3.4,.6,1.8)}[pid]
    w0,w1,d0,d1,f0,f1,h0,h1,r0,r1=limits
    w=clamp(g,p['Footprint Width'],w0,w1,'Type frontage')
    d=clamp(g,p['Footprint Depth'],d0,d1,'Type depth')
    f=clamp(g,p['Floors'],f0,f1,'Type floors')
    fh=clamp(g,p['Floor Height'],h0,h1,'Type floor height')
    rise=clamp(g,p['Roof Height'],r0,r1,'Type roof height')
    return dict(w=w,d=d,fh=fh,floors=f,rise=rise,units=clamp(g,p['Units'],1,12,'Type units'),
                height=g.math('MULTIPLY',f,fh))


def transform(g,geo,translation=None,rotation=None,scale=None,label='Anchor'):
    n=g.node('GeometryNodeTransform',label)
    g.put(n,'Geometry',geo)
    for key,value in (('Translation',translation),('Rotation',rotation),('Scale',scale)):
        if value is not None:g.put(n,key,value)
    return n.outputs['Geometry']


def repeat(g,geo,count,offset,start=(0,0,0),label='Repeat'):
    line=g.node('GeometryNodeMeshLine',label+' anchors',mode='OFFSET')
    g.put(line,'Count',g.math('MAXIMUM',count,1));g.put(line,'Offset',offset);g.put(line,'Start Location',start)
    ins=g.node('GeometryNodeInstanceOnPoints',label+' instances')
    g.put(ins,'Points',line.outputs['Mesh']);g.put(ins,'Instance',geo)
    real=g.node('GeometryNodeRealizeInstances',label+' realized')
    g.put(real,'Geometry',ins.outputs['Instances'])
    return real.outputs['Geometry']


def box(g,mats,key,size,center=(0,0,0),label='Closed attachment'):
    n=g.node('GeometryNodeMeshCube',label)
    g.put(n,'Size',g.vector(*size) if isinstance(size,(tuple,list)) else size)
    geo=transform(g,n.outputs['Mesh'],g.vector(*center) if isinstance(center,(tuple,list)) else center,label=label+' support')
    return g.material(geo,mats[key],label+' material')


def template(collection,mats,name,vertices,faces,material_indices=None):
    mesh=bpy.data.meshes.new(name+'_Mesh');mesh.from_pydata(vertices,[],faces);mesh.update()
    for k in KEYS:mesh.materials.append(mats[k])
    if material_indices:
        for p,i in zip(mesh.polygons,material_indices):p.material_index=i
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj)
    obj.hide_render=True;obj.hide_set(True)
    obj['pcg2_asset_role']='Parametric boundary or reusable attachment; not complete fixed building'
    return obj


def deform(g,obj,x=1.,y=1.,z=1.,translation=None,label='Semantic boundary dimensions'):
    n=g.node('GeometryNodeObjectInfo',label+' source',transform_space='ORIGINAL')
    g.put(n,'Object',obj);g.put(n,'As Instance',False)
    return transform(g,n.outputs['Geometry'],translation,scale=g.vector(x,y,z),label=label)


def weld(g,geos,label='Weld boundary'):
    n=g.node('GeometryNodeMergeByDistance',label)
    g.put(n,'Geometry',g.join(geos));g.put(n,'Distance',.00001)
    return n.outputs['Geometry']


def union(g,geometries,label='Union exposed envelopes'):
    n=g.node('GeometryNodeMeshBoolean',label,operation='UNION',solver='EXACT')
    for geo in geometries:g.put(n,'Mesh 2',geo)
    return n.outputs['Mesh']


def close_shell(g,walls,height,bottom=0.,label='Closed exterior',cap_material=None):
    """Cap the actual subdivided wall loops, including annular courtyard holes."""
    sides=weld(g,walls,label+' vertical seams')
    if cap_material is None:
        # An unassigned cap adds a None slot to the union's material table in
        # Blender 5.2; its index remapping can shift wall/glass assignments.
        # All boundary patterns in a dedicated recipe share one palette.
        for node in g.tree.nodes:
            if node.bl_idname=='GeometryNodeObjectInfo':
                source=node.inputs['Object'].default_value
                if source and source.type=='MESH' and len(source.data.materials)==len(KEYS):
                    cap_material=source.data.materials[0];break
    neigh=g.node('GeometryNodeInputMeshEdgeNeighbors',label+' boundary edges')
    boundary=g.math('COMPARE',neigh.outputs['Face Count'],1)
    pos=g.node('GeometryNodeInputPosition',label+' cap planes')
    z=g.split(pos.outputs['Position'])[2]
    caps=[]
    for plane,reverse in ((bottom,True),(height,False)):
        onplane=g.math('LESS_THAN',g.math('ABSOLUTE',g.math('SUBTRACT',z,plane)),.0001)
        curve=g.node('GeometryNodeMeshToCurve',label+' perimeter')
        g.put(curve,'Mesh',sides);g.put(curve,'Selection',g.boolean('AND',boundary,onplane))
        fill=g.node('GeometryNodeFillCurve',label+' cap')
        g.put(fill,'Curve',curve.outputs['Curve'])
        g.put(fill,'Mode','Triangles')
        geo=fill.outputs['Mesh']
        # Fill Curve projects to local XY and emits z=0, even when the input
        # loop lies at a roof datum. Restore that datum explicitly.
        geo=transform(g,geo,g.vector(z=plane),label=label+' cap datum')
        if cap_material is not None:geo=g.material(geo,cap_material,label+' cap material')
        if reverse:
            flip=g.node('GeometryNodeFlipFaces',label+' outward bottom');g.put(flip,'Mesh',geo);geo=flip.outputs['Mesh']
        caps.append(geo)
    return weld(g,[sides,*caps],label+' watertight assembly')


def store(g,geo,name,value,data_type='INT',domain='POINT'):
    n=g.node('GeometryNodeStoreNamedAttribute',name,data_type=data_type,domain=domain)
    g.put(n,'Geometry',geo);g.put(n,'Name',name);g.put(n,'Value',value)
    return n.outputs['Geometry']


def _tile(collection,mats,name,opening,kind):
    u0,u1,z0,z1=opening
    verts=[];faces=[];indices=[]
    def quad(points,mat):
        start=len(verts);verts.extend(points);faces.append(tuple(range(start,start+4)));indices.append(mat)
    outer=[(0,0,0),(1,0,0),(1,0,1),(0,0,1)]
    if kind=='blank':
        quad(outer,0)
    else:
        rim=[(u0,0,z0),(u1,0,z0),(u1,0,z1),(u0,0,z1)]
        inner=[(x,.12,z) for x,_,z in rim]
        for k in range(4):
            l=(k+1)%4
            quad([outer[k],outer[l],rim[l],rim[k]],0)
            quad([rim[k],rim[l],inner[l],inner[k]],2)
        quad(inner,6 if kind=='door' else 5)
    return template(collection,mats,name,verts,faces,indices)


def host(g,position,role,identity,nominal_size=(1,1,1),orientation=(0,0,0)):
    n=g.node('GeometryNodeMeshLine','Semantic host '+str(identity),mode='OFFSET');g.put(n,'Count',1);g.put(n,'Start Location',position)
    geo=n.outputs['Mesh']
    for key,value in (('pcg2_host_role',role),('pcg2_host_id',identity)):
        geo=store(g,geo,key,value)
    geo=store(g,geo,'pcg2_nominal_size',nominal_size,'FLOAT_VECTOR')
    return store(g,geo,'pcg2_orientation',orientation,'FLOAT_VECTOR')


def facade(g,collection,mats,length,fh,floors,bays,origin,angle=0.,kind='window',
           door_index=None,opening=(.18,.82,.28,.85),label='Facade',
           door_opening=(.28,.72,.02,.78)):
    """Open recessed boundary tiles and matching native frames at live anchors."""
    bw=g.math('DIVIDE',length,bays,label+' bay width')
    tile=_tile(collection,mats,'PCG2_Tile_'+label,opening,kind)
    cell=deform(g,tile,x=bw,z=fh,label=label+' opening boundary')
    u0,u1,z0,z1=opening
    ww=g.math('MULTIPLY',bw,u1-u0);wh=g.math('MULTIPLY',fh,z1-z0)
    midx=g.math('MULTIPLY',bw,(u0+u1)/2);midz=g.math('MULTIPLY',fh,(z0+z1)/2)
    surface=[]
    if kind!='blank':
        framekey='wood' if g.tree.get('pcg2_id')==0 else 'trim'
        for u in (u0,u1):surface.append(box(g,mats,framekey,(.06,.09,g.math('ADD',wh,.06)),(g.math('MULTIPLY',bw,u),-.045,midz),label+' jamb'))
        for zz in (z0,z1):surface.append(box(g,mats,framekey,(g.math('ADD',ww,.06),.09,.06),(midx,-.045,g.math('MULTIPLY',fh,zz)),label+' head sill'))
        vertical=box(g,mats,framekey,(.035,.08,wh),(midx,-.04,midz),label+' mullion')
        cross=box(g,mats,framekey,(ww,.08,.04),(midx,-.04,midz),label+' transom')
        mode=g.math('GREATER_THAN',random(g,g.inp.outputs['Surface Seed'],430+g.tree.get('pcg2_id',0),0,1),.48)
        surface.append(g.switch('GEOMETRY',mode,vertical,g.join([vertical,cross]),label+' compatible glazing'))
    row=repeat(g,cell,bays,g.vector(x=bw),label=label+' bays')
    detailrow=repeat(g,g.join(surface),bays,g.vector(x=bw),label=label+' frames')
    # Door occupies a single bay of the ground-floor boundary, with no wall
    # hidden behind it. All other rows remain ordinary window rows.
    if door_index is not None:
        door=_tile(collection,mats,'PCG2_DoorTile_'+label,door_opening,'door')
        doorgeo=deform(g,door,x=bw,z=fh,label=label+' entrance boundary')
        line=g.node('GeometryNodeMeshLine',label+' ground bay anchors',mode='OFFSET')
        g.put(line,'Count',bays);g.put(line,'Offset',g.vector(x=bw))
        idx=g.node('GeometryNodeInputIndex',label+' bay identity')
        sel=g.math('NOT_EQUAL' if False else 'GREATER_THAN',g.math('ABSOLUTE',g.math('SUBTRACT',idx.outputs['Index'],door_index)),.1)
        ins=g.node('GeometryNodeInstanceOnPoints',label+' ground windows');g.put(ins,'Points',line.outputs['Mesh']);g.put(ins,'Selection',sel);g.put(ins,'Instance',cell)
        real=g.node('GeometryNodeRealizeInstances',label+' ground boundary');g.put(real,'Geometry',ins.outputs['Instances'])
        doorgeo=transform(g,doorgeo,g.vector(x=g.math('MULTIPLY',bw,door_index)))
        ground=g.join([real.outputs['Geometry'],doorgeo])
        upper=repeat(g,row,g.math('MAXIMUM',g.math('SUBTRACT',floors,1),1),g.vector(z=fh),g.vector(z=fh),label+' upper floors')
        upper=g.switch('GEOMETRY',g.math('GREATER_THAN',floors,1),None,upper)
        wall=g.join([ground,upper])
        # Prevent ordinary window frame assembly from covering the door bay.
        dins=g.node('GeometryNodeInstanceOnPoints',label+' ground window frames');g.put(dins,'Points',line.outputs['Mesh']);g.put(dins,'Selection',sel);g.put(dins,'Instance',g.join(surface))
        dreal=g.node('GeometryNodeRealizeInstances',label+' ground frames realized');g.put(dreal,'Geometry',dins.outputs['Instances'])
        upperd=repeat(g,detailrow,g.math('MAXIMUM',g.math('SUBTRACT',floors,1),1),g.vector(z=fh),g.vector(z=fh),label+' upper frames')
        upperd=g.switch('GEOMETRY',g.math('GREATER_THAN',floors,1),None,upperd)
        du0,du1,dz0,dz1=door_opening
        dcx=g.math('MULTIPLY',bw,(du0+du1)/2)
        dcz=g.math('MULTIPLY',fh,(dz0+dz1)/2)
        dww=g.math('MULTIPLY',bw,du1-du0);dwh=g.math('MULTIPLY',fh,dz1-dz0)
        doorframes=[]
        for u in (du0,du1):doorframes.append(box(g,mats,'trim',(.06,.09,g.math('ADD',dwh,.06)),(g.math('MULTIPLY',bw,u),-.045,dcz),label+' entrance jamb'))
        for zz in (dz0,dz1):doorframes.append(box(g,mats,'trim',(g.math('ADD',dww,.06),.09,.06),(dcx,-.045,g.math('MULTIPLY',fh,zz)),label+' entrance head threshold'))
        doordetail=transform(g,g.join(doorframes),g.vector(x=g.math('MULTIPLY',bw,door_index)))
        detail=g.join([dreal.outputs['Geometry'],upperd,doordetail])
    else:
        wall=repeat(g,row,floors,g.vector(z=fh),label=label+' floors')
        detail=repeat(g,detailrow,floors,g.vector(z=fh),label=label+' frame floors')
    hostcell=host(g,g.vector(x=midx,z=midz),2 if kind=='door' else 0 if kind=='blank' else 1,
                  1000+g.tree.get('pcg2_id',0),g.vector(ww,.2,wh))
    if door_index is None:
        hosts=repeat(g,repeat(g,hostcell,bays,g.vector(x=bw),label=label+' opening hosts'),floors,g.vector(z=fh),label=label+' floor hosts')
    else:
        hins=g.node('GeometryNodeInstanceOnPoints',label+' ground window hosts');g.put(hins,'Points',line.outputs['Mesh']);g.put(hins,'Selection',sel);g.put(hins,'Instance',hostcell)
        hr=g.node('GeometryNodeRealizeInstances',label+' ground hosts realized');g.put(hr,'Geometry',hins.outputs['Instances'])
        dh=host(g,g.vector(x=g.math('ADD',g.math('MULTIPLY',bw,door_index),dcx),z=dcz),2,2000+g.tree.get('pcg2_id',0),g.vector(dww,.2,dwh))
        uh=repeat(g,repeat(g,hostcell,bays,g.vector(x=bw),label=label+' upper window hosts'),g.math('MAXIMUM',g.math('SUBTRACT',floors,1),1),g.vector(z=fh),g.vector(z=fh),label+' upper host floors')
        uh=g.switch('GEOMETRY',g.math('GREATER_THAN',floors,1),None,uh)
        hosts=g.join([hr.outputs['Geometry'],dh,uh])
    rotation=g.vector(z=angle)
    origin=g.vector(*origin) if isinstance(origin,(tuple,list)) else origin
    results=[transform(g,v,origin,rotation=rotation,label=label+' facade anchor') for v in (wall,detail,hosts)]
    results[2]=store(g,results[2],'pcg2_orientation',rotation,'FLOAT_VECTOR')
    return tuple(results)


def finish(g,pid,shell,essential,surface,hosts,state=None):
    state=dict(state or {})
    if hasattr(g, '_pcg2_structure_variant'):
        state['structure_variant']=g._pcg2_structure_variant
    carrier=host(g,(0,0,0),0,pid)
    for key,value in state.items():carrier=store(g,carrier,'pcg2_'+key,value,'FLOAT')
    for key in ('Surface Seed','Structure Seed'):
        carrier=store(g,carrier,'pcg2_'+key.lower().replace(' ','_'),g.inp.outputs[key])
    shell=store(g,shell,'pcg2_role',1,domain='FACE')
    essential=store(g,essential,'pcg2_role',2,domain='FACE')
    surface=store(g,surface,'pcg2_role',3,domain='FACE')
    details=g.join([essential,surface])
    idx=g.node('GeometryNodeInputIndex','Stable assembled host identity')
    hosts=store(g,hosts,'pcg2_host_id',idx.outputs['Index'])
    pos=g.node('GeometryNodeInputPosition','Actual assembled host position')
    hosts=store(g,hosts,'pcg2_position',pos.outputs['Position'],'FLOAT_VECTOR')
    g.tree['pcg2_state_fields']=json.dumps(list(state))
    return g.finish({'Geometry':g.join([shell,details]),'Shell':shell,'Body Shell':shell,
                     'Details':details,'Essential Structure':essential,'Surface':surface,
                     'Hosts':hosts,'Resolved State':carrier})


def structure_choice(g, pid, count=3):
    """One native draw selects an entire compatible structural state."""
    choice=g.math('FLOOR', random(g,g.inp.outputs['Structure Seed'], 8100+pid, 0., float(count)-.00001),
                  label='Compatible structure variant')
    g._pcg2_structure_variant=choice
    g.tree['pcg2_structure_variant_count']=count
    g.tree['pcg2_fixed_frame_policy']='Fixed typology proportions; no independently randomized frame'
    return choice
