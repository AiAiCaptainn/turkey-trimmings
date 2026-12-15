# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Automatic hotspotting: fit every selected island into its best-matching region."""

import random

import bmesh
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty

from ..core.fit import aligned_size, island_area
from ..core.hotspot import Candidate, choose_region, island_physical_size, variation_tolerance
from ..core.regions import effective_tile_axis, rect_problems
from ..props.access import (
    active_material,
    active_sheet,
    hidden_zone_uids,
    image_size,
    region_rect,
    region_tile_axis,
    zone_by_uid,
)
from ..props.updates import tag_image_editors
from .islands import (
    IslandOptions,
    fit_faces,
    island_uvs,
    material_slot_index,
    plural,
    poll_edit_sheet,
    prepare_islands,
    world_area,
)

# Blender doesn't keep its own reference to dynamic enum item strings.
_zone_filter_items: list[tuple[str, str, str, int]] = []


def _zone_filter(self, context):
    _zone_filter_items.clear()
    _zone_filter_items.append(("0", "No zone", "Regions without a zone", 1))
    sheet = active_sheet(context) if context is not None else None
    if sheet is not None:
        # ENUM_FLAG items need power-of-two values; Blender allows up to 32 of them.
        for bit, zone in enumerate(sheet.zones[:31], start=1):
            _zone_filter_items.append(
                (str(zone.uid), zone.name, f"Don't use regions in {zone.name}", 1 << bit)
            )
    return _zone_filter_items


def default_skipped_zones(sheet, listed: set[str]) -> set[str]:
    """Skip zones value for a run from the UI: the hidden zones that the Skip zones
    option lists (it can't hold any other value)."""
    return {str(uid) for uid in hidden_zone_uids(sheet)} & listed


def _zone_key(sheet, region) -> int:
    """The region's zone uid, or 0 when it has none (or a zone that no longer exists)."""
    return region.zone_uid if zone_by_uid(sheet, region.zone_uid) is not None else 0


def hotspot_candidates(sheet, excluded_zones: set[int]) -> list[Candidate]:
    size = image_size(sheet)
    width, height = sheet.physical_size
    candidates = []
    for index, region in enumerate(sheet.regions):
        if not region.hotspot or _zone_key(sheet, region) in excluded_zones:
            continue
        rect = region_rect(region)
        if rect.width <= 0.0 or rect.height <= 0.0:
            continue
        problems = rect_problems(rect, region_tile_axis(region), size)
        if any(p.startswith(("No area", "Outside")) for p in problems):
            continue
        candidates.append(
            Candidate(
                index=index,
                size=(rect.width * width, rect.height * height),
                tile_axis=effective_tile_axis(rect, region_tile_axis(region), size),
                allow_rotate=region.allow_rotate,
            )
        )
    return candidates


class TURKEY_OT_hotspot(IslandOptions, bpy.types.Operator):
    bl_idname = "turkey.hotspot"
    bl_label = "Hotspot selected faces"
    bl_description = (
        "Fit each selected UV island into the trim region that best matches its shape "
        "and real-world size"
    )
    bl_options = {"REGISTER", "UNDO"}

    variation: FloatProperty(
        name="Variation",
        description="Regions that fit up to this much worse than the best match count as "
        "equally good, and one is picked at random. 0 always takes the best match",
        subtype="FACTOR",
        min=0.0,
        max=1.0,
        default=0.1,
    )
    seed: IntProperty(
        name="Seed",
        description="Change to get a different random pick among equally good regions",
        min=0,
        default=0,
    )
    exclude_zones: EnumProperty(
        name="Skip zones",
        description="Zones whose regions hotspotting must not use. Hidden zones are "
        "skipped by default",
        items=_zone_filter,
        # Zone ids belong to one sheet, so a value remembered from the last run would be
        # meaningless on another sheet.
        options={"ENUM_FLAG", "SKIP_SAVE"},
    )

    @classmethod
    def poll(cls, context):
        return poll_edit_sheet(cls, context, active_sheet(context))

    def invoke(self, context, event):
        if not self.properties.is_property_set("exclude_zones"):
            listed = {key for key, *_rest in _zone_filter(self, context)}
            self.exclude_zones = default_skipped_zones(active_sheet(context), listed)
        return self.execute(context)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(self, "variation", slider=True)
        layout.prop(self, "seed")
        self.draw_island_options(layout)
        col = layout.column(heading="Skip zones", align=True)
        col.prop(self, "exclude_zones", expand=True)

    def execute(self, context):
        obj = context.edit_object
        sheet = active_sheet(context)
        excluded = {int(key) for key in self.exclude_zones}
        candidates = hotspot_candidates(sheet, excluded)
        if not candidates:
            self.report(
                {"WARNING"},
                "No regions to choose from: check their Hotspot setting and the zone filter",
            )
            return {"CANCELLED"}

        prepared = prepare_islands(obj.data, self.island_split_angle())
        if isinstance(prepared, str):
            self.report({"WARNING"}, prepared)
            return {"CANCELLED"}

        slot = (
            material_slot_index(obj, active_material(context)) if self.assign_material else None
        )
        tolerance = variation_tolerance(self.variation)
        matrix = obj.matrix_world
        fitted = skipped = 0
        for number, island in enumerate(prepared.islands):
            faces = prepared.faces(island)
            uvs = island_uvs(faces, prepared.uv_layer)
            size = island_physical_size(
                aligned_size([p for face in uvs for p in face]),
                island_area(uvs),
                world_area(faces, matrix),
            )
            if size is None:
                skipped += 1
                continue
            # A separate generator per island keeps picks stable when others change.
            rng = random.Random(self.seed * 1_000_003 + number)
            index = choose_region(size, candidates, tolerance, rng)
            fit_faces(prepared, island, sheet, sheet.regions[index], slot)
            fitted += 1

        bmesh.update_edit_mesh(obj.data)
        tag_image_editors(context)
        message = f"Hotspotted {plural(fitted, 'island')}"
        if skipped:
            message += f", skipped {skipped} with no area"
        self.report({"INFO"}, message)
        return {"FINISHED"}


classes = (TURKEY_OT_hotspot,)
