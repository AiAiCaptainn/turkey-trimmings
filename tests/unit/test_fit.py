# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

import math
import unittest

from core.fit import (
    Variation,
    alignment_angle,
    axis_scales,
    convex_hull,
    crosses_itself,
    faces_to_unwrap,
    fit_island,
    inset_rect,
    is_mirrored,
    island_area,
    island_shape,
    region_at,
)
from core.regions import Rect, TileAxis

PANEL = Rect(0.25, 0.5, 0.5, 1.0)  # tall
WIDE = Rect(0.0, 0.0, 0.5, 0.25)
STRIP_V = Rect(0.0, 0.0, 0.03, 1.0)
STRIP_U = Rect(0.0, 0.4, 1.0, 0.5)


def quad(u0, v0, u1, v1):
    """Counter-clockwise quad."""
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def strip(n, w=1.0, h=1.0):
    """n quads in a row along U: a long, thin island."""
    return [quad(i * w, 0.0, (i + 1) * w, h) for i in range(n)]


def bounds(island):
    pts = [p for f in island for p in f]
    us, vs = [p[0] for p in pts], [p[1] for p in pts]
    return Rect(min(us), min(vs), max(us), max(vs))


def rotated(island, angle, about=(0.0, 0.0)):
    c, s = math.cos(angle), math.sin(angle)
    cu, cv = about
    return [
        [(cu + (u - cu) * c - (v - cv) * s, cv + (u - cu) * s + (v - cv) * c) for u, v in f]
        for f in island
    ]


class RectAssertions(unittest.TestCase):
    def assertRectAlmostEqual(self, a: Rect, b: Rect, places=6):
        for name in ("u_min", "v_min", "u_max", "v_max"):
            self.assertAlmostEqual(getattr(a, name), getattr(b, name), places, msg=name)


class TestRegionAt(unittest.TestCase):
    def test_smallest_containing_wins(self) -> None:
        rects = [Rect(0, 0, 1, 1), Rect(0.4, 0.4, 0.6, 0.6)]
        self.assertEqual(region_at(rects, 0.5, 0.5), 1)
        self.assertEqual(region_at(rects, 0.1, 0.1), 0)

    def test_none_outside(self) -> None:
        self.assertIsNone(region_at([Rect(0, 0, 0.5, 0.5)], 0.7, 0.7))

    def test_edges_count(self) -> None:
        self.assertEqual(region_at([Rect(0, 0, 0.5, 0.5)], 0.5, 0.5), 0)


class TestInset(RectAssertions):
    def test_inset_both_axes(self) -> None:
        self.assertRectAlmostEqual(
            inset_rect(PANEL, 0.01, 0.02, TileAxis.NONE), Rect(0.26, 0.52, 0.49, 0.98)
        )

    def test_no_inset_along_tiling_axis(self) -> None:
        self.assertRectAlmostEqual(
            inset_rect(STRIP_U, 0.01, 0.02, TileAxis.U), Rect(0.0, 0.42, 1.0, 0.48)
        )

    def test_never_past_centre(self) -> None:
        r = inset_rect(Rect(0, 0, 0.1, 0.1), 1.0, 1.0, TileAxis.NONE)
        self.assertAlmostEqual(r.width, 0.0)
        self.assertAlmostEqual(r.u_min, 0.05)


class TestGeometry(unittest.TestCase):
    def test_hull_of_square_with_inner_point(self) -> None:
        hull = convex_hull([(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)])
        self.assertEqual(sorted(hull), [(0, 0), (0, 1), (1, 0), (1, 1)])

    def test_alignment_of_axis_aligned_is_zero(self) -> None:
        pts = [p for f in strip(4) for p in f]
        self.assertAlmostEqual(alignment_angle(pts), 0.0)

    def test_alignment_recovers_rotation(self) -> None:
        pts = [p for f in rotated(strip(4), math.radians(30)) for p in f]
        self.assertAlmostEqual(alignment_angle(pts), math.radians(30), places=6)

    def test_alignment_folds_large_rotation(self) -> None:
        pts = [p for f in rotated(strip(4), math.radians(80)) for p in f]
        self.assertAlmostEqual(alignment_angle(pts), math.radians(-10), places=6)

    def test_mirrored(self) -> None:
        self.assertFalse(is_mirrored([quad(0, 0, 1, 1)]))
        self.assertTrue(is_mirrored([list(reversed(quad(0, 0, 1, 1)))]))

    def test_area(self) -> None:
        self.assertAlmostEqual(island_area(strip(3)), 3.0)
        self.assertAlmostEqual(island_area([[(0, 0), (0, 0), (0, 0), (0, 0)]]), 0.0)


class TestFitStretch(RectAssertions):
    def test_fills_region_exactly(self) -> None:
        fitted = fit_island([quad(3, 3, 5, 7)], PANEL, TileAxis.NONE, True, False)
        self.assertRectAlmostEqual(bounds(fitted), PANEL)

    def test_keeps_face_structure(self) -> None:
        island = strip(3)
        fitted = fit_island(island, PANEL, TileAxis.NONE, True, False)
        self.assertEqual([len(f) for f in fitted], [4, 4, 4])

    def test_rotates_long_island_to_match_tall_region(self) -> None:
        fitted = fit_island(strip(4), PANEL, TileAxis.NONE, True, False)
        self.assertRectAlmostEqual(bounds(fitted), PANEL)
        # The strip's quads now stack along V instead of U.
        first = bounds([fitted[0]])
        self.assertAlmostEqual(first.width, PANEL.width)
        self.assertAlmostEqual(first.height, PANEL.height / 4)

    def test_no_rotation_when_not_allowed(self) -> None:
        fitted = fit_island(strip(4), PANEL, TileAxis.NONE, False, False)
        first = bounds([fitted[0]])
        self.assertAlmostEqual(first.width, PANEL.width / 4)
        self.assertAlmostEqual(first.height, PANEL.height)

    def test_straightens_rotated_island(self) -> None:
        island = rotated(strip(4), math.radians(20), about=(2, 0.5))
        fitted = fit_island(island, WIDE, TileAxis.NONE, True, False)
        for face in fitted:
            b = bounds([face])
            self.assertAlmostEqual(b.width, WIDE.width / 4, places=6)
            self.assertAlmostEqual(b.height, WIDE.height, places=6)

    def test_unmirrors_when_flip_not_allowed(self) -> None:
        mirrored = [list(reversed(f)) for f in strip(2)]
        fitted = fit_island(mirrored, WIDE, TileAxis.NONE, True, False)
        self.assertFalse(is_mirrored(fitted))
        self.assertRectAlmostEqual(bounds(fitted), WIDE)

    def test_keeps_mirror_when_flip_allowed(self) -> None:
        mirrored = [list(reversed(f)) for f in strip(2)]
        fitted = fit_island(mirrored, WIDE, TileAxis.NONE, True, True)
        self.assertTrue(is_mirrored(fitted))

    def test_zero_width_island_is_centred(self) -> None:
        line = [[(1.0, 0.0), (1.0, 1.0), (1.0, 2.0)]]
        fitted = fit_island(line, PANEL, TileAxis.NONE, False, False)
        b = bounds(fitted)
        self.assertAlmostEqual(b.u_min, (PANEL.u_min + PANEL.u_max) / 2)
        self.assertAlmostEqual(b.v_min, PANEL.v_min)
        self.assertAlmostEqual(b.v_max, PANEL.v_max)

    def test_empty_island(self) -> None:
        self.assertEqual(fit_island([], PANEL, TileAxis.NONE, True, False), [])


class TestFitTiling(RectAssertions):
    def test_v_strip_fits_width_and_scales_uniformly(self) -> None:
        # 10 x 1 strip, long along U: rotated so its length runs along V.
        fitted = fit_island(strip(10), STRIP_V, TileAxis.V, True, False)
        b = bounds(fitted)
        self.assertAlmostEqual(b.u_min, STRIP_V.u_min)
        self.assertAlmostEqual(b.u_max, STRIP_V.u_max)
        self.assertAlmostEqual(b.v_min, STRIP_V.v_min)
        # Uniform scale: length = 10 x width, running past the sheet and wrapping.
        self.assertAlmostEqual(b.height, 10 * STRIP_V.width)

    def test_u_strip_fits_height(self) -> None:
        fitted = fit_island(strip(5), STRIP_U, TileAxis.U, True, False)
        b = bounds(fitted)
        self.assertAlmostEqual(b.v_min, STRIP_U.v_min)
        self.assertAlmostEqual(b.v_max, STRIP_U.v_max)
        self.assertAlmostEqual(b.width, 5 * STRIP_U.height)
        self.assertAlmostEqual(b.u_min, STRIP_U.u_min)


def lengths_for(island, scale_u=1.0, scale_v=1.0):
    """3D edge lengths of an island whose real shape is its UVs scaled per axis."""
    result = []
    for face in island:
        count = len(face)
        result.append(
            [
                math.hypot(
                    (face[(i + 1) % count][0] - face[i][0]) * scale_u,
                    (face[(i + 1) % count][1] - face[i][1]) * scale_v,
                )
                for i in range(count)
            ]
        )
    return result


class TestRealProportions(RectAssertions):
    def test_axis_scales_recovered(self) -> None:
        island = strip(3)
        su, sv = axis_scales(island, lengths_for(island, 2.0, 0.5))
        self.assertAlmostEqual(su, 2.0)
        self.assertAlmostEqual(sv, 0.5)

    def test_axis_scales_with_triangles(self) -> None:
        island = [[(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]]
        su, sv = axis_scales(island, lengths_for(island, 3.0, 1.0))
        self.assertAlmostEqual(su, 3.0)
        self.assertAlmostEqual(sv, 1.0)

    def test_axis_scales_degenerate(self) -> None:
        point = [[(0.5, 0.5), (0.5, 0.5), (0.5, 0.5)]]
        self.assertIsNone(axis_scales(point, [[1.0, 1.0, 1.0]]))
        line = [[(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]]
        self.assertEqual(axis_scales(line, [[2.0, 2.0, 4.0]]), (2.0, 2.0))

    def test_shape_of_stretched_uvs(self) -> None:
        # A 4 m x 1 m panel whose UVs were squashed into a square by an earlier fit.
        island = [quad(0.0, 0.0, 0.5, 0.5)]
        w, h = island_shape(island, lengths_for(island, 8.0, 2.0))
        self.assertAlmostEqual(w, 4.0)
        self.assertAlmostEqual(h, 1.0)

    def test_shape_without_lengths_is_uv_size(self) -> None:
        self.assertEqual(island_shape([quad(0, 0, 2, 1)], None), (2.0, 1.0))
        self.assertIsNone(island_shape([], None))

    def test_rotation_follows_real_shape_not_uvs(self) -> None:
        # UVs are tall (0.2 x 0.8), but the face is really 4 m wide and 1 m tall.
        island = [quad(0.0, 0.0, 0.2, 0.8)]
        lengths = lengths_for(island, 20.0, 1.25)
        fitted = fit_island(island, WIDE, TileAxis.NONE, True, False, edge_lengths=lengths)
        self.assertRectAlmostEqual(bounds(fitted), WIDE)
        # The long real side (first edge, along U) must lie along the region's width.
        (u0, v0), (u1, v1) = fitted[0][0], fitted[0][1]
        self.assertAlmostEqual(abs(u1 - u0), WIDE.width)
        self.assertAlmostEqual(v1, v0)

    def test_non_square_sheet_proportions(self) -> None:
        # Region is tall in UV (0.2 x 0.4) but the sheet is 4 m x 1 m, so it is really
        # 0.8 m wide and 0.4 m tall: a wide face must not be turned to stand up.
        region = Rect(0.0, 0.0, 0.2, 0.4)
        island = [quad(0.0, 0.0, 2.0, 1.0)]
        fitted = fit_island(
            island, region, TileAxis.NONE, True, False, sheet_size=(4.0, 1.0)
        )
        (u0, v0), (u1, v1) = fitted[0][0], fitted[0][1]
        self.assertAlmostEqual(abs(u1 - u0), region.width)
        self.assertAlmostEqual(v1, v0)

    def test_strip_scale_uses_real_length(self) -> None:
        # A 0.1 m x 1 m plank whose UVs were stretched into a square.
        island = [quad(0.0, 0.0, 1.0, 1.0)]
        lengths = lengths_for(island, 0.1, 1.0)
        fitted = fit_island(island, STRIP_V, TileAxis.V, True, False, edge_lengths=lengths)
        b = bounds(fitted)
        self.assertAlmostEqual(b.width, STRIP_V.width)
        self.assertAlmostEqual(b.height, 10 * STRIP_V.width)

    def test_strip_on_non_square_sheet(self) -> None:
        # On a 2 m x 1 m sheet, one V unit is half as long as one U unit.
        fitted = fit_island(strip(10), STRIP_V, TileAxis.V, True, False, sheet_size=(2.0, 1.0))
        self.assertAlmostEqual(bounds(fitted).height, 10 * STRIP_V.width * 2)


class TestVariation(RectAssertions):
    def test_turn_keeps_bounds_and_reverses(self) -> None:
        island = [quad(0, 0, 2, 1)]
        plain = fit_island(island, WIDE, TileAxis.NONE, True, False)
        turned = fit_island(
            island, WIDE, TileAxis.NONE, True, False, variation=Variation(turn=True)
        )
        self.assertRectAlmostEqual(bounds(turned), WIDE)
        self.assertAlmostEqual(turned[0][0][0], plain[0][2][0])
        self.assertAlmostEqual(turned[0][0][1], plain[0][2][1])

    def test_turn_needs_rotation_allowed(self) -> None:
        island = [quad(0, 0, 2, 1)]
        plain = fit_island(island, WIDE, TileAxis.NONE, False, False)
        turned = fit_island(
            island, WIDE, TileAxis.NONE, False, False, variation=Variation(turn=True)
        )
        self.assertEqual(plain, turned)

    def test_flip_needs_flip_allowed(self) -> None:
        island = [quad(0, 0, 2, 1)]
        flipped = fit_island(
            island, WIDE, TileAxis.NONE, True, True, variation=Variation(flip=True)
        )
        self.assertTrue(is_mirrored(flipped))
        kept = fit_island(island, WIDE, TileAxis.NONE, True, False, variation=Variation(flip=True))
        self.assertFalse(is_mirrored(kept))

    def test_offset_only_moves_along_strips(self) -> None:
        moved = fit_island(
            strip(10), STRIP_V, TileAxis.V, True, False, variation=Variation(offset=0.3)
        )
        self.assertAlmostEqual(bounds(moved).v_min, STRIP_V.v_min + 0.3)
        self.assertAlmostEqual(bounds(moved).u_min, STRIP_V.u_min)
        panel = fit_island(
            [quad(0, 0, 1, 2)], PANEL, TileAxis.NONE, True, False, variation=Variation(offset=0.3)
        )
        self.assertRectAlmostEqual(bounds(panel), PANEL)


class TestFacesToUnwrap(unittest.TestCase):
    def test_clean_island_is_kept(self) -> None:
        self.assertEqual(faces_to_unwrap(strip(3), [1.0, 1.0, 1.0]), [])

    def test_mirrored_island_is_kept(self) -> None:
        mirrored = [list(reversed(face)) for face in strip(3)]
        self.assertEqual(faces_to_unwrap(mirrored, [1.0, 1.0, 1.0]), [])

    def test_blank_island_is_all_unwrapped(self) -> None:
        blank = [[(0.0, 0.0)] * 4, [(0.0, 0.0)] * 4]
        self.assertEqual(faces_to_unwrap(blank, [1.0, 1.0]), [0, 1])

    def test_collapsed_extrude_side(self) -> None:
        # An extrude's side face: its UVs lie on the cap's edge, a line.
        cap = quad(0, 0, 1, 1)
        side = [(1.0, 0.0), (1.0, 1.0), (1.0, 1.0), (1.0, 0.0)]
        self.assertEqual(faces_to_unwrap([cap, side], [1.0, 0.5]), [1])

    def test_turned_over_face(self) -> None:
        # Bottom and top caps of an extrude share UVs with opposite winding.
        top, bottom = quad(0, 0, 1, 1), list(reversed(quad(0, 0, 1, 1)))
        self.assertEqual(faces_to_unwrap([top, top, bottom], [1.0, 1.0, 1.0]), [2])

    def test_hourglass_face(self) -> None:
        hourglass = [(1.0, 0.0), (2.0, 1.0), (2.0, 0.0), (1.0, 1.0)]
        self.assertTrue(crosses_itself(hourglass))
        self.assertEqual(faces_to_unwrap([quad(0, 0, 1, 1), hourglass], [1.0, 1.0]), [1])

    def test_distorted_but_valid_face_is_kept(self) -> None:
        # Squashed to a tenth of its fair share: an ordinary, if poor, unwrap.
        self.assertEqual(faces_to_unwrap([quad(0, 0, 1, 1), quad(1, 0, 1.1, 1)], [1, 1]), [])

    def test_face_without_real_area_is_left_alone(self) -> None:
        line = [(1.0, 0.0), (1.0, 1.0), (1.0, 1.0), (1.0, 0.0)]
        self.assertEqual(faces_to_unwrap([quad(0, 0, 1, 1), line], [1.0, 0.0]), [])

    def test_crosses_itself(self) -> None:
        self.assertFalse(crosses_itself(quad(0, 0, 1, 1)))
        self.assertFalse(crosses_itself([(0, 0), (2, 0), (1, 0.5), (2, 2), (0, 2)]))  # concave
        self.assertFalse(crosses_itself([(0, 0), (1, 0), (0, 1)]))
