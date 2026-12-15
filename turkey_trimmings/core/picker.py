# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Layout of the 3D viewport trim picker: where the sheet is drawn and what is under
the pointer. Pure Python, no bpy. All rectangles here are in region pixels."""

from .regions import Rect

MIN_ZOOM_SIZE = 64.0
MAX_ZOOM = 16.0


def fit_sheet(
    area_w: float, area_h: float, image_size: tuple[int, int], margin: float
) -> Rect | None:
    """The largest rectangle with the image's aspect ratio that fits in the area, inset
    by ``margin`` on every side and centred. A sheet without an image is drawn square.
    None when there is no room."""
    avail_w, avail_h = area_w - 2 * margin, area_h - 2 * margin
    if avail_w <= 0 or avail_h <= 0:
        return None
    img_w, img_h = image_size
    aspect = img_w / img_h if img_w > 0 and img_h > 0 else 1.0
    width = min(avail_w, avail_h * aspect)
    height = width / aspect
    x0 = (area_w - width) / 2
    y0 = (area_h - height) / 2
    return Rect(x0, y0, x0 + width, y0 + height)


def zoom_about(sheet: Rect, fitted: Rect, factor: float, x: float, y: float) -> Rect:
    """Scale the drawn sheet by ``factor`` keeping the point (x, y) where it is. The size
    stays between a small minimum and ``MAX_ZOOM`` times the fitted size."""
    width = sheet.width * factor
    max_w = fitted.width * MAX_ZOOM
    min_w = min(MIN_ZOOM_SIZE, fitted.width)
    width = min(max(width, min_w), max_w)
    if sheet.width <= 0:
        return sheet
    scale = width / sheet.width
    return Rect(
        x + (sheet.u_min - x) * scale,
        y + (sheet.v_min - y) * scale,
        x + (sheet.u_max - x) * scale,
        y + (sheet.v_max - y) * scale,
    )


def uv_at(sheet: Rect, x: float, y: float) -> tuple[float, float] | None:
    """UV coordinates under the pixel (x, y), or None when it is off the sheet."""
    if sheet.width <= 0 or sheet.height <= 0:
        return None
    u = (x - sheet.u_min) / sheet.width
    v = (y - sheet.v_min) / sheet.height
    if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0):
        return None
    return u, v
