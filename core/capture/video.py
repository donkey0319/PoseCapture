"""Reads a video, detects the pose in each frame and animates the armature."""
import subprocess

import bpy
import numpy as np

from . import preview
from .smoothing import smooth_landmarks
from ..retargeting.retarget import Retargeter
from ..setup import dependencies


class PreviewWindow:
    """Sends frames to preview.py, which shows them in a separate process."""

    def __init__(self):
        self.process = subprocess.Popen(
            [dependencies.find_python(), preview.__file__, dependencies.packages_dir()],
            stdin=subprocess.PIPE)

    def show(self, image):
        """Show a BGR image. Returns False once the user has pressed ESC."""
        if self.process is None:
            return True
        try:
            self.process.stdin.write(preview.HEADER.pack(*image.shape[:2]))
            self.process.stdin.write(image.tobytes())
            self.process.stdin.flush()
            return True
        except OSError:
            process = self.process
            self.close()
            self.process = None
            exit_code = process.returncode
            if exit_code == preview.ESC_PRESSED:
                return False
            print("Pose Capture: preview window failed, continuing without it")
            return True

    def close(self):
        if self.process is not None:
            try:
                self.process.stdin.close()
            except OSError:
                pass
            self.process.wait()


def landmark_array(landmarks):
    return np.array([[point.x, point.y, point.z, point.visibility] for point in landmarks])


def animate(retargeter, detections, fps, aspect, cutoff):
    """Smooth the detected landmarks and key one pose per scene frame."""
    render = bpy.context.scene.render
    scene_frames_per_video_frame = render.fps / render.fps_base / fps
    indices = np.array([index for index, _, _ in detections])
    image_points = np.array([image for _, image, _ in detections])
    world_points = np.array([world for _, _, world in detections])
    if cutoff:
        image_points = smooth_landmarks(indices, image_points, fps, cutoff)
        world_points = smooth_landmarks(indices, world_points, fps, cutoff)

    last_keyed_frame = None
    for index, image, world in zip(indices.tolist(), image_points, world_points):
        frame_number = round(index * scene_frames_per_video_frame)
        if frame_number != last_keyed_frame:
            retargeter.apply(frame_number, index / fps, image, world, aspect)
            last_keyed_frame = frame_number


def read_video_and_set_pose(video_path = None, armature_selector = None):
    """Returns a warning for the user, or None."""
    dependencies.add_packages_to_path()
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import vision

    retargeter = Retargeter(armature_selector)
    video_frame = 0
    detections = []
    aspect = 1

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError("Could not open video: " + str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30

    mp_pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=dependencies.model_path()),
        running_mode=vision.RunningMode.VIDEO,
        min_pose_detection_confidence=0.5,
        min_tracking_confidence=0.5))

    window = PreviewWindow()
    try:
        while cap.isOpened():
            success, image = cap.read()
            if not success:
                break

            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image)
            results = mp_pose.detect_for_video(mp_image, int(video_frame * 1000 / fps))
            aspect = image.shape[0] / image.shape[1]

            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            if results.pose_landmarks:
                landmarks = results.pose_landmarks[0]
                vision.drawing_utils.draw_landmarks(image, landmarks, vision.PoseLandmarksConnections.POSE_LANDMARKS)

                detections.append((
                    video_frame, landmark_array(landmarks),
                    landmark_array(results.pose_world_landmarks[0])))
            video_frame += 1

            cv2.putText(image, "Press ESC to interrupt", (10, 30), cv2.FONT_HERSHEY_COMPLEX, 1.5, (220, 220, 220), 2)
            if not window.show(image):
                break
    finally:
        window.close()
        mp_pose.close()
        cap.release()

    if not detections:
        return "No person was detected in the video"
    cutoff = armature_selector.smoothing_cutoff if armature_selector.use_smoothing else None
    animate(retargeter, detections, fps, aspect, cutoff)
    return retargeter.finish()
