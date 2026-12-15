# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Panels, menus and UI lists."""

import bpy

from . import keymaps, panels

# Classes to register, in order. Unregistration runs in reverse.
classes: tuple[type, ...] = (*panels.classes,)

_register_classes, _unregister_classes = bpy.utils.register_classes_factory(classes)


def register() -> None:
    _register_classes()
    for menu, draw in panels.menu_entries:
        getattr(bpy.types, menu).append(draw)
    keymaps.register()


def unregister() -> None:
    keymaps.unregister()
    for menu, draw in reversed(panels.menu_entries):
        getattr(bpy.types, menu).remove(draw)
    _unregister_classes()
