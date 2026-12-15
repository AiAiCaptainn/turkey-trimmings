# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Overlay geometry in UV space. Pure Python, no bpy or gpu."""

from dataclasses import dataclass, field

from .regions import Rect

Color = tuple[float, float, float, float]
Vec2 = tuple[float, float]

NO_ZONE_COLOR: Color = (0.75, 0.75, 0.75, 1.0)
PROBLEM_COLOR: Color = (1.0, 0.2, 0.2, 1.0)
ACTIVE_COLOR: Color = (1.0, 1.0, 1.0, 1.0)


@dataclass(frozen=True)
class RegionShape:
    """Everything the overlay needs to know about one region."""

    rect: Rect
    color: Color
    label: str
    is_active: bool = False
    has_problem: bool = False
    # False when the region's zone is hidden: nothing is drawn for it.
    shown: bool = True


@dataclass
class OverlayGeometry:
    """Vertex data in UV space, ready to upload as GPU batches."""

    fill_pos: list[Vec2] = field(default_factory=list)
    fill_color: list[Color] = field(default_factory=list)
    line_pos: list[Vec2] = field(default_factory=list)
    line_color: list[Color] = field(default_factory=list)
    active_pos: list[Vec2] = field(default_factory=list)


def rect_triangles(rect: Rect) -> list[Vec2]:
    """Two triangles covering the rect (6 vertices)."""
    a = (rect.u_min, rect.v_min)
    b = (rect.u_max, rect.v_min)
    c = (rect.u_max, rect.v_max)
    d = (rect.u_min, rect.v_max)
    return [a, b, c, a, c, d]


def rect_outline(rect: Rect) -> list[Vec2]:
    """The rect's four edges as line segments (8 vertices)."""
    a = (rect.u_min, rect.v_min)
    b = (rect.u_max, rect.v_min)
    c = (rect.u_max, rect.v_max)
    d = (rect.u_min, rect.v_max)
    return [a, b, b, c, c, d, d, a]


def build_geometry(shapes: list[RegionShape], fill_opacity: float) -> OverlayGeometry:
    geo = OverlayGeometry()
    for shape in shapes:
        if not shape.shown:
            continue
        r, g, b, _a = shape.color
        tris = rect_triangles(shape.rect)
        geo.fill_pos.extend(tris)
        geo.fill_color.extend([(r, g, b, fill_opacity)] * len(tris))

        outline = rect_outline(shape.rect)
        line_color = PROBLEM_COLOR if shape.has_problem else (r, g, b, 1.0)
        geo.line_pos.extend(outline)
        geo.line_color.extend([line_color] * len(outline))
        if shape.is_active:
            geo.active_pos.extend(outline)
    return geo


def label_box(
    region_px: Rect, text_size: tuple[float, float], padding: float, inset: float
) -> Rect | None:
    """Pixel rect of a label's backing box in the region's top-left corner, or None
    when the box plus padding doesn't fit inside the region.

    ``padding`` separates the box from the region's edges; ``inset`` separates the
    text from the box's edges.
    """
    box_w = text_size[0] + 2 * inset
    box_h = text_size[1] + 2 * inset
    if not label_fits((region_px.width, region_px.height), (box_w, box_h), padding):
        return None
    x0 = region_px.u_min + padding
    y1 = region_px.v_max - padding
    return Rect(x0, y1 - box_h, x0 + box_w, y1)


def label_fits(
    box_size: tuple[float, float], text_size: tuple[float, float], padding: float
) -> bool:
    """Whether text plus padding on every side fits inside a box (both in pixels)."""
    return (
        text_size[0] + 2 * padding <= box_size[0] and text_size[1] + 2 * padding <= box_size[1]
    )
