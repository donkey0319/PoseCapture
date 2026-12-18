"""Installs the libraries Pose Capture needs, on Linux, Windows and macOS.

Use the "Install Dependencies" button in the Pose Capture panel, or open this
file in Blender's text editor and run it.

Packages go into a per-user folder rather than Blender's own Python, because
that is read-only for snap and system-wide installs.
"""
import importlib
import os
import subprocess
import sys
import urllib.request

import bpy

# mediapipe pulls in OpenCV (opencv-contrib-python) itself. Don't add
# opencv-python next to it: both provide the same cv2 module.
PACKAGES = ["mediapipe>=1.4,<2"]

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_full/float16/1/pose_landmarker_full.task"
)


def data_dir():
    return bpy.utils.user_resource('DATAFILES', path="pose_capture", create=True)


def packages_dir():
    # Compiled packages only work with the Python version they were installed for.
    return os.path.join(data_dir(), "python%d.%d" % sys.version_info[:2])


def model_path():
    return os.path.join(data_dir(), "pose_landmarker_full.task")


def add_packages_to_path():
    # Appended, not prepended, so that Blender's bundled numpy takes priority.
    path = packages_dir()
    if os.path.isdir(path) and path not in sys.path:
        sys.path.append(path)
        importlib.invalidate_caches()


def is_installed():
    return (os.path.isdir(os.path.join(packages_dir(), "mediapipe"))
            and os.path.isfile(model_path()))


def find_python():
    """Path of the Python that comes with Blender."""
    version = "python%d.%d" % sys.version_info[:2]
    if os.name == 'nt':
        names = [("bin", "python.exe"), ("python.exe",)]
    else:
        names = [("bin", version), ("bin", "python3")]
    for name in names:
        path = os.path.join(sys.prefix, *name)
        if os.path.isfile(path):
            return path
    raise RuntimeError("Could not find Blender's Python in " + sys.prefix)


def install():
    python_exe = find_python()

    if subprocess.call([python_exe, "-m", "pip", "--version"]) != 0:
        subprocess.check_call([python_exe, "-m", "ensurepip", "--user"])
    subprocess.check_call([python_exe, "-m", "pip", "install", "--upgrade",
                           "--target", packages_dir()] + PACKAGES)

    if not os.path.isfile(model_path()):
        # Download to a temporary name so an interrupted download is not used.
        partial = model_path() + ".part"
        urllib.request.urlretrieve(MODEL_URL, partial)
        os.replace(partial, model_path())

    add_packages_to_path()


if __name__ == "__main__":
    install()
    print("Pose Capture: dependencies installed in", data_dir())
