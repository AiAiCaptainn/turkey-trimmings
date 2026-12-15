# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Overlay drawing (gpu / blf) and the draw handler lifecycle.

Every handler added here is stored in _handlers and removed in unregister().
"""

import bpy

from . import overlay, picker
from .settings import TurkeyOverlaySettings

# (space type, handle, region type) for each installed draw handler.
_handlers: list[tuple[type, object, str]] = []


def register() -> None:
    bpy.utils.register_class(TurkeyOverlaySettings)
    bpy.types.WindowManager.turkey_overlay = bpy.props.PointerProperty(
        type=TurkeyOverlaySettings
    )
    handle = bpy.types.SpaceImageEditor.draw_handler_add(
        overlay.draw_callback, (), "WINDOW", "POST_PIXEL"
    )
    _handlers.append((bpy.types.SpaceImageEditor, handle, "WINDOW"))
    # Always installed; it draws nothing unless the trim picker is open.
    handle = bpy.types.SpaceView3D.draw_handler_add(
        picker.draw_callback, (), "WINDOW", "POST_PIXEL"
    )
    _handlers.append((bpy.types.SpaceView3D, handle, "WINDOW"))


def unregister() -> None:
    while _handlers:
        space, handle, region_type = _handlers.pop()
        space.draw_handler_remove(handle, region_type)
    picker.close_picker()
    overlay.clear_cache()
    del bpy.types.WindowManager.turkey_overlay
    bpy.utils.unregister_class(TurkeyOverlaySettings)
