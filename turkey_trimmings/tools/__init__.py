# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""WorkSpaceTools (toolbar tools) for the image and 3D viewport editors."""

import bpy

from .apply import TURKEY_TL_apply_trim
from .edit import TURKEY_TL_edit_regions_uv, TURKEY_TL_edit_regions_view

# (tool class, register_tool keyword arguments) pairs. Tools are registered with
# bpy.utils.register_tool rather than register_class.
_tools: tuple[tuple[type, dict], ...] = (
    (TURKEY_TL_apply_trim, {"separator": True}),
    (TURKEY_TL_edit_regions_uv, {}),
    (TURKEY_TL_edit_regions_view, {"separator": True}),
)


def register() -> None:
    for tool, kwargs in _tools:
        bpy.utils.register_tool(tool, **kwargs)


def unregister() -> None:
    for tool, _kwargs in reversed(_tools):
        bpy.utils.unregister_tool(tool)
