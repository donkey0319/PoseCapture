"""Estimates how the person moves through the scene, assuming a still camera."""
import numpy as np

from . import constants as mp

FOCAL_LENGTH_PER_LONG_SIDE = 1.0

POSITION_SMOOTHING_SECONDS = 0.07
SCALE_SMOOTHING_SECONDS = 0.5


def smooth(times, values, sigma):
    """Local linear fit with Gaussian weights, unbiased at both ends of the clip."""
    result = np.empty_like(values)
    first = np.searchsorted(times, times - 3 * sigma)
    last = np.searchsorted(times, times + 3 * sigma, side='right')
    for i, (a, b) in enumerate(zip(first, last)):
        offsets = times[a:b] - times[i]
        weights = np.exp(-0.5 * (offsets / sigma) ** 2)
        weights /= weights.sum()
        mean_offset = weights @ offsets
        mean_value = weights @ values[a:b]
        variance = weights @ (offsets - mean_offset) ** 2
        covariance = weights @ ((offsets - mean_offset) * values[a:b])
        slope = covariance / variance if variance > 1e-12 else 0
        result[i] = mean_value - slope * mean_offset
    return result


class TravelTracker:
    """Collects hip positions per frame, then converts them to rig movement."""

    def __init__(self):
        self.samples = []
        self.legs = []
        self.torsos = []

    def add(self, time, image_points, world_points, aspect):
        hips = [mp.HIP_L, mp.HIP_R]
        if image_points[hips, 3].min() <= mp.MIN_VISIBILITY:
            return
        seen = image_points[:, 3] > mp.MIN_VISIBILITY
        flat = image_points[seen, :2] * (1, aspect)
        real = world_points[seen, :2]
        centred = flat - flat.mean(axis=0)
        spread = (centred ** 2).sum()
        if spread < 1e-8:
            return
        scale = (centred * (real - real.mean(axis=0))).sum() / spread
        if scale <= 0:
            return

        hip = image_points[hips, :2].mean(axis=0) * (1, aspect) - (0.5, 0.5 * aspect)
        self.samples.append((time, hip[0], hip[1], scale, FOCAL_LENGTH_PER_LONG_SIDE * max(1, aspect)))

        xyz = world_points[:, :3]
        for hip_i, knee, ankle in ((mp.HIP_L, mp.KNEE_L, mp.ANKLE_L), (mp.HIP_R, mp.KNEE_R, mp.ANKLE_R)):
            if world_points[[knee, ankle], 3].min() > mp.MIN_VISIBILITY:
                self.legs.append(np.linalg.norm(xyz[knee] - xyz[hip_i])
                                 + np.linalg.norm(xyz[ankle] - xyz[knee]))
        shoulders = [mp.SHOULDER_L, mp.SHOULDER_R]
        if world_points[shoulders, 3].min() > mp.MIN_VISIBILITY:
            self.torsos.append(np.linalg.norm(xyz[shoulders].mean(axis=0) - xyz[hips].mean(axis=0)))

    def metres_per_width(self, times):
        samples = np.array(self.samples)
        return np.interp(times, samples[:, 0], smooth(samples[:, 0], samples[:, 3], SCALE_SMOOTHING_SECONDS))

    def offsets(self, rig_leg, rig_torso, use_depth):
        if rig_leg and self.legs:
            rig_scale = rig_leg / np.median(self.legs)
        elif rig_torso and self.torsos:
            rig_scale = rig_torso / np.median(self.torsos)
        else:
            return None
        if not self.samples:
            return None
        times, x, y, scale, focal = np.array(self.samples).T
        scale = smooth(times, scale, SCALE_SMOOTHING_SECONDS)
        position = np.column_stack((x * scale, y * scale, focal * scale * use_depth))
        position = np.column_stack([smooth(times, axis, POSITION_SMOOTHING_SECONDS) for axis in position.T])
        return (position - position[0]) * rig_scale
