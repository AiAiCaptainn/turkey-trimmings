# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""The "Edit Trim Regions" tool: move, resize and draw regions on the overlay.

Blender keeps one toolbar per image editor mode, so the tool is registered once for the
UV Editor and once for the plain Image Editor (View mode). Both share one idname.
"""

import bpy

EDIT_TOOL_IDNAME = "turkey.edit_regions"


class _EditRegionsTool:
    bl_space_type = "IMAGE_EDITOR"
    bl_idname = EDIT_TOOL_IDNAME
    bl_label = "Edit Trim Regions"
    bl_description = (
        "Drag trim regions to move them, or their edges and corners to resize them.\n"
        "Drag on empty space, or Shift-drag anywhere, to draw a new region. "
        "Shift+D duplicates the active region, X or Delete removes it"
    )
    bl_icon = "ops.gpencil.primitive_box"
    bl_keymap = (
        ("turkey.drag_region", {"type": "LEFTMOUSE", "value": "PRESS"}, None),
        (
            "turkey.drag_region",
            {"type": "LEFTMOUSE", "value": "PRESS", "shift": True},
            {"properties": [("new_region", True)]},
        ),
        ("turkey.duplicate_region", {"type": "D", "value": "PRESS", "shift": True}, None),
        ("turkey.remove_region", {"type": "X", "value": "PRESS"}, None),
        ("turkey.remove_region", {"type": "DEL", "value": "PRESS"}, None),
    )

    def draw_settings(context, layout, tool):
        props = tool.operator_properties("turkey.drag_region")
        layout.prop(props, "snap_to_edges")
        layout.prop(props, "grid_px")


class TURKEY_TL_edit_regions_uv(_EditRegionsTool, bpy.types.WorkSpaceTool):
    bl_context_mode = "UV"


class TURKEY_TL_edit_regions_view(_EditRegionsTool, bpy.types.WorkSpaceTool):
    bl_context_mode = "VIEW"
