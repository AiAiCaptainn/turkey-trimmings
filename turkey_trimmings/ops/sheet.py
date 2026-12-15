# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Operators that create and edit trim sheet definitions."""

import bpy
from bpy.props import EnumProperty

from ..core.edit import copy_name, place_beside
from ..props import (
    DATA_VERSION,
    REGION_STORED_FIELDS,
    SHEET_STORED_FIELDS,
    ZONE_STORED_FIELDS,
)
from ..props.access import (
    active_material,
    active_sheet,
    allocate_uid,
    find_sheet_image,
    is_editable,
    region_rect,
    store_fields,
    zone_by_uid,
)
from ..props.updates import tag_image_editors

# Distinct, readable overlay colors, cycled for new zones.
ZONE_PALETTE = (
    (0.95, 0.55, 0.20, 1.0),
    (0.25, 0.65, 0.95, 1.0),
    (0.45, 0.85, 0.35, 1.0),
    (0.90, 0.35, 0.60, 1.0),
    (0.95, 0.85, 0.25, 1.0),
    (0.60, 0.45, 0.95, 1.0),
)


def _editable_sheet(context: bpy.types.Context):
    material = active_material(context)
    if not is_editable(material):
        return None
    return active_sheet(context)


class TURKEY_OT_create_sheet(bpy.types.Operator):
    bl_idname = "turkey.create_sheet"
    bl_label = "Create trim sheet"
    bl_description = "Store a trim sheet definition on the active material"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        material = active_material(context)
        if not is_editable(material):
            cls.poll_message_set("Needs an active material that isn't linked from a library")
            return False
        if material.turkey_trim.is_trim_sheet:
            cls.poll_message_set("The material already has a trim sheet")
            return False
        return True

    def execute(self, context):
        material = active_material(context)
        sheet = material.turkey_trim
        sheet.is_trim_sheet = True
        sheet.data_version = DATA_VERSION
        store_fields(sheet, SHEET_STORED_FIELDS)
        if sheet.image is None:
            sheet.image = find_sheet_image(material)
        if sheet.image is None:
            self.report({"WARNING"}, "No image texture found. Pick the sheet image by hand")
        tag_image_editors(context)
        return {"FINISHED"}


class TURKEY_OT_clear_sheet(bpy.types.Operator):
    bl_idname = "turkey.clear_sheet"
    bl_label = "Remove trim sheet"
    bl_description = "Delete the trim sheet definition from the active material"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _editable_sheet(context) is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event, message="Delete all zones and regions of this trim sheet?"
        )

    def execute(self, context):
        active_material(context).property_unset("turkey_trim")
        tag_image_editors(context)
        return {"FINISHED"}


class TURKEY_OT_add_zone(bpy.types.Operator):
    bl_idname = "turkey.add_zone"
    bl_label = "Add zone"
    bl_description = "Add a zone (surface type) to the trim sheet"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _editable_sheet(context) is not None

    def execute(self, context):
        sheet = active_sheet(context)
        count = len(sheet.zones)
        zone = sheet.zones.add()
        zone.uid = allocate_uid(sheet)
        zone.name = f"Zone {count + 1}"
        zone.color = ZONE_PALETTE[count % len(ZONE_PALETTE)]
        store_fields(zone, ZONE_STORED_FIELDS)
        sheet.active_zone_index = count
        tag_image_editors(context)
        return {"FINISHED"}


class TURKEY_OT_remove_zone(bpy.types.Operator):
    bl_idname = "turkey.remove_zone"
    bl_label = "Remove zone"
    bl_description = "Remove the active zone. Its regions are left without a zone"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        sheet = _editable_sheet(context)
        return sheet is not None and sheet.active_zone_index < len(sheet.zones)

    def execute(self, context):
        sheet = active_sheet(context)
        index = sheet.active_zone_index
        uid = sheet.zones[index].uid
        for region in sheet.regions:
            if region.zone_uid == uid:
                region.zone_uid = 0
        if sheet.new_region_zone_uid == uid:
            sheet.new_region_zone_uid = 0
        sheet.zones.remove(index)
        sheet.active_zone_index = max(0, min(index, len(sheet.zones) - 1))
        tag_image_editors(context)
        return {"FINISHED"}


class TURKEY_OT_add_region(bpy.types.Operator):
    bl_idname = "turkey.add_region"
    bl_label = "Add region"
    bl_description = (
        "Add a region to the trim sheet, in the zone chosen under \"New regions\""
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _editable_sheet(context) is not None

    def execute(self, context):
        add_region(active_sheet(context))
        tag_image_editors(context)
        return {"FINISHED"}


def add_region(sheet):
    """Add a region in the sheet's zone for new regions, with every field stored, and
    make it active."""
    count = len(sheet.regions)
    region = sheet.regions.add()
    region.uid = allocate_uid(sheet)
    region.name = f"Region {count + 1}"
    if zone_by_uid(sheet, sheet.new_region_zone_uid) is not None:
        region.zone_uid = sheet.new_region_zone_uid
    store_fields(region, REGION_STORED_FIELDS)
    sheet.active_region_index = count
    return region


class TURKEY_OT_duplicate_region(bpy.types.Operator):
    bl_idname = "turkey.duplicate_region"
    bl_label = "Duplicate region"
    bl_description = (
        "Copy the active region (size, zone, tiling and options) and place the copy "
        "right beside it"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        sheet = _editable_sheet(context)
        return sheet is not None and sheet.active_region_index < len(sheet.regions)

    def execute(self, context):
        sheet = active_sheet(context)
        source_index = sheet.active_region_index
        others = [region_rect(r) for r in sheet.regions]
        taken = {r.name for r in sheet.regions}
        copy = add_region(sheet)
        source = sheet.regions[source_index]
        for name in REGION_STORED_FIELDS:
            if name != "uid":
                setattr(copy, name, getattr(source, name))
        copy.name = copy_name(source.name, taken)
        rect = place_beside(region_rect(source), others)
        copy.uv_min, copy.uv_max = (rect.u_min, rect.v_min), (rect.u_max, rect.v_max)
        tag_image_editors(context)
        return {"FINISHED"}


class TURKEY_OT_remove_region(bpy.types.Operator):
    bl_idname = "turkey.remove_region"
    bl_label = "Remove region"
    bl_description = "Remove the active region"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        sheet = _editable_sheet(context)
        return sheet is not None and sheet.active_region_index < len(sheet.regions)

    def execute(self, context):
        sheet = active_sheet(context)
        index = sheet.active_region_index
        sheet.regions.remove(index)
        sheet.active_region_index = max(0, min(index, len(sheet.regions) - 1))
        tag_image_editors(context)
        return {"FINISHED"}


# Blender doesn't keep its own reference to dynamic enum item strings, so they must
# stay alive here or the menu can show garbage.
_zone_items_cache: list[tuple[str, str, str]] = []
_new_zone_items_cache: list[tuple[str, str, str]] = []


def _fill_zone_items(cache, context, none_text: str, zone_text: str):
    cache.clear()
    cache.append(("0", "No zone", none_text))
    sheet = active_sheet(context) if context is not None else None
    if sheet is not None:
        for zone in sheet.zones:
            cache.append((str(zone.uid), zone.name, zone_text.format(zone.name)))
    return cache


def _zone_items(self, context):
    return _fill_zone_items(
        _zone_items_cache, context, "The region belongs to no zone", "Move the region to {}"
    )


def _new_zone_items(self, context):
    return _fill_zone_items(
        _new_zone_items_cache, context, "New regions get no zone", "New regions go in {}"
    )


class TURKEY_OT_set_region_zone(bpy.types.Operator):
    bl_idname = "turkey.set_region_zone"
    bl_label = "Set region zone"
    bl_description = "Choose the zone the active region belongs to"
    bl_options = {"REGISTER", "UNDO"}

    # Not stored data: an operator argument, so dynamic items are safe here.
    zone: EnumProperty(name="Zone", items=_zone_items)

    @classmethod
    def poll(cls, context):
        sheet = _editable_sheet(context)
        return sheet is not None and sheet.active_region_index < len(sheet.regions)

    def execute(self, context):
        sheet = active_sheet(context)
        uid = int(self.zone)
        if uid != 0 and zone_by_uid(sheet, uid) is None:
            self.report({"ERROR"}, "That zone no longer exists")
            return {"CANCELLED"}
        sheet.regions[sheet.active_region_index].zone_uid = uid
        tag_image_editors(context)
        return {"FINISHED"}


class TURKEY_OT_set_new_region_zone(bpy.types.Operator):
    bl_idname = "turkey.set_new_region_zone"
    bl_label = "Zone for new regions"
    bl_description = "Choose the zone that new regions are added to, or no zone"
    bl_options = {"REGISTER", "UNDO"}

    zone: EnumProperty(name="Zone", items=_new_zone_items)

    @classmethod
    def poll(cls, context):
        return _editable_sheet(context) is not None

    def execute(self, context):
        sheet = active_sheet(context)
        uid = int(self.zone)
        if uid != 0 and zone_by_uid(sheet, uid) is None:
            self.report({"ERROR"}, "That zone no longer exists")
            return {"CANCELLED"}
        sheet.new_region_zone_uid = uid
        return {"FINISHED"}


classes = (
    TURKEY_OT_create_sheet,
    TURKEY_OT_clear_sheet,
    TURKEY_OT_add_zone,
    TURKEY_OT_remove_zone,
    TURKEY_OT_add_region,
    TURKEY_OT_duplicate_region,
    TURKEY_OT_remove_region,
    TURKEY_OT_set_region_zone,
    TURKEY_OT_set_new_region_zone,
)
