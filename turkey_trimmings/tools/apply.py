# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""The "Apply Trim" tool: click a region in the UV editor to fit the selected faces."""

import bpy

APPLY_TOOL_IDNAME = "turkey.apply_trim"


class TURKEY_TL_apply_trim(bpy.types.WorkSpaceTool):
    bl_space_type = "IMAGE_EDITOR"
    bl_context_mode = "UV"

    bl_idname = APPLY_TOOL_IDNAME
    bl_label = "Apply Trim"
    bl_description = (
        "Click a trim region to fit the selected faces into it.\n"
        "Select the faces in the 3D Viewport, then click a region on the sheet"
    )
    bl_icon = "ops.paint.vertex_color_fill"
    bl_keymap = (
        ("turkey.apply_region_at_cursor", {"type": "LEFTMOUSE", "value": "PRESS"}, None),
    )

    def draw_settings(context, layout, tool):
        props = tool.operator_properties("turkey.apply_region_at_cursor")
        layout.prop(props, "assign_material")
        layout.prop(props, "use_split_angle")
        sub = layout.row()
        sub.active = props.use_split_angle
        sub.prop(props, "split_angle", text="")
