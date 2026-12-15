# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Operators for using trim sheet materials as assets."""

import bpy

from ..assets import sync_all, sync_material
from ..core.asset_summary import default_description
from ..props.access import active_material, active_sheet, is_editable


class TURKEY_OT_mark_trim_asset(bpy.types.Operator):
    bl_idname = "turkey.mark_trim_asset"
    bl_label = "Mark as trim asset"
    bl_description = (
        "Mark the material as an asset, with its trim sheet summary and tags, "
        "so it shows up in the Asset Browser"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        material = active_material(context)
        if not is_editable(material) or active_sheet(context) is None:
            cls.poll_message_set("Needs a local material with a trim sheet")
            return False
        if material.asset_data is not None:
            cls.poll_message_set("The material is already an asset")
            return False
        return True

    def execute(self, context):
        material = active_material(context)
        sheet = material.turkey_trim
        material.asset_mark()
        material.asset_generate_preview()
        asset_data = material.asset_data
        if not asset_data.description:
            asset_data.description = default_description(
                len(sheet.regions), [zone.name for zone in sheet.zones]
            )
        sync_material(material)
        self.report({"INFO"}, f'"{material.name}" is now a trim asset')
        return {"FINISHED"}


class TURKEY_OT_sync_trim_assets(bpy.types.Operator):
    bl_idname = "turkey.sync_trim_assets"
    bl_label = "Update asset metadata"
    bl_description = (
        "Update the trim summary and tags of every material asset in this file. "
        "This also happens automatically on save"
    )
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        count = sync_all(bpy.data)
        noun = "asset" if count == 1 else "assets"
        self.report({"INFO"}, f"Updated {count} material {noun}")
        return {"FINISHED"}


classes = (TURKEY_OT_mark_trim_asset, TURKEY_OT_sync_trim_assets)
