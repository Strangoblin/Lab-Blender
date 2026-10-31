"""Stable complete-recipe registry and classification-only native GN routing.

Classification chooses a compatible recipe, never mixes pieces between styles.
Existing engines and their host contracts remain intact. No runtime Python.
"""
import hashlib
import json
from pathlib import Path
import sys

import bpy

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
PACKAGE = ROOT/'Data/261006-PCG'
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pcg_batch2_core_v2 import Graph
from validate_building_pcg import interface_sockets, modifier_value, set_modifier_value

MASTER = 'PCG_Building_Typologies'
TYPE_NAMES = ('民房 / House', '公寓 / Apartment', '高楼 / Tower')
STYLE_NAMES = ('英伦 / British', '东亚 / East Asian')
OUTPUTS = ('Geometry','Shell','Details','Body Shell','Essential Structure','Surface','Hosts','Resolved State')
COMMON_INPUTS = [('Typology','Int',0,0,32,'Explicit recipe index within the selected type/style; clamped to the available range.'),
                 ('Width','Float',15.,1.,180.,'Main domain width in metres, not the complete eave/wing bounding box.'),
                 ('Depth','Float',9.,1.,160.,'Main domain depth in metres; each complete recipe applies its legal limits.'),
                 ('Floors','Int',2,1,160),('Floor Height','Float',3.2,2.,8.),
                 ('Roof Height','Float',2.,.1,6.),('Units','Int',3,1,12),
                 ('Surface Seed','Int',7,0,100000),('Structure Seed','Int',7,0,100000)]
INPUT_NAMES = ('Building Type','Style')+tuple(s[0] for s in COMMON_INPUTS)
# Stable identities: adding a future recipe must append a new id and a new
# local typology index. Existing indices and recipes must not be reassigned.
ROWS = ((0,0,0,1,0,'Victorian Terrace'),(0,0,1,1,1,'Cotswold Cottage'),
        (0,0,2,2,3,'British Semi Detached'),(0,1,0,1,2,'Kyoto Machiya'),
        (0,1,1,1,3,'Japanese Suburban'),(0,1,2,2,0,'Japanese L Court House'),
        (1,0,0,2,1,'British Courtyard Apartment'),(1,1,0,2,4,'Japanese L Gallery Apartment'),
        (2,0,0,1,4,'British Concrete Slab'),(2,0,1,2,5,'British Modernist Slab'),
        (2,1,0,1,5,'East Asian Curtain Tower'),(2,1,1,2,2,'East Asian Podium Tower'))
RECIPES = [dict(id=i,type=t,style=s,typology=v,batch=b,source_id=p,label=label,
                type_label=TYPE_NAMES[t],style_label=STYLE_NAMES[s],
                host_schema='pcg' if b==1 else 'pcg2')
           for i,(t,s,v,b,p,label) in enumerate(ROWS)]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def values(mod):return {n:modifier_value(mod,s) for n,s in interface_sockets(mod.node_group).items()}
def setparams(obj,mod,params):
    for n,v in params.items():set_modifier_value(mod,interface_sockets(mod.node_group)[n],v)
    obj.update_tag();bpy.context.view_layer.update()


def engine_for(recipe):
    return bpy.data.node_groups['PCG_Building_TwoLayers' if recipe['batch']==1 else 'PCG_Building_Batch2']


def source_params(recipe,params):
    result={k:params[k] for k in ('Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')}
    if recipe['batch']==1:result.update(Width=params['Width'],Depth=params['Depth'])
    else:result.update({'Footprint Width':params['Width'],'Footprint Depth':params['Depth']})
    result['Building Type']=recipe['source_id']
    return result


def public_params(recipe,params):
    result={k:params[k] for k in ('Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')}
    result.update({'Building Type':TYPE_NAMES[recipe['type']],'Style':STYLE_NAMES[recipe['style']],
                   'Typology':recipe['typology'],'Width':params.get('Width',params.get('Footprint Width')),
                   'Depth':params.get('Depth',params.get('Footprint Depth'))})
    return result


def metadata(g,state,recipe,resolved):
    fields={'type':recipe['type'],'style':recipe['style'],'requested_typology':g.inp.outputs['Typology'],
            'typology':resolved,'recipe_id':recipe['id'],'valid':1,
            'fallback':g.math('GREATER_THAN',g.math('ABSOLUTE',g.math('SUBTRACT',g.inp.outputs['Typology'],resolved)),.01)}
    for name,value in fields.items():
        n=g.node('GeometryNodeStoreNamedAttribute','Classification '+name,data_type='INT',domain='POINT')
        g.put(n,'Geometry',state);g.put(n,'Name','pcg_catalog_'+name);g.put(n,'Value',value);state=n.outputs['Geometry']
    return state


def family_graph(t,s,recipes):
    family=[r for r in recipes if r['type']==t and r['style']==s]
    assert [r['typology'] for r in family]==list(range(len(family)))
    g=Graph(f'PCG_Catalog_{t}_{s}',COMMON_INPUTS,[(o,'Geometry') for o in OUTPUTS])
    resolved=g.math('MINIMUM',g.math('MAXIMUM',g.inp.outputs['Typology'],0),len(family)-1,'Available typology index')
    result={o:None for o in OUTPUTS}
    for r in family:
        node=g.node('GeometryNodeGroup',str(r['typology'])+' / '+r['label'],node_tree=engine_for(r))
        for key,value in source_params(r,{k:g.inp.outputs[k] for k in ('Width','Depth','Floors','Floor Height','Roof Height','Units','Surface Seed','Structure Seed')}).items():g.put(node,key,value)
        selected=g.math('COMPARE',resolved,r['typology'],'Complete recipe '+str(r['id']))
        for out in OUTPUTS:
            geo=node.outputs[out]
            if out=='Resolved State':geo=metadata(g,geo,r,resolved)
            result[out]=g.switch('GEOMETRY',selected,result[out],geo,out+' / '+r['label'])
    tree=g.finish(result);tree['pcg_catalog_family']=json.dumps([t,s]);tree['pcg_catalog_recipes']=json.dumps(family,ensure_ascii=False)
    return tree


def menu(g,name,names):
    n=g.node('GeometryNodeMenuSwitch',name+' choices',data_type='INT')
    n.enum_definition.enum_items.clear()
    for label in names:n.enum_definition.enum_items.new(label)
    g.put(n,'Menu',g.inp.outputs[name])
    for i,label in enumerate(names):g.put(n,label,i)
    interface_sockets(g.tree)[name].default_value=names[0]
    return n.outputs[0]


def build_master(recipes):
    families={(t,s):family_graph(t,s,recipes) for t in range(3) for s in range(2)}
    g=Graph(MASTER,[('Building Type','Menu'),('Style','Menu')]+COMMON_INPUTS,[(o,'Geometry') for o in OUTPUTS])
    category=menu(g,'Building Type',TYPE_NAMES);style=menu(g,'Style',STYLE_NAMES)
    result={o:None for o in OUTPUTS}
    for t in range(3):
        styled={o:None for o in OUTPUTS}
        frame=g.node('NodeFrame',TYPE_NAMES[t]);frame.label=TYPE_NAMES[t]
        for s in range(2):
            n=g.node('GeometryNodeGroup',STYLE_NAMES[s],node_tree=families[t,s]);n.parent=frame
            for name,*_ in COMMON_INPUTS:g.put(n,name,g.inp.outputs[name])
            selected=g.math('COMPARE',style,s,'Style '+str(s))
            for out in OUTPUTS:styled[out]=g.switch('GEOMETRY',selected,styled[out],n.outputs[out],out+' style '+str(s))
        selected=g.math('COMPARE',category,t,'Building category '+str(t))
        for out in OUTPUTS:result[out]=g.switch('GEOMETRY',selected,result[out],styled[out],out+' category '+str(t))
    tree=g.finish(result);tree.is_modifier=True
    panels={key:tree.interface.new_panel(name=key) for key in ('Classification','Dimensions','Random Seeds')}
    for sock in interface_sockets(tree).values():
        sock.force_non_field=True
        panel='Classification' if sock.name in ('Building Type','Style','Typology') else 'Random Seeds' if sock.name.endswith('Seed') else 'Dimensions'
        tree.interface.move_to_parent(sock,panels[panel],100)
    tree['pcg_catalog_registry_json']=json.dumps(recipes,ensure_ascii=False)
    tree['pcg_catalog_policy']='Type -> style -> explicit complete typology. Two seeds. Preserve source engines and host schemas. Typology clamped within family; classification state reports requested and resolved selection.'
    return tree
