# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

import unittest

from core.regions import (
    Rect,
    TileAxis,
    effective_tile_axis,
    pixel_rect,
    rect_problems,
    spans_axis,
)

SIZE_2K = (2048, 2048)
NO_IMAGE = (0, 0)


class TestTileAxisNumbers(unittest.TestCase):
    def test_numbers_are_permanent(self) -> None:
        # Stored in .blend files. Changing these loses user data.
        self.assertEqual({a.name: a.value for a in TileAxis}, {"NONE": 0, "U": 1, "V": 2})


class TestSpansAxis(unittest.TestCase):
    def test_full_height_strip_spans_v(self) -> None:
        strip = Rect(0.1, 0.0, 0.2, 1.0)
        self.assertTrue(spans_axis(strip, TileAxis.V, SIZE_2K))
        self.assertFalse(spans_axis(strip, TileAxis.U, SIZE_2K))

    def test_within_half_a_pixel_counts(self) -> None:
        strip = Rect(0.1, 0.4 / 2048, 0.2, 1.0 - 0.4 / 2048)
        self.assertTrue(spans_axis(strip, TileAxis.V, SIZE_2K))

    def test_more_than_half_a_pixel_short_does_not(self) -> None:
        strip = Rect(0.1, 0.0, 0.2, 1.0 - 1.0 / 2048)
        self.assertFalse(spans_axis(strip, TileAxis.V, SIZE_2K))

    def test_band_that_stops_part_way_does_not_span_u(self) -> None:
        band = Rect(0.3, 0.33, 1.0, 0.66)
        self.assertFalse(spans_axis(band, TileAxis.U, SIZE_2K))

    def test_none_axis_always_spans(self) -> None:
        self.assertTrue(spans_axis(Rect(0.4, 0.4, 0.5, 0.5), TileAxis.NONE, SIZE_2K))

    def test_without_pixel_grid_uses_uv_epsilon(self) -> None:
        self.assertTrue(spans_axis(Rect(0.0, 0.0, 0.99995, 1.0), TileAxis.U, NO_IMAGE))
        self.assertFalse(spans_axis(Rect(0.0, 0.0, 0.999, 1.0), TileAxis.U, NO_IMAGE))


class TestRectProblems(unittest.TestCase):
    def test_valid_region_has_no_problems(self) -> None:
        self.assertEqual(rect_problems(Rect(0.1, 0.1, 0.5, 0.3), TileAxis.NONE, SIZE_2K), [])

    def test_zero_area(self) -> None:
        problems = rect_problems(Rect(0.5, 0.1, 0.5, 0.3), TileAxis.NONE, SIZE_2K)
        self.assertEqual(len(problems), 1)
        self.assertIn("No area", problems[0])

    def test_inverted(self) -> None:
        self.assertTrue(rect_problems(Rect(0.6, 0.1, 0.5, 0.3), TileAxis.NONE, SIZE_2K))

    def test_outside_sheet(self) -> None:
        problems = rect_problems(Rect(0.5, 0.1, 1.2, 0.3), TileAxis.NONE, SIZE_2K)
        self.assertTrue(any("Outside" in p for p in problems))

    def test_tiling_band_that_does_not_span(self) -> None:
        problems = rect_problems(Rect(0.3, 0.33, 1.0, 0.66), TileAxis.U, SIZE_2K)
        self.assertEqual(len(problems), 1)
        self.assertIn("Can't tile in U", problems[0])

    def test_tiling_strip_that_spans(self) -> None:
        self.assertEqual(rect_problems(Rect(0.0, 0.33, 1.0, 0.66), TileAxis.U, SIZE_2K), [])


class TestEffectiveTileAxis(unittest.TestCase):
    def test_non_spanning_falls_back_to_none(self) -> None:
        band = Rect(0.3, 0.33, 1.0, 0.66)
        self.assertEqual(effective_tile_axis(band, TileAxis.U, SIZE_2K), TileAxis.NONE)

    def test_spanning_keeps_axis(self) -> None:
        strip = Rect(0.1, 0.0, 0.2, 1.0)
        self.assertEqual(effective_tile_axis(strip, TileAxis.V, SIZE_2K), TileAxis.V)


class TestPixelRect(unittest.TestCase):
    def test_converts_and_rounds(self) -> None:
        self.assertEqual(pixel_rect(Rect(0.25, 0.5, 0.75, 1.0), (1024, 512)), (256, 256, 768, 512))

    def test_no_grid(self) -> None:
        self.assertIsNone(pixel_rect(Rect(0.0, 0.0, 1.0, 1.0), NO_IMAGE))
