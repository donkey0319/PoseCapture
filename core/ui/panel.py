"""PoseCapture sidebar in the 3D Viewport."""
import bpy

from ..retargeting.mapping import SLOTS
from ..setup import dependencies


class FileSelectorPanel(bpy.types.Panel):
    bl_label = "Pose Capture"
    bl_idname = "VIEW3D_PT_pose_capture"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "PoseCapture"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.armature_selector
        target = settings.target_armature
        installed = dependencies.is_installed()
        if not installed:
            layout.operator("object.pose_capture_install")

        layout.prop(settings, "target_armature", text="Target")
        if not target or target.type != 'ARMATURE':
            return

        layout.operator("object.pose_capture_auto_retarget")
        mapped = sum(getattr(settings, slot) in target.data.bones for slot in SLOTS)
        layout.label(text=f"{mapped} / {len(SLOTS)} bones mapped")
        layout.prop(context.scene, "file_path", text="Video")
        if installed:
            layout.operator("object.pose_capture_run", icon='PLAY')


class BoneMappingPanel(bpy.types.Panel):
    bl_label = "Bone Mapping"
    bl_idname = "VIEW3D_PT_pose_capture_bones"
    bl_parent_id = FileSelectorPanel.bl_idname
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "PoseCapture"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        target = context.scene.armature_selector.target_armature
        return target is not None and target.type == 'ARMATURE'

    def draw(self, context):
        layout = self.layout
        settings = context.scene.armature_selector
        target = settings.target_armature

        column = layout.column(align=True)
        column.use_property_split = True
        column.use_property_decorate = False
        for slot in SLOTS:
            if slot in ("pelvis", "shoulder_L", "thigh_L"):
                column.separator()
            column.prop_search(settings, slot, target.data, "bones")


def register():
    bpy.utils.register_class(FileSelectorPanel)
    bpy.utils.register_class(BoneMappingPanel)


def unregister():
    bpy.utils.unregister_class(BoneMappingPanel)
    bpy.utils.unregister_class(FileSelectorPanel)
