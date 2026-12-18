"""Blender interface: scene properties, operators and the panel."""
from . import operators, panel, properties

modules = (properties, operators, panel)


def register():
    for module in modules:
        module.register()


def unregister():
    for module in reversed(modules):
        module.unregister()
