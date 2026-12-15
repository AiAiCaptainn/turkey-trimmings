# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""The 3D viewport trim picker: show the sheet over the view and click a region to fit
the selected faces into it, without opening a UV editor."""

import bmesh
import bpy
from bpy.props import IntProperty

from ..core.fit import region_at
from ..core.picker import fit_sheet, uv_at, zoom_about
from ..draw import picker as picker_draw
from ..props.access import active_sheet, image_size, shown_regions
from .apply import apply_region
from .islands import IslandOptions, poll_edit_sheet

# Space kept free around the sheet, in pixels before UI scaling.
MARGIN_PX = 60.0
ZOOM_STEP = 1.25
HINT = "Click a region to apply it, scroll to zoom, Esc or right click to cancel"


def window_region(area: bpy.types.Area) -> bpy.types.Region | None:
    """The area's main region; the largest one in Quad View."""
    regions = [r for r in area.regions if r.type == "WINDOW"]
    return max(regions, key=lambda r: r.width * r.height, default=None)


def has_selected_faces(obj: bpy.types.Object) -> bool:
    bm = bmesh.from_edit_mesh(obj.data)
    return any(face.select for face in bm.faces)


class TURKEY_OT_pick_region(IslandOptions, bpy.types.Operator):
    bl_idname = "turkey.pick_region"
    bl_label = "Pick trim region"
    bl_description = (
        "Show the trim sheet over the 3D Viewport and click a region to fit the "
        "selected faces into it"
    )
    bl_options = {"REGISTER", "UNDO"}

    region_index: IntProperty(name="Region", default=-1, min=-1, options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        if context.area is None or context.area.type != "VIEW_3D":
            cls.poll_message_set("Needs a 3D Viewport")
            return False
        return poll_edit_sheet(cls, context, active_sheet(context))

    def draw(self, context):
        self.draw_island_options(self.layout)

    def invoke(self, context, event):
        if not has_selected_faces(context.edit_object):
            self.report({"WARNING"}, "Select the faces to apply a trim to")
            return {"CANCELLED"}
        if picker_draw.is_open():
            return {"CANCELLED"}
        region = window_region(context.area)
        sheet = active_sheet(context)
        margin = MARGIN_PX * context.preferences.system.ui_scale
        fitted = None
        if region is not None:
            fitted = fit_sheet(region.width, region.height, image_size(sheet), margin)
        if fitted is None:
            self.report({"WARNING"}, "The 3D Viewport is too small to show the trim sheet")
            return {"CANCELLED"}

        self._fitted = fitted
        self._sheet_rect = fitted
        self._hover = None
        picker_draw.open_picker(region, fitted)
        self._update_hover(context, event)
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set(HINT)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def _mouse(self, context, event) -> tuple[float, float]:
        """The pointer in the picker region's pixels, whichever region the operator
        was started from (sidebar button, menu or shortcut)."""
        region = window_region(context.area)
        return event.mouse_x - region.x, event.mouse_y - region.y

    def _update_hover(self, context, event) -> None:
        sheet = active_sheet(context)
        uv = uv_at(self._sheet_rect, *self._mouse(context, event))
        hover = None
        if uv is not None:
            indices, rects = shown_regions(sheet)
            hit = region_at(rects, *uv)
            hover = None if hit is None else indices[hit]
        self._hover = hover
        picker_draw.update(self._sheet_rect, hover)
        text = None
        if hover is not None:
            text = f"Trim region: {sheet.regions[hover].name}"
        context.area.header_text_set(text)

    def modal(self, context, event):
        context.area.tag_redraw()
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self._close(context)
            return {"CANCELLED"}
        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            factor = ZOOM_STEP if event.type == "WHEELUPMOUSE" else 1 / ZOOM_STEP
            x, y = self._mouse(context, event)
            self._sheet_rect = zoom_about(self._sheet_rect, self._fitted, factor, x, y)
            self._update_hover(context, event)
            return {"RUNNING_MODAL"}
        if event.type == "MOUSEMOVE":
            self._update_hover(context, event)
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "PRESS":
            self._update_hover(context, event)
            x, y = self._mouse(context, event)
            on_sheet = uv_at(self._sheet_rect, x, y) is not None
            if self._hover is None:
                if on_sheet:
                    # Between regions: keep the picker open.
                    return {"RUNNING_MODAL"}
                self._close(context)
                return {"CANCELLED"}
            self.region_index = self._hover
            active_sheet(context).active_region_index = self._hover
            self._close(context)
            return self.execute(context)
        if event.type in {"MIDDLEMOUSE", "TRACKPADPAN", "TRACKPADZOOM"}:
            # Let the view be navigated behind the picker.
            return {"PASS_THROUGH"}
        return {"RUNNING_MODAL"}

    def _close(self, context) -> None:
        picker_draw.close_picker()
        context.area.header_text_set(None)
        context.workspace.status_text_set(None)
        context.area.tag_redraw()

    def execute(self, context):
        if self.region_index < 0:
            self.report({"WARNING"}, "Pick a region on the trim sheet")
            return {"CANCELLED"}
        result, level, message = apply_region(
            context, self.region_index, self.assign_material, self.island_split_angle()
        )
        self.report({level}, message)
        return result


classes = (TURKEY_OT_pick_region,)
