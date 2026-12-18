"""Settings stored in the scene: the armature and its bone mapping."""
import bpy
from ..retargeting.mapping import map_bones


class ArmatureSelector(bpy.types.PropertyGroup):
    target_armature: bpy.props.PointerProperty(
        name="Target Armature",
        type=bpy.types.Object,
        update=lambda self, context: map_bones(self, preserve=False),
        poll=lambda self, obj: obj.type == 'ARMATURE'
    )
    shoulder_R: bpy.props.StringProperty(name="Shoulder R")
    shoulder_L: bpy.props.StringProperty(name="Shoulder L")
    upperarm_R: bpy.props.StringProperty(name="Upperarm R")
    upperarm_L: bpy.props.StringProperty(name="Upperarm L")
    forearm_R: bpy.props.StringProperty(name="Forearm R")
    forearm_L: bpy.props.StringProperty(name="Forearm L")
    hand_R: bpy.props.StringProperty(name="Hand R")
    hand_L: bpy.props.StringProperty(name="Hand L")
    thigh_R: bpy.props.StringProperty(name="Thigh R")
    thigh_L: bpy.props.StringProperty(name="Thigh L")
    shin_R: bpy.props.StringProperty(name="Shin R")
    shin_L: bpy.props.StringProperty(name="Shin L")
    foot_R: bpy.props.StringProperty(name="Foot R")
    foot_L: bpy.props.StringProperty(name="Foot L")
    
    pelvis: bpy.props.StringProperty(name="Pelvis")
    spine_0: bpy.props.StringProperty(name="Spine 0")
    spine_1: bpy.props.StringProperty(name="Spine 1")
    spine_2: bpy.props.StringProperty(name="Spine 2")
    
    neck: bpy.props.StringProperty(name="Neck")
    head: bpy.props.StringProperty(name="Head")


def register():
    bpy.utils.register_class(ArmatureSelector)
    bpy.types.Scene.armature_selector = bpy.props.PointerProperty(type=ArmatureSelector)
    bpy.types.Scene.file_path = bpy.props.StringProperty(
        name="File Path",
        subtype='FILE_PATH'
    )


def unregister():
    del bpy.types.Scene.file_path
    del bpy.types.Scene.armature_selector
    bpy.utils.unregister_class(ArmatureSelector)
