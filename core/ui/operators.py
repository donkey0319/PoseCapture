"""The actions behind the panel's buttons."""
import os

import bpy

from ..setup import dependencies
from ..retargeting.mapping import SLOTS, map_bones
from ..capture.video import read_video_and_set_pose


class RunCapture(bpy.types.Operator):
    """Apply motion from the selected MP4 to the target armature"""
    bl_idname = "object.pose_capture_run"
    bl_label = "Run Capture"

    @classmethod
    def poll(cls, context):
        settings = context.scene.armature_selector
        target = settings.target_armature
        return bool(context.scene.file_path and target and target.type == 'ARMATURE'
                    and any(getattr(settings, slot) in target.data.bones for slot in SLOTS)
                    and dependencies.is_installed())

    def execute(self, context):
        path = bpy.path.abspath(context.scene.file_path)
        if not path.lower().endswith(".mp4") or not os.path.isfile(path):
            self.report({'ERROR'}, "Choose an existing MP4 video")
            return {'CANCELLED'}
        try:
            warning = read_video_and_set_pose(path, context.scene.armature_selector)
        except RuntimeError as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        if warning:
            self.report({'WARNING'}, warning)
        return {'FINISHED'}


class InstallDependencies(bpy.types.Operator):
    """Download MediaPipe, OpenCV and the pose model (Blender freezes until it is done)"""
    bl_idname = "object.pose_capture_install"
    bl_label = "Install Dependencies"

    def execute(self, context):
        try:
            dependencies.install()
        except Exception as e:
            self.report({'ERROR'}, "Installation failed, see the terminal for details: " + str(e))
            return {'CANCELLED'}
        self.report({'INFO'}, "Pose Capture dependencies installed")
        return {'FINISHED'}


class AutoRetarget(bpy.types.Operator):
    """Fill missing bone slots by name, keeping valid manual assignments"""
    bl_idname = "object.pose_capture_auto_retarget"
    bl_label = "Auto Retarget"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        target = context.scene.armature_selector.target_armature
        return target is not None and target.type == 'ARMATURE'

    def execute(self, context):
        settings = context.scene.armature_selector
        map_bones(settings)
        missing = sum(not getattr(settings, slot) for slot in SLOTS)
        if missing:
            self.report({'WARNING'}, f"Review {missing} unassigned bone slots")
        else:
            self.report({'INFO'}, "All bones mapped")
        return {'FINISHED'}


classes = (RunCapture, InstallDependencies, AutoRetarget)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
