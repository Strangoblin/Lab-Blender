"""Render AB study boards to a new or empty directory. Never save the scene."""
from mathutils import Matrix,Vector
from pathlib import Path
import bpy,sys,math
d=Path(sys.argv[-1]).resolve()
d.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
cam=s.camera
def render(name):
    path=d/('ToonHair-'+name+'.png')
    assert not path.exists(),path
    s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
render('AB')
def elements():
    for o in s.objects:
        if o.type in ('MESH','CURVES') and not o.hide_render and ' | ' in o.name and ' · ' in o.name:
            style,tag=o.name.split(' | ')[0].split(' · ')
            yield o,style,tag
saved={o:o.matrix_world.copy() for o,_,_ in elements()}
def place(angle,zoom=1,heads=False):
    for o,style,tag in elements():
        x={'REF':-.552,'A':0,'B':.552}[tag]
        z=.385 if style=='Pelica' else -.166
        off=0 if heads else (.123 if style=='Chen' else .012)*math.sin(float(angle))
        o.matrix_world=(Matrix.Translation((x+off,0,z)) @ Matrix.Rotation(angle,4,'Z') @ Matrix.Scale(zoom,4) @ Matrix.Translation((-x,0,-z)) @ saved[o])
place(math.pi)
render('AB-Rear')
place(math.pi/2,.985)
render('AB-Side')
if s.get('curves_only'):
    # The remaining layouts need the private three-column scene.
    sys.exit(0)
# Reframe head details without rescaling the reference relative to A and B.
for o,style,tag in list(elements()):
    x={'REF':-.552,'A':0,'B':.552}[tag]
    z=.385 if style=='Pelica' else -.166
    dest=.247 if style=='Pelica' else -.235
    o.matrix_world=Matrix.Translation((x,0,dest)) @ Matrix.Rotation(-.30,4,'Z') @ Matrix.Scale(1.42,4) @ Matrix.Translation((-x,0,-z)) @ saved[o]
    # Move the lower portions of long hair outside the comparison by a temporary
    # mesh copy. Leave source objects intact for all other views.
    g=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
    me=g.mesh.copy()
    import bmesh
    b=bmesh.new();b.from_mesh(me)
    bmesh.ops.delete(b,geom=[v for v in b.verts if (o.matrix_world@v.co).z<dest-.176],context='VERTS')
    b.to_mesh(me);b.free()
    temp=bpy.data.objects.new('Detail',me);s.collection.objects.link(temp)
    temp.matrix_world=o.matrix_world
    o.hide_render=True
for ob in bpy.data.collections['05 | 对照标记'].objects:
    ob.location.z=.49 if ob.location.z>0.25 else .008
s.render.resolution_y=922
cam.location.z=.032
render('AB-Detail')
for ob in s.objects:
    if ob.name.startswith('Detail'):ob.hide_render=True
for o,transform in saved.items():
    o.matrix_world=transform
    o.hide_render=True
for ob in bpy.data.collections['05 | 对照标记'].objects:
    ob.location.z=.575 if ob.location.z>.25 else .024
    style=ob.data.body.split()[0]
    ob.data.body=style+'     /     '+['01   MASS','02   LAYERS','03   WISPS'][round(ob.location.x/.552)+1]
cam.location.z=-.094
s.render.resolution_y=1260
for style in ['Pelica','Chen']:
    ctrl=bpy.data.objects.get(style+' · B | 流向编辑') or bpy.data.objects[style+' · B | 前刘海']
    for k in [1,2,3]:
        ctrl['显示层级']=k;ctrl.update_tag();bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        for o,transform in saved.items():
            if not o.name.startswith(style+' · B | '):continue
            g=o.evaluated_get(dg).evaluated_geometry()
            if not g.mesh:continue
            tmp=bpy.data.objects.new('Layer',g.mesh.copy())
            s.collection.objects.link(tmp)
            tmp.matrix_world=Matrix.Translation(((k-3)*.552,0,0)) @ transform
render('AB-Layers')


# Extra plate for the compact build. Take snapshots of B only, without baking into the file.
if 'Chen · B | 双马尾' in bpy.data.objects:
    for o in s.objects:
        if o.name.startswith('Layer'):o.hide_render=True
    def swatch(label,rgb):
        m=bpy.data.materials.new(label)
        m.diffuse_color=(*rgb,1)
        return m
    fringe=swatch('Fringe',(.98,.39,.16))
    locks=swatch('Locks',(.085,.58,.62))
    static=swatch('Original',(.53,.58,.74))
    for ob in bpy.data.collections['05 | 对照标记'].objects:
        i=round(ob.location.x/.552)+1
        ob.data.body=ob.data.body.split()[0]+'    /    '+['FRINGE','LONG LOCKS','SOURCE MESH'][i]
        ob.data.materials[0]=[fringe,locks,static][i]
    dg=bpy.context.evaluated_depsgraph_get()
    for o,transform in saved.items():
        if ' · B | ' not in o.name:continue
        pel=o.name.startswith('Pelica')
        z=.385 if pel else -.166
        geo=o.evaluated_get(dg).evaluated_geometry()
        data=geo.mesh.copy()
        if '脸模' not in o.name:
            data.materials.clear()
            data.materials.append(static if o.type=='MESH' else fringe if '前刘海' in o.name else locks)
        for i,angle in enumerate([-.24,1.51,math.pi]):
            x=(i-1)*.552+(.012 if pel else .13)*math.sin(angle)
            tmp=bpy.data.objects.new('Part',data)
            s.collection.objects.link(tmp)
            tmp.matrix_world=Matrix.Translation((x,0,z)) @ Matrix.Rotation(angle,4,'Z') @ Matrix.Translation((-.552,0,-z)) @ transform
    render('AB-Regions')
