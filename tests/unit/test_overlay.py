# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

import unittest

from core.overlay import (
    PROBLEM_COLOR,
    RegionShape,
    build_geometry,
    label_box,
    label_fits,
    rect_outline,
    rect_triangles,
)
from core.regions import Rect

RECT = Rect(0.25, 0.5, 0.75, 1.0)
IRON = (0.9, 0.5, 0.2, 1.0)


class TestPrimitives(unittest.TestCase):
    def test_triangles_cover_corners(self) -> None:
        tris = rect_triangles(RECT)
        self.assertEqual(len(tris), 6)
        self.assertEqual(set(tris), {(0.25, 0.5), (0.75, 0.5), (0.75, 1.0), (0.25, 1.0)})

    def test_outline_is_closed_loop_of_segments(self) -> None:
        lines = rect_outline(RECT)
        self.assertEqual(len(lines), 8)
        # Each segment starts where the previous one ended, and the last returns home.
        for i in range(0, 8, 2):
            self.assertEqual(lines[i + 1], lines[(i + 2) % 8])


class TestBuildGeometry(unittest.TestCase):
    def test_fill_uses_zone_color_with_opacity(self) -> None:
        geo = build_geometry([RegionShape(RECT, IRON, "Strip")], 0.15)
        self.assertEqual(len(geo.fill_pos), 6)
        self.assertEqual(set(geo.fill_color), {(0.9, 0.5, 0.2, 0.15)})
        self.assertEqual(set(geo.line_color), {IRON})
        self.assertEqual(geo.active_pos, [])

    def test_problem_outline_is_red(self) -> None:
        geo = build_geometry([RegionShape(RECT, IRON, "Bad", has_problem=True)], 0.15)
        self.assertEqual(set(geo.line_color), {PROBLEM_COLOR})

    def test_active_region_gets_highlight(self) -> None:
        shapes = [
            RegionShape(RECT, IRON, "A"),
            RegionShape(Rect(0, 0, 0.1, 0.1), IRON, "B", is_active=True),
        ]
        geo = build_geometry(shapes, 0.15)
        self.assertEqual(len(geo.fill_pos), 12)
        self.assertEqual(geo.active_pos, rect_outline(Rect(0, 0, 0.1, 0.1)))

    def test_hidden_shapes_draw_nothing(self) -> None:
        shapes = [
            RegionShape(RECT, IRON, "Shown"),
            RegionShape(Rect(0, 0, 0.1, 0.1), IRON, "Hidden", is_active=True, shown=False),
        ]
        geo = build_geometry(shapes, 0.15)
        self.assertEqual(geo.fill_pos, rect_triangles(RECT))
        self.assertEqual(geo.line_pos, rect_outline(RECT))
        self.assertEqual(geo.active_pos, [])

    def test_empty(self) -> None:
        geo = build_geometry([], 0.15)
        self.assertEqual((geo.fill_pos, geo.line_pos, geo.active_pos), ([], [], []))


class TestLabelBox(unittest.TestCase):
    REGION = Rect(100, 50, 300, 250)  # pixels

    def test_box_in_top_left_corner(self) -> None:
        box = label_box(self.REGION, (60, 12), padding=4, inset=3)
        self.assertEqual(box, Rect(104, 228, 170, 246))

    def test_box_wraps_text_with_inset(self) -> None:
        box = label_box(self.REGION, (60, 12), padding=4, inset=3)
        self.assertEqual((box.width, box.height), (66, 18))

    def test_none_when_box_does_not_fit(self) -> None:
        self.assertIsNone(label_box(Rect(0, 0, 70, 100), (60, 12), padding=4, inset=3))
        self.assertIsNone(label_box(Rect(0, 0, 300, 25), (60, 12), padding=4, inset=3))

    def test_exact_fit(self) -> None:
        self.assertIsNotNone(label_box(Rect(0, 0, 74, 26), (60, 12), padding=4, inset=3))


class TestLabelFits(unittest.TestCase):
    def test_fits(self) -> None:
        self.assertTrue(label_fits((100, 30), (60, 12), 4))

    def test_too_narrow(self) -> None:
        self.assertFalse(label_fits((60, 30), (60, 12), 4))

    def test_too_short(self) -> None:
        self.assertFalse(label_fits((100, 15), (60, 12), 4))
