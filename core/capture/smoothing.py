"""Removes landmark jitter with a zero-lag Butterworth low-pass filter."""
import math

import numpy as np

MAX_BRIDGED_GAP_SECONDS = 0.25
PADDING_PERIODS = 2
TWO_PASS_CUTOFF_CORRECTION = (math.sqrt(2) - 1) ** 0.25


def butterworth_coefficients(cutoff, rate):
    k = math.tan(math.pi * cutoff / rate) / TWO_PASS_CUTOFF_CORRECTION
    scale = 1 / (1 + math.sqrt(2) * k + k * k)
    b0 = k * k * scale
    a1 = 2 * (k * k - 1) * scale
    a2 = (1 - math.sqrt(2) * k + k * k) * scale
    return b0, a1, a2


def filter_forward(values, coefficients):
    b0, a1, a2 = coefficients
    result = np.empty_like(values)
    x1 = x2 = y1 = y2 = values[0]
    for i, x in enumerate(values):
        y = b0 * (x + 2 * x1 + x2) - a1 * y1 - a2 * y2
        result[i] = y
        x1, x2, y1, y2 = x, x1, y, y1
    return result


def low_pass(values, rate, cutoff):
    """Filter evenly spaced rows forward and backward, so motion is not delayed."""
    if cutoff >= rate / 2 or len(values) < 3:
        return values.copy()
    coefficients = butterworth_coefficients(cutoff, rate)
    pad = min(len(values) - 1, math.ceil(PADDING_PERIODS * rate / cutoff))
    before = 2 * values[0] - values[pad:0:-1]
    after = 2 * values[-1] - values[-2:-pad - 2:-1]
    padded = np.concatenate((before, values, after))
    padded = filter_forward(padded, coefficients)
    padded = filter_forward(padded[::-1], coefficients)[::-1]
    return padded[pad:pad + len(values)]


def smooth_landmarks(indices, landmarks, rate, cutoff):
    """Smooth x, y and z of (frame, landmark, xyz + visibility) detections.

    indices are the video frames with a detection. Short gaps are bridged while
    filtering; longer ones split the clip so motion does not leak across them.
    """
    result = landmarks.copy()
    longest_step = max(1, MAX_BRIDGED_GAP_SECONDS * rate)
    splits = np.flatnonzero(np.diff(indices) > longest_step) + 1
    for rows in np.split(np.arange(len(indices)), splits):
        frames = indices[rows]
        every_frame = np.arange(frames[0], frames[-1] + 1)
        channels = landmarks[rows, :, :3].reshape(len(rows), -1)
        even = np.column_stack([np.interp(every_frame, frames, channel) for channel in channels.T])
        smoothed = low_pass(even, rate, cutoff)[frames - frames[0]]
        result[rows, :, :3] = smoothed.reshape(len(rows), -1, 3)
    return result
