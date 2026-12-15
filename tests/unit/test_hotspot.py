# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

import math
import random
import unittest

from core.fit import aligned_size
from core.hotspot import (
    Candidate,
    choose_region,
    island_physical_size,
    match_cost,
    variation_tolerance,
)
from core.regions import TileAxis

SMALL = Candidate(0, (0.2, 0.2), TileAxis.NONE, True)
LARGE = Candidate(1, (1.0, 1.0), TileAxis.NONE, True)
TALL = Candidate(2, (0.5, 2.0), TileAxis.NONE, True)
STRIP_V = Candidate(3, (0.1, 2.0), TileAxis.V, True)
TALL_FIXED = Candidate(4, (0.5, 2.0), TileAxis.NONE, False)


class TestCost(unittest.TestCase):
    def test_exact_match_costs_nothing(self) -> None:
        self.assertAlmostEqual(match_cost((0.2, 0.2), SMALL), 0.0)

    def test_twice_and_half_cost_the_same(self) -> None:
        self.assertAlmostEqual(match_cost((0.4, 0.4), SMALL), match_cost((0.1, 0.1), SMALL))

    def test_rotation_considered_when_allowed(self) -> None:
        self.assertAlmostEqual(match_cost((2.0, 0.5), TALL), 0.0)

    def test_rotation_not_considered_when_not_allowed(self) -> None:
        self.assertGreater(match_cost((2.0, 0.5), TALL_FIXED), 1.0)
        self.assertAlmostEqual(match_cost((0.5, 2.0), TALL_FIXED), 0.0)

    def test_strip_only_cares_about_width_across(self) -> None:
        self.assertAlmostEqual(match_cost((0.1, 5.0), STRIP_V), 0.0)
        self.assertAlmostEqual(match_cost((0.1, 50.0), STRIP_V), 0.0)
        # Lying along U: rotation turns it to run along the strip.
        self.assertAlmostEqual(match_cost((5.0, 0.1), STRIP_V), 0.0)

    def test_strip_penalises_short_pieces(self) -> None:
        # 0.1 across but only 0.05 along: shorter than it is wide.
        self.assertAlmostEqual(
            match_cost((0.1, 0.05), Candidate(0, (0.1, 1), TileAxis.V, False)), math.log(2)
        )

    def test_zero_sizes_do_not_crash(self) -> None:
        self.assertTrue(math.isfinite(match_cost((0.0, 0.0), SMALL)))


class TestChoose(unittest.TestCase):
    def test_best_match_wins(self) -> None:
        rng = random.Random(0)
        for size, expected in (((0.2, 0.2), 0), ((1, 1), 1), ((0.5, 2), 2), ((0.1, 8), 3)):
            with self.subTest(size=size):
                self.assertEqual(choose_region(size, [SMALL, LARGE, TALL, STRIP_V], 0.0, rng), expected)

    def test_no_candidates(self) -> None:
        self.assertIsNone(choose_region((1, 1), [], 0.1, random.Random(0)))

    def test_near_equal_regions_are_varied(self) -> None:
        a = Candidate(0, (1.0, 1.0), TileAxis.NONE, True)
        b = Candidate(1, (1.05, 1.0), TileAxis.NONE, True)
        rng = random.Random(1)
        picks = {choose_region((1, 1), [a, b], variation_tolerance(0.1), rng) for _ in range(50)}
        self.assertEqual(picks, {0, 1})

    def test_no_variation_takes_strictly_better(self) -> None:
        a = Candidate(0, (1.0, 1.0), TileAxis.NONE, True)
        b = Candidate(1, (1.05, 1.0), TileAxis.NONE, True)
        rng = random.Random(1)
        picks = {choose_region((1, 1), [a, b], 0.0, rng) for _ in range(50)}
        self.assertEqual(picks, {0})

    def test_clearly_worse_regions_never_picked(self) -> None:
        rng = random.Random(2)
        picks = {choose_region((1, 1), [LARGE, SMALL], variation_tolerance(0.1), rng) for _ in range(50)}
        self.assertEqual(picks, {1})

    def test_same_seed_same_pick(self) -> None:
        a = Candidate(0, (1.0, 1.0), TileAxis.NONE, True)
        b = Candidate(1, (1.0, 1.0), TileAxis.NONE, True)
        first = [choose_region((1, 1), [a, b], 0.1, random.Random(n)) for n in range(20)]
        second = [choose_region((1, 1), [a, b], 0.1, random.Random(n)) for n in range(20)]
        self.assertEqual(first, second)


class TestPhysicalSize(unittest.TestCase):
    def test_scale_from_areas(self) -> None:
        # UVs 0.1 x 0.05 (area 0.005) for a 2 m x 1 m face (area 2): scale 20.
        size = island_physical_size((0.1, 0.05), 0.005, 2.0)
        self.assertAlmostEqual(size[0], 2.0)
        self.assertAlmostEqual(size[1], 1.0)

    def test_no_area(self) -> None:
        self.assertIsNone(island_physical_size((0.1, 0.1), 0.0, 1.0))
        self.assertIsNone(island_physical_size((0.1, 0.1), 0.01, 0.0))

    def test_aligned_size_of_rotated_rect(self) -> None:
        c, s = math.cos(0.3), math.sin(0.3)
        pts = [(u * c - v * s, u * s + v * c) for u, v in ((0, 0), (4, 0), (4, 1), (0, 1))]
        w, h = aligned_size(pts)
        self.assertAlmostEqual(w, 4.0)
        self.assertAlmostEqual(h, 1.0)

    def test_variation_tolerance(self) -> None:
        self.assertAlmostEqual(variation_tolerance(0.0), 0.0)
        self.assertAlmostEqual(variation_tolerance(0.1), math.log(1.1))
