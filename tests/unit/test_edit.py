# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

import unittest

from core.edit import (
    BOTTOM,
    LEFT,
    RIGHT,
    TOP,
    Snapping,
    copy_name,
    drag_snapping,
    edge_targets,
    handle_points,
    hit_test,
    move_rect,
    new_rect,
    normalized,
    place_beside,
    resize_rect,
    snap_value,
)
from core.regions import Rect

NO_SNAP = Snapping()


def assert_rect(case: unittest.TestCase, actual: Rect, expected: tuple) -> None:
    for got, want in zip(
        (actual.u_min, actual.v_min, actual.u_max, actual.v_max), expected, strict=True
    ):
        case.assertAlmostEqual(got, want, places=9)


class TestHitTest(unittest.TestCase):
    # Pixel rects: a big one and a small one inside it.
    BIG = Rect(0, 0, 400, 200)
    SMALL = Rect(100, 50, 200, 150)

    def test_corner(self) -> None:
        hit = hit_test([self.BIG], None, 398, 3, 8)
        self.assertEqual(hit.kind, "CORNER")
        self.assertEqual(hit.sides, frozenset((RIGHT, BOTTOM)))

    def test_edge(self) -> None:
        hit = hit_test([self.BIG], None, 200, 196, 8)
        self.assertEqual(hit.kind, "EDGE")
        self.assertEqual(hit.sides, frozenset((TOP,)))

    def test_edge_tolerance_extends_outside(self) -> None:
        hit = hit_test([self.BIG], None, -5, 100, 8)
        self.assertEqual(hit.sides, frozenset((LEFT,)))

    def test_miss(self) -> None:
        self.assertIsNone(hit_test([self.SMALL], None, 300, 180, 8))
        self.assertIsNone(hit_test([], None, 0, 0, 8))

    def test_inside_picks_smallest(self) -> None:
        hit = hit_test([self.BIG, self.SMALL], None, 150, 100, 8)
        self.assertEqual((hit.kind, hit.index), ("INSIDE", 1))
        self.assertEqual(hit.sides, frozenset())

    def test_handle_beats_inside(self) -> None:
        # On the small region's edge, though inside the big one.
        hit = hit_test([self.BIG, self.SMALL], None, 103, 100, 8)
        self.assertEqual((hit.kind, hit.index, hit.sides), ("EDGE", 1, frozenset((LEFT,))))

    def test_active_wins_shared_edge(self) -> None:
        left, right = Rect(0, 0, 100, 100), Rect(100, 0, 200, 100)
        self.assertEqual(hit_test([left, right], 1, 100, 50, 8).index, 1)
        self.assertEqual(hit_test([left, right], 0, 100, 50, 8).index, 0)


class TestSnap(unittest.TestCase):
    def test_grid(self) -> None:
        self.assertAlmostEqual(snap_value(0.26, 0.125, [], 0.0), 0.25)

    def test_no_grid(self) -> None:
        self.assertEqual(snap_value(0.26, 0.0, [], 0.0), 0.26)

    def test_target_beats_grid(self) -> None:
        self.assertEqual(snap_value(0.26, 0.125, [0.27], 0.02), 0.27)

    def test_target_out_of_reach(self) -> None:
        self.assertAlmostEqual(snap_value(0.26, 0.125, [0.3], 0.02), 0.25)

    def test_nearest_target(self) -> None:
        self.assertEqual(snap_value(0.5, 0.0, [0.48, 0.51], 0.05), 0.51)

    def test_edge_targets(self) -> None:
        rects = [Rect(0.1, 0.2, 0.3, 0.4), Rect(0.5, 0.6, 0.7, 0.8)]
        us, vs = edge_targets(rects, exclude=1)
        self.assertEqual(us, (0.0, 0.1, 0.3, 1.0))
        self.assertEqual(vs, (0.0, 0.2, 0.4, 1.0))

    def test_drag_snapping_pixels(self) -> None:
        snap = drag_snapping((256, 128), 16, [], None, False, (512, 256), 6)
        self.assertAlmostEqual(snap.step_u, 16 / 256)
        self.assertAlmostEqual(snap.step_v, 16 / 128)
        self.assertEqual(snap.targets_u, ())

    def test_drag_snapping_without_image(self) -> None:
        snap = drag_snapping((0, 0), 1, [], None, False, (512, 256), 6)
        self.assertEqual((snap.step_u, snap.step_v), (0.0, 0.0))

    def test_drag_snapping_edges_in_screen_pixels(self) -> None:
        snap = drag_snapping((256, 256), 1, [Rect(0.1, 0.2, 0.3, 0.4)], None, True, (600, 300), 6)
        self.assertAlmostEqual(snap.threshold_u, 0.01)
        self.assertAlmostEqual(snap.threshold_v, 0.02)
        self.assertIn(0.3, snap.targets_u)

    def test_drag_snapping_zero_zoom(self) -> None:
        snap = drag_snapping((256, 256), 1, [], None, True, (0, 0), 6)
        self.assertEqual((snap.threshold_u, snap.threshold_v), (0.0, 0.0))


class TestMove(unittest.TestCase):
    RECT = Rect(0.25, 0.25, 0.5, 0.375)

    def test_free_move(self) -> None:
        assert_rect(self, move_rect(self.RECT, 0.1, -0.05, NO_SNAP), (0.35, 0.2, 0.6, 0.325))

    def test_keeps_size_and_stays_on_sheet(self) -> None:
        assert_rect(self, move_rect(self.RECT, 0.9, -0.9, NO_SNAP), (0.75, 0.0, 1.0, 0.125))

    def test_grid_snaps_min_corner(self) -> None:
        snap = Snapping(step_u=0.125, step_v=0.125)
        assert_rect(self, move_rect(self.RECT, 0.07, 0.0, snap), (0.375, 0.25, 0.625, 0.375))

    def test_far_edge_snaps_to_target(self) -> None:
        snap = Snapping(targets_u=(0.62,), threshold_u=0.02)
        assert_rect(self, move_rect(self.RECT, 0.11, 0.0, snap), (0.37, 0.25, 0.62, 0.375))

    def test_region_larger_than_sheet(self) -> None:
        big = Rect(0.0, 0.0, 1.5, 1.0)
        moved = move_rect(big, 0.2, 0.0, NO_SNAP)
        self.assertEqual(moved.u_min, 0.0)


class TestResize(unittest.TestCase):
    RECT = Rect(0.25, 0.25, 0.5, 0.5)

    def test_one_edge(self) -> None:
        resized = resize_rect(self.RECT, frozenset((RIGHT,)), 0.1, 0.3, NO_SNAP)
        assert_rect(self, resized, (0.25, 0.25, 0.6, 0.5))

    def test_corner(self) -> None:
        resized = resize_rect(self.RECT, frozenset((LEFT, TOP)), -0.05, 0.1, NO_SNAP)
        assert_rect(self, resized, (0.2, 0.25, 0.5, 0.6))

    def test_drag_past_opposite_edge_flips(self) -> None:
        resized = resize_rect(self.RECT, frozenset((RIGHT,)), -0.35, 0.0, NO_SNAP)
        assert_rect(self, resized, (0.15, 0.25, 0.25, 0.5))

    def test_clamped_to_sheet(self) -> None:
        resized = resize_rect(self.RECT, frozenset((RIGHT, BOTTOM)), 2.0, -2.0, NO_SNAP)
        assert_rect(self, resized, (0.25, 0.0, 1.0, 0.5))

    def test_snaps_to_pixels(self) -> None:
        snap = Snapping(step_u=1 / 64, step_v=1 / 64)
        resized = resize_rect(self.RECT, frozenset((TOP,)), 0.0, 0.004, snap)
        assert_rect(self, resized, (0.25, 0.25, 0.5, 0.5))

    def test_can_collapse_to_zero(self) -> None:
        resized = resize_rect(self.RECT, frozenset((LEFT,)), 0.25, 0.0, NO_SNAP)
        self.assertAlmostEqual(resized.width, 0.0)

    def test_normalized(self) -> None:
        assert_rect(self, normalized(Rect(0.5, 0.75, 0.25, 0.125)), (0.25, 0.125, 0.5, 0.75))


class TestNewRect(unittest.TestCase):
    def test_any_direction(self) -> None:
        assert_rect(self, new_rect(0.5, 0.5, 0.2, 0.1, NO_SNAP), (0.5, 0.5, 0.7, 0.6))
        assert_rect(self, new_rect(0.5, 0.5, -0.2, -0.1, NO_SNAP), (0.3, 0.4, 0.5, 0.5))

    def test_anchor_snaps(self) -> None:
        snap = Snapping(step_u=0.25, step_v=0.25)
        assert_rect(self, new_rect(0.26, 0.49, 0.26, 0.26, snap), (0.25, 0.5, 0.5, 0.75))

    def test_no_drag_is_empty(self) -> None:
        rect = new_rect(0.3, 0.3, 0.0, 0.0, NO_SNAP)
        self.assertEqual((rect.width, rect.height), (0.0, 0.0))

    def test_starting_off_sheet(self) -> None:
        assert_rect(self, new_rect(-0.5, 1.5, 0.75, -0.75, NO_SNAP), (0.0, 0.75, 0.25, 1.0))


class TestHandles(unittest.TestCase):
    def test_corners_and_midpoints(self) -> None:
        points = handle_points(Rect(0.0, 0.0, 1.0, 0.5))
        self.assertEqual(len(points), 8)
        self.assertIn((1.0, 0.5), points)
        self.assertIn((0.5, 0.0), points)
        self.assertIn((0.0, 0.25), points)



class TestDuplicate(unittest.TestCase):
    PANEL = Rect(0.25, 0.25, 0.5, 0.5)

    def test_goes_right_when_free(self) -> None:
        assert_rect(self, place_beside(self.PANEL, [self.PANEL]), (0.5, 0.25, 0.75, 0.5))

    def test_skips_occupied_spots(self) -> None:
        right = Rect(0.5, 0.25, 0.75, 0.5)
        spot = place_beside(self.PANEL, [self.PANEL, right])
        assert_rect(self, spot, (0.0, 0.25, 0.25, 0.5))

    def test_stays_on_sheet(self) -> None:
        edge = Rect(0.75, 0.0, 1.0, 0.25)
        assert_rect(self, place_beside(edge, [edge]), (0.5, 0.0, 0.75, 0.25))

    def test_full_width_strip_goes_above(self) -> None:
        strip = Rect(0.0, 0.25, 1.0, 0.375)
        assert_rect(self, place_beside(strip, [strip]), (0.0, 0.375, 1.0, 0.5))

    def test_all_occupied_takes_first_on_sheet(self) -> None:
        everything = Rect(0.0, 0.0, 1.0, 1.0)
        spot = place_beside(self.PANEL, [self.PANEL, everything])
        assert_rect(self, spot, (0.5, 0.25, 0.75, 0.5))

    def test_whole_sheet_stays_put(self) -> None:
        whole = Rect(0.0, 0.0, 1.0, 1.0)
        assert_rect(self, place_beside(whole, [whole]), (0.0, 0.0, 1.0, 1.0))

    def test_copy_names(self) -> None:
        self.assertEqual(copy_name("Panel", {"Panel"}), "Panel.001")
        self.assertEqual(copy_name("Panel", {"Panel", "Panel.001"}), "Panel.002")
        self.assertEqual(copy_name("Panel.001", {"Panel", "Panel.001"}), "Panel.002")
        self.assertEqual(copy_name("v1.5", {"v1.5"}), "v1.5.001")


if __name__ == "__main__":
    unittest.main()
