# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Drag-editing regions: the tool, its keymaps and the operator's helpers.

The modal drag itself needs a window and mouse events, so it is checked in the GUI with
simulated events rather than here.
"""

import bpy

from .test_apply import _flatten
from .test_sheet import SheetTestCase

KEYMAPS = (
    "Image Editor Tool: Uv, Edit Trim Regions",
    "Image Editor Tool: View, Edit Trim Regions",
)


class TestEditTool(SheetTestCase):
    def _tool_ids(self, mode: str) -> set:
        from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

        cls = ToolSelectPanelHelper._tool_class_from_space_type("IMAGE_EDITOR")
        return set(_flatten(cls._tools[mode]))

    def test_listed_in_uv_and_view_modes_while_registered(self) -> None:
        for mode in ("UV", "VIEW"):
            self.assertIn("turkey.edit_regions", self._tool_ids(mode))
        self.ext.unregister()
        for mode in ("UV", "VIEW"):
            self.assertNotIn("turkey.edit_regions", self._tool_ids(mode))
        self.ext.register()

    def test_keymaps(self) -> None:
        kc = bpy.context.window_manager.keyconfigs.addon
        for name in KEYMAPS:
            items = [
                (i.idname, i.type, i.shift, bool(i.properties.new_region))
                if i.idname == "turkey.drag_region"
                else (i.idname, i.type, i.shift, None)
                for i in kc.keymaps[name].keymap_items
            ]
            self.assertIn(("turkey.drag_region", "LEFTMOUSE", False, False), items)
            self.assertIn(("turkey.drag_region", "LEFTMOUSE", True, True), items)
            self.assertIn(("turkey.remove_region", "X", False, None), items)
            self.assertIn(("turkey.remove_region", "DEL", False, None), items)

    def test_keymaps_removed_on_unregister(self) -> None:
        kc = bpy.context.window_manager.keyconfigs.addon
        self.ext.unregister()
        names = {km.name for km in kc.keymaps}
        self.ext.register()
        for name in KEYMAPS:
            self.assertNotIn(name, names)

    def test_drag_needs_an_image_editor(self) -> None:
        self.create_sheet()
        self.assertFalse(bpy.ops.turkey.drag_region.poll())


class TestEditHelpers(SheetTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ops_edit = self.ext.ops.edit
        self.ops_sheet = self.ext.ops.sheet
        self.core = self.ext.core.regions

    def test_add_region_joins_new_region_zone_and_becomes_active(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        sheet.new_region_zone_uid = sheet.zones[0].uid
        bpy.ops.turkey.add_region()
        region = self.ops_sheet.add_region(sheet)
        self.assertEqual(sheet.active_region_index, 1)
        self.assertEqual(region.zone_uid, sheet.zones[0].uid)
        self.assertEqual(region.name, "Region 2")
        self.assertNotEqual(region.uid, sheet.regions[0].uid)
        # Stored explicitly, like regions added from the panel.
        self.assertTrue(region.is_property_set("tile_axis"))

    def test_set_region_rect(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_region()
        rect = self.core.Rect(0.25, 0.5, 0.75, 0.625)
        self.ops_edit.set_region_rect(sheet.regions[0], rect)
        self.assertEqual(tuple(sheet.regions[0].uv_min), (0.25, 0.5))
        self.assertEqual(tuple(sheet.regions[0].uv_max), (0.75, 0.625))

    def test_describe_rect_in_pixels(self) -> None:
        rect = self.core.Rect(0.25, 0.5, 0.75, 0.625)
        text = self.ops_edit.describe_rect("Panel", rect, (1024, 512))
        self.assertEqual(text, "Panel: 256, 256 to 768, 320 px (512 × 64)")

    def test_describe_rect_without_image(self) -> None:
        rect = self.core.Rect(0.25, 0.5, 0.75, 0.625)
        text = self.ops_edit.describe_rect("Panel", rect, (0, 0))
        self.assertIn("U 0.2500 to 0.7500", text)

    def test_rect_to_pixels(self) -> None:
        rect = self.core.Rect(0.25, 0.5, 0.75, 1.0)
        px = self.ops_edit.rect_to_pixels(rect, (10.0, 20.0, 400.0, 200.0))
        self.assertEqual((px.u_min, px.v_min, px.u_max, px.v_max), (110.0, 120.0, 310.0, 220.0))


class TestDuplicateRegion(SheetTestCase):
    def test_copy_beside_with_same_settings(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_region()
        source = sheet.regions[0]
        # The copy keeps the source's zone, not the zone chosen for new regions.
        source.zone_uid = sheet.zones[1].uid
        sheet.new_region_zone_uid = sheet.zones[0].uid
        source.name = "Panel"
        source.uv_min, source.uv_max = (0.25, 0.0), (0.5, 0.25)
        source.allow_rotate, source.allow_flip, source.hotspot = False, True, False
        self.assertEqual(bpy.ops.turkey.duplicate_region(), {"FINISHED"})

        self.assertEqual(len(sheet.regions), 2)
        self.assertEqual(sheet.active_region_index, 1)
        copy = sheet.regions[1]
        self.assertEqual(copy.name, "Panel.001")
        self.assertNotEqual(copy.uid, source.uid)
        self.assertEqual(copy.zone_uid, source.zone_uid)
        self.assertEqual((copy.allow_rotate, copy.allow_flip, copy.hotspot), (False, True, False))
        self.assertEqual(tuple(copy.uv_min), (0.5, 0.0))
        self.assertEqual(tuple(copy.uv_max), (0.75, 0.25))
        for name in self.ext.props.REGION_STORED_FIELDS:
            self.assertTrue(copy.is_property_set(name), name)

    def test_needs_an_active_region(self) -> None:
        self.create_sheet()
        self.assertFalse(bpy.ops.turkey.duplicate_region.poll())
