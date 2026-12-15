# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Draws the 3D viewport trim picker: the sheet image and its regions over the view.

The picker operator owns the state below and changes it with open_picker, update and
close_picker. The draw callback only reads it. Areas and regions are remembered by
pointer value, never as RNA references.
"""

import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from ..core.overlay import rect_outline, rect_triangles
from ..core.regions import Rect
from ..props.access import active_sheet, image_size
from .overlay import draw_regions, region_shapes

DIM_COLOR = (0.0, 0.0, 0.0, 0.45)
BACKDROP_COLOR = (0.1, 0.1, 0.1, 1.0)
NO_IMAGE_COLOR = (0.3, 0.3, 0.3, 1.0)
HOVER_FILL = (1.0, 1.0, 1.0, 0.25)
HOVER_OUTLINE = (1.0, 0.85, 0.3, 1.0)
HOVER_LINE_WIDTH = 3.0
BACKDROP_PX = 4.0

_state: dict = {"region": None, "sheet_rect": None, "hover": None}


def open_picker(region: bpy.types.Region, sheet_rect: Rect) -> None:
    _state.update(region=region.as_pointer(), sheet_rect=sheet_rect, hover=None)


def update(sheet_rect: Rect, hover: int | None) -> None:
    _state.update(sheet_rect=sheet_rect, hover=hover)


def close_picker() -> None:
    _state.update(region=None, sheet_rect=None, hover=None)


def is_open() -> bool:
    return _state["region"] is not None


def _fill(rects: list[Rect], color) -> None:
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    verts = [vert for rect in rects for vert in rect_triangles(rect)]
    batch = batch_for_shader(shader, "TRIS", {"pos": verts})
    shader.uniform_float("color", color)
    batch.draw(shader)


def _draw_image(image, rect: Rect) -> None:
    # from_image hands back Blender's own texture for the image, in scene linear space.
    texture = gpu.texture.from_image(image)
    shader = gpu.shader.from_builtin("IMAGE_SCENE_LINEAR_TO_REC709_SRGB")
    corners = [(x, y, 0.0) for x, y in rect_triangles(rect)]
    uvs = rect_triangles(Rect(0.0, 0.0, 1.0, 1.0))
    batch = batch_for_shader(shader, "TRIS", {"pos": corners, "texCoord": uvs})
    shader.bind()
    shader.uniform_sampler("image", texture)
    batch.draw(shader)


def _draw_hover(rect_px: Rect, region, ui_scale: float) -> None:
    _fill([rect_px], HOVER_FILL)
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    batch = batch_for_shader(shader, "LINES", {"pos": rect_outline(rect_px)})
    shader.bind()
    shader.uniform_float("viewportSize", (region.width, region.height))
    shader.uniform_float("lineWidth", HOVER_LINE_WIDTH * ui_scale)
    shader.uniform_float("color", HOVER_OUTLINE)
    batch.draw(shader)


def draw_callback() -> None:
    region_ptr = _state["region"]
    if region_ptr is None:
        return
    context = bpy.context
    region = context.region
    if region is None or region.as_pointer() != region_ptr:
        return
    sheet = active_sheet(context)
    rect = _state["sheet_rect"]
    if sheet is None or rect is None:
        return

    ui_scale = context.preferences.system.ui_scale
    pad = BACKDROP_PX * ui_scale
    gpu.state.blend_set("ALPHA")
    _fill([Rect(0.0, 0.0, region.width, region.height)], DIM_COLOR)
    backdrop = Rect(rect.u_min - pad, rect.v_min - pad, rect.u_max + pad, rect.v_max + pad)
    _fill([backdrop], BACKDROP_COLOR)
    if sheet.image is not None and image_size(sheet) != (0, 0):
        _draw_image(sheet.image, rect)
    else:
        _fill([rect], NO_IMAGE_COLOR)
    gpu.state.blend_set("NONE")

    shapes = region_shapes(sheet)
    transform = (rect.u_min, rect.v_min, rect.width, rect.height)
    settings = context.window_manager.turkey_overlay
    to_px = draw_regions(shapes, settings, transform, region, ui_scale)

    hover = _state["hover"]
    if hover is not None and hover < len(shapes):
        shape = shapes[hover].rect
        x0, y0 = to_px(shape.u_min, shape.v_min)
        x1, y1 = to_px(shape.u_max, shape.v_max)
        gpu.state.blend_set("ALPHA")
        _draw_hover(Rect(x0, y0, x1, y1), region, ui_scale)
        gpu.state.blend_set("NONE")
