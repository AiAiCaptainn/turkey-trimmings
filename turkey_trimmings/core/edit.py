# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Interactive region editing: hit testing, dragging and snapping. Pure Python, no bpy.

Hit testing works in region pixels (what the user sees). Dragging and snapping work in
UV space; snapping distances are given in UV, converted from pixels by the caller.
"""

from dataclasses import dataclass, field

from .regions import Rect

LEFT, RIGHT, BOTTOM, TOP = "L", "R", "B", "T"


@dataclass(frozen=True)
class Hit:
    """What a click landed on. ``sides`` is empty for INSIDE (move)."""

    kind: str  # "CORNER", "EDGE" or "INSIDE"
    index: int
    sides: frozenset[str] = field(default_factory=frozenset)


def _sides_near(rect: Rect, x: float, y: float, tol: float) -> set[str]:
    sides: set[str] = set()
    within_v = rect.v_min - tol <= y <= rect.v_max + tol
    within_u = rect.u_min - tol <= x <= rect.u_max + tol
    if within_v and abs(x - rect.u_min) <= tol:
        sides.add(LEFT)
    elif within_v and abs(x - rect.u_max) <= tol:
        sides.add(RIGHT)
    if within_u and abs(y - rect.v_min) <= tol:
        sides.add(BOTTOM)
    elif within_u and abs(y - rect.v_max) <= tol:
        sides.add(TOP)
    return sides


def hit_test(
    rects_px: list[Rect], active: int | None, x: float, y: float, tolerance: float
) -> Hit | None:
    """Find what (x, y) in pixels is on.

    Handles (corners and edges) win over insides, so edges shared by neighbours can be
    grabbed. Among handles, the active region comes first, then smaller regions. Among
    insides, the smallest region containing the point wins.
    """
    order = sorted(range(len(rects_px)), key=lambda i: (i != active, _area(rects_px[i])))
    for index in order:
        sides = _sides_near(rects_px[index], x, y, tolerance)
        if sides:
            kind = "CORNER" if len(sides) == 2 else "EDGE"
            return Hit(kind, index, frozenset(sides))
    inside = [i for i in order if _contains(rects_px[i], x, y)]
    if inside:
        return Hit("INSIDE", min(inside, key=lambda i: _area(rects_px[i])))
    return None


def _contains(rect: Rect, x: float, y: float) -> bool:
    return rect.u_min <= x <= rect.u_max and rect.v_min <= y <= rect.v_max


def _area(rect: Rect) -> float:
    return max(rect.width, 0.0) * max(rect.height, 0.0)


def normalized(rect: Rect) -> Rect:
    """The same rectangle with min <= max on both axes (dragging an edge past the
    opposite one flips the rectangle rather than inverting it)."""
    return Rect(
        min(rect.u_min, rect.u_max),
        min(rect.v_min, rect.v_max),
        max(rect.u_min, rect.u_max),
        max(rect.v_min, rect.v_max),
    )


def clamp_unit(value: float) -> float:
    return min(max(value, 0.0), 1.0)


def snap_value(value: float, step: float, targets: list[float], threshold: float) -> float:
    """Snap to the nearest target within ``threshold``, else to the grid ``step``
    (no grid when step <= 0)."""
    best = None
    best_dist = threshold
    for target in targets:
        dist = abs(value - target)
        if dist <= best_dist:
            best, best_dist = target, dist
    if best is not None:
        return best
    if step > 0:
        return round(value / step) * step
    return value


def _snap_offset(lo: float, hi: float, step: float, targets: list[float], threshold: float):
    """Offset that snaps a moving span [lo, hi] by whichever end is closest to a target,
    else the offset that puts ``lo`` on the grid."""
    best = None
    for end in (lo, hi):
        for target in targets:
            offset = target - end
            if abs(offset) <= threshold and (best is None or abs(offset) < abs(best)):
                best = offset
    if best is not None:
        return best
    if step > 0:
        return round(lo / step) * step - lo
    return 0.0


@dataclass(frozen=True)
class Snapping:
    """Snapping settings in UV units, per axis."""

    step_u: float = 0.0
    step_v: float = 0.0
    targets_u: tuple[float, ...] = ()
    targets_v: tuple[float, ...] = ()
    threshold_u: float = 0.0
    threshold_v: float = 0.0


def move_rect(original: Rect, du: float, dv: float, snap: Snapping) -> Rect:
    """Move without resizing, snapped, and kept inside the sheet."""
    u0, v0 = original.u_min + du, original.v_min + dv
    w, h = original.width, original.height
    u0 += _snap_offset(u0, u0 + w, snap.step_u, list(snap.targets_u), snap.threshold_u)
    v0 += _snap_offset(v0, v0 + h, snap.step_v, list(snap.targets_v), snap.threshold_v)
    u0 = min(max(u0, 0.0), max(1.0 - w, 0.0))
    v0 = min(max(v0, 0.0), max(1.0 - h, 0.0))
    return Rect(u0, v0, u0 + w, v0 + h)


def resize_rect(
    original: Rect, sides: frozenset[str], du: float, dv: float, snap: Snapping
) -> Rect:
    """Move the given sides by (du, dv), snapped and clamped to the sheet."""
    u_min, v_min, u_max, v_max = original.u_min, original.v_min, original.u_max, original.v_max

    def place(value: float, step: float, targets: tuple[float, ...], threshold: float) -> float:
        return clamp_unit(snap_value(value, step, list(targets), threshold))

    if LEFT in sides:
        u_min = place(u_min + du, snap.step_u, snap.targets_u, snap.threshold_u)
    if RIGHT in sides:
        u_max = place(u_max + du, snap.step_u, snap.targets_u, snap.threshold_u)
    if BOTTOM in sides:
        v_min = place(v_min + dv, snap.step_v, snap.targets_v, snap.threshold_v)
    if TOP in sides:
        v_max = place(v_max + dv, snap.step_v, snap.targets_v, snap.threshold_v)
    return normalized(Rect(u_min, v_min, u_max, v_max))


def edge_targets(
    rects: list[Rect], exclude: int | None
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """U and V coordinates that edges snap to: every other region's edges and the
    sheet's own borders."""
    us = {0.0, 1.0}
    vs = {0.0, 1.0}
    for index, rect in enumerate(rects):
        if index == exclude:
            continue
        us.update((rect.u_min, rect.u_max))
        vs.update((rect.v_min, rect.v_max))
    return tuple(sorted(us)), tuple(sorted(vs))


def drag_snapping(
    image_size: tuple[int, int],
    grid_px: int,
    rects: list[Rect],
    exclude: int | None,
    snap_to_edges: bool,
    view_px_per_uv: tuple[float, float],
    snap_distance_px: float,
) -> Snapping:
    """Snapping for a drag: a grid of ``grid_px`` sheet pixels (no grid without an image)
    and, optionally, other regions' edges within ``snap_distance_px`` screen pixels."""
    width, height = image_size
    step_u = grid_px / width if width > 0 and grid_px > 0 else 0.0
    step_v = grid_px / height if height > 0 and grid_px > 0 else 0.0
    if not snap_to_edges:
        return Snapping(step_u, step_v)
    targets_u, targets_v = edge_targets(rects, exclude)
    scale_u, scale_v = view_px_per_uv
    return Snapping(
        step_u,
        step_v,
        targets_u,
        targets_v,
        snap_distance_px / scale_u if scale_u > 0 else 0.0,
        snap_distance_px / scale_v if scale_v > 0 else 0.0,
    )


def new_rect(u: float, v: float, du: float, dv: float, snap: Snapping) -> Rect:
    """The rectangle drawn by dragging from (u, v) by (du, dv), in any direction."""

    def place_u(value: float) -> float:
        return clamp_unit(snap_value(value, snap.step_u, list(snap.targets_u), snap.threshold_u))

    def place_v(value: float) -> float:
        return clamp_unit(snap_value(value, snap.step_v, list(snap.targets_v), snap.threshold_v))

    # Both corners follow the pointer, so a drag that starts off the sheet still ends
    # where the pointer is.
    return normalized(Rect(place_u(u), place_v(v), place_u(u + du), place_v(v + dv)))


def handle_points(rect: Rect) -> list[tuple[float, float]]:
    """Where the resize handles are drawn: the four corners and the edge midpoints."""
    u_mid = (rect.u_min + rect.u_max) / 2
    v_mid = (rect.v_min + rect.v_max) / 2
    return [
        (rect.u_min, rect.v_min),
        (rect.u_max, rect.v_min),
        (rect.u_max, rect.v_max),
        (rect.u_min, rect.v_max),
        (u_mid, rect.v_min),
        (rect.u_max, v_mid),
        (u_mid, rect.v_max),
        (rect.u_min, v_mid),
    ]


def _overlaps(a: Rect, b: Rect, eps: float = 1e-6) -> bool:
    return (
        a.u_min < b.u_max - eps
        and b.u_min < a.u_max - eps
        and a.v_min < b.v_max - eps
        and b.v_min < a.v_max - eps
    )


def place_beside(rect: Rect, others: list[Rect], eps: float = 1e-6) -> Rect:
    """Where a copy of ``rect`` goes: right next to it, trying right, left, above and
    below. The first spot that is on the sheet and overlaps no other region wins, else
    the first that is on the sheet, else the same place."""
    w, h = rect.width, rect.height
    spots = [
        Rect(rect.u_max, rect.v_min, rect.u_max + w, rect.v_max),
        Rect(rect.u_min - w, rect.v_min, rect.u_min, rect.v_max),
        Rect(rect.u_min, rect.v_max, rect.u_max, rect.v_max + h),
        Rect(rect.u_min, rect.v_min - h, rect.u_max, rect.v_min),
    ]
    on_sheet = [
        s
        for s in spots
        if s.u_min >= -eps and s.v_min >= -eps and s.u_max <= 1 + eps and s.v_max <= 1 + eps
    ]
    for spot in on_sheet:
        if not any(_overlaps(spot, other) for other in others):
            return spot
    return on_sheet[0] if on_sheet else rect


def copy_name(name: str, taken: set[str]) -> str:
    """Blender-style name for a copy: "Panel" -> "Panel.001", "Panel.001" -> "Panel.002"."""
    base = name
    stem, dot, suffix = name.rpartition(".")
    if dot and len(suffix) == 3 and suffix.isdigit():
        base = stem
    number = 1
    while f"{base}.{number:03d}" in taken:
        number += 1
    return f"{base}.{number:03d}"
