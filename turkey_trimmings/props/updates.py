# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Property update callbacks.

Editing a region in a panel doesn't redraw other editors by itself, so changes that
affect the overlay tag every image editor for redraw. Update callbacks don't change
what is stored, so they aren't part of the file format.
"""

import bpy


def tag_image_editors(context: bpy.types.Context | None = None) -> None:
    wm = getattr(context, "window_manager", None) or bpy.context.window_manager
    if wm is None:
        return
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type == "IMAGE_EDITOR":
                area.tag_redraw()


def on_change(_self, context) -> None:
    tag_image_editors(context)
