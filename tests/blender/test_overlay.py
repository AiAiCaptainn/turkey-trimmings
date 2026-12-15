# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""UV editor overlay: handler lifecycle, visibility rules and region shapes.

Background mode has no GPU context, so the drawing itself is checked by hand in the
UI. These tests cover everything up to the GPU calls.
"""

import unittest
from types import SimpleNamespace

import bpy

from .test_sheet import SheetTestCase


def _space(show_overlays=True, image=None):
    return SimpleNamespace(overlay=SimpleNamespace(show_overlays=show_overlays), image=image)


def _wm(show_regions=True):
    return SimpleNamespace(turkey_overlay=SimpleNamespace(show_regions=show_regions))


class TestHandlerLifecycle(SheetTestCase):
    def test_image_editor_and_viewport_handlers_while_registered(self) -> None:
        spaces = [(space, region) for space, _handle, region in self.ext.draw._handlers]
        self.assertEqual(
            spaces,
            [(bpy.types.SpaceImageEditor, "WINDOW"), (bpy.types.SpaceView3D, "WINDOW")],
        )
        self.ext.unregister()
        self.assertEqual(self.ext.draw._handlers, [])
        self.ext.register()

    def test_overlay_settings_on_window_manager(self) -> None:
        settings = bpy.context.window_manager.turkey_overlay
        self.assertTrue(settings.show_regions)
        self.assertTrue(settings.show_labels)


class TestVisibleSheet(SheetTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.sheet = self.create_sheet()
        self.visible = self.ext.draw.overlay.visible_sheet

    def test_shown_over_sheet_image(self) -> None:
        self.assertIsNotNone(self.visible(_space(image=self.sheet.image), _wm(), self.sheet))

    def test_shown_over_empty_editor(self) -> None:
        self.assertIsNotNone(self.visible(_space(image=None), _wm(), self.sheet))

    def test_shown_over_other_image_of_the_material(self) -> None:
        normal = bpy.data.images.new("Trim_normal", 8, 8)
        tree = self.material.node_tree
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = normal
        self.assertIsNotNone(self.visible(_space(image=normal), _wm(), self.sheet))

    def test_shown_over_image_inside_node_group(self) -> None:
        rough = bpy.data.images.new("Trim_rough", 8, 8)
        group = bpy.data.node_groups.new("Maps", "ShaderNodeTree")
        group.nodes.new("ShaderNodeTexImage").image = rough
        self.material.node_tree.nodes.new("ShaderNodeGroup").node_tree = group
        self.assertIsNotNone(self.visible(_space(image=rough), _wm(), self.sheet))

    def test_hidden_over_other_image(self) -> None:
        other = bpy.data.images.new("Other", 8, 8)
        self.assertIsNone(self.visible(_space(image=other), _wm(), self.sheet))

    def test_hidden_when_overlays_off(self) -> None:
        self.assertIsNone(self.visible(_space(show_overlays=False), _wm(), self.sheet))

    def test_hidden_when_region_overlay_off(self) -> None:
        self.assertIsNone(self.visible(_space(), _wm(show_regions=False), self.sheet))

    def test_hidden_without_sheet(self) -> None:
        self.assertIsNone(self.visible(_space(), _wm(), None))


class TestRegionShapes(SheetTestCase):
    def test_shapes_follow_regions(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_region()
        sheet.regions[0].uv_max = (0.5, 0.5)
        bpy.ops.turkey.set_region_zone(zone="0")
        bpy.ops.turkey.add_region()
        bad = sheet.regions[1]
        bad.uv_min = (0.3, 0.3)
        bad.uv_max = (1.0, 0.6)
        bad.tile_axis = "U"
        bad.zone_uid = sheet.zones[0].uid
        sheet.active_region_index = 1

        overlay = self.ext.draw.overlay
        no_zone, zoned = overlay.region_shapes(sheet)
        self.assertEqual(no_zone.color, self.ext.core.overlay.NO_ZONE_COLOR)
        self.assertFalse(no_zone.is_active)
        self.assertFalse(no_zone.has_problem)
        self.assertEqual(no_zone.rect.u_max, 0.5)

        self.assertEqual(zoned.color, tuple(sheet.zones[0].color))
        self.assertTrue(zoned.is_active)
        self.assertTrue(zoned.has_problem)
        self.assertEqual(zoned.label, bad.name)


if __name__ == "__main__":
    unittest.main()
