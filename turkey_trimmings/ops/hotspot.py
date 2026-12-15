# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Automatic hotspotting: fit every selected island into its best-matching region."""

import random

import bmesh
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

from ..core.fit import Variation, island_shape
from ..core.hotspot import Candidate, choose_region, variation_tolerance
from ..core.regions import effective_tile_axis, rect_problems
from ..props.access import (
    active_material,
    active_sheet,
    image_size,
    region_rect,
    region_tile_axis,
    zone_by_uid,
)
from ..props.updates import tag_image_editors
from .islands import (
    IslandOptions,
    edge_lengths,
    fit_faces,
    island_uvs,
    material_slot_index,
    plural,
    poll_edit_sheet,
    prepare_islands,
)

# ENUM_FLAG items need power-of-two values and Blender allows up to 32 of them: one for
# "No zone", so 31 zones can be listed.
MAX_LISTED_ZONES = 31

# Blender doesn't keep its own reference to dynamic enum item strings.
_zone_items: list[tuple[str, str, str, int]] = []


def _zone_enum(self, context):
    _zone_items.clear()
    _zone_items.append(("0", "No zone", "Use regions without a zone", 1))
    sheet = active_sheet(context) if context is not None else None
    if sheet is not None:
        for bit, zone in enumerate(sheet.zones[:MAX_LISTED_ZONES], start=1):
            _zone_items.append((str(zone.uid), zone.name, f"Use regions in {zone.name}", 1 << bit))
    return _zone_items


def default_zones(sheet) -> set[int]:
    """Zones used when none are chosen: every shown zone, and regions without a zone."""
    return {0} | {zone.uid for zone in sheet.zones if zone.show}


def _zone_key(sheet, region) -> int:
    """The region's zone uid, or 0 when it has none (or a zone that no longer exists)."""
    return region.zone_uid if zone_by_uid(sheet, region.zone_uid) is not None else 0


def hotspot_candidates(sheet, used_zones: set[int]) -> list[Candidate]:
    size = image_size(sheet)
    width, height = sheet.physical_size
    candidates = []
    for index, region in enumerate(sheet.regions):
        if not region.hotspot or _zone_key(sheet, region) not in used_zones:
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
        description="Change for a different random pick, offset, turn and flip",
        min=0,
        default=0,
    )
    random_offset: BoolProperty(
        name="Offset along strips",
        description="Start each island at a random point along tiling strips, so repeated "
        "pieces show different parts of the strip",
        default=True,
    )
    random_turn: BoolProperty(
        name="Turn 180°",
        description="Randomly turn islands half way round, in regions that allow rotation",
        default=True,
    )
    random_flip: BoolProperty(
        name="Flip",
        description="Randomly mirror islands, in regions that allow flipping",
        default=True,
    )
    use_zones: EnumProperty(
        name="Use zones",
        description="Zones whose regions hotspotting may use. By default, every shown zone",
        items=_zone_enum,
        # Zone ids belong to one sheet, so a value remembered from the last run would be
        # meaningless on another sheet.
        options={"ENUM_FLAG", "SKIP_SAVE"},
    )
    # Set by the sidebar's zone buttons; turned into the two settings above when run.
    zone: IntProperty(
        name="Zone",
        description="Use only the zone with this id. -1 uses Use zones",
        default=-1,
        min=-1,
        options={"HIDDEN", "SKIP_SAVE"},
    )
    material_slot: IntProperty(
        name="Material slot",
        description="Make this material slot active first and use its trim sheet. "
        "-1 uses the active material",
        default=-1,
        min=-1,
        options={"HIDDEN", "SKIP_SAVE"},
    )

    @classmethod
    def poll(cls, context):
        if context.mode == "EDIT_MESH" and context.edit_object is not None:
            # A zone button for another slot switches to it, so look at any trim slot.
            if any(
                slot.material is not None and slot.material.turkey_trim.is_trim_sheet
                for slot in context.edit_object.material_slots
            ):
                return True
        return poll_edit_sheet(cls, context, active_sheet(context))

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(self, "variation", slider=True)
        layout.prop(self, "seed")
        col = layout.column(heading="Randomize", align=True)
        col.prop(self, "random_offset")
        col.prop(self, "random_turn")
        col.prop(self, "random_flip")
        self.draw_island_options(layout)
        col = layout.column(heading="Use zones", align=True)
        col.prop(self, "use_zones", expand=True)

    def _switch_material(self, context) -> bool:
        obj = context.edit_object
        if self.material_slot < 0:
            return True
        if self.material_slot >= len(obj.material_slots):
            self.report({"ERROR"}, "No such material slot")
            return False
        obj.active_material_index = self.material_slot
        self.material_slot = -1
        return True

    def _used_zones(self, sheet) -> set[int]:
        if self.zone >= 0:
            used = {self.zone}
            self.zone = -1
        elif self.properties.is_property_set("use_zones"):
            used = {int(key) for key in self.use_zones}
        else:
            used = default_zones(sheet)
        # Show the choice in the redo panel, so changing it there starts from here.
        listed = {key for key, *_rest in _zone_enum(self, bpy.context)}
        self.use_zones = {str(uid) for uid in used} & listed
        return used

    def execute(self, context):
        if not self._switch_material(context):
            return {"CANCELLED"}
        obj = context.edit_object
        sheet = active_sheet(context)
        if sheet is None or not len(sheet.regions):
            self.report({"WARNING"}, "The active material has no trim regions")
            return {"CANCELLED"}
        candidates = hotspot_candidates(sheet, self._used_zones(sheet))
        if not candidates:
            self.report(
                {"WARNING"},
                "No regions to choose from: check their Hotspot setting and Use zones",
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
            size = island_shape(island_uvs(faces, prepared.uv_layer), edge_lengths(faces, matrix))
            if size is None or size[0] * size[1] <= 0.0:
                skipped += 1
                continue
            # A separate generator per island keeps picks stable when others change.
            rng = random.Random(self.seed * 1_000_003 + number)
            index = choose_region(size, candidates, tolerance, rng)
            fit_faces(
                prepared, island, sheet, sheet.regions[index], slot, matrix, self._vary(rng)
            )
            fitted += 1

        bmesh.update_edit_mesh(obj.data)
        tag_image_editors(context)
        message = f"Hotspotted {plural(fitted, 'island')}"
        if skipped:
            message += f", skipped {skipped} with no area"
        self.report({"INFO"}, message)
        return {"FINISHED"}

    def _vary(self, rng: random.Random) -> Variation:
        # Always draw all three, so switching one option off doesn't change the others.
        turn, flip, offset = rng.random() < 0.5, rng.random() < 0.5, rng.random()
        return Variation(
            turn=turn and self.random_turn,
            flip=flip and self.random_flip,
            offset=offset if self.random_offset else 0.0,
        )


classes = (TURKEY_OT_hotspot,)
