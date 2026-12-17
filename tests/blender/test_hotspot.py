# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Automatic hotspotting and splitting islands at sharp edges."""

import math

import bmesh
import bpy

from .test_sheet import SheetTestCase

EPS = 1e-5

# Sheet is 2 m x 2 m. UV rect -> physical size:
REGIONS = {
    #  name       uv_min        uv_max        tile    hotspot
    "Small": ((0.0, 0.0), (0.1, 0.1), "NONE", True),  # 0.2 x 0.2 m
    "Large": ((0.5, 0.5), (1.0, 1.0), "NONE", True),  # 1 x 1 m
    "Strip": ((0.9, 0.0), (0.95, 1.0), "V", True),  # 0.1 m wide, tiles
    "Manual": ((0.2, 0.0), (0.3, 0.1), "NONE", False),  # 0.2 x 0.2 m, hand-picked only
}


class HotspotTestCase(SheetTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        self.sheet.zones[0].name = "Iron"
        for name, (lo, hi, tile, hotspot) in REGIONS.items():
            bpy.ops.turkey.add_region()
            region = self.sheet.regions[-1]
            region.name, region.uv_min, region.uv_max = name, lo, hi
            region.tile_axis, region.hotspot = tile, hotspot
            region.zone_uid = 0
        self.obj.select_set(True)

    def tearDown(self) -> None:
        if bpy.context.mode == "EDIT_MESH":
            bpy.ops.object.mode_set(mode="OBJECT")
        super().tearDown()

    def build(self, quads) -> None:
        """quads: list of (x, y, width, height) in metres, in the XY plane.

        UVs are a planar projection at an arbitrary scale (0.05 UV per metre), so the
        physical size has to come from the area ratio, not the UV size.
        """
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        for x, y, w, h in quads:
            verts = [bm.verts.new(co) for co in ((x, y, 0), (x + w, y, 0), (x + w, y + h, 0), (x, y + h, 0))]
            bm.faces.new(verts)
        for face in bm.faces:
            for loop in face.loops:
                loop[uv].uv = (loop.vert.co.x * 0.05, loop.vert.co.y * 0.05)
        bm.to_mesh(self.obj.data)
        bm.free()
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(self.obj.data)
        for face in bm.faces:
            face.select_set(True)
        bmesh.update_edit_mesh(self.obj.data)

    def bounds(self, face_index):
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        uv = bm.loops.layers.uv.active
        pts = [tuple(l[uv].uv) for l in bm.faces[face_index].loops]
        us, vs = [p[0] for p in pts], [p[1] for p in pts]
        return min(us), min(vs), max(us), max(vs)

    def region_of(self, face_index) -> str:
        """Name of the region whose rect the face's UVs start in."""
        u0, v0, _u1, _v1 = self.bounds(face_index)
        for name, (lo, hi, _tile, _hotspot) in REGIONS.items():
            if lo[0] - EPS <= u0 <= hi[0] and lo[1] - EPS <= v0 <= hi[1]:
                return name
        return "?"


class TestHotspot(HotspotTestCase):
    def test_islands_go_to_matching_regions(self) -> None:
        self.build([(0, 0, 0.2, 0.2), (10, 0, 1.0, 1.0), (20, 0, 0.1, 3.0)])
        self.assertEqual(bpy.ops.turkey.hotspot(variation=0.0), {"FINISHED"})
        self.assertEqual([self.region_of(i) for i in range(3)], ["Small", "Large", "Strip"])

    def test_fitted_into_region_exactly(self) -> None:
        self.build([(0, 0, 0.25, 0.2)])
        bpy.ops.turkey.hotspot(variation=0.0)
        for actual, expected in zip(self.bounds(0), (0.0, 0.0, 0.1, 0.1), strict=True):
            self.assertAlmostEqual(actual, expected, delta=EPS)

    def test_object_scale_counts(self) -> None:
        # A 0.2 m quad on an object scaled 5x is 1 m in the world.
        self.obj.scale = (5, 5, 5)
        self.build([(0, 0, 0.2, 0.2)])
        bpy.ops.turkey.hotspot(variation=0.0)
        self.assertEqual(self.region_of(0), "Large")

    def test_manual_only_regions_never_chosen(self) -> None:
        # Manual is now the only perfect match, but it is hand-picked only.
        self.sheet.regions["Small"].hotspot = False
        self.build([(0, 0, 0.2, 0.2)])
        bpy.ops.turkey.hotspot(variation=0.0)
        self.assertNotIn(self.region_of(0), {"Manual", "Small"})

    def test_excluded_zone_is_skipped(self) -> None:
        small = self.sheet.regions[0]
        small.zone_uid = self.sheet.zones[0].uid
        self.build([(0, 0, 0.2, 0.2)])
        bpy.ops.turkey.hotspot(variation=0.0, use_zones={"0"})
        self.assertNotEqual(self.region_of(0), "Small")

    def test_excluding_everything_is_cancelled(self) -> None:
        for region in self.sheet.regions:
            region.hotspot = False
        self.build([(0, 0, 0.2, 0.2)])
        self.assertEqual(bpy.ops.turkey.hotspot(), {"CANCELLED"})

    def test_assigns_sheet_material(self) -> None:
        self.build([(0, 0, 0.2, 0.2)])
        bpy.ops.turkey.hotspot()
        bm = bmesh.from_edit_mesh(self.obj.data)
        self.assertEqual([f.material_index for f in bm.faces], [self.obj.active_material_index])


class TestVariation(HotspotTestCase):
    def setUp(self) -> None:
        super().setUp()
        # A second region the same size as Large, so they tie.
        bpy.ops.turkey.add_region()
        twin = self.sheet.regions[-1]
        twin.name, twin.uv_min, twin.uv_max = "Large twin", (0.0, 0.5), (0.5, 1.0)
        self.build([(x * 2.0, 0, 1.0, 1.0) for x in range(12)])

    def picks(self) -> list[str]:
        out = []
        for i in range(12):
            u0, v0, _u1, _v1 = self.bounds(i)
            out.append("Large" if u0 >= 0.5 - EPS else "Large twin")
        return out

    def test_ties_are_varied(self) -> None:
        bpy.ops.turkey.hotspot(variation=0.1, seed=0)
        self.assertEqual(set(self.picks()), {"Large", "Large twin"})

    def test_seed_is_repeatable(self) -> None:
        bpy.ops.turkey.hotspot(variation=0.1, seed=7)
        first = self.picks()
        bpy.ops.turkey.hotspot(variation=0.1, seed=7)
        self.assertEqual(self.picks(), first)

    def test_seed_changes_picks(self) -> None:
        bpy.ops.turkey.hotspot(variation=0.1, seed=1)
        first = self.picks()
        bpy.ops.turkey.hotspot(variation=0.1, seed=2)
        self.assertNotEqual(self.picks(), first)


class TestSplitAngle(SheetTestCase):
    """Two quads folded at 90 degrees along a shared edge, with connected UVs."""

    def setUp(self) -> None:
        super().setUp()
        self.sheet = self.create_sheet()
        bpy.ops.turkey.add_region()
        region = self.sheet.regions[0]
        region.uv_min, region.uv_max = (0.25, 0.5), (0.5, 1.0)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        v = [bm.verts.new(co) for co in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1))]
        floor = bm.faces.new((v[0], v[1], v[2], v[3]))
        wall = bm.faces.new((v[1], v[0], v[4], v[5]))
        # Unfolded UVs: the wall hangs below the floor, sharing the edge at v = 1.
        for loop in floor.loops:
            loop[uv].uv = (loop.vert.co.x, loop.vert.co.y + 1.0)
        for loop in wall.loops:
            loop[uv].uv = (loop.vert.co.x, 1.0 - loop.vert.co.z)
        bm.to_mesh(self.obj.data)
        bm.free()
        self.obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(self.obj.data)
        for face in bm.faces:
            face.select_set(True)
        bmesh.update_edit_mesh(self.obj.data)

    def tearDown(self) -> None:
        if bpy.context.mode == "EDIT_MESH":
            bpy.ops.object.mode_set(mode="OBJECT")
        super().tearDown()

    def face_bounds(self, index):
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        uv = bm.loops.layers.uv.active
        pts = [tuple(l[uv].uv) for l in bm.faces[index].loops]
        us, vs = [p[0] for p in pts], [p[1] for p in pts]
        return min(us), min(vs), max(us), max(vs)

    def test_connected_without_split(self) -> None:
        bpy.ops.turkey.apply_region(region_index=0)
        # One island: the two faces share the region, half each.
        a, b = self.face_bounds(0), self.face_bounds(1)
        self.assertAlmostEqual((a[3] - a[1]) + (b[3] - b[1]), 0.5, delta=EPS)

    def test_split_at_sharp_angle(self) -> None:
        bpy.ops.turkey.apply_region(
            region_index=0, use_split_angle=True, split_angle=math.radians(60)
        )
        for index in (0, 1):
            for actual, expected in zip(self.face_bounds(index), (0.25, 0.5, 0.5, 1.0), strict=True):
                self.assertAlmostEqual(actual, expected, delta=EPS)

    def test_angle_above_fold_keeps_island(self) -> None:
        bpy.ops.turkey.apply_region(
            region_index=0, use_split_angle=True, split_angle=math.radians(120)
        )
        a, b = self.face_bounds(0), self.face_bounds(1)
        self.assertAlmostEqual((a[3] - a[1]) + (b[3] - b[1]), 0.5, delta=EPS)

    def test_hotspot_splits_too(self) -> None:
        bpy.ops.turkey.hotspot(use_split_angle=True, split_angle=math.radians(60))
        for index in (0, 1):
            for actual, expected in zip(self.face_bounds(index), (0.25, 0.5, 0.5, 1.0), strict=True):
                self.assertAlmostEqual(actual, expected, delta=EPS)


class TestRepeatedFits(HotspotTestCase):
    """Fitting again must use the mesh's real shape, not UVs stretched by the last fit."""

    def add_region(self, name, lo, hi, allow_rotate=True):
        bpy.ops.turkey.add_region()
        region = self.sheet.regions[-1]
        region.name, region.uv_min, region.uv_max = name, lo, hi
        region.allow_rotate = allow_rotate
        return len(self.sheet.regions) - 1

    def long_side_on_v(self, face_index) -> bool:
        """True when the face's edges along X (its long real side) run along V."""
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        uv = bm.loops.layers.uv.active
        for loop in bm.faces[face_index].loops:
            a, b = loop.vert.co, loop.link_loop_next.vert.co
            if abs(a.y - b.y) < EPS:
                du = abs(loop.link_loop_next[uv].uv.x - loop[uv].uv.x)
                dv = abs(loop.link_loop_next[uv].uv.y - loop[uv].uv.y)
                return dv > du
        raise AssertionError("no edge along X")

    def test_rotation_after_square_fit(self) -> None:
        # A 1 m x 0.25 m face, squashed square by the first fit, then a tall region.
        self.build([(0, 0, 1.0, 0.25)])
        bpy.ops.turkey.apply_region(region_index=self.sheet.regions.find("Large"))
        tall = self.add_region("Tall", (0.3, 0.2), (0.35, 0.4))
        bpy.ops.turkey.apply_region(region_index=tall)
        self.assertTrue(self.long_side_on_v(0))

    def test_new_seed_after_hotspot_can_change_picks(self) -> None:
        for region in self.sheet.regions:
            region.hotspot = False
        # Two different shapes, equally good for a 0.2 m square, rotation off.
        self.add_region("A", (0.0, 0.0), (0.1, 0.125), allow_rotate=False)
        self.add_region("B", (0.5, 0.5), (0.625, 0.6), allow_rotate=False)
        self.build([(x * 3.0, 0, 0.2, 0.2) for x in range(8)])

        def picks():
            return ["A" if self.bounds(i)[0] < 0.25 else "B" for i in range(8)]

        bpy.ops.turkey.hotspot(variation=0.1, seed=0)
        first = picks()
        later = []
        for seed in range(1, 6):
            bpy.ops.turkey.hotspot(variation=0.1, seed=seed)
            later.append(picks())
        self.assertTrue(any(p != first for p in later))
        # And going back to the first seed gives the first result again.
        bpy.ops.turkey.hotspot(variation=0.1, seed=0)
        self.assertEqual(picks(), first)


class TestRandomizing(HotspotTestCase):
    def setUp(self) -> None:
        super().setUp()
        # 0.1 m x 3 m planks: they go to Strip (tiles along V).
        self.build([(x * 2.0, 0, 0.1, 3.0) for x in range(6)])

    def starts(self) -> list[float]:
        return [round(self.bounds(i)[1], 4) for i in range(6)]

    def test_offset_along_strip_varies(self) -> None:
        bpy.ops.turkey.hotspot(variation=0.0)
        # All in Strip (u 0.9 to 0.95). region_of can't tell: a shifted plank may start
        # inside Large's V range.
        for i in range(6):
            u0, _v0, u1, _v1 = self.bounds(i)
            self.assertAlmostEqual(u0, 0.9, places=5)
            self.assertAlmostEqual(u1, 0.95, places=5)
        self.assertGreater(len(set(self.starts())), 1)

    def test_offset_can_be_turned_off(self) -> None:
        bpy.ops.turkey.hotspot(variation=0.0, random_offset=False)
        self.assertEqual(set(self.starts()), {0.0})

    def test_seed_changes_offset(self) -> None:
        bpy.ops.turkey.hotspot(variation=0.0, seed=1)
        first = self.starts()
        bpy.ops.turkey.hotspot(variation=0.0, seed=2)
        self.assertNotEqual(self.starts(), first)


class TestExtrudedFaces(HotspotTestCase):
    """An extrude gives its side faces collapsed UVs, and the two caps opposite windings
    of the same UVs. Fitting them as they were warped the UVs."""

    def extrude_plane(self, scale=1.0) -> None:
        self.build([(0, 0, 1.0, 1.0)])
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0.5)})
        if scale != 1.0:
            bpy.ops.transform.resize(value=(scale, scale, 1.0))
        bpy.ops.mesh.select_all(action="SELECT")

    def assert_clean_uvs(self) -> None:
        fit = self.ext.core.fit
        bm = bmesh.from_edit_mesh(self.obj.data)
        uv = bm.loops.layers.uv.active
        for face in bm.faces:
            uvs = [tuple(loop[uv].uv) for loop in face.loops]
            with self.subTest(face=face.index):
                self.assertGreater(fit.signed_area(uvs), 1e-6)
                self.assertFalse(fit.crosses_itself(uvs))

    def test_apply(self) -> None:
        self.extrude_plane()
        bpy.ops.turkey.apply_region(region_index=self.sheet.regions.find("Large"))
        self.assert_clean_uvs()

    def test_hotspot_tapered(self) -> None:
        self.extrude_plane(scale=0.5)
        self.assertEqual(bpy.ops.turkey.hotspot(), {"FINISHED"})
        self.assert_clean_uvs()

    def test_good_faces_keep_their_uvs(self) -> None:
        self.extrude_plane()
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        uv = bm.loops.layers.uv.active
        top = next(f.index for f in bm.faces if f.normal.z > 0.9)
        before = [tuple(loop[uv].uv) for loop in bm.faces[top].loops]
        islands = self.ext.ops.islands
        prepared = islands.prepare_islands(self.obj.data, None)
        after = [tuple(loop[prepared.uv_layer].uv) for loop in prepared.bm.faces[top].loops]
        self.assertEqual(before, after)
        self.assertIn([top], prepared.islands)

