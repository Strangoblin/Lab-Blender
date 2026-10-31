"""Optional scene tools; also embedded into the delivered blend as runnable Text.

Registration is explicit. Loading a blend never enables Python auto-execution.
"""
import bpy

try:
    from . import curve_io
except ImportError:
    import pcgu_curve_io as curve_io


def surface_modifier(obj):
    if obj is None:
        return None
    for modifier in obj.modifiers:
        if modifier.type == 'NODES' and modifier.node_group and any(
            s.item_type == 'SOCKET' and s.in_out == 'INPUT' and s.name == 'Curve'
            for s in modifier.node_group.interface.items_tree
        ):
            return modifier
    return None


def source_object(host):
    modifier = surface_modifier(host)
    if modifier:
        port = next(s for s in modifier.node_group.interface.items_tree
                    if s.item_type == 'SOCKET' and s.in_out == 'INPUT' and s.name == 'Curve')
        return curve_io._get_input(modifier, port)
    return None


def target(context, remember=False):
    active = context.active_object
    if surface_modifier(active):
        if remember:
            context.scene.pcgu_surface_target = active
        return active
    return context.scene.pcgu_surface_target


class PCGU_OT_export(bpy.types.Operator):
    bl_idname = 'pcgu.export_editable'
    bl_label = 'Export and Use Editable Curve'
    bl_description = 'Freeze the current base curves, create an independent copy, and use it'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        host = target(context, remember=True)
        source = source_object(host)
        if source is None:
            self.report({'ERROR'}, 'Select a PCG surface or set Surface Target')
            return {'CANCELLED'}
        try:
            copied = curve_io.export_editable(source, collection=context.collection)
            curve_io.set_surface_source(host, copied)
            for obj in context.selected_objects:
                obj.select_set(False)
            copied.hide_set(False)
            copied.select_set(True)
            context.view_layer.objects.active = copied
            self.report({'INFO'}, 'Editable copy created; Tab to edit, Alt+S adjusts Radius multiplier')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class PCGU_OT_use(bpy.types.Operator):
    bl_idname = 'pcgu.use_curve'
    bl_label = 'Use Active Curve'
    bl_description = 'Use the selected native Curve as the surface source'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        source = context.active_object
        host = context.scene.pcgu_surface_target
        if source is None or source.type != 'CURVE' or surface_modifier(host) is None:
            self.report({'ERROR'}, 'Select a Curve and set a valid Surface Target')
            return {'CANCELLED'}
        try:
            curve_io.set_surface_source(host, source)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class PCGU_OT_apply_curve(bpy.types.Operator):
    bl_idname = 'pcgu.apply_curve'
    bl_label = 'Apply as Editable Curve'
    bl_description = ('Bake the generator into this Curve, preserving Radius and surface references; '
                      'keep an independent live backup')
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        active = context.active_object
        host = target(context, remember=True)
        source = active if active and active.type == 'CURVE' else source_object(host)
        if source is None:
            self.report({'ERROR'}, 'Select a program Curve or its surface')
            return {'CANCELLED'}
        try:
            curve_io.freeze_curve_in_place(source)
            for obj in context.selected_objects:
                obj.select_set(False)
            source.hide_set(False)
            source.select_set(True)
            context.view_layer.objects.active = source
            self.report({'INFO'}, 'Applied as native Curve; Radius kept. Tab edits points; Restore uses the live backup')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class PCGU_OT_restore(bpy.types.Operator):
    bl_idname = 'pcgu.restore_program'
    bl_label = 'Restore Program Curve'
    bl_description = 'Restore the original source and keep all edited copies'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        host = target(context, remember=True)
        if surface_modifier(host) is None:
            self.report({'ERROR'}, 'Set a valid Surface Target')
            return {'CANCELLED'}
        try:
            curve_io.restore_source(host)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class PCGU_PT_tools(bpy.types.Panel):
    bl_label = 'PCG Curve Workflow'
    bl_idname = 'PCGU_PT_tools'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'PCG Curves'

    def draw(self, context):
        layout = self.layout
        host = target(context)
        layout.prop(context.scene, 'pcgu_surface_target', text='Surface Target')
        source = source_object(host)
        layout.label(text='Source: ' + (source.name if source else '(none)'))
        layout.operator('pcgu.apply_curve', icon='CHECKMARK')
        layout.operator('pcgu.export_editable', icon='DUPLICATE')
        layout.operator('pcgu.use_curve', icon='CURVE_DATA')
        layout.operator('pcgu.restore_program', icon='LOOP_BACK')
        layout.separator()
        layout.label(text='Tab: edit any spline; Alt+S: Radius')
        layout.label(text='Length changes base thickness')


CLASSES = (PCGU_OT_export, PCGU_OT_use, PCGU_OT_apply_curve, PCGU_OT_restore, PCGU_PT_tools)
_REGISTRY_KEY = 'pcgu.registered_tool_classes'


def register():
    # Re-running the embedded Text creates new Python classes. Retain the old
    # actual class objects, whose RNA names can differ from __name__.
    previous = bpy.app.driver_namespace.get(_REGISTRY_KEY, ())
    for cls in reversed(previous):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    for cls in reversed(CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not hasattr(bpy.types.Scene, 'pcgu_surface_target'):
        bpy.types.Scene.pcgu_surface_target = bpy.props.PointerProperty(
            name='Surface Target', type=bpy.types.Object)
    bpy.app.driver_namespace[_REGISTRY_KEY] = CLASSES


def unregister():
    for cls in reversed(bpy.app.driver_namespace.pop(_REGISTRY_KEY, CLASSES)):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    if hasattr(bpy.types.Scene, 'pcgu_surface_target'):
        del bpy.types.Scene.pcgu_surface_target


if __name__ == '__main__':
    register()
