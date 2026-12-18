import bpy
import numpy as np
import sys
import os
import subprocess
import time

# dir = os.path.dirname(bpy.data.filepath)
# if not dir in sys.path:
#     sys.path.append(dir)
    
# import lib_rotation
# import imp
# imp.reload(lib_rotation)
# from lib_rotation import *

from . import installations
from . import lib_rotation
from . import preview

# =============================== FINISH IMPORTING STUFF =============================== N8M3WWGAG8UD

def print_hello():
    print("hello")

class PreviewWindow:
    """Sends frames to preview.py, which shows them in a separate process."""

    def __init__(self):
        self.process = subprocess.Popen(
            [installations.find_python(), preview.__file__, installations.packages_dir()],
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
        except OSError:  # The preview process has exited.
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

def read_video_and_set_pose(video_path = None, armature_selector = None):
    # Imported here so the add-on can be enabled before these are installed.
    installations.add_packages_to_path()
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import vision

    frame_number = 0
    video_frame = 0

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError("Could not open video: " + str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30

    mp_pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=installations.model_path()),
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
            video_frame += 1

            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            if results.pose_landmarks:
                # Draw pose landmarks.
                landmarks = results.pose_landmarks[0]
                vision.drawing_utils.draw_landmarks(image, landmarks, vision.PoseLandmarksConnections.POSE_LANDMARKS)

                # Extract landmarks.
                pose_array = np.zeros((39, 5))  # Initialize an array of zeros with shape (39, 5).

                for i, landmark in enumerate(landmarks):
                    if i < 39:  # Ensure we only process the first 39 landmarks.
                        pose_array[i] = [landmark.x, landmark.y, landmark.z, landmark.visibility, landmark.presence]

                lib_rotation.MP_set_rotation_for_all_bones_in_frame(armature_selector, frame_number, pose_array)
                frame_number += 1

            cv2.putText(image, "Press ESC to interrupt", (10, 30), cv2.FONT_HERSHEY_COMPLEX, 1.5, (220, 220, 220), 2)
            if not window.show(image):
                break
    finally:
        window.close()
        mp_pose.close()
        cap.release()
