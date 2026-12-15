# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Automatic hotspotting: choosing the best region for each island. Pure Python, no bpy.

Sizes are physical (scene units). An island's size is measured along its aligned axes
(see ``core.fit.aligned_size``); a region's size is its UV size times the sheet's
physical size.

Cost of a region for an island, per orientation the region allows:

* non-tiling: ``|log(iw / rw)| + |log(ih / rh)|``: how much the island would be
  stretched on each axis, so it covers both shape and texel density. Log ratios make
  "twice as big" and "half as big" equally bad.
* tiling: only the width across the strip has to match, ``|log(across_i / across_r)|``,
  plus a penalty when the island is shorter along the strip than it is across, so that
  strips are preferred for elongated islands.

The best region wins. Regions within ``tolerance`` of the best cost count as equally
good, and one of them is picked at random so repeated pieces vary.
"""

import math
import random
from dataclasses import dataclass

from .regions import TileAxis

MIN_SIZE = 1e-9


@dataclass(frozen=True)
class Candidate:
    """A region that hotspotting may choose."""

    index: int
    size: tuple[float, float]  # physical width, height
    tile_axis: TileAxis
    allow_rotate: bool


def _log_ratio(a: float, b: float) -> float:
    return abs(math.log(max(a, MIN_SIZE) / max(b, MIN_SIZE)))


def _oriented_cost(w: float, h: float, candidate: Candidate) -> float:
    rw, rh = candidate.size
    if candidate.tile_axis == TileAxis.U:
        # Runs along U: height is across the strip, width is along it.
        return _log_ratio(h, rh) + max(0.0, math.log(max(h, MIN_SIZE) / max(w, MIN_SIZE)))
    if candidate.tile_axis == TileAxis.V:
        return _log_ratio(w, rw) + max(0.0, math.log(max(w, MIN_SIZE) / max(h, MIN_SIZE)))
    return _log_ratio(w, rw) + _log_ratio(h, rh)


def match_cost(island_size: tuple[float, float], candidate: Candidate) -> float:
    w, h = island_size
    cost = _oriented_cost(w, h, candidate)
    if candidate.allow_rotate:
        cost = min(cost, _oriented_cost(h, w, candidate))
    return cost


def variation_tolerance(variation: float) -> float:
    """Cost tolerance for a variation factor: 0.1 accepts regions that fit up to about
    10% worse than the best one."""
    return math.log1p(max(variation, 0.0))


def choose_region(
    island_size: tuple[float, float],
    candidates: list[Candidate],
    tolerance: float,
    rng: random.Random,
) -> int | None:
    """Region index for an island, or None if there are no candidates."""
    if not candidates:
        return None
    costs = [(match_cost(island_size, c), c.index) for c in candidates]
    best = min(cost for cost, _index in costs)
    near = sorted(index for cost, index in costs if cost <= best + tolerance + 1e-12)
    return rng.choice(near)


def island_physical_size(
    aligned_uv_size: tuple[float, float], uv_area: float, world_area: float
) -> tuple[float, float] | None:
    """Physical size of an island from its UV layout and its real surface area.

    The UV-to-world scale is ``sqrt(world_area / uv_area)``, which holds for any
    unwrap that doesn't stretch much. None when the island has no area.
    """
    if uv_area <= MIN_SIZE or world_area <= MIN_SIZE:
        return None
    scale = math.sqrt(world_area / uv_area)
    return (aligned_uv_size[0] * scale, aligned_uv_size[1] * scale)
