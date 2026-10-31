"""Read the live PCG interface and its modifier users; never save or mutate."""
import json
from blender_runtime import PROJECT_ROOT, mcp_request

CODE = '''
import bpy
import sys
sys.path.insert(0, __SCRIPT_DIRECTORY__)
from validate_building_pcg import modifier_value
tree = bpy.data.node_groups['PCG_Building_Frames']
inputs = [s for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT']
users = []
for obj in bpy.data.objects:
    for mod in obj.modifiers:
        if mod.type == 'NODES' and mod.node_group == tree:
            users.append({'object': obj.name, 'scenes': [s.name for s in obj.users_scene],
                          'modifier': mod.name,
                          'inputs': {s.name: modifier_value(mod, s) for s in inputs},
                          'object_animation': obj.animation_data is not None})
result = {'filepath': bpy.data.filepath, 'is_dirty': bpy.data.is_dirty,
          'scene': bpy.context.scene.name, 'version': bpy.app.version_string,
          'inputs': [{'name': s.name, 'id': s.identifier, 'type': s.socket_type} for s in inputs],
          'group_node_users': [{'tree': t.name, 'node': n.name} for t in bpy.data.node_groups
                               for n in t.nodes if n.type == 'GROUP' and n.node_tree == tree],
          'users': users}
'''

if __name__ == '__main__':
    code = CODE.replace('__SCRIPT_DIRECTORY__', repr(str(PROJECT_ROOT / '.agents/agents/blender-agent/scripts')))
    response = mcp_request(code, timeout=30)
    print(json.dumps(response, ensure_ascii=False))
