"""The Pose Capture add-on. Blender loads it through the __init__.py above."""
from . import ui


def register():
    ui.register()


def unregister():
    ui.unregister()
