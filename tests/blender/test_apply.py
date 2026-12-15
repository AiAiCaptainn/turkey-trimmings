# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Applying a trim region to selected faces (click-to-apply)."""

import bmesh
import bpy

from .test_sheet import SheetTestCase, _material_with_texture

EPS = 1e-5


def _flatten(tool_list):
    for item in tool_list:
        if item is None:
            continue
        if isinstance(item, tuple):
            yield from _flatten(item)
        elif isinstance(item, str):
            yield item
        elif hasattr(item, "idname"):
            yield item.idname


class ApplyTestCase(SheetTestCase):
    """A mesh with a 4-quad strip (island A) and a separate quad (island B).

    Material slot 0 is a plain material, slot 1 the trim sheet (active).
    """

    def setUp(self) -> None:
        super().setUp()
        self.sheet = self.create_sheet()
        sheet = self.sheet
        sheet.padding_px = 0
        bpy.ops.turkey.add_region()
        panel = sheet.regions[0]
        panel.name = "Panel"
        panel.uv_min, panel.uv_max = (0.25, 0.5), (0.5, 1.0)
        bpy.ops.turkey.add_region()
        strip = sheet.regions[1]
        strip.name = "Strip"
        strip.uv_min, strip.uv_max = (0.0, 0.0), (0.125, 1.0)
        strip.tile_axis = "V"

        plain = _material_with_texture("Plain", (8, 8))
        self.obj.data.materials.clear()
        self.obj.data.materials.append(plain)
        self.obj.data.materials.append(self.material)
        self.obj.active_material_index = 1
        self._build_mesh(self.obj.data, with_uvs=True)
        self.obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")

    def tearDown(self) -> None:
        if bpy.context.mode == "EDIT_MESH":
            bpy.ops.object.mode_set(mode="OBJECT")
        super().tearDown()

    @staticmethod
    def _build_mesh(mesh, with_uvs: bool) -> None:
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        # Island A: 4 quads along X, 1 tall.
        row_bottom = [bm.verts.new((x, 0.0, 0.0)) for x in range(5)]
        row_top = [bm.verts.new((x, 1.0, 0.0)) for x in range(5)]
        for i in range(4):
            bm.faces.new((row_bottom[i], row_bottom[i + 1], row_top[i + 1], row_top[i]))
        # Island B: one 2 x 1 quad, away from A.
        b = [bm.verts.new(co) for co in ((10, 0, 0), (12, 0, 0), (12, 1, 0), (10, 1, 0))]
        bm.faces.new(b)
        for face in bm.faces:
            face.material_index = 0
            for loop in face.loops:
                co = loop.vert.co
                loop[uv].uv = (co.x * 0.1, co.y * 0.1) if with_uvs else (0.0, 0.0)
        bm.to_mesh(mesh)
        bm.free()

    def select_faces(self, indices) -> None:
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        for face in bm.faces:
            face.select_set(face.index in indices)
        bmesh.update_edit_mesh(self.obj.data)

    def face_uv_bounds(self, indices):
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        uv = bm.loops.layers.uv.active
        pts = [tuple(l[uv].uv) for i in indices for l in bm.faces[i].loops]
        us, vs = [p[0] for p in pts], [p[1] for p in pts]
        return min(us), min(vs), max(us), max(vs)

    def material_indices(self):
        bm = bmesh.from_edit_mesh(self.obj.data)
        return [f.material_index for f in bm.faces]

    def assertBounds(self, actual, expected):
        for a, e in zip(actual, expected, strict=True):
            self.assertAlmostEqual(a, e, delta=EPS)


class TestApplyRegion(ApplyTestCase):
    def test_strip_island_stretched_into_panel(self) -> None:
        self.select_faces({0, 1, 2, 3})
        self.assertEqual(bpy.ops.turkey.apply_region(region_index=0), {"FINISHED"})
        self.assertBounds(self.face_uv_bounds({0, 1, 2, 3}), (0.25, 0.5, 0.5, 1.0))

    def test_each_island_fills_the_region(self) -> None:
        self.select_faces({0, 1, 2, 3, 4})
        bpy.ops.turkey.apply_region(region_index=0)
        self.assertBounds(self.face_uv_bounds({0, 1, 2, 3}), (0.25, 0.5, 0.5, 1.0))
        self.assertBounds(self.face_uv_bounds({4}), (0.25, 0.5, 0.5, 1.0))

    def test_unselected_faces_untouched(self) -> None:
        before = self.face_uv_bounds({4})
        self.select_faces({0, 1, 2, 3})
        bpy.ops.turkey.apply_region(region_index=0)
        self.assertBounds(self.face_uv_bounds({4}), before)

    def test_active_region_by_default(self) -> None:
        self.sheet.active_region_index = 0
        self.select_faces({4})
        bpy.ops.turkey.apply_region()
        self.assertBounds(self.face_uv_bounds({4}), (0.25, 0.5, 0.5, 1.0))

    def test_tiling_strip_fits_width_and_runs_along_v(self) -> None:
        self.select_faces({0, 1, 2, 3})
        bpy.ops.turkey.apply_region(region_index=1)
        u0, v0, u1, v1 = self.face_uv_bounds({0, 1, 2, 3})
        self.assertAlmostEqual(u0, 0.0, delta=EPS)
        self.assertAlmostEqual(u1, 0.125, delta=EPS)
        self.assertAlmostEqual(v0, 0.0, delta=EPS)
        # A 4 x 1 island keeps its proportions along the strip: 4 x 0.125 = 0.5.
        self.assertAlmostEqual(v1 - v0, 0.5, delta=EPS)

    def test_padding_insets_region(self) -> None:
        self.sheet.padding_px = 64  # sheet image is 1024 x 512
        self.select_faces({4})
        bpy.ops.turkey.apply_region(region_index=0)
        self.assertBounds(
            self.face_uv_bounds({4}), (0.25 + 64 / 1024, 0.5 + 64 / 512, 0.5 - 64 / 1024, 1 - 64 / 512)
        )

    def test_assigns_sheet_material(self) -> None:
        self.select_faces({4})
        bpy.ops.turkey.apply_region(region_index=0)
        self.assertEqual(self.material_indices(), [0, 0, 0, 0, 1])

    def test_material_left_alone_when_asked(self) -> None:
        self.select_faces({4})
        bpy.ops.turkey.apply_region(region_index=0, assign_material=False)
        self.assertEqual(self.material_indices(), [0, 0, 0, 0, 0])

    def test_seam_splits_island(self) -> None:
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        shared = set(bm.faces[1].edges) & set(bm.faces[2].edges)
        for edge in shared:
            edge.seam = True
        bmesh.update_edit_mesh(self.obj.data)
        self.select_faces({0, 1, 2, 3})
        bpy.ops.turkey.apply_region(region_index=0)
        # Two 2 x 1 islands, each filling the region on its own.
        self.assertBounds(self.face_uv_bounds({0, 1}), (0.25, 0.5, 0.5, 1.0))
        self.assertBounds(self.face_uv_bounds({2, 3}), (0.25, 0.5, 0.5, 1.0))

    def test_nothing_selected_is_cancelled(self) -> None:
        self.select_faces(set())
        self.assertEqual(bpy.ops.turkey.apply_region(region_index=0), {"CANCELLED"})

    def test_bad_index_is_cancelled(self) -> None:
        self.select_faces({4})
        # Reported as an error, which bpy.ops raises.
        with self.assertRaisesRegex(RuntimeError, "No such region"):
            bpy.ops.turkey.apply_region(region_index=9)

    def test_needs_edit_mode(self) -> None:
        bpy.ops.object.mode_set(mode="OBJECT")
        self.assertFalse(bpy.ops.turkey.apply_region.poll())


class TestBlankUVs(ApplyTestCase):
    def setUp(self) -> None:
        super().setUp()
        bpy.ops.object.mode_set(mode="OBJECT")
        self._build_mesh(self.obj.data, with_uvs=False)
        bpy.ops.object.mode_set(mode="EDIT")

    def test_unwraps_then_fits(self) -> None:
        self.select_faces({0, 1, 2, 3})
        bpy.ops.turkey.apply_region(region_index=0)
        self.assertBounds(self.face_uv_bounds({0, 1, 2, 3}), (0.25, 0.5, 0.5, 1.0))

    def test_selection_restored_after_unwrap(self) -> None:
        self.select_faces({0, 1, 2, 3})
        bpy.ops.turkey.apply_region(region_index=0)
        bm = bmesh.from_edit_mesh(self.obj.data)
        self.assertEqual([f.select for f in bm.faces], [True, True, True, True, False])


class TestTool(SheetTestCase):
    def test_tool_listed_in_uv_mode_while_registered(self) -> None:
        from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

        cls = ToolSelectPanelHelper._tool_class_from_space_type("IMAGE_EDITOR")
        ids = set(_flatten(cls._tools["UV"]))
        self.assertIn("turkey.apply_trim", ids)
        self.ext.unregister()
        ids = set(_flatten(cls._tools["UV"]))
        self.assertNotIn("turkey.apply_trim", ids)
        self.ext.register()
