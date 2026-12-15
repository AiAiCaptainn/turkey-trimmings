# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Draws the active trim sheet's regions over the image / UV editor.

The callback runs in POST_PIXEL. Region geometry is built once in UV space and
cached as GPU batches; panning and zooming only change the matrix that maps UV
space to pixels, so batches are rebuilt only when the regions themselves change.
"""

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from ..core.overlay import (
    ACTIVE_COLOR,
    NO_ZONE_COLOR,
    RegionShape,
    build_geometry,
    label_box,
    rect_triangles,
)
from ..core.edit import handle_points
from ..core.regions import Rect, rect_problems
from ..props.access import (
    active_sheet,
    image_size,
    region_rect,
    region_tile_axis,
    uses_image,
    zone_by_uid,
)
from ..tools.edit import EDIT_TOOL_IDNAME

LINE_WIDTH = 1.5
ACTIVE_LINE_WIDTH = 3.0
LABEL_SIZE = 11
LABEL_PADDING = 4
LABEL_INSET = 3
LABEL_BOX_COLOR = (0.0, 0.0, 0.0, 0.6)
HANDLE_HALF_SIZE = 3.5
HANDLE_BORDER = 1.0
HANDLE_COLOR = (1.0, 1.0, 1.0, 1.0)
HANDLE_BORDER_COLOR = (0.0, 0.0, 0.0, 0.8)

# Batches are GPU resources: keep them only for as long as the regions are unchanged.
_cache: dict[str, object] = {"key": None, "batches": None}


def visible_sheet(space, window_manager, sheet):
    """The sheet to draw in this editor, or None. Plain objects in, so it is testable."""
    if space is None or sheet is None:
        return None
    if not space.overlay.show_overlays:
        return None
    if not window_manager.turkey_overlay.show_regions:
        return None
    # Over the sheet's own image, any other image its material uses (normal map, ...),
    # or an empty UV editor.
    image = space.image
    if image is not None and image != sheet.image and not uses_image(sheet.id_data, image):
        return None
    return sheet


def region_shapes(sheet) -> list[RegionShape]:
    size = image_size(sheet)
    shapes = []
    for index, region in enumerate(sheet.regions):
        rect = region_rect(region)
        zone = zone_by_uid(sheet, region.zone_uid)
        shapes.append(
            RegionShape(
                rect=rect,
                color=tuple(zone.color) if zone is not None else NO_ZONE_COLOR,
                label=region.name,
                is_active=index == sheet.active_region_index,
                has_problem=bool(rect_problems(rect, region_tile_axis(region), size)),
                shown=zone is None or zone.show,
            )
        )
    return shapes


def _build_batches(shapes: list[RegionShape], fill_opacity: float) -> dict:
    geo = build_geometry(shapes, fill_opacity)
    fill_shader = gpu.shader.from_builtin("FLAT_COLOR")
    line_shader = gpu.shader.from_builtin("POLYLINE_FLAT_COLOR")
    active_shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    batches = {}
    if geo.fill_pos:
        batches["fill"] = (
            fill_shader,
            batch_for_shader(fill_shader, "TRIS", {"pos": geo.fill_pos, "color": geo.fill_color}),
        )
        batches["lines"] = (
            line_shader,
            batch_for_shader(line_shader, "LINES", {"pos": geo.line_pos, "color": geo.line_color}),
        )
    if geo.active_pos:
        batches["active"] = (
            active_shader,
            batch_for_shader(active_shader, "LINES", {"pos": geo.active_pos}),
        )
    return batches


def _batches(shapes: list[RegionShape], fill_opacity: float) -> dict:
    key = (tuple(shapes), round(fill_opacity, 4))
    if _cache["key"] != key:
        _cache["batches"] = _build_batches(shapes, fill_opacity)
        _cache["key"] = key
    return _cache["batches"]


def clear_cache() -> None:
    _cache["key"] = None
    _cache["batches"] = None


def _draw_labels(shapes: list[RegionShape], to_px, ui_scale: float) -> None:
    """Names on dark backing boxes, so they read on light and dark sheets alike."""
    font = 0
    blf.size(font, LABEL_SIZE * ui_scale)
    padding = LABEL_PADDING * ui_scale
    inset = LABEL_INSET * ui_scale
    # Height of a full line, so boxes are the same height whatever the letters.
    line_h = blf.dimensions(font, "Hg")[1]

    placed: list[tuple[Rect, str]] = []
    for shape in shapes:
        if not shape.label or not shape.shown:
            continue
        x0, y0 = to_px(shape.rect.u_min, shape.rect.v_min)
        x1, y1 = to_px(shape.rect.u_max, shape.rect.v_max)
        text_w = blf.dimensions(font, shape.label)[0]
        box = label_box(Rect(x0, y0, x1, y1), (text_w, line_h), padding, inset)
        if box is not None:
            placed.append((box, shape.label))
    if not placed:
        return

    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    tris = [vert for box, _label in placed for vert in rect_triangles(box)]
    batch = batch_for_shader(shader, "TRIS", {"pos": tris})
    gpu.state.blend_set("ALPHA")
    shader.uniform_float("color", LABEL_BOX_COLOR)
    batch.draw(shader)
    gpu.state.blend_set("NONE")

    blf.color(font, 1.0, 1.0, 1.0, 1.0)
    # Baseline sits above the descender space that "Hg" includes.
    descent = line_h - blf.dimensions(font, "H")[1]
    for box, label in placed:
        blf.position(font, box.u_min + inset, box.v_min + inset + descent, 0)
        blf.draw(font, label)


def edit_tool_active(context) -> bool:
    """True when the Edit Trim Regions tool is the active tool of this image editor."""
    tool = context.workspace.tools.from_space_image_mode(context.space_data.mode, create=False)
    return tool is not None and tool.idname == EDIT_TOOL_IDNAME


def _draw_handles(rect: Rect, to_px, ui_scale: float) -> None:
    """Small squares on the active region's corners and edge midpoints. Few vertices, so
    they are built per draw rather than cached."""
    half = HANDLE_HALF_SIZE * ui_scale
    border = half + HANDLE_BORDER * ui_scale
    outer, inner = [], []
    for u, v in handle_points(rect):
        x, y = to_px(u, v)
        outer.extend(rect_triangles(Rect(x - border, y - border, x + border, y + border)))
        inner.extend(rect_triangles(Rect(x - half, y - half, x + half, y + half)))
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    for verts, color in ((outer, HANDLE_BORDER_COLOR), (inner, HANDLE_COLOR)):
        batch = batch_for_shader(shader, "TRIS", {"pos": verts})
        shader.uniform_float("color", color)
        batch.draw(shader)
    gpu.state.blend_set("NONE")


def draw_callback() -> None:
    context = bpy.context
    sheet = visible_sheet(context.space_data, context.window_manager, active_sheet(context))
    if sheet is None or not len(sheet.regions):
        return

    settings = context.window_manager.turkey_overlay
    region = context.region
    shapes = region_shapes(sheet)

    # UV space -> region pixels: view2d maps the 0-1 UV square onto the image.
    v2d = region.view2d
    ox, oy = v2d.view_to_region(0.0, 0.0, clip=False)
    ux, uy = v2d.view_to_region(1.0, 1.0, clip=False)
    ui_scale = context.preferences.system.ui_scale
    to_px = draw_regions(shapes, settings, (ox, oy, ux - ox, uy - oy), region, ui_scale)

    active = sheet.active_region_index
    if 0 <= active < len(shapes) and shapes[active].shown and edit_tool_active(context):
        _draw_handles(shapes[active].rect, to_px, ui_scale)


def draw_regions(shapes: list[RegionShape], settings, transform, region, ui_scale: float):
    """Draw region fills, outlines and labels. ``transform`` is (offset x, offset y,
    pixels per U, pixels per V). Returns the UV-to-pixel function it used."""
    ox, oy, scale_u, scale_v = transform
    batches = _batches(shapes, settings.fill_opacity)
    viewport = (region.width, region.height)

    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop():
        gpu.matrix.translate((ox, oy))
        gpu.matrix.scale((scale_u, scale_v))
        if "fill" in batches:
            shader, batch = batches["fill"]
            batch.draw(shader)
            shader, batch = batches["lines"]
            shader.bind()
            shader.uniform_float("viewportSize", viewport)
            shader.uniform_float("lineWidth", LINE_WIDTH)
            batch.draw(shader)
        if "active" in batches:
            shader, batch = batches["active"]
            shader.bind()
            shader.uniform_float("viewportSize", viewport)
            shader.uniform_float("lineWidth", ACTIVE_LINE_WIDTH)
            shader.uniform_float("color", ACTIVE_COLOR)
            batch.draw(shader)
    gpu.state.blend_set("NONE")

    def to_px(u, v):
        return (ox + u * scale_u, oy + v * scale_v)

    if settings.show_labels:
        _draw_labels(shapes, to_px, ui_scale)
    return to_px
