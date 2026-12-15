# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Operators."""

import bpy

from . import apply, assets, edit, hotspot, picker, sheet

# Classes to register, in order. Unregistration runs in reverse.
classes: tuple[type, ...] = (
    *sheet.classes,
    *apply.classes,
    *hotspot.classes,
    *assets.classes,
    *edit.classes,
    *picker.classes,
)

register, unregister = bpy.utils.register_classes_factory(classes)
