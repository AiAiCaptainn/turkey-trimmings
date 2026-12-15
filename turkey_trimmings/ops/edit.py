# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Edit regions by dragging them on the overlay: move, resize or draw new ones."""

import math

import bpy
from bpy.props import BoolProperty, IntProperty

from ..core.edit import (
    Hit,
    drag_snapping,
    hit_test,
    move_rect,
    new_rect,
    resize_rect,
)
from ..core.regions import UV_EPSILON, Rect, pixel_rect
from ..draw.overlay import visible_sheet
from ..props.access import (
    active_material,
    active_sheet,
    image_size,
    is_editable,
    region_rect,
    shown_regions,
    zone_by_uid,
)
from ..props.updates import tag_image_editors
from .sheet import add_region

# Screen distances, in pixels before UI scaling.
HANDLE_TOLERANCE_PX = 8.0
EDGE_SNAP_PX = 6.0

MOVE, RESIZE, CREATE = "MOVE", "RESIZE", "CREATE"

_CURSORS = {
    MOVE: "HAND_CLOSED",
    CREATE: "CROSSHAIR",
    "CORNER": "CROSSHAIR",
    "L": "SCROLL_X",
    "R": "SCROLL_X",
    "B": "SCROLL_Y",
    "T": "SCROLL_Y",
}


def view_transform(region: bpy.types.Region) -> tuple[float, float, float, float]:
    """(offset x, offset y, pixels per U, pixels per V) of the editor's UV-to-pixel map."""
    v2d = region.view2d
    ox, oy = v2d.view_to_region(0.0, 0.0, clip=False)
    ux, uy = v2d.view_to_region(1.0, 1.0, clip=False)
    return ox, oy, ux - ox, uy - oy


def rect_to_pixels(rect: Rect, transform: tuple[float, float, float, float]) -> Rect:
    ox, oy, su, sv = transform
    return Rect(
        ox + rect.u_min * su, oy + rect.v_min * sv, ox + rect.u_max * su, oy + rect.v_max * sv
    )


def set_region_rect(region, rect: Rect) -> None:
    region.uv_min = (rect.u_min, rect.v_min)
    region.uv_max = (rect.u_max, rect.v_max)


def describe_rect(name: str, rect: Rect, size: tuple[int, int]) -> str:
    """Header text while dragging: pixels when the sheet has an image, else UV."""
    px = pixel_rect(rect, size)
    if px is None:
        return (
            f"{name}: U {rect.u_min:.4f} to {rect.u_max:.4f}, "
            f"V {rect.v_min:.4f} to {rect.v_max:.4f}"
        )
    x0, y0, x1, y1 = px
    return f"{name}: {x0}, {y0} to {x1}, {y1} px ({x1 - x0} × {y1 - y0})"


def edit_sheet(context: bpy.types.Context):
    """The sheet to edit in this image editor, or None."""
    if not is_editable(active_material(context)):
        return None
    return visible_sheet(context.space_data, context.window_manager, active_sheet(context))


class TURKEY_OT_drag_region(bpy.types.Operator):
    bl_idname = "turkey.drag_region"
    bl_label = "Drag trim region"
    bl_description = (
        "Drag a region to move it, drag its edges or corners to resize it, "
        "or drag on empty space to draw a new region. Click a region to make it active"
    )
    bl_options = {"REGISTER", "UNDO"}

    new_region: BoolProperty(
        name="New region",
        description="Draw a new region, even when starting over an existing one",
        default=False,
        options={"SKIP_SAVE"},
    )
    snap_to_edges: BoolProperty(
        name="Snap to edges",
        description="Snap to the edges of other regions and of the sheet",
        default=True,
    )
    grid_px: IntProperty(
        name="Ctrl grid",
        description="While Ctrl is held, snap to a grid of this many sheet pixels",
        default=16,
        min=1,
        max=4096,
        subtype="PIXEL",
    )

    @classmethod
    def poll(cls, context):
        area, region = context.area, context.region
        if area is None or area.type != "IMAGE_EDITOR" or region is None:
            return False
        if region.type != "WINDOW":
            return False
        if edit_sheet(context) is None:
            cls.poll_message_set("Needs a trim sheet that is shown in this editor")
            return False
        return True

    def invoke(self, context, event):
        sheet = edit_sheet(context)
        transform = view_transform(context.region)
        x, y = event.mouse_region_x, event.mouse_region_y
        # Only shown regions can be grabbed. Hit test in their own list, then map back.
        indices, rects = shown_regions(sheet)
        rects_px = [rect_to_pixels(rect, transform) for rect in rects]
        active = sheet.active_region_index
        active = indices.index(active) if active in indices else None
        tolerance = HANDLE_TOLERANCE_PX * context.preferences.system.ui_scale
        hit = None if self.new_region else hit_test(rects_px, active, x, y, tolerance)
        if hit is not None:
            hit = Hit(hit.kind, indices[hit.index], hit.sides)

        self._start_px = (x, y)
        self._start_uv = tuple(context.region.view2d.region_to_view(x, y))
        self._previous_active = sheet.active_region_index
        self._dragging = False
        self._unhidden_zone = None
        self._setup(hit, sheet)
        if hit is not None:
            sheet.active_region_index = hit.index
            tag_image_editors(context)

        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def _setup(self, hit: Hit | None, sheet) -> None:
        if hit is None:
            self._mode, self._index, self._sides = CREATE, None, frozenset()
            self._original = None
            return
        self._mode = MOVE if hit.kind == "INSIDE" else RESIZE
        self._index, self._sides = hit.index, hit.sides
        self._original = region_rect(sheet.regions[hit.index])

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self._restore(context)
            self._finish(context)
            return {"CANCELLED"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self._release(context)
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE", "LEFT_CTRL", "RIGHT_CTRL"}:
            self._update(context, event)
        return {"RUNNING_MODAL"}

    def _update(self, context, event) -> None:
        sheet = active_sheet(context)
        x, y = event.mouse_region_x, event.mouse_region_y
        if not self._dragging:
            sx, sy = self._start_px
            if math.hypot(x - sx, y - sy) < context.preferences.inputs.drag_threshold_mouse:
                return
            self._start_drag(context, sheet)

        u, v = context.region.view2d.region_to_view(x, y)
        du, dv = u - self._start_uv[0], v - self._start_uv[1]
        transform = view_transform(context.region)
        indices, rects = shown_regions(sheet)
        # Snap to the other shown regions only; hidden ones can't be seen.
        targets = [rect for index, rect in zip(indices, rects, strict=True) if index != self._index]
        snap = drag_snapping(
            image_size(sheet),
            self.grid_px if event.ctrl else 1,
            targets,
            None,
            self.snap_to_edges,
            (abs(transform[2]), abs(transform[3])),
            EDGE_SNAP_PX * context.preferences.system.ui_scale,
        )
        if self._mode == MOVE:
            rect = move_rect(self._original, du, dv, snap)
        elif self._mode == RESIZE:
            rect = resize_rect(self._original, self._sides, du, dv, snap)
        else:
            rect = new_rect(self._start_uv[0], self._start_uv[1], du, dv, snap)

        region = sheet.regions[self._index]
        set_region_rect(region, rect)
        context.area.header_text_set(describe_rect(region.name, rect, image_size(sheet)))

    def _start_drag(self, context, sheet) -> None:
        self._dragging = True
        if self._mode == CREATE:
            region = add_region(sheet)
            self._index = len(sheet.regions) - 1
            zone = zone_by_uid(sheet, region.zone_uid)
            if zone is not None and not zone.show:
                # A new region in a hidden zone would vanish as it is drawn.
                zone.show = True
                self._unhidden_zone = zone.uid
            cursor = _CURSORS[CREATE]
        elif self._mode == MOVE:
            cursor = _CURSORS[MOVE]
        elif len(self._sides) == 2:
            cursor = _CURSORS["CORNER"]
        else:
            cursor = _CURSORS[next(iter(self._sides))]
        context.window.cursor_modal_set(cursor)
        context.workspace.status_text_set(
            "Release to confirm, Right click or Esc to cancel, Ctrl to snap to the grid"
        )

    def _release(self, context):
        sheet = active_sheet(context)
        if not self._dragging:
            self._finish(context)
            # A plain click: making a region active is the whole edit.
            return {"FINISHED"} if self._mode != CREATE else {"CANCELLED"}
        if self._mode == CREATE:
            rect = region_rect(sheet.regions[self._index])
            if rect.width <= UV_EPSILON or rect.height <= UV_EPSILON:
                self._restore(context)
                self._finish(context)
                self.report({"INFO"}, "Region too small, not added")
                return {"CANCELLED"}
        self._finish(context)
        return {"FINISHED"}

    def _restore(self, context) -> None:
        sheet = active_sheet(context)
        if self._mode == CREATE:
            if self._index is not None:
                sheet.regions.remove(self._index)
            zone = zone_by_uid(sheet, self._unhidden_zone or 0)
            if zone is not None:
                zone.show = False
        else:
            set_region_rect(sheet.regions[self._index], self._original)
        sheet.active_region_index = self._previous_active
        tag_image_editors(context)

    def _finish(self, context) -> None:
        context.area.header_text_set(None)
        context.workspace.status_text_set(None)
        if self._dragging:
            context.window.cursor_modal_restore()
        tag_image_editors(context)


classes = (TURKEY_OT_drag_region,)
