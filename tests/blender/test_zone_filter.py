# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Zone filters: hiding a zone's regions on the overlay, in the picker and in hotspotting.

Clicking through the overlay and the picker needs a window, so that part is checked in
the GUI with simulated events.
"""

import bmesh
import bpy

from .test_hotspot import HotspotTestCase
from .test_sheet import SheetTestCase, _material_with_texture


class ZoneFilterTestCase(SheetTestCase):
    """Two zones with a region each, plus a region without a zone."""

    def setUp(self) -> None:
        super().setUp()
        self.sheet = self.create_sheet()
        for name in ("Iron", "Alu"):
            bpy.ops.turkey.add_zone()
            self.sheet.zones[-1].name = name
        for name, zone in (("Iron panel", 0), ("Alu strip", 1), ("Loose", None)):
            self.sheet.active_zone_index = zone if zone is not None else 0
            bpy.ops.turkey.add_region()
            region = self.sheet.regions[-1]
            region.name = name
            if zone is None:
                region.zone_uid = 0
        self.sheet.regions[0].uv_min, self.sheet.regions[0].uv_max = (0.0, 0.0), (0.5, 0.5)
        self.sheet.regions[1].uv_min, self.sheet.regions[1].uv_max = (0.5, 0.0), (1.0, 1.0)
        self.sheet.regions[2].uv_min, self.sheet.regions[2].uv_max = (0.0, 0.5), (0.5, 1.0)
        self.access = self.ext.props.access


class TestShownRegions(ZoneFilterTestCase):
    def test_new_zones_are_shown(self) -> None:
        self.assertTrue(all(zone.show for zone in self.sheet.zones))
        self.assertEqual(self.access.shown_regions(self.sheet)[0], [0, 1, 2])

    def test_hidden_zone_regions_left_out(self) -> None:
        self.sheet.zones[0].show = False
        indices, rects = self.access.shown_regions(self.sheet)
        self.assertEqual(indices, [1, 2])
        self.assertEqual((rects[0].u_min, rects[0].u_max), (0.5, 1.0))
        self.assertEqual(self.access.hidden_zone_uids(self.sheet), {self.sheet.zones[0].uid})

    def test_regions_without_zone_always_shown(self) -> None:
        for zone in self.sheet.zones:
            zone.show = False
        self.assertEqual(self.access.shown_regions(self.sheet)[0], [2])

    def test_unset_value_reads_as_shown(self) -> None:
        # Zones saved before the filter existed have no stored value.
        zone = self.sheet.zones[0]
        zone.show = False
        zone.property_unset("show")
        self.assertTrue(zone.show)

    def test_overlay_shapes_keep_indices_and_mark_hidden(self) -> None:
        self.sheet.zones[1].show = False
        shapes = self.ext.draw.overlay.region_shapes(self.sheet)
        self.assertEqual([s.label for s in shapes], ["Iron panel", "Alu strip", "Loose"])
        self.assertEqual([s.shown for s in shapes], [True, False, True])


class TestHotspotZones(HotspotTestCase):
    def setUp(self) -> None:
        super().setUp()
        # Small is the best match for a 0.2 m quad; it goes in Iron.
        self.iron = self.sheet.zones[0].uid
        self.sheet.regions["Small"].zone_uid = self.iron
        self.build([(0, 0, 0.2, 0.2)])

    def test_default_is_shown_zones_and_no_zone(self) -> None:
        default = self.ext.ops.hotspot.default_zones
        self.assertEqual(default(self.sheet), {0, self.iron})
        self.sheet.zones[0].show = False
        self.assertEqual(default(self.sheet), {0})

    def test_shown_zone_is_used(self) -> None:
        bpy.ops.turkey.hotspot(variation=0.0)
        self.assertEqual(self.region_of(0), "Small")

    def test_hidden_zone_skipped_by_default(self) -> None:
        self.sheet.zones[0].show = False
        bpy.ops.turkey.hotspot(variation=0.0)
        self.assertNotEqual(self.region_of(0), "Small")

    def test_explicit_use_zones_wins(self) -> None:
        self.sheet.zones[0].show = False
        bpy.ops.turkey.hotspot(variation=0.0, use_zones={str(self.iron)})
        self.assertEqual(self.region_of(0), "Small")

    def test_zone_button_uses_only_that_zone(self) -> None:
        # Only Iron: Small. Only regions without a zone: anything but Small.
        bpy.ops.turkey.hotspot(variation=0.0, zone=self.iron)
        self.assertEqual(self.region_of(0), "Small")
        bpy.ops.turkey.hotspot(variation=0.0, zone=0)
        self.assertNotEqual(self.region_of(0), "Small")


class TestHotspotOtherMaterial(HotspotTestCase):
    def test_material_slot_switches_sheet_and_material(self) -> None:
        other = _material_with_texture("Other trim", (512, 512))
        self.obj.data.materials.append(other)
        self.build([(0, 0, 0.2, 0.2)])
        self.obj.active_material_index = 0
        # Give the second slot its own sheet with one region covering the whole sheet.
        self.obj.active_material_index = 1
        bpy.ops.turkey.create_sheet()
        bpy.ops.turkey.add_region()
        region = other.turkey_trim.regions[0]
        region.uv_min, region.uv_max = (0.0, 0.0), (1.0, 1.0)
        self.obj.active_material_index = 0

        self.assertEqual(bpy.ops.turkey.hotspot(material_slot=1, zone=0), {"FINISHED"})
        self.assertEqual(self.obj.active_material_index, 1)
        bm = bmesh.from_edit_mesh(self.obj.data)
        self.assertEqual([f.material_index for f in bm.faces], [1])
        self.assertAlmostEqual(self.bounds(0)[2], 1.0, places=5)

    def test_bad_slot_is_cancelled(self) -> None:
        self.build([(0, 0, 0.2, 0.2)])
        with self.assertRaisesRegex(RuntimeError, "No such material slot"):
            bpy.ops.turkey.hotspot(material_slot=5)
