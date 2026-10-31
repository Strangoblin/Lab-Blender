import bpy,json
recipes=json.loads(bpy.data.texts['PGR_Registry.json'].as_string())['recipes']
for key,recipe in recipes.items():
    axes={int(a['id']):a for a in recipe['axes']}
    lengths=[float(axes[i]['growth']['length'])*float(axes[i]['growth'].get('leader_until_u',1.)) for i in recipe['growth']['leader_axes']]
    print('__CAPACITY__ '+json.dumps({'key':key,'leader_total':sum(lengths),'root_cut_u':axes[0]['growth']['leader_until_u'],'root_cut_phase':lengths[0]/sum(lengths),'root_length':axes[0]['growth']['length']}))
