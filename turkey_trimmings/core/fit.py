# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Fitting UV islands into trim regions. Pure Python, no bpy.

An island is given as a list of faces, each face a list of (u, v) loop coordinates in
winding order. Fitting returns the same structure with new coordinates.

Steps (see docs/data-model.md, "Fitting into regions that don't tile"):
1. Un-mirror the island if it is mirrored and the region doesn't allow flipping.
2. Rotate it so its minimum-area bounding rectangle is axis-aligned (by at most 45°).
3. Rotate a further 90° if allowed and that lines the island's long axis up with the
   region's long axis (or with the tiling axis). "Long" means in real size: measured
   from the mesh's edge lengths when given, so UVs stretched by an earlier fit don't
   mislead it, and on the sheet's physical proportions.
4. Hotspotting only: turn 180°, mirror or shift along a strip, where the region allows.
5. Map its bounds onto the region: stretched to fill on both axes for a non-tiling
   region; for a tiling strip, fitted across the strip and scaled to the same real
   scale along it, so UVs may run past the region's end and wrap.
"""

import math
from dataclasses import dataclass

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


# A face whose UVs are this much smaller than its fair share of the island's UV area,
# for its real size, counts as collapsed. Ordinary unwraps stay far above this.
COLLAPSED_RATIO = 0.02


def _segments_cross(a: Vec2, b: Vec2, c: Vec2, d: Vec2) -> bool:
    """True when segments ab and cd cross at a point inside both (not just touching)."""

    def side(p: Vec2, q: Vec2, r: Vec2) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1, d2 = side(c, d, a), side(c, d, b)
    d3, d4 = side(a, b, c), side(a, b, d)
    return d1 * d2 < 0.0 and d3 * d4 < 0.0


def crosses_itself(face: list[Vec2]) -> bool:
    """True when the face's UV outline crosses over itself, like an hourglass."""
    count = len(face)
    for i in range(count):
        a, b = face[i], face[(i + 1) % count]
        # Neighbouring edges share a corner, so only compare edges at least two apart.
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue
            if _segments_cross(a, b, face[j], face[(j + 1) % count]):
                return True
    return False


def faces_to_unwrap(island: Island, face_areas: list[float]) -> list[int]:
    """Indices of the island's faces whose UVs can't be fitted as they are.

    ``face_areas`` are the faces' real (3D) areas. A face needs unwrapping when it has
    real area but its UVs are collapsed (for example the side faces an extrude
    creates, whose UVs lie on a line), turned over compared with the rest of the
    island, or crossing over themselves. An island with no UV area at all needs every
    face unwrapped. Faces with no real area are left alone: there is nothing to fix.
    """
    signed = [signed_area(face) for face in island]
    uv_total = sum(abs(area) for area in signed)
    if uv_total <= EPSILON:
        return list(range(len(island)))
    real_total = sum(face_areas)
    if real_total <= 0.0:
        return []
    # The winding most of the UV area has is the right one.
    positive = sum(area for area in signed if area > 0.0)
    good_sign = 1.0 if positive >= uv_total - positive else -1.0
    density = uv_total / real_total
    bad = []
    for index, (face, area, real) in enumerate(zip(island, signed, face_areas, strict=True)):
        if real <= EPSILON * real_total:
            continue
        if (
            area * good_sign < COLLAPSED_RATIO * density * real
            or (len(face) > 3 and crosses_itself(face))
        ):
            bad.append(index)
    return bad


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


def _fold_angle(angle: float) -> float:
    """Reduce an angle modulo 90° into (-45°, 45°]."""
    quarter = math.pi / 2
    folded = math.fmod(angle, quarter)
    if folded > quarter / 2:
        folded -= quarter
    elif folded <= -quarter / 2:
        folded += quarter
    return folded


EdgeLengths = list[list[float]]


@dataclass(frozen=True)
class Variation:
    """Random changes hotspotting makes so repeated pieces don't all look the same.
    Each one only applies where the region allows it."""

    turn: bool = False  # turn 180° (needs allow_rotate)
    flip: bool = False  # mirror (needs allow_flip)
    offset: float = 0.0  # 0-1 start point along a tiling strip


NO_VARIATION = Variation()


def axis_scales(island: Island, edge_lengths: EdgeLengths) -> tuple[float, float] | None:
    """Real length per UV unit along U and along V: (scale_u, scale_v).

    ``edge_lengths[f][i]`` is the 3D length of the edge from loop ``i`` to loop ``i + 1``
    of face ``f``. Each edge says ``length² ≈ a·du² + b·dv²``; a least squares fit gives
    ``a`` and ``b``. This recovers the island's true proportions even after its UVs
    were stretched along U or V (for example by fitting it into an earlier region).
    Falls back to one uniform scale when the edges can't tell the axes apart. None when
    there is nothing to measure.
    """
    s_uu = s_uv = s_vv = r_u = r_v = 0.0
    uv_sq = len_sq = 0.0
    for face, lengths in zip(island, edge_lengths, strict=True):
        count = len(face)
        for i, length in enumerate(lengths):
            (u0, v0), (u1, v1) = face[i], face[(i + 1) % count]
            du2, dv2, l2 = (u1 - u0) ** 2, (v1 - v0) ** 2, length * length
            s_uu += du2 * du2
            s_uv += du2 * dv2
            s_vv += dv2 * dv2
            r_u += l2 * du2
            r_v += l2 * dv2
            uv_sq += du2 + dv2
            len_sq += l2
    if uv_sq <= EPSILON or len_sq <= 0.0:
        return None
    det = s_uu * s_vv - s_uv * s_uv
    if det > 1e-12 * s_uu * s_vv:
        a = (r_u * s_vv - r_v * s_uv) / det
        b = (s_uu * r_v - s_uv * r_u) / det
        if a > 0.0 and b > 0.0:
            return math.sqrt(a), math.sqrt(b)
    uniform = math.sqrt(len_sq / uv_sq)
    return uniform, uniform


def _straighten(island: Island, allow_flip: bool) -> list[Vec2]:
    """Steps 1 and 2: un-mirror if needed, then rotate the bounding rectangle square."""
    points = [p for face in island for p in face]
    if is_mirrored(island) and not allow_flip:
        points = [(-u, v) for u, v in points]
    return _rotate_points(points, -alignment_angle(points))


def _as_island(points: list[Vec2], like: Island) -> Island:
    result: Island = []
    index = 0
    for face in like:
        result.append(points[index : index + len(face)])
        index += len(face)
    return result


def island_shape(
    island: Island, edge_lengths: EdgeLengths | None
) -> tuple[float, float] | None:
    """Real width and height of the straightened island (before any 90° turn), from its
    3D edge lengths. Without edge lengths, its UV size. None when it has no size."""
    if not island or not any(island):
        return None
    points = _straighten(island, allow_flip=True)
    bounds = _bounds(points)
    if edge_lengths is None:
        return (bounds.width, bounds.height)
    scales = axis_scales(_as_island(points, island), edge_lengths)
    if scales is None:
        return None
    return (bounds.width * scales[0], bounds.height * scales[1])


def _wants_long_u(target: Rect, tile_axis: TileAxis, sheet_size: tuple[float, float]) -> bool:
    if tile_axis == TileAxis.U:
        return True
    if tile_axis == TileAxis.V:
        return False
    # Compare real proportions: on a sheet that isn't square, UV proportions differ.
    return target.width * sheet_size[0] >= target.height * sheet_size[1]


def _map_axis(value: float, src_min: float, dst_min: float, scale: float) -> float:
    return dst_min + (value - src_min) * scale


def fit_island(
    island: Island,
    target: Rect,
    tile_axis: TileAxis,
    allow_rotate: bool,
    allow_flip: bool,
    *,
    edge_lengths: EdgeLengths | None = None,
    sheet_size: tuple[float, float] = (1.0, 1.0),
    variation: Variation = NO_VARIATION,
) -> Island:
    """Fit an island into ``target`` (already inset by any padding).

    ``edge_lengths`` (see ``axis_scales``) lets fitting use the island's real
    proportions rather than its current UV shape. ``sheet_size`` is the sheet's
    physical width and height, so a tiling strip keeps real proportions along its
    length on any sheet.
    """
    if not any(island):
        return island
    points = _straighten(island, allow_flip)
    scales = None
    if edge_lengths is not None:
        scales = axis_scales(_as_island(points, island), edge_lengths)
    scale_u, scale_v = scales or (1.0, 1.0)

    bounds = _bounds(points)
    real_w, real_h = bounds.width * scale_u, bounds.height * scale_v
    if allow_rotate and (real_w >= real_h) != _wants_long_u(target, tile_axis, sheet_size):
        if abs(real_w - real_h) > EPSILON:
            points = [(-v, u) for u, v in points]
            scale_u, scale_v = scale_v, scale_u
    if variation.turn and allow_rotate:
        points = [(-u, -v) for u, v in points]
    if variation.flip and allow_flip:
        points = [(-u, v) for u, v in points]
    bounds = _bounds(points)

    w, h = bounds.width, bounds.height
    sheet_w, sheet_h = sheet_size
    if tile_axis == TileAxis.V:
        su = target.width / w if w > EPSILON else 0.0
        # Same real scale along the strip as across it.
        sv = su * scale_v / scale_u * sheet_w / sheet_h if w > EPSILON else 0.0
        if w <= EPSILON and h > EPSILON:
            sv = target.width / h
    elif tile_axis == TileAxis.U:
        sv = target.height / h if h > EPSILON else 0.0
        su = sv * scale_u / scale_v * sheet_h / sheet_w if h > EPSILON else 0.0
        if h <= EPSILON and w > EPSILON:
            su = target.height / w
    else:
        su = target.width / w if w > EPSILON else 0.0
        sv = target.height / h if h > EPSILON else 0.0

    # A zero-size axis can't be stretched: centre it in the region instead.
    u_start = target.u_min if w > EPSILON else (target.u_min + target.u_max) / 2
    v_start = target.v_min if h > EPSILON else (target.v_min + target.v_max) / 2
    # Strips span the whole sheet, so shifting along them just wraps the texture.
    if tile_axis == TileAxis.V:
        v_start += variation.offset
    elif tile_axis == TileAxis.U:
        u_start += variation.offset

    mapped = [
        (
            _map_axis(u, bounds.u_min, u_start, su),
            _map_axis(v, bounds.v_min, v_start, sv),
        )
        for u, v in points
    ]
    return _as_island(mapped, island)
