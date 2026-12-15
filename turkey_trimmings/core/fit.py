# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Fitting UV islands into trim regions. Pure Python, no bpy.

An island is given as a list of faces, each face a list of (u, v) loop coordinates in
winding order. Fitting returns the same structure with new coordinates.

Steps (see docs/data-model.md, "Fitting into regions that don't tile"):
1. Un-mirror the island if it is mirrored and the region doesn't allow flipping.
2. Rotate it so its minimum-area bounding rectangle is axis-aligned (by at most 45°).
3. Rotate a further 90° if allowed and that lines the island's long axis up with the
   region's long axis (or with the tiling axis).
4. Map its bounds onto the region: stretched to fill on both axes for a non-tiling
   region; for a tiling strip, fitted across the strip and scaled uniformly along it,
   so UVs may run past the region's end and wrap.
"""

import math

from .regions import Rect, TileAxis

Vec2 = tuple[float, float]
Island = list[list[Vec2]]

EPSILON = 1e-9


def region_at(rects: list[Rect], u: float, v: float) -> int | None:
    """Index of the smallest rect containing (u, v), or None."""
    best: int | None = None
    best_area = math.inf
    for index, rect in enumerate(rects):
        if rect.u_min <= u <= rect.u_max and rect.v_min <= v <= rect.v_max:
            area = rect.width * rect.height
            if area < best_area:
                best, best_area = index, area
    return best


def inset_rect(rect: Rect, inset_u: float, inset_v: float, tile_axis: TileAxis) -> Rect:
    """Shrink a rect by padding on each side, except along the tiling axis, never past
    its centre."""
    if tile_axis == TileAxis.U:
        inset_u = 0.0
    elif tile_axis == TileAxis.V:
        inset_v = 0.0
    inset_u = min(inset_u, rect.width / 2)
    inset_v = min(inset_v, rect.height / 2)
    return Rect(
        rect.u_min + inset_u, rect.v_min + inset_v, rect.u_max - inset_u, rect.v_max - inset_v
    )


def signed_area(face: list[Vec2]) -> float:
    """Shoelace area: positive for counter-clockwise winding."""
    total = 0.0
    for i, (u0, v0) in enumerate(face):
        u1, v1 = face[(i + 1) % len(face)]
        total += u0 * v1 - u1 * v0
    return total / 2.0


def island_area(island: Island) -> float:
    """Unsigned total UV area. Near zero means the island has no usable UVs."""
    return sum(abs(signed_area(face)) for face in island)


def is_mirrored(island: Island) -> bool:
    return sum(signed_area(face) for face in island) < 0.0


def convex_hull(points: list[Vec2]) -> list[Vec2]:
    """Andrew's monotone chain. Counter-clockwise, without repeating the first point."""
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def cross(o: Vec2, a: Vec2, b: Vec2) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[Vec2] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[Vec2] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _rotate_points(points: list[Vec2], angle: float) -> list[Vec2]:
    c, s = math.cos(angle), math.sin(angle)
    return [(u * c - v * s, u * s + v * c) for u, v in points]


def _bounds(points: list[Vec2]) -> Rect:
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return Rect(min(us), min(vs), max(us), max(vs))


def alignment_angle(points: list[Vec2]) -> float:
    """Angle (radians, in (-pi/4, pi/4]) of the minimum-area bounding rectangle.
    Rotating the points by minus this angle makes that rectangle axis-aligned."""
    hull = convex_hull(points)
    if len(hull) < 2:
        return 0.0
    best_angle = 0.0
    best_area = math.inf
    for i, a in enumerate(hull):
        b = hull[(i + 1) % len(hull)]
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        bounds = _bounds(_rotate_points(hull, -angle))
        area = bounds.width * bounds.height
        # Prefer the smaller rotation when areas tie (e.g. an already aligned rect).
        folded = _fold_angle(angle)
        if area < best_area - EPSILON or (
            abs(area - best_area) <= EPSILON and abs(folded) < abs(best_angle)
        ):
            best_area = area
            best_angle = folded
    return best_angle


def aligned_size(points: list[Vec2]) -> tuple[float, float]:
    """Width and height of the points' minimum-area bounding rectangle, in the
    orientation ``fit_island`` straightens them to (before any 90° turn)."""
    if not points:
        return (0.0, 0.0)
    bounds = _bounds(_rotate_points(points, -alignment_angle(points)))
    return (bounds.width, bounds.height)


def _fold_angle(angle: float) -> float:
    """Reduce an angle modulo 90° into (-45°, 45°]."""
    quarter = math.pi / 2
    folded = math.fmod(angle, quarter)
    if folded > quarter / 2:
        folded -= quarter
    elif folded <= -quarter / 2:
        folded += quarter
    return folded


def _wants_long_u(target: Rect, tile_axis: TileAxis) -> bool:
    if tile_axis == TileAxis.U:
        return True
    if tile_axis == TileAxis.V:
        return False
    return target.width >= target.height


def _map_axis(value: float, src_min: float, dst_min: float, scale: float) -> float:
    return dst_min + (value - src_min) * scale


def fit_island(
    island: Island,
    target: Rect,
    tile_axis: TileAxis,
    allow_rotate: bool,
    allow_flip: bool,
) -> Island:
    """Fit an island into ``target`` (already inset by any padding)."""
    sizes = [len(face) for face in island]
    points = [p for face in island for p in face]
    if not points:
        return island

    if is_mirrored(island) and not allow_flip:
        points = [(-u, v) for u, v in points]

    points = _rotate_points(points, -alignment_angle(points))
    bounds = _bounds(points)
    if allow_rotate and (bounds.width >= bounds.height) != _wants_long_u(target, tile_axis):
        if abs(bounds.width - bounds.height) > EPSILON:
            points = [(-v, u) for u, v in points]
            bounds = _bounds(points)

    w, h = bounds.width, bounds.height
    if tile_axis == TileAxis.V:
        su = target.width / w if w > EPSILON else 0.0
        sv = su if w > EPSILON else (target.width / h if h > EPSILON else 0.0)
    elif tile_axis == TileAxis.U:
        sv = target.height / h if h > EPSILON else 0.0
        su = sv if h > EPSILON else (target.height / w if w > EPSILON else 0.0)
    else:
        su = target.width / w if w > EPSILON else 0.0
        sv = target.height / h if h > EPSILON else 0.0

    # A zero-size axis can't be stretched: centre it in the region instead.
    u_start = target.u_min if w > EPSILON else (target.u_min + target.u_max) / 2
    v_start = target.v_min if h > EPSILON else (target.v_min + target.v_max) / 2

    mapped = [
        (
            _map_axis(u, bounds.u_min, u_start, su),
            _map_axis(v, bounds.v_min, v_start, sv),
        )
        for u, v in points
    ]

    result: Island = []
    index = 0
    for size in sizes:
        result.append(mapped[index : index + size])
        index += size
    return result
