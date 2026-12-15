# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Trim sheet data model and editing operators."""

import os
import tempfile
import unittest

import bpy

from .extension_loader import load_extension


def _material_with_texture(name: str, size: tuple[int, int]) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    tree = material.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.new(f"{name}_albedo", *size)
    tree.links.new(tex.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return material


class SheetTestCase(unittest.TestCase):
    def setUp(self) -> None:
        bpy.ops.wm.read_homefile(use_empty=True)
        self.ext = load_extension()
        self.ext.register()
        self.material = _material_with_texture("Trim", (1024, 512))
        mesh = bpy.data.meshes.new("Mesh")
        self.obj = bpy.data.objects.new("Obj", mesh)
        bpy.context.scene.collection.objects.link(self.obj)
        self.obj.data.materials.append(self.material)
        bpy.context.view_layer.objects.active = self.obj

    def tearDown(self) -> None:
        self.ext.unregister()

    def create_sheet(self):
        self.assertEqual(bpy.ops.turkey.create_sheet(), {"FINISHED"})
        return self.material.turkey_trim


class TestEnumNumbers(SheetTestCase):
    def test_tile_axis_items_match_core(self) -> None:
        from bl_ext.turkey_tests.turkey_trimmings.core.regions import TileAxis
        from bl_ext.turkey_tests.turkey_trimmings.props import TILE_AXIS_ITEMS

        self.assertEqual({i[0]: i[3] for i in TILE_AXIS_ITEMS}, {a.name: a.value for a in TileAxis})


class TestCreateSheet(SheetTestCase):
    def test_new_material_is_not_a_sheet(self) -> None:
        sheet = self.material.turkey_trim
        self.assertFalse(sheet.is_trim_sheet)
        self.assertEqual(sheet.data_version, 0)

    def test_create_sets_version_and_detects_image(self) -> None:
        sheet = self.create_sheet()
        self.assertTrue(sheet.is_trim_sheet)
        self.assertEqual(sheet.data_version, self.ext.props.DATA_VERSION)
        self.assertEqual(sheet.image.name, "Trim_albedo")
        self.assertEqual(tuple(sheet.image.size), (1024, 512))

    def test_create_writes_values_explicitly(self) -> None:
        sheet = self.create_sheet()
        for name in self.ext.props.SHEET_STORED_FIELDS:
            with self.subTest(field=name):
                self.assertTrue(sheet.is_property_set(name))

    def test_create_twice_is_refused(self) -> None:
        self.create_sheet()
        self.assertFalse(bpy.ops.turkey.create_sheet.poll())

    def test_fallback_to_first_image_node(self) -> None:
        tree = self.material.node_tree
        tree.links.clear()
        sheet = self.create_sheet()
        self.assertEqual(sheet.image.name, "Trim_albedo")

    def test_no_image_warns_but_creates(self) -> None:
        for node in list(self.material.node_tree.nodes):
            if node.bl_idname == "ShaderNodeTexImage":
                self.material.node_tree.nodes.remove(node)
        sheet = self.create_sheet()
        self.assertTrue(sheet.is_trim_sheet)
        self.assertIsNone(sheet.image)

    def test_clear_removes_everything(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_region()
        self.assertEqual(bpy.ops.turkey.clear_sheet("EXEC_DEFAULT"), {"FINISHED"})
        sheet = self.material.turkey_trim
        self.assertFalse(sheet.is_trim_sheet)
        self.assertEqual(len(sheet.zones), 0)
        self.assertEqual(len(sheet.regions), 0)


class TestZonesAndRegions(SheetTestCase):
    def test_uids_are_unique_and_never_reused(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_region()
        bpy.ops.turkey.add_region()
        uids = [sheet.zones[0].uid, sheet.regions[0].uid, sheet.regions[1].uid]
        self.assertEqual(len(set(uids)), 3)
        bpy.ops.turkey.remove_region()
        bpy.ops.turkey.add_region()
        self.assertNotIn(sheet.regions[-1].uid, uids)

    def test_new_region_has_no_zone_by_default(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        sheet.active_zone_index = 1
        bpy.ops.turkey.add_region()
        self.assertEqual(sheet.regions[0].zone_uid, 0)

    def test_new_region_joins_chosen_zone(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        target = sheet.zones[1].uid
        self.assertEqual(bpy.ops.turkey.set_new_region_zone(zone=str(target)), {"FINISHED"})
        bpy.ops.turkey.add_region()
        self.assertEqual(sheet.regions[0].zone_uid, target)
        bpy.ops.turkey.set_new_region_zone(zone="0")
        bpy.ops.turkey.add_region()
        self.assertEqual(sheet.regions[1].zone_uid, 0)

    def test_removing_chosen_zone_resets_new_region_zone(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        sheet.new_region_zone_uid = sheet.zones[0].uid
        sheet.active_zone_index = 1
        bpy.ops.turkey.remove_zone()
        self.assertEqual(sheet.new_region_zone_uid, sheet.zones[0].uid)
        sheet.active_zone_index = 0
        bpy.ops.turkey.remove_zone()
        self.assertEqual(sheet.new_region_zone_uid, 0)

    def test_files_without_the_setting_read_no_zone(self) -> None:
        sheet = self.create_sheet()
        sheet.property_unset("new_region_zone_uid")
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_region()
        self.assertEqual(sheet.regions[0].zone_uid, 0)

    def test_new_region_without_zones_has_no_zone(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_region()
        self.assertEqual(sheet.regions[0].zone_uid, 0)

    def test_new_items_write_values_explicitly(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_region()
        for group, names in (
            (sheet.zones[0], self.ext.props.ZONE_STORED_FIELDS),
            (sheet.regions[0], self.ext.props.REGION_STORED_FIELDS),
        ):
            for name in names:
                with self.subTest(group=group.name, field=name):
                    self.assertTrue(group.is_property_set(name))

    def test_new_zones_get_different_colors(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        self.assertNotEqual(tuple(sheet.zones[0].color), tuple(sheet.zones[1].color))

    def test_removing_zone_clears_region_references(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        for zone in sheet.zones:
            sheet.new_region_zone_uid = zone.uid
            bpy.ops.turkey.add_region()
        sheet.active_zone_index = 0
        bpy.ops.turkey.remove_zone()
        self.assertEqual(sheet.regions[0].zone_uid, 0)
        self.assertEqual(sheet.regions[1].zone_uid, sheet.zones[0].uid)

    def test_set_region_zone(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        sheet.active_zone_index = 0
        bpy.ops.turkey.add_region()
        target = sheet.zones[1].uid
        self.assertEqual(bpy.ops.turkey.set_region_zone(zone=str(target)), {"FINISHED"})
        self.assertEqual(sheet.regions[0].zone_uid, target)
        bpy.ops.turkey.set_region_zone(zone="0")
        self.assertEqual(sheet.regions[0].zone_uid, 0)

    def test_remove_last_region_clamps_index(self) -> None:
        sheet = self.create_sheet()
        bpy.ops.turkey.add_region()
        bpy.ops.turkey.add_region()
        bpy.ops.turkey.remove_region()
        self.assertEqual(sheet.active_region_index, 0)
        bpy.ops.turkey.remove_region()
        self.assertEqual(len(sheet.regions), 0)
        self.assertFalse(bpy.ops.turkey.remove_region.poll())


class TestRoundTrip(SheetTestCase):
    def test_save_and_reload_keeps_everything(self) -> None:
        sheet = self.create_sheet()
        sheet.physical_size = (4.0, 2.0)
        sheet.padding_px = 4
        bpy.ops.turkey.add_zone()
        sheet.zones[0].name = "Brushed iron"
        sheet.zones[0].show = False
        bpy.ops.turkey.add_region()
        region = sheet.regions[0]
        region.name = "Strip"
        region.uv_min = (0.0, 0.0)
        region.uv_max = (0.125, 1.0)
        region.tile_axis = "V"
        region.allow_rotate = False
        region.allow_flip = True
        region.hotspot = False
        self.material.use_fake_user = True
        self.material.turkey_trim.image.use_fake_user = True
        expected = _dump(self.material.turkey_trim)

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "roundtrip.blend")
            bpy.ops.wm.save_as_mainfile(filepath=path)
            bpy.ops.wm.open_mainfile(filepath=path)
            self.assertEqual(_dump(bpy.data.materials["Trim"].turkey_trim), expected)


def _dump(sheet) -> dict:
    def group(g, names):
        return {n: _plain(getattr(g, n)) for n in names}

    return {
        "sheet": group(sheet, ("data_version", "is_trim_sheet", "physical_size", "padding_px",
                               "next_uid")),
        "image": sheet.image.name if sheet.image else None,
        "zones": [group(z, ("uid", "name", "color", "show")) for z in sheet.zones],
        "regions": [
            group(r, ("uid", "name", "zone_uid", "uv_min", "uv_max", "tile_axis",
                      "allow_rotate", "allow_flip", "hotspot"))
            for r in sheet.regions
        ],
    }


def _plain(value):
    if hasattr(value, "__len__") and not isinstance(value, str):
        return tuple(round(v, 6) for v in value)
    return value
