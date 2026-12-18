"""Detects from the video when each heel and toe is resting on the ground."""
import numpy as np

from . import constants as mp
from .floor import long_runs, runs
from .travel import smooth

LANDING_SPEED = 0.2
LIFTING_SPEED = 0.35
SHORTEST_CONTACT_SECONDS = 0.12
LONGEST_FLICKER_SECONDS = 0.08
POINT_SMOOTHING_SECONDS = 0.04
POINTS = {"L": (mp.TOE_L, mp.HEEL_L), "R": (mp.TOE_R, mp.HEEL_R)}


class ContactTracker:
    """Collects foot landmarks per frame, then finds where they stand still."""

    def __init__(self):
        self.frames = []
        self.points = []

    def add(self, frame, image_points, aspect):
        self.frames.append(frame)
        self.points.append(image_points[:, [0, 1, 3]] * (1, aspect, 1))

    def resting(self, frames, times, metres_per_width):
        """Returns {side: (toe flags, heel flags)} with one flag per frame."""
        points = np.array(self.points)
        return {side: tuple(self._resting_point(points[:, index], frames, times, metres_per_width)
                            for index in indices)
                for side, indices in POINTS.items()}

    def _resting_point(self, track, frames, times, metres_per_width):
        x, y, visibility = (np.interp(frames, self.frames, channel) for channel in track.T)
        velocity = [np.gradient(smooth(times, axis, POINT_SMOOTHING_SECONDS), times) for axis in (x, y)]
        speed = np.hypot(*velocity) * metres_per_width
        speed[visibility <= mp.MIN_VISIBILITY] = np.inf

        resting = speed < LIFTING_SPEED
        for start, end in runs(resting):
            resting[start:end] = speed[start:end].min() < LANDING_SPEED
        frame_time = times[1] - times[0]
        moving = long_runs(~resting, LONGEST_FLICKER_SECONDS / frame_time)
        return long_runs(~moving, SHORTEST_CONTACT_SECONDS / frame_time)
