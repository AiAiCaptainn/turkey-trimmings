# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Trim sheet materials as assets: marking, metadata sync, save hook, linking."""

import os
import tempfile

import bpy

from .test_sheet import SheetTestCase


class AssetTestCase(SheetTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.sheet = self.create_sheet()
        bpy.ops.turkey.add_zone()
        bpy.ops.turkey.add_zone()
        self.sheet.zones[0].name = "Brushed iron"
        self.sheet.zones[1].name = "Anodized aluminium"
        bpy.ops.turkey.add_region()
        bpy.ops.turkey.add_region()

    def tags(self) -> list[str]:
        return [tag.name for tag in self.material.asset_data.tags]

    def summary(self) -> dict:
        return self.material.asset_data["turkey_trim"].to_dict()


class TestMarkAsset(AssetTestCase):
    def test_mark_creates_asset_with_summary_and_tags(self) -> None:
        self.assertEqual(bpy.ops.turkey.mark_trim_asset(), {"FINISHED"})
        self.assertIsNotNone(self.material.asset_data)
        self.assertEqual(self.tags(), ["trim sheet", "Brushed iron", "Anodized aluminium"])
        summary = self.summary()
        self.assertEqual(summary["region_count"], 2)
        self.assertEqual(summary["zones"], "Brushed iron;Anodized aluminium")
        self.assertEqual(summary["data_version"], self.ext.props.DATA_VERSION)
        self.assertEqual(list(summary["physical_size"]), [2.0, 2.0])

    def test_mark_sets_description_once(self) -> None:
        bpy.ops.turkey.mark_trim_asset()
        self.assertEqual(
            self.material.asset_data.description,
            "Trim sheet with 2 regions: Brushed iron, Anodized aluminium",
        )

    def test_cannot_mark_twice(self) -> None:
        bpy.ops.turkey.mark_trim_asset()
        self.assertFalse(bpy.ops.turkey.mark_trim_asset.poll())

    def test_needs_a_sheet(self) -> None:
        bpy.ops.turkey.clear_sheet("EXEC_DEFAULT")
        self.assertFalse(bpy.ops.turkey.mark_trim_asset.poll())


class TestSync(AssetTestCase):
    def setUp(self) -> None:
        super().setUp()
        bpy.ops.turkey.mark_trim_asset()

    def test_renamed_zone_updates_tags_and_keeps_user_tags(self) -> None:
        self.material.asset_data.tags.new("my tag")
        self.sheet.zones[0].name = "Rusty iron"
        bpy.ops.turkey.sync_trim_assets()
        self.assertEqual(
            sorted(self.tags()),
            sorted(["trim sheet", "Rusty iron", "Anodized aluminium", "my tag"]),
        )
        self.assertEqual(self.summary()["zones"], "Rusty iron;Anodized aluminium")

    def test_user_description_not_overwritten(self) -> None:
        self.material.asset_data.description = "Mine"
        bpy.ops.turkey.add_region()
        bpy.ops.turkey.sync_trim_assets()
        self.assertEqual(self.material.asset_data.description, "Mine")
        self.assertEqual(self.summary()["region_count"], 3)

    def test_removing_sheet_removes_summary_and_our_tags(self) -> None:
        self.material.asset_data.tags.new("my tag")
        bpy.ops.turkey.clear_sheet("EXEC_DEFAULT")
        bpy.ops.turkey.sync_trim_assets()
        self.assertNotIn("turkey_trim", self.material.asset_data)
        self.assertEqual(self.tags(), ["my tag"])

    def test_non_trim_assets_ignored(self) -> None:
        other = bpy.data.materials.new("Other")
        other.asset_mark()
        bpy.ops.turkey.sync_trim_assets()
        self.assertNotIn("turkey_trim", other.asset_data)
        self.assertEqual(len(other.asset_data.tags), 0)

    def test_save_updates_metadata(self) -> None:
        bpy.ops.turkey.add_region()
        with tempfile.TemporaryDirectory() as tmp:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(tmp, "trims.blend"))
        self.assertEqual(self.summary()["region_count"], 3)


class TestLibrary(AssetTestCase):
    """A trim asset saved in one file and used from another."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.turkey.mark_trim_asset()
        self.sheet.regions[0].uv_max = (0.5, 0.25)
        self.tmp = tempfile.TemporaryDirectory()
        self.library = os.path.join(self.tmp.name, "iron_alu.blend")
        bpy.ops.wm.save_as_mainfile(filepath=self.library)
        bpy.ops.wm.read_homefile(use_empty=True)

    def tearDown(self) -> None:
        super().tearDown()
        self.tmp.cleanup()

    def _load(self, link: bool) -> bpy.types.Material:
        with bpy.data.libraries.load(self.library, link=link, assets_only=True) as (_src, dst):
            dst.materials = ["Trim"]
        return dst.materials[0]

    def test_linked_material_keeps_sheet_and_summary(self) -> None:
        material = self._load(link=True)
        self.assertIsNotNone(material.library)
        sheet = material.turkey_trim
        self.assertTrue(sheet.is_trim_sheet)
        self.assertEqual(len(sheet.regions), 2)
        self.assertEqual(tuple(sheet.regions[0].uv_max), (0.5, 0.25))
        self.assertEqual(material.asset_data["turkey_trim"]["region_count"], 2)

    def test_linked_material_is_not_synced(self) -> None:
        material = self._load(link=True)
        self.assertFalse(self.ext.assets.sync_material(material))

    def test_appended_material_keeps_sheet(self) -> None:
        material = self._load(link=False)
        self.assertIsNone(material.library)
        self.assertEqual(len(material.turkey_trim.regions), 2)
