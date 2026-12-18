"""Applies captured poses to the target armature and keyframes them."""
import math

import bpy
import numpy as np
from mathutils import Quaternion, Vector

from . import constants as mp
from .contact import ContactTracker
from .floor import Soles, lift_above_floor, settle_on_floor
from .legs import Leg, pin_feet
from .mapping import SLOTS
from .solver import PoseSolver, RigAxes, smoothstep
from .travel import TravelTracker

PARENTS_FIRST = ("pelvis", "spine_0", "spine_1", "spine_2", "neck", "head") + tuple(
    f"{part}_{side}" for side in "LR"
    for part in ("shoulder", "upperarm", "forearm", "hand", "thigh", "shin", "foot"))


class Retargeter:
    """Drives one capture: call apply() for each frame, then finish()."""

    def __init__(self, settings):
        self.armature = settings.target_armature
        if self.armature.mode == 'EDIT':
            raise RuntimeError("Leave Edit Mode on the target armature first")
        self.use_root_motion = settings.use_root_motion
        self.use_depth = settings.use_travel_depth

        bones = self.armature.pose.bones
        names = {slot: getattr(settings, slot) for slot in SLOTS}
        self.bones = {slot: bones[name] for slot, name in names.items() if name in bones}
        self.rest = {slot: bone.bone.matrix_local.to_quaternion() for slot, bone in self.bones.items()}
        self.heads = {slot: bone.bone.head_local.copy() for slot, bone in self.bones.items()}
        self.axes = RigAxes(self.heads)
        self.solver = PoseSolver(self.axes, {
            slot: rest @ Vector((0, 1, 0)) for slot, rest in self.rest.items()})
        self.travel = TravelTracker()
        self.contacts = ContactTracker()
        self.travel_frames = []
        self.posed_frames = []
        self.last_rotation = {}

    def apply(self, frame, time, image_points, world_points, aspect):
        scene = bpy.context.scene
        scene.frame_set(frame)

        self.posed_frames.append(frame)
        deltas = self.solver.solve(world_points)
        for slot in PARENTS_FIRST:
            bone = self.bones.get(slot)
            if bone is None:
                continue
            if slot in ("shoulder_L", "shoulder_R"):
                self._pose_shoulder(slot, frame, world_points)
            elif slot in deltas:
                self._rotate(slot, lambda current: deltas[slot] @ self.rest[slot], frame)

        if self.use_root_motion:
            samples = len(self.travel.samples)
            self.travel.add(time, image_points, world_points, aspect)
            if len(self.travel.samples) > samples:
                self.travel_frames.append(frame)
            self.contacts.add(frame, image_points, aspect)

        if not bpy.app.background:
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)

    def finish(self):
        """Keyframe the pelvis location for the whole clip. Returns a warning or None."""
        if not self.posed_frames or not self.use_root_motion:
            return None
        hips = self.bones.get("pelvis")
        if hips is None or (hips.bone.use_connect and hips.parent):
            return "Root motion skipped: map Pelvis to a bone that can move freely"

        frames = np.arange(self.posed_frames[0], self.posed_frames[-1] + 1)
        offsets, warning = self._travel_offsets(frames)
        feet = [self.bones[slot] for slot in ("foot_L", "foot_R") if slot in self.bones]
        if feet:
            offsets, floor_warning = self._stand_on_floor(frames, offsets, feet)
            warning = warning or floor_warning
        else:
            warning = warning or "Floor skipped: map the foot bones"

        to_local = self.rest["pelvis"].inverted() if hips.bone.use_local_location else Quaternion()
        for frame, offset in zip(frames, offsets):
            hips.location = to_local @ Vector(offset)
            hips.keyframe_insert(data_path="location", frame=int(frame))
        bpy.context.scene.frame_set(int(frames[-1]))
        return warning

    def _travel_offsets(self, frames):
        still = np.zeros((len(frames), 3))
        if not self.travel_frames:
            return still, None
        offsets = self.travel.offsets(self._rest_leg(), self._rest_torso(), self.use_depth)
        if offsets is None:
            return still, "Travel skipped: map the leg bones so the rig can be measured"
        offsets = np.array([self.axes.from_camera(*offset) for offset in offsets])
        return np.column_stack([np.interp(frames, self.travel_frames, axis) for axis in offsets.T]), None

    def _stand_on_floor(self, frames, offsets, feet):
        """Fit the clip to the floor. Returns new pelvis offsets and a warning or None."""
        leg_length = self._rest_leg() or self.heads["pelvis"].dot(self.axes.up)
        soles = Soles(self.armature, feet, self.axes, leg_length)
        legs = self._legs(soles)
        heights = self._sample_poses(frames, soles, legs) + offsets @ np.array(self.axes.up)

        render = bpy.context.scene.render
        times = frames * render.fps_base / render.fps
        settling = settle_on_floor(times, heights, leg_length)
        if not legs or len(frames) < 2 or not self.travel_frames:
            rise = settling + lift_above_floor(times, heights + settling)
            warning = "Feet not pinned: map both thighs, shins and feet" if not legs else None
            return offsets + np.outer(rise, self.axes.up), warning

        resting = self.contacts.resting(frames, times, self.travel.metres_per_width(times))
        offsets, rotations = pin_feet(
            legs, self.axes, soles.floor, times, offsets + np.outer(settling, self.axes.up), resting)
        for side, leg_rotations in zip(legs, rotations):
            self._key_leg(side, frames, leg_rotations)
        return offsets, None

    def _legs(self, soles):
        legs = {}
        for side in "LR":
            bones = [self.bones.get(f"{part}_{side}") for part in ("thigh", "shin", "foot")]
            if not all(bones) or not Leg.is_supported(bones):
                return {}
            legs[side] = Leg(bones, soles.points[soles.feet.index(bones[2])])
        return legs

    def _key_leg(self, side, frames, rotations):
        slots = [f"{part}_{side}" for part in ("thigh", "shin", "foot")]
        for slot in slots:
            self.last_rotation.pop(slot, None)
        for frame, frame_rotations in zip(frames, rotations):
            for slot, rotation in zip(slots, frame_rotations):
                self._keep_interpolation_short(slot, rotation)
                self.bones[slot].rotation_quaternion = rotation
                self.bones[slot].keyframe_insert(data_path="rotation_quaternion", frame=int(frame))

    def _sample_poses(self, frames, soles, legs):
        """Record the legs and the height of the lowest sole, as if the pelvis had not moved."""
        hips = self.bones["pelvis"]
        heights = []
        for frame in frames:
            bpy.context.scene.frame_set(int(frame))
            origin = hips.head - self.heads["pelvis"]
            heights.append(soles.lowest() - origin.dot(self.axes.up) - soles.floor)
            for leg in legs.values():
                leg.sample(origin)
        return np.array(heights)

    def _rotate(self, slot, get_orientation, frame):
        bone = self.bones[slot]
        bone.rotation_quaternion = (1, 0, 0, 0)
        bpy.context.view_layer.update()
        current = bone.matrix.to_quaternion()
        rotation = current.inverted() @ get_orientation(current)
        self._keep_interpolation_short(slot, rotation)
        bone.rotation_quaternion = rotation
        bone.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    def _keep_interpolation_short(self, slot, rotation):
        last = self.last_rotation.get(slot)
        if last and rotation.dot(last) < 0:
            rotation.negate()
        self.last_rotation[slot] = rotation

    def _pose_shoulder(self, slot, frame, points):
        side = slot[-1]
        shoulder = getattr(mp, f"SHOULDER_{side}")
        if points[shoulder][3] <= mp.MIN_VISIBILITY:
            return
        arm = Vector(points[getattr(mp, f"ELBOW_{side}")][:3]) - Vector(points[shoulder][:3])
        if arm.length < 1e-6:
            return
        height = -arm.normalized().y
        if height > 0:
            degrees = 45 * smoothstep(0, 1, height)
        else:
            degrees = -30 * smoothstep(0, 0.2, -height)
        tilt = Quaternion(self.axes.left, math.radians(degrees))
        self._rotate(slot, lambda current: tilt @ current, frame)

    def _rest_leg(self):
        for side in "LR":
            joints = [self.heads.get(f"{part}_{side}") for part in ("thigh", "shin", "foot")]
            if all(joints):
                return (joints[1] - joints[0]).length + (joints[2] - joints[1]).length
        return None

    def _rest_torso(self):
        joints = [self.heads.get(slot) for slot in ("upperarm_L", "upperarm_R", "thigh_L", "thigh_R")]
        if not all(joints):
            return None
        return ((joints[0] + joints[1]) - (joints[2] + joints[3])).length / 2
