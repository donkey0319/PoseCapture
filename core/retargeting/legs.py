"""Pins resting feet to the floor and solves the legs to reach them.

The hips follow the video and absorb slow drift, and leg IK absorbs the rest.
Positions are in armature space and rotations are deltas, as in solver.py.
"""
import math

import numpy as np
from mathutils import Quaternion, Vector

from .floor import lift_above_floor, runs
from .solver import perpendicular_part, smoothstep, swing
from .travel import smooth

HIP_DRIFT_SMOOTHING_SECONDS = 0.2
RELEASE_SECONDS = 0.25
RAISED_FOOT_IN_LEGS = 0.15
COMFORTABLE_REACH = 0.998
FULL_REACH = 0.9998
MAX_HIP_DROP_IN_LEGS = 0.1
STRAIGHT_KNEE_SINE = 0.2


class Leg:
    """One leg's rest shape, plus its captured pose on every frame."""

    def __init__(self, bones, sole_points):
        self.bones = bones
        heads = [bone.bone.head_local for bone in bones]
        self.thigh_rest = heads[1] - heads[0]
        self.shin_rest = heads[2] - heads[1]
        self.length = self.thigh_rest.length + self.shin_rest.length
        self.rest = [bone.bone.matrix_local.to_quaternion() for bone in bones]
        self.sole = [bones[2].bone.matrix_local @ point - heads[2] for point in sole_points]
        self.hips, self.parents, self.thighs, self.shins, self.feet = [], [], [], [], []

    @staticmethod
    def is_supported(bones):
        thigh, shin, foot = bones
        return (thigh in shin.parent_recursive and shin in foot.parent_recursive
                and all(bone.bone.use_inherit_rotation for bone in bones))

    def sample(self, origin):
        """Record the pose on the current frame, relative to the pelvis head."""
        self.hips.append(self.bones[0].head - origin)
        parent = self.bones[0].parent
        self.parents.append(self._delta(parent) if parent else Quaternion())
        for bone, deltas in zip(self.bones, (self.thighs, self.shins, self.feet)):
            deltas.append(self._delta(bone))

    @staticmethod
    def _delta(bone):
        return bone.matrix.to_quaternion() @ bone.bone.matrix_local.to_quaternion().inverted()

    def ankles(self):
        return np.array([hip + thigh @ self.thigh_rest + shin @ self.shin_rest
                         for hip, thigh, shin in zip(self.hips, self.thighs, self.shins)])

    def reach(self, i, hip, ankle, hinge):
        """Thigh and shin deltas that put the ankle in place, keeping the knee's side."""
        thigh, shin = self.thighs[i], self.shins[i]
        upper, lower = thigh @ self.thigh_rest, shin @ self.shin_rest
        a, b = upper.length, lower.length
        target = ankle - hip
        distance = min(max(target.length, abs(a - b) * 1.001, 1e-6), (a + b) * FULL_REACH)
        bend = math.acos(min(max((distance ** 2 - a * a - b * b) / (2 * a * b), -1), 1))

        along = upper.normalized()
        axis = along.cross(lower.normalized())
        straightness = 1 - min(axis.length / STRAIGHT_KNEE_SINE, 1)
        axis = perpendicular_part(axis + thigh @ hinge * (STRAIGHT_KNEE_SINE * straightness), along)
        new_lower = Quaternion(axis.normalized(), bend) @ along * b
        shin = swing(lower, new_lower) @ shin
        aim = swing(upper + new_lower, target)
        return aim @ thigh, aim @ shin

    def local_rotations(self, i, thigh, shin, foot):
        parents = (self.parents[i], thigh, shin)
        return [(parent @ rest).inverted() @ delta @ rest
                for parent, rest, delta in zip(parents, self.rest, (thigh, shin, foot))]


class Release:
    """Fades corrections made on pinned frames into the frames around them."""

    def __init__(self, pinned, radius):
        count = len(pinned)
        indices = np.arange(count)
        self.before = np.maximum.accumulate(np.where(pinned, indices, -1))
        self.after = np.minimum.accumulate(np.where(pinned, indices, count)[::-1])[::-1]
        self.count = count
        self.radius = radius

    def sources(self, i):
        before, after = self.before[i], self.after[i]
        if before == after:
            return [(i, 1)]
        span = self.radius
        if before >= 0 and after < self.count:
            span = min(span, after - before)
        return [(source, smoothstep(0, 1, 1 - abs(i - source) / span))
                for source in (before, after) if 0 <= source < self.count]

    def positions(self, corrections):
        return np.array([sum((corrections[source] * weight for source, weight in self.sources(i)), np.zeros(3))
                         for i in range(self.count)])

    def rotations(self, corrections):
        result = []
        for i in range(self.count):
            total = Quaternion()
            for source, weight in self.sources(i):
                total = Quaternion().slerp(corrections[source], weight) @ total
            result.append(total)
        return result


class PinnedFoot:
    """Where one foot should be on every frame in which it rests on the floor."""

    def __init__(self, leg, axes, floor, ankles, resting, radius):
        self.leg = leg
        self.ankles = ankles
        up, front = np.array(axes.up), np.array(axes.front)
        tip = max(leg.sole, key=lambda point: point.dot(axes.front))
        count = len(ankles)
        toe, heel = (flags.copy() for flags in resting)

        heights = self.sole_heights(ankles, leg.feet, up, floor)
        for start, end in runs(toe):
            toe[start:end] = np.median(heights[start:end]) < leg.length * RAISED_FOOT_IN_LEGS
        flat = toe & heel

        turns = [Quaternion() for _ in range(count)]
        tips = np.array([np.array(foot @ tip) for foot in leg.feet]) + ankles
        for start, end in runs(flat):
            heading = np.mean([np.array(foot @ axes.front) for foot in leg.feet[start:end]], axis=0)
            level = axes.turn(axes.up.cross(Vector(heading)), axes.up)
            if level is None:
                flat[start:end] = False
                continue
            tips[start:end] = np.median(ankles[start:end], axis=0) + np.array(level @ tip)
            for i in range(start, end):
                turns[i] = level @ leg.feet[i].inverted()
        self.feet = [turn @ foot for turn, foot in
                     zip(Release(flat, radius).rotations(turns), leg.feet)]

        self.pinned = toe
        self.release = Release(toe, radius)
        heel_from_tip = min(leg.sole, key=lambda point: point.dot(axes.front)) - tip
        raises = [self.raise_heel(foot @ heel_from_tip, axes.up) if resting_toe else Quaternion()
                  for foot, resting_toe in zip(self.feet, toe)]
        self.feet = [turn @ foot for turn, foot in zip(self.release.rotations(raises), self.feet)]
        self.targets = ankles.copy()
        for start, end in runs(toe):
            standing = flat[start:end] if flat[start:end].any() else slice(None)
            anchor = np.median(tips[start:end][standing], axis=0)
            anchor += up * (floor - anchor @ up)
            for i in range(start, end):
                self.targets[i] = anchor - np.array(self.feet[i] @ tip)

    @staticmethod
    def raise_heel(heel_from_tip, up):
        level = perpendicular_part(heel_from_tip, up)
        if heel_from_tip.dot(up) >= 0 or level.length < 1e-6:
            return Quaternion()
        return swing(heel_from_tip, level)

    def sole_heights(self, ankles, feet, up, floor):
        lowest = [min(np.array(foot @ point) @ up for point in self.leg.sole) for foot in feet]
        return ankles @ up + lowest - floor

    def place(self, shift, up, floor):
        """Ankle positions once the hips have moved by `shift`, kept above the floor."""
        carried = self.ankles + shift
        ankles = carried + self.release.positions(self.targets - carried)
        sunk = np.maximum(0, -self.sole_heights(ankles, self.feet, up, floor))
        return ankles + np.outer(sunk, up)


def pin_feet(legs, axes, floor, times, offsets, resting):
    """Returns new pelvis offsets, and per leg the local rotations on every frame."""
    up = np.array(axes.up)
    radius = max(1, round(RELEASE_SECONDS / (times[1] - times[0])))
    feet = [PinnedFoot(leg, axes, floor, leg.ankles() + offsets, resting[side], radius)
            for side, leg in legs.items()]

    pinned = np.array([foot.pinned for foot in feet])
    shift = np.zeros_like(offsets)
    supported = pinned.any(axis=0)
    if supported.any():
        errors = np.array([foot.targets - foot.ankles for foot in feet])
        mean = (errors * pinned[..., None]).sum(axis=0)[supported] / pinned.sum(axis=0)[supported][:, None]
        shift = np.column_stack([
            smooth(times, np.interp(times, times[supported], axis), HIP_DRIFT_SMOOTHING_SECONDS)
            for axis in mean.T])

    ankles = [foot.place(shift, up, floor) for foot in feet]
    drop = np.zeros(len(times))
    for foot, placed in zip(feet, ankles):
        drop = np.maximum(drop, foot.pinned * hip_drop(foot.leg, placed - offsets - shift, up))
    offsets = offsets + shift - np.outer(lift_above_floor(times, -drop), up)

    rotations = []
    for foot, placed in zip(feet, ankles):
        leg = foot.leg
        rotations.append([
            leg.local_rotations(i, *leg.reach(
                i, leg.hips[i] + Vector(offsets[i]), Vector(placed[i]), axes.left), foot.feet[i])
            for i in range(len(times))])
    return offsets, rotations


def hip_drop(leg, ankles, up):
    """How far the hips must sink for a nearly straight leg to reach its ankle."""
    gaps = ankles - np.array([np.array(hip) for hip in leg.hips])
    below = -(gaps @ up)
    sideways = np.linalg.norm(gaps + np.outer(below, up), axis=1)
    room = np.sqrt(np.maximum(0, (leg.length * COMFORTABLE_REACH) ** 2 - sideways ** 2))
    return np.clip(below - room, 0, leg.length * MAX_HIP_DROP_IN_LEGS)
