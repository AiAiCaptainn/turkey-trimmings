# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Panels, menus and UI lists."""

import bpy

# Classes to register, in order. Unregistration runs in reverse.
classes: tuple[type, ...] = ()

register, unregister = bpy.utils.register_classes_factory(classes)