"""Solves bone rotations from landmarks, without touching the Blender scene.

Vectors are in armature space. Results are "deltas": rotations that take a bone
from its rest orientation to the captured one. retarget.py applies them.
"""
import math

from mathutils import Matrix, Quaternion, Vector

from . import constants as mp

SPINE_BEND = 0.3
MAX_SPINE_BEND = math.radians(15)

TWIST_TRUST_BEND_SINES = (0.25, 0.55)
MAX_TWIST_STEP = math.radians(20)


class Limb:
    """Which landmarks give one limb bone its direction and its twist."""

    def __init__(self, slot, parent, visible, start, end, side, rest_side, twist_share, twist_gain, twist_centre=0):
        self.slot = slot
        self.parent = parent
        self.visible = visible
        self.start = start
        self.end = end
        self.side_start, self.side_end = side
        self.rest_side = rest_side
        self.twist_share = twist_share
        self.twist_gain = twist_gain
        self.twist_centre = math.radians(twist_centre)


def make_limbs():
    limbs = []
    for s, sign in (("L", -1), ("R", 1)):
        def i(name):
            return getattr(mp, f"{name}_{s}")
        knuckles = (i("PINKY"), i("INDEX"))
        limbs += [
            Limb(f"upperarm_{s}", "spine_2", i("SHOULDER"), i("SHOULDER"), i("ELBOW"),
                 (i("ELBOW"), i("WRIST")), "front", 1, 0.5),
            Limb(f"forearm_{s}", f"upperarm_{s}", i("ELBOW"), i("ELBOW"), i("WRIST"),
                 knuckles, "front", 0.5, 0.3, 90 * sign),
            Limb(f"hand_{s}", f"forearm_{s}", i("WRIST"), i("WRIST"), knuckles,
                 knuckles, "front", 1, 0.3),
            Limb(f"thigh_{s}", "pelvis", i("HIP"), i("HIP"), i("KNEE"),
                 (i("KNEE"), i("ANKLE")), "back", 1, 0.5),
            Limb(f"shin_{s}", f"thigh_{s}", i("KNEE"), i("KNEE"), i("ANKLE"),
                 (i("HEEL"), i("TOE")), "front", 0.5, 0.3),
            Limb(f"foot_{s}", f"shin_{s}", i("TOE"), i("ANKLE"), i("TOE"),
                 (i("HEEL"), i("ANKLE")), "up", 1, 0.3),
        ]
    return limbs


LIMBS = make_limbs()


def swing(source, target):
    return source.rotation_difference(target)


def perpendicular_part(vector, axis):
    return vector - axis * vector.dot(axis)


def signed_angle(source, target, axis):
    return math.atan2(axis.dot(source.cross(target)), source.dot(target))


def smoothstep(low, high, value):
    t = min(max((value - low) / (high - low), 0), 1)
    return t * t * (3 - 2 * t)


class RigAxes:
    """Which way the rig faces at rest, so imported rigs need not be Z-up."""

    def __init__(self, rest_heads):
        def middle(part):
            left, right = rest_heads.get(part + "_L"), rest_heads.get(part + "_R")
            return (left + right) / 2 if left and right else None

        self.left = Vector((1, 0, 0))
        self.up = Vector((0, 0, 1))
        for part in ("thigh", "upperarm"):
            if middle(part):
                left = self._snap(rest_heads[part + "_L"] - rest_heads[part + "_R"])
                break
        else:
            left = None
        top = middle("upperarm") or rest_heads.get("head") or rest_heads.get("neck")
        bottom = middle("thigh") or rest_heads.get("pelvis")
        if left and top and bottom:
            up = self._snap(top - bottom)
            if up and abs(up.dot(left)) < 0.5:
                self.left, self.up = left, up
        self.back = self.up.cross(self.left)
        self.front = -self.back
        self.matrix = Matrix((self.left, self.back, self.up)).transposed()

    @staticmethod
    def _snap(vector):
        axis = max(range(3), key=lambda k: abs(vector[k]))
        if abs(vector[axis]) < 1e-6:
            return None
        snapped = Vector((0, 0, 0))
        snapped[axis] = math.copysign(1, vector[axis])
        return snapped

    def from_camera(self, x, y, z):
        return self.matrix @ Vector((x, z, -y))

    def turn(self, left, up):
        left = left.normalized()
        up = perpendicular_part(up, left).normalized()
        if left.length < 0.5 or up.length < 0.5:
            return None
        back = up.cross(left)
        return (Matrix((left, back, up)).transposed() @ self.matrix.transposed()).to_quaternion()


class PoseSolver:
    """Turns each frame's landmarks into deltas, keeping twist between frames."""

    def __init__(self, axes, rest_directions):
        self.axes = axes
        self.rest_directions = rest_directions
        self.deltas = {}
        self.parent_relative = {}

    def solve(self, landmarks):
        points = [self.axes.from_camera(*row[:3]) for row in landmarks]

        def seen(*indices):
            return all(landmarks[i][3] > mp.MIN_VISIBILITY for i in indices)

        solved = {}
        if seen(mp.SHOULDER_L, mp.SHOULDER_R, mp.HIP_L, mp.HIP_R):
            solved.update(self._torso(points))
        if seen(mp.NOSE, mp.EAR_L, mp.EAR_R):
            solved.update(self._head(points, solved.get("spine_2", self.deltas.get("spine_2"))))
        self.deltas.update(solved)

        for limb in LIMBS:
            if limb.slot in self.rest_directions and seen(limb.visible):
                delta = self._limb(limb, points, seen)
                if delta:
                    solved[limb.slot] = self.deltas[limb.slot] = delta
        return solved

    def _torso(self, points):
        up = (points[mp.SHOULDER_L] + points[mp.SHOULDER_R]
              - points[mp.HIP_L] - points[mp.HIP_R])
        hips = self.axes.turn(points[mp.HIP_L] - points[mp.HIP_R], up)
        chest = self.axes.turn(points[mp.SHOULDER_L] - points[mp.SHOULDER_R], up)
        if not hips or not chest:
            return {}

        lean_axis = self.axes.up.cross(up)
        lean = self.axes.up.angle(up)
        bend = min(lean * SPINE_BEND, MAX_SPINE_BEND) if lean_axis.length > 1e-6 else 0
        solved = {}
        for k, slot in enumerate(("pelvis", "spine_0", "spine_1", "spine_2")):
            t = k / 3
            curl = Quaternion(lean_axis, bend * (2 * t - 1)) if bend else Quaternion()
            solved[slot] = curl @ hips.slerp(chest, t)
        return solved

    def _head(self, points, chest):
        left = points[mp.EAR_L] - points[mp.EAR_R]
        front = points[mp.NOSE] - (points[mp.EAR_L] + points[mp.EAR_R]) / 2
        head = self.axes.turn(left, front.cross(left))
        if not head:
            return {}
        return {"neck": (chest or Quaternion()).slerp(head, 0.5), "head": head}

    def _limb(self, limb, points, seen):
        ends = limb.end if isinstance(limb.end, tuple) else (limb.end,)
        end = sum((points[i] for i in ends), Vector((0, 0, 0))) / len(ends)
        direction = end - points[limb.start]
        if direction.length < 1e-6:
            return None
        direction.normalize()

        parent = self.deltas.get(limb.parent, Quaternion())
        rest = self.rest_directions[limb.slot]
        untwisted = swing(parent @ rest, direction) @ parent
        previous = self.parent_relative.get(limb.slot)
        if previous:
            delta = parent @ previous
            delta = swing(delta @ rest, direction) @ delta
        else:
            delta = untwisted

        rest_side = perpendicular_part(getattr(self.axes, limb.rest_side), rest)
        observed = points[limb.side_end] - points[limb.side_start]
        side = perpendicular_part(observed, direction)
        if (rest_side.length > 0.2 and observed.length > 1e-6
                and seen(limb.side_start, limb.side_end)):
            trust = smoothstep(*TWIST_TRUST_BEND_SINES, side.length / observed.length)
            if trust > 0:
                twist = signed_angle(untwisted @ rest_side, side, direction)
                twist = (twist - limb.twist_centre + math.pi) % (2 * math.pi) - math.pi + limb.twist_centre
                target = Quaternion(direction, twist * limb.twist_share) @ untwisted
                missing = signed_angle(delta @ rest_side, target @ rest_side, direction)
                step = missing * trust
                if previous:
                    step = min(max(step * limb.twist_gain, -MAX_TWIST_STEP), MAX_TWIST_STEP)
                delta = Quaternion(direction, step) @ delta

        delta.normalize()
        self.parent_relative[limb.slot] = parent.inverted() @ delta
        return delta
