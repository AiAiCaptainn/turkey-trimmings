# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Property groups: the persistent trim sheet data model.

Everything stored here is a file format. See AGENTS.md section 4.4 before changing it."""

import bpy

# Classes to register, in order. Unregistration runs in reverse.
classes: tuple[type, ...] = ()

register, unregister = bpy.utils.register_classes_factory(classes)