"""Finds the floor under the rig's feet and keeps the rig on top of it."""
import numpy as np

from .travel import smooth

SETTLED_SPEED_IN_LEGS = 0.35
SHORTEST_CONTACT_SECONDS = 0.2
HEIGHT_SMOOTHING_SECONDS = 0.07
LIFT_BLEND_SECONDS = 0.1
MAX_MESH_GAP_IN_LEGS = 0.2
HEEL_LENGTH_RATIO = 0.25


class Soles:
    """The rig's soles: points at floor level that move with the foot bones."""

    def __init__(self, armature, feet, axes, leg):
        self.feet = feet
        self.up = axes.up
        outlines = [self._outline(foot.bone) for foot in feet]
        self.floor = min(point.dot(self.up) for outline in outlines for point in outline)
        mesh_floor = self._mesh_floor(armature)
        if mesh_floor is not None and abs(mesh_floor - self.floor) < leg * MAX_MESH_GAP_IN_LEGS:
            self.floor = mesh_floor
        self.points = [self._project(foot.bone, outline, axes.back)
                       for foot, outline in zip(feet, outlines)]

    @staticmethod
    def _outline(bone):
        toes = [child for child in bone.children_recursive if child.use_deform]
        return [bone.head_local.copy(), bone.tail_local.copy()] + [toe.tail_local.copy() for toe in toes]

    def _project(self, bone, outline, back):
        ankle = outline[0]
        length = max((ankle - point).dot(back) for point in outline)
        heel = ankle + back * (length * HEEL_LENGTH_RATIO)
        to_bone = bone.matrix_local.inverted()
        return [to_bone @ (point + self.up * (self.floor - point.dot(self.up)))
                for point in outline + [heel]]

    def _mesh_floor(self, armature):
        lowest = []
        for mesh in armature.users_scene[0].objects if armature.users_scene else ():
            if mesh.type != 'MESH' or not mesh.data.vertices or not any(
                    modifier.type == 'ARMATURE' and modifier.object == armature
                    for modifier in mesh.modifiers):
                continue
            vertices = np.empty(len(mesh.data.vertices) * 3, dtype=np.float32)
            mesh.data.vertices.foreach_get("co", vertices)
            to_armature = armature.matrix_world.inverted() @ mesh.matrix_world
            up_in_mesh = to_armature.to_3x3().transposed() @ self.up
            heights = vertices.reshape(-1, 3) @ np.array(up_in_mesh)
            lowest.append(float(heights.min()) + to_armature.translation.dot(self.up))
        return min(lowest, default=None)

    def lowest(self):
        return min((foot.matrix @ point).dot(self.up)
                   for foot, points in zip(self.feet, self.points) for point in points)


def rolling(function, values, radius):
    padded = np.pad(values, radius, mode='edge')
    return function(np.lib.stride_tricks.sliding_window_view(padded, 2 * radius + 1), axis=1)


def runs(flags):
    edges = np.flatnonzero(np.diff(np.concatenate(([False], flags, [False]))))
    return edges.reshape(-1, 2).tolist()


def long_runs(flags, shortest):
    """Keep only the True stretches that last at least `shortest` items."""
    kept = np.zeros_like(flags)
    for start, end in runs(flags):
        kept[start:end] = end - start >= shortest
    return kept


def settle_on_floor(times, heights, leg):
    """Height changes that put standing feet at zero, leaving jumps in the air.

    Feet that hold their height are standing, as the top of a jump is too brief.
    """
    steady = smooth(times, heights, HEIGHT_SMOOTHING_SECONDS)
    if len(times) < 3:
        return -steady
    settled = np.abs(np.gradient(steady, times)) < leg * SETTLED_SPEED_IN_LEGS
    standing = long_runs(settled, SHORTEST_CONTACT_SECONDS / (times[1] - times[0]))
    if not standing.any():
        return np.full_like(steady, -steady.min())
    floor = np.interp(times, times[standing], steady[standing])
    return -np.minimum(floor, steady)


def lift_above_floor(times, heights):
    """Smooth upward changes that leave no height below zero."""
    needed = np.maximum(0, -heights)
    if len(times) < 2:
        return needed
    radius = max(1, round(LIFT_BLEND_SECONDS / (times[1] - times[0])))
    return rolling(np.mean, rolling(np.max, needed, radius), radius)
