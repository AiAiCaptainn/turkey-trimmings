# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Trim sheet editing panels: in Material Properties and in the UV editor sidebar."""

import bpy

from ..core.asset_summary import SUMMARY_KEY, is_relative_path, split_list
from ..core.regions import pixel_rect, rect_problems
from ..props import DATA_VERSION
from ..props.access import (
    active_material,
    image_size,
    is_editable,
    region_rect,
    region_tile_axis,
    zone_by_uid,
)


class TURKEY_UL_zones(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname):
        row = layout.row(align=True)
        sub = row.row()
        sub.ui_units_x = 1.2
        sub.prop(item, "color", text="")
        row.prop(item, "name", text="", emboss=False)
        icon = "HIDE_OFF" if item.show else "HIDE_ON"
        row.prop(item, "show", text="", emboss=False, icon=icon)


class TURKEY_UL_regions(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname):
        sheet = data
        problems = rect_problems(region_rect(item), region_tile_axis(item), image_size(sheet))
        zone = zone_by_uid(sheet, item.zone_uid)
        row = layout.row(align=True)
        row.alert = bool(problems)
        # Greyed out while the region's zone is hidden.
        row.active = zone is None or zone.show
        row.prop(item, "name", text="", emboss=False, icon="ERROR" if problems else "NONE")
        if zone is not None:
            row.label(text=zone.name)
        if item.tile_axis != "NONE":
            row.label(text="", icon="ARROW_LEFTRIGHT" if item.tile_axis == "U" else "SORT_DESC")
        if not item.hotspot:
            row.label(text="", icon="HAND")


def _draw_sheet_settings(layout, sheet) -> None:
    layout.template_ID(sheet, "image", open="image.open")
    size = image_size(sheet)
    if size[0] > 0 and size[1] > 0:
        layout.label(text=f"{size[0]} × {size[1]} px", icon="TEXTURE")
    else:
        layout.label(text="No image: pixel snapping off", icon="INFO")

    col = layout.column(align=True)
    col.prop(sheet, "physical_size", index=0, text="Width")
    col.prop(sheet, "physical_size", index=1, text="Height")
    layout.prop(sheet, "padding_px")


def _draw_zones(layout, sheet) -> None:
    header, body = layout.panel("TURKEY_zones", default_closed=False)
    header.label(text=f"Zones ({len(sheet.zones)})")
    if body is None:
        return
    row = body.row()
    row.template_list(
        "TURKEY_UL_zones", "", sheet, "zones", sheet, "active_zone_index", rows=3
    )
    col = row.column(align=True)
    col.operator("turkey.add_zone", icon="ADD", text="")
    col.operator("turkey.remove_zone", icon="REMOVE", text="")


def _draw_region_details(layout, sheet, region) -> None:
    layout.prop(region, "name")

    zone = zone_by_uid(sheet, region.zone_uid)
    # Match the label column of use_property_split rows.
    split = layout.split(factor=0.4)
    label = split.row()
    label.alignment = "RIGHT"
    label.label(text="Zone")
    split.operator_menu_enum(
        "turkey.set_region_zone", "zone", text=zone.name if zone else "No zone"
    )

    rect = region_rect(region)
    size = image_size(sheet)
    col = layout.column(align=True)
    col.prop(region, "uv_min")
    col.prop(region, "uv_max")
    px = pixel_rect(rect, size)
    if px is not None:
        x0, y0, x1, y1 = px
        layout.label(text=f"{x0}, {y0} → {x1}, {y1} px  ({x1 - x0} × {y1 - y0})")

    layout.row().prop(region, "tile_axis", expand=True)
    col = layout.column(heading="Allow")
    col.prop(region, "allow_rotate", text="Rotation")
    col.prop(region, "allow_flip", text="Flip")
    layout.prop(region, "hotspot")

    for problem in rect_problems(rect, region_tile_axis(region), size):
        row = layout.row()
        row.alert = True
        row.label(text=problem, icon="ERROR")

    layout.separator()
    layout.operator("turkey.apply_region", icon="UV")


def _draw_regions(layout, sheet) -> None:
    header, body = layout.panel("TURKEY_regions", default_closed=False)
    header.label(text=f"Regions ({len(sheet.regions)})")
    if body is None:
        return
    row = body.row()
    row.template_list(
        "TURKEY_UL_regions", "", sheet, "regions", sheet, "active_region_index", rows=5
    )
    col = row.column(align=True)
    col.operator("turkey.add_region", icon="ADD", text="")
    col.operator("turkey.remove_region", icon="REMOVE", text="")

    if sheet.active_region_index < len(sheet.regions):
        _draw_region_details(body.column(), sheet, sheet.regions[sheet.active_region_index])


def _draw_asset(layout, material) -> None:
    header, body = layout.panel("TURKEY_asset", default_closed=True)
    asset_data = material.asset_data
    header.label(text="Asset" if asset_data is None else "Asset (marked)")
    if body is None:
        return

    if asset_data is None:
        body.operator("turkey.mark_trim_asset", icon="ASSET_MANAGER")
        body.label(text="Save the file inside an asset library folder", icon="INFO")
        return

    summary = asset_data.get(SUMMARY_KEY)
    tags = split_list(str(summary.get("tags", ""))) if summary is not None else []
    tag_col = body.column(align=True)
    if tags:
        tag_col.label(text="Tags added by Turkey Trimmings:", icon="BOOKMARKS")
        for tag in tags:
            tag_col.label(text=tag, icon="DOT")
    else:
        tag_col.label(text="Tags: not synced yet", icon="BOOKMARKS")
    row = body.row(heading="Import method")
    row.prop(asset_data, "use_preferred_import_method", text="")
    sub = row.row()
    sub.active = asset_data.use_preferred_import_method
    sub.prop(asset_data, "preferred_import_method", text="")
    body.operator("turkey.sync_trim_assets", icon="FILE_REFRESH")
    body.label(text="Also updated automatically on save")

    image = material.turkey_trim.image
    if image is not None and not is_relative_path(image.filepath, image.packed_file is not None):
        col = body.column(align=True)
        col.alert = True
        col.label(text="Texture path is absolute", icon="ERROR")
        col.label(text="File > External Data > Make Paths Relative")


def draw_trim_sheet(layout, context) -> None:
    layout.use_property_split = True
    layout.use_property_decorate = False

    material = active_material(context)
    if material is None:
        layout.label(text="No active material", icon="INFO")
        return

    sheet = material.turkey_trim
    if not sheet.is_trim_sheet:
        layout.operator("turkey.create_sheet", icon="ADD")
        return

    if sheet.data_version > DATA_VERSION:
        row = layout.row()
        row.alert = True
        row.label(text="Made with a newer Turkey Trimmings. Update before editing", icon="ERROR")
    if not is_editable(material):
        layout.label(text="Linked from a library: read-only", icon="LIBRARY_DATA_DIRECT")

    col = layout.column()
    col.enabled = is_editable(material)
    _draw_sheet_settings(col, sheet)
    _draw_zones(col, sheet)
    _draw_regions(col, sheet)
    col.separator()
    col.operator("turkey.hotspot", icon="AUTO")
    _draw_asset(col, material)
    col.separator()
    col.operator("turkey.clear_sheet", icon="TRASH")


class TURKEY_PT_material_trim_sheet(bpy.types.Panel):
    bl_label = "Trim Sheet"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "material"

    @classmethod
    def poll(cls, context):
        return getattr(context, "material", None) is not None

    def draw(self, context):
        draw_trim_sheet(self.layout, context)


class TURKEY_PT_uv_trim_sheet(bpy.types.Panel):
    bl_label = "Trim Sheet"
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Trim"

    def draw(self, context):
        draw_trim_sheet(self.layout, context)


class TURKEY_PT_image_overlay(bpy.types.Panel):
    """Trim sheet section in the image editor's Overlays popover."""

    bl_label = "Trim Sheet"
    bl_space_type = "IMAGE_EDITOR"
    bl_region_type = "HEADER"
    bl_parent_id = "IMAGE_PT_overlay"

    def draw(self, context):
        layout = self.layout
        layout.active = context.space_data.overlay.show_overlays
        settings = context.window_manager.turkey_overlay
        layout.prop(settings, "show_regions")
        col = layout.column()
        col.active = settings.show_regions
        col.prop(settings, "show_labels")
        col.prop(settings, "fill_opacity", slider=True)


class TURKEY_PT_view3d_trim(bpy.types.Panel):
    """Applying trims from the 3D Viewport sidebar, in Mesh Edit Mode."""

    bl_label = "Trim Sheet"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Trim"
    bl_context = "mesh_edit"

    def draw(self, context):
        layout = self.layout
        material = active_material(context)
        if material is None:
            layout.label(text="No active material", icon="INFO")
            return
        sheet = material.turkey_trim
        layout.label(text=material.name, icon="MATERIAL")
        if not sheet.is_trim_sheet:
            layout.operator("turkey.create_sheet", icon="ADD")
            return

        col = layout.column(align=True)
        col.scale_y = 1.4
        col.operator("turkey.pick_region", icon="EYEDROPPER")
        col = layout.column(align=True)
        if sheet.active_region_index < len(sheet.regions):
            name = sheet.regions[sheet.active_region_index].name
            col.operator("turkey.apply_region", text=f'Apply "{name}"', icon="UV")
        col.operator("turkey.hotspot", icon="AUTO")


def draw_uv_menu(self, context) -> None:
    """Entries appended to the UV menus of the 3D Viewport and UV editor."""
    layout = self.layout
    layout.separator()
    layout.operator("turkey.hotspot", icon="AUTO")
    layout.operator("turkey.apply_region", text="Apply active trim", icon="UV")


def draw_view3d_uv_menu(self, context) -> None:
    """The 3D Viewport's UV menu also gets the trim picker."""
    draw_uv_menu(self, context)
    self.layout.operator("turkey.pick_region", text="Pick trim region...", icon="EYEDROPPER")


# (menu class name, draw function) pairs appended on register.
menu_entries = (
    ("VIEW3D_MT_uv_map", draw_view3d_uv_menu),
    ("IMAGE_MT_uvs", draw_uv_menu),
)


classes = (
    TURKEY_UL_zones,
    TURKEY_UL_regions,
    TURKEY_PT_material_trim_sheet,
    TURKEY_PT_uv_trim_sheet,
    TURKEY_PT_image_overlay,
    TURKEY_PT_view3d_trim,
)
