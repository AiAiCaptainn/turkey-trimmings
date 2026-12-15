# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

import unittest

from core.picker import MAX_ZOOM, MIN_ZOOM_SIZE, fit_sheet, uv_at, zoom_about
from core.regions import Rect


def as_tuple(rect: Rect) -> tuple:
    return tuple(round(c, 6) for c in (rect.u_min, rect.v_min, rect.u_max, rect.v_max))


class TestFitSheet(unittest.TestCase):
    def test_square_sheet_in_wide_area(self) -> None:
        self.assertEqual(as_tuple(fit_sheet(1000, 600, (1024, 1024), 50)), (250, 50, 750, 550))

    def test_wide_sheet_in_tall_area(self) -> None:
        rect = fit_sheet(600, 1000, (2048, 1024), 50)
        self.assertEqual(as_tuple(rect), (50, 375, 550, 625))

    def test_keeps_aspect_ratio(self) -> None:
        rect = fit_sheet(1920, 1080, (1024, 4096), 30)
        self.assertAlmostEqual(rect.width / rect.height, 0.25)

    def test_without_image_is_square(self) -> None:
        rect = fit_sheet(800, 400, (0, 0), 0)
        self.assertEqual((rect.width, rect.height), (400, 400))

    def test_no_room(self) -> None:
        self.assertIsNone(fit_sheet(80, 400, (1024, 1024), 40))
        self.assertIsNone(fit_sheet(0, 0, (1024, 1024), 0))


class TestUvAt(unittest.TestCase):
    SHEET = Rect(100, 200, 500, 400)

    def test_inside(self) -> None:
        self.assertEqual(uv_at(self.SHEET, 200, 350), (0.25, 0.75))

    def test_corners_count(self) -> None:
        self.assertEqual(uv_at(self.SHEET, 100, 200), (0.0, 0.0))
        self.assertEqual(uv_at(self.SHEET, 500, 400), (1.0, 1.0))

    def test_outside(self) -> None:
        self.assertIsNone(uv_at(self.SHEET, 99, 300))
        self.assertIsNone(uv_at(self.SHEET, 300, 401))

    def test_degenerate_sheet(self) -> None:
        self.assertIsNone(uv_at(Rect(10, 10, 10, 50), 10, 20))


class TestZoom(unittest.TestCase):
    FITTED = Rect(0, 0, 400, 400)

    def test_point_under_pointer_stays(self) -> None:
        zoomed = zoom_about(self.FITTED, self.FITTED, 2.0, 100, 300)
        self.assertEqual(as_tuple(zoomed), (-100, -300, 700, 500))
        self.assertEqual(uv_at(zoomed, 100, 300), uv_at(self.FITTED, 100, 300))

    def test_zoom_out_and_back(self) -> None:
        out = zoom_about(self.FITTED, self.FITTED, 0.5, 200, 200)
        back = zoom_about(out, self.FITTED, 2.0, 200, 200)
        self.assertEqual(as_tuple(back), as_tuple(self.FITTED))

    def test_limits(self) -> None:
        tiny = zoom_about(self.FITTED, self.FITTED, 0.001, 0, 0)
        self.assertAlmostEqual(tiny.width, MIN_ZOOM_SIZE)
        huge = zoom_about(self.FITTED, self.FITTED, 1000, 0, 0)
        self.assertAlmostEqual(huge.width, 400 * MAX_ZOOM)

    def test_keeps_aspect_ratio(self) -> None:
        wide = Rect(0, 0, 400, 100)
        zoomed = zoom_about(wide, wide, 1.5, 50, 50)
        self.assertAlmostEqual(zoomed.width / zoomed.height, 4.0)


if __name__ == "__main__":
    unittest.main()
