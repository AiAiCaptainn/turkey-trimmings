# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Zone filters: hiding a zone's regions on the overlay, in the picker and in hotspotting.

Clicking through the overlay and the picker needs a window, so that part is checked in
the GUI with simulated events.
"""

import bpy

from .test_hotspot import HotspotTestCase
from .test_sheet import SheetTestCase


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


class TestHotspotSkipsHiddenZones(HotspotTestCase):
    """invoke() doesn't run in headless tests, so its default is tested directly."""

    def setUp(self) -> None:
        super().setUp()
        # Small is the best match for a 0.2 m quad; it goes in Iron.
        self.iron = str(self.sheet.zones[0].uid)
        self.sheet.regions["Small"].zone_uid = self.sheet.zones[0].uid
        self.default = self.ext.ops.hotspot.default_skipped_zones
        self.build([(0, 0, 0.2, 0.2)])

    def test_nothing_skipped_while_all_shown(self) -> None:
        self.assertEqual(self.default(self.sheet, {"0", self.iron}), set())

    def test_hidden_zone_skipped_by_default(self) -> None:
        self.sheet.zones[0].show = False
        skipped = self.default(self.sheet, {"0", self.iron})
        self.assertEqual(skipped, {self.iron})
        bpy.ops.turkey.hotspot(variation=0.0, exclude_zones=skipped)
        self.assertNotEqual(self.region_of(0), "Small")

    def test_only_listed_zones(self) -> None:
        self.sheet.zones[0].show = False
        self.assertEqual(self.default(self.sheet, {"0"}), set())
