"""Entry point that Blender looks for. The add-on itself is in core/."""
bl_info = {
    "name": "PoseCapture",
    "author": "donkey0319",
    "version": (1, 0),
    "blender": (2, 80, 0),
    "location": "3D Viewport > Sidebar > PoseCapture",
    "description": "Capture actions of video and convert to armature actions",
    "warning": "",
    "doc_url": "",
    "category": "Animation",
}

from .core import register, unregister
