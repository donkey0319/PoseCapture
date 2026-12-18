"""PoseCapture sidebar in the 3D Viewport: one panel sets up the rig, the other runs the capture."""
import bpy

from ..retargeting.mapping import SLOTS
from ..setup import dependencies


def has_armature(settings):
    target = settings.target_armature
    return target is not None and target.type == 'ARMATURE'


class RigSettingsPanel(bpy.types.Panel):
    """Target armature and how its bones are mapped."""
    bl_label = "Rig Settings"
    bl_idname = "VIEW3D_PT_pose_capture_rig"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "PoseCapture"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        settings = context.scene.armature_selector
        layout.prop(settings, "target_armature", text="Target")
        if not has_armature(settings):
            return

        bones = settings.target_armature.data.bones
        layout.operator("object.pose_capture_auto_retarget")
        mapped = sum(getattr(settings, slot) in bones for slot in SLOTS)
        layout.label(text=f"{mapped} / {len(SLOTS)} bones mapped")
        draw_bone_mapping(layout, settings)


class MocapPanel(bpy.types.Panel):
    """Video, motion settings and the button that runs the capture."""
    bl_label = "Mocap"
    bl_idname = "VIEW3D_PT_pose_capture_mocap"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "PoseCapture"
    bl_order = 1

    def draw(self, context):
        layout = self.layout
        settings = context.scene.armature_selector
        installed = dependencies.is_installed()
        if not installed:
            layout.operator("object.pose_capture_install")
        if not has_armature(settings):
            layout.label(text="Choose a target in Rig Settings", icon='INFO')
            return

        layout.prop(context.scene, "file_path", text="Video")
        layout.prop(settings, "use_root_motion")
        depth = layout.row()
        depth.enabled = settings.use_root_motion
        depth.prop(settings, "use_travel_depth")
        layout.prop(settings, "use_smoothing")
        cutoff = layout.row()
        cutoff.enabled = settings.use_smoothing
        cutoff.prop(settings, "smoothing_cutoff", slider=True)
        if installed:
            layout.operator("object.pose_capture_run", icon='PLAY')


def draw_bone_mapping(layout, settings):
    """Collapsible list for reviewing and editing the bone assigned to each slot."""
    header, body = layout.panel("pose_capture_bone_mapping", default_closed=True)
    header.label(text="Bone Mapping")
    if body is None:
        return

    column = body.column(align=True)
    column.use_property_split = True
    column.use_property_decorate = False
    for slot in SLOTS:
        if slot in ("pelvis", "shoulder_L", "thigh_L"):
            column.separator()
        column.prop_search(settings, slot, settings.target_armature.data, "bones")


def register():
    bpy.utils.register_class(RigSettingsPanel)
    bpy.utils.register_class(MocapPanel)


def unregister():
    bpy.utils.unregister_class(MocapPanel)
    bpy.utils.unregister_class(RigSettingsPanel)
