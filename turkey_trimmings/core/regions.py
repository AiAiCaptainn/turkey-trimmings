# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Region rectangles: validation and pixel conversion. Pure Python, no bpy."""

from dataclasses import dataclass
from enum import IntEnum

# Tolerance used when there is no pixel grid (no image, or its file is missing).
UV_EPSILON = 1e-4


class TileAxis(IntEnum):
    """Mirrors the stored tile_axis enum numbers. Never renumber."""

    NONE = 0
    U = 1
    V = 2


@dataclass(frozen=True)
class Rect:
    """An axis-aligned rectangle in normalised 0-1 UV space."""

    u_min: float
    v_min: float
    u_max: float
    v_max: float

    @property
    def width(self) -> float:
        return self.u_max - self.u_min

    @property
    def height(self) -> float:
        return self.v_max - self.v_min


def has_pixel_grid(image_size: tuple[int, int]) -> bool:
    return image_size[0] > 0 and image_size[1] > 0


def tolerance(image_size: tuple[int, int]) -> tuple[float, float]:
    """Half a pixel on each axis, or UV_EPSILON when there is no pixel grid."""
    if not has_pixel_grid(image_size):
        return (UV_EPSILON, UV_EPSILON)
    return (0.5 / image_size[0], 0.5 / image_size[1])


def spans_axis(rect: Rect, axis: TileAxis, image_size: tuple[int, int]) -> bool:
    """Whether the rect covers the whole sheet along an axis, so UV overflow wraps into it."""
    tol_u, tol_v = tolerance(image_size)
    if axis == TileAxis.U:
        return rect.u_min <= tol_u and rect.u_max >= 1.0 - tol_u
    if axis == TileAxis.V:
        return rect.v_min <= tol_v and rect.v_max >= 1.0 - tol_v
    return True


def rect_problems(rect: Rect, tile_axis: TileAxis, image_size: tuple[int, int]) -> list[str]:
    """User-facing descriptions of everything wrong with a region. Empty when valid."""
    problems: list[str] = []
    tol_u, tol_v = tolerance(image_size)
    if rect.width < tol_u or rect.height < tol_v:
        problems.append("No area: max must exceed min")
    if min(rect.u_min, rect.v_min) < 0.0 or max(rect.u_max, rect.v_max) > 1.0:
        problems.append("Outside the sheet")
    if tile_axis == TileAxis.U and not spans_axis(rect, TileAxis.U, image_size):
        problems.append("Can't tile in U: not full width")
    if tile_axis == TileAxis.V and not spans_axis(rect, TileAxis.V, image_size):
        problems.append("Can't tile in V: not full height")
    return problems


def effective_tile_axis(rect: Rect, tile_axis: TileAxis, image_size: tuple[int, int]) -> TileAxis:
    """The tiling the fitter actually uses: NONE when the rect can't tile along its axis."""
    if tile_axis != TileAxis.NONE and not spans_axis(rect, tile_axis, image_size):
        return TileAxis.NONE
    return tile_axis


def pixel_rect(rect: Rect, image_size: tuple[int, int]) -> tuple[int, int, int, int] | None:
    """(x_min, y_min, x_max, y_max) in pixels, or None when there is no pixel grid."""
    if not has_pixel_grid(image_size):
        return None
    w, h = image_size
    return (
        round(rect.u_min * w),
        round(rect.v_min * h),
        round(rect.u_max * w),
        round(rect.v_max * h),
    )
